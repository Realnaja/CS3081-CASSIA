"""Hourly replanning loop (rules -> CSP -> A*) executed on the actual weather."""
import random, time
from config import CFG
import cooling, heat, rules, csp, astar, simulator as sim
from data import scenario_day, DayData
from workload import make_jobs, it_load_profile

def forecast_from(act, t, seed):
    """Forecast made at hour t: hour t is observed exactly, later hours carry fresh independent errors."""
    r = random.Random(seed * 1009 + t); es, et = CFG["sol_err"], CFG["temp_err"]
    pv = list(act.pv); td = list(act.T_db); tw = list(act.T_wb)
    for h in range(t + 1, 24):
        pv[h] = max(0.0, act.pv[h] * (1 + r.uniform(-es, es)))
        td[h] = act.T_db[h] + r.uniform(-et, et)
        tw[h] = min(act.T_wb[h] + r.uniform(-et, et), td[h])
    return DayData(act.scenario, td, tw, pv)

def greedy_action(level, q, D, scen):
    """B2: best action for this hour only (no lookahead)."""
    from config import scenario_value
    w = scenario_value(CFG["w_W"], scen)
    acts = heat.feasible_actions(level, q)
    return min(acts, key=lambda a: (astar.hour_cost(0, level + a[2], a, D, w), a))

def _metrics(scen, jobs, started, hours, act):
    tot = {}
    for r in hours:
        for k, v in r.items():
            if k != "mode": tot[k] = tot.get(k, 0) + v
    tot["pue"] = 1 + tot["cool_kWh"] / tot["it_kWh"]
    tot["wue_total"] = tot["water_demand_L"] / tot["it_kWh"]; tot["wue_city"] = tot["city_L"] / tot["it_kWh"]
    tot["deadline_misses"] = sum(1 for j in jobs if not (j.arrive <= started[j.id] and started[j.id] + j.dur <= j.deadline))
    tot["throttled_critical"] = sum(1 for j in jobs if j.critical and started[j.id] != j.arrive)
    tot["thermal_violations"] = sum(1 for r in hours if r["cooling_unmet"] > 1e-9)
    tot["solar_util"] = tot["solar_kWh"] / max(1e-9, sum(act.pv))
    tot["modes"] = {m: sum(1 for r in hours if r["mode"] == m) for m in cooling.MODES}
    return tot

def run_day(scen, method="cassia", seed=1, node_limit=5000, verify=False):
    """method: 'cassia' (A*), 'b2' (greedy heat), 'b3' (A* with h=0)."""
    act, jobs = scenario_day(scen), make_jobs(scen, seed)
    s = sim.initial_state(scen); started, hours = {}, []
    prev, dwell = None, 99
    trace = []                                   # one row per hour: what the agent decided and why
    stats = dict(astar_nodes=0, ucs_nodes=0, astar_time=0.0, ucs_time=0.0, csp_time=0.0, csp_nodes=0,
                 max_astar_gap=0.0, max_csp_gap=0.0, csp_fallbacks=0)
    for t in range(24):
        # 1. forecast: hour t is exact, later hours are noisy
        fc = forecast_from(act, t, seed)
        est = {j.id: started.get(j.id, max(j.arrive, t)) for j in jobs}
        P_est = it_load_profile(jobs, est)
        # 2. rule base: cooling mode and water source for every remaining hour
        modes, why = rules.plan_modes(P_est, fc.T_db, fc.T_wb, scen, s.tank_L, t0=t, prev=prev, dwell=dwell)
        t1 = time.perf_counter()
        # 3. CSP: choose start hours of the flexible jobs
        sol = csp.solve(jobs, modes, fc, scen, t0=t, fixed_starts=started, node_limit=node_limit)
        stats["csp_time"] += time.perf_counter() - t1
        if sol is None:                                         # fallback: earliest start
            stats["csp_fallbacks"] += 1; plan_starts = {j.id: started.get(j.id, max(j.arrive, t)) for j in jobs}
        else:
            plan_starts = sol["starts"]; stats["csp_nodes"] += sol["nodes"]; stats["max_csp_gap"] = max(stats["max_csp_gap"], sol["gap"])
        for j in jobs:
            if j.id not in started and plan_starts[j.id] == t: started[j.id] = t
        # 4. turn the job plan into recoverable heat (q) and water demand (D) per hour
        P_plan = it_load_profile(jobs, {**plan_starts, **started})
        q = [heat.recoverable_q(p) for p in P_plan[t:]]
        D = [cooling.operate(modes[h - t], P_plan[h], fc.T_db[h], fc.T_wb[h])["water_L"] for h in range(t, 24)]
        t1 = time.perf_counter()
        # 5. heat plan: A* (CASSIA), A* with h=0 (B3) or greedy (B2); only the first hour is used
        if method == "cassia":
            pl = astar.solve(q, D, s.tes_level, scen); a = pl["actions"][0]; stats["astar_nodes"] += pl["expanded"]
        elif method == "b3":
            pl = astar.solve(q, D, s.tes_level, scen, use_h=False); a = pl["actions"][0]; stats["ucs_nodes"] += pl["expanded"]
        elif method == "b2":
            a = greedy_action(s.tes_level, q[0], D[0], scen)
        stats["astar_time" if method != "b3" else "ucs_time"] += time.perf_counter() - t1
        if verify and method == "cassia":
            opt, _ = astar.exhaustive(q, D, s.tes_level, scen)
            stats["max_astar_gap"] = max(stats["max_astar_gap"], abs(pl["cost"] - opt))
            t1 = time.perf_counter(); u = astar.solve(q, D, s.tes_level, scen, use_h=False)
            stats["ucs_time"] += time.perf_counter() - t1; stats["ucs_nodes"] += u["expanded"]
        # 6. apply hour t on the ACTUAL weather, then replan next hour
        P_t = P_plan[t]
        s, r = sim.step(s, P_t, act.T_db[t], act.T_wb[t], act.pv[t], modes[0], sim.Alloc(*a), scen)
        hours.append(r); dwell = dwell + 1 if modes[0] == prev else 1; prev = modes[0]
        trace.append(dict(hour=t, it_kW=P_t, mode=modes[0], rule=why[0], loop_kW=a[0], md_kW=a[1], tes_level=s.tes_level,
                          grid_kWh=r['grid_kWh'], city_L=r['city_L']))
    out = _metrics(scen, jobs, started, hours, act); out.update(stats); out["method"] = method; out["trace"] = trace
    return out

def run_b1(scen, seed=1):
    """B1 fixed policy: critical first at arrival, other jobs earliest feasible slot; cooling by fixed
    thresholds (free, else evap, else chiller; no hysteresis, no water guard); solar first; city/tank water; no heat routing."""
    act, jobs = scenario_day(scen), make_jobs(scen, seed); cap = CFG["dyn_cap_kW"]; load = [0.0] * 48; started = {}
    for j in jobs:
        if j.critical:
            started[j.id] = j.arrive
            for h in range(j.arrive, j.arrive + j.dur): load[h] += j.kw
    for j in sorted((x for x in jobs if not x.critical), key=lambda x: (x.arrive, x.deadline)):
        for st in range(j.arrive, j.latest_start + 1):
            if all(load[h] + j.kw <= cap for h in range(st, st + j.dur)):
                started[j.id] = st
                for h in range(st, st + j.dur): load[h] += j.kw
                break
        else: started[j.id] = j.arrive
    P = it_load_profile(jobs, started); s = sim.initial_state(scen); hours = []
    for t in range(24):   # fixed thresholds: free if it can carry the load, else evap, else chiller
        mode = next((m for m in ("free", "evap") if cooling.full_ok(m, P[t], cooling.ambient(m, act.T_db[t], act.T_wb[t]))), "chiller")
        s, r = sim.step(s, P[t], act.T_db[t], act.T_wb[t], act.pv[t], mode, sim.Alloc(), scen); hours.append(r)
    out = _metrics(scen, jobs, started, hours, act); out["method"] = "b1"; return out
