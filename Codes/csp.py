"""CSP: choose a start hour for every job. Hard constraints: deadline windows, dynamic capacity,
critical jobs start on arrival (never throttled), temperature limit (checked: no unmet cooling).
Solar split is solved exactly inside the cost (solar used = min(forecast, demand), no battery).
Method: backtracking + forward checking + branch-and-bound with an admissible bound."""
from config import CFG, scenario_value
import cooling

def hour_cost(t, dyn_kW, mode, fc, scen):
    """Weighted cost (SAR) of hour t at a dynamic load: grid electricity after solar + city water."""
    P = CFG["P_idle"] + dyn_kW
    r = cooling.operate(mode, P, fc.T_db[t], fc.T_wb[t])
    grid = max(0.0, P + r["kw_e"] - fc.pv[t])
    return (CFG["w_E"] * CFG["p_elec"] * grid
            + scenario_value(CFG["w_W"], scen) * CFG["p_water"] * r["water_L"]), r["unmet"]

def solve(jobs, modes, fc, scen, t0=0, fixed_starts=None, node_limit=20_000):
    """modes[i] is the mode for hour t0+i. fixed_starts: {job id: start} for jobs already running/committed.
    Returns dict(starts, cost, nodes, optimal, lower_bound, gap) or None if infeasible. 'gap' is a proven
    upper limit on how far the cost can be from optimal (0 when the search finished)."""
    fixed_starts = dict(fixed_starts or {})
    cap, kw = CFG["dyn_cap_kW"], CFG["job_kw"]
    mode_at = lambda t: modes[t - t0]
    cost_tab = {}                                               # (t, load level) -> cost
    def c(t, L):
        k = (t, L)
        if k not in cost_tab: cost_tab[k] = hour_cost(t, L, mode_at(t), fc, scen)[0]
        return cost_tab[k]
    load = [0.0] * 24
    def domain(j):
        if j.id in fixed_starts: return [fixed_starts[j.id]]
        if j.critical: return [j.arrive] if j.arrive >= t0 else []
        return list(range(max(j.arrive, t0), j.latest_start + 1))
    # place fixed/critical jobs first
    flex = []
    for j in jobs:
        d = domain(j)
        if j.critical or j.id in fixed_starts:
            if not d: return None
            for h in range(d[0], d[0] + j.dur): load[h] += j.kw
        else: flex.append((j, d))
    if max(load) > cap or any(not d for _, d in flex): return None
    flex.sort(key=lambda x: (len(x[1]), -x[0].dur))
    # per-hour cheapest possible marginal cost over any load level (valid even though cost is not convex)
    m_h = [min(c(t, L + kw) - c(t, L) for L in range(0, int(cap - kw) + 1, int(kw))) if t >= t0 else 0.0
           for t in range(24)]
    win = lambda j, s: sum(m_h[h] for h in range(s, s + j.dur))
    lb_job = [min(win(j, s) for s in d) for j, d in flex]
    suffix = [sum(lb_job[i:]) for i in range(len(flex) + 1)]
    def dp_bound(units):
        """Relaxation: spread `units` job-hours over the hours at their true incremental costs, ignoring
        job windows and contiguity. Separable allocation solved exactly by DP, so it never overestimates."""
        if units == 0: return 0.0
        INF = float("inf"); dp = [0.0] + [INF] * units
        for t in range(t0, 24):
            room = int((cap - load[t]) // kw); base = c(t, load[t])
            inc = [c(t, load[t] + k * kw) - base for k in range(room + 1)]
            nd = [INF] * (units + 1)
            for n in range(units + 1):
                if dp[n] == INF: continue
                for k in range(min(room, units - n) + 1):
                    v = dp[n] + inc[k]
                    if v < nd[n + k]: nd[n + k] = v
            dp = nd
        return dp[units]
    units_suffix = [sum(j.dur for j, _ in flex[i:]) for i in range(len(flex) + 1)]
    cur = sum(c(t, load[t]) for t in range(t0, 24))
    root_lb = cur + max(suffix[0], dp_bound(units_suffix[0]))      # proven lower bound on the optimum
    best = dict(cost=float("inf"), starts=None); nodes = [0]; chosen = {}
    def dfs(i, cur):
        if nodes[0] >= node_limit: return
        nodes[0] += 1
        if cur + suffix[i] >= best["cost"] - 1e-12: return
        if best["starts"] is not None and cur + dp_bound(units_suffix[i]) >= best["cost"] - 1e-12: return
        if i == len(flex):
            best.update(cost=cur, starts=dict(chosen)); return
        j, d = flex[i]; opts = []
        for s in d:                                              # forward check capacity, order by marginal cost
            if all(load[h] + j.kw <= cap for h in range(s, s + j.dur)):
                inc = sum(c(h, load[h] + j.kw) - c(h, load[h]) for h in range(s, s + j.dur))
                opts.append((inc, s))
        for inc, s in sorted(opts):
            for h in range(s, s + j.dur): load[h] += j.kw
            chosen[j.id] = s
            dfs(i + 1, cur + inc)
            for h in range(s, s + j.dur): load[h] -= j.kw
            del chosen[j.id]
    dfs(0, cur)
    if best["starts"] is None: return None
    starts = dict(fixed_starts)
    for j in jobs:
        if j.critical and j.id not in starts: starts[j.id] = j.arrive
    starts.update(best["starts"])
    ok = nodes[0] < node_limit
    return dict(starts=starts, cost=best["cost"], nodes=nodes[0], optimal=ok,
                lower_bound=best["cost"] if ok else root_lb,
                gap=0.0 if ok else (best["cost"] - root_lb) / best["cost"])
