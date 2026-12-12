"""Generation-mix engine: the "likely path" forecast.

Plain-language idea
-------------------
1. Work out how much electricity each country must generate each year
   (forecast demand, adjusted for the imports/exports and losses it has today).
2. Let each clean source grow the way it has recently been growing in that country
   (solar and wind speed up a little each year as they get cheaper, up to a limit on
   how much variable power a grid is assumed to absorb).
3. Fossil fuels supply whatever is left. If clean power grows faster than demand,
   fossil generation falls.

This is a transparent rule-based ("behavioural") projection grounded in observed
deployment. It is NOT a least-cost optimisation -- that is Engine C (optimize.py),
shown side by side so users can see "likely" versus "cheapest".
Every parameter marked ASSUMPTION is listed on the Methodology page.
"""
import numpy as np
import pandas as pd

from .config import CLEAN, DEFAULT_EF, FORECAST_END, TECHS

# ---- ASSUMPTIONS (user-visible, see METHODOLOGY.md section 4) -----------------
A = dict(
    additions_growth0=0.08,   # solar/wind yearly additions grow 8% in year 1 ...
    additions_decay=0.90,     # ... and that growth rate shrinks 10% each year
    vre_cap=0.70,             # max share of generation from solar+wind
    cost_elasticity=-1.0,     # 10% cheaper solar/wind -> 10% more additions
    fossil_price_elasticity=0.3,
    carbon_boost_per_usd=1 / 300.0,   # +1% clean additions per $3/t carbon price
    carbon_coal_shift_per_usd=1 / 200.0,
    trend_damp=0.95,          # hydro/bio/nuclear trends fade 5% a year
    ev_heat_share_2050={"high": 0.12, "middle": 0.06, "low": 0.02},  # extra demand by 2050
    cooling_share=0.10,       # share of demand that scales with cooling degree days
    load_factor=0.62,         # average / peak demand, used to ESTIMATE peak GW
)
FALLBACK_CF = {"solar": 0.15, "wind": 0.27, "hydro": 0.40, "bioenergy": 0.50, "other_renewables": 0.60,
               "nuclear": 0.80, "gas": 0.40, "coal": 0.50, "other_fossil": 0.20}


def prepare_states(con, asof=None):
    """Collect, per country, the observed starting point the engines need.
    asof: pretend the data ends in this year (used for backtests / reconstructed vintages)."""
    h = con.sql("select * from elec_hist").df()
    cy = con.sql("select * from country_year").df()
    if asof:
        h, cy = h[h.year <= asof], cy[cy.year <= asof]
    cn = con.sql("select * from countries").df().set_index("iso3")
    drv = con.sql("select iso3, year, gdp_ppp, population from drivers").df()
    clim = con.sql("select * from climate").df().set_index("iso3")
    ref = min(asof or 2023, 2023)
    world_demand = cy[cy.year == ref].demand_twh.sum()

    # global fallbacks computed from observed data (not invented)
    recent = h[h.year.between(ref - 2, ref)].groupby("tech")[["gen_twh", "cap_gw", "emis_mt"]].sum()
    g_cf = {t: float(recent.gen_twh[t] / (recent.cap_gw[t] * 8.76)) if recent.cap_gw.get(t, 0) > 0 else FALLBACK_CF[t]
            for t in TECHS}
    g_ef = {t: float(recent.emis_mt[t] / recent.gen_twh[t] * 1000) if recent.gen_twh.get(t, 0) > 0 else DEFAULT_EF[t]
            for t in TECHS}

    states = {}
    for iso, d in h.groupby("iso3"):
        c = cy[cy.iso3 == iso].sort_values("year")
        if len(c) < 8:
            continue
        T = int(c.year.max())
        gen = d.pivot_table(index="year", columns="tech", values="gen_twh").reindex(columns=TECHS).fillna(0.0)
        cap = d.pivot_table(index="year", columns="tech", values="cap_gw").reindex(columns=TECHS).reindex(gen.index)
        em = d.pivot_table(index="year", columns="tech", values="emis_mt").reindex(columns=TECHS).reindex(gen.index)
        if T not in gen.index:
            continue
        last3 = [y for y in (T - 2, T - 1, T) if y in gen.index]
        cf, ef = {}, {}
        for t in TECHS:
            ok = cap.loc[last3, t].notna()          # only years where capacity was reported
            g3c, c3 = gen.loc[last3, t][ok].sum(), cap.loc[last3, t][ok].sum()
            g3 = gen.loc[last3, t].sum()
            v = g3c / (c3 * 8.76) if c3 > 0 and g3c > 0 else np.nan
            cf[t] = float(np.clip(v, 0.03, 0.95)) if np.isfinite(v) else g_cf[t]
            oke = em.loc[last3, t].notna()
            e3, ge = em.loc[last3, t][oke].sum(), gen.loc[last3, t][oke].sum()
            ef[t] = float(e3 / ge * 1000) if ge > 0 else g_ef[t]
        inc, slope = {}, {}
        for t in TECHS:
            s = gen[t]
            yrs = [y for y in range(T - 3, T + 1) if y in s.index]
            inc[t] = float((s[yrs[-1]] - s[yrs[0]]) / max(1, len(yrs) - 1)) if len(yrs) > 1 else 0.0
            s10 = s[s.index >= T - 10]
            slope[t] = float(np.polyfit(s10.index, s10.values, 1)[0]) if len(s10) >= 4 else 0.0
        fossil = gen[["coal", "gas", "other_fossil"]]
        fs = fossil.div(fossil.sum(axis=1).replace(0, np.nan), axis=0)
        fs10 = fs[fs.index >= T - 10].dropna()
        coal_drift = float(np.polyfit(fs10.index, fs10.coal.values, 1)[0]) if len(fs10) >= 4 else 0.0
        c3 = c[c.year.isin(last3)]
        dr = drv[(drv.iso3 == iso) & (drv.year == T)]
        gdp_pc = float(dr.gdp_ppp.iloc[0] / dr.population.iloc[0]) if len(dr) and np.isfinite(dr.gdp_ppp.iloc[0]) else np.nan
        cl = clim.loc[iso] if iso in clim.index else None
        states[iso] = dict(
            iso3=iso, name=cn.name[iso], region=cn.region[iso], T=T,
            demand_T=float(c.demand_twh.iloc[-1]),
            gen_ratio=float((c3.total_gen_twh / c3.demand_twh).mean()),
            gen_T={t: float(gen.loc[T, t]) for t in TECHS},
            cap_T={t: (float(cap[t].dropna().iloc[-1]) if cap[t].notna().any() else
                       float(gen.loc[T, t] / (8.76 * cf[t]))) for t in TECHS},
            cap_observed=bool(cap.notna().any().any()),
            cf=cf, ef=ef, inc=inc, slope=slope,
            fossil_share_T={k: (float(fs.loc[T, k]) if T in fs.index and np.isfinite(fs.loc[T, k]) else 1 / 3)
                            for k in ("coal", "gas", "other_fossil")},
            coal_drift=coal_drift, gdp_pc=gdp_pc,
            income=("high" if gdp_pc > 30000 else "middle" if gdp_pc > 8000 else "low") if np.isfinite(gdp_pc) else "middle",
            world_share=float(c.demand_twh.iloc[-1] / world_demand),
            cdd=None if cl is None else {k: float(cl[f"cdd65_{k}"]) for k in ("historical", "ssp245", "ssp585")},
        )
    # regional norm for countries with almost no solar/wind history: median yearly
    # addition as a share of demand among countries in the same region (observed).
    norm = {}
    for t in ("solar", "wind"):
        df = pd.DataFrame([{"region": s["region"], "v": s["inc"][t] / s["demand_T"]} for s in states.values()
                           if s["demand_T"] > 0])
        norm[t] = df.groupby("region").v.median().clip(lower=0).to_dict()
    for s in states.values():
        s["norm_inc"] = {t: norm[t].get(s["region"], 0.0) * s["demand_T"] for t in ("solar", "wind")}
    return states


def demand_path(s, base, lv, adjustments=None):
    """Apply scenario levers to the statistical demand forecast. Returns (years, total, parts)."""
    years = np.arange(s["T"] + 1, FORECAST_END + 1)
    b = np.asarray(base, float)
    stat = s["demand_T"] + lv["demand_mult"] * (b - s["demand_T"])
    ramp50 = np.clip((years - 2025) / 25.0, 0, 1)
    ev = lv["ev_heat_mult"] * A["ev_heat_share_2050"][s["income"]] * ramp50 * stat
    ramp_dc = np.clip((years - 2025) / 10.0, 0, 2.5)
    dc = lv["dc_twh_2035"] * s["world_share"] * ramp_dc
    cool = np.zeros_like(stat)
    if s["cdd"] and s["cdd"]["historical"] > 50:
        rel = s["cdd"][lv["climate"]] / s["cdd"]["historical"] - 1
        cool = A["cooling_share"] * float(np.clip(rel, -0.5, 1.5)) * ramp50 * stat
    adj = np.zeros_like(stat)
    for a in (adjustments or []):
        adj += np.where(years >= a["start_year"], a["twh"], 0.0)
    total = stat + ev + dc + cool + adj
    return years, total, dict(statistical=stat, electrification=ev, data_centres=dc, cooling=cool, approved_events=adj)


def project(s, base_demand, lv, adjustments=None, vre_cap=None, params=None):
    """Project one country's generation mix. Returns (tech rows, yearly rows)."""
    P = {**A, **(params or {})}
    years, dem, parts = demand_path(s, base_demand, lv, adjustments)
    cap_share = vre_cap if vre_cap is not None else lv.get("vre_cap", P["vre_cap"])
    gen = dict(s["gen_T"])
    boost = (lv["build_mult"] * lv["solar_wind_cost"] ** P["cost_elasticity"]
             * lv["fossil_price"] ** P["fossil_price_elasticity"]
             * (1 + lv["carbon_price"] * P["carbon_boost_per_usd"]))
    a0 = {t: max(s["inc"][t], s["norm_inc"][t], 0.0) for t in ("solar", "wind")}
    mult, g = 1.0, P["additions_growth0"]
    coal_sh, oil_sh = s["fossil_share_T"]["coal"], s["fossil_share_T"]["other_fossil"]
    trows, yrows = [], []
    for k, (y, D) in enumerate(zip(years, dem)):
        delay = lv["delay_years"]
        eff = 0.0 if k < delay else 1.0     # project delays push additions back
        mult *= (1 + g)
        g *= P["additions_decay"]
        need = s["gen_ratio"] * D
        damp = P["trend_damp"] ** k
        for t in ("hydro", "bioenergy", "other_renewables"):
            sl = float(np.clip(s["slope"][t], -0.01 * gen[t], 0.03 * max(gen[t], 1e-9)))
            gen[t] = max(0.0, gen[t] + sl * damp)
        sl = float(np.clip(s["slope"]["nuclear"], -0.03 * gen["nuclear"], 0.05 * gen["nuclear"]))
        if sl > 0:
            sl *= lv["nuclear_mult"]
        elif gen["nuclear"] > 0 and lv["nuclear_mult"] > 1:
            sl += (lv["nuclear_mult"] - 1) * 0.01 * gen["nuclear"]
        gen["nuclear"] = max(0.0, gen["nuclear"] + sl * (damp if sl < 0 or lv["nuclear_mult"] <= 1 else 1.0))
        add = {t: a0[t] * mult * boost * eff for t in ("solar", "wind")}
        room = cap_share * need - (gen["solar"] + gen["wind"])
        tot_add = add["solar"] + add["wind"]
        cap_binding = False
        if tot_add > max(room, 0):
            cap_binding = True
            f = max(room, 0) / tot_add if tot_add > 0 else 0
            add = {t: v * f for t, v in add.items()}
        gen["solar"] += add["solar"]
        gen["wind"] += add["wind"]
        clean = sum(gen[t] for t in CLEAN)
        curtailed = 0.0
        if clean > need:                      # more clean power than needed: surplus is curtailed
            curtailed = clean - need
            vre = gen["solar"] + gen["wind"]
            cut = min(curtailed, vre)
            if vre > 0:
                keep = 1 - cut / vre
                gen["solar"] *= keep
                gen["wind"] *= keep
            clean = sum(gen[t] for t in CLEAN)
        fossil = max(0.0, need - clean)
        coal_sh = float(np.clip(coal_sh + s["coal_drift"] * 0.93 ** k, 0, 1 - oil_sh))
        c_eff = coal_sh * (1 - min(0.6, lv["carbon_price"] * P["carbon_coal_shift_per_usd"]))
        gen["coal"], gen["other_fossil"] = fossil * c_eff, fossil * oil_sh
        gen["gas"] = fossil - gen["coal"] - gen["other_fossil"]
        total = sum(gen.values())
        emis = sum(gen[t] * s["ef"][t] for t in TECHS) / 1000.0     # MtCO2e
        for t in TECHS:
            cap = gen[t] / (8.76 * s["cf"][t])
            if t in ("gas", "coal", "other_fossil", "nuclear"):   # plants stay installed even if run less
                floor = s["cap_T"][t] * max(0.0, 1 - 0.025 * (k + 1))
                cap = max(cap, floor)
            trows.append((s["iso3"], int(y), t, gen[t], cap))
        yrows.append(dict(iso3=s["iso3"], year=int(y), demand_twh=D, generation_twh=total,
                          emissions_mt=emis, intensity_g_kwh=emis / total * 1000 if total > 0 else np.nan,
                          clean_share=clean / total if total > 0 else np.nan,
                          vre_share=(gen["solar"] + gen["wind"]) / total if total > 0 else np.nan,
                          curtailed_twh=curtailed, vre_cap_binding=cap_binding,
                          peak_gw_est=D / 8.76 / P["load_factor"],
                          **{f"d_{k2}": float(v[k]) for k2, v in parts.items()}))
    return trows, yrows
