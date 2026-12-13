"""Usage: python -I scripts/build_static.py web/sapi   (run from the repo root, database unzipped)
Precompute GridFuture API answers into static JSON so the site works on GitHub Pages."""
import json, re, sys, time, shutil
from pathlib import Path
from urllib.parse import quote
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # repo root, so `python -I` works
from gridfuture import service as S, assistant, monitor, largeload as LL
from gridfuture.config import SCENARIOS, TECHS, RAW
def r(o):
    if isinstance(o, float): return o if o != o else float(f"{o:.6g}")
    if isinstance(o, dict): return {k: r(v) for k, v in o.items()}
    if isinstance(o, list): return [r(v) for v in o]
    return o
n = 0
def save(key, fn):
    global n
    try: o = fn()
    except Exception as e: print("skip", key, e); return
    o = r(json.loads(json.dumps(o, default=str)))
    (OUT / (re.sub(r"[^A-Za-z0-9._-]", "_", key) + ".json")).write_text(json.dumps(o, separators=(",", ":"), allow_nan=False).replace("NaN", "null"))
    n += 1
t = time.time()
meta = S.meta(); save("meta", lambda: meta)
cp = "current_policies"
for sc in SCENARIOS:
    save(f"overview?scenario={sc}&scope=WORLD", lambda: S.overview(sc, "WORLD"))
    save(f"opportunities?profile=developer&scenario={sc}", lambda: S.opportunities("developer", sc))
    for tech in TECHS: save(f"technology/{tech}?scenario={sc}", lambda: S.technology(tech, sc))
for reg in meta["regions"]:
    save(f"overview?scenario={cp}&scope={quote(reg, safe='')}", lambda: S.overview(cp, reg))
for prof in S.PROFILES:
    save(f"opportunities?profile={prof}&scenario={cp}&region=", lambda: S.opportunities(prof, cp, None, None))
for c in meta["countries"]:
    save(f"country/{c['iso3']}?scenario={cp}", lambda: S.country(c["iso3"], cp))
save("explain?iso=IND&target=solar&year=2035&scenario=" + cp, lambda: S.explain("IND", "solar", 2035, cp))
save("methodology", S.methodology); save("realization", S.realization); save("revisions", S.revisions)
save("assistant/examples", lambda: assistant.EXAMPLES)
qa = {}
for ex in assistant.EXAMPLES:
    q = ex if isinstance(ex, str) else (ex.get("q") or ex.get("question") or "")
    try: qa[q] = r(json.loads(json.dumps(assistant.answer(q, allow_llm=False), default=str)))
    except Exception as e: print("qa skip", e)
save("assistant_answers", lambda: qa)
save("feed", lambda: S.J(dict(events=monitor._load(monitor.EVENTS, []), data_status=monitor._load(monitor.DATA_STATUS, {}), adjustments=monitor._load(monitor.ADJ, []),
    rebuild=dict(running=False, last=None, reason=None), feeds=[dict(outlet=f[1], reliability=f[3], why=f[4]) for f in monitor.FEEDS],
    names={i: s["name"] for i, s in S.engine()["states"].items()})))
shutil.copy(RAW / "world.geojson", OUT / "world.geojson")
# US large-load module (v1 API)
save("v1/large-load/summary", LL.summary)
save("v1/large-load/projects", LL.project_rows)
save("v1/forecasts/revisions", LL.revisions)
save("v1/infrastructure/opportunities", LL.opportunities)
save("v1/models/validation", lambda: dict(validation=LL.validation(), sensitivity=LL.sensitivity()))
save("v1/demand/forecast", lambda: dict(projects=LL.project_forecast(), regional=LL.regional_forecast()))
shutil.copy(LL.LL_DIR / "texas_region.geojson", OUT / "texas_region.geojson")
save("v1/national/summary", LL.national)
save("v1/national/projects", LL.us_project_rows)
shutil.copy(LL.LL_DIR / "us_states.geojson", OUT / "us_states.geojson")
print(n, "files", round(time.time() - t), "s")
