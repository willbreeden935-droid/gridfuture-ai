import json, sys
projects = json.load(open(sys.argv[1])); e930 = json.load(open(sys.argv[2]))
S = lambda url, pub, date, t="secondary": dict(url=url, publisher=pub, published=date, source_type=t)
R = {
 "ERCOT": dict(label="ERCOT (most of Texas)", states=["TX"], evidence_level="deep",
   evidence_note="Pilot region: 20 named projects, ERCOT queue by status, audit results and ERCOT forecasts. See the ERCOT deep-dive pages.",
   official=[dict(name="ERCOT preliminary long-term load forecast (TSP-submitted loads)", kind="UTILITY", metric="summer peak", points={"2029": 278.0, "2032": 367.8}, unit="GW",
                  source=S("https://www.ercot.com/gridinfo/load/forecast", "ERCOT", "2026"))],
   pipelines=[dict(name="ERCOT large-load interconnection queue", gw=466.5, date="2026-06-01", note="All statuses; about 90% data centers. Converted by status in the ERCOT deep dive.", source=S("https://www.ercot.com/gridinfo/load/forecast", "ERCOT (via Kardashev Labs tally)", "2026-06"))]),
 "PJM": dict(label="PJM (Mid-Atlantic, Ohio Valley, Virginia, Illinois part)", states=["PA","NJ","MD","DE","VA","WV","OH","DC","KY","IN","MI","IL","NC","TN"], evidence_level="moderate",
   evidence_note="Official PJM forecast includes derated large-load adjustments; 7 named projects tracked. Northern Virginia campuses are covered only through Dominion's pipeline total.",
   official=[dict(name="PJM 2026 long-term load forecast", kind="UTILITY", metric="summer peak", points={"2027": 160.451, "2030": 183.008, "2031": 191.017, "2035": 216.872}, unit="GW",
                  source=S("https://insidelines.pjm.com/pjms-updated-20-year-forecast-continues-to-see-significant-long-term-load-growth/", "PJM Inside Lines", "2026-01-14", "primary"))],
   pipelines=[dict(name="Dominion Energy data center capacity in contracting", gw=54.9, date="2026-11-03", note="About 12 GW under signed electric service agreements.", source=S("https://datacenterdynamics.com/en/news/dominion-energy-reports-549gw-of-data-center-demand-in-various-stages-of-contracting", "DatacenterDynamics (Dominion Q3 2026)", "2026-11-03"))]),
 "MISO": dict(label="MISO (Midwest and Louisiana/Mississippi/Arkansas)", states=["MN","WI","MI","IA","IL","IN","MO","AR","LA","MS","ND","SD","MT","KY","TX"], evidence_level="moderate",
   evidence_note="MISO's own forecast plus 5 named campuses. MISO expects 8-14 GW of data centers online in 2026-27.",
   official=[dict(name="MISO long-term load forecast (mid case)", kind="UTILITY", metric="peak", points={"2025": 121.0, "2035": 163.0}, unit="GW",
                  source=S("https://www.utilitydive.com/news/miso-long-range-forecast-data-center/817917/", "Utility Dive (MISO April 2026 workshop)", "2026-04-20")),
             dict(name="NERC 2025 LTRA, MISO total internal demand", kind="UTILITY", metric="summer peak", points={"2026": 127.0, "2035": 143.7}, unit="GW",
                  source=S("https://prod.nerc.com/globalassets/our-work/assessments/nerc_ltra_2025.pdf", "NERC", "2026-01-29", "primary"))],
   pipelines=[dict(name="Data centers MISO expects online in 2026-2027", gw=None, gw_range=[8, 14], date="2026-04-20", note="MISO estimate, not a queue.", source=S("https://www.utilitydive.com/news/miso-long-range-forecast-data-center/817917/", "Utility Dive", "2026-04-20"))]),
 "SPP": dict(label="SPP (Great Plains)", states=["OK","KS","NE","ND","SD","NM","TX","AR","LA","MO","IA","MN","MT","WY"], evidence_level="thin",
   evidence_note="SPP's official peak path is available; only 1 named project with a published MW figure was found.",
   official=[dict(name="SPP 2026 Integrated Transmission Plan load outlook", kind="UTILITY", metric="peak", points={"2026": 58.0, "2030": 72.0, "2035": 103.0}, range_2035=[96, 110], unit="GW",
                  source=S("https://www.tdworld.com/reliability-and-resiliency/news/55423629/spp-approves-2026-integrated-transmission-plan-to-address-growing-electricity-demand", "T&D World", "2026-12-08"))],
   pipelines=[]),
 "California": dict(label="California (CAISO and other California utilities)", states=["CA"], evidence_level="thin",
   evidence_note="State forecast and PG&E's pipeline are public; few individual projects publish MW.",
   official=[dict(name="CEC 2025 IEPR CAISO peak (low / high to 2045)", kind="UTILITY", metric="peak", points={"2025": 46.5, "2045": 70.5}, range_2045=[66.0, 74.9], unit="GW",
                  source=S("https://www.eenews.net/articles/evs-data-centers-to-drive-50-rise-in-california-electricity-demand-state-predicts", "E&E News (CEC forecast)", "2026"))],
   pipelines=[dict(name="PG&E data center pipeline", gw=12.87, date="2026-09-30", note="8.35 GW application stage, 3.88 GW final engineering, 0.4 GW construction agreement, 0.24 GW under construction; PG&E plans for 1.8 GW by 2030.", source=S("https://baxtel.com/news/pg-e-data-center-pipeline-reaches-12-87gw-defers-load-beyond-1-8gw", "Baxtel (PG&E Q3 2026)", "2026-10-28"))]),
 "NYISO": dict(label="New York (NYISO)", states=["NY"], evidence_level="thin",
   evidence_note="NYISO publishes its large-load queue total; individual projects rarely publish MW.",
   official=[dict(name="NYISO 2025 actual peak", kind="OBSERVED", metric="summer peak", points={"2025": 31.405}, unit="GW", source=S("https://www.nyiso.com/documents/d/guest/2026-power-trends", "NYISO Power Trends 2026", "2026", "primary"))],
   pipelines=[dict(name="NYISO large-load queue", gw=12.67, date="2026-05-01", note="51 projects; NYISO expects about 2.88 GW on the system by 2040.", source=S("https://www.nyiso.com/documents/d/guest/2026-power-trends", "NYISO Power Trends 2026", "2026", "primary"))]),
 "ISO-NE": dict(label="New England (ISO-NE)", states=["ME","NH","VT","MA","RI","CT"], evidence_level="very thin",
   evidence_note="No named large loads with MW found. ISO-NE's first large-load forecast has 2 projects in study.",
   official=[dict(name="ISO-NE 2026 CELT summer peak", kind="UTILITY", metric="summer peak", points={"2026": 25.2, "2035": 26.5}, unit="GW",
                  source=S("https://www.utilitydive.com/news/iso-new-england-trims-10-year-forecast-on-electrification-policy/819169/", "Utility Dive (ISO-NE CELT 2026)", "2026-05-04"))],
   pipelines=[dict(name="ISO-NE large loads in formal study", gw=0.285, date="2026-05-01", note="About 110 MW at peak in the 2030s.", source=S("https://isonewswire.com/2026/05/18/iso-ne-establishes-forecast-framework-for-data-centers-other-large-loads/", "ISO Newswire", "2026-05-18", "primary"))]),
 "Southeast": dict(label="Southeast (Southern Co., TVA, Duke, Santee Cooper, LG&E-KU, AECI)", states=["GA","AL","MS","TN","NC","SC","KY","MO"], evidence_level="thin",
   evidence_note="No regional market operator; utilities publish plans separately. 2 named campuses tracked.",
   official=[dict(name="Georgia Power 2025 IRP: load growth over six years", kind="UTILITY", metric="added load", points={"2031": 8.2}, unit="GW added",
                  source=S("https://www.renewableenergyworld.com/news/georgia-utility-projects-extraordinary-load-growth-in-newest-plan-to-satisfy-data-centers/", "Renewable Energy World", "2025-01-31"))],
   pipelines=[]),
 "Florida": dict(label="Florida (FRCC)", states=["FL"], evidence_level="very thin",
   evidence_note="No named large loads with MW found in public sources.",
   official=[dict(name="FRCC 2026 Regional Load & Resource Plan, total summer peak", kind="UTILITY", metric="summer peak", points={"2026": 54.695, "2035": 64.139}, unit="GW",
                  source=S("https://floridapsc.com/pscfiles/website-files/PDF/Utilities/Electricgas/TenYearSitePlans/2026/FRCC_RLRP.pdf", "FRCC via Florida PSC", "2026", "primary"))],
   pipelines=[]),
 "Northwest & Mountain West": dict(label="Northwest and Mountain West (BPA, PacifiCorp, NV Energy, Idaho, Montana, Colorado, Wyoming)", states=["WA","OR","ID","MT","UT","NV","WY","CO"], evidence_level="thin",
   evidence_note="Regional council estimate plus 4 named projects, most with unknown stage.",
   official=[dict(name="NW Power and Conservation Council draft Ninth Plan: added data center load", kind="UTILITY", metric="added load", points={"2030": 4.0}, unit="GW added",
                  source=S("https://www.opb.org/article/2026/08/13/more-northwest-electricity-generation-data-centers-energy-use", "OPB (NWPCC draft plan)", "2026-08-13"))],
   pipelines=[]),
 "Southwest": dict(label="Southwest (Arizona, New Mexico, El Paso)", states=["AZ","NM","TX"], evidence_level="thin",
   evidence_note="Utility plans and 4 named projects.",
   official=[dict(name="APS 2026 IRP peak", kind="UTILITY", metric="peak (APS only)", points={"2026": 9.2, "2041": 14.5}, unit="GW",
                  source=S("https://utilitydive.com/news/aps-sales-double-by-2041-proposes-extending-coal-use-to-2038/873648", "Utility Dive", "2026-11-04"))],
   pipelines=[dict(name="APS requested capacity by 2031", gw=8.0, date="2026-10-26", note="About 4.5 GW for data centers and 3.5 GW for other large industrial users.", source=S("https://www.kjzz.org/text/business/2026-10-26/arizona-utilities-scramble-to-keep-up-as-data-center-boom-drives-rapid-expansion-of-the-power-grid", "KJZZ", "2026-10-26")),
              dict(name="SRP data center customers being built for", gw=2.0, date="2026-10-26", note="10 customers.", source=S("https://www.kjzz.org/text/business/2026-10-26/arizona-utilities-scramble-to-keep-up-as-data-center-boom-drives-rapid-expansion-of-the-power-grid", "KJZZ", "2026-10-26"))]),
}
ba = e930["regions"]; ba["California"] = ba.pop("CAISO") + ba.pop("California (non-CAISO)")
hist = e930["data"]
# merge California
ca = {}
for k in ("CAISO", "California (non-CAISO)"):
    for r in hist.pop(k):
        c = ca.setdefault(r["year"], dict(year=r["year"], twh=0.0, peak_gw=None, hours=r["hours"]))
        c["twh"] = round(c["twh"] + (r["twh"] or 0), 2)
hist["California"] = sorted(ca.values(), key=lambda r: r["year"])
for name in R:
    R[name]["balancing_authorities"] = ba[name]
    R[name]["eia930"] = hist[name]
# California peak needs the coincident sum: recompute flag
R["California"]["eia930_note"] = "Peak not shown: CAISO and other California balancing authorities peak at different hours."
out = dict(meta=dict(version="2026-12-13.n1", compiled="2026-12-13", scope="All US lower-48 grid regions. Named large loads of roughly 75 MW or more with a public source; ERCOT is covered in depth separately (ercot_inventory.json).",
  rules=["Every MW figure is copied from its source with its definition. No MW is derived from investment dollars.",
         "Epoch AI satellite estimates and press reports are labelled secondary; utility, regulator and company filings are primary.",
         "Utility pipelines and queues are shown as reported. Outside ERCOT they are NOT converted into expected load, because no status breakdown is published.",
         "Regions marked thin or very thin have few named projects; their named-project totals are a floor, not a forecast."],
  eia930=dict(source="US EIA Form 930 hourly demand (EIA-adjusted), via PUDL nightly (Catalyst Cooperative, CC BY 4.0)", note="Regional peak = highest hour of the summed balancing-authority demand. Hours where one balancing authority reports more than 1.25 x its own 99th-percentile demand for that year are treated as data errors and dropped (ba_hours_removed counts them). 2026 runs to Dec 7 (partial year).")),
  regions=R, projects=projects)
json.dump(out, open(sys.argv[3], "w"), indent=1)
print({k: (v["evidence_level"], sum(p["iso"] == k for p in projects)) for k, v in R.items()})

# ERCOT source links (same as ercot_inventory.json) and deliberate phase splits
d = json.load(open(sys.argv[3]))
e = d["regions"]["ERCOT"]
e["official"][0]["source"] = dict(url="https://www.ercot.com/services/comm/mkt_notices/M-B051826-01", publisher="ERCOT market notice", published="2026-05-18", source_type="primary")
e["official"][0]["note"] = "ERCOT itself warned this is likely inflated and proposed adjustments."
e["pipelines"][0]["source"] = dict(url="https://large-load-tracker.kardashevlabs.org/", publisher="Kardashev Labs large-load tracker (transcribing ERCOT reports)", published="2026-06-01", source_type="secondary")
for pr in d["projects"]:
    if pr["project_id"] == "SW-LL-0003":
        pr["related_project"] = "SW-LL-0002"
        pr["related_note"] = "Same TSMC campus, split so the operating phase is not added to 2026 demand twice."
json.dump(d, open(sys.argv[3], "w"), indent=1)
