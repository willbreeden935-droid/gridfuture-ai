# Research methodology

## Research question
What share of announced large-load electricity demand in ERCOT materialises, when, and does stage-based evidence predict it better than taking announcements (or transmission-provider submissions) at face value?

## Hypotheses
- **H1.** Less than a third of the MW in ERCOT's June 2026 large-load queue will be drawing power by 2030.
- **H2.** A stage-based score (contracts, construction, energization) predicts project-level completion better than the base rate and better than "all announced".
- **H3.** Shared risks (chip supply, financing, ERCOT rules) make outcomes correlated, so independent-project error bands are too narrow.

## Literature and context (selected)
- LBNL 2024 US Data Center Energy Usage Report: 176 TWh in 2023, 325-580 TWh by 2028.
- Grid Strategies (2025): five-year US peak growth forecast of 166 GW; utility data-centre forecasts likely overstated by about 25 GW with unrealistic load factors.
- ERCOT (2026): preliminary LTLF 367.8 GW in 2032 flagged as likely inflated; proposed historical-realization or Batch Zero adjustment; Dec 2026 audit qualified about 180 GW of 474 GW requested.
- Generator-side analogue: GridFuture's EIA-860M model shows development status is a strong predictor of generator completion (AUC 0.77 status-only, 0.87 full model).

## Data
See DATA_CATALOG.md. Every number keeps its source, unit, definition and date.

## Method
1. Build a named-project inventory from primary sources; label secondary sources.
2. Resolve duplicates (fuzzy matching + distance + MW; manual review for conflicting names).
3. Assign stages using explicit evidence rules (e.g. binding lease = stage 5; substation energized = 7).
4. Simulate realization: stage probability, slip, ramp, utilisation, PUE; Gaussian copula for shared risk.
5. Regional view: convert ERCOT's queue by status, add to ERCOT's base demand excluding new large loads.
6. Revisions: each new fact changes a stage; record before/after expected MW.

## Baselines
(a) all announced on schedule; (b) ERCOT TSP-submitted forecast; (c) a simple historical rate (observed/approved ≈ 0.44-0.54); (d) stage scoring; (e) a fitted survival or logistic model once data exist.

## Evaluation design (to be run as data accumulate)
- Freeze the inventory at past dates (monthly snapshots from 2022, from ERCOT decks and archived pages) to avoid look-ahead.
- Metrics: MW error by year, Brier score and calibration for completion by horizon, timing error (months), coverage of P10-P90 bands.
- Current results: aggregate approved-vs-observed check only (naive 113% MAPE); 8 matured projects tabulated; duplicate detection 86% precision / 100% recall in-sample.

## Sensitivity
Reported in-app: stage probabilities low/high, correlation 0/0.6, extra 1-year delay.

## Nationwide extension (2026-12-13)

The research question is now asked for every US grid region, but the evidence to answer it exists in depth only for ERCOT. For the other ten regions GridFuture reports (1) observed demand, (2) the operator's or utilities' own forecast, (3) reported pipelines as published, and (4) named projects through the ERCOT-calibrated stage model, with an explicit evidence level. No validation outside ERCOT has been attempted; doing so needs dated project histories per region (for example PJM large-load adjustment vintages and utility IRP vintages).

## Uncertainty and limitations
Subjective probabilities; small named sample; secondary transcriptions of ERCOT slides; ISO inferred from location for some projects; behind-the-meter grid share is a rule of thumb.

## Reproducibility
`python -m pytest -q tests` runs the checks. All Monte Carlo runs use fixed seeds. `python -I scripts/build_static.py web/sapi` rebuilds the published JSON.

## Potential contribution
A transparent, citation-backed method for discounting large-load requests, with an explicit validation plan. It is publishable as a methods note once the frozen-date backtest is run.

## Verdict for now
GridFuture is a **documented scenario and evidence tool**, not a validated predictor, until the backtest above is complete.
