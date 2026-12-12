"""Normalise every raw download into one DuckDB database (data/gridfuture.duckdb).

Run:  python -m gridfuture.build_db

Every table carries a `kind` idea: OBSERVED (reported by the source),
ESTIMATE (third-party estimate/projection) or MODEL (made by GridFuture).
This script only writes OBSERVED and third-party ESTIMATE data. Model output
is written later by gridfuture.run_models.
"""
import json
import warnings

import duckdb
import numpy as np
import pandas as pd

from .config import DB_PATH, EMBER_TO_TECH, FORECAST_END, PROCESSED, RAW, REGISTRY

warnings.filterwarnings("ignore")

ATB_TECHS = {  # display_name in NREL ATB 2024 -> our key
    "Utility PV - Class 5": "solar",
    "Land-Based Wind - Class 4 - Technology 1": "wind",
    "NG 2-on-1 Combined Cycle (F-Frame)": "gas",
    "Coal-new": "coal",
    "Nuclear - Large": "nuclear",
    "Utility-Scale Battery Storage - 4Hr": "battery",
}


def atb_slim():
    """Reduce the 100 MB NREL ATB file to the handful of numbers we use."""
    out = PROCESSED / "atb_slim.csv"
    full = RAW / "atb_full.csv"
    if out.exists() and not full.exists():
        return pd.read_csv(out)
    d = pd.read_csv(full, low_memory=False)
    d = d[(d.core_metric_case == "Market") & (d.crpyears == 30)
          & d.display_name.isin(ATB_TECHS)
          & d.core_metric_parameter.isin(["CAPEX", "Fixed O&M", "Variable O&M", "Heat Rate", "Fuel"])]
    d = (d.groupby(["display_name", "scenario", "core_metric_parameter", "core_metric_variable"])
         .value.mean().reset_index())
    d["tech"] = d.display_name.map(ATB_TECHS)
    d = d.rename(columns={"core_metric_parameter": "metric", "core_metric_variable": "year"})
    d = d[["tech", "scenario", "metric", "year", "value"]]
    d.to_csv(out, index=False)
    full.unlink()  # 100 MB; the slim file plus the ingest log (URL + checksum) are enough to reproduce
    return d


def wb(name):
    d = pd.DataFrame(json.loads((RAW / f"wb_{name}.json").read_text()))
    return d.dropna(subset=["value"]).rename(columns={"value": name})


def main():
    con = duckdb.connect(str(DB_PATH))

    # ---------------- Ember: observed generation, capacity, emissions, demand
    e = pd.read_csv(RAW / "ember_yearly.csv", low_memory=False)
    e = e.rename(columns={"ISO 3 code": "iso3", "Year": "year", "Electricity source": "src",
                          "Generation (TWh)": "gen_twh", "Capacity (GW)": "cap_gw",
                          "Emissions (MtCO2e)": "emis_mt", "Area": "name"})
    c = e[e["Area type"] == "Country or economy"].copy()
    countries = (c.sort_values("year").groupby("iso3").last().reset_index()
                 [["iso3", "name", "Continent", "Ember region", "EU member", "OECD member", "G20 member"]])
    countries.columns = ["iso3", "name", "continent", "region", "eu", "oecd", "g20"]

    hist = c[c.src.isin(EMBER_TO_TECH)].copy()
    hist["tech"] = hist.src.map(EMBER_TO_TECH)
    hist = hist[["iso3", "year", "tech", "gen_twh", "cap_gw", "emis_mt"]]

    piv = c[c.src.isin(["Demand", "Total generation", "Net imports"])].pivot_table(
        index=["iso3", "year"], columns="src", values="gen_twh").reset_index()
    piv.columns = ["iso3", "year", "demand_twh", "net_imports_twh", "total_gen_twh"]
    tot = c[c.src == "Total generation"][["iso3", "year", "emis_mt", "Emissions intensity (gCO2e/kWh)"]]
    tot.columns = ["iso3", "year", "emissions_mt", "intensity_g_kwh"]
    cy = piv.merge(tot, on=["iso3", "year"], how="left")
    # a year is "complete" only if demand and all fuels were reported
    cy = cy.dropna(subset=["demand_twh", "total_gen_twh"])

    regions = e[(e["Area type"] == "Region") & e.src.isin(list(EMBER_TO_TECH) + ["Demand", "Total generation"])]
    regions = regions[["name", "year", "src", "gen_twh", "cap_gw", "emis_mt"]]

    # ---------------- Ember monthly (near-real-time where it exists)
    m = pd.read_csv(RAW / "ember_monthly.csv", low_memory=False)
    m = m.rename(columns={"ISO 3 code": "iso3", "Date": "date", "Electricity source": "src",
                          "Generation (TWh)": "gen_twh", "Area type": "atype"})
    m = m[(m.atype == "Country or economy") & m.src.isin(list(EMBER_TO_TECH) + ["Demand", "Total generation"])]
    m["tech"] = m.src.map(EMBER_TO_TECH).fillna(m.src.str.lower().str.replace(" ", "_"))
    monthly = m[["iso3", "date", "tech", "gen_twh"]].dropna()

    # ---------------- World Bank drivers (observed) + projections (third-party estimates)
    drv = None
    for n in ["population", "gdp_ppp", "urban_share", "elec_access", "industry_share", "land_km2"]:
        d = wb(n)
        drv = d if drv is None else drv.merge(d, on=["iso3", "year"], how="outer")
    drv = drv[drv.iso3.isin(countries.iso3)]
    pp = pd.DataFrame(json.loads((RAW / "wb_pop_projection.json").read_text())).dropna()
    pp = pp[pp.iso3.isin(countries.iso3)].rename(columns={"value": "population"})

    g = pd.read_csv(RAW / "owid_gdp_growth.csv")
    g.columns = ["entity", "iso3", "year", "obs", "proj"]
    g["gdp_growth_pct"] = g.obs.fillna(g.proj)
    g["is_projection"] = g.obs.isna()
    gdp_growth = g.dropna(subset=["gdp_growth_pct", "iso3"])[["iso3", "year", "gdp_growth_pct", "is_projection"]]

    # Driver table to 2050. Population: World Bank projection. GDP: IMF growth to its
    # last projected year, then growth per person converges linearly to 1.5%/yr by 2050
    # (ASSUMPTION, documented in METHODOLOGY.md).
    rows = []
    for iso, d in drv.groupby("iso3"):
        d = d.set_index("year").sort_index()
        d = d.reindex(range(1990, FORECAST_END + 1))
        p = pp[pp.iso3 == iso].set_index("year").population
        last_pop_obs = d.population.last_valid_index()
        if last_pop_obs is None:
            continue
        if len(p):  # splice projection growth rates on to the last observed value
            for y in range(last_pop_obs + 1, FORECAST_END + 1):
                if y in p.index and (y - 1) in p.index:
                    d.loc[y, "population"] = d.loc[y - 1, "population"] * p[y] / p[y - 1]
        d["population"] = d.population.ffill()
        gg = gdp_growth[gdp_growth.iso3 == iso].set_index("year").gdp_growth_pct
        last_gdp = d.gdp_ppp.last_valid_index()
        d["gdp_kind"] = np.where(d.gdp_ppp.notna(), "OBSERVED", "ESTIMATE")
        if last_gdp is not None:
            last_imf = gg.index.max() if len(gg) else last_gdp
            pc_end = None
            for y in range(last_gdp + 1, FORECAST_END + 1):
                popg = d.loc[y, "population"] / d.loc[y - 1, "population"] - 1
                if y in gg.index:
                    gr = gg[y] / 100
                    pc_end = gr - popg
                else:
                    if pc_end is None:
                        pc_end = 0.015
                    w = (y - last_imf) / max(1, FORECAST_END - last_imf)
                    gr = popg + (1 - w) * float(np.clip(pc_end, -0.01, 0.06)) + w * 0.015
                d.loc[y, "gdp_ppp"] = d.loc[y - 1, "gdp_ppp"] * (1 + gr)
        for col in ["urban_share", "elec_access", "industry_share", "land_km2"]:
            d[col] = d[col].ffill()   # held at last observed value in the future
        d["iso3"] = iso
        rows.append(d.reset_index().rename(columns={"index": "year"}))
    drivers = pd.concat(rows, ignore_index=True)

    # ---------------- Climate (World Bank CCKP, CMIP6 ensemble median)
    clim = None
    for var in ("cdd65", "hdd65"):
        for ssp in ("historical", "ssp245", "ssp585"):
            j = json.loads((RAW / f"cckp_{var}_{ssp}.json").read_text())["data"]
            s = pd.DataFrame([{"iso3": k, f"{var}_{ssp}": list(v.values())[0]} for k, v in j.items() if v])
            clim = s if clim is None else clim.merge(s, on="iso3", how="outer")
    clim = clim[clim.iso3.isin(countries.iso3)]

    # ---------------- Costs and prices
    atb = atb_slim()
    l = pd.read_csv(RAW / "owid_lcoe.csv")
    lcoe = l.melt(id_vars=["entity", "code", "year"], var_name="tech", value_name="lcoe_usd_kwh").dropna(subset=["lcoe_usd_kwh"])
    px = pd.read_excel(RAW / "wb_commodities_annual.xlsx", sheet_name="Annual Prices (Real)", header=None)
    hdr = px.iloc[6].tolist()
    want = {"Coal, Australian": "coal_usd_t", "Natural gas, US": "gas_us_usd_mmbtu",
            "Natural gas, Europe": "gas_eu_usd_mmbtu", "Liquefied natural gas, Japan": "lng_jp_usd_mmbtu",
            "Crude oil, Brent": "brent_usd_bbl"}
    cols = {i: want[h] for i, h in enumerate(hdr) if h in want}
    body = px.iloc[8:].copy()
    body = body[pd.to_numeric(body[0], errors="coerce").notna()]
    prices = pd.DataFrame({"year": body[0].astype(int)})
    for i, n in cols.items():
        prices[n] = pd.to_numeric(body[i], errors="coerce").values
    prices = prices[prices.year >= 1990]

    # ---------------- Source registry (licensing file is written by the research step)
    lic = REGISTRY / "source_licensing.json"
    sources = pd.DataFrame(json.loads(lic.read_text())) if lic.exists() else pd.DataFrame()
    ingest = pd.DataFrame(json.loads((REGISTRY / "ingest_log.json").read_text()))

    for name, df in dict(countries=countries, elec_hist=hist, country_year=cy, region_hist=regions,
                         monthly=monthly, drivers=drivers, climate=clim, atb_costs=atb, lcoe=lcoe,
                         commodity_prices=prices, gdp_growth=gdp_growth, ingest_log=ingest).items():
        con.register("df_tmp", df)
        con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM df_tmp")
        con.unregister("df_tmp")
        print(f"{name:18s} {len(df):8d} rows")
    if len(sources):
        for col in sources.columns:
            sources[col] = sources[col].astype(str)
        con.register("df_tmp", sources)
        con.execute("CREATE OR REPLACE TABLE sources AS SELECT * FROM df_tmp")
        print(f"{'sources':18s} {len(sources):8d} rows")
    con.close()


if __name__ == "__main__":
    main()
