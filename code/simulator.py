"""One-hour simulator: applies decisions to the models and returns metrics and the next state."""
from dataclasses import dataclass, replace
from config import CFG, stage_cost
import cooling, water, heat

@dataclass(frozen=True)
class State:
    hour: int
    tank_L: float
    tes_level: int
    mode: str

@dataclass(frozen=True)
class Alloc:
    loop_kW: float = 0.0
    md_kW: float = 0.0
    delta: int = 0

def initial_state(scen, mode="chiller"):
    return State(0, water.initial_tank(scen), CFG["TES_init"] // CFG["TES_step"], mode)

def step(state, P_it, Tdb, Twb, pv_kw, mode, alloc, scen):
    cool = cooling.operate(mode, P_it, Tdb, Twb)          # cooling power and water
    q_q = heat.recoverable_q(P_it)
    h = heat.apply(state.tes_level, q_q, alloc.loop_kW, alloc.md_kW, alloc.delta)
    if h is None: raise ValueError(f"infeasible heat action {alloc} at level {state.tes_level}, Q={q_q}")
    md_L, md_kWh = water.md_output(alloc.md_kW)           # water and electricity from MD
    w = water.step(state.tank_L, cool["water_L"], md_L, scen)
    demand = P_it + cool["kw_e"] + md_kWh                 # kW over one hour = kWh
    solar = min(pv_kw, demand); grid = demand - solar     # solar first, no battery
    cost = stage_cost(scen, grid, w["city_L"], h["unmet_heat"], h["level"] * CFG["TES_step"], w["short_L"])
    res = dict(it_kWh=P_it, cool_kWh=cool["kw_e"], md_kWh=md_kWh, demand_kWh=demand, solar_kWh=solar,
               grid_kWh=grid, curtailed_kWh=pv_kw - solar, water_demand_L=cool["water_L"],
               city_L=w["city_L"], short_L=w["short_L"], md_L=md_L, unmet_heat=h["unmet_heat"],
               dumped_kWh=h["dumped"], q_rec=q_q, cooling_unmet=cool["unmet"], cost=cost, mode=mode)
    return State(state.hour + 1, w["tank_L"], h["level"], mode), res
