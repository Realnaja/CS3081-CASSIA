"""Water model: tank, city supply limit, MD output."""
from config import CFG, scenario_value

def md_output(md_kW):
    """MD heat input (kW_th) -> litres this hour and its electricity (kWh_e)."""
    L = md_kW / CFG["STEC"]
    return L, L * CFG["e_MD"]

def initial_tank(scen):
    return float(scenario_value(CFG["tank_init_L"], scen))

def step(tank_L, demand_L, md_L, scen):
    """One hour. MD water goes into the tank (excess above capacity is lost); demand is served
    from the tank down to the reserve, then from the city up to its hourly limit, then from the
    reserve; anything left is a shortfall."""
    tank = min(CFG["tank_L"], tank_L + md_L)
    use = min(demand_L, max(0.0, tank - CFG["tank_min_L"])); tank -= use; need = demand_L - use
    city = min(need, float(scenario_value(CFG["city_max_Lph"], scen))); need -= city
    res = min(need, tank); tank -= res; need -= res
    return dict(tank_L=tank, city_L=city, short_L=need, from_tank_L=use + res)
