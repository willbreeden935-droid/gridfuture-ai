# Competitive analysis: GridFuture AI (large-load demand intelligence)

Researched 2026-12-13. Pricing is stated only where a public page shows it.

## Target customers and their current workflow

| Customer | Question they pay to answer | How they answer it today |
|---|---|---|
| ISO/utility load forecasters (ERCOT, Oncor, AEP Texas, Dominion) | How much requested large load to put in the plan, and when? | Transmission-provider submissions and officer letters, then ad-hoc haircuts. ERCOT's 2026 preliminary forecast (367.8 GW in 2032) was flagged by ERCOT itself as likely inflated, and ERCOT proposed a historical-realization or Batch Zero adjustment ([ERCOT notice M-B051826-01](https://www.ercot.com/services/comm/mkt_notices/M-B051826-01)). |
| IPPs, storage and renewable developers | Where will firm demand appear, so where to site and contract? | Consultants, queue trackers, news. |
| Infrastructure investors and lenders | Is a data-centre or powered-land deal real, and how fast will load ramp? | Commercial data-centre databases, site visits, lender advisors. |
| Large energy buyers | Will local prices and capacity tighten? | Market consultants. |

## Competitors and adjacent products

| Product | What it does | Data / method | Pricing (public) |
|---|---|---|---|
| **Grid Strategies** load growth reports | National 5-year peak-growth view from FERC Form 714 filings; 2025 report: 166 GW of five-year growth; Nov 2025: utility data-centre forecasts likely overstated by about 25 GW and use unrealistically high load factors ([Utility Dive](https://www.utilitydive.com/news/some-load-forecasts-using-unrealistically-high-load-factors-grid-strateg/805927/), [Grid Strategies](https://gridstrategiesllc.com/project/load-growth-forecast/)) | Utility filings, expert review | Free reports; consulting |
| **Epoch AI** data-centre directory | Building-level timelines of frontier AI data centres from permits and satellite imagery ([example](https://epoch.ai/data/ai-data-centers/directory/openai-stargate-abilene)) | CC BY; IT power estimates | Free |
| **Cleanview** | 5,434 US data centres on 1,836 campuses, updated daily ([ERCOT page](https://www.cleanview.co/data-centers/ercot)) | Power/IT capacity, tenants, online dates on paid plans | Contact sales |
| **Kardashev Labs ERCOT Large Load Tracker** | Monthly ERCOT queue by status, zone and type since 2022, transcribed from ERCOT decks ([site](https://large-load-tracker.kardashevlabs.org/)) | Aggregate only; ERCOT publishes no project-level data | Not stated |
| **interconnection.fyi / interconnectionqueue.org** | Generation and some load queue tracking | Queue data | Freemium |
| **DC Byte, datacenterHawk** | Commercial data-centre market intelligence (supply, absorption, pipeline) | Proprietary research | Not public |
| **Enverus, S&P Global, Wood Mackenzie, Aurora** | Power market and load forecasting services | Proprietary models and data | Enterprise subscriptions, not public |
| **LBNL / DOE** | US data-centre electricity use: 176 TWh in 2023 (4.4%), 325-580 TWh by 2028 ([LBNL](https://newscenter.lbl.gov/2025/01/15/berkeley-lab-report-evaluates-increase-in-electricity-demand-from-data-centers/)) | Bottom-up national model | Free |

## Unresolved customer problems

1. **Definitions get mixed.** IT load, facility power, grid connection and approved load are reported interchangeably. Example: Stargate Abilene appears as 1.2 GW (facility) and 824 MW (IT); Galaxy Helios as 1.63 GW approved, 800 MW contracted and 526 MW IT.
2. **Double counting.** Campus-level and phase-level announcements, and utility forecasts that already contain the same loads.
3. **No public realization probabilities.** ERCOT's queue is 466 GW (June 2026) while observed energized large load is about 5-6 GW; nobody publishes a transparent, project-linked conversion view.
4. **Behind-the-meter campuses** (Microsoft Pecos, Vantage Shackelford, Crusoe/Microsoft Abilene) change grid impact but are often counted as grid demand.

## Potential differentiation

| Claim | Status |
|---|---|
| Every MW keeps its published definition and source link; nothing derived from dollars | **Verified** in this build (tests enforce it) |
| Separate grid vs behind-the-meter demand | **Verified** in this build |
| Probability-weighted, correlated ranges instead of a single number | **Built**, but probabilities are assumptions |
| Stage scoring beats ERCOT's own adjustment and announced-at-face-value | **Untested hypothesis** (needs the backtest in RESEARCH_METHODOLOGY.md) |
| Revision feed showing how each new fact moves the forecast | **Built** for 8 events |

## Proprietary vs public data

The pilot uses only public data. Commercial databases (Cleanview paid tier, DC Byte) would add online dates and tenants faster but cannot be redistributed. ERCOT's project-level queue is confidential, so any product must combine aggregate queue data with public project evidence, as this one does.

## Commercial barriers

- Large incumbents with analyst teams and client relationships.
- Inventory upkeep is labour-intensive until discovery is automated.
- Credibility requires a published backtest.

## Testable willingness-to-pay hypotheses

1. A Texas IPP origination team would pay at least $5k/year for a weekly-updated ERCOT large-load realization view with evidence links (test: 10 discovery calls, 3 letters of intent).
2. Infrastructure lenders would pay per-project diligence reports ($1-3k each) on powered-land and data-centre deals (test: 2 paid pilots).
3. Municipal utilities and co-ops outside ERCOT would use a free version and pay for their own territory (test: sign-ups after a PJM pilot).
