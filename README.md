---
title: GridFuture AI
emoji: ⚡
colorFrom: green
colorTo: yellow
sdk: docker
app_port: 7860
pinned: false
short_description: US large-load electricity demand, every grid region
---

# GridFuture AI

Research prototype with two modules:

1. **US large-load intelligence (primary, all 11 lower-48 grid regions).** Sourced inventories of data-center and industrial large loads, duplicate detection, a stage-based demand-realization model, observed demand for every region, and each operator's own forecast side by side. ERCOT (Texas) is covered in the most depth; every region carries an evidence level. Stage probabilities are labelled assumptions, not validated predictions; see MODEL_CARD.md and RESEARCH_METHODOLOGY.md.
2. **Global research module.** Electricity demand and energy-mix forecasts for 200 countries to 2050, with explanations, scenarios and validation results.

Run locally: `pip install -r requirements.txt && uvicorn gridfuture.api:app --port 7860`, then open http://localhost:7860/#/ll_us. No API keys are needed (see API_SETUP.md).

This hosted copy is **view-only**: visitors can explore every page and run what-if simulations, but cannot change the forecasts. Forecasts are model estimates with uncertainty, not guarantees, and not investment advice.

Data: Ember (CC BY 4.0), World Bank (CC BY 4.0), IMF via Our World in Data, NREL ATB (CC BY 4.0), US EIA. See the Methods page.
