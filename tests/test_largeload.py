"""Tests for the US large-load module (all regions; ERCOT in depth). Run: python -m pytest -q tests"""

import numpy as np
import pytest

from gridfuture import largeload as L


def test_inventory_validates_and_every_project_has_evidence():
    ps = L.projects()
    assert len(ps) >= 20
    assert all(p.evidence for p in ps)
    assert len({p.project_id for p in ps}) == len(ps)


def test_undisclosed_mw_counts_as_zero_never_from_dollars():
    for p in L.projects():
        cap, how = L.capacity_basis(p)
        if p.announced_mw is None:
            assert cap == 0 and "not disclosed" in how
            assert not L.project_profile(p).any()


def test_it_mw_is_scaled_by_pue_and_flagged():
    meta = next(p for p in L.projects() if p.project_id == "ERCOT-LL-0005")   # Meta Temple, IT MW
    cap, how = L.capacity_basis(meta, pue=1.3)
    assert cap == pytest.approx(178 * 1.3) and "PUE" in how


def test_behind_the_meter_is_not_grid_demand():
    pecos = next(p for p in L.projects() if p.project_id == "ERCOT-LL-0013")
    assert L.grid_share(pecos) == 0.0
    e = L.expected_mw(pecos)
    assert sum(e["grid"]) == 0 and sum(e["facility"]) >= 0


def test_existing_loads_not_added_as_growth():
    base_ids = {p.project_id for p in L.projects() if p.in_base_year_demand}
    sim = L.simulate_projects(n=50, seed=1, only=base_ids)
    assert sim["grid"].sum() == 0


def test_bands_are_ordered_and_reproducible():
    a = L.simulate_projects(n=200, seed=3)
    b = L.simulate_projects(n=200, seed=3)
    assert np.array_equal(a["grid"], b["grid"])
    q = np.percentile(a["grid"], [10, 50, 90], axis=0)
    assert (q[0] <= q[1]).all() and (q[1] <= q[2]).all()


def test_regional_forecast_keeps_units_and_avoids_double_counting():
    r = L.regional_forecast()["scenarios"]
    pw, base = r["probability_weighted"], r["baseline_no_new_large_load"]
    # 2026: already-energized large loads are inside the observed peak, so the model adds ~nothing
    assert abs(pw["peak_gw"]["2026"] - base["peak_gw"]["2026"]) < 1.0
    for y in pw["peak_gw"]:
        assert pw["p10"][y] <= pw["peak_gw"][y] <= pw["p90"][y]
        assert pw["peak_gw"][y] >= base["peak_gw"][y] - 1e-9
    # energy and peak are different quantities with different magnitudes
    assert pw["twh"]["2030"] > 300 and pw["peak_gw"]["2030"] < 300


def test_probability_weighted_is_below_announced():
    r = L.regional_forecast()["scenarios"]
    assert r["probability_weighted"]["peak_gw"]["2032"] < r["announced"]["peak_gw"]["2032"] < r["utility_reported"]["peak_gw"]["2032"]


def test_dedupe_separates_different_tenants_on_same_campus_town():
    anns = {a["id"]: a for a in L.load_inventory()["announcements"]}
    s = L.pair_score(anns["A01"], anns["A03"])        # Stargate Abilene vs Microsoft expansion, both Crusoe/Abilene
    assert s["score"] <= 0.70 and s["name_conflict"]
    assert L.pair_score(anns["A04"], anns["A05"])["score"] >= 0.72   # same Shackelford campus, two sources


def test_dedupe_quality_floor():
    d = L.dedupe_evaluation()
    assert d["pairwise_recall"] >= 0.9 and d["pairwise_precision"] >= 0.8


def test_revisions_have_evidence_and_impacts():
    revs = L.revisions()
    assert revs and all(r["evidence"] for r in revs)
    poolside = next(r for r in revs if r.get("project_id") == "ERCOT-LL-0014")
    assert poolside["impact"]["change_mw_2030"] < 0


def test_api_v1_endpoints():
    from fastapi.testclient import TestClient
    from gridfuture.api import app
    c = TestClient(app)
    assert c.get("/api/v1/health").json()["status"] == "ok"
    rows = c.get("/api/v1/large-load/projects", params={"sector": "semiconductor"}).json()
    assert rows and all(r["sector"] == "semiconductor" for r in rows)
    assert c.get("/api/v1/projects/evidence", params={"project_id": "NOPE"}).status_code == 404
    assert "counties" in c.get("/api/v1/infrastructure/opportunities").json()


# ------------------------------------------------------------------ nationwide
def test_us_inventory_covers_every_region_with_sources():
    us = L.load_us()
    assert set(us["regions"]) == set(L.REGIONS) and len(L.REGIONS) == 11
    for name, r in us["regions"].items():
        assert r["evidence_level"] in L.EVIDENCE_LEVELS
        assert r["official"], name
        assert all(o["source"]["url"].startswith("https://") for o in r["official"])
        assert all(p["source"]["url"].startswith("https://") for p in r["pipelines"])
        assert sum(h["hours"] >= 8700 for h in r["eia930"]) >= 9, name
    assert all(p.evidence and p.iso != "ERCOT" for p in us["_projects"])
    assert len(L.us_projects()) == len(L.projects()) + len(us["_projects"])


def test_us_projects_without_mw_add_nothing():
    for p in L.us_projects():
        if p.announced_mw is None:
            assert L.capacity_basis(p)[0] == 0
            assert not L.project_profile(p, full=True).any()


def test_regional_history_has_no_implausible_peak_jumps():
    for r in L.load_us()["regions"].values():
        full = [h for h in r["eia930"] if h["hours"] >= 8700 and h["peak_gw"]]
        for a, b in zip(full, full[1:]):
            assert b["peak_gw"] / a["peak_gw"] < 1.25, (r["label"], a, b)


def test_national_duplicate_check_merges_nothing_silently():
    d = L.national_duplicate_check()
    assert d["merged"] == []
    assert {tuple(sorted((m["a"], m["b"]))) for m in d["known_phases"]} == {("ERCOT-LL-0006", "ERCOT-LL-0007"), ("SW-LL-0002", "SW-LL-0003")}
    assert all(r["km"] is None or r["km"] <= 100 for r in d["review"])


def test_national_bands_ordered_and_below_announced():
    n = L.national()
    t = n["total_named_grid_mw"]
    assert all(a <= b <= c for a, b, c in zip(t["p10"], t["p50"], t["p90"]))
    assert all(p <= a + 1 for p, a in zip(t["p50"], n["total_announced_grid_mw"]))
    by = {r["id"]: r for r in n["regions"]}
    assert by["Florida"]["named"]["grid_mw"] is None and by["ISO-NE"]["named"]["grid_mw"] is None
    assert "queue_model" in by["ERCOT"] and "queue_model" not in by["PJM"]


def test_api_national_endpoints():
    from fastapi.testclient import TestClient
    from gridfuture.api import app
    c = TestClient(app)
    s = c.get("/api/v1/national/summary").json()
    assert len(s["regions"]) == 11
    rows = c.get("/api/v1/national/projects", params={"region": "MISO"}).json()
    assert rows and all(r["iso"] == "MISO" for r in rows)
    assert c.get("/api/v1/national/projects", params={"region": "Atlantis"}).status_code == 404
    assert c.get("/geo/us_states.geojson").status_code == 200
