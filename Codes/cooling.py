"""Cooling model: temperatures, mode thresholds and capacity, power and water per mode."""
from config import CFG

MODES = ("free", "evap", "chiller")
_ETA = {"free": "eta_dry", "evap": "eta_evap"}

def t_in(P):
    """Server inlet: T_sup + 3 degC x u, u = (P - idle)/(peak - idle)."""
    u = max(0.0, min(1.0, (P - CFG["P_idle"]) / (CFG["P_peak"] - CFG["P_idle"])))
    return CFG["T_sup"] + CFG["dT_rec_max"] * u

def t_ret(P):
    """Return air: T_in + 12 K x P/peak."""
    return t_in(P) + CFG["dT_srv_peak"] * P / CFG["P_peak"]

def limit(mode, P):
    """Full-capacity threshold (degC): dry-bulb for free, wet-bulb for evap."""
    R, eta = t_ret(P), CFG[_ETA[mode]]
    return R - (R - CFG["T_sup"]) / eta

def capacity(mode, P, T):
    """Max heat (kW_th) the mode can remove at ambient T (dry-bulb for free, wet-bulb for evap)."""
    if mode == "chiller":
        return CFG["Q_chill_max"]
    R = t_ret(P)
    return P * max(0.0, min(1.0, CFG[_ETA[mode]] * (R - T) / (R - CFG["T_sup"])))

def full_ok(mode, P, T, margin=0.0):
    """True if the mode alone can carry the load; margin (degC) tightens the threshold (hysteresis)."""
    return mode == "chiller" or T <= limit(mode, P) - margin

def ambient(mode, Tdb, Twb):
    return Tdb if mode == "free" else Twb

def operate(mode, P, Tdb, Twb):
    """Run one hour in `mode`; the chiller trims whatever the primary mode cannot remove."""
    if mode == "chiller":
        q_prim, q_ch = 0.0, min(P, CFG["Q_chill_max"])
    else:
        q_prim = min(P, capacity(mode, P, ambient(mode, Tdb, Twb)))
        q_ch = min(P - q_prim, CFG["Q_chill_max"])
    kw = (q_prim / CFG["COP"][mode] if q_prim else 0.0) + q_ch / CFG["COP"]["chiller"]
    return dict(q_primary=q_prim, q_chiller=q_ch, kw_e=kw,
                water_L=q_prim * CFG["water_L_per_kWh"][mode],
                unmet=max(0.0, P - q_prim - q_ch))
