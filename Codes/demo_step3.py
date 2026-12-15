"""Single-shot CASSIA pipeline runs at hour 0 for one day (rules -> CSP -> A*), compared with the naive policy.
Plans on the forecast, executes on the actual weather. No hourly replanning yet."""
import sys
from config import CFG
import cooling, heat, rules, csp, astar, simulator as sim
from data import scenario_day, forecast
from workload import make_jobs, it_load_profile
import demo_step2

def cassia_day(scen, seed=1, verbose=False):
    act, jobs = scenario_day(scen), make_jobs(scen, seed); fc = forecast(act, seed)
    P_est = it_load_profile(jobs, {j.id: j.arrive for j in jobs})            # rule-base load estimate
    modes, why = rules.plan_modes(P_est, fc.T_db, fc.T_wb, scen, sim.initial_state(scen).tank_L)
    sol = csp.solve(jobs, modes, fc, scen)
    P = it_load_profile(jobs, sol["starts"])
    q = [heat.recoverable_q(p) for p in P]
    D = [cooling.operate(m, p, fc.T_db[t], fc.T_wb[t])["water_L"] for t, (m, p) in enumerate(zip(modes, P))]
    s = sim.initial_state(scen); plan = astar.solve(q, D, s.tes_level, scen)
    tot = {}
    for t in range(24):
        l, m, d = plan["actions"][t]
        s, r = sim.step(s, P[t], act.T_db[t], act.T_wb[t], act.pv[t], modes[t], sim.Alloc(l, m, d), scen)
        for k, v in r.items():
            if k != "mode": tot[k] = tot.get(k, 0) + v
        if verbose: print(f"{t:02d} P={P[t]:5.0f} {modes[t]:7s} loop={l:3.0f} md={m:3.0f} tes={s.tes_level:2d}")
    pue = 1 + tot["cool_kWh"] / tot["it_kWh"]
    print(f"{f'CASSIA {scen}':<23}: PUE {pue:.2f} | grid {tot['grid_kWh']:.0f} kWh | solar used {tot['solar_kWh']:.0f} | "
          f"city water {tot['city_L']:.0f} L | shortfall {tot['short_L']:.0f} L | unmet heat {tot['unmet_heat']:.0f} kWh | "
          f"cost {tot['cost']:.0f} SAR | CSP {sol['nodes']} nodes, gap <= {sol['gap']*100:.1f}% | A* expanded {plan['expanded']}")
    return tot

if __name__ == "__main__":
    print(__doc__.replace("\n", " ") + "\n")
    for sc in (sys.argv[1:] or ["S1", "S2", "S3", "S4", "S5"]):
        base = demo_step2.run(sc);
        cassia_day(sc)
        print()
