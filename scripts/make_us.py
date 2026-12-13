import json, sys
E = lambda claim, url, pub, date, t="secondary": dict(claim=claim, url=url, publisher=pub, published=date, source_type=t)
EP = "Epoch AI Frontier Data Centers directory (CC BY 4.0; satellite-based estimates)"
P = []
def add(**k):
    k.setdefault("iso_verified", True); k.setdefault("behind_the_meter", "no"); k.setdefault("in_base_year_demand", False)
    P.append(k)

# ---------------- PJM
add(project_id="PJM-LL-0001", name="Meta Prometheus", developer="Meta", city="New Albany, OH", county="Licking County", state="OH", lat=40.08, lon=-82.78, iso="PJM",
    utility="AEP Ohio area; on-site gas plants (Socrates North/South)", sector="ai_data_center", announced_mw=1022, mw_definition="IT power at projected build-out (Epoch AI estimate)",
    behind_the_meter="partial (on-site gas plants; grid share not disclosed)", expected_energization=None, phase_dates_note="first phase date = date the operating MW was observed, not its energization date", stage=7, stage_date="2026-11-30", operational_mw=676,
    phases=[dict(date="2026-11-30", it_mw=676), dict(date="2027-01-15", it_mw=64), dict(date="2027-04-15", it_mw=64), dict(date="2027-07-14", it_mw=64), dict(date="2028-07-01", it_mw=154)],
    confidence="medium", evidence=[E("676 MW IT operational (Nov 30, 2026); 1,022 MW projected by Jul 2028; on-site gas plants Socrates South/North", "https://epoch.ai/data/ai-data-centers/directory/meta-prometheus", EP, "2026-11-30")])
add(project_id="PJM-LL-0002", name="Google Columbus", developer="Google", city="Columbus, OH", county="Franklin County", state="OH", lat=39.90, lon=-83.10, iso="PJM",
    utility="AEP", sector="ai_data_center", announced_mw=386, mw_definition="IT power at projected build-out (Epoch AI estimate)", expected_energization=None, phase_dates_note="first phase date = date the operating MW was observed, not its energization date", stage=7, stage_date="2026-08-05", operational_mw=303,
    phases=[dict(date="2026-08-05", it_mw=303), dict(date="2027-07-01", it_mw=83)], confidence="medium",
    evidence=[E("303 MW IT (Aug 5, 2026); Building 5 to 386 MW by Jul 2027; AEP 138 kV line adds 100 MW", "https://epoch.ai/data/ai-data-centers/directory/google-columbus", EP, "2026-09-03")])
add(project_id="PJM-LL-0003", name="Google New Albany", developer="Google", city="New Albany, OH", county="Licking County", state="OH", lat=40.10, lon=-82.74, iso="PJM",
    utility=None, sector="ai_data_center", announced_mw=333, mw_definition="IT power (Epoch AI estimate)", expected_energization="2025-10-14", stage=8, stage_date="2026-05-18", operational_mw=333,
    in_base_year_demand=True, confidence="medium",
    evidence=[E("333 MW IT operational since Oct 2025", "https://epoch.ai/data/ai-data-centers/directory/google-new-albany", EP, "2026-09-17")])
add(project_id="PJM-LL-0004", name="Google Fort Wayne", developer="Google", city="Fort Wayne, IN", county="Allen County", state="IN", lat=41.02, lon=-85.17, iso="PJM",
    utility="Indiana Michigan Power (AEP), PJM", sector="ai_data_center", announced_mw=863, mw_definition="IT power at projected build-out (Epoch AI estimate; about 1 GW facility)",
    expected_energization="2026-12-01", stage=7, stage_date="2026-12-01", operational_mw=173,
    phases=[dict(date="2026-12-01", it_mw=173), dict(date="2027-03-31", it_mw=172), dict(date="2027-08-28", it_mw=173), dict(date="2028-01-25", it_mw=172), dict(date="2028-06-23", it_mw=173)],
    confidence="medium", evidence=[E("173 MW IT (Dec 2026), rising to 863 MW IT by Jun 2028 (about 1 GW facility)", "https://epoch.ai/data/ai-data-centers/directory/google-fort-wayne", EP, "2026-12-01")])
add(project_id="PJM-LL-0005", name="Talen-Amazon Susquehanna supply", developer="Talen Energy", tenant="Amazon Web Services", city="Salem Township, PA", county="Luzerne County", state="PA", lat=41.09, lon=-76.15, iso="PJM",
    utility="PPL / PJM (front of the meter)", sector="data_center", announced_mw=1920, mw_definition="power contracted under a PPA for AWS data centers in Pennsylvania (supply contract, not one site's metered load)",
    expected_energization="2026-05-31", stage=5, stage_date="2025-06-11", operational_mw=300, phase_dates_note="300 MW co-location moves to front of the meter 'next spring' (spring 2026) per Talen; 2029 and 2032 are contract ramp years",
    phases=[dict(date="2026-06-30", it_mw=300), dict(date="2029-12-31", it_mw=900), dict(date="2032-12-31", it_mw=720)],
    utility_agreement="1,920 MW PPA through 2042; 840-1,200 MW in 2029, 1,680-1,920 MW in 2032", confidence="medium",
    evidence=[E("1,920 MW PPA; 840-1,200 MW in 2029 rising to 1,680-1,920 MW in 2032; 300 MW co-location moves to front of the meter", "https://www.utilitydive.com/news/talen-amazon-aws-susquehanna-nuclear-data-center-t/750440/", "Utility Dive", "2025-06-11")])
add(project_id="PJM-LL-0006", name="Homer City Energy Campus", developer="Homer City Redevelopment", city="Homer City, PA", county="Indiana County", state="PA", lat=40.51, lon=-79.20, iso="PJM",
    utility="on-site 4.5 GW gas plant; 700-800 MW exported to PJM", sector="ai_data_center", announced_mw=3700, mw_definition="data center load served by the on-site gas plant (facility power)",
    behind_the_meter="yes (on-site gas plant)", expected_energization="2028-03-31", expected_full_operation="2029-12-31", stage=6, stage_date="2026-03-31",
    confidence="medium", evidence=[E("4.5 GW gas plant, about 3,700 MW for data centers; first power early 2028, construction finished by 2029; steel going up", "https://www.axios.com/local/pittsburgh/2026/03/31/homer-city-power-plant-grid-data-centers-pennsylvania", "Axios Pittsburgh", "2026-03-31")])
add(project_id="PJM-LL-0007", name="Intel Ohio One fabs", developer="Intel", city="New Albany, OH", county="Licking County", state="OH", lat=40.06, lon=-82.70, iso="PJM",
    utility="AEP Ohio", sector="semiconductor", announced_mw=None, mw_definition="not disclosed", expected_energization="2030-12-31", stage=9, stage_date="2025-02-28",
    original_expected_operation="2025-12-31", confidence="high",
    evidence=[E("Fabs delayed to 2030 and 2031 (previously end of 2026)", "https://www.constructiondive.com/news/intel-delays-new-albany-ohio-chip-manufacturing-project-again-2030-2031/741384/", "Construction Dive", "2025-03-04")])

# ---------------- MISO
add(project_id="MISO-LL-0001", name="Meta Hyperion", developer="Meta", city="Holly Ridge, LA", county="Richland Parish", state="LA", lat=32.48, lon=-91.68, iso="MISO",
    utility="Entergy Louisiana (new gas plants approved by LPSC)", sector="ai_data_center", announced_mw=2064, mw_definition="IT power projected for end of 2029 (Epoch AI estimate)",
    expected_energization="2028-12-31", stage=6, stage_date="2026-11-27", phases=[dict(date="2028-12-31", it_mw=1117), dict(date="2029-12-31", it_mw=947)],
    utility_agreement="LPSC approved Entergy generation for Meta (Aug 2025)", confidence="medium",
    evidence=[E("Under construction; 1,117 MW IT by end-2028, 2,064 MW by end-2029; Entergy gas plants 1,508 MW by 2028", "https://epoch.ai/data/ai-data-centers/directory/meta-hyperion", EP, "2026-11-27"),
              E("Louisiana regulators approved Entergy infrastructure for the Meta data center", "https://www.spglobal.com/energy/en/news-research/latest-news/natural-gas/082025-louisiana-regulators-approve-new-entergy-infrastructure-for-10-bil-meta-data-center", "S&P Global", "2025-08-20")])
add(project_id="MISO-LL-0002", name="Amazon-Anthropic New Carlisle", developer="Amazon", tenant="Anthropic", city="New Carlisle, IN", county="St. Joseph County", state="IN", lat=41.70, lon=-86.51, iso="MISO",
    utility="NIPSCO (special contract via NIPSCO GenCo)", sector="ai_data_center", announced_mw=1925, mw_definition="IT power projected by Mar 2028 (Epoch AI estimate from air permit)",
    expected_energization="2025-06-23", stage=7, stage_date="2026-10-19", operational_mw=1037,
    phases=[dict(date="2025-06-23", it_mw=398), dict(date="2025-12-23", it_mw=228), dict(date="2026-03-23", it_mw=284), dict(date="2026-10-19", it_mw=127), dict(date="2028-03-17", it_mw=888)],
    confidence="medium", evidence=[E("1,037 MW IT (Oct 19, 2026); 1,925 MW IT by Mar 2028", "https://epoch.ai/data/ai-data-centers/directory/anthropic-amazon-new-carlisle", EP, "2026-10-19"),
              E("NIPSCO special contract for Amazon data centers", "https://www.utilitydive.com/news/nisource-nipsco-amazon-data-centers-indiana/806396/", "Utility Dive", "2025-11-24")])
add(project_id="MISO-LL-0003", name="Microsoft Fairwater Wisconsin", developer="Microsoft", city="Mount Pleasant, WI", county="Racine County", state="WI", lat=42.70, lon=-87.93, iso="MISO",
    utility="We Energies", sector="ai_data_center", announced_mw=2347, mw_definition="IT power projected by Mar 2030 (Epoch AI estimate)", expected_energization="2026-04-30", stage=7, stage_date="2026-10-31", operational_mw=369,
    phases=[dict(date="2026-04-30", it_mw=369), dict(date="2028-09-30", it_mw=368), dict(date="2029-02-28", it_mw=920), dict(date="2030-03-31", it_mw=690)], confidence="medium",
    evidence=[E("Building 1 operational Apr 2026 (369 MW IT); 737 MW by Sep 2028; 1,657 MW Feb 2029; 2,347 MW Mar 2030", "https://epoch.ai/data/ai-data-centers/directory/microsoft-fairwater-wisconsin", EP, "2026-07-25"),
              E("Microsoft completes construction of first Mount Pleasant datacenter", "https://news.microsoft.com/source/2026/06/23/microsoft-completes-construction-on-first-datacenter-facility-in-mount-pleasant-wisconsin/", "Microsoft", "2026-06-23", "primary")])
add(project_id="MISO-LL-0004", name="Stargate Port Washington (Lighthouse)", developer="Vantage Data Centers", tenant="OpenAI / Oracle", city="Port Washington, WI", county="Ozaukee County", state="WI", lat=43.39, lon=-87.88, iso="MISO",
    utility="We Energies (grid)", sector="ai_data_center", announced_mw=1300, mw_definition="total facility power", expected_energization="2028-12-31", stage=6, stage_date="2026-04-17", confidence="medium",
    evidence=[E("1.3 GW facility, grid-powered; broke ground, foundations visible; expected Q4 2028", "https://epoch.ai/publications/openai-stargate-where-the-us-sites-stand", "Epoch AI", "2026-04-17")])
add(project_id="MISO-LL-0005", name="Stargate Saline Township (The Barn)", developer="Related Digital", tenant="OpenAI / Oracle", city="Saline Township, MI", county="Washtenaw County", state="MI", lat=42.17, lon=-83.83, iso="MISO",
    utility="DTE Energy", sector="ai_data_center", announced_mw=1400, mw_definition="total facility power under DTE contracts", expected_energization="2028-12-31", stage=6, stage_date="2026-04-17",
    utility_agreement="MPSC approved DTE contracts (Dec 18, 2025)", confidence="high",
    evidence=[E("MPSC approves DTE Electric energy contracts for data center", "https://www.michigan.gov/mpsc/commission/news-releases/2025/12/18/mpsc-approves-dte-electric-energy-contracts-for-data-center", "Michigan PSC", "2025-12-18", "primary"),
              E("1.4 GW, DTE grid; foundation work underway; expected Q4 2028", "https://epoch.ai/publications/openai-stargate-where-the-us-sites-stand", "Epoch AI", "2026-04-17")])

# ---------------- SPP
add(project_id="SPP-LL-0001", name="Google Pryor", developer="Google", city="Pryor, OK", county="Mayes County", state="OK", lat=36.25, lon=-95.30, iso="SPP",
    utility="GRDA (SPP)", iso_verified=False, sector="ai_data_center", announced_mw=368, mw_definition="IT power (Epoch AI estimate)", expected_energization="2024-07-19", stage=8, stage_date="2026-09-06", operational_mw=368,
    phases=[dict(date="2024-07-19", it_mw=53), dict(date="2026-09-06", it_mw=315)], confidence="medium",
    evidence=[E("Building 2 operational Sep 2026: 368 MW IT", "https://epoch.ai/data/ai-data-centers/directory/google-pryor-north", EP, "2026-09-03")])

# ---------------- Southeast
add(project_id="SE-LL-0001", name="Colossus 2", developer="xAI / SpaceX", city="Memphis, TN", county="Shelby County", state="TN", lat=34.99, lon=-89.93, iso="Southeast",
    utility="TVA (500 kV connection) plus on-site gas turbines in Southaven, MS", sector="ai_data_center", announced_mw=1776, mw_definition="IT power projected by Mar 2027 (Epoch AI estimate)",
    behind_the_meter="partial (on-site gas turbines plus TVA grid)", expected_energization="2025-10-19", stage=7, stage_date="2026-10-28", operational_mw=1246,
    phases=[dict(date="2025-10-19", it_mw=239), dict(date="2026-04-06", it_mw=251), dict(date="2026-06-15", it_mw=456), dict(date="2026-09-16", it_mw=173), dict(date="2026-10-28", it_mw=127), dict(date="2027-02-05", it_mw=265), dict(date="2027-03-05", it_mw=265)],
    confidence="medium", evidence=[E("1,246 MW IT (Oct 28, 2026); 1,776 MW by Mar 2027; on-site turbines and TVA", "https://epoch.ai/data/ai-data-centers/directory/colossus-2", EP, "2026-11-27"),
              E("Colossus 2 connects to TVA grid", "https://www.wsmv.com/2026/11/30/elon-musks-mega-data-center-west-tennessee-connects-tva-power-grid/", "WSMV", "2026-11-30")])
add(project_id="SE-LL-0002", name="Microsoft Fairwater Atlanta", developer="Microsoft", city="Fayetteville, GA", county="Fayette County", state="GA", lat=33.45, lon=-84.47, iso="Southeast",
    utility="Georgia Power area (not stated)", sector="ai_data_center", announced_mw=636, mw_definition="IT power (Epoch AI estimate)", expected_energization="2025-10-14", stage=8, stage_date="2026-06-14", operational_mw=636,
    phases=[dict(date="2025-10-14", it_mw=321), dict(date="2026-06-14", it_mw=315)], confidence="medium",
    evidence=[E("Buildings 1-4 operational, 636 MW IT (Jun 2026)", "https://epoch.ai/data/ai-data-centers/directory/microsoft-fairwater-atlanta", EP, "2026-07-17")])

# ---------------- Southwest
add(project_id="SW-LL-0001", name="Stargate New Mexico (Project Jupiter)", developer="STACK Infrastructure", tenant="OpenAI / Oracle", city="Santa Teresa, NM", county="Dona Ana County", state="NM", lat=31.86, lon=-106.68, iso="Southwest",
    utility="on-site fuel cells / gas microgrids (no grid utility named)", sector="ai_data_center", announced_mw=1750, mw_definition="IT power projected for Q4 2028 (Epoch AI estimate)",
    behind_the_meter="yes (on-site generation)", expected_energization="2028-12-31", stage=6, stage_date="2026-07-31", confidence="medium",
    evidence=[E("Under construction; 1,750 MW IT projected Q4 2028; up to 2.45 GW Bloom fuel cells on site", "https://epoch.ai/data/ai-data-centers/directory/openai-stargate-new-mexico", EP, "2026-07-31"),
              E("Oracle overhauled Project Jupiter's power plan", "https://www.oracle.com/news/announcement/blog/weve-overhauled-project-jupiters-power-plan-2026-07-01/", "Oracle", "2026-07-01", "primary")])
add(project_id="SW-LL-0002", name="TSMC Arizona (phase one)", developer="TSMC", city="Phoenix, AZ", county="Maricopa County", state="AZ", lat=33.75, lon=-112.13, iso="Southwest",
    utility="APS", sector="semiconductor", announced_mw=200, mw_definition="phase-one load", expected_energization=None, stage=8, stage_date="2026-11-20", operational_mw=200, in_base_year_demand=True, confidence="medium",
    evidence=[E("APS: TSMC ramps from 200 MW in phase one to about 1,000 MW at full expansion", "https://www.eei.org/-/media/Project/EEI/Documents/Issues%20and%20Policy/List%20of%20Large%20Customer%20Projects%20and%20Tariffs", "Edison Electric Institute", "2026-11-20")])
add(project_id="SW-LL-0003", name="TSMC Arizona (expansion)", developer="TSMC", city="Phoenix, AZ", county="Maricopa County", state="AZ", lat=33.76, lon=-112.12, iso="Southwest",
    utility="APS (contract pending at Arizona Corporation Commission)", sector="semiconductor", announced_mw=1700, mw_definition="full build-out demand in APS's ACC application (about 1.9 GW) minus 200 MW phase one; EEI lists about 1,000 MW total",
    stage=3, stage_date="2026-11-11", confidence="low",
    evidence=[E("APS application to the ACC: TSMC could reach about 1.9 GW at full build-out", "https://www.kjzz.org/business/2026-11-11/document-shows-tsmc-could-use-as-much-energy-as-300-000-homes", "KJZZ", "2026-11-11"),
              E("EEI lists about 1,000 MW at full expansion (conflicting figure)", "https://www.eei.org/-/media/Project/EEI/Documents/Issues%20and%20Policy/List%20of%20Large%20Customer%20Projects%20and%20Tariffs", "Edison Electric Institute", "2026-11-20")])
add(project_id="SW-LL-0004", name="Beale Infrastructure Tucson", developer="Beale Infrastructure", city="Tucson, AZ", county="Pima County", state="AZ", lat=32.20, lon=-110.95, iso="Southwest",
    utility="Tucson Electric Power", sector="data_center", announced_mw=300, mw_definition="load growth under TEP's first data center agreement", stage=5, stage_date="2026-11-20", confidence="low",
    evidence=[E("TEP: 300 MW of load growth under its first data center agreement", "https://www.eei.org/-/media/Project/EEI/Documents/Issues%20and%20Policy/List%20of%20Large%20Customer%20Projects%20and%20Tariffs", "Edison Electric Institute", "2026-11-20")])

# ---------------- Northwest & Mountain West
add(project_id="NW-LL-0001", name="Crusoe / Tallgrass Cheyenne (Project Jade)", developer="Crusoe and Tallgrass", city="Cheyenne, WY", county="Laramie County", state="WY", lat=41.10, lon=-104.80, iso="Northwest & Mountain West",
    utility="planned on-site gas generation", sector="ai_data_center", announced_mw=1800, mw_definition="campus power (initial phase; later reports cite 2.7 GW)", behind_the_meter="yes (planned on-site gas)",
    stage=9, stage_date="2026-06-10", confidence="medium",
    evidence=[E("Crusoe paused development of the 1.8 GW Cheyenne campus at its customer's request", "https://www.datacenterdynamics.com/en/news/crusoe-pauses-work-on-18gw-cheyenne-wyoming-data-center-at-the-request-of-our-customer/", "DatacenterDynamics", "2026-06-10"),
              E("Partner pulling out doesn't slow 2.7 GW Project Jade (developer claim)", "https://cowboystatedaily.com/2026/06/11/partner-pulling-out-doesnt-slow-huge-2-7gw-cheyenne-project-jade-data-center/", "Cowboy State Daily", "2026-06-11")])
EEI = ("https://www.eei.org/-/media/Project/EEI/Documents/Issues%20and%20Policy/List%20of%20Large%20Customer%20Projects%20and%20Tariffs", "Edison Electric Institute", "2026-11-20")
add(project_id="NW-LL-0002", name="Tract Storey County campus", developer="Tract", city="Storey County, NV", county="Storey County", state="NV", lat=39.51, lon=-119.42, iso="Northwest & Mountain West",
    utility="NV Energy", sector="data_center", announced_mw=1200, mw_definition="campus power as listed by EEI", stage=2, stage_date="2026-11-20", confidence="low", stage_note="stage not stated in source; conservative default",
    evidence=[E("NV Energy: Tract, Storey County, 1.2 GW", *EEI)])
add(project_id="NW-LL-0003", name="Vantage Storey County campus", developer="Vantage Data Centers", city="Storey County, NV", county="Storey County", state="NV", lat=39.55, lon=-119.48, iso="Northwest & Mountain West",
    utility="NV Energy", sector="data_center", announced_mw=224, mw_definition="campus power as listed by EEI", stage=2, stage_date="2026-11-20", confidence="low", stage_note="stage not stated in source; conservative default",
    evidence=[E("NV Energy: Vantage Data Centers, Storey County, 224 MW", *EEI)])
add(project_id="NW-LL-0004", name="Novva West Jordan expansion", developer="Novva", city="West Jordan, UT", county="Salt Lake County", state="UT", lat=40.61, lon=-111.97, iso="Northwest & Mountain West",
    utility="Rocky Mountain Power", sector="data_center", announced_mw=175, mw_definition="total campus power after expansion", stage=2, stage_date="2026-11-20", confidence="low", stage_note="stage not stated in source; conservative default",
    evidence=[E("Rocky Mountain Power: Novva expansion to 175 MW total", *EEI)])

# ---------------- California
add(project_id="CA-LL-0001", name="Prologis San Jose campus", developer="Prologis", city="San Jose, CA", county="Santa Clara County", state="CA", lat=37.37, lon=-121.92, iso="California",
    utility="PG&E", sector="data_center", announced_mw=400, mw_definition="planned campus power (plus 100 MW advanced manufacturing, not counted)", stage=2, stage_date="2026-11-20", confidence="low", stage_note="listed as planned",
    evidence=[E("PG&E: Prologis San Jose 400 MW campus plus 100 MW advanced manufacturing, planned", *EEI)])
add(project_id="CA-LL-0002", name="Microsoft San Jose", developer="Microsoft", city="San Jose, CA", county="Santa Clara County", state="CA", lat=37.40, lon=-121.95, iso="California",
    utility="PG&E (with on-site gas generators)", sector="data_center", announced_mw=77, mw_definition="load as listed by EEI", behind_the_meter="partial (on-site gas generators)", stage=2, stage_date="2026-11-20", confidence="low",
    stage_note="stage not stated in source; conservative default", evidence=[E("PG&E: Microsoft San Jose 77 MW with on-site gas generators", *EEI)])

# ---------------- NYISO
add(project_id="NY-LL-0001", name="Micron Clay megafab", developer="Micron", city="Clay, NY", county="Onondaga County", state="NY", lat=43.19, lon=-76.17, iso="NYISO",
    utility="National Grid / 345 kV line (per EEI)", sector="semiconductor", announced_mw=None, mw_definition="not disclosed", stage=6, stage_date="2026-07-09", confidence="high",
    evidence=[E("Foundation work began July 9, 2026 on the first fab", "https://www.enr.com/articles/63307-foundation-work-begins-on-microns-100b-new-york-semiconductor-megafab", "ENR", "2026-07-13")])

json.dump(P, open(sys.argv[1], "w"), indent=1)
print(len(P))
