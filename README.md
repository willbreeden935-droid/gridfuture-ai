---
title: GridFuture AI
emoji: ⚡
colorFrom: green
colorTo: yellow
sdk: docker
app_port: 7860
pinned: false
short_description: Global electricity forecasts to 2050, explained
---

# GridFuture AI

Research prototype with two modules:

1. **US large-load intelligence (primary, ERCOT pilot).** A sourced inventory of data-center and industrial large loads in Texas, duplicate detection, a stage-based demand-realization model, and a regional outlook compared with ERCOT's own forecasts. Stage probabilities are labelled assumptions, not validated predictions; see MODEL_CARD.md and RESEARCH_METHODOLOGY.md.
2. **Global research module.** Electricity demand and energy-mix forecasts for 200 countries to 2050, with explanations, scenarios and validation results.

Run locally: `pip install -r requirements.txt && uvicorn gridfuture.api:app --port 7860`, then open http://localhost:7860/#/ll. No API keys are needed (see API_SETUP.md).

This hosted copy is **view-only**: visitors can explore every page and run what-if simulations, but cannot change the forecasts. Forecasts are model estimates with uncertainty, not guarantees, and not investment advice.

Data: Ember (CC BY 4.0), World Bank (CC BY 4.0), IMF via Our World in Data, NREL ATB (CC BY 4.0), US EIA. See the Methods page.
