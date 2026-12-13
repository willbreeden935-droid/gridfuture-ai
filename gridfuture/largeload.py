"""US large-load demand intelligence (all US regions; ERCOT covered in depth).

Answers one question: how much of the announced large-load electricity demand in ERCOT is likely to
materialise, where, and when?

Everything here is deterministic arithmetic plus a seeded Monte Carlo. No language model produces a number.
All probabilities are labelled ASSUMPTION: they are transparent, evidence-informed judgements, not
statistically validated predictions (see MODEL_CARD.md and RESEARCH_METHODOLOGY.md).
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from typing import Literal, Optional

import numpy as np
from pydantic import BaseModel, Field, field_validator, model_validator
from rapidfuzz import fuzz
from scipy.stats import norm

from .config import ROOT

LL_DIR = ROOT / "data" / "largeload"
INVENTORY = LL_DIR / "ercot_inventory.json"
REVISIONS = LL_DIR / "revisions.json"
REGIONAL = LL_DIR / "regional_demand_eia930.json"
US_INVENTORY = LL_DIR / "us_inventory.json"
REGIONS = ["ERCOT", "PJM", "MISO", "SPP", "Southeast", "Florida", "NYISO", "ISO-NE", "California", "Northwest & Mountain West", "Southwest"]
EVIDENCE_LEVELS = ["deep", "moderate", "thin", "very thin"]
YEARS = list(range(2026, 2033))
AS_OF = date(2026, 12, 13)

# ------------------------------------------------------------------ development stages
# p = assumed probability that a project at this stage eventually reaches full operation.
# (low, high) is the range used in the uncertainty analysis. These are ASSUMPTIONS (see MODEL_CARD.md).
# lead = typical years from stage date to first energization when the developer gives no date.
# slip = expected extra years beyond a developer's stated date (stated dates tend to slip).
STAGES = {
    1: dict(label="Announced", p=0.15, low=0.05, high=0.30, lead=4.0, slip=2.0),
    2: dict(label="Site identified", p=0.25, low=0.10, high=0.40, lead=3.5, slip=1.5),
    3: dict(label="Permitting / interconnection study underway", p=0.40, low=0.20, high=0.60, lead=3.0, slip=1.5),
    4: dict(label="Permits / interconnection approved", p=0.55, low=0.35, high=0.75, lead=2.5, slip=1.0),
    5: dict(label="Financing or binding contract committed", p=0.70, low=0.50, high=0.85, lead=2.0, slip=0.75),
    6: dict(label="Construction underway", p=0.85, low=0.70, high=0.95, lead=1.0, slip=0.5),
    7: dict(label="Energized (ramping)", p=0.95, low=0.85, high=1.00, lead=0.0, slip=0.0),
    8: dict(label="Fully operational", p=1.00, low=1.00, high=1.00, lead=0.0, slip=0.0),
    9: dict(label="Delayed / stalled", p=0.15, low=0.05, high=0.35, lead=4.0, slip=3.0),
    10: dict(label="Cancelled", p=0.02, low=0.00, high=0.05, lead=5.0, slip=3.0),
}

# Shared assumptions (all labelled in the UI)
ASSUMPTIONS = dict(
    pue=dict(value=1.3, low=1.15, high=1.5, kind="ASSUMPTION",
             why="Converts IT MW to facility MW for data centres whose only published figure is IT load."),
    utilisation=dict(value=0.75, low=0.6, high=0.9, kind="ASSUMPTION",
                     why="Steady-state peak draw as a share of contracted/connection capacity. ERCOT observed only 38-55% of approved large-load MW in 2025-26 (non-simultaneous), but that ratio includes loads still ramping."),
    coincidence=dict(value=0.98, kind="OBSERVED",
                     why="ERCOT March 2025: simultaneous 3,801 MW vs non-simultaneous 3,883 MW of observed large load."),
    load_factor=dict(value={"ai_data_center": 0.80, "data_center": 0.80, "crypto_to_ai": 0.75, "semiconductor": 0.80,
                            "battery_materials": 0.70, "hydrogen": 0.85}, kind="ASSUMPTION",
                     why="Average draw / peak draw, used to turn MW into MWh. Data centres run near-flat; crypto curtails at price spikes."),
    ramp_years=dict(value={"ai_data_center": 2.0, "data_center": 2.0, "crypto_to_ai": 1.0, "semiconductor": 3.0,
                           "battery_materials": 2.0, "hydrogen": 2.0}, kind="ASSUMPTION",
                    why="Years from first energization to full draw when no phase schedule is published."),
    correlation=dict(value=0.3, low=0.0, high=0.6, kind="ASSUMPTION",
                     why="Shared risk (chip supply, financing markets, ERCOT rules, AI demand) that makes projects succeed or fail together."),
    btm_grid_share=dict(value={"yes": 0.0, "partial": 0.5, "no": 1.0}, kind="ASSUMPTION",
                        why="Share of a project's load served from the ERCOT grid. Behind-the-meter campuses are counted in facility load but not in grid demand."),
)

# ERCOT queue statuses -> conversion to energized load, and timing (years after 2026-06)
QUEUE_STATUS = {
    "observed_energized": dict(p=1.0, low=1.0, high=1.0, t=(0, 0), in_base=True),
    "approved_not_operational": dict(p=0.9, low=0.75, high=1.0, t=(0.3, 1.5), in_base=False),
    "planning_studies_approved": dict(p=0.5, low=0.3, high=0.7, t=(1.0, 3.5), in_base=False),
    "under_ercot_review": dict(p=0.2, low=0.08, high=0.35, t=(2.0, 5.0), in_base=False),
    "no_studies_submitted": dict(p=0.06, low=0.02, high=0.12, t=(3.0, 6.5), in_base=False),
}


# ------------------------------------------------------------------ data model
class Evidence(BaseModel):
    claim: str
    url: str
    publisher: str
    published: Optional[str] = None
    source_type: Literal["primary", "secondary"]


class Project(BaseModel):
    project_id: str = Field(pattern=r"^[A-Z]+-LL-\d{4}$")
    name: str
    developer: str
    parent: Optional[str] = None
    tenant: Optional[str] = None
    city: Optional[str] = None
    county: Optional[str] = None
    lat: Optional[float] = None
    lon: Optional[float] = None
    iso: str
    state: Optional[str] = None
    iso_verified: bool
    utility: Optional[str] = None
    sector: str
    announced_mw: Optional[float] = Field(default=None, ge=0)
    mw_definition: str
    it_mw: Optional[float] = None
    behind_the_meter: str = "not stated"
    announcement_date: Optional[str] = None
    expected_energization: Optional[str] = None
    expected_full_operation: Optional[str] = None
    stage: int = Field(ge=1, le=10)
    stage_date: str
    operational_mw: Optional[float] = None
    in_base_year_demand: bool = False
    financing: Optional[str] = None
    utility_agreement: Optional[str] = None
    phases: Optional[list] = None
    confidence: Literal["high", "medium", "low"]
    evidence: list[Evidence] = Field(min_length=1)

    model_config = dict(extra="allow")

    @field_validator("iso")
    @classmethod
    def _iso(cls, v):
        if v not in REGIONS:
            raise ValueError(f"unknown region {v}")
        return v

    @model_validator(mode="after")
    def _where(self):
        box = (25.5, 36.6, -106.7, -93.5) if self.iso == "ERCOT" else (24.0, 49.5, -125.0, -66.5)   # Texas / lower 48
        if self.lat is not None and not (box[0] <= self.lat <= box[1]):
            raise ValueError(f"latitude outside {self.iso}")
        if self.lon is not None and not (box[2] <= self.lon <= box[3]):
            raise ValueError(f"longitude outside {self.iso}")
        if self.project_id.startswith("ERCOT-") != (self.iso == "ERCOT"):
            raise ValueError("ERCOT- ids are only for ERCOT projects")
        return self


def _yr(s: Optional[str]) -> Optional[float]:
    """'2027-09-30' -> 2027.75 (decimal year)."""
    if not s:
        return None
    d = date.fromisoformat(s)
    return d.year + (d.timetuple().tm_yday - 1) / 365.25


@lru_cache(maxsize=1)
def load_inventory() -> dict:
    raw = json.loads(INVENTORY.read_text())
    projects = [Project(**p) for p in raw["projects"]]
    ids = [p.project_id for p in projects]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate project_id")
    raw["_projects"] = projects
    return raw


def projects() -> list[Project]:
    return load_inventory()["_projects"]


def capacity_basis(p: Project, pue: float = ASSUMPTIONS["pue"]["value"]) -> tuple[float, str]:
    """Facility-level MW used for demand, and how it was derived. Never derived from dollars."""
    if p.announced_mw is None:
        return 0.0, "not disclosed (counted as 0 MW)"
    if "IT" in p.mw_definition.split("(")[0] or p.mw_definition.startswith("critical IT"):
        return p.announced_mw * pue, f"IT MW x PUE {pue} (assumption)"
    return p.announced_mw, "as published"


def grid_share(p: Project) -> float:
    b = (p.behind_the_meter or "").lower()
    if b.startswith("yes"):
        return 0.0
    if b.startswith("partial") or "planned new generation" in b:
        return 0.5
    return 1.0


# ------------------------------------------------------------------ duplicate detection
def _haversine_km(a, b):
    if None in (a[0], a[1], b[0], b[1]):
        return None
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def pair_score(a: dict, b: dict) -> dict:
    """Similarity of two announcements (0-1) with the reasons, for entity resolution."""
    name = fuzz.token_set_ratio(a["name"], b["name"]) / 100
    dev = fuzz.token_set_ratio(a["developer"], b["developer"]) / 100
    km = _haversine_km((a.get("lat"), a.get("lon")), (b.get("lat"), b.get("lon")))
    geo = None if km is None else max(0.0, 1 - km / 25)            # 0 at 25 km apart
    city = fuzz.token_set_ratio(a.get("city") or "", b.get("city") or "") / 100
    if a.get("mw") and b.get("mw"):
        mw = min(a["mw"], b["mw"]) / max(a["mw"], b["mw"])
    else:
        mw = None
    parts = dict(name=name, developer=dev, place=geo if geo is not None else city * 0.8, mw=mw)
    w = dict(name=0.4, developer=0.25, place=0.25, mw=0.10)
    tot = sum(w[k] for k, v in parts.items() if v is not None)
    s = sum(w[k] * v for k, v in parts.items() if v is not None) / tot
    ta, tb = _distinct_tokens(a), _distinct_tokens(b)
    conflict = bool(ta and tb and not (ta & tb))
    if km is not None and km > 100:   # same company, different city: a different project, never a duplicate
        s = min(s, 0.40)
    if conflict:   # e.g. same developer and town but different tenant or site name: never auto-merge
        s = min(s, 0.70)
    return dict(score=round(s, 3), parts={k: (None if v is None else round(v, 3)) for k, v in parts.items()},
                km=None if km is None else round(km, 1), name_conflict=sorted(ta ^ tb) if conflict else None)


_GENERIC = set("""data center centre centers campus site sites new texas west east north south project the for and at of in on
lease approval energization hub gw mw county ercot ai reaches fid secures inc ltd corp platforms digital mining energy""".split())


def _distinct_tokens(a: dict) -> set:
    """Name tokens that identify a site or tenant: not generic words, digits, the developer or the town."""
    import re
    drop = set(re.findall(r"[a-z]+", (a.get("developer") or "").lower())) | set(re.findall(r"[a-z]+", (a.get("city") or "").lower()))
    return {t for t in re.findall(r"[a-z]+", a["name"].lower()) if t not in _GENERIC and t not in drop and len(t) > 2}


def resolve_duplicates(anns: list[dict], merge=0.72, review=0.55) -> dict:
    """Single-linkage clustering of announcements. Pairs above `merge` are merged automatically;
    pairs between `review` and `merge` are queued for manual review (never silently merged)."""
    n = len(anns)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    pairs, queue = [], []
    for i in range(n):
        for j in range(i + 1, n):
            sc = pair_score(anns[i], anns[j])
            rec = dict(a=anns[i]["id"], b=anns[j]["id"], **sc)
            if sc["score"] >= merge:
                parent[find(i)] = find(j)
                pairs.append(dict(rec, decision="merged"))
            elif sc["score"] >= review:
                queue.append(dict(rec, decision="manual review"))
    clusters = {}
    for i in range(n):
        clusters.setdefault(find(i), []).append(anns[i]["id"])
    return dict(clusters=sorted(clusters.values(), key=lambda c: c[0]), merged=pairs, review=queue)


def dedupe_evaluation() -> dict:
    """Pairwise precision/recall of automatic merges against the hand-labelled truth in the inventory."""
    anns = load_inventory()["announcements"]
    res = resolve_duplicates(anns)
    truth = {a["id"]: a["truth_project"] for a in anns}
    pred = {}
    for k, c in enumerate(res["clusters"]):
        for a in c:
            pred[a] = k
    tp = fp = fn = 0
    ids = list(truth)
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            same_t = truth[ids[i]] == truth[ids[j]]
            same_p = pred[ids[i]] == pred[ids[j]]
            tp += same_t and same_p
            fp += (not same_t) and same_p
            fn += same_t and not same_p
    return dict(n_announcements=len(anns), n_clusters=len(res["clusters"]), n_projects_truth=len(set(truth.values())),
                pairwise_precision=round(tp / (tp + fp), 3) if tp + fp else None,
                pairwise_recall=round(tp / (tp + fn), 3) if tp + fn else None,
                review_queue=res["review"], merged=res["merged"], clusters=res["clusters"])


# ------------------------------------------------------------------ project-level realization forecast
@dataclass
class Draw:
    p_scale: float      # 0 = all stages at their 'low' probability, 1 = all at 'high'
    delay: float        # shared timing shift, years
    z: float            # common shock for the Gaussian copula
    util: float
    pue: float


def _start_year(p: Project, delay: float) -> float:
    st = STAGES[p.stage]
    if p.stage >= 7:
        return _yr(p.expected_energization) or _yr(p.stage_date)
    if p.expected_energization:
        return max(_yr(p.expected_energization) + st["slip"] + delay, AS_OF.year + 0.0)
    return _yr(p.stage_date) + st["lead"] + delay


def project_profile(p: Project, delay=0.0, util=None, pue=None, full=False) -> np.ndarray:
    """Facility peak MW drawn in each year of YEARS, if the project goes ahead. `full` = announced view (no utilisation haircut)."""
    util = ASSUMPTIONS["utilisation"]["value"] if util is None else util
    pue = ASSUMPTIONS["pue"]["value"] if pue is None else pue
    cap, _ = capacity_basis(p, pue)
    out = np.zeros(len(YEARS))
    if cap == 0:
        return out
    u = 1.0 if full else util
    if p.phases:
        tot_it = sum(ph["it_mw"] for ph in p.phases)
        for ph in p.phases:
            t0 = _yr(ph["date"]) + (0 if p.stage >= 7 else STAGES[p.stage]["slip"] * 0.5 + delay)
            share = ph["it_mw"] / tot_it
            for k, y in enumerate(YEARS):
                mid = y + 0.5
                out[k] += cap * share * u * min(1.0, max(0.0, (mid - t0) / 0.5))  # each phase ramps over 6 months
        return out
    t0 = _start_year(p, delay)
    t_full = _yr(p.expected_full_operation)
    ramp = (t_full - t0) if (t_full and t_full > t0 and p.stage >= 6) else ASSUMPTIONS["ramp_years"]["value"].get(p.sector, 2.0)
    for k, y in enumerate(YEARS):
        mid = y + 0.5
        out[k] = cap * u * min(1.0, max(0.0, (mid - t0) / ramp))
    if p.stage == 8 and p.operational_mw:
        out = np.maximum(out, 0)  # operational projects: profile already starts at/before 2026
    return out


def _p_stage(stage, scale):
    s = STAGES[stage]
    return s["low"] + (s["high"] - s["low"]) * scale


def simulate_projects(n=2000, seed=7, rho=None, extra_delay=0.0, scale_mode="random", only=None, pool=None, by_region=False) -> dict:
    """Monte Carlo over projects. Returns arrays of grid and facility peak MW and grid TWh by year."""
    rho = ASSUMPTIONS["correlation"]["value"] if rho is None else rho
    ps = [p for p in (projects() if pool is None else pool) if not p.in_base_year_demand and (only is None or p.project_id in only)]
    rng = np.random.default_rng(seed)
    grid = np.zeros((n, len(YEARS)))
    fac = np.zeros((n, len(YEARS)))
    twh = np.zeros((n, len(YEARS)))
    reg = {r: np.zeros((n, len(YEARS))) for r in {p.iso for p in ps}} if by_region else None
    a = ASSUMPTIONS
    for d in range(n):
        dr = Draw(p_scale=(rng.uniform() if scale_mode == "random" else {"low": 0.0, "high": 1.0, "central": None}[scale_mode]),
                  delay=extra_delay + rng.normal(0, 0.5), z=rng.normal(),
                  util=rng.uniform(a["utilisation"]["low"], a["utilisation"]["high"]),
                  pue=rng.uniform(a["pue"]["low"], a["pue"]["high"]))
        for p in ps:
            prob = STAGES[p.stage]["p"] if dr.p_scale is None else _p_stage(p.stage, dr.p_scale)
            if prob <= 0:
                continue
            e = rng.normal()
            latent = math.sqrt(rho) * dr.z + math.sqrt(1 - rho) * e
            if prob < 1 and latent > norm.ppf(prob):
                continue
            prof = project_profile(p, dr.delay if p.stage < 7 else 0.0, dr.util, dr.pue)
            fac[d] += prof
            grid[d] += prof * grid_share(p)
            if reg is not None:
                reg[p.iso][d] += prof * grid_share(p)
            twh[d] += prof * grid_share(p) * 8760 * a["load_factor"]["value"].get(p.sector, 0.8) / 1e6
    return dict(grid=grid, facility=fac, twh=twh, by_region=reg)


def _bands(arr):
    q = np.percentile(arr, [10, 50, 90], axis=0)
    return dict(p10=q[0].round(0).tolist(), p50=q[1].round(0).tolist(), p90=q[2].round(0).tolist(), mean=arr.mean(0).round(0).tolist())


def expected_mw(p: Project) -> dict:
    """Probability-weighted facility and grid MW by year for one project (central assumptions)."""
    prob = STAGES[p.stage]["p"]
    prof = project_profile(p)
    return dict(p_complete=prob, facility=(prof * prob).round(0).tolist(), grid=(prof * prob * grid_share(p)).round(0).tolist(),
                if_built=prof.round(0).tolist())


@lru_cache(maxsize=8)
def project_forecast(seed=7) -> dict:
    sim = simulate_projects(seed=seed)
    announced = np.zeros(len(YEARS))
    for p in projects():
        if not p.in_base_year_demand:
            announced += _announced_profile(p) * grid_share(p)   # same grid basis as the model view
    delayed = simulate_projects(n=1500, seed=seed + 1, extra_delay=2.0, scale_mode="low")
    return dict(years=YEARS, grid=_bands(sim["grid"]), facility=_bands(sim["facility"]), twh=_bands(sim["twh"]),
                announced=announced.round(0).tolist(), delayed_p50=np.percentile(delayed["grid"], 50, axis=0).round(0).tolist())


def _announced_profile(p: Project) -> np.ndarray:
    """'Everything announced arrives on the developer's schedule at full capacity' (the naive view)."""
    cap, _ = capacity_basis(p)
    out = np.zeros(len(YEARS))
    if cap == 0 or p.stage == 10:
        return out
    t0 = _yr(p.expected_energization) or (_yr(p.stage_date) + 1.0)
    if p.phases:
        for ph in p.phases:
            share = ph["it_mw"] / sum(x["it_mw"] for x in p.phases)
            for k, y in enumerate(YEARS):
                out[k] += cap * share * (y + 0.5 >= _yr(ph["date"]))
        return out
    for k, y in enumerate(YEARS):
        out[k] = cap * (y + 0.5 >= t0)
    return out


# ------------------------------------------------------------------ queue-level (all of ERCOT) forecast
def simulate_queue(n=2000, seed=11, extra_delay=0.0, scale_mode="random", rho=None) -> np.ndarray:
    """New large-load peak (MW, coincident with system peak) by year from ERCOT's whole queue, by status."""
    agg = load_inventory()["ercot_aggregates"]["queue_by_status_2026_06_01"]
    rho = ASSUMPTIONS["correlation"]["value"] if rho is None else rho
    rng = np.random.default_rng(seed)
    out = np.zeros((n, len(YEARS)))
    a = ASSUMPTIONS
    t_snap = 2026 + 5 / 12
    for d in range(n):
        sc = rng.uniform() if scale_mode == "random" else {"low": 0.0, "high": 1.0}[scale_mode]
        z = rng.normal()
        util = rng.uniform(a["utilisation"]["low"], a["utilisation"]["high"])
        shared_delay = extra_delay + rng.normal(0, 0.5)
        for row in agg["rows"]:
            q = QUEUE_STATUS[row["status"]]
            if q["in_base"]:
                continue
            p = q["low"] + (q["high"] - q["low"]) * sc
            # correlated conversion: shift the share that converts with the common shock
            p_eff = norm.cdf(norm.ppf(min(max(p, 1e-6), 1 - 1e-6)) + math.sqrt(rho) * z * 1.0) if 0 < p < 1 else p
            mw = row["mw"] * p_eff * util * a["coincidence"]["value"]
            t_lo, t_hi = q["t"]
            # energization dates spread uniformly over the status window, then 2-year ramp
            for k, y in enumerate(YEARS):
                mid = y + 0.5 - t_snap - shared_delay
                # share of the cohort energized by `mid` and ramped: integrate uniform start x linear ramp
                frac = _uniform_ramp_frac(mid, t_lo, t_hi, 2.0)
                out[d, k] += mw * frac
    return out


def _uniform_ramp_frac(t, lo, hi, ramp):
    """Average ramp completion at time t for starts uniform on [lo, hi] and a linear ramp of `ramp` years."""
    if hi <= lo:
        return min(1.0, max(0.0, (t - lo) / ramp))
    xs = np.linspace(lo, hi, 41)
    return float(np.clip((t - xs) / ramp, 0, 1).mean())


@lru_cache(maxsize=4)
def regional_forecast() -> dict:
    """ERCOT peak (GW) and energy (TWh) under five clearly separated scenarios."""
    inv = load_inventory()["ercot_aggregates"]
    fc = {f["id"]: f for f in inv["forecasts"]}
    peak_2026 = inv["record_peak"]["mw"] / 1000
    base_2032 = fc["ercot_base_2032"]["points"]["2032"] / 1000
    base = np.interp(YEARS, [2026, 2032], [peak_2026, base_2032])          # linear interpolation (labelled)
    q = simulate_queue()
    qd = simulate_queue(n=1500, seed=12, extra_delay=2.0, scale_mode="low")
    pw = np.percentile(q, [10, 50, 90], axis=0) / 1000
    rfi = fc["ercot_rfi_2026"]["points"]
    rfi_path = np.interp(YEARS, [2026, 2027, 2032], [0, rfi["2027"] / 1000, rfi["2032"] / 1000])
    ltlf = fc["ercot_prelim_ltlf_2026"]["points"]
    e2025 = inv["energy_2025_twh"]["value"]
    base_twh = e2025 * (base / peak_2026) * (1 + 0.0)                      # energy grows with base peak (assumption)
    lf = 0.8
    scen = {
        "utility_reported": dict(label="ERCOT preliminary forecast (TSP-submitted loads)", kind="UTILITY",
                                 peak_gw={str(k): round(v / 1000, 1) for k, v in ltlf.items()}, note="Only 2029 and 2032 are public in the sources used."),
        "announced": dict(label="Announced demand (RFI respondents' requested peaks)", kind="SCENARIO",
                          peak_gw=dict(zip(map(str, YEARS), (base + rfi_path).round(1).tolist()))),
        "probability_weighted": dict(label="Probability-weighted (GridFuture, P50)", kind="MODEL",
                                     peak_gw=dict(zip(map(str, YEARS), (base + pw[1]).round(1).tolist())),
                                     p10=dict(zip(map(str, YEARS), (base + pw[0]).round(1).tolist())),
                                     p90=dict(zip(map(str, YEARS), (base + pw[2]).round(1).tolist())),
                                     twh=dict(zip(map(str, YEARS), (base_twh + pw[1] * 8.76 * lf).round(0).tolist()))),
        "high_growth": dict(label="High growth (GridFuture P90)", kind="SCENARIO",
                            peak_gw=dict(zip(map(str, YEARS), (base + pw[2]).round(1).tolist()))),
        "delayed": dict(label="Delayed development (+2 years, low conversion)", kind="SCENARIO",
                        peak_gw=dict(zip(map(str, YEARS), (base + np.percentile(qd, 50, axis=0) / 1000).round(1).tolist()))),
        "baseline_no_new_large_load": dict(label="Base demand without new large loads (ERCOT 2032 point, interpolated)", kind="UTILITY",
                                           peak_gw=dict(zip(map(str, YEARS), base.round(1).tolist())),
                                           twh=dict(zip(map(str, YEARS), base_twh.round(0).tolist()))),
    }
    return dict(years=YEARS, scenarios=scen, new_large_load_gw=dict(p10=pw[0].round(1).tolist(), p50=pw[1].round(1).tolist(), p90=pw[2].round(1).tolist()),
                notes=["Peak (GW) and energy (TWh) are reported separately and never mixed.",
                       "The base path is a straight line from the 2026 record peak (91.1 GW, OBSERVED) to ERCOT's 2032 base excluding new large loads (111 GW). Intermediate years are interpolated (ASSUMPTION).",
                       "New large loads already energized by June 2026 (5.7 GW) are inside the 2026 peak, so they are not added again.",
                       "The queue model converts ERCOT's June 2026 queue by status. It is not added to ERCOT's TSP forecast, which already contains the same loads."])


# ------------------------------------------------------------------ revisions feed
def revisions() -> list[dict]:
    revs = json.loads(REVISIONS.read_text())
    by_id = {p.project_id: p for p in projects()}
    out = []
    for r in revs:
        r = dict(r)
        if r.get("project_id") in by_id:
            now = by_id[r["project_id"]]
            before = now.model_copy(update=r.get("before", {}))
            e_now, e_before = expected_mw(now), expected_mw(before)
            i30 = YEARS.index(2030)
            r["impact"] = dict(expected_grid_mw_2030_before=e_before["grid"][i30], expected_grid_mw_2030_after=e_now["grid"][i30],
                               change_mw_2030=round(e_now["grid"][i30] - e_before["grid"][i30]),
                               p_before=e_before["p_complete"], p_after=e_now["p_complete"],
                               stage_before=STAGES[before.stage]["label"], stage_after=STAGES[now.stage]["label"])
        out.append(r)
    return sorted(out, key=lambda r: r["date"], reverse=True)


# ------------------------------------------------------------------ backtest / validation
@lru_cache(maxsize=1)
def validation() -> dict:
    inv = load_inventory()
    ao = inv["ercot_aggregates"]["approved_vs_observed"]["rows"]
    approved = np.array([r[1] for r in ao], float)
    observed = np.array([r[2] for r in ao], float)
    naive_err = (approved - observed) / observed                # 'all approved load shows up at full size'
    util = ASSUMPTIONS["utilisation"]["value"]
    model_err = (approved * util - observed) / observed        # steady-state utilisation only
    ratio = observed / approved
    due = []
    for p in projects():
        orig = getattr(p, "original_expected_operation", None) or p.expected_energization
        if orig and _yr(orig) <= _yr(AS_OF.isoformat()):
            due.append(dict(project_id=p.project_id, name=p.name, promised=orig, stage_now=STAGES[p.stage]["label"],
                            announced_mw=p.announced_mw, operational_mw=p.operational_mw,
                            on_time=p.stage >= 7 and not getattr(p, "original_expected_operation", None)))
    stalled = [dict(project_id=p.project_id, name=p.name, stage=STAGES[p.stage]["label"]) for p in projects() if p.stage >= 9]
    return dict(
        aggregate=dict(months=[r[0] for r in ao], approved=approved.tolist(), observed=observed.tolist(),
                       observed_over_approved=ratio.round(3).tolist(),
                       naive_mape=round(float(np.mean(np.abs(naive_err))) * 100, 1),
                       utilisation_only_mape=round(float(np.mean(np.abs(model_err))) * 100, 1),
                       note="Naive = every approved MW draws at full size. Utilisation-only = approved x 0.75. Both over-predict because ERCOT counts loads that are still ramping; the ramp term in the project model is meant to close this gap but cannot be tested with these aggregate numbers alone."),
        due_projects=due, stalled=stalled,
        dedupe=dedupe_evaluation(),
        verdict="Not enough labelled project histories exist yet to fit or validate a statistical model (fewer than 25 projects, outcome horizons mostly still open). GridFuture is therefore a documented scenario and evidence tool, not a validated predictor. See RESEARCH_METHODOLOGY.md for the backtest design that would change this.")


@lru_cache(maxsize=1)
def sensitivity() -> list[dict]:
    """How the 2030 probability-weighted grid MW of the named projects moves with each assumption."""
    base = project_forecast()["grid"]["p50"][YEARS.index(2030)]
    rows = []
    for label, kw in [("Shared-risk correlation 0", dict(rho=0.0)), ("Shared-risk correlation 0.6", dict(rho=0.6)),
                      ("All stage probabilities at low end", dict(scale_mode="low")), ("All stage probabilities at high end", dict(scale_mode="high")),
                      ("Extra 1-year delay", dict(extra_delay=1.0))]:
        s = simulate_projects(n=1500, seed=21, **kw)
        rows.append(dict(case=label, grid_mw_2030_p50=float(np.percentile(s["grid"][:, YEARS.index(2030)], 50)), base_p50=base))
    return rows


# ------------------------------------------------------------------ infrastructure opportunities
@lru_cache(maxsize=1)
def opportunities() -> dict:
    inv = load_inventory()
    by_county = {}
    for p in projects():
        if p.in_base_year_demand:
            continue
        e = expected_mw(p)
        c = p.county or "County not published"
        r = by_county.setdefault(c, dict(county=c, projects=[], expected_facility_mw_2030=0.0, expected_grid_mw_2030=0.0, btm_mw_2030=0.0))
        r["projects"].append(p.name)
        r["expected_facility_mw_2030"] += e["facility"][YEARS.index(2030)]
        r["expected_grid_mw_2030"] += e["grid"][YEARS.index(2030)]
        r["btm_mw_2030"] += e["facility"][YEARS.index(2030)] - e["grid"][YEARS.index(2030)]
    rows = sorted(by_county.values(), key=lambda r: -r["expected_facility_mw_2030"])
    for r in rows:
        for k in ("expected_facility_mw_2030", "expected_grid_mw_2030", "btm_mw_2030"):
            r[k] = round(r[k])
        needs = []
        if r["btm_mw_2030"] > 100:
            needs.append("On-site firm generation and fuel supply (behind-the-meter campus)")
        if r["expected_grid_mw_2030"] > 300:
            needs.append("Transmission / substation capacity (aggregate signal, not a verified local constraint)")
            needs.append("Energy storage and flexible-load agreements to cover peak hours")
        if r["expected_grid_mw_2030"] > 800:
            needs.append("New firm or renewable generation under long-term contract")
        r["indicative_needs"] = needs or ["Monitor"]
    reg = regional_forecast()["scenarios"]["probability_weighted"]
    inc = reg["peak_gw"]["2030"] - regional_forecast()["scenarios"]["baseline_no_new_large_load"]["peak_gw"]["2030"]
    return dict(counties=rows, zones=inv["ercot_aggregates"]["rfi_zones_2032"],
                system=dict(new_large_load_peak_gw_2030_p50=round(inc, 1),
                            firm_capacity_need_gw_2030=round(inc * 1.15, 1),
                            note="Firm capacity = new peak x 1.15 planning margin (ASSUMPTION). This is an aggregate regional signal; it does not mean any specific renewable or storage project can serve any specific load."),
                landlight_contract=dict(endpoint="/api/v1/infrastructure/opportunities", version="1", fields=["county", "expected_grid_mw_2030", "btm_mw_2030", "indicative_needs"],
                                        note="Versioned data contract for Landlight to look up candidate counties. No integration is live yet."))


# ------------------------------------------------------------------ public payloads
@lru_cache(maxsize=1)
def project_rows() -> list[dict]:
    return _rows(projects())


def _rows(pool) -> list[dict]:
    out = []
    for p in pool:
        cap, how = capacity_basis(p)
        e = expected_mw(p)
        d = p.model_dump()
        d.update(stage_label=STAGES[p.stage]["label"], capacity_basis_mw=round(cap), capacity_basis_how=how,
                 grid_share=grid_share(p), p_complete=e["p_complete"], expected_facility_mw=dict(zip(map(str, YEARS), e["facility"])),
                 expected_grid_mw=dict(zip(map(str, YEARS), e["grid"])), if_built_mw=dict(zip(map(str, YEARS), e["if_built"])))
        out.append(d)
    return out


@lru_cache(maxsize=1)
def summary() -> dict:
    inv = load_inventory()
    pf = project_forecast()
    rf = regional_forecast()
    rows = project_rows()
    disclosed = [r for r in rows if r["announced_mw"]]
    i30 = YEARS.index(2030)
    return dict(
        as_of=AS_OF.isoformat(), pilot="ERCOT (Texas)", version=inv["meta"]["version"],
        n_projects=len(rows), n_mw_disclosed=len(disclosed), n_excluded=len(inv["excluded"]),
        announced_mw_total=round(sum(r["capacity_basis_mw"] for r in rows if not r["in_base_year_demand"])),
        expected_grid_mw_2030=round(sum(r["expected_grid_mw"]["2030"] for r in rows)),
        project_forecast=pf, regional=rf, stages=STAGES, assumptions=ASSUMPTIONS,
        queue=inv["ercot_aggregates"]["queue_by_status_2026_06_01"], queue_status_model=QUEUE_STATUS,
        audit=inv["ercot_aggregates"]["audit_2026_12_10"], record_peak=inv["ercot_aggregates"]["record_peak"],
        approved_vs_observed=inv["ercot_aggregates"]["approved_vs_observed"],
        headline=dict(
            queue_gw=round(inv["ercot_aggregates"]["queue_by_status_2026_06_01"]["total_mw"] / 1000),
            new_large_load_2030_p50_gw=rf["new_large_load_gw"]["p50"][i30],
            new_large_load_2030_p10_gw=rf["new_large_load_gw"]["p10"][i30],
            new_large_load_2030_p90_gw=rf["new_large_load_gw"]["p90"][i30],
            rfi_2032_gw=184.3, model_2032_p50_gw=rf["new_large_load_gw"]["p50"][-1]),
        regional_history=json.loads(REGIONAL.read_text()))


# ------------------------------------------------------------------ nationwide layer (all US regions)
@lru_cache(maxsize=1)
def load_us() -> dict:
    raw = json.loads(US_INVENTORY.read_text())
    ps = [Project(**p) for p in raw["projects"]]
    ids = [p.project_id for p in ps] + [p.project_id for p in projects()]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate project_id")
    if any(p.iso == "ERCOT" for p in ps):
        raise ValueError("ERCOT projects belong in ercot_inventory.json")
    if set(raw["regions"]) != set(REGIONS):
        raise ValueError("regions in us_inventory.json must match REGIONS")
    raw["_projects"] = ps
    return raw


def us_projects(region: Optional[str] = None) -> list[Project]:
    allp = projects() + load_us()["_projects"]
    return [p for p in allp if region is None or p.iso == region]


def national_duplicate_check() -> dict:
    """Run the same entity resolution over every tracked project in the country; nothing may auto-merge."""
    anns = [dict(id=p.project_id, name=p.name, developer=p.developer, city=p.city, lat=p.lat, lon=p.lon, mw=p.announced_mw) for p in us_projects()]
    res = resolve_duplicates(anns)
    known = {tuple(sorted((p.project_id, p.related_project))) for p in us_projects() if getattr(p, "related_project", None)}
    split = [m for m in res["merged"] if tuple(sorted((m["a"], m["b"]))) in known]
    return dict(n=len(anns), merged=[m for m in res["merged"] if m not in split], known_phases=split, review=res["review"])


@lru_cache(maxsize=2)
def national(seed=21, n=1500) -> dict:
    """Every US region: observed demand, the operators' own forecasts, reported pipelines, and named projects
    run through the same stage-based model. Outside ERCOT the named-project total is a floor, not a forecast."""
    us = load_us()
    sim = simulate_projects(n=n, seed=seed, pool=us_projects(), by_region=True)
    i30 = YEARS.index(2030)
    rows, tot_ann = [], np.zeros(len(YEARS))
    for r in REGIONS:
        meta = us["regions"][r]
        ps = us_projects(r)
        ann = np.zeros(len(YEARS))
        for p in ps:
            if not p.in_base_year_demand:
                ann += _announced_profile(p) * grid_share(p)
        tot_ann += ann
        full = [h for h in meta["eia930"] if h["hours"] >= 8700]
        last = full[-1] if full else None
        arr = sim["by_region"].get(r)
        named = dict(n_projects=len(ps), n_mw_disclosed=sum(p.announced_mw is not None for p in ps),
                     n_behind_meter=sum(grid_share(p) < 1 for p in ps),
                     grid_mw=_bands(arr) if arr is not None else None, announced_grid_mw=ann.round(0).tolist())
        row = dict(id=r, label=meta["label"], states=meta["states"], evidence_level=meta["evidence_level"], evidence_note=meta["evidence_note"],
                   balancing_authorities=meta["balancing_authorities"], eia930=meta["eia930"], eia930_note=meta.get("eia930_note"),
                   last_full_year=last, official=meta["official"], pipelines=meta["pipelines"], named=named,
                   named_p50_2030_mw=named["grid_mw"]["p50"][i30] if arr is not None else 0)
        if r == "ERCOT":
            rf = regional_forecast()
            row["queue_model"] = dict(note="ERCOT only: the whole large-load queue converted by status (see ERCOT deep dive).",
                                      new_large_load_gw=rf["new_large_load_gw"], years=rf["years"])
        rows.append(row)
    total = _bands(sim["grid"])
    return dict(as_of=AS_OF.isoformat(), version=us["meta"]["version"], years=YEARS, regions=rows, meta=us["meta"],
                evidence_levels=EVIDENCE_LEVELS, total_named_grid_mw=total, total_announced_grid_mw=tot_ann.round(0).tolist(),
                n_projects=len(us_projects()), duplicates=national_duplicate_check(),
                caveats=["Named-project totals cover only projects with a public source. They are a floor for each region, not a regional forecast.",
                         "Utility pipelines and queues are shown as reported and are not added together: the same project often applies to several utilities.",
                         "Operator forecasts use different definitions (summer peak, coincident peak, added load). Each is labelled with its own metric and source.",
                         "Stage probabilities are assumptions, the same in every region. They are not validated outside ERCOT."])


@lru_cache(maxsize=1)
def us_project_rows() -> list[dict]:
    return _rows(us_projects())
