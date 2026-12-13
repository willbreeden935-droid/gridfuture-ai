# Model cards

## 1. Large-load realization model (project level, ERCOT)

| | |
|---|---|
| Code | `gridfuture/largeload.py` (`simulate_projects`, `project_profile`, `expected_mw`) |
| Version | inventory 2026-12-13.1 |
| Purpose | Estimate how many MW of the named ERCOT large-load projects will be drawing power in each year 2026-2032, with an 80% range. |
| Type | Transparent stage-based scoring + seeded Monte Carlo (2,000 draws) with a Gaussian copula for shared risk. **Not trained on outcomes.** |
| Inputs | Stage (1-10), stage date, developer's energization date and phases, published MW and its definition, sector, behind-the-meter status. |
| Outputs | Facility MW and grid MW by year (P10/P50/P90, mean); naive "announced" path; delayed scenario. |

**Assumptions (all shown in the app with an Assumption label):** stage completion probabilities (15% announced ... 95% energized, 100% operating; delayed 15%, cancelled 2%), with low/high ranges; developer dates slip by 0-3 years depending on stage; PUE 1.3 (1.15-1.5) to convert IT MW to facility MW; steady-state utilisation 0.75 (0.6-0.9); ramp 1-3 years by sector; shared-risk correlation 0.3 (0-0.6); behind-the-meter campuses contribute 0 (yes) or 50% (partial) to grid demand; ERCOT coincidence factor 0.98 (observed, March 2025).

**Evaluation:** no outcome-based validation is possible yet (fewer than 25 projects, most horizons still open). Checks that do exist: approved-vs-observed ERCOT aggregate (a naive "approved = drawn" view has 113% MAPE; utilisation alone 60%); 8 projects whose promised date has passed are tabulated; sensitivity to each assumption is reported (2030 P50 moves from about 3.5 GW to 4.9 GW across the stage-probability range).

**Limitations:** subjective probabilities; small inventory relative to the 466 GW queue; ISO is inferred from location for some projects; some MW come from secondary trackers (labelled); campus-vs-phase announcements can still be merged by the duplicate detector.

**Do not use** for investment decisions without independent diligence. It is a scenario and evidence tool.

## 2. ERCOT queue conversion model (regional)

| | |
|---|---|
| Code | `simulate_queue`, `regional_forecast` |
| Inputs | ERCOT large-load queue by status as of 2026-06-01 (Kardashev Labs transcription of ERCOT decks); ERCOT 2026 record peak 91.1 GW; ERCOT 2032 base demand excluding new medium and large loads 111 GW (ERCOT, Dec 2026). |
| Method | Each status (approved, planning studies approved, under review, no studies) has an assumed conversion rate with a range (90%, 50%, 20%, 6%) and an energization window; utilisation and coincidence applied; correlated shock shared across statuses. Added to a straight-line base path from 91.1 GW (2026) to 111 GW (2032). |
| Output | New large-load peak (GW) P10/P50/P90; ERCOT peak under five scenarios; energy (TWh) for base and probability-weighted. |
| Result (run 2026-12-13) | New large load at the 2030 peak: P50 about 21 GW (7-48 GW). 2032 peak: about 154 GW P50 vs ERCOT preliminary 367.8 GW and 295 GW if all RFI requests arrive. |
| Not double counted | Loads energized before June 2026 are inside the 2026 peak; GridFuture does not add its forecast to ERCOT's TSP forecast. |

## 3. Duplicate-project detector

| | |
|---|---|
| Code | `pair_score`, `resolve_duplicates`, `dedupe_evaluation` |
| Method | Weighted similarity of name (RapidFuzz token-set), developer, distance (haversine, 0 at 25 km) or city, and MW ratio. Pairs that share developer and town but carry different distinctive name tokens (tenant or site names) are capped below the merge threshold and sent to manual review. |
| Evaluation | 21 hand-labelled announcements of 15 projects: pairwise precision 86%, recall 100%. **In-sample** (rules tuned on the same examples). Known error: a 2 GW campus announcement merged with its 1.4 GW first phase. |

## 3b. Nationwide named-project model (all US regions)

- **What it does:** runs every named project in the country (46) through the same stage model as ERCOT in one correlated Monte Carlo (1,500 draws), and reports grid MW bands per region and nationally.
- **What it is not:** a regional forecast. Outside ERCOT it covers only projects with a public source, so it is a floor. Operator forecasts are shown next to it, never added to it.
- **Assumptions:** identical stage probabilities, PUE, utilisation and correlation in every region. These come from ERCOT judgement and are **not validated** anywhere, least of all outside Texas.
- **Inputs outside ERCOT** often come from Epoch AI satellite-based IT-power estimates (secondary). MW definitions are kept per project.
- **Duplicate check:** the ERCOT entity-resolution rules run across the whole country; projects more than 100 km apart are never treated as duplicates. Two deliberate phase splits (IREN Sweetwater 1/2, TSMC Arizona phase one/expansion) are recorded with `related_project`.

## 4. Existing global models (unchanged)

Global demand and mix forecasts and the EIA-860M generator realization model (Brier 0.144 vs 0.183 status-only, AUC 0.87 on 2020-2021 vintages) are documented on the in-app "Global methods & validation" page and in `data/processed/validation.json`.
