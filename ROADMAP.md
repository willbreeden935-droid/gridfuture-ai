# GridFuture AI roadmap

Goal: answer "how much announced large-load electricity demand will actually materialise, where and when?" for US grid planners, IPPs, developers and investors. ERCOT first, then PJM and MISO.

Status keys: **Done**, **Next**, **Later**, **Blocked** (with reason).

## Phase 1: Foundation
- **Done** Audit (AUDIT.md), dev branch, source attribution per record, data-freshness dates, tests and CI (`.github/workflows/tests.yml`).
- **Done** Static + live hosting with labelled precomputed results.
- **Next** Move the large-load inventory from JSON into the shared Postgres schema (source registry, projects, revisions, forecast runs). Supabase free tier is enough to start.

## Phase 2: Flagship (this branch)
- **Done** ERCOT inventory: 20 named projects with evidence, MW definitions and stages; 1 project excluded after checking its grid (Fermi America, SPP).
- **Done** Duplicate detection with a manual review queue.
- **Done** Stage-based, correlated Monte Carlo realization forecast; queue-level ERCOT forecast; five scenarios kept separate; revision feed with before/after impact.
- **Next** Extend the inventory to the ERCOT Batch Zero list once applicants and companies disclose results (ERCOT notified applicants on 2026-12-14).

## Phase 3: Intelligence and validation
- **Next** Automated discovery jobs on GitHub Actions (open internet): SEC EDGAR full-text and 8-K/10-Q filings (needs `SEC_USER_AGENT`), Federal Register API, PUCT Interchange filings (Projects 58480, 58481, 59142), ERCOT Large Load Working Group decks (monthly queue by status), GDELT for news discovery that points to primary documents.
- **Next** Monthly queue-status history 2022-2026 from ERCOT LLWG decks, to estimate stage transition rates and times (survival analysis with lifelines).
- **Next** Backtest frozen at past dates: all-announced vs historical rate vs stage scoring vs fitted model; calibration plots.
- **Later** Language-model extraction of project fields from filings with citations (Docling/PyMuPDF + Pydantic schemas). Numbers stay deterministic.
- **Blocked** Utility IRP and county permit scraping: heterogeneous sources; start with Oncor, CenterPoint and AEP Texas filings at PUCT.

## Phase 4: Professional experience
- **Next** County-level map layer (Census TIGER), watchlists, executive PDF export, saved scenarios.
- **Later** MapLibre for larger inventories (current ECharts map is adequate for under 200 points).

## Phase 5: Deployment and integration
- **Next** Publish the v1 API contract (OpenAPI at `/api/docs` on the owner's machine) and connect Landlight to `/api/v1/infrastructure/opportunities` once Landlight has a server.
- **Later** PJM (Dominion, AEP Ohio, ComEd large-load filings) and MISO (Entergy, Ameren) pilots.

## Things this roadmap will not do
- Convert investment dollars into MW.
- Present stage probabilities as validated predictions before the backtest exists.
- Add a project list on top of a utility forecast that already contains those loads.
