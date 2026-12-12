"""Engine A - electricity demand forecasting.

Four methods are compared, then blended:
  trend     straight-line continuation of the last 10 years (the simple baseline)
  ets       classic time-series model (damped Holt exponential smoothing)
  econ      econometric panel regression: demand per person follows income per person
  ml        gradient-boosted trees trained on all countries at once
  ensemble  blend of ets + econ + ml (ets and ml fade out at long horizons because
            they can only be tested up to 10 years ahead)

All work is done on "electricity demand per person" in logs; totals are obtained by
multiplying by population. No model here sees data after the forecast origin.
"""
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from sklearn.ensemble import HistGradientBoostingRegressor
from statsmodels.tsa.holtwinters import ExponentialSmoothing

warnings.filterwarnings("ignore")

ML_FEATURES = ["le_pc", "lgdp_pc", "urban_share", "elec_access", "industry_share",
               "g_e5", "g_gdp5", "g_pop5", "cdd", "h"]
FEATURE_PLAIN = {
    "le_pc": "Current electricity use per person",
    "lgdp_pc": "Income per person (GDP per capita)",
    "urban_share": "Share of people living in cities",
    "elec_access": "Share of people with electricity access",
    "industry_share": "Industry's share of the economy",
    "g_e5": "Recent 5-year growth in electricity use per person",
    "g_gdp5": "Recent 5-year income growth",
    "g_pop5": "Recent 5-year population growth",
    "cdd": "How hot the climate is (cooling degree days)",
    "h": "How many years ahead the forecast looks",
}
ML_MAX_H = 10


def load_panel(con):
    p = con.sql("""
        select d.iso3, d.year, cy.demand_twh, d.population, d.gdp_ppp, d.urban_share,
               d.elec_access, d.industry_share, c.cdd65_historical as cdd
        from drivers d left join country_year cy using (iso3, year)
        left join climate c using (iso3) order by 1, 2""").df()
    p.loc[p.demand_twh <= 0, "demand_twh"] = np.nan
    p["le_pc"] = np.log(p.demand_twh * 1e9 / p.population)
    p["lgdp_pc"] = np.log(p.gdp_ppp / p.population)
    p["lpop"] = np.log(p.population)
    g = p.groupby("iso3")
    p["g_e5"] = (p.le_pc - g.le_pc.shift(5)) / 5
    p["g_gdp5"] = (p.lgdp_pc - g.lgdp_pc.shift(5)) / 5
    p["g_pop5"] = (p.lpop - g.lpop.shift(5)) / 5
    return p


def weights(h):
    """Blend weights (ets, econ, ml) for forecast horizon h."""
    fade = float(np.clip(1 - (h - 5) / 10, 0, 1))
    w_e, w_m = fade / 3, (fade / 3 if h <= ML_MAX_H else 0.0)
    return w_e, 1 - w_e - w_m, w_m


# ------------------------------------------------------------------ fitting
def fit_econ(p, T):
    d = p[p.year <= T].copy()
    g = d.groupby("iso3")
    d["dle"] = d.le_pc - g.le_pc.shift(1)
    d["dlg"] = d.lgdp_pc - g.lgdp_pc.shift(1)
    d["le_lag"] = g.le_pc.shift(1)
    d["lg_lag"] = g.lgdp_pc.shift(1)
    d["dlg_x"] = d.dlg * d.lg_lag
    d = d.dropna(subset=["dle", "dlg", "le_lag", "lg_lag"])
    d = d[(d.dle.abs() < 0.3) & (d.dlg.abs() < 0.3)]      # drop wars / data breaks
    X = sm.add_constant(d[["dlg", "dlg_x", "le_lag", "lg_lag"]])
    return sm.OLS(d.dle, X).fit()


def fit_ml(p, T, seed=0):
    rows = []
    base = p[p.year <= T].dropna(subset=["le_pc", "lgdp_pc", "g_e5"])
    lookup = p.set_index(["iso3", "year"]).le_pc
    for h in range(1, ML_MAX_H + 1):
        b = base[base.year <= T - h].copy()
        b["h"] = h
        b["y"] = lookup.reindex(list(zip(b.iso3, b.year + h))).values - b.le_pc.values
        rows.append(b)
    tr = pd.concat(rows).dropna(subset=["y"])
    tr = tr[tr.y.abs() / tr.h < 0.25]
    m = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.05, max_depth=4,
                                      min_samples_leaf=30, l2_regularization=1.0, random_state=seed)
    m.fit(tr[ML_FEATURES], tr.y)
    return m, tr


# ------------------------------------------------------------------ forecasting one country
def _trend(le, H):
    y = le[-10:]
    x = np.arange(len(y))
    slope = np.polyfit(x, y, 1)[0] if len(y) >= 3 else 0.0
    return le[-1] + slope * np.arange(1, H + 1)


def _ets(le, H):
    try:
        y = le[-25:]
        if len(y) < 8:
            raise ValueError
        f = ExponentialSmoothing(y, trend="add", damped_trend=True).fit()
        out = np.asarray(f.forecast(H))
        if not np.all(np.isfinite(out)):
            raise ValueError
        return out
    except Exception:
        return _trend(le, H)


def _econ(model, le0, lg_path, lg0):
    b = model.params
    out, le, lg = [], le0, lg0
    for lg_next in lg_path:
        dlg = lg_next - lg
        dle = b["const"] + b["dlg"] * dlg + b["dlg_x"] * dlg * lg + b["le_lag"] * le + b["lg_lag"] * lg
        le, lg = le + float(np.clip(dle, -0.08, 0.15)), lg_next
        out.append(le)
    return np.array(out)


def forecast_country(hist, T, H, econ, ml, lg_path, lpop_path):
    """hist: rows of one country with year<=T. Returns dict of method -> log TOTAL demand path."""
    hist = hist.dropna(subset=["le_pc"])
    le = hist.le_pc.values
    last = hist.iloc[-1]
    res = {"trend": _trend(le, H), "ets": _ets(le, H)}
    res["econ"] = _econ(econ, last.le_pc, lg_path, last.lgdp_pc) if np.isfinite(last.lgdp_pc) else res["ets"]
    mlp = np.full(H, np.nan)
    if ml is not None and np.isfinite(last.lgdp_pc) and np.isfinite(last.g_e5):
        X = pd.DataFrame([{**{f: last[f] for f in ML_FEATURES if f != "h"}, "h": h}
                          for h in range(1, min(H, ML_MAX_H) + 1)])[ML_FEATURES]
        mlp[:len(X)] = last.le_pc + ml.predict(X)
    res["ml"] = mlp
    ens = np.empty(H)
    for i in range(H):
        we, wc, wm = weights(i + 1)
        if not np.isfinite(mlp[i]):
            wc, wm = wc + wm, 0.0
        ens[i] = we * res["ets"][i] + wc * res["econ"][i] + wm * (mlp[i] if wm else 0.0)
    res["ensemble"] = ens
    lp = lpop_path + np.log(1e-9)          # per-person kWh -> total TWh
    return {k: v + lp for k, v in res.items()}


# ------------------------------------------------------------------ backtest
def backtest(p, origins=(2005, 2008, 2011, 2014, 2017, 2019), horizons=(1, 3, 5, 10)):
    """Rolling-origin backtest. Driver paths use ONLY information available at the
    origin (the last 5 years' growth is assumed to continue), because historical
    vintages of IMF/UN projections are not available to us. This avoids look-ahead bias."""
    recs = []
    actual = p.set_index(["iso3", "year"]).demand_twh
    Hmax = max(horizons)
    for T in origins:
        econ = fit_econ(p, T)
        ml, _ = fit_ml(p, T)
        for iso, d in p[p.year <= T].groupby("iso3"):
            dd = d.dropna(subset=["le_pc"])
            if len(dd) < 8 or dd.year.max() != T:
                continue
            last = dd.iloc[-1]
            gg = last.g_gdp5 if np.isfinite(last.g_gdp5) else 0.02
            gp = last.g_pop5 if np.isfinite(last.g_pop5) else 0.01
            steps = np.arange(1, Hmax + 1)
            f = forecast_country(d, T, Hmax, econ, ml, last.lgdp_pc + gg * steps, last.lpop + gp * steps)
            for h in horizons:
                a = actual.get((iso, T + h), np.nan)
                if not np.isfinite(a):
                    continue
                for mname, path in f.items():
                    if np.isfinite(path[h - 1]):
                        recs.append((T, iso, h, mname, a, float(np.exp(path[h - 1]))))
    bt = pd.DataFrame(recs, columns=["origin", "iso3", "h", "method", "actual", "pred"])
    bt["err"] = bt.pred - bt.actual
    bt["ape"] = bt.err.abs() / bt.actual
    bt["lerr"] = np.log(bt.actual / bt.pred)
    return bt


def metrics(bt):
    # compare every method on exactly the same country-origin-horizon cases
    full = bt.pivot_table(index=["origin", "iso3", "h"], columns="method", values="pred").dropna().index
    b = bt.set_index(["origin", "iso3", "h"]).loc[full].reset_index()
    g = b.groupby(["method", "h"])
    m = pd.DataFrame({
        "n": g.size(),
        "mape_pct": g.ape.mean() * 100,
        "median_ape_pct": g.ape.median() * 100,
        "wape_pct": g.apply(lambda x: x.err.abs().sum() / x.actual.sum() * 100),
        "mae_twh": g.err.apply(lambda x: x.abs().mean()),
        "rmse_twh": g.err.apply(lambda x: float(np.sqrt((x ** 2).mean()))),
        "bias_pct": g.apply(lambda x: x.err.sum() / x.actual.sum() * 100),
    }).reset_index()
    return m


def interval_table(bt, lo=0.1, hi=0.9):
    """80% interval multipliers by horizon from ensemble backtest errors."""
    e = bt[bt.method == "ensemble"]
    q = e.groupby("h").lerr.quantile([lo, hi]).unstack()
    q.columns = ["lo", "hi"]
    hs = np.arange(1, 40)
    known = q.index.values
    out = pd.DataFrame({"h": hs})
    for col in ("lo", "hi"):
        v = np.interp(hs, known, q[col].values)
        beyond = hs > known.max()
        v[beyond] = q[col].values[-1] * np.sqrt(hs[beyond] / known.max())   # widen like sqrt(time)
        out[col] = v
    return out


def coverage_test(bt):
    """Calibrate intervals on early origins, test on later ones (out-of-sample)."""
    e = bt[bt.method == "ensemble"]
    cal, test = e[e.origin <= 2011], e[e.origin >= 2014]
    q = cal.groupby("h").lerr.quantile([0.1, 0.9]).unstack()
    rows = []
    for h, t in test.groupby("h"):
        if h in q.index:
            inside = ((t.lerr >= q.loc[h, 0.1]) & (t.lerr <= q.loc[h, 0.9])).mean()
            rows.append({"h": int(h), "n": len(t), "target_pct": 80.0, "actual_coverage_pct": round(inside * 100, 1)})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ production forecast
def production(p, end=2050):
    """Forecast every country from its own last observed year to `end`."""
    econ = fit_econ(p, 2100)
    ml, train = fit_ml(p, 2100)
    out, meta = [], []
    for iso, d in p.groupby("iso3"):
        dd = d.dropna(subset=["le_pc"])
        if len(dd) < 8:
            continue
        T = int(dd.year.max())
        fut = d[(d.year > T) & (d.year <= end)]
        H = len(fut)
        lg = fut.lgdp_pc.values
        if not np.all(np.isfinite(lg)):       # no GDP projection: assume 1.5%/yr per person
            base = dd.lgdp_pc.dropna()
            lg = (base.iloc[-1] if len(base) else 9.0) + 0.015 * np.arange(1, H + 1)
        f = forecast_country(d[d.year <= T], T, H, econ, ml, lg, fut.lpop.values)
        for k, v in f.items():
            out.append(pd.DataFrame({"iso3": iso, "year": fut.year.values, "method": k, "demand_twh": np.exp(v)}))
        meta.append({"iso3": iso, "last_obs_year": T, "last_obs_twh": float(dd.demand_twh.iloc[-1]),
                     "has_gdp_projection": bool(np.all(np.isfinite(fut.lgdp_pc.values))),
                     "n_hist_years": len(dd)})
    return pd.concat(out, ignore_index=True), pd.DataFrame(meta), econ, ml, train
