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

## Units and definitions

- **MW (IT):** power available to computing equipment.
- **MW (facility):** IT plus cooling and losses. GridFuture converts IT→facility only with PUE (assumption 1.3, range 1.15-1.5), labelled.
- **MW (grid connection / approved):** the capacity of the connection or ERCOT approval. Not the same as demand.
- **Peak MW/GW vs annual MWh/TWh:** always kept separate. TWh = MW x hours x load factor (assumption).
- **Non-simultaneous vs coincident:** ERCOT's observed large load is the sum of each load's own monthly peak; coincident with system peak it was 98% of that (March 2025).

## Known gaps

- ERCOT does not publish project-level queue data; the named inventory covers a small share of the queue.
- Samsung Taylor, TI Sherman, Tesla Robstown, ExxonMobil Baytown and the Wilbarger hydrogen project have no published MW; they add 0 MW.
- Sources blocked from the build sandbox (EIA API, SEC EDGAR, Federal Register, FERC eLibrary, PUCT Interchange PDFs) are listed in API_SETUP.md for automated jobs.
