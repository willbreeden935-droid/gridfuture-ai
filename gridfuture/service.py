"""Read-side logic behind the website: queries, live simulations, explanations,
opportunity scoring and the corporate value calculator.

Rule: numbers come from the database or from re-running the numerical engines.
Text is assembled from those numbers by templates -- nothing here invents a figure.
"""
import json
import math
from functools import lru_cache

import duckdb
import numpy as np
import pandas as pd

from . import mix as M
from . import optimize as O
from .config import (BASE_LEVERS, CLEAN, DB_PATH, FORECAST_END, PROCESSED, ROOT, SCENARIOS, TECH_LABEL, TECHS,
                     levers_for)

SNAP = ROOT / "data" / "snapshots"
KINDS = {
    "OBSERVED": "Reported by the data source for a past year.",
    "ESTIMATE": "A projection or estimate made by a third party (e.g. World Bank population, IMF growth).",
    "MODEL": "Calculated by GridFuture's forecasting engines.",
    "ASSUMPTION": "A value we chose and state openly; you can change many of these in the Simulator.",
    "SCENARIO": "A 'what if' result, not a prediction.",
}
SRC = {
    "ember": dict(id="ember_yearly", name="Ember Yearly Electricity Data", url="https://ember-energy.org/data/yearly-electricity-data/"),
    "wb": dict(id="wb_wdi", name="World Bank World Development Indicators", url="https://data.worldbank.org/"),
    "wbpop": dict(id="wb_pop_proj", name="World Bank Population Estimates and Projections", url="https://databank.worldbank.org/source/population-estimates-and-projections"),
    "imf": dict(id="owid_gdp_growth", name="IMF World Economic Outlook growth projections (via Our World in Data)", url="https://ourworldindata.org/grapher/real-gdp-growth"),
    "cckp": dict(id="wb_cckp", name="World Bank Climate Change Knowledge Portal (CMIP6)", url="https://climateknowledgeportal.worldbank.org/"),
    "atb": dict(id="nrel_atb", name="NREL Annual Technology Baseline 2024", url="https://atb.nrel.gov/"),
    "pink": dict(id="wb_pink_sheet", name="World Bank Commodity Price Data", url="https://www.worldbank.org/en/research/commodity-markets"),
    "eia": dict(id="eia_860m", name="US EIA Form 860M generator inventory", url="https://www.eia.gov/electricity/data/eia860m/"),
    "irena": dict(id="owid_lcoe", name="IRENA levelised costs (via Our World in Data)", url="https://ourworldindata.org/grapher/levelized-cost-of-energy"),
}


def J(o):
    """Make anything JSON-safe (numpy types, NaN -> null)."""
    if isinstance(o, dict):
        return {str(k): J(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [J(v) for v in o]
    if isinstance(o, pd.DataFrame):
        return J(o.to_dict("records"))
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        f = float(o)
        return None if (math.isnan(f) or math.isinf(f)) else f
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, np.ndarray):
        return J(o.tolist())
    if isinstance(o, pd.Timestamp):
        return o.isoformat()
    return o


def q(sql, params=None):
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        return con.execute(sql, params or []).df()
    finally:
        con.close()


def _mtime():
    return DB_PATH.stat().st_mtime


@lru_cache(maxsize=2)
def _engine(mtime):
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        states = M.prepare_states(con)
        costs = O.cost_inputs(con)
        f = con.sql("select iso3, year, demand_twh from fc_demand_methods where method='ensemble' order by iso3, year").df()
        base = {iso: d.demand_twh.values for iso, d in f.groupby("iso3")}
        iv = con.sql("select * from demand_intervals").df().set_index("h")
        cn = con.sql("select * from countries").df()
    finally:
        con.close()
    states = {k: v for k, v in states.items() if k in base and len(base[k]) == FORECAST_END - v["T"]}
    return dict(states=states, costs=costs, base=base, intervals=iv, countries=cn)


def engine():
    return _engine(_mtime())


def adjustments():
    from .run_models import load_adjustments
    return load_adjustments()


def scope_isos(scope):
    e = engine()
    cn = e["countries"]
    if scope in (None, "", "WORLD"):
        return list(e["states"])
    if scope in e["states"]:
        return [scope]
    return [i for i in cn[cn.region == scope].iso3 if i in e["states"]]


# ------------------------------------------------------------------ meta / overview
def meta():
    e = engine()
    fm = q("select * from fc_meta")
    cn = e["countries"].merge(fm, on="iso3", how="left")
    cn["has_forecast"] = cn.iso3.isin(e["states"])
    val = json.loads((PROCESSED / "validation.json").read_text())
    return J(dict(
        scenarios=[dict(id=k, name=v["name"], plain=v["plain"], levers=levers_for(k)) for k, v in SCENARIOS.items()],
        base_levers=BASE_LEVERS, techs=[dict(id=t, label=TECH_LABEL[t], clean=t in CLEAN) for t in TECHS],
        countries=cn[["iso3", "name", "region", "continent", "has_forecast", "last_obs_year"]].sort_values("name"),
        regions=sorted(cn.region.dropna().unique().tolist()), kinds=KINDS, coverage=val["coverage"], run_at=val["run_at"],
        not_forecast=cn[~cn.has_forecast].name.tolist(), forecast_end=FORECAST_END))


def _combined(scenario, isos):
    """Observed history joined to the forecast, per country (they never overlap)."""
    ph = ",".join("?" * len(isos))
    tech = q(f"""select year, tech, sum(gen_twh) gen, sum(cap_gw) cap from (
                   select iso3, year, tech, gen_twh, cap_gw from elec_hist where iso3 in ({ph}) and year>=2000
                   union all select iso3, year, tech, gen_twh, cap_gw from fc_tech where scenario=? and iso3 in ({ph}))
                 group by 1,2 order by 1,2""", isos + [scenario] + isos)
    yr = q(f"""select year, sum(demand_twh) demand, sum(lo) lo, sum(hi) hi, sum(emis) emissions, sum(gen) generation,
                      count(*) n, sum(obs) n_obs from (
                 select iso3, year, demand_twh, demand_twh lo, demand_twh hi, emissions_mt emis, total_gen_twh gen, 1 obs
                   from country_year where iso3 in ({ph}) and year>=2000
                 union all select iso3, year, demand_twh, demand_lo, demand_hi, emissions_mt, generation_twh, 0
                   from fc_year where scenario=? and iso3 in ({ph}))
               group by 1 order by 1""", isos + [scenario] + isos)
    return tech, yr


def series_payload(tech, yr):
    years = sorted(yr.year.unique().tolist())
    piv = tech.pivot_table(index="year", columns="tech", values="gen", aggfunc="sum").reindex(years).reindex(columns=TECHS).fillna(0)
    cap = tech.pivot_table(index="year", columns="tech", values="cap", aggfunc="sum").reindex(years).reindex(columns=TECHS)
    y = yr.set_index("year").reindex(years)
    tot = piv.sum(axis=1)
    return dict(years=years, gen={t: piv[t].round(3).tolist() for t in TECHS},
                cap={t: cap[t].round(3).tolist() for t in TECHS},
                demand=y.demand.round(3).tolist(), demand_lo=y.lo.round(3).tolist(), demand_hi=y.hi.round(3).tolist(),
                emissions=y.emissions.round(3).tolist(),
                intensity=(y.emissions / y.generation * 1000).round(1).tolist(),
                clean_share=(piv[CLEAN].sum(axis=1) / tot.replace(0, np.nan) * 100).round(2).tolist(),
                observed_share=(y.n_obs / y.n).round(3).tolist())


def overview(scenario="current_policies", scope="WORLD"):
    isos = scope_isos(scope)
    tech, yr = _combined(scenario, isos)
    ph = ",".join("?" * len(isos))
    mp = q(f"""select f.iso3, f.year, f.demand_twh, f.clean_share*100 clean_share, f.intensity_g_kwh, m.last_obs_twh, m.last_obs_year
               from fc_year f join fc_meta m using (iso3)
               where scenario=? and year in (2030,2035,2040,2050) and f.iso3 in ({ph})""", [scenario] + isos)
    mp["growth_pct_yr"] = ((mp.demand_twh / mp.last_obs_twh) ** (1 / (mp.year - mp.last_obs_year)) - 1) * 100
    now = q(f"""select c.iso3, c.year, c.demand_twh, c.intensity_g_kwh from country_year c join fc_meta m
                on c.iso3=m.iso3 and c.year=m.last_obs_year where c.iso3 in ({ph})""", isos)
    names = engine()["countries"].set_index("iso3").name
    m35 = mp[mp.year == 2035].copy()
    m35["name"] = m35.iso3.map(names)
    m35["added_twh"] = m35.demand_twh - m35.last_obs_twh
    big = m35[m35.last_obs_twh >= 5]
    return J(dict(scope=scope, scenario=scenario, n_countries=len(isos), series=series_payload(tech, yr),
                  map=mp[["iso3", "year", "demand_twh", "clean_share", "intensity_g_kwh", "growth_pct_yr"]],
                  map_now=now,
                  movers=dict(fastest=big.nlargest(10, "growth_pct_yr")[["iso3", "name", "growth_pct_yr", "added_twh", "demand_twh"]],
                              largest=m35.nlargest(10, "added_twh")[["iso3", "name", "growth_pct_yr", "added_twh", "demand_twh"]])))


# ------------------------------------------------------------------ country
def country(iso, scenario="current_policies"):
    e = engine()
    if iso not in e["states"]:
        row = e["countries"][e["countries"].iso3 == iso]
        return J(dict(iso3=iso, name=row.name.iloc[0] if len(row) else iso, has_forecast=False,
                      reason="Too little reported history (fewer than 8 years of demand data) to forecast responsibly."))
    s = e["states"][iso]
    tech, yr = _combined(scenario, [iso])
    methods = q("select year, method, demand_twh from fc_demand_methods where iso3=?", [iso])
    parts = q("""select year, d_statistical, d_electrification, d_data_centres, d_cooling, d_approved_events,
                        curtailed_twh, vre_share*100 vre_share, vre_cap_binding, peak_gw_est
                 from fc_year where scenario=? and iso3=? order by year""", [scenario, iso])
    lp_t = q("select year, tech, gen_twh, cap_gw, new_gw from lp_tech where scenario=? and iso3=?", [scenario, iso])
    lp_y = q("select * from lp_year where scenario=? and iso3=?", [scenario, iso])
    for col in ("marginal_by_block", "binding"):
        lp_y[col] = lp_y[col].map(lambda v: json.loads(v) if isinstance(v, str) else None)
    monthly = q("select cast(date as varchar) as date, tech, gen_twh from monthly where iso3=? and cast(date as varchar) >= '2023-01-01' order by 1", [iso])
    rng = q("""select scenario, year, demand_twh, clean_share*100 clean_share, emissions_mt, intensity_g_kwh
               from fc_year where iso3=? and year in (2030,2035,2050)""", [iso])
    drv = q("select year, population, gdp_ppp, gdp_kind from drivers where iso3=? and year>=2000", [iso])
    fm = q("select * from fc_meta where iso3=?", [iso]).iloc[0]
    notes = []
    if not s["cap_observed"]:
        notes.append("Installed capacity is not reported for this country; capacity figures are estimated from generation.")
    if not bool(fm.has_gdp_projection):
        notes.append("No IMF growth projection is available; income per person is ASSUMED to grow 1.5% a year.")
    if s["T"] < 2024:
        notes.append(f"The most recent complete data year is {s['T']}.")
    if s["demand_T"] < 1:
        notes.append("Very small system (under 1 TWh): percentage changes can look extreme.")
    return J(dict(iso3=iso, name=s["name"], region=s["region"], has_forecast=True, last_obs_year=s["T"], scenario=scenario,
                  series=series_payload(tech, yr), methods=methods, parts=parts, lp_tech=lp_t, lp_year=lp_y,
                  monthly=monthly, scenario_range=rng, drivers=drv, notes=notes, capacity_factors=s["cf"],
                  income_group=s["income"], gen_ratio=s["gen_ratio"],
                  sources=[SRC["ember"], SRC["wb"], SRC["wbpop"], SRC["imf"], SRC["cckp"], SRC["atb"], SRC["pink"]]))


# ------------------------------------------------------------------ technology
LCOE_COL = {"solar": ["solar_photovoltaic", "concentrated_solar_power"], "wind": ["onshore_wind", "offshore_wind"],
            "hydro": ["hydropower"], "bioenergy": ["bioenergy"], "other_renewables": ["geothermal"]}


def technology(tech, scenario="current_policies"):
    e = engine()
    names = e["countries"].set_index("iso3").name
    out = dict(tech=tech, scenario=scenario)
    if tech == "storage":
        lp = q("select scenario, year, sum(battery_gw) battery_gw from lp_year where status='optimal' group by 1,2 order by 1,2")
        top = q("""select iso3, battery_gw from lp_year where scenario=? and year=2050 and status='optimal'
                   order by battery_gw desc limit 15""", [scenario])
        top["name"] = top.iso3.map(names)
        pipe = q("select planned_year, projects, announced_mw, expected_mw from real_pipeline where tech='storage' order by 1")
        cost = q("select year, metric, value from atb_costs where tech='battery' and scenario='Moderate' and metric='CAPEX' order by year")
        out.update(label="Battery storage", lp_world=lp, top=top, us_pipeline=pipe, cost=cost,
                   notes=["Storage is modelled separately from generation: it moves electricity in time and loses about 15% on the way.",
                          "Global observed storage capacity by country is not in the connected free datasets, so no history is shown.",
                          "Battery figures are from the least-cost engine (what would be cheapest), not a forecast of what will be built.",
                          "Pumped-hydro and hydrogen storage are not modelled in this version."],
                   sources=[SRC["atb"], SRC["eia"]])
        return J(out)
    ser = q("""select year, sum(gen_twh) gen, sum(cap_gw) cap from (
                 select iso3, year, gen_twh, cap_gw from elec_hist where tech=? and year>=2000
                 union all select iso3, year, gen_twh, cap_gw from fc_tech where scenario=? and tech=?)
               group by 1 order by 1""", [tech, scenario, tech])
    tot = q("""select year, sum(gen_twh) gen from (
                 select year, gen_twh from elec_hist where year>=2000
                 union all select year, gen_twh from fc_tech where scenario=?) group by 1 order by 1""", [scenario])
    ser = ser.merge(tot, on="year", suffixes=("", "_all"))
    ser["share"] = ser.gen / ser.gen_all * 100
    sc = q("""select scenario, year, sum(gen_twh) gen from fc_tech where tech=? and year in (2030,2035,2040,2050)
              group by 1,2 order by 1,2""", [tech])
    cty = q("""select f.iso3, f.gen_twh g2035, h.gen_twh g_now, h.year y_now from fc_tech f
               join fc_meta m using (iso3) join elec_hist h on h.iso3=f.iso3 and h.tech=f.tech and h.year=m.last_obs_year
               where f.scenario=? and f.tech=? and f.year=2035""", [scenario, tech])
    cty["name"] = cty.iso3.map(names)
    cty["added"] = cty.g2035 - cty.g_now
    cfs = pd.DataFrame([dict(iso3=k, name=v["name"], cf=v["cf"][tech] * 100, gen=v["gen_T"][tech])
                        for k, v in e["states"].items() if v["cap_observed"] and v["gen_T"][tech] > 0.5])
    lcoe = q("select year, tech as series, lcoe_usd_kwh*1000 usd_mwh from lcoe where entity='World' order by year")
    lcoe = lcoe[lcoe.series.isin(LCOE_COL.get(tech, []))]
    atb = q("select scenario, year, metric, value from atb_costs where tech=? and metric='CAPEX' order by year", [tech])
    lpw = q("""select scenario, year, sum(gen_twh) gen from lp_tech where tech=? group by 1,2 order by 1,2""", [tech])
    out.update(label=TECH_LABEL[tech], series=ser, by_scenario=sc, top_now=cty.nlargest(12, "g_now"),
               top_added=cty.nlargest(12, "added"), best_cf=cfs.nlargest(12, "cf") if len(cfs) else [],
               lcoe=lcoe, capex=atb, least_cost=lpw,
               sources=[SRC["ember"], SRC["irena"], SRC["atb"]])
    return J(out)


# ------------------------------------------------------------------ live simulation
LEVER_INFO = {
    "demand_mult": ("Demand growth", "Scales how fast demand grows beyond today. 1.0 = central forecast; 1.2 = 20% more growth."),
    "dc_twh_2035": ("Extra AI / data-centre demand", "Extra world data-centre electricity by 2035 (TWh), shared out by each country's size."),
    "ev_heat_mult": ("Electric vehicles & heating", "How strongly transport and heating switch to electricity. 1.0 = central assumption."),
    "solar_wind_cost": ("Solar, wind & battery cost", "1.0 = central cost path. 0.75 = 25% cheaper, which speeds up building."),
    "fossil_price": ("Gas & coal prices", "1.0 = recent 10-year average. 2.0 = fuel twice as expensive."),
    "carbon_price": ("Carbon price", "Charge per tonne of CO2 ($). Pushes coal out and clean power in."),
    "nuclear_mult": ("Nuclear build-out", "1.0 = continue recent trend. 3.0 = three times faster growth where nuclear already exists."),
    "build_mult": ("Grid & transmission build speed", "How fast new solar and wind can connect. Below 1 = bottlenecks; above 1 = faster grid expansion."),
    "delay_years": ("Renewable project delays", "Years of delay before new solar and wind additions start arriving."),
    "vre_cap": ("Grid limit on solar + wind", "Largest share of generation that solar plus wind may supply. 0.70 = central assumption."),
    "climate": ("Climate", "ssp245 = middle-of-the-road warming; ssp585 = hot world with more air-conditioning demand."),
}


def _run(isos, lv, with_parts=False):
    e = engine()
    adj = adjustments()
    T, Y = [], []
    for iso in isos:
        s = e["states"][iso]
        tr, yr = M.project(s, e["base"][iso], lv, adj.get(iso), vre_cap=lv.get("vre_cap"))
        T += tr
        Y += yr
    T = pd.DataFrame(T, columns=["iso3", "year", "tech", "gen", "cap"])
    return T, pd.DataFrame(Y)


def _summ(T, Y, year):
    y = Y[Y.year == year]
    g = T[T.year == year].groupby("tech").gen.sum()
    tot = g.sum()
    return dict(demand_twh=float(y.demand_twh.sum()), emissions_mt=float(y.emissions_mt.sum()),
                clean_share=float(g[CLEAN].sum() / tot * 100) if tot else None,
                **{f"gen_{t}": float(g.get(t, 0.0)) for t in TECHS})


def simulate(scope, levers, with_lp=True):
    isos = scope_isos(scope)
    lv = dict(BASE_LEVERS)
    lv.update({k: v for k, v in (levers or {}).items() if k in BASE_LEVERS or k == "vre_cap"})
    base_lv = dict(BASE_LEVERS)
    T, Y = _run(isos, lv)
    Tb, Yb = _run(isos, base_lv)

    def ser(T, Y):
        yrs = sorted(Y.year.unique().tolist())
        yrs = [y for y in yrs if y >= 2026]
        p = T.pivot_table(index="year", columns="tech", values="gen", aggfunc="sum").reindex(yrs).reindex(columns=TECHS).fillna(0)
        yy = Y.groupby("year")[["demand_twh", "emissions_mt"]].sum().reindex(yrs)
        return dict(years=yrs, gen={t: p[t].round(2).tolist() for t in TECHS}, demand=yy.demand_twh.round(2).tolist(),
                    emissions=yy.emissions_mt.round(2).tolist(),
                    clean_share=(p[CLEAN].sum(axis=1) / p.sum(axis=1) * 100).round(2).tolist())
    effects = []
    for k, v in lv.items():
        if k in base_lv and v != base_lv[k]:
            one = dict(base_lv); one[k] = v
            T1, Y1 = _run(isos, one)
            row = dict(lever=k, name=LEVER_INFO[k][0], how=LEVER_INFO[k][1], value=v, central=base_lv[k])
            for yr_ in (2035, 2050):
                a, b = _summ(T1, Y1, yr_), _summ(Tb, Yb, yr_)
                row[f"d_demand_{yr_}"] = a["demand_twh"] - b["demand_twh"]
                row[f"d_clean_{yr_}"] = a["clean_share"] - b["clean_share"]
                row[f"d_emissions_{yr_}"] = a["emissions_mt"] - b["emissions_mt"]
            effects.append(row)
    out = dict(scope=scope, levers=lv, result=ser(T, Y), baseline=ser(Tb, Yb), effects=effects,
               summary={str(y): dict(result=_summ(T, Y, y), baseline=_summ(Tb, Yb, y)) for y in (2030, 2035, 2050)},
               note="Effects are measured one lever at a time against the central case; combined effects can interact.")
    if with_lp and len(isos) == 1:
        e = engine()
        s = e["states"][isos[0]]
        lp = []
        for y in (2030, 2040, 2050):
            d = float(Y[(Y.year == y)].demand_twh.iloc[0])
            r = O.solve(s, d, y, lv, e["costs"])
            if r:
                lp.append(dict(year=y, gen=r["gen"], battery_gw=r["battery_gw"], new_gw=r["new_gw"],
                               marginal_cost_usd_mwh=r["marginal_cost_usd_mwh"], system_cost_usd_mwh=r["system_cost_usd_mwh"],
                               emissions_mt=r["emissions_mt"], binding=r["binding"]))
        out["least_cost"] = lp
    return J(out)


# ------------------------------------------------------------------ explanations
PERTURB = [
    ("demand_mult", 0.8, 1.2, "Demand growth 20% lower / higher"),
    ("solar_wind_cost", 1.25, 0.75, "Solar & wind 25% dearer / cheaper"),
    ("build_mult", 0.6, 1.4, "Grid build speed 40% slower / faster"),
    ("fossil_price", 0.5, 2.0, "Fuel prices halved / doubled"),
    ("carbon_price", 0.0, 75.0, "Carbon price $0 / $75 per tonne"),
    ("ev_heat_mult", 0.5, 1.5, "Electrification 50% weaker / stronger"),
    ("dc_twh_2035", 0.0, 1000.0, "No extra / +1,000 TWh world data-centre demand"),
    ("nuclear_mult", 1.0, 3.0, "Nuclear trend / three times faster"),
    ("delay_years", 0.0, 3.0, "No delay / 3-year project delays"),
    ("climate", "ssp245", "ssp585", "Central / hot climate"),
]
TARGETS = {"demand": ("Electricity demand", "TWh"), "emissions": ("Power-sector emissions", "MtCO2e"),
           "clean_share": ("Clean electricity share", "%"), **{t: (f"{TECH_LABEL[t]} generation", "TWh") for t in TECHS}}


def _target_value(T, Y, target, year):
    s = _summ(T, Y, year)
    return {"demand": s["demand_twh"], "emissions": s["emissions_mt"], "clean_share": s["clean_share"]}.get(target, s.get(f"gen_{target}"))


def sensitivity(iso, target, year, scenario="current_policies"):
    lv0 = levers_for(scenario)
    T0, Y0 = _run([iso], lv0)
    v0 = _target_value(T0, Y0, target, year)
    rows = []
    for k, lo, hi, label in PERTURB:
        vals = []
        for v in (lo, hi):
            lv = dict(lv0); lv[k] = v
            T1, Y1 = _run([iso], lv)
            vals.append(_target_value(T1, Y1, target, year) - v0)
        rows.append(dict(lever=k, label=label, low=vals[0], high=vals[1], swing=abs(vals[1] - vals[0])))
    rows.sort(key=lambda r: -r["swing"])
    return v0, rows


def _tech_attribution(iso, tech, year, scenario):
    """Sequential counterfactuals for solar/wind: switch model components on one at a time."""
    e = engine()
    s, lv, base, adj = e["states"][iso], levers_for(scenario), e["base"][iso], adjustments().get(iso)

    def val(state, params, cap):
        tr, _ = M.project(state, base, lv, adj, vre_cap=cap, params=params)
        return next(g for (_i, y, t, g, _c) in tr if y == year and t == tech)
    s_nonorm = dict(s, norm_inc={"solar": 0.0, "wind": 0.0})
    v_now = s["gen_T"][tech]
    v0 = val(s_nonorm, {"additions_growth0": 0.0}, 10.0)
    v1 = val(s, {"additions_growth0": 0.0}, 10.0)
    v2 = val(s, None, 10.0)
    v3 = val(s, None, lv.get("vre_cap"))
    return [
        dict(factor="This country's own recent building pace continues", contribution=v0 - v_now,
             detail=f"Recent additions of about {s['inc'][tech]:.1f} TWh a year (observed, last 3 years) simply continue."),
        dict(factor="Catch-up to what neighbours are already doing", contribution=v1 - v0,
             detail="Where a country has built little, it is assumed to at least match the typical pace in its region (observed regional median)."),
        dict(factor="Faster building as costs fall" + (" and scenario settings" if scenario != "current_policies" else ""),
             contribution=v2 - v1, detail="Yearly additions are assumed to grow 8% in the first year, with that growth fading over time (ASSUMPTION), adjusted by scenario levers."),
        dict(factor="Grid limit on variable power", contribution=v3 - v2,
             detail="Solar plus wind are capped at 70% of generation (ASSUMPTION) and surplus output is curtailed."),
    ], v3


def explain(iso, target="demand", year=2035, scenario="current_policies"):
    e = engine()
    if iso not in e["states"]:
        return dict(error="No forecast for this country.")
    s = e["states"][iso]
    name, unit = TARGETS[target]
    lv = levers_for(scenario)
    T, Y = _run([iso], lv)
    y = Y[Y.year == year].iloc[0]
    value, sens = sensitivity(iso, target, year, scenario)
    now_year = s["T"]
    now = {"demand": s["demand_T"], "clean_share": sum(s["gen_T"][t] for t in CLEAN) / max(sum(s["gen_T"].values()), 1e-9) * 100,
           "emissions": sum(s["gen_T"][t] * s["ef"][t] for t in TECHS) / 1000}.get(target, s["gen_T"].get(target))
    rng = q("select scenario, year, demand_twh, emissions_mt, clean_share*100 clean_share from fc_year where iso3=? and year=?", [iso, year])
    trng = q("select scenario, tech, gen_twh from fc_tech where iso3=? and year=?", [iso, year])
    if target in TECHS:
        alt = trng[trng.tech == target].set_index("scenario").gen_twh
    else:
        alt = rng.set_index("scenario")[{"demand": "demand_twh", "emissions": "emissions_mt", "clean_share": "clean_share"}[target]]
    alt_rows = [dict(scenario=SCENARIOS[k]["name"], value=float(v)) for k, v in alt.items()]
    factors, method, assumptions, sources, uncertainty = [], "", [], [SRC["ember"]], {}
    causal_note = ("These contributions come from the model's own structure (switching parts of the calculation on and off). "
                   "They describe how the MODEL reaches its number; they are not proof of real-world cause and effect.")
    if target == "demand":
        d = q("select year, population from drivers where iso3=? and year in (?,?)", [iso, now_year, year]).set_index("year").population
        pop_eff = float(np.log(d[year] / d[now_year])) if len(d) == 2 else 0.0
        stat = float(y.d_statistical)
        tot_log = float(np.log(stat / s["demand_T"])) if stat > 0 else 0.0
        chg = stat - s["demand_T"]
        pop_c = chg * (pop_eff / tot_log) if abs(tot_log) > 1e-9 else 0.0
        factors = [
            dict(factor="More (or fewer) people", contribution=pop_c, kind="MODEL",
                 detail=f"Population changes from {d.get(now_year, float('nan'))/1e6:.1f}M to {d.get(year, float('nan'))/1e6:.1f}M (World Bank projection)."),
            dict(factor="Each person using more (or less) electricity", contribution=chg - pop_c, kind="MODEL",
                 detail="Driven mainly by income growth: as people get richer they use more electricity, but the effect fades in rich countries."),
            dict(factor="Electric vehicles and electric heating", contribution=float(y.d_electrification), kind="ASSUMPTION",
                 detail=f"Assumed to add {M.A['ev_heat_share_2050'][s['income']]*100:.0f}% to demand by 2050 for a {s['income']}-income country, phased in evenly."),
            dict(factor="Extra data-centre / AI demand", contribution=float(y.d_data_centres), kind="SCENARIO",
                 detail="Zero in the central case (recent data-centre growth is already inside the historical trend); set by the scenario."),
            dict(factor="More air-conditioning in a warmer climate", contribution=float(y.d_cooling), kind="MODEL",
                 detail="Cooling degree days from CMIP6 climate models; 10% of demand is assumed to scale with them (ASSUMPTION)."),
            dict(factor="Approved events from the Intelligence Feed", contribution=float(y.d_approved_events), kind="ASSUMPTION",
                 detail="Demand added by a human reviewer approving a specific announcement."),
        ]
        sh = q("select feature, plain, value, shap, base, prediction from shap_country where iso3=? and h=? order by abs(shap) desc",
               [iso, 10 if year - now_year >= 8 else 5])
        iv = e["intervals"].loc[year - now_year]
        cov = q("select * from bt_demand_coverage")
        uncertainty = dict(kind="80% range from past forecast errors", low=float(value * np.exp(iv.lo)), high=float(value * np.exp(iv.hi)),
                           text=("Based on how wrong this method was when tested on the past. In out-of-sample tests the 80% range "
                                 "contained the true value " + ", ".join(f"{r.actual_coverage_pct:.0f}% of the time at {int(r.h)} years"
                                                                         for r in cov.itertuples()) +
                                 ". Beyond 10 years the range is extrapolated and is less trustworthy."))
        method = ("Blend of three models of electricity use per person - a time-series model, an income-based regression fitted on all "
                  "countries, and a machine-learning model - multiplied by projected population, then adjusted for electrification, "
                  "climate and any scenario settings. Beyond ~15 years only the income-based model is used.")
        assumptions = [f"Income per person follows IMF projections, then converges to 1.5% growth a year by 2050.",
                       f"Electrification adds {M.A['ev_heat_share_2050'][s['income']]*100:.0f}% to demand by 2050.",
                       "10% of demand scales with cooling degree days.", "Net imports stay at today's share of demand."]
        sources += [SRC["wb"], SRC["wbpop"], SRC["imf"], SRC["cckp"]]
        extra = dict(shap=sh, shap_note=("SHAP values for the machine-learning component only: how each input pushed this country's "
                                         "predicted growth in electricity use per person above or below the average country. "
                                         "They show statistical association, not causation."))
    elif target in ("solar", "wind"):
        factors, _ = _tech_attribution(iso, target, year, scenario)
        for f in factors:
            f["kind"] = "MODEL"
        method = ("Starts from the country's observed recent additions, lets them accelerate as costs fall, and stops when solar plus "
                  "wind hit the assumed grid limit. Attribution is by counterfactual: each ingredient is switched on in turn. "
                  "The order matters slightly; the total always adds up.")
        assumptions = ["Additions grow 8% in year one; that growth rate fades 10% a year.", "Solar + wind capped at 70% of generation.",
                       "Capacity factors stay at the country's recent observed level."]
        sources += [SRC["irena"]]
        extra = dict(capacity_factor=s["cf"][target] * 100)
    else:
        need_now, need = s["gen_ratio"] * s["demand_T"], float(y.generation_twh)
        clean_now = sum(s["gen_T"][t] for t in CLEAN)
        clean_then = float(T[(T.year == year) & T.tech.isin(CLEAN)].gen.sum())
        if target in ("gas", "coal", "other_fossil"):
            fs_now = s["gen_T"][target] / max(sum(s["gen_T"][t] for t in ("gas", "coal", "other_fossil")), 1e-9)
            fossil_then = need - clean_then
            factors = [dict(factor="Total generation needed rises with demand", contribution=(need - need_now) * fs_now, kind="MODEL",
                            detail=f"Generation needed goes from {need_now:.0f} to {need:.0f} TWh."),
                       dict(factor="Clean sources take a bigger share", contribution=-(clean_then - clean_now) * fs_now, kind="MODEL",
                            detail=f"Clean generation goes from {clean_now:.0f} to {clean_then:.0f} TWh; fossil fuels fill what is left."),
                       dict(factor="Shift between coal, gas and oil", contribution=value - now - (need - need_now - clean_then + clean_now) * fs_now, kind="MODEL",
                            detail="The split of the remaining fossil generation continues its recent trend (fading over time), plus any carbon-price effect.")]
            method = "Fossil fuels are the 'gap-fillers': whatever demand is not met by clean sources. The gap is then split between coal, gas and oil."
        elif target == "emissions":
            int_now = now / max(sum(s["gen_T"].values()), 1e-9)
            gen_now = sum(s["gen_T"].values())
            factors = [dict(factor="More electricity generated", contribution=(need - gen_now) * int_now, kind="MODEL",
                            detail="If the fuel mix stayed exactly as today, this is how much emissions would change."),
                       dict(factor="Cleaner (or dirtier) fuel mix", contribution=value - now - (need - gen_now) * int_now, kind="MODEL",
                            detail="Effect of the changing mix of coal, gas and clean sources.")]
            method = "Generation by fuel multiplied by this country's own observed emissions per unit for each fuel (Ember)."
        elif target == "clean_share":
            factors = [dict(factor="Clean generation growth", contribution=(clean_then / need - clean_now / need) * 100, kind="MODEL",
                            detail=f"Clean generation {clean_now:.0f} -> {clean_then:.0f} TWh."),
                       dict(factor="Total generation growth (dilutes the share)", contribution=(clean_now / need - clean_now / max(sum(s['gen_T'].values()), 1e-9)) * 100, kind="MODEL",
                            detail=f"Total generation {sum(s['gen_T'].values()):.0f} -> {need:.0f} TWh.")]
            method = "Clean generation divided by total generation."
        else:
            factors = [dict(factor="Continuation of the last 10 years' trend, fading over time", contribution=value - now, kind="MODEL",
                            detail=f"Observed trend: {s['slope'][target]:+.2f} TWh a year. No new-build programme is invented where none is observed.")]
            method = "Recent trend continued, with the trend fading 5% a year. Nuclear is only expanded where it already exists."
        assumptions = ["Emission factors per fuel stay at the country's observed level.", "Net imports stay at today's share of demand."]
        extra = {}
    if not uncertainty:
        vals = [r["value"] for r in alt_rows]
        uncertainty = dict(kind="Range across the 11 scenarios (NOT a statistical confidence interval)", low=min(vals), high=max(vals),
                           text="We do not have a statistically tested error range for this quantity, so we show how far it moves across scenarios instead.")
    lp = q("select l.year, l.tech, l.gen_twh from lp_tech l where scenario=? and iso3=?", [scenario, iso])
    lpy = min((2030, 2040, 2050), key=lambda v: abs(v - year))
    least = None
    if target in TECHS and len(lp):
        least = dict(year=lpy, value=float(lp[(lp.year == lpy) & (lp.tech == target)].gen_twh.sum()))
    top = sens[0]
    invalid = [f"{r['label']}: changes the result by {r['low']:+.1f} to {r['high']:+.1f} {unit}" for r in sens[:4] if r["swing"] > 1e-6]
    invalid += ["A major policy change, conflict, or economic crisis not visible in past data.",
                "Revisions to the underlying historical data (the Revisions page tracks these)."]
    chg = value - now
    biz = []
    if target == "demand" and chg > 0:
        biz.append(f"About {chg:.0f} TWh of extra yearly demand by {year} needs new supply - a market for generation, storage and grid investment.")
    if bool(y.vre_cap_binding):
        biz.append("Solar and wind reach the assumed grid limit: storage, transmission and flexible demand become the bottleneck - and the opportunity.")
    if float(y.curtailed_twh) > 0.5:
        biz.append(f"About {float(y.curtailed_twh):.1f} TWh of clean output is surplus in {year}: curtailment risk for generators, cheap power for flexible users.")
    fossil_then = float(T[(T.year == year) & T.tech.isin(['gas', 'coal', 'other_fossil'])].gen.sum())
    fossil_now = sum(s["gen_T"][t] for t in ("gas", "coal", "other_fossil"))
    if fossil_then > fossil_now * 1.05:
        biz.append("Fossil generation is projected to rise because clean additions do not keep up with demand: exposure to fuel prices grows, and grid emissions fall more slowly than corporate targets may assume.")
    elif fossil_then < fossil_now * 0.8:
        biz.append("Fossil generation is projected to fall materially: location-based Scope 2 emissions for electricity users here should decline.")
    if not biz:
        biz.append("No strong directional signal; treat this market as stable in this scenario.")
    return J(dict(
        iso3=iso, name=s["name"], target=target, target_name=name, unit=unit, year=year, scenario=SCENARIOS[scenario]["name"],
        answers=dict(
            q1_what=dict(text=f"{name} in {s['name']} in {year}: {value:,.1f} {unit} ({SCENARIOS[scenario]['name']}). "
                              f"Latest observed value ({now_year}): {now:,.1f} {unit}.", value=value, now=now, now_year=now_year),
            q2_why=dict(text="Largest contributors: " + "; ".join(f"{f['factor']} ({f['contribution']:+,.1f} {unit})"
                                                                     for f in sorted(factors, key=lambda f: -abs(f["contribution"]))[:3]) + "."),
            q3_how=dict(text=method),
            q4_sources=sources,
            q5_assumptions=assumptions,
            q6_factors=dict(items=factors, note=causal_note, check=dict(sum=sum(f["contribution"] for f in factors), change=chg)),
            q7_uncertainty=uncertainty,
            q8_invalidate=invalid,
            q9_alternatives=dict(scenarios=sorted(alt_rows, key=lambda r: r["value"]), least_cost=least,
                                 note="'Least cost' is what a cost-minimising planner would do; it often differs from what actually happens."),
            q10_business=dict(items=biz, note="Interpretation generated by fixed rules from the numbers above. Not investment advice."),
        ),
        sensitivity=sens, extra=extra))


# ------------------------------------------------------------------ opportunities
CRITERIA = {
    "growth": "Fast demand growth (% a year to 2035)",
    "size": "Large amount of new demand (TWh added by 2035)",
    "low_cost": "Low modelled cost of power (2030)",
    "resource": "Good solar / wind resource (observed output per GW)",
    "headroom": "Room on the grid for more solar & wind (2035)",
    "clean": "Low-carbon grid (2035)",
    "displace": "Fossil generation that could be displaced (2035)",
}
PROFILES = {
    "developer": dict(name="Renewable energy developer", weights=dict(growth=25, size=20, low_cost=0, resource=25, headroom=15, clean=0, displace=15)),
    "data_center": dict(name="Data-centre operator", weights=dict(growth=0, size=10, low_cost=35, resource=10, headroom=10, clean=35, displace=0)),
    "procurement": dict(name="Corporate electricity buyer", weights=dict(growth=0, size=0, low_cost=40, resource=20, headroom=15, clean=25, displace=0)),
    "investor": dict(name="Infrastructure investor", weights=dict(growth=25, size=35, low_cost=0, resource=0, headroom=20, clean=0, displace=20)),
    "sustainability": dict(name="Corporate sustainability team", weights=dict(growth=0, size=0, low_cost=15, resource=20, headroom=15, clean=50, displace=0)),
}
NEXT_STEPS = {
    "developer": ["Check grid-connection queue and auction calendar", "Get site-level resource data (Global Solar/Wind Atlas)", "Review offtake and currency risk"],
    "data_center": ["Country data cannot pick a site: check local grid capacity and connection lead times", "Confirm hourly carbon intensity, not just the yearly average", "Check water, land and fibre"],
    "procurement": ["Request indicative PPA prices from developers", "Check which contract structures the market allows", "Model your own load shape against solar/wind output"],
    "investor": ["Review regulatory framework and tariff rules", "Assess counter-party credit and currency risk", "Compare with project-level pipelines (e.g. Global Energy Monitor)"],
    "sustainability": ["Confirm grid factors with your reporting standard (location- vs market-based)", "Check availability of certificates or PPAs", "Prioritise sites on high-carbon grids for action"],
}


def opportunity_table(scenario="current_policies"):
    e = engine()
    fy = q("""select f.iso3, f.demand_twh d35, f.vre_share, f.clean_share, f.intensity_g_kwh, f.generation_twh, f.curtailed_twh,
                     f.vre_cap_binding, m.last_obs_twh, m.last_obs_year
              from fc_year f join fc_meta m using (iso3) where scenario=? and year=2035""", [scenario])
    lp = q("select iso3, marginal_cost_usd_mwh mc from lp_year where scenario=? and year=2030 and status='optimal'", [scenario])
    d = fy.merge(lp, on="iso3", how="left")
    d = d[d.last_obs_twh >= 1.0].copy()
    st = e["states"]
    d["name"] = d.iso3.map(lambda i: st[i]["name"])
    d["region"] = d.iso3.map(lambda i: st[i]["region"])
    d["growth"] = ((d.d35 / d.last_obs_twh) ** (1 / (2035 - d.last_obs_year)) - 1) * 100
    d["added"] = d.d35 - d.last_obs_twh
    d["solar_cf"] = d.iso3.map(lambda i: st[i]["cf"]["solar"] * 100)
    d["wind_cf"] = d.iso3.map(lambda i: st[i]["cf"]["wind"] * 100)
    d["cf_observed"] = d.iso3.map(lambda i: st[i]["cap_observed"])
    d["headroom"] = (M.A["vre_cap"] - d.vre_share).clip(lower=0) * 100
    d["fossil_twh"] = d.generation_twh * (1 - d.clean_share)
    pct = lambda s, inv=False: (s.rank(pct=True, ascending=not inv) * 100)
    d["s_growth"], d["s_size"] = pct(d.growth), pct(d.added)
    d["s_low_cost"] = pct(d.mc, inv=True)
    d["s_resource"] = pd.concat([pct(d.solar_cf), pct(d.wind_cf)], axis=1).max(axis=1)
    d["s_headroom"], d["s_clean"], d["s_displace"] = pct(d.headroom), pct(d.intensity_g_kwh, inv=True), pct(d.fossil_twh)
    return d


def opportunities(profile="developer", scenario="current_policies", weights=None, region=None, top=40):
    d = opportunity_table(scenario)
    w = dict(PROFILES[profile]["weights"])
    if weights:
        w.update({k: float(v) for k, v in weights.items() if k in CRITERIA})
    tw = sum(w.values()) or 1.0
    d["score"] = sum(d[f"s_{k}"].fillna(50) * v for k, v in w.items()) / tw
    if region:
        d = d[d.region == region]
    d = d.sort_values("score", ascending=False).head(top)
    rows = []
    for r in d.itertuples():
        ev = [f"Demand forecast to grow {r.growth:.1f}% a year to 2035 (+{r.added:,.0f} TWh).",
              f"Modelled marginal cost of power in 2030: ${r.mc:.0f}/MWh (least-cost engine; not a market price)." if r.mc == r.mc else "No cost estimate.",
              f"Solar output {r.solar_cf:.0f}% and wind {r.wind_cf:.0f}% of the theoretical maximum" + ("" if r.cf_observed else " (regional/global average used - not reported for this country)") + ".",
              f"Grid carbon intensity in 2035: {r.intensity_g_kwh:.0f} gCO2/kWh; clean share {r.clean_share*100:.0f}%."]
        risks = []
        if r.vre_cap_binding:
            risks.append("Solar + wind reach the assumed grid limit by 2035: curtailment and connection risk.")
        if r.last_obs_twh < 10:
            risks.append("Small market: a single project can move the numbers.")
        if not r.cf_observed:
            risks.append("Capacity data not reported: resource quality is uncertain.")
        risks.append("Political, regulatory and currency risk are NOT scored (no licensed data connected).")
        parts = {k: round(float(getattr(r, f"s_{k}")) if getattr(r, f"s_{k}") == getattr(r, f"s_{k}") else 50.0, 1) for k in CRITERIA}
        strongest = max(w, key=lambda k: w[k] * parts[k])
        rows.append(dict(iso3=r.iso3, name=r.name, region=r.region, score=round(float(r.score), 1), parts=parts,
                         headline=f"{CRITERIA[strongest].split(' (')[0]} is this market's strongest point for a {PROFILES[profile]['name'].lower()}.",
                         evidence=ev, risks=risks, next_steps=NEXT_STEPS[profile],
                         metrics=dict(growth=r.growth, added=r.added, mc=r.mc, solar_cf=r.solar_cf, wind_cf=r.wind_cf,
                                      intensity=r.intensity_g_kwh, headroom=r.headroom, fossil_twh=r.fossil_twh,
                                      avoided_mt_per_twh=r.intensity_g_kwh / 1000.0)))
    return J(dict(profile=profile, profile_name=PROFILES[profile]["name"], weights=w, criteria=CRITERIA, rows=rows,
                  profiles={k: dict(name=v["name"], weights=v["weights"]) for k, v in PROFILES.items()},
                  method=("Each criterion is converted to a 0-100 percentile rank across all scored countries, then combined using the "
                          "weights shown. Countries under 1 TWh of demand are excluded."),
                  caveat=("A high score is a reason to look closer, not a prediction of profit. Country-level data cannot support "
                          "site selection or an investment decision on its own.")))


# ------------------------------------------------------------------ corporate value calculator
def value_calc(iso, annual_mwh, price_usd_mwh, exposed_share=0.5, ppa_share=0.0, year=2030, scenario="current_policies"):
    e = engine()
    if iso not in e["states"]:
        return dict(error="No forecast for this country.")
    s = e["states"][iso]
    lp_year = min((2030, 2040, 2050), key=lambda v: abs(v - year))
    fy = q("select scenario, intensity_g_kwh from fc_year where iso3=? and year=?", [iso, year]).set_index("scenario").intensity_g_kwh
    now_int = sum(s["gen_T"][t] * s["ef"][t] for t in TECHS) / max(sum(s["gen_T"].values()), 1e-9)
    lp = q("select scenario, marginal_cost_usd_mwh mc from lp_year where iso3=? and year=? and status='optimal'", [iso, lp_year]).set_index("scenario").mc
    energy_price = price_usd_mwh * exposed_share
    base_mc = float(lp.get("current_policies", np.nan))
    scen_rows = []
    for k in SCENARIOS:
        if k in lp.index and k in fy.index:
            rel = lp[k] / base_mc - 1 if base_mc else 0.0
            scen_rows.append(dict(scenario=SCENARIOS[k]["name"], id=k,
                                  cost_change_usd=float(rel * energy_price * annual_mwh),
                                  cost_change_pct_of_bill=float(rel * exposed_share * 100),
                                  emissions_t=float(fy[k] * annual_mwh / 1000.0)))
    atb = e["costs"]["atb"]
    lcoe = {}
    for t in ("solar", "wind"):
        fixed = float(atb[(t, "CAPEX")].get(lp_year)) * O.crf(O.LIFE[t]) + float(atb[(t, "Fixed O&M")].get(lp_year))
        lcoe[t] = fixed / (s["cf"][t] * 8.76)
    best = min(lcoe, key=lcoe.get)
    ppa_mwh = annual_mwh * ppa_share
    sel = next((r for r in scen_rows if r["id"] == scenario), None)
    return J(dict(
        country=s["name"], year=year, lp_year=lp_year, inputs=dict(annual_mwh=annual_mwh, price_usd_mwh=price_usd_mwh,
                                                                 exposed_share=exposed_share, ppa_share=ppa_share),
        emissions=dict(now_t=now_int * annual_mwh / 1000.0, now_intensity=now_int, now_year=s["T"],
                       future_t=float(fy.get(scenario, np.nan)) * annual_mwh / 1000.0, future_intensity=float(fy.get(scenario, np.nan)),
                       label="ESTIMATE - location-based Scope 2 (your MWh x the grid's average carbon intensity)"),
        cost=dict(annual_bill=price_usd_mwh * annual_mwh, exposed_energy_cost=energy_price * annual_mwh, selected=sel, scenarios=scen_rows,
                  label=("ESTIMATE - differences in MODELLED marginal cost between scenarios, applied to the share of your bill that follows "
                         "wholesale energy cost. This is not a price forecast: networks, taxes and retail margins are not modelled.")),
        ppa=dict(tech=best, indicative_cost_usd_mwh=lcoe[best], both=lcoe, covered_mwh=ppa_mwh,
                 indicative_saving_usd=max(0.0, energy_price - lcoe[best]) * ppa_mwh,
                 claimed_avoided_t=float(fy.get(scenario, np.nan)) * ppa_mwh / 1000.0,
                 label=("ESTIMATE - cost of new-build solar/wind using US technology costs (NREL ATB) and this country's observed output per GW. "
                        "Real PPA prices add developer margin, shaping, grid fees and risk. The 'claimed' emissions cut is a market-based "
                        "accounting claim: it does not change the location-based figure above.")),
        demonstrated="None of these benefits has been demonstrated with a real customer. All are model-based estimates.",
        sources=[SRC["ember"], SRC["atb"], SRC["pink"]]))


# ------------------------------------------------------------------ revisions
def revisions():
    out = []
    for d in sorted(SNAP.iterdir()):
        m = d / "meta.json"
        if m.exists():
            out.append(json.loads(m.read_text()))
    return out


def revision_compare(a, b, iso=None):
    ya, yb = pd.read_parquet(SNAP / a / "year.parquet"), pd.read_parquet(SNAP / b / "year.parquet")
    names = engine()["countries"].set_index("iso3").name
    m = ya.merge(yb, on=["iso3", "year"], suffixes=("_a", "_b"))
    m = m[m.year.isin([2030, 2035, 2050])]
    world = m.groupby("year")[["demand_twh_a", "demand_twh_b", "emissions_mt_a", "emissions_mt_b"]].sum().reset_index()
    c = m[m.year == 2035].copy()
    c["name"] = c.iso3.map(names)
    c["d_twh"] = c.demand_twh_b - c.demand_twh_a
    c["d_pct"] = c.d_twh / c.demand_twh_a * 100
    c["d_clean_pp"] = (c.clean_share_b - c.clean_share_a) * 100
    top = c.reindex(c.d_twh.abs().sort_values(ascending=False).index).head(15)
    out = dict(a=a, b=b, world=world, top_changes=top[["iso3", "name", "demand_twh_a", "demand_twh_b", "d_twh", "d_pct", "d_clean_pp"]])
    if iso:
        ci = m[m.iso3 == iso]
        ta, tb = pd.read_parquet(SNAP / a / "tech.parquet"), pd.read_parquet(SNAP / b / "tech.parquet")
        tt = ta[(ta.iso3 == iso) & (ta.year == 2035)].merge(tb[(tb.iso3 == iso) & (tb.year == 2035)], on=["iso3", "year", "tech"], suffixes=("_a", "_b"))
        obs = q("select year, demand_twh from country_year where iso3=? and year>=2021 order by year", [iso])
        why = []
        if "reconstructed" in a or "reconstructed" in b:
            new = obs[obs.year > 2023]
            if len(new):
                prev = obs[obs.year == 2023].demand_twh
                why.append("New observed data arrived after 2023: " + ", ".join(f"{int(r.year)}: {r.demand_twh:,.1f} TWh" for r in new.itertuples())
                           + (f" (2023 was {float(prev.iloc[0]):,.1f} TWh)." if len(prev) else "."))
            why.append("The models were also re-fitted on the longer history, which changes the growth relationships slightly for every country.")
        adj = [x for x in adjustments().get(iso, [])]
        for x in adj:
            why.append(f"Approved event: '{x['title']}' adds {x['twh']} TWh from {x['start_year']}.")
        out["country"] = dict(iso3=iso, name=names.get(iso, iso), years=ci, tech_2035=tt, why=why, observed=obs)
    return J(out)


# ------------------------------------------------------------------ methodology
def methodology():
    val = json.loads((PROCESSED / "validation.json").read_text())
    t = lambda n: q(f"select * from {n}")
    try:
        src = t("sources")
    except Exception:
        src = pd.DataFrame()
    lim = [
        "Technology detail: free global data does not separate rooftop from utility solar, onshore from offshore wind, or geothermal from other renewables, so neither do we. SMRs, hydrogen and carbon capture are not modelled.",
        "Prices: we do not forecast wholesale or retail prices. We report a MODELLED marginal cost from the least-cost engine, which is a different thing.",
        "The least-cost engine uses one typical day in four blocks, US technology costs for every country, and stylised daily shapes. It is a benchmark, not a dispatch model.",
        "Project-realisation probabilities are trained on US data only. No project-level probabilities are produced for other countries.",
        "Peak demand is an estimate from an assumed load factor, not observed data.",
        "Demand forecasts beyond 10 years cannot be backtested with the available history; their uncertainty ranges are extrapolated.",
        "Backtests use persistence-based driver projections because historical vintages of IMF/UN projections are not connected.",
        "Political, regulatory and currency risk are not scored.",
        "News extraction is keyword-based and can mis-tag headlines; only headlines (not article text) are read.",
        "Transmission is represented only as a build-speed assumption; there is no network model.",
        "9 small territories in the Ember data have too little history to forecast.",
    ]
    return J(dict(validation=val, bt_demand=t("bt_demand_metrics"), bt_coverage=t("bt_demand_coverage"), bt_ablation=t("bt_ablation"),
                  bt_mix=t("bt_mix"), econ=t("econ_coefs"), shap_global=t("shap_global"), sources=src, ingest=t("ingest_log"),
                  assumptions=M.A, lp_assumptions=dict(reserve_margin=O.RESERVE, wacc=O.WACC, firm_credit=O.FIRM_CREDIT,
                                                       build_pace_multiple=O.BUILD_PACE_MULT, battery_round_trip=O.RTE,
                                                       fuel_prices_usd_mmbtu=engine()["costs"]["fuel"]),
                  scenarios=[dict(id=k, name=v["name"], plain=v["plain"], levers=v["levers"]) for k, v in SCENARIOS.items()],
                  limitations=lim, kinds=KINDS))


def realization():
    val = json.loads((PROCESSED / "validation.json").read_text())
    return J(dict(evaluation=val["realization"], by_status=q("select * from real_by_status"), by_tech=q("select * from real_by_tech"),
                  pipeline=q("select * from real_pipeline order by tech, planned_year"),
                  projects=q("select * from real_projects order by mw desc limit 150"),
                  coefs=q("select * from real_coefs"), source=SRC["eia"],
                  scope="United States only. Trained on planned generators listed in Dec 2016-2021, outcomes checked Oct 2026."))
