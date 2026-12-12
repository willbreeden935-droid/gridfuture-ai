"""Engine B - infrastructure realisation: "Of the projects that are announced, how many get built?"

Data: US EIA Form 860M generator inventories. We take every PLANNED generator listed in
the December 2016-2021 inventories and check whether it is OPERATING in the October 2026
inventory. That gives real, observed outcomes for ~15,000 planned generators.

Model: logistic regression on development status, technology, size, time-to-planned-date
and owner type. Trained on the 2016-2019 vintages, tested on 2020-2021 (later in time, so
no look-ahead). Calibration (do predicted 70% chances happen ~70% of the time?) is reported.

SCOPE WARNING: this model is trained on US projects only. It is applied to the current US
pipeline. For other countries no project-level outcome data is connected, so NO per-project
probabilities are produced there -- the platform uses clearly labelled scenario assumptions.
"""
import warnings

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score

from .config import RAW

warnings.filterwarnings("ignore")
VINTAGES = [2016, 2017, 2018, 2019, 2020, 2021]
LATEST = ("eia860m_2026_10.xlsx", 2026, 10)
STATUS_PLAIN = {
    "P": "Planned, no regulatory approvals yet", "L": "Regulatory approvals pending",
    "T": "Approvals received, not under construction", "U": "Under construction (50% or less complete)",
    "V": "Under construction (more than 50% complete)", "TS": "Construction complete, not yet operating",
    "OT": "Other",
}


def tech_group(t):
    t = str(t).lower()
    if "solar" in t: return "solar"
    if "offshore" in t: return "offshore_wind"
    if "wind" in t: return "wind"
    if "batter" in t or "storage" in t or "flywheel" in t: return "storage"
    if "natural gas" in t: return "gas"
    if "nuclear" in t: return "nuclear"
    if "hydro" in t: return "hydro"
    if "coal" in t: return "coal"
    return "other"


def read_sheet(fname, sheet):
    raw = pd.read_excel(RAW / fname, sheet_name=sheet, header=None, dtype=str)
    hdr = next(i for i in range(6) if "Plant ID" in raw.iloc[i].astype(str).str.strip().tolist())
    df = raw.iloc[hdr + 1:].copy()
    df.columns = [str(c).replace("\n", " ").strip() for c in raw.iloc[hdr]]
    df = df[pd.to_numeric(df["Plant ID"], errors="coerce").notna()]
    df["key"] = df["Plant ID"].str.strip() + "|" + df["Generator ID"].str.strip()
    cap = [c for c in df.columns if c.startswith("Nameplate Capacity")][0]
    df["mw"] = pd.to_numeric(df[cap], errors="coerce")
    return df


def planned(fname, vy, vm=12):
    d = read_sheet(fname, "Planned")
    d["status"] = d["Status"].str.extract(r"\((\w+)\)")[0].fillna("OT")
    d["tech"] = d["Technology"].map(tech_group)
    py = pd.to_numeric(d["Planned Operation Year"], errors="coerce")
    pm = pd.to_numeric(d["Planned Operation Month"], errors="coerce").fillna(6)
    d["months_out"] = ((py - vy) * 12 + (pm - vm)).clip(-12, 120)
    d["planned_ym"] = py * 12 + pm
    d["planned_year"] = py
    d["utility"] = d["Sector"].str.contains("Utility", na=False).astype(int)
    d["vintage"] = vy
    return d[["key", "vintage", "status", "tech", "mw", "months_out", "planned_ym", "planned_year", "utility",
              "Plant Name", "Plant State", "Technology"]].dropna(subset=["mw", "months_out"])


def build_dataset():
    op = pd.concat([read_sheet(LATEST[0], "Operating"), read_sheet(LATEST[0], "Retired")])
    op["op_ym"] = pd.to_numeric(op["Operating Year"], errors="coerce") * 12 + pd.to_numeric(op["Operating Month"], errors="coerce")
    op_ym = op.dropna(subset=["op_ym"]).groupby("key").op_ym.min()
    frames = []
    for vy in VINTAGES:
        d = planned(f"eia860m_{vy}_12.xlsx", vy)
        d["op_ym"] = d.key.map(op_ym)
        d["realized"] = (d.op_ym.notna() & (d.op_ym >= vy * 12 + 1)).astype(int)
        d["delay_months"] = np.where(d.realized == 1, d.op_ym - d.planned_ym, np.nan)
        frames.append(d)
    return pd.concat(frames, ignore_index=True)


def features(d, cols=None):
    X = pd.DataFrame({"log_mw": np.log1p(d.mw), "months_out": d.months_out / 12.0, "utility": d.utility})
    X = pd.concat([X, pd.get_dummies(d.status, prefix="st").astype(float),
                   pd.get_dummies(d.tech, prefix="t").astype(float)], axis=1)
    if cols is not None:
        X = X.reindex(columns=cols, fill_value=0.0)
    return X


def train_and_evaluate():
    ds = build_dataset()
    tr, te = ds[ds.vintage <= 2019], ds[ds.vintage >= 2020]
    Xtr = features(tr)
    cols = list(Xtr.columns)
    model = LogisticRegression(max_iter=2000, C=1.0).fit(Xtr, tr.realized)
    p = model.predict_proba(features(te, cols))[:, 1]
    base = np.full(len(te), tr.realized.mean())
    st_rate = tr.groupby("status").realized.mean()
    p_status = te.status.map(st_rate).fillna(tr.realized.mean()).values
    bins = pd.cut(p, [0, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1.0], include_lowest=True)
    rel = (pd.DataFrame({"p": p, "y": te.realized.values, "bin": bins}).groupby("bin", observed=True)
           .agg(n=("y", "size"), predicted=("p", "mean"), observed=("y", "mean")).reset_index())
    rel["bin"] = rel.bin.astype(str)
    ev = dict(
        n_train=int(len(tr)), n_test=int(len(te)),
        train_vintages="Dec 2016-2019", test_vintages="Dec 2020-2021", outcome_checked="Oct 2026",
        base_rate_train=float(tr.realized.mean()), base_rate_test=float(te.realized.mean()),
        brier_model=float(brier_score_loss(te.realized, p)),
        brier_status_only=float(brier_score_loss(te.realized, p_status)),
        brier_base_rate=float(brier_score_loss(te.realized, base)),
        auc_model=float(roc_auc_score(te.realized, p)),
        auc_status_only=float(roc_auc_score(te.realized, p_status)),
        mw_predicted_gw=float((p * te.mw).sum() / 1000), mw_actual_gw=float((te.realized * te.mw).sum() / 1000),
        mw_announced_gw=float(te.mw.sum() / 1000),
        reliability=rel.round(3).to_dict("records"),
    )
    by_status = (ds.groupby("status").agg(n=("realized", "size"), built_share=("realized", "mean"),
                                          median_delay_months=("delay_months", "median")).reset_index())
    by_status["plain"] = by_status.status.map(STATUS_PLAIN)
    by_tech = (ds.groupby("tech").agg(n=("realized", "size"), built_share=("realized", "mean"),
                                      mw_built_share=("mw", lambda x: (x * ds.loc[x.index, "realized"]).sum() / x.sum()),
                                      median_delay_months=("delay_months", "median")).reset_index())
    coefs = pd.DataFrame({"feature": cols, "coef": model.coef_[0]}).sort_values("coef")
    # final model on all vintages, applied to today's US pipeline
    final = LogisticRegression(max_iter=2000, C=1.0).fit(features(ds, cols), ds.realized)
    cur = planned(LATEST[0], LATEST[1], LATEST[2])
    cur["p_built"] = final.predict_proba(features(cur, cols))[:, 1]
    cur["expected_mw"] = cur.p_built * cur.mw
    pipe = (cur.groupby(["tech", "planned_year"]).agg(projects=("mw", "size"), announced_mw=("mw", "sum"),
                                                      expected_mw=("expected_mw", "sum")).reset_index())
    return dict(evaluation=ev, by_status=by_status, by_tech=by_tech, coefs=coefs, pipeline=pipe,
                projects=cur.sort_values("mw", ascending=False), dataset=ds)


if __name__ == "__main__":
    r = train_and_evaluate()
    e = r["evaluation"]
    print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in e.items() if k != "reliability"})
    print(pd.DataFrame(e["reliability"]).to_string())
    print(r["by_status"].round(2).to_string())
    print(r["by_tech"].round(2).to_string())
    print(r["pipeline"].groupby("tech")[["announced_mw", "expected_mw"]].sum().round(0))
