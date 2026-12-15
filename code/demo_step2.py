"""Naive end-to-end day: jobs start on arrival, evap when it can carry the load or else chiller,
heating loop served from recovered heat, no MD/storage. Not the CASSIA agent; a sanity check."""
import sys
from config import CFG
import cooling, heat, simulator as sim
from data import scenario_day
from workload import make_jobs, it_load_profile

LABELS = {
    "S1": "(Spring normal)",
    "S2": "(Cloudy/low solar)",
    "S3": "(Water scarcity)",
    "S4": "(Peak summer)",
    "S5": "(Summer & Scarcity)",
}

def run(scen, seed=1, verbose=False):
    day, jobs = scenario_day(scen), make_jobs(scen, seed)
    P = it_load_profile(jobs, {j.id: j.arrive for j in jobs})
    s, tot = sim.initial_state(scen), {}
    for t in range(24):
        mode = "evap" if cooling.full_ok("evap", P[t], day.T_wb[t]) else "chiller"
        q = heat.recoverable_q(P[t]); loop = min(CFG["loop_demand_kW"], q)
        s, r = sim.step(s, P[t], day.T_db[t], day.T_wb[t], day.pv[t], mode, sim.Alloc(loop_kW=loop), scen)
        for k, v in r.items():
            if k != "mode": tot[k] = tot.get(k, 0) + v
        if verbose: print(f"{t:02d} P={P[t]:6.0f} {mode:7s} cool={r['cool_kWh']:6.1f} grid={r['grid_kWh']:6.1f} city={r['city_L']:6.0f}")
    pue = 1 + tot["cool_kWh"] / tot["it_kWh"]
    tag = f"{scen} {LABELS.get(scen, '')}"
    print(f"{tag:<23}: IT {tot['it_kWh']:.0f} kWh | cooling {tot['cool_kWh']:.0f} | PUE {pue:.2f} | "
          f"grid {tot['grid_kWh']:.0f} | solar used {tot['solar_kWh']:.0f} | "
          f"WUE total {tot['water_demand_L']/tot['it_kWh']:.2f} city {tot['city_L']/tot['it_kWh']:.2f} L/kWh | "
          f"shortfall {tot['short_L']:4.0f} L | cost {tot['cost']:.0f} SAR | unmet cooling {tot['cooling_unmet']:.0f}")
    return tot

if __name__ == "__main__":
    print(__doc__.replace("\n", " ") + "\n")
    for sc in (sys.argv[1:] or ["S1", "S2", "S3", "S4", "S5"]): run(sc)
