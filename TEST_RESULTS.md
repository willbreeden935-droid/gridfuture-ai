# Test results — 2026-12-13, branch `dev/large-load`

## Unit and API tests
Command: `python -m pytest -q tests`
Result: **18 passed** (about 8 s) on branch `dev/nationwide`.

| Test | What it checks |
|---|---|
| inventory loads | all 20 projects validate against the schema, coordinates inside Texas |
| no dollars to MW | projects with no disclosed MW contribute 0 MW, never a $-derived value |
| PUE basis | IT MW is converted to facility MW with the stated PUE assumption only |
| behind-the-meter | BTM projects only count their grid share |
| base loads | projects already in base-year demand are not added again |
| reproducible bands | same seed gives the same result; P10 ≤ P50 ≤ P90 |
| regional double counting and units | queue and named projects are not summed twice; TWh and GW kept separate |
| scenario ordering | delayed ≤ probability-weighted ≤ announced; utility forecast reported as-is |
| dedupe conflict | names with distinct tokens (e.g. Sweetwater 1 vs 2) go to manual review, not auto-merge |
| dedupe quality floor | precision ≥ 0.8 and recall ≥ 0.9 on 21 labelled announcements |
| revisions | every revision has a source, date and before/after stage |
| API | every v1 endpoint returns 200; unknown project id returns 404 |
| US inventory | all 11 regions present, each with a sourced forecast and 9+ full years of EIA data |
| US no dollars to MW | projects without MW add nothing anywhere in the country |
| demand history sanity | no year-over-year regional peak jump above 25% (caught the PJM 2020 spike) |
| national duplicates | nothing merged automatically; only the two known phase splits; no pair over 100 km apart |
| national bands | P10 ≤ P50 ≤ P90, P50 ≤ announced; Florida and ISO-NE show no model output |
| national API | summary has 11 regions; region filter works; unknown region returns 404 |

## Lint
`ruff check --select E,F,W --ignore E501,E701,E702 gridfuture/largeload.py tests` → all checks passed.

## Model checks (not proof of accuracy)
- Duplicate detection on labelled announcements: precision 0.857, recall 1.0. The remaining false merge is a campus announcement vs one of its phases (IREN Sweetwater), documented.
- Retrospective check on ERCOT approved-vs-observed large load (Jul 2025–Oct 2026): naive "approved = load" error 112.8% MAPE; utilisation-adjusted 59.6% MAPE. This is a short, in-sample comparison and is **not** a validated backtest. The tool is presented as a documented scenario and evidence tool.

## Browser checks, nationwide (Playwright, Chrome)
- Live server: national dashboard, project map (all US and ERCOT/MISO filters), trackers, region pages (PJM, Florida, California, ERCOT, MISO), methods and all ERCOT deep-dive pages render with no JavaScript errors, desktop and mobile.
- Static mode (GitHub Pages simulation): 11 pages render from `web/sapi/` with no calls to Render.
- Screenshots: `docs/screenshots/us_*`.

## Browser checks (Playwright, Chrome)
- Desktop 1440×900 and mobile 390×844: all 10 large-load pages plus home and overview render with no JavaScript errors.
- Static mode (GitHub Pages simulation, no server): all 11 pages render from `web/sapi/` with no calls to Render.
- Screenshots: `docs/screenshots/` (`desk_*`, `mob_*`, `static_*`).
