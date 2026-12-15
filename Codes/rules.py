"""Rule base: picks the cooling mode and the water source. Every output carries the rule that fired."""
from config import CFG, scenario_value
import cooling

def mode_cost(mode, scen):
    """Weighted SAR per kWh of heat removed: electricity + city-water cost of the mode."""
    c = CFG
    return (c["w_E"] * c["p_elec"] / c["COP"][mode]
            + scenario_value(c["w_W"], scen) * c["p_water"] * c["water_L_per_kWh"][mode])

def effective_cost(mode, P, Tdb, Twb, scen, entering):
    """Weighted SAR per kWh of heat removed when `mode` runs as primary and the chiller trims the rest.
    Entering a mode (not the current one) is judged at ambient + 1.5 degC (hysteresis)."""
    if mode == "chiller": return mode_cost("chiller", scen)
    T = cooling.ambient(mode, Tdb, Twb) + (CFG["hyst"] if entering else 0.0)
    f = cooling.capacity(mode, P, T) / P
    return f * mode_cost(mode, scen) + (1 - f) * mode_cost("chiller", scen)

def choose_mode(P, Tdb, Twb, scen, prev=None, dwell=99, water_ok=True):
    """One hour. Returns (mode, rule). R1 dwell hold, R2 water guard, R3 hysteresis entry, R4 cheapest effective cost."""
    if prev and dwell < CFG["min_dwell_h"] and (prev != "evap" or water_ok):
        return prev, "R1 hold: minimum dwell not reached"
    costs = {m: effective_cost(m, P, Tdb, Twb, scen, prev != m) for m in cooling.MODES
             if not (m == "evap" and not water_ok)}
    best = min(costs, key=lambda m: (round(costs[m], 9), m != "chiller"))   # ties go to the chiller
    note = "" if water_ok else " (R2 water guard removed evap)"
    return best, f"R4 cheapest effective cost {best} {costs[best]:.4f} SAR/kWh{note}"

def water_source(tank_L, need_L, scen):
    """Where this hour's water comes from (tank first, then city up to its hourly limit)."""
    spare = max(0.0, tank_L - CFG["tank_min_L"]); city = float(scenario_value(CFG["city_max_Lph"], scen))
    if need_L <= 0: return "none"
    if need_L <= spare: return "tank"
    if need_L <= spare + city: return "tank+city" if spare > 0 else "city"
    return "shortfall"

def plan_modes(P_est, T_db, T_wb, scen, tank_L, t0=0, prev=None, dwell=99):
    """Modes for hours t0..23 from a load estimate and forecasts; projects the tank so the water guard is real."""
    modes, rules, tank, city = [], [], tank_L, float(scenario_value(CFG["city_max_Lph"], scen))
    for t in range(t0, 24):
        P = P_est[t]
        need = cooling.operate("evap", P, T_db[t], T_wb[t])["water_L"]
        ok = (max(0.0, tank - CFG["tank_min_L"]) + city) >= need
        m, r = choose_mode(P, T_db[t], T_wb[t], scen, prev, dwell, ok)
        w = cooling.operate(m, P, T_db[t], T_wb[t])["water_L"]
        tank -= min(w, max(0.0, tank - CFG["tank_min_L"]))
        dwell = dwell + 1 if m == prev else 1
        prev = m; modes.append(m); rules.append(r)
    return modes, rules
