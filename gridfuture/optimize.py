"""Engine C - least-cost energy-system optimisation (linear programme, HiGHS solver).

Plain-language idea
-------------------
For one country and one future year, ask: "What is the CHEAPEST set of power plants
and batteries that keeps the lights on in every part of a typical day?"
The answer is an economic benchmark -- what a cost-minimising planner would build --
NOT a prediction of what will really happen. The platform shows it next to the
"likely path" so users can see where reality is expected to differ from least cost.

Model (deliberately small so it runs on a laptop for ~200 countries):
  * one representative day split into 4 blocks (night, morning, midday, evening)
  * existing plants (after retirements) plus new solar, wind, gas, coal, nuclear, 4h batteries
  * supply = demand in every block; batteries charge/discharge with 85% round-trip efficiency
  * firm-capacity (reliability) requirement; hydro/bio limited to today's energy
  * build-rate limits for solar, wind and nuclear
Costs: NREL Annual Technology Baseline 2024 (US costs applied everywhere -- a stated
limitation); fuel prices: World Bank Commodity Price Data, 10-year real average.
Solved with HiGHS through scipy.optimize.linprog.
"""
import numpy as np
from scipy.optimize import linprog

HOURS = np.array([8.0, 4.0, 6.0, 6.0])               # night, morning, midday, evening
BLOCKS = ["Night", "Morning", "Midday", "Evening"]
LOAD_SHAPE = np.array([0.85, 1.00, 1.05, 1.13])       # ASSUMPTION: stylised daily load shape
LOAD_SHAPE = LOAD_SHAPE / (LOAD_SHAPE * HOURS).sum() * 24
SOLAR_SHAPE = np.array([0.0, 0.8, 2.6, 0.2])          # ASSUMPTION: stylised solar output shape
SOLAR_SHAPE = SOLAR_SHAPE / (SOLAR_SHAPE * HOURS).sum() * 24
FIRM_CREDIT = dict(solar=0.05, wind=0.12, hydro=0.6, bioenergy=0.9, other_renewables=0.9, nuclear=0.95,
                   gas=0.95, coal=0.9, other_fossil=0.9, battery=0.6)   # ASSUMPTION
RESERVE = 1.15                                        # ASSUMPTION: 15% reserve margin
WACC, LIFE = 0.07, dict(solar=30, wind=30, gas=30, coal=40, nuclear=60, battery=15)
RETIRE_RATE = dict(gas=0.025, coal=0.025, other_fossil=0.03, nuclear=0.017, solar=0.01, wind=0.01)
BUILD_PACE_MULT = 4.0     # ASSUMPTION: can build up to 4x the recent yearly pace
RTE = 0.85
GEN = ["solar", "wind", "hydro", "bioenergy", "other_renewables", "nuclear", "gas", "coal", "other_fossil"]
NEW = ["solar", "wind", "gas", "coal", "nuclear", "battery"]
GAS_ZONE = {"North America": "gas_us", "Europe": "gas_eu", "Middle East": "gas_us"}  # producers ~ domestic price


def crf(n, r=WACC):
    return r * (1 + r) ** n / ((1 + r) ** n - 1)


def cost_inputs(con):
    atb = con.sql("select * from atb_costs where scenario='Moderate'").df()
    px = con.sql("select * from commodity_prices where year between 2015 and 2024").df().mean(numeric_only=True)
    fuel = dict(gas_us=px.gas_us_usd_mmbtu, gas_eu=px.gas_eu_usd_mmbtu, gas_lng=px.lng_jp_usd_mmbtu,
                coal=px.coal_usd_t / 23.8, oil=px.brent_usd_bbl / 5.8)     # $/MMBtu
    tab = {}
    for (t, m), d in atb.groupby(["tech", "metric"]):
        s = d.set_index("year").value.sort_index()
        tab[(t, m)] = s.reindex(range(2022, 2051)).interpolate().bfill().ffill()
    return dict(atb=tab, fuel={k: float(v) for k, v in fuel.items()})


def solve(s, demand_twh, year, lv, costs):
    """s: country state from mix.prepare_states. Returns dict or None if infeasible."""
    atb, fuel = costs["atb"], costs["fuel"]
    yrs = max(1, year - s["T"])
    load = demand_twh * s["gen_ratio"] / 8.76 * LOAD_SHAPE          # GW by block
    peak = load.max() * 1.08
    exist = {t: s["cap_T"][t] * max(0.0, 1 - RETIRE_RATE.get(t, 0.0) * yrs) for t in GEN}
    cf = s["cf"]
    avail = {t: np.full(4, min(0.95, cf[t] / 0.9 if t in ("gas", "coal", "other_fossil") else cf[t])) for t in GEN}
    for t in ("gas", "coal", "other_fossil"):
        avail[t] = np.full(4, 0.88)
    avail["nuclear"] = np.full(4, max(cf["nuclear"], 0.85))
    avail["solar"] = np.minimum(1.0, cf["solar"] * SOLAR_SHAPE)
    budget = {t: s["gen_T"][t] / 365 * 1000 for t in ("hydro", "bioenergy", "other_renewables")}   # GWh/day
    for t in budget:
        avail[t] = np.full(4, 0.95)

    gas_p = fuel[GAS_ZONE.get(s["region"], "gas_lng")] * lv["fossil_price"]
    coal_p, oil_p = fuel["coal"] * lv["fossil_price"], fuel["oil"] * lv["fossil_price"]
    cp = lv["carbon_price"]
    A_ = lambda t, m: float(atb[(t, m)].get(year, np.nan))
    var = {   # $/MWh
        "solar": 0.0, "wind": 0.0, "hydro": 2.0, "other_renewables": 5.0, "bioenergy": 35.0,
        "nuclear": A_("nuclear", "Fuel") + A_("nuclear", "Variable O&M"),
        "gas": gas_p * A_("gas", "Heat Rate") + A_("gas", "Variable O&M"),
        "coal": coal_p * A_("coal", "Heat Rate") + A_("coal", "Variable O&M"),
        "other_fossil": oil_p * 10.0 + 5.0,
    }
    for t in GEN:
        var[t] += cp * s["ef"][t] / 1000.0
    rm = lv["solar_wind_cost"]
    fixed = {}   # $ per kW-year for NEW capacity
    for t in NEW:
        m = rm if t in ("solar", "wind", "battery") else 1.0
        fixed[t] = m * (A_(t, "CAPEX") * crf(LIFE[t]) + A_(t, "Fixed O&M"))

    # ---- variables: g[t,b] (9x4), charge[b], discharge[b], new[6]
    ng = len(GEN) * 4
    iC, iD, iN = ng, ng + 4, ng + 8
    nv = iN + len(NEW)
    gi = lambda t, b: GEN.index(t) * 4 + b
    c = np.zeros(nv)
    for t in GEN:
        for b in range(4):
            c[gi(t, b)] = var[t] * HOURS[b] * 365 / 1000.0          # M$ per GW-block-year
    for j, t in enumerate(NEW):
        c[iN + j] = fixed[t]                                        # $/kW-yr == M$/GW-yr
    A_eq, b_eq, A_ub, b_ub, names = [], [], [], [], []
    for b in range(4):                                              # energy balance
        r = np.zeros(nv)
        for t in GEN:
            r[gi(t, b)] = 1
        r[iD + b], r[iC + b] = 1, -1
        A_eq.append(r); b_eq.append(load[b])
    r = np.zeros(nv)                                                # battery energy neutrality
    r[iD:iD + 4] = HOURS
    r[iC:iC + 4] = -RTE * HOURS
    A_eq.append(r); b_eq.append(0.0)
    for t in GEN:                                                   # capacity limits
        for b in range(4):
            r = np.zeros(nv)
            r[gi(t, b)] = 1
            if t in NEW:
                r[iN + NEW.index(t)] = -avail[t][b]
            A_ub.append(r); b_ub.append(avail[t][b] * exist[t]); names.append(("cap", t, b))
    for t, e in budget.items():                                     # energy budgets
        r = np.zeros(nv)
        for b in range(4):
            r[gi(t, b)] = HOURS[b]
        A_ub.append(r); b_ub.append(e); names.append(("budget", t, None))
    jb = iN + NEW.index("battery")
    for b in range(4):
        for i0 in (iC, iD):
            r = np.zeros(nv); r[i0 + b] = 1; r[jb] = -1
            A_ub.append(r); b_ub.append(0.0); names.append(("battery_power", None, b))
    r = np.zeros(nv); r[iD:iD + 4] = HOURS; r[jb] = -4.0
    A_ub.append(r); b_ub.append(0.0); names.append(("battery_energy", None, None))
    r = np.zeros(nv)                                                # reliability
    for j, t in enumerate(NEW):
        r[iN + j] = -FIRM_CREDIT[t]
    A_ub.append(r); b_ub.append(sum(FIRM_CREDIT[t] * exist[t] for t in GEN) - RESERVE * peak)
    names.append(("firm_capacity", None, None))

    bounds = [(0, None)] * nv
    pace = {t: max(s["inc"][t], s["norm_inc"][t], 0.002 * s["demand_T"]) / (8.76 * cf[t]) for t in ("solar", "wind")}
    limit = {t: BUILD_PACE_MULT * lv["build_mult"] * pace[t] * max(0, yrs - lv["delay_years"]) for t in ("solar", "wind")}
    nuc_ok = year >= 2035
    limit["nuclear"] = (lv["nuclear_mult"] * max(0.5 * s["cap_T"]["nuclear"], 0.0) * (yrs / 25) if nuc_ok else 0.0)
    for t, L in limit.items():
        bounds[iN + NEW.index(t)] = (0, L)

    res = linprog(c, A_ub=np.array(A_ub), b_ub=np.array(b_ub), A_eq=np.array(A_eq), b_eq=np.array(b_eq),
                  bounds=bounds, method="highs")
    if res.status != 0:
        return None
    x = res.x
    gen = {t: float(sum(x[gi(t, b)] * HOURS[b] for b in range(4)) * 365 / 1000) for t in GEN}
    new = {t: float(x[iN + j]) for j, t in enumerate(NEW)}
    total = sum(gen.values())
    emis = sum(gen[t] * s["ef"][t] for t in GEN) / 1000
    duals = -res.eqlin.marginals[:4] if False else res.eqlin.marginals[:4]
    mc = [float(duals[b] / (HOURS[b] * 365 / 1000)) for b in range(4)]     # $/MWh by block
    mc_avg = float(sum(mc[b] * load[b] * HOURS[b] for b in range(4)) / (load * HOURS).sum())
    binding = []
    up = res.upper.marginals
    for t in limit:
        j = iN + NEW.index(t)
        if limit[t] > 0 and abs(up[j]) > 1e-6:
            binding.append(dict(constraint=f"Build-rate limit on new {t}", shadow_value_musd_per_gw=round(float(-up[j]), 1),
                                plain=f"The model wanted more new {t} than the assumed build pace allows."))
    im = res.ineqlin.marginals
    if abs(im[-1]) > 1e-6:
        binding.append(dict(constraint="Reliability (firm capacity) requirement",
                            shadow_value_musd_per_gw=round(float(-im[-1]), 1),
                            plain="Extra dependable capacity had to be built just to cover peak demand."))
    for (kind, t, b), v in zip(names, im):
        if kind == "budget" and abs(v) > 1e-6 and s["gen_T"][t] > 0.01 * total:
            binding.append(dict(constraint=f"Energy limit on {t}", shadow_value_musd_per_gw=None,
                                plain=f"More {t} would lower cost, but it is held at today's output."))
    return dict(gen=gen, new_gw=new, exist_gw=exist, battery_gw=new["battery"], emissions_mt=emis,
                intensity=emis / total * 1000 if total else None,
                system_cost_usd_mwh=float(res.fun / (demand_twh * s["gen_ratio"])) if demand_twh else None,
                marginal_cost_by_block=dict(zip(BLOCKS, [round(m, 1) for m in mc])),
                marginal_cost_usd_mwh=mc_avg, binding=binding,
                curtailment_possible=bool(new["solar"] > 0 and x[gi("solar", 2)] < avail["solar"][2] * (exist["solar"] + new["solar"]) - 1e-6))
