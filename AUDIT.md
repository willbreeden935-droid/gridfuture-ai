# GridFuture AI: technical and commercial audit

Audit date: 2026-12-13. Branch: `dev/large-load`. Auditor: Claude (Opus 5.5), working for Will Breeden.

## 1. What the repository contains

| Part | Files | What it does |
|---|---|---|
| Backend | `gridfuture/api.py` (FastAPI), `service.py`, `demand.py`, `mix.py`, `optimize.py`, `realization.py`, `monitor.py`, `assistant.py` | Global demand and generation-mix forecasts for 200 countries to 2050, a what-if simulator, SHAP explanations, an RSS news monitor and a research assistant. |
| Data | `data/gridfuture.duckdb.gz` (44 MB), `data/raw/`, `data/processed/`, `data/snapshots/` | Ember yearly electricity, World Bank, IMF via OWID, NREL ATB, US EIA-860M. Source licences in `data/registry/source_licensing.json`. |
| Frontend | `web/index.html`, `web/app.js`, `web/app.css`, ECharts | Plain JavaScript single-page app, no build step. |
| Hosting | `Dockerfile`, `render.yaml`, `.github/workflows/pages.yml`, `keepalive.yml` | Render free web service (Python API) + GitHub Pages (static copy with precomputed JSON in `web/sapi/`). |

## 2. Feature check (browser-tested with Playwright and Chrome, 2026-12-13)

| Feature | Works? | Notes |
|---|---|---|
| Global overview, country, technology pages | Yes | Served from precomputed JSON on GitHub Pages for the central scenario; other scenarios call the Render API. |
| Future simulator, value calculator | Yes, via Render | Live calculation. Render's free tier sleeps; a 10-minute GitHub Actions ping keeps it warm. |
| Prediction explorer (SHAP) | Partly | Only the default view is precomputed; other combinations call Render. |
| Research assistant | Partly | The language-model path is switched off on public hosting (needs a server-side key). Example questions return template answers. |
| Intelligence feed | Static on Pages | RSS monitor runs only on the server; the Pages copy is a snapshot. Owner actions (approve/refresh) are locked on public hosts, by design. |
| Install as app (PWA) | Yes | Manifest, service worker, Install button and iPhone instructions. |
| Mobile layout | Yes | Sidebar collapses to a menu; wide tables scroll horizontally. |

## 3. Data and model findings

- **Real data, not synthetic.** All global series come from named public datasets with licences recorded. No synthetic data was found.
- **Precomputed results.** The GitHub Pages copy serves precomputed JSON (`web/sapi/`). This is labelled in DEPLOYMENT.md and is a deliberate speed/cost trade-off, not hidden.
- **Global demand forecasts** are statistical models with validation in `data/processed/validation.json` (internal consistency checks; SHAP additivity).
- **Generator realization model (Engine B)** is the strongest validated piece: logistic regression on EIA-860M planned generators, trained on 2016-2019 vintages and tested on 2020-2021, Brier 0.144 vs 0.183 for status-only and 0.241 for the base rate; AUC 0.87. It predicts *generation* projects, not large *loads*.
- **Gap against the new brief:** the platform had no US large-load (data centre / industrial) inventory, no demand-realization model for loads, and no ISO-level forecast comparison.
- **Hard-coded numbers:** scenario lever values in `config.py` are explicit, documented assumptions. Not a defect.

## 4. Security

- No API keys or secrets are in the repository or frontend. The Anthropic key is read from the environment and the LLM path is disabled on public hosts (`GRIDFUTURE_DISABLE_LLM=1`).
- Owner-only endpoints (`/api/feed/review`, `/api/feed/refresh`, `/api/docs`) are blocked unless the request comes from localhost without proxy headers.
- CORS on the Render API allows only `https://willbreeden935-droid.github.io`.
- Dependencies are pinned in `requirements.txt`.

## 5. Reliability and dependencies

- **Render free tier** sleeps after inactivity and needs several minutes to load models on 0.1 CPU. Mitigated by GitHub Pages for reading and a keep-alive ping for live calculations. GitHub disables scheduled workflows after 60 days without repository activity, so the ping needs an occasional commit.
- **Network limits of the build environment:** EIA, Ember, SEC EDGAR, the Federal Register, FERC eLibrary and Grid Status could not be reached from the cloud sandbox used for this work. Data from PUDL's public S3 mirror (EIA-930), ERCOT documents (via web retrieval), company releases and secondary trackers was used instead. All ingestion that needs those hosts is listed in ROADMAP.md and can run from GitHub Actions, which has open internet.

## 6. Commercial and research position (summary; see COMPETITIVE_ANALYSIS.md)

- Verified differentiation: an open, evidence-linked, ISO-specific realization view that keeps MW definitions separate (IT vs facility vs grid connection vs approved load) and never adds project lists on top of utility forecasts that already contain them.
- Untested hypotheses: that planners, IPPs and investors will pay for this; that stage-based scores beat ERCOT's own adjustments.

## 7. Development complexity and operating cost

| Item | Effort | Cost |
|---|---|---|
| ERCOT inventory upkeep (manual evidence review) | ~2 h/week | $0 |
| Automated discovery (EDGAR, Federal Register, PUCT, news) via GitHub Actions | 2-3 weeks | $0 on public repo |
| PJM and MISO pilots | 2-4 weeks each | $0 |
| Always-on API (no cold starts) | small | Render 0.5 CPU instance $7/month, 1 CPU $25/month (render.com/pricing, checked 2026-12-13); not purchased |
| Managed Postgres (Supabase free tier) | 1 week | $0 to start |

## 8. What was done on this branch

See CHANGELOG.md. In short: an ERCOT large-load inventory (20 named projects, 1 exclusion), duplicate detection, a correlated Monte Carlo realization forecast, an ERCOT queue-level forecast with five clearly separated scenarios, a revision/alert feed, 10 new pages, v1 API endpoints, tests and documentation.
