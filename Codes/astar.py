"""A* heat allocator. State (hour, TES level). Action (loop kW, MD kW, TES steps +/-).
g = cost so far; h = relaxation bound: pool all remaining recoverable heat plus stored heat and spend it
on the highest-value uses (loop first, then MD) as a fractional knapsack, ignoring timing and storage loss.
That relaxation can only be cheaper than any real plan, so h never overestimates (admissible)."""
import heapq, itertools
from config import CFG
import heat


def hour_cost(t, level_next, action, D_L, w_W):
    loop, md, delta = action
    L = md / CFG["STEC"]
    return (CFG["w_E"] * CFG["p_elec"] * L * CFG["e_MD"]
            + CFG["p_heat"] * max(0.0, CFG["loop_demand_kW"] - loop)
            + w_W * CFG["p_water"] * max(0.0, D_L - L)
            + CFG["p_heat"] * CFG["TES_loss_per_h"] * level_next * CFG["TES_step"])

def make_h(q, D, w_W, t0):
    """Returns h(t, level)."""
    n = len(q)
    v_loop = CFG["p_heat"]
    v_md = (w_W * CFG["p_water"] - CFG["w_E"] * CFG["p_elec"] * CFG["e_MD"]) / CFG["STEC"]   # per kWh_th
    base = [CFG["p_heat"] * CFG["loop_demand_kW"] + w_W * CFG["p_water"] * D[i] for i in range(n)]
    loopcap = [CFG["loop_demand_kW"]] * n
    mdcap = [min(max(CFG["MD_levels_kW"]), D[i] * CFG["STEC"]) for i in range(n)]
    def h(i, level):
        H = level * CFG["TES_step"] + sum(q[i:])
        v = 0.0
        for val, cap in sorted([(v_loop, sum(loopcap[i:])), (max(v_md, 0.0), sum(mdcap[i:]))], reverse=True):
            use = min(H, cap); v += use * val; H -= use
        return sum(base[i:]) - v
    return h

def solve(q, D, level0, scen, use_h=True):
    """q[i]: quantised recoverable heat (kW_th) for planning hour i; D[i]: forecast water demand (L).
    Returns dict(actions, cost, expanded)."""
    from config import scenario_value
    w_W = scenario_value(CFG["w_W"], scen); n = len(q)
    h = make_h(q, D, w_W, 0) if use_h else (lambda i, l: 0.0)   # h = 0 gives uniform-cost search (B3)
    tie = itertools.count(); start = (0, level0)
    best_g = {start: 0.0}; parent = {}; open_ = [(h(0, level0), next(tie), 0.0, start)]; expanded = 0
    while open_:
        f, _, g, s = heapq.heappop(open_)        # take the state with the lowest g + h
        if g > best_g.get(s, float("inf")) + 1e-12: continue
        i, lv = s; expanded += 1
        if i == n:                               # goal: all 24 hours planned
            plan = []
            while s in parent: s, a = parent[s][0], parent[s][1]; plan.append(a)
            return dict(actions=plan[::-1], cost=g, expanded=expanded)
        for a in heat.feasible_actions(lv, q[i]):   # expand every allowed heat action
            nxt = (i + 1, lv + a[2]); g2 = g + hour_cost(i, nxt[1], a, D[i], w_W)
            if g2 < best_g.get(nxt, float("inf")) - 1e-12:           # re-opens a state if a cheaper path appears
                best_g[nxt] = g2; parent[nxt] = (s, a)
                heapq.heappush(open_, (g2 + h(i + 1, nxt[1]), next(tie), g2, nxt))
    return None

def exhaustive(q, D, level0, scen):
    """Exact optimum by backward dynamic programming over all (hour, level), used to verify A*."""
    from config import scenario_value
    w_W = scenario_value(CFG["w_W"], scen); n = len(q); INF = float("inf")
    V = {(n, l): 0.0 for l in range(heat.N_LEVELS + 1)}
    for i in range(n - 1, -1, -1):
        for l in range(heat.N_LEVELS + 1):
            V[(i, l)] = min((hour_cost(i, l + a[2], a, D[i], w_W) + V[(i + 1, l + a[2])]
                             for a in heat.feasible_actions(l, q[i])), default=INF)
    return V[(0, level0)], V
