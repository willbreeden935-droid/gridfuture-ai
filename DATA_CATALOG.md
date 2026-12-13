# Data catalog

All large-load data lives in `data/largeload/`. Retrieved 2026-12-12 to 2026-12-13 unless stated.

| Dataset | File | Source | Licence / terms | Coverage | Refresh |
|---|---|---|---|---|---|
| ERCOT large-load project inventory | `ercot_inventory.json` → `projects` | Company releases (primary), regulator and ERCOT documents, Epoch AI (CC BY 4.0), news and trackers (secondary). Each record lists its evidence URLs, publisher, date and type. | Facts with attribution; Epoch AI data CC BY | 20 named ERCOT projects, 1 exclusion | Manual review, weekly target |
| Announcement records for de-duplication | `ercot_inventory.json` → `announcements` | Same as above, one row per source claim, with a hand label of the true project | Same | 21 records | With inventory |
| ERCOT queue by status | `ercot_aggregates.queue_by_status_2026_06_01` | Kardashev Labs, transcribed from ERCOT LLWG/LFLTF decks | Secondary transcription of public ERCOT slides | ERCOT, snapshot 2026-06-01 (466.5 GW) | Monthly |
| ERCOT queue by status (earlier) | `queue_by_status_2026_03_26` | Corley Energy, citing ERCOT Senate testimony 2026-04-01 | Secondary | Snapshot 2026-03-26 | Monthly |
| Approved vs observed large load | `approved_vs_observed` | gridtochip.site, transcribed from ERCOT monthly large-load decks | Secondary | Jul 2025-Oct 2026 | Monthly |
| ERCOT audit results | `audit_2026_12_10` | San Angelo LIVE!, reporting PUCT Project 59142 Item 100 | Public filing | 2026-12-10 | Event |
| ERCOT forecasts | `forecasts` | ERCOT market notice M-B051826-01; ERCOT Data Center State and Community Impact Report (2026-12-10) | Public | 2029, 2032 points; RFI 2027, 2032 | Annual |
| ERCOT zones (RFI) | `rfi_zones_2032` | ERCOT Data Center report | Public | 4 zones | Annual |
| Hourly balancing-authority demand | `regional_demand_eia930.json` | US EIA Form 930 via PUDL nightly (Catalyst Cooperative), `s3://pudl.catalyst.coop/nightly/core_eia930__hourly_operations.parquet` | EIA public domain; PUDL CC BY 4.0 | ERCOT, PJM, MISO, 2015-07 to 2026-12-07 | Nightly upstream; rebuilt on demand |
| Revision feed | `revisions.json` | Curated from the evidence above | Same | 8 events, 2025-11 to 2026-12 | With evidence |
| State boundaries | `texas_region.geojson` | Natural Earth 1:50m admin-1 | Public domain | TX, NM, OK, LA, AR | Static |

## Nationwide layer (added 2026-12-13)

| File | What it holds | Source and licence | Refresh |
|---|---|---|---|
| `data/largeload/us_inventory.json` | 11 US regions: balancing authorities, EIA-930 history, operator/utility forecasts, reported pipelines, evidence level; 26 named non-ERCOT projects with evidence | Operator and utility documents, regulators, company releases (primary); Epoch AI Frontier Data Centers directory (CC BY 4.0), EEI Large Load Projects list (Nov 2026), trade press (secondary). Every item carries its URL. | Manual review; rebuild with `scripts/make_us.py` then `scripts/make_regions.py` |
| `data/largeload/us_states.geojson` | Lower-48 state outlines for the national map | Natural Earth admin-1 (public domain) | Static |
| EIA-930 regional history | Annual TWh and coincident peak GW per region, 2015-2026 | EIA Form 930 `demand_adjusted_mwh` via PUDL nightly (CC BY 4.0); `scripts/eia930_regions.py` | Re-run script on a new PUDL build |

Data cleaning: an hour where one balancing authority reports more than 1.25 x its own 99th-percentile demand for that year is dropped as a data error. This removed a false 224 GW PJM "peak" in 2020 that the earlier ERCOT-pilot chart showed (corrected value 145.4 GW).

Evidence levels: **deep** (ERCOT: queue by status, audit, 20 projects), **moderate** (PJM, MISO: ISO forecast with large-load adjustments plus several named campuses), **thin** (SPP, Southeast, NYISO, California, Northwest & Mountain West, Southwest), **very thin** (Florida, ISO-NE: no named project with a published MW found).

## Units and definitions

- **MW (IT):** power available to computing equipment.
- **MW (facility):** IT plus cooling and losses. GridFuture converts IT→facility only with PUE (assumption 1.3, range 1.15-1.5), labelled.
- **MW (grid connection / approved):** the capacity of the connection or ERCOT approval. Not the same as demand.
- **Peak MW/GW vs annual MWh/TWh:** always kept separate. TWh = MW x hours x load factor (assumption).
- **Non-simultaneous vs coincident:** ERCOT's observed large load is the sum of each load's own monthly peak; coincident with system peak it was 98% of that (March 2025).

## Known gaps
- Outside ERCOT no operator publishes its large-load queue by status, so pipelines (Dominion 54.9 GW, PG&E 12.9 GW, NYISO 12.7 GW, APS 8 GW, SRP 2 GW, ISO-NE 0.285 GW) are shown as reported and never converted or summed.
- Northern Virginia, the largest data-center market, is represented only by Dominion's pipeline total: individual campuses rarely publish MW.
- Several EEI-listed projects have no stage in the source; they are set to stage 2 (site identified) and labelled "stage not stated in source".
- Southeast and Northwest regions group many utilities; their peaks are sums of balancing-authority demand at the same hour.

- ERCOT does not publish project-level queue data; the named inventory covers a small share of the queue.
- Samsung Taylor, TI Sherman, Tesla Robstown, ExxonMobil Baytown and the Wilbarger hydrogen project have no published MW; they add 0 MW.
- Sources blocked from the build sandbox (EIA API, SEC EDGAR, Federal Register, FERC eLibrary, PUCT Interchange PDFs) are listed in API_SETUP.md for automated jobs.
