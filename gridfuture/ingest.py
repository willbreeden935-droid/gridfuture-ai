"""Download every connected public dataset and record exactly what was retrieved.

Run:  python -m gridfuture.ingest            (download anything missing)
      python -m gridfuture.ingest --refresh  (re-download everything)

Each download is logged to data/registry/ingest_log.json with the URL, time,
size and checksum. If a download fails it is logged as FAILED -- the platform
never silently substitutes made-up data.
"""
import hashlib
import json
import sys
import time
from datetime import datetime, timezone

import requests

from .config import RAW, REGISTRY

UA = {"User-Agent": "GridFutureAI-research/0.1 (academic project)"}
LOG = REGISTRY / "ingest_log.json"

WB_INDICATORS = {
    "SP.POP.TOTL": "population",
    "NY.GDP.MKTP.PP.KD": "gdp_ppp",
    "SP.URB.TOTL.IN.ZS": "urban_share",
    "EG.ELC.ACCS.ZS": "elec_access",
    "NV.IND.TOTL.ZS": "industry_share",
    "AG.LND.TOTL.K2": "land_km2",
}
CCKP = "https://cckpapi.worldbank.org/cckp/v1/cmip6-x0.25_climatology_{var}_climatology_annual_{period}_median_{ssp}_ensemble_all_mean/all_countries?_format=json"
EIA_ARCHIVE = "https://www.eia.gov/electricity/data/eia860m/archive/xls/december_generator{y}.xlsx"

FILES = {
    # id: (source_id, url, filename)
    "ember_yearly": ("ember_yearly", "https://files.ember-energy.org/public-downloads/generation/outputs/release_generation_yearly_global.csv", "ember_yearly.csv"),
    "ember_monthly": ("ember_monthly", "https://files.ember-energy.org/public-downloads/generation/outputs/release_generation_monthly_global.csv", "ember_monthly.csv"),
    "owid_energy": ("owid_energy", "https://owid-public.owid.io/data/energy/owid-energy-data.csv", "owid_energy.csv"),
    "owid_lcoe": ("owid_lcoe", "https://ourworldindata.org/grapher/levelized-cost-of-energy.csv?v=1&csvType=full&useColumnShortNames=true", "owid_lcoe.csv"),
    "owid_gdp_growth": ("owid_gdp_growth", "https://ourworldindata.org/grapher/real-gdp-growth.csv?v=1&csvType=full&useColumnShortNames=true", "owid_gdp_growth.csv"),
    "wb_pink_sheet": ("wb_pink_sheet", "https://thedocs.worldbank.org/en/doc/5d903e848db1d1b83e0ec8f744e55570-0350012021/related/CMO-Historical-Data-Annual.xlsx", "wb_commodities_annual.xlsx"),
    "wri_gppd": ("wri_gppd", "https://raw.githubusercontent.com/wri/global-power-plant-database/master/output_database/global_power_plant_database.csv", "wri_gppd.csv"),
    "world_geo": ("natural_earth", "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_110m_admin_0_countries.geojson", "world.geojson"),
    "eia860m_latest": ("eia_860m", "https://www.eia.gov/electricity/data/eia860m/xls/october_generator2026.xlsx", "eia860m_2026_10.xlsx"),
}
for _y in (2016, 2017, 2018, 2019, 2020, 2021):
    FILES[f"eia860m_{_y}"] = ("eia_860m", EIA_ARCHIVE.format(y=_y), f"eia860m_{_y}_12.xlsx")
for _var in ("cdd65", "hdd65"):
    for _period, _ssp in (("1995-2014", "historical"), ("2040-2059", "ssp245"), ("2040-2059", "ssp585")):
        FILES[f"cckp_{_var}_{_ssp}"] = ("wb_cckp", CCKP.format(var=_var, period=_period, ssp=_ssp), f"cckp_{_var}_{_ssp}.json")


def _get(url, tries=3, timeout=180):
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=timeout)
            if r.status_code == 200:
                return r
            last = f"HTTP {r.status_code}"
        except Exception as e:  # network error
            last = repr(e)[:200]
        time.sleep(2 + 3 * i)
    raise RuntimeError(last)


def _log_entry(key, source_id, url, path=None, error=None):
    e = {"key": key, "source_id": source_id, "url": url,
         "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    if error:
        e.update(status="FAILED", error=error)
    else:
        b = path.read_bytes()
        e.update(status="OK", file=path.name, bytes=len(b), sha256=hashlib.sha256(b).hexdigest())
    return e


def fetch_worldbank(code, name, refresh):
    """World Bank API is paged JSON; we store one tidy JSON file per indicator."""
    out = RAW / f"wb_{name}.json"
    url = f"https://api.worldbank.org/v2/country/all/indicator/{code}?format=json&per_page=20000&date=1990:2025"
    if out.exists() and not refresh:
        return None
    rows, page = [], 1
    while True:
        j = _get(url + f"&page={page}").json()
        rows += [{"iso3": d["countryiso3code"], "year": int(d["date"]), "value": d["value"]}
                 for d in j[1] if d["countryiso3code"]]
        if page >= j[0]["pages"]:
            break
        page += 1
    out.write_text(json.dumps(rows))
    return _log_entry(f"wb_{name}", "wb_wdi", url, out)


def fetch_wb_pop_projection(refresh):
    out = RAW / "wb_pop_projection.json"
    url = "https://api.worldbank.org/v2/country/all/indicator/SP.POP.TOTL?source=40&format=json&per_page=20000&date=2020:2050"
    if out.exists() and not refresh:
        return None
    rows, page = [], 1
    while True:
        j = _get(url + f"&page={page}").json()
        rows += [{"iso3": d["countryiso3code"], "year": int(d["date"]), "value": d["value"]}
                 for d in j[1] if d["countryiso3code"]]
        if page >= j[0]["pages"]:
            break
        page += 1
    out.write_text(json.dumps(rows))
    return _log_entry("wb_pop_projection", "wb_pop_proj", url, out)


ATB_URL = "https://oedi-data-lake.s3.amazonaws.com/ATB/electricity/csv/2024/v3.0.0/ATBe.csv"


def fetch_atb(refresh):
    """NREL Annual Technology Baseline 2024 v3 (about 100 MB). build_db reduces it to
    data/processed/atb_slim.csv and then deletes the big file to save disk space."""
    from .config import PROCESSED
    out = RAW / "atb_full.csv"
    if (PROCESSED / "atb_slim.csv").exists() and not refresh:
        return None
    with requests.get(ATB_URL, headers=UA, timeout=600, stream=True) as r:
        if r.status_code != 200:
            raise RuntimeError(f"HTTP {r.status_code}")
        with open(out, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    return _log_entry("nrel_atb", "nrel_atb", ATB_URL, out)


def main(refresh=False):
    log = {e["key"]: e for e in json.loads(LOG.read_text())} if LOG.exists() else {}
    for key, (sid, url, fname) in FILES.items():
        path = RAW / fname
        if path.exists() and path.stat().st_size > 1000 and not refresh and key in log:
            continue
        try:
            path.write_bytes(_get(url).content)
            log[key] = _log_entry(key, sid, url, path)
            print(f"OK      {key:28s} {path.stat().st_size/1e6:7.2f} MB")
        except Exception as e:
            log[key] = _log_entry(key, sid, url, error=str(e))
            print(f"FAILED  {key:28s} {e}")
    jobs = [(lambda c=c, n=n: fetch_worldbank(c, n, refresh), f"wb_{n}") for c, n in WB_INDICATORS.items()]
    jobs.append((lambda: fetch_wb_pop_projection(refresh), "wb_pop_projection"))
    jobs.append((lambda: fetch_atb(refresh), "nrel_atb"))
    for job, key in jobs:
        try:
            e = job()
            if e:
                log[key] = e
                print(f"OK      {key}")
        except Exception as ex:
            log[key] = {"key": key, "status": "FAILED", "error": str(ex),
                        "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
            print(f"FAILED  {key} {ex}")
    LOG.write_text(json.dumps(list(log.values()), indent=1))
    failed = [k for k, v in log.items() if v["status"] != "OK"]
    print(f"\n{len(log) - len(failed)} sources OK, {len(failed)} failed {failed}")


if __name__ == "__main__":
    main(refresh="--refresh" in sys.argv)
