# Changelog

## 2026-12-13 — US large-load intelligence (ERCOT pilot) · branch `dev/large-load`

Added
- US large-load demand intelligence is now the primary module (10 new pages: dashboard, project map, data-center tracker, industrial tracker, demand forecast, regional outlook, infrastructure opportunities, utility forecast comparison, revisions feed, methods). The global 200-country forecast stays as the "Global research module".
- `data/largeload/ercot_inventory.json`: 20 ERCOT large-load projects with sources, evidence dates, stage (1–10), MW definition (IT vs facility vs grid connection), behind-the-meter flag, and exclusions (Fermi America Matador is in SPP, not ERCOT). ERCOT queue aggregates, audit results and forecasts with citations.
- `data/largeload/revisions.json`: 8 dated revision events with before/after stage and modelled 2030 impact.
- `data/largeload/regional_demand_eia930.json`: 2015–2026 annual TWh and peak GW for ERCOT, PJM, MISO (EIA-930 via PUDL).
- `gridfuture/largeload.py`: entity resolution (RapidFuzz + distance, conflict cap for distinct names), stage-based demand-realization Monte Carlo with correlated shared risk, queue-level regional forecast with six labelled views, sensitivity, labelled-announcement dedupe evaluation, retrospective check.
- API: `/api/v1/health`, `/api/v1/large-load/summary`, `/api/v1/large-load/projects`, `/api/v1/projects/evidence`, `/api/v1/demand/forecast`, `/api/v1/forecasts/revisions`, `/api/v1/infrastructure/opportunities`, `/api/v1/models/validation`, `/api/v1/sources`.
- Static copies of all v1 endpoints in `web/sapi/` so the GitHub Pages site needs no server.
- 12 pytest tests and a CI workflow (`.github/workflows/tests.yml`).
- Docs: AUDIT, ROADMAP, COMPETITIVE_ANALYSIS, DATA_CATALOG, MODEL_CARD, RESEARCH_METHODOLOGY, API_SETUP, DEPLOYMENT, TEST_RESULTS, `.env.example`, `docs/screenshots/`.

Changed
- Default route is `#/ll`; app install start URL updated; service worker cache bumped to `gridfuture-v3`.
- `scripts/build_static.py` moved into the repo and exports the large-load endpoints.

Design
- Okabe-Ito colorblind-safe palette, every series has a text label, line style and marker; bars use pattern fills; data is tagged OBSERVED / MODEL / ASSUMPTION / SCENARIO.

Rules enforced in code and tests
- No conversion of investment dollars into MW. Projects without a disclosed MW count as 0 and are labelled "not disclosed".
- Stage probabilities are labelled assumptions, not validated predictions.
- Energy (TWh) and capacity (GW) are kept in separate fields and charts.

## 2026-12-12
- GitHub Pages copy with precomputed JSON, Render as live fallback, keep-alive ping.
- Logo, favicon, PWA manifest, service worker, Install button, iPhone Add to Home Screen sheet.
