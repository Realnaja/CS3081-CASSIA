"""Run S1-S5 for B1, B2, B3 and CASSIA over several seeds and print the Report 3 measures.
Usage: python evaluate.py [n_seeds]   (default 10): runs everything, writes results.csv and results.md.
       python evaluate.py --render    : rebuilds results.md from results.csv without re-running."""
import os, sys, csv, statistics as st
import controller as c
from mdtable import table

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")   # output folder
os.makedirs(OUT, exist_ok=True)

SCEN = ["S1", "S2", "S3", "S4", "S5"]
KEYS = ["cost", "grid_kWh", "city_L", "short_L", "md_L", "unmet_heat", "pue", "wue_total", "wue_city",
        "solar_util", "deadline_misses", "throttled_critical", "thermal_violations"]
EXTRA = ["astar_nodes", "ucs_nodes", "astar_time", "ucs_time", "max_astar_gap", "max_csp_gap", "csp_fallbacks"]

def run_all(n):
    rows = []
    for s in SCEN:
        for seed in range(1, n + 1):
            for m in ("b1", "b2", "b3", "cassia"):
                r = c.run_b1(s, seed) if m == "b1" else c.run_day(s, m, seed, verify=(m == "cassia"))
                rows.append(dict(scenario=s, seed=seed, method=m, **{k: r[k] for k in KEYS}, **{k: r.get(k, 0) for k in EXTRA}))
    with open(os.path.join(OUT, "results.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    return rows

def load():
    with open(os.path.join(OUT, "results.csv")) as f:
        return [{k: (v if k in ("scenario", "method") else float(v)) for k, v in r.items()} for r in csv.DictReader(f)]

def render(rows):
    n = len({r["seed"] for r in rows})
    mean = lambda s, m, k: st.mean(r[k] for r in rows if r["scenario"] == s and r["method"] == m)
    t1 = []
    for s in SCEN:
        b = {m: mean(s, m, "cost") for m in ("b1", "b2", "b3", "cassia")}
        t1.append([s] + [f"{b[m]:.0f}" for m in ("b1", "b2", "b3", "cassia")]
                  + [f"{100*(1-b['cassia']/b[m]):.1f}%" for m in ("b1", "b2", "b3")])
    t2 = []
    for s in SCEN:
        f = lambda k, d=0: f"{mean(s,'cassia',k):.{d}f} / {mean(s,'b1',k):.{d}f}"
        t2.append([s, f("grid_kWh"), f("city_L"), f("short_L"), f("md_L"), f("pue", 2), f("wue_city", 2),
                   f("solar_util", 2), f("unmet_heat"), f("deadline_misses", 1), f("throttled_critical", 1), f("thermal_violations", 1)])
    ca = [r for r in rows if r["method"] == "cassia"]
    out = [f"# CASSIA results (mean over {n} seeds)", "", "## Weighted cost (SAR/day)", "",
           table(["Scenario", "B1", "B2", "B3", "CASSIA", "CASSIA vs B1", "CASSIA vs B2", "CASSIA vs B3"], t1), "",
           "## Resource and safety measures (CASSIA / B1)", "",
           table(["Scenario", "Grid kWh", "City water L", "Shortfall L", "MD water L", "PUE", "WUE city", "Solar util",
                  "Unmet heat kWh", "Misses", "Throttled", "Thermal"], t2), "", "## Planner checks", "",
           f"- Max A* cost gap to exhaustive search over all {len(ca)*24} replans: {max(r['max_astar_gap'] for r in ca):.2e} SAR (target 0)",
           f"- A* nodes expanded vs uniform-cost search (same instances): {sum(r['astar_nodes'] for r in ca):.0f} vs {sum(r['ucs_nodes'] for r in ca):.0f} "
           f"({100*(1-sum(r['astar_nodes'] for r in ca)/sum(r['ucs_nodes'] for r in ca)):.1f}% fewer)",
           f"- A* runtime vs uniform-cost search: {sum(r['astar_time'] for r in ca):.2f} s vs {sum(r['ucs_time'] for r in ca):.2f} s",
           f"- Largest proven CSP gap over all replans: {100*max(r['max_csp_gap'] for r in ca):.1f}%",
           f"- CSP fallbacks (no schedule found): {sum(r['csp_fallbacks'] for r in ca):.0f}"]
    text = "\n".join(out); open(os.path.join(OUT, "results.md"), "w").write(text + "\n"); print(text)

if __name__ == "__main__":
    if "--render" in sys.argv: render(load())
    else: render(run_all(int(sys.argv[1]) if len(sys.argv) > 1 else 10))
