"""Heat recovery and thermal storage: quantised recoverable heat, TES levels, allocation actions."""
import math
from config import CFG

N_LEVELS = CFG["TES_kWh"] // CFG["TES_step"]          # 12 -> levels 0..12 (13 states)

def recoverable(P):
    """Q_rec = 0.70 x max(0, P - idle), capped at 350 kW_th (continuous)."""
    return min(CFG["Q_rec_max"], CFG["f_rec"] * max(0.0, P - CFG["P_idle"]))

def recoverable_q(P):
    """Quantised down to TES steps so A* has discrete amounts."""
    s = CFG["TES_step"]; return math.floor(recoverable(P) / s + 1e-9) * s

def apply(level, q_rec_q, loop_kW, md_kW, delta):
    """Heat balance for one hour. delta = TES steps stored (+) or released (-).
    Needs loop + md + 50*delta <= q_rec_q; remainder is dumped. Returns None if infeasible."""
    new = level + delta
    if not (0 <= new <= N_LEVELS): return None
    dumped = q_rec_q - loop_kW - md_kW - CFG["TES_step"] * delta
    if dumped < -1e-9: return None
    unmet = max(0.0, CFG["loop_demand_kW"] - loop_kW)
    return dict(level=new, dumped=dumped, unmet_heat=unmet)

def feasible_actions(level, q_rec_q):
    """All (loop_kW, md_kW, delta) allowed this hour."""
    out = []
    for loop in CFG["loop_kW"]:
        for md in CFG["MD_levels_kW"]:
            for d in range(-level, N_LEVELS - level + 1):
                if apply(level, q_rec_q, loop, md, d) is not None: out.append((loop, md, d))
    return out
