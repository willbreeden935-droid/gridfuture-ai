"""Central configuration: paths, technology categories, scenario definitions.

Everything a non-programmer might want to change lives in this one file.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
REGISTRY = ROOT / "data" / "registry"
DB_PATH = ROOT / "data" / "gridfuture.duckdb"
WEB = ROOT / "web"
for _p in (RAW, PROCESSED, REGISTRY):
    _p.mkdir(parents=True, exist_ok=True)

FORECAST_END = 2050

# Technology categories the platform reports. These match what the observed
# data (Ember) actually distinguishes. Finer splits requested in the brief
# (utility vs rooftop solar, onshore vs offshore wind, geothermal, SMRs,
# hydrogen, CCS) are NOT separately observed in the free global data and are
# therefore not invented here -- see docs/LIMITATIONS.md.
TECHS = ["solar", "wind", "hydro", "bioenergy", "other_renewables",
         "nuclear", "gas", "coal", "other_fossil"]
TECH_LABEL = {
    "solar": "Solar", "wind": "Wind", "hydro": "Hydro", "bioenergy": "Bioenergy",
    "other_renewables": "Other renewables (incl. geothermal)", "nuclear": "Nuclear",
    "gas": "Natural gas", "coal": "Coal", "other_fossil": "Oil & other fossil",
}
EMBER_TO_TECH = {
    "Solar": "solar", "Wind": "wind", "Hydro": "hydro", "Bioenergy": "bioenergy",
    "Other renewables": "other_renewables", "Nuclear": "nuclear", "Gas": "gas",
    "Coal": "coal", "Other fossil": "other_fossil",
}
CLEAN = ["solar", "wind", "hydro", "bioenergy", "other_renewables", "nuclear"]
FOSSIL = ["gas", "coal", "other_fossil"]

# Lifecycle-ish emission factors (gCO2e/kWh) used ONLY for forecasts. They are
# fallbacks: wherever a country has observed Ember emissions for a fuel, the
# country's own observed intensity is used instead. Values are the global
# 2023 fleet averages computed from Ember at build time (see build_db.py),
# these constants are only the last-resort default.
DEFAULT_EF = {"coal": 950.0, "gas": 480.0, "other_fossil": 700.0, "bioenergy": 230.0,
              "solar": 0.0, "wind": 0.0, "hydro": 0.0, "nuclear": 0.0, "other_renewables": 0.0}

# ---------------------------------------------------------------------------
# Scenarios. Every number here is an ASSUMPTION (not a prediction) and is
# shown to the user as such on the Simulator and Methodology pages.
# Levers:
#   demand_mult      multiplies the gap between forecast and last observed demand
#   dc_twh_2035      extra global data-centre/AI demand in 2035 vs baseline (TWh),
#                    allocated to countries by their share of today's demand
#   ev_heat_mult     multiplier on the electrification uplift
#   solar_wind_cost  multiplier on solar/wind/battery cost (1 = central path)
#   fossil_price     multiplier on gas/coal fuel price
#   carbon_price     USD per tonne CO2 applied in the least-cost engine
#   nuclear_mult     multiplier on nuclear build limits
#   build_mult       multiplier on how fast wind/solar can be added per year
#                    (lower = transmission / permitting / interconnection limits)
#   delay_years      average extra delay applied to announced projects
#   climate          "ssp245" (central) or "ssp585" (hot) cooling demand
#   vre_cap          largest share of generation that solar+wind may reach
# ---------------------------------------------------------------------------
BASE_LEVERS = dict(demand_mult=1.0, dc_twh_2035=0.0, ev_heat_mult=1.0, solar_wind_cost=1.0,
                   fossil_price=1.0, carbon_price=0.0, nuclear_mult=1.0, build_mult=1.0,
                   delay_years=0.0, climate="ssp245", vre_cap=0.70)
SCENARIOS = {
    "current_policies": dict(name="Current trends (central case)",
        plain="What happens if the world keeps moving roughly the way it has been.", levers={}),
    "high_ai": dict(name="High AI & data-centre growth",
        plain="Data centres use far more electricity than expected.",
        levers=dict(dc_twh_2035=1000.0)),
    "low_demand": dict(name="Low demand growth",
        plain="Efficiency improves and economies grow more slowly, so demand rises less.",
        levers=dict(demand_mult=0.7)),
    "accelerated_renewables": dict(name="Accelerated renewables",
        plain="Solar, wind and batteries get cheaper faster and are built faster.",
        levers=dict(solar_wind_cost=0.75, build_mult=1.4)),
    "high_fossil_prices": dict(name="High fossil-fuel prices",
        plain="Gas and coal cost twice as much.", levers=dict(fossil_price=2.0)),
    "accelerated_nuclear": dict(name="Accelerated nuclear",
        plain="Countries build nuclear plants much faster than in the past.",
        levers=dict(nuclear_mult=3.0)),
    "high_electrification": dict(name="High electrification",
        plain="Electric vehicles and electric heating spread quickly.",
        levers=dict(ev_heat_mult=1.8, demand_mult=1.1)),
    "transmission_constraints": dict(name="Transmission constraints",
        plain="Grid bottlenecks slow down how fast new wind and solar can connect.",
        levers=dict(build_mult=0.6, delay_years=2.0)),
    "climate_stress": dict(name="Climate stress",
        plain="A hotter world: more air-conditioning demand.",
        levers=dict(climate="ssp585", demand_mult=1.03)),
    "tech_breakthrough": dict(name="Technology breakthrough",
        plain="Clean technologies become dramatically cheaper.",
        levers=dict(solar_wind_cost=0.55, build_mult=1.6, nuclear_mult=1.5, vre_cap=0.80)),
    "carbon_price": dict(name="Carbon price ($75/t)",
        plain="Polluters pay $75 for each tonne of CO2.", levers=dict(carbon_price=75.0)),
}


def levers_for(scenario_id: str) -> dict:
    lv = dict(BASE_LEVERS)
    lv.update(SCENARIOS[scenario_id]["levers"])
    return lv
