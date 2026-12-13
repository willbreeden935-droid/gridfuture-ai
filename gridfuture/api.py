"""Web server: serves the website and its JSON API.   python -m gridfuture.api"""
import json
import os
import subprocess
import sys
import threading
import time

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles

from . import assistant, monitor
from . import service as S
from .config import RAW, ROOT, WEB
from . import largeload as LL

app = FastAPI(title="GridFuture AI", docs_url="/api/docs")
_rebuild = dict(running=False, last=None, reason=None)
app.add_middleware(GZipMiddleware, minimum_size=1500)
from fastapi.middleware.cors import CORSMiddleware
# the public GitHub Pages copy of the site calls this server for custom (not precomputed) calculations
app.add_middleware(CORSMiddleware, allow_origins=["https://willbreeden935-droid.github.io"], allow_methods=["GET", "POST"], allow_headers=["Content-Type"])   # smaller downloads = faster pages

# --- Shared-link safety -------------------------------------------------------------------
# When the site is reached through a public tunnel, visitors can look at and use everything,
# but only the owner (browsing on this computer) can change forecasts, trigger downloads or
# spend Claude API credit.
OWNER_ONLY = ("/api/feed/review", "/api/feed/refresh", "/api/docs", "/openapi.json")


def is_owner(request: Request) -> bool:
    host = (request.headers.get("host") or "").split(":")[0]
    forwarded = any(h in request.headers for h in ("x-forwarded-for", "x-forwarded-host", "x-real-ip", "cf-connecting-ip", "forwarded"))
    return host in ("127.0.0.1", "localhost") and not forwarded


@app.middleware("http")
async def shared_link_guard(request: Request, call_next):
    if request.url.path.startswith(OWNER_ONLY) and not is_owner(request):
        return JSONResponse(dict(error="This shared link is view-only: only the owner can approve changes or refresh data."), status_code=403)
    return await call_next(request)


_cache = {}


def _safe(fn, *a, **k):
    """Run a service function; never leak a stack trace. Results of the forecasting service are
    remembered (until the database changes) so repeat requests are instant on a small server."""
    key = None
    if getattr(fn, "__module__", "") == S.__name__:
        try:
            key = (fn.__name__, json.dumps([a, k], sort_keys=True, default=str), S._mtime(), monitor.ADJ.stat().st_mtime if monitor.ADJ.exists() else 0)
        except Exception:
            key = None
        if key in _cache:
            return _cache[key]
    try:
        out = fn(*a, **k)
    except Exception as ex:
        return JSONResponse(dict(error=f"{type(ex).__name__}: {ex}"), status_code=500)
    if key is not None:
        if len(_cache) > 3000:
            _cache.clear()
        _cache[key] = out
    return out


@app.get("/api/meta")
def meta(): return _safe(S.meta)

@app.get("/api/overview")
def overview(scenario: str = "current_policies", scope: str = "WORLD"): return _safe(S.overview, scenario, scope)

@app.get("/api/country/{iso}")
def country(iso: str, scenario: str = "current_policies"): return _safe(S.country, iso.upper(), scenario)

@app.get("/api/technology/{tech}")
def technology(tech: str, scenario: str = "current_policies"): return _safe(S.technology, tech, scenario)

@app.post("/api/simulate")
def simulate(body: dict = Body(...)): return _safe(S.simulate, body.get("scope", "WORLD"), body.get("levers", {}))

@app.get("/api/explain")
def explain(iso: str, target: str = "demand", year: int = 2035, scenario: str = "current_policies"):
    return _safe(S.explain, iso.upper(), target, year, scenario)

@app.get("/api/opportunities")
def opportunities(profile: str = "developer", scenario: str = "current_policies", weights: str = "", region: str = ""):
    return _safe(S.opportunities, profile, scenario, json.loads(weights) if weights else None, region or None)

@app.post("/api/value")
def value(b: dict = Body(...)):
    return _safe(S.value_calc, b["iso3"], float(b["annual_mwh"]), float(b["price_usd_mwh"]), float(b.get("exposed_share", 0.5)),
                 float(b.get("ppa_share", 0)), int(b.get("year", 2030)), b.get("scenario", "current_policies"))

@app.get("/api/methodology")
def methodology(): return _safe(S.methodology)

@app.get("/api/realization")
def realization(): return _safe(S.realization)

@app.get("/api/revisions")
def revisions(): return _safe(S.revisions)

@app.get("/api/revisions/compare")
def revisions_compare(a: str, b: str, iso: str = ""): return _safe(S.revision_compare, a, b, iso.upper() or None)

@app.post("/api/assistant")
def ask(request: Request, b: dict = Body(...)):
    return _safe(assistant.answer, str(b.get("question", ""))[:500], allow_llm=is_owner(request))

@app.get("/api/assistant/examples")
def examples(): return assistant.EXAMPLES

@app.get("/api/feed")
def feed():
    def go():
        ev = monitor._load(monitor.EVENTS, [])
        return S.J(dict(events=ev, data_status=monitor._load(monitor.DATA_STATUS, {}), adjustments=monitor._load(monitor.ADJ, []),
                        rebuild=_rebuild, feeds=[dict(outlet=f[1], reliability=f[3], why=f[4]) for f in monitor.FEEDS],
                        names={i: s["name"] for i, s in S.engine()["states"].items()}))
    return _safe(go)

@app.post("/api/feed/refresh")
def feed_refresh():
    def go():
        r = monitor.refresh_feeds()
        r["data"] = monitor.check_data_updates()
        return r
    return _safe(go)

@app.post("/api/feed/review")
def feed_review(b: dict = Body(...)):
    e = monitor.review(b["id"], b["action"])
    if e is None:
        return JSONResponse(dict(error="Event not found or not awaiting review."), status_code=400)
    if b["action"] == "approve":
        start_rebuild(f"Approved event: {e['title'][:120]}")
    return S.J(dict(event=e, rebuild=_rebuild))

@app.get("/api/rebuild/status")
def rebuild_status(): return _rebuild


def start_rebuild(reason):
    """Re-run all forecasts in the background (about a minute) and archive a new snapshot."""
    if _rebuild["running"]:
        return
    _rebuild.update(running=True, reason=reason)

    def work():
        try:
            subprocess.run([sys.executable, "-m", "gridfuture.run_models", reason], cwd=str(ROOT), check=True, capture_output=True)
            _rebuild.update(last=time.strftime("%Y-%m-%d %H:%M"), ok=True)
        except Exception as ex:
            _rebuild.update(last=time.strftime("%Y-%m-%d %H:%M"), ok=False, error=str(ex)[:200])
        finally:
            _rebuild["running"] = False
    threading.Thread(target=work, daemon=True).start()


def _scheduler():
    """Autonomous loop: news every 6 hours, dataset update check every 24 hours."""
    n = 0
    while True:
        try:
            monitor.refresh_feeds()
            if n % 4 == 0:
                monitor.check_data_updates()
        except Exception:
            pass
        n += 1
        time.sleep(6 * 3600)


@app.on_event("startup")
def _start():
    threading.Thread(target=_scheduler, daemon=True).start()
    threading.Thread(target=_warm, daemon=True).start()


def _warm():
    """Load the models and pre-compute the first pages so the first visitor does not wait."""
    try:
        _safe(S.meta)
        _safe(S.overview, "current_policies", "WORLD")
        _safe(S.simulate, "WORLD", {})
        LL.summary()
        LL.national()
    except Exception:
        pass


# --- v1: US large-load demand intelligence (all US regions; ERCOT in depth) ---------------------------------------------
@app.get("/api/v1/health")
def v1_health(): return dict(status="ok", service="gridfuture", api_version="1", inventory_version=LL.load_inventory()["meta"]["version"])

@app.get("/api/v1/large-load/summary")
def v1_summary(): return _safe(LL.summary)

@app.get("/api/v1/large-load/projects")
def v1_projects(sector: str | None = None, stage: int | None = None):
    rows = LL.project_rows()
    return [r for r in rows if (sector is None or r["sector"] == sector) and (stage is None or r["stage"] == stage)]

@app.get("/api/v1/projects/evidence")
def v1_evidence(project_id: str):
    for r in LL.project_rows():
        if r["project_id"] == project_id:
            return dict(project_id=project_id, evidence=r["evidence"], duplicate_review=r.get("duplicate_review"))
    return JSONResponse(dict(error="Unknown project_id"), status_code=404)

@app.get("/api/v1/demand/forecast")
def v1_forecast(): return _safe(lambda: dict(projects=LL.project_forecast(), regional=LL.regional_forecast()))

@app.get("/api/v1/forecasts/revisions")
def v1_revisions(): return _safe(LL.revisions)

@app.get("/api/v1/infrastructure/opportunities")
def v1_opps(): return _safe(LL.opportunities)

@app.get("/api/v1/models/validation")
def v1_validation(): return _safe(lambda: dict(validation=LL.validation(), sensitivity=LL.sensitivity()))

@app.get("/api/v1/sources")
def v1_sources():
    inv = LL.load_inventory()
    urls = {}
    for p in inv["projects"] + LL.load_us()["projects"]:
        for e in p["evidence"]:
            urls.setdefault(e["url"], dict(url=e["url"], publisher=e["publisher"], source_type=e["source_type"], used_by=[]))["used_by"].append(p["project_id"])
    return dict(project_sources=list(urls.values()), aggregate_sources=[v for v in inv["ercot_aggregates"].values() if isinstance(v, dict) and "url" in v])


@app.get("/api/v1/national/summary")
def v1_national(): return _safe(LL.national)

@app.get("/api/v1/national/projects")
def v1_national_projects(region: str | None = None, sector: str | None = None):
    if region is not None and region not in LL.REGIONS:
        raise HTTPException(404, "unknown region")
    rows = LL.us_project_rows()
    return [r for r in rows if (region is None or r["iso"] == region) and (sector is None or r["sector"] == sector)]


@app.get("/geo/us_states.geojson")
def geo_us(): return FileResponse(ROOT / "data" / "largeload" / "us_states.geojson", media_type="application/json")


@app.get("/geo/texas_region.geojson")
def geo_tx(): return FileResponse(ROOT / "data" / "largeload" / "texas_region.geojson", media_type="application/json")


@app.get("/geo/world.geojson")
def geo(): return FileResponse(RAW / "world.geojson", media_type="application/json")

import mimetypes
mimetypes.add_type("application/manifest+json", ".webmanifest")


@app.get("/sw.js")
def sw():  # served with no-cache so app updates reach installed copies quickly
    return FileResponse(WEB / "sw.js", media_type="text/javascript", headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"})


app.mount("/", StaticFiles(directory=str(WEB), html=True), name="web")

if __name__ == "__main__":
    import uvicorn
    # On your own computer: 127.0.0.1:8050 (private). A hosting service sets GRIDFUTURE_HOST / PORT.
    uvicorn.run(app, host=os.environ.get("GRIDFUTURE_HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "8050")), log_level="warning")
