"""Autonomous intelligence engine: watch the news and the data sources.

Run once:   python -m gridfuture.monitor
(The web server also runs this automatically every 6 hours.)

What it does, in plain language
  1. Reads headline feeds from authorised public RSS feeds.
  2. Pulls structured facts out of each headline (country, technology, type of event, size).
  3. Groups duplicate reports and notes whether more than one outlet reported the same thing.
  4. Scores each event for relevance and for how big it is relative to the country's grid.
  5. For large electricity-demand announcements (e.g. data centres) it PROPOSES a forecast
     adjustment -- which a human must approve before any forecast changes.
  6. Checks whether the underlying datasets have been updated at source.

Licensing: only the headline, link, date and outlet name are stored (no article text).
Extraction is rule-based (keyword matching) -- simple and auditable, but it misses nuance
and can mis-tag headlines. That limitation is shown on the page.
"""
import hashlib
import json
import os
import re
from datetime import datetime, timedelta, timezone

import duckdb
import feedparser
import requests
from email.utils import parsedate_to_datetime

from .config import DB_PATH, REGISTRY, ROOT

EVENTS = ROOT / "data" / "events.json"
ADJ = REGISTRY / "approved_adjustments.json"
DATA_STATUS = REGISTRY / "data_update_status.json"
UA = {"User-Agent": "GridFutureAI-research/0.1 (academic project)"}

FEEDS = [  # (source_id, outlet, url, reliability 0-1, why)
    ("rss_eia", "US EIA - Today in Energy", "https://www.eia.gov/rss/todayinenergy.xml", 0.95, "Government statistics agency"),
    ("rss_ember", "Ember", "https://ember-energy.org/feed/", 0.9, "Independent energy think tank, open data"),
    ("rss_utilitydive", "Utility Dive", "https://www.utilitydive.com/feeds/news/", 0.7, "Trade press"),
    ("rss_pvmag", "pv magazine", "https://www.pv-magazine.com/feed/", 0.7, "Trade press"),
    ("rss_dcd", "DatacenterDynamics", "https://www.datacenterdynamics.com/en/rss/", 0.7, "Trade press"),
]
# The publicly hosted copy (GRIDFUTURE_PUBLIC=1) reads and shows only the two sources whose terms
# clearly allow reuse. The three trade-press feeds stay local-only (see DATA_SOURCES.md).
PUBLIC_OK = {"rss_eia", "rss_ember"}
if os.environ.get("GRIDFUTURE_PUBLIC") == "1":
    FEEDS = [f for f in FEEDS if f[0] in PUBLIC_OK]
TECH_WORDS = {
    "solar": ["solar", "photovoltaic", " pv "], "wind": ["wind", "offshore"], "nuclear": ["nuclear", "reactor", "smr"],
    "gas": ["natural gas", "gas-fired", "gas plant", "lng", "gas turbine"], "coal": ["coal"],
    "hydro": ["hydro", "dam ", "reservoir"], "storage": ["battery", "batteries", "storage", "bess"],
    "grid": ["transmission", "interconnect", "grid", "power line"], "geothermal": ["geothermal"],
    "hydrogen": ["hydrogen", "electrolyz"],
}
TYPE_WORDS = [  # first match wins
    ("data_centre", "New electricity demand: data centre", ["data center", "data centre", "datacenter", "hyperscale", "ai campus", " ai factory"]),
    ("cancellation", "Project cancelled or delayed", ["cancel", "scrap", "shelve", "delay", "postpone", "halt", "withdraw"]),
    ("policy", "Government policy change", ["policy", "law", "bill", "regulat", "tariff", "subsid", "tax credit", "ferc", "executive order", "ministry", "mandate"]),
    ("auction", "Auction or tender", ["auction", "tender", "procurement round"]),
    ("procurement", "Corporate power purchase", ["ppa", "power purchase", "offtake", "signs deal", "procure"]),
    ("extreme_weather", "Extreme weather", ["heat wave", "heatwave", "storm", "hurricane", "drought", "wildfire", "blackout", "outage"]),
    ("price", "Price or cost change", ["price", "cost", "lcoe"]),
    ("construction", "New plant or project", ["construction", "commission", "online", "build", "approv", "announce", "plan", "project", "break ground", "gw", "mw"]),
]
COMPANIES = ["Microsoft", "Google", "Amazon", "AWS", "Meta", "Oracle", "OpenAI", "Apple", "Nvidia", "Equinix", "Digital Realty",
             "NextEra", "Orsted", "Ørsted", "Iberdrola", "Enel", "EDF", "RWE", "Engie", "Constellation", "Vistra", "Duke Energy",
             "Dominion", "Tesla", "BP", "Shell", "TotalEnergies", "Adani", "Brookfield", "Westinghouse", "GE Vernova", "Siemens"]
ALIASES = {"u.s.": "USA", "us ": "USA", "united states": "USA", "america": "USA", "uk ": "GBR", "britain": "GBR",
           "united kingdom": "GBR", "south korea": "KOR", "korea": "KOR", "russia": "RUS", "china": "CHN", "chinese": "CHN",
           "india": "IND", "indian": "IND", "german": "DEU", "germany": "DEU", "france": "FRA", "french": "FRA",
           "japan": "JPN", "japanese": "JPN", "brazil": "BRA", "australia": "AUS", "australian": "AUS", "canada": "CAN",
           "canadian": "CAN", "spain": "ESP", "spanish": "ESP", "italy": "ITA", "italian": "ITA", "texas": "USA",
           "california": "USA", "ercot": "USA", "pjm": "USA", "virginia": "USA", "ohio": "USA", "arizona": "USA",
           "georgia power": "USA", "uae": "ARE", "saudi": "SAU", "vietnam": "VNM", "turkey": "TUR", "türkiye": "TUR"}
# ASSUMPTIONS used only to size PROPOSED adjustments (no trained model exists for data centres)
DC_UTILISATION, DC_REALISATION, DC_LEAD_YEARS = 0.70, 0.50, 3


def _load(path, default):
    return json.loads(path.read_text()) if path.exists() else default


def _gazetteer():
    con = duckdb.connect(str(DB_PATH), read_only=True)
    rows = con.sql("select iso3, name from countries").fetchall()
    dem = dict(con.sql("select iso3, last_obs_twh from fc_meta").fetchall())
    con.close()
    g = dict(ALIASES)
    for iso, name in rows:
        n = re.sub(r"\s*\(.*\)", "", name).lower()
        if len(n) > 3 and iso not in ("GEO",):      # 'Georgia' the country clashes with the US state
            g.setdefault(n, iso)
    names = {iso: re.sub(r"\s*\(.*\)", "", name) for iso, name in rows}
    return g, names, dem


def extract(title, gaz):
    t = " " + title.lower() + " "
    countries = sorted({iso for k, iso in gaz.items() if re.search(r"(?<![a-z])" + re.escape(k.strip()) + r"(?![a-z])", t)})
    techs = [k for k, ws in TECH_WORDS.items() if any(w in t for w in ws)]
    etype, elabel = "other", "Other energy news"
    for k, label, ws in TYPE_WORDS:
        if any(w in t for w in ws):
            etype, elabel = k, label
            break
    gw = None
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*-?\s*(gw|gigawatt|mw|megawatt)", t)
    if m:
        v = float(m.group(1).replace(",", ""))
        gw = v if m.group(2).startswith("g") else v / 1000.0
    companies = [c for c in COMPANIES if re.search(r"(?<![A-Za-z])" + re.escape(c) + r"(?![A-Za-z])", title)]
    return dict(countries=countries, techs=techs, type=etype, type_label=elabel, capacity_gw=gw, companies=companies)


def _tokens(s):
    return {w for w in re.findall(r"[a-z0-9]+", s.lower()) if len(w) > 3}


def refresh_feeds():
    gaz, names, dem = _gazetteer()
    events = {e["id"]: e for e in _load(EVENTS, [])}
    status, new = [], 0
    for sid, outlet, url, rel, why in FEEDS:
        try:
            r = requests.get(url, headers=UA, timeout=30)
            r.raise_for_status()
            feed = feedparser.parse(r.content)
            for it in feed.entries[:40]:
                link, title = it.get("link", ""), (it.get("title") or "").strip()
                if not link or not title:
                    continue
                eid = hashlib.sha1(link.encode()).hexdigest()[:12]
                if eid in events:
                    continue
                pub = it.get("published_parsed") or it.get("updated_parsed")
                when = datetime(*pub[:6], tzinfo=timezone.utc).isoformat() if pub else datetime.now(timezone.utc).isoformat()
                x = extract(title, gaz)
                events[eid] = dict(id=eid, title=title, link=link, outlet=outlet, source_id=sid, reliability=rel,
                                   reliability_why=why, published=when,
                                   retrieved=datetime.now(timezone.utc).isoformat(timespec="seconds"), **x)
                new += 1
            status.append(dict(source=outlet, ok=True, items=len(feed.entries)))
        except Exception as ex:
            status.append(dict(source=outlet, ok=False, error=str(ex)[:150]))
    ev = list(events.values())
    # ---- duplicate / corroboration detection (similar headlines within 4 days)
    toks = {e["id"]: _tokens(e["title"]) for e in ev}
    for e in ev:
        e["corroborated_by"] = []
    for i, a in enumerate(ev):
        for b in ev[i + 1:]:
            ta, tb = toks[a["id"]], toks[b["id"]]
            if not ta or not tb or a["outlet"] == b["outlet"]:
                continue
            if abs((datetime.fromisoformat(a["published"]) - datetime.fromisoformat(b["published"])).days) > 4:
                continue
            if len(ta & tb) / len(ta | tb) >= 0.45:
                a["corroborated_by"].append(b["outlet"]); b["corroborated_by"].append(a["outlet"])
    # ---- scoring
    for e in ev:
        rel = 20 * bool(e["countries"]) + 25 * bool(e["techs"]) + 25 * (e["type"] != "other") + 15 * bool(e["capacity_gw"]) + 15 * bool(e["companies"])
        e["relevance"] = int(min(100, rel))
        e["verification"] = ("Corroborated by another outlet" if e["corroborated_by"] else
                             "Official source" if e["reliability"] >= 0.9 else "Single source - not independently verified")
        mat, mat_txt = 0.0, "Size not stated in the headline, so impact cannot be estimated."
        if e["capacity_gw"] and "storage" in e["techs"] and e["type"] != "data_centre":
            mat = min(100.0, e["capacity_gw"] * 10)
            mat_txt = f"{e['capacity_gw']:.2f} GW of storage. Storage shifts electricity in time; it does not add generation."
        elif e["capacity_gw"] and len(e["countries"]) == 1 and dem.get(e["countries"][0]):
            iso = e["countries"][0]
            twh = e["capacity_gw"] * 8.76 * (DC_UTILISATION if e["type"] == "data_centre" else 0.35)
            share = twh / dem[iso] * 100
            mat = min(100.0, share * 20)
            mat_txt = (f"{e['capacity_gw']:.2f} GW is roughly {twh:.1f} TWh a year if fully used "
                       f"(about {share:.2f}% of {names[iso]}'s electricity demand). Rough estimate.")
        e["materiality"] = round(mat, 1)
        e["materiality_note"] = mat_txt
        e["impact_score"] = round(0.45 * e["relevance"] + 0.35 * mat + 20 * e["reliability"], 1)
        if (e["type"] == "data_centre" and e["capacity_gw"] and len(e["countries"]) == 1
                and dem.get(e["countries"][0]) and "review" not in e):
            twh = e["capacity_gw"] * 8.76 * DC_UTILISATION * DC_REALISATION
            e["proposal"] = dict(iso3=e["countries"][0], twh=round(twh, 2),
                                 start_year=datetime.now().year + DC_LEAD_YEARS,
                                 basis=(f"{e['capacity_gw']:.2f} GW x 8,760 h x {DC_UTILISATION:.0%} utilisation x "
                                        f"{DC_REALISATION:.0%} chance it is built (ASSUMPTIONS, not a trained model)"))
            e["review"] = "needs_review"
        e.setdefault("review", "no_action")
    cutoff = (datetime.now(timezone.utc) - timedelta(days=120)).isoformat()
    ev = [e for e in ev if e["published"] >= cutoff or e["review"] in ("approved", "needs_review")]
    ev.sort(key=lambda e: e["published"], reverse=True)
    EVENTS.write_text(json.dumps(ev, indent=1))
    return dict(new=new, total=len(ev), feeds=status, checked_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))


def review(event_id, action):
    """Human decision on a proposed adjustment. action = 'approve' | 'reject'."""
    ev = _load(EVENTS, [])
    for e in ev:
        if e["id"] == event_id and e.get("proposal") and e["review"] == "needs_review":
            e["review"] = "approved" if action == "approve" else "rejected"
            e["reviewed_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            if action == "approve":
                adj = _load(ADJ, [])
                adj.append(dict(event_id=event_id, title=e["title"], link=e["link"], **e["proposal"]))
                ADJ.write_text(json.dumps(adj, indent=1))
            EVENTS.write_text(json.dumps(ev, indent=1))
            return e
    return None


def check_data_updates():
    """Ask each source (HTTP HEAD) whether its file changed since we downloaded it."""
    log = _load(REGISTRY / "ingest_log.json", [])
    watch = {"ember_yearly": "Yearly (main release each spring, revisions through the year)",
             "ember_monthly": "Monthly", "eia860m_latest": "Monthly", "owid_energy": "Irregular"}
    out = []
    for e in log:
        if e["key"] not in watch:
            continue
        row = dict(key=e["key"], publishes=watch[e["key"]], downloaded_at=e.get("retrieved_at"), our_bytes=e.get("bytes"))
        try:
            h = requests.head(e["url"], headers=UA, timeout=30, allow_redirects=True)
            lm = h.headers.get("Last-Modified")
            newer = None
            if lm and e.get("retrieved_at"):   # compare dates (sizes are unreliable: servers compress)
                newer = parsedate_to_datetime(lm) > datetime.fromisoformat(e["retrieved_at"])
            row.update(remote_last_modified=lm, update_available=newer)
        except Exception as ex:
            row.update(error=str(ex)[:120], update_available=None)
        out.append(row)
    res = dict(checked_at=datetime.now(timezone.utc).isoformat(timespec="seconds"), sources=out)
    DATA_STATUS.write_text(json.dumps(res, indent=1))
    return res


if __name__ == "__main__":
    print(json.dumps(refresh_feeds(), indent=1))
    print(json.dumps(check_data_updates(), indent=1))
