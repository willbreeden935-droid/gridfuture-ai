"""Run every engine and store the results.  python -m gridfuture.run_models

Steps: demand backtest -> demand forecast -> generation mix for every scenario ->
least-cost optimisation -> explanations (SHAP) -> project realisation -> validation
tables -> a dated snapshot for the forecast-revision archive.
"""
import json
import os
import shutil
import sys
import time
from datetime import datetime, timezone

import duckdb
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

from . import demand as D
from . import mix as M
from . import optimize as O
from . import realization as R
from .config import DB_PATH, FORECAST_END, PROCESSED, REGISTRY, ROOT, SCENARIOS, TECHS, levers_for

LP_YEARS = [2030, 2040, 2050]
SNAP = ROOT / "data" / "snapshots"


def put(con, name, df):
    con.register("df_tmp", df)
    con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM df_tmp")
    con.unregister("df_tmp")
    print(f"  wrote {name:22s} {len(df):7d} rows")


def load_adjustments(con=None):
    """Demand adjustments a human approved on the Intelligence Feed page."""
    f = REGISTRY / "approved_adjustments.json"
    out = {}
    if f.exists():
        for a in json.loads(f.read_text()):
            out.setdefault(a["iso3"], []).append(a)
    return out


def run_scenarios(states, base, intervals, adjustments, costs, scenario_ids, with_lp=True):
    T, Y, LT, LY = [], [], [], []
    for sid in scenario_ids:
        lv = levers_for(sid)
        if sid == "tech_breakthrough":
            lv["vre_cap"] = 0.80
        for iso, s in states.items():
            if iso not in base or len(base[iso]) != FORECAST_END - s["T"]:
                continue
            tr, yr = M.project(s, base[iso], lv, adjustments.get(iso))
            T += [(sid,) + r for r in tr]
            for r in yr:
                h = r["year"] - s["T"]
                q = intervals.loc[h]
                r.update(scenario=sid, demand_lo=r["demand_twh"] * float(np.exp(q.lo)),
                         demand_hi=r["demand_twh"] * float(np.exp(q.hi)))
                Y.append(r)
            if with_lp:
                dmap = {r["year"]: r["demand_twh"] for r in yr}
                for y in LP_YEARS:
                    res = O.solve(s, dmap[y], y, lv, costs)
                    if res is None:
                        LY.append(dict(scenario=sid, iso3=iso, year=y, status="infeasible"))
                        continue
                    for t in O.GEN:
                        LT.append((sid, iso, y, t, res["gen"][t], res["exist_gw"][t] + res["new_gw"].get(t, 0.0),
                                   res["new_gw"].get(t, 0.0)))
                    LY.append(dict(scenario=sid, iso3=iso, year=y, status="optimal", battery_gw=res["battery_gw"],
                                   emissions_mt=res["emissions_mt"], intensity_g_kwh=res["intensity"],
                                   system_cost_usd_mwh=res["system_cost_usd_mwh"],
                                   marginal_cost_usd_mwh=res["marginal_cost_usd_mwh"],
                                   marginal_by_block=json.dumps(res["marginal_cost_by_block"]),
                                   binding=json.dumps(res["binding"])))
    T = pd.DataFrame(T, columns=["scenario", "iso3", "year", "tech", "gen_twh", "cap_gw"])
    LT = pd.DataFrame(LT, columns=["scenario", "iso3", "year", "tech", "gen_twh", "cap_gw", "new_gw"])
    return T, pd.DataFrame(Y), LT, pd.DataFrame(LY)


def ablation(p, origins=(2008, 2011, 2014, 2017, 2019), horizons=(1, 3, 5, 10)):
    """Does adding more datasets help the ML model? Train it with growing feature sets."""
    sets = {
        "A. Electricity history only": ["le_pc", "g_e5", "h"],
        "B. + income (GDP) data": ["le_pc", "g_e5", "h", "lgdp_pc", "g_gdp5"],
        "C. + population, cities, access, industry": ["le_pc", "g_e5", "h", "lgdp_pc", "g_gdp5", "g_pop5",
                                                      "urban_share", "elec_access", "industry_share"],
        "D. + climate (all features)": D.ML_FEATURES,
    }
    lookup = p.set_index(["iso3", "year"]).le_pc
    out = []
    for name, feats in sets.items():
        errs = {h: [] for h in horizons}
        for T in origins:
            _, tr = D.fit_ml(p, T)
            m = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, max_depth=4, min_samples_leaf=30,
                                              l2_regularization=1.0, random_state=0).fit(tr[feats], tr.y)
            b = p[p.year == T].dropna(subset=["le_pc", "lgdp_pc", "g_e5"])
            for h in horizons:
                x = b.copy(); x["h"] = h
                act = lookup.reindex(list(zip(x.iso3, x.year + h))).values
                pred = x.le_pc.values + m.predict(x[feats])
                ok = np.isfinite(act)
                errs[h] += list(np.abs(np.exp(pred[ok] - act[ok]) - 1))
        for h in horizons:
            out.append(dict(feature_set=name, h=h, n=len(errs[h]), mape_pct=float(np.mean(errs[h]) * 100),
                            median_ape_pct=float(np.median(errs[h]) * 100)))
    return pd.DataFrame(out)


def mix_backtest(con, p):
    """Backtest the generation-mix engine: start from an old year, feed it the demand that
    actually happened (to isolate mix error from demand error), compare predicted fuel
    shares 5 years later with reality, against a naive 'shares stay the same' baseline."""
    hist = con.sql("select iso3, year, tech, gen_twh from elec_hist").df()
    dem = con.sql("select iso3, year, demand_twh from country_year").df().set_index(["iso3", "year"]).demand_twh
    lv = levers_for("current_policies")
    rows = []
    for T0 in (2013, 2016, 2018):
        st = M.prepare_states(con, asof=T0)
        tgt = T0 + 5
        for iso, s in st.items():
            if s["T"] != T0:
                continue
            path = [dem.get((iso, y), np.nan) for y in range(T0 + 1, FORECAST_END + 1)]
            if not np.isfinite(path[4]):
                continue
            path = pd.Series(path).ffill().values
            # switch off forward-looking overlays: demand is given
            lv0 = dict(lv, ev_heat_mult=0.0, climate="historical")
            s2 = dict(s, cdd=None)
            tr, _ = M.project(s2, path, lv0)
            pred = {t: g for (_, y, t, g, _c) in tr if y == tgt}
            act = hist[(hist.iso3 == iso) & (hist.year == tgt)].set_index("tech").gen_twh.reindex(TECHS).fillna(0)
            if act.sum() <= 0 or sum(pred.values()) <= 0:
                continue
            ps = pd.Series(pred) / sum(pred.values()) * 100
            as_ = act / act.sum() * 100
            naive = pd.Series(s["gen_T"]) / max(sum(s["gen_T"].values()), 1e-9) * 100
            for t in TECHS:
                rows.append(dict(origin=T0, iso3=iso, tech=t, actual_share=as_[t], model_share=ps[t],
                                 naive_share=naive[t], weight=act.sum()))
    b = pd.DataFrame(rows)
    b["model_err"] = (b.model_share - b.actual_share).abs()
    b["naive_err"] = (b.naive_share - b.actual_share).abs()
    g = b.groupby("tech")
    res = pd.DataFrame({
        "n": g.size(), "model_mae_pp": g.model_err.mean(), "naive_mae_pp": g.naive_err.mean(),
        "model_wmae_pp": g.apply(lambda x: np.average(x.model_err, weights=x.weight)),
        "naive_wmae_pp": g.apply(lambda x: np.average(x.naive_err, weights=x.weight))}).reset_index()
    allrow = dict(tech="ALL", n=len(b), model_mae_pp=b.model_err.mean(), naive_mae_pp=b.naive_err.mean(),
                  model_wmae_pp=np.average(b.model_err, weights=b.weight),
                  naive_wmae_pp=np.average(b.naive_err, weights=b.weight))
    return pd.concat([res, pd.DataFrame([allrow])], ignore_index=True)


def shap_tables(ml, p, meta):
    import shap
    last = meta.set_index("iso3").last_obs_year
    rows = []
    X_all = []
    for iso, T in last.items():
        r = p[(p.iso3 == iso) & (p.year == T)]
        if len(r) and np.isfinite(r.lgdp_pc.iloc[0]) and np.isfinite(r.g_e5.iloc[0]):
            for h in (5, 10):
                x = {f: r[f].iloc[0] for f in D.ML_FEATURES if f != "h"}
                x["h"] = h
                X_all.append((iso, h, x))
    X = pd.DataFrame([x for _, _, x in X_all])[D.ML_FEATURES]
    ex = shap.TreeExplainer(ml)
    sv = ex.shap_values(X)
    base = float(np.ravel(ex.expected_value)[0])
    pred = ml.predict(X)
    for i, (iso, h, x) in enumerate(X_all):
        for j, f in enumerate(D.ML_FEATURES):
            rows.append(dict(iso3=iso, h=h, feature=f, plain=D.FEATURE_PLAIN[f], value=float(x[f]) if np.isfinite(x[f]) else None,
                             shap=float(sv[i, j]), base=base, prediction=float(pred[i])))
    df = pd.DataFrame(rows)
    # faithfulness check: SHAP values + base must add up to the model's own prediction
    chk = df.groupby(["iso3", "h"]).agg(s=("shap", "sum"), b=("base", "first"), p=("prediction", "first"))
    max_gap = float((chk.s + chk.b - chk.p).abs().max())
    glob = df.groupby(["feature", "plain"]).shap.apply(lambda x: float(np.abs(x).mean())).reset_index(name="mean_abs_shap")
    return df, glob.sort_values("mean_abs_shap", ascending=False), max_gap


def save_snapshot(run_id, label, kind, Y, T, note):
    d = SNAP / run_id
    d.mkdir(parents=True, exist_ok=True)
    Y[Y.scenario == "current_policies"][["iso3", "year", "demand_twh", "generation_twh", "emissions_mt",
                                         "intensity_g_kwh", "clean_share"]].to_parquet(d / "year.parquet")
    T[T.scenario == "current_policies"][["iso3", "year", "tech", "gen_twh"]].to_parquet(d / "tech.parquet")
    (d / "meta.json").write_text(json.dumps(dict(run_id=run_id, label=label, kind=kind, note=note,
                                                 created_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))))


def main(reason="Manual run"):
    t0 = time.time()
    # work on a copy and swap it in at the end, so the website keeps working meanwhile
    tmp = DB_PATH.with_suffix(".building")
    shutil.copyfile(DB_PATH, tmp)
    con = duckdb.connect(str(tmp))
    p = D.load_panel(con)

    print("1/7 demand backtest")
    bt = D.backtest(p)
    put(con, "bt_demand_metrics", D.metrics(bt))
    put(con, "bt_demand_coverage", D.coverage_test(bt))
    intervals = D.interval_table(bt)
    put(con, "demand_intervals", intervals)
    put(con, "bt_demand_detail", bt[bt.method.isin(["ensemble", "trend"])])
    intervals = intervals.set_index("h")

    print("2/7 demand forecast")
    f, meta, econ, ml, train = D.production(p)
    put(con, "fc_demand_methods", f)
    put(con, "fc_meta", meta)
    put(con, "econ_coefs", pd.DataFrame({"term": econ.params.index, "coef": econ.params.values,
                                         "p_value": econ.pvalues.values}).assign(r2=econ.rsquared, n=int(econ.nobs)))
    base = {iso: d.sort_values("year").demand_twh.values for iso, d in f[f.method == "ensemble"].groupby("iso3")}

    print("3/7 generation mix + least-cost optimisation, all scenarios")
    states = M.prepare_states(con)
    costs = O.cost_inputs(con)
    adj = load_adjustments(con)
    T, Y, LT, LY = run_scenarios(states, base, intervals, adj, costs, list(SCENARIOS))
    put(con, "fc_tech", T); put(con, "fc_year", Y); put(con, "lp_tech", LT); put(con, "lp_year", LY)
    put(con, "scenarios", pd.DataFrame([dict(id=k, name=v["name"], plain=v["plain"], levers=json.dumps(levers_for(k)))
                                        for k, v in SCENARIOS.items()]))

    print("4/7 explanations (SHAP)")
    sh, glob, gap = shap_tables(ml, p, meta)
    put(con, "shap_country", sh); put(con, "shap_global", glob)

    print("5/7 project realisation (US EIA-860M)")
    r = R.train_and_evaluate()
    put(con, "real_by_status", r["by_status"]); put(con, "real_by_tech", r["by_tech"])
    put(con, "real_coefs", r["coefs"]); put(con, "real_pipeline", r["pipeline"])
    put(con, "real_projects", r["projects"].head(400)[["Plant Name", "Plant State", "Technology", "tech", "status", "mw",
                                                        "planned_year", "p_built", "expected_mw"]]
        .rename(columns={"Plant Name": "plant", "Plant State": "state", "Technology": "technology"}))

    print("6/7 validation extras")
    ab = ablation(p)
    put(con, "bt_ablation", ab)
    mb = mix_backtest(con, p)
    put(con, "bt_mix", mb)
    # numerical consistency checks
    chk = T.groupby(["scenario", "iso3", "year"]).gen_twh.sum().reset_index().merge(Y, on=["scenario", "iso3", "year"])
    c1 = float((chk.gen_twh - chk.generation_twh).abs().max())
    lchk = LT.groupby(["scenario", "iso3", "year"]).gen_twh.sum().reset_index().merge(
        Y[["scenario", "iso3", "year", "demand_twh"]], on=["scenario", "iso3", "year"])
    ratio = pd.Series({k: v["gen_ratio"] for k, v in states.items()})
    # LP: generation minus battery losses must equal required generation; with no battery built gap ~ 0
    lchk["need"] = lchk.demand_twh * lchk.iso3.map(ratio)
    c2 = float(((lchk.gen_twh - lchk.need) / lchk.need).abs().max())
    validation = dict(
        run_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        consistency=dict(
            max_abs_gap_sum_of_fuels_vs_total_twh=c1,
            lp_max_relative_gap_generation_vs_requirement=c2,
            negative_generation_rows=int((T.gen_twh < -1e-9).sum()),
            lp_infeasible=int((LY.status != "optimal").sum()), lp_solved=int((LY.status == "optimal").sum())),
        shap_additivity_max_gap=gap,
        realization=r["evaluation"],
        coverage=dict(countries_in_ember=int(con.sql("select count(*) from countries").fetchall()[0][0]),
                      countries_forecast=int(Y.iso3.nunique()),
                      countries_with_gdp_projection=int(meta.has_gdp_projection.sum())),
    )
    (PROCESSED / "validation.json").write_text(json.dumps(validation, indent=1))

    print("7/7 snapshots for the revision archive")
    run_id = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%M")
    save_snapshot(run_id, f"Forecast run {run_id}", "live", Y, T, reason)
    if not (SNAP / "reconstructed_2023").exists():
        # A genuine earlier vintage is not available (the archive starts today), so we
        # RECONSTRUCT what the same models would have said using data only through 2023.
        p23 = p.copy()
        p23.loc[p23.year > 2023, ["demand_twh", "le_pc", "g_e5"]] = np.nan
        f23, _, _, _, _ = D.production(p23)
        base23 = {iso: d.sort_values("year").demand_twh.values for iso, d in f23[f23.method == "ensemble"].groupby("iso3")}
        T23, Y23, _, _ = run_scenarios(M.prepare_states(con, asof=2023), base23, intervals, {}, costs,
                                       ["current_policies"], with_lp=False)
        save_snapshot("reconstructed_2023", "Reconstructed: data through 2023", "reconstructed", Y23, T23,
                      "Same models re-run using only data up to 2023. Not a forecast that was actually published.")
    con.close()
    os.replace(tmp, DB_PATH)
    print(f"done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main(" ".join(sys.argv[1:]) or "Manual run")
