"""Difficult case: scenario S5 (hot day, low solar, scarce city water, high workload) planned on WRONG forecasts.
The planners see solar forecasts that are off by up to +-30% and temperatures off by up to +-3 degC, while the
simulator applies the actual weather. B1 does not use forecasts, so it is the fixed reference.
Usage: python difficult_case.py [n_seeds]   (default 10) -> results/difficult_case.csv and .md"""
import os, sys, csv, statistics as st
from config import CFG
import controller as c
from mdtable import table

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
os.makedirs(OUT, exist_ok=True)
SCEN, SOL_ERR, TEMP_ERR = "S5", 0.30, 3.0
KEYS = ["cost", "grid_kWh", "city_L", "short_L", "md_L", "unmet_heat", "pue", "deadline_misses",
        "throttled_critical", "thermal_violations"]

def run_case(scen=SCEN, sol_err=SOL_ERR, temp_err=TEMP_ERR, seed=1):
    """Runs B1, B2 and CASSIA once under the given forecast errors; restores the default errors afterwards."""
    old = CFG["sol_err"], CFG["temp_err"]
    CFG["sol_err"], CFG["temp_err"] = sol_err, temp_err
    try:
        return {"b1": c.run_b1(scen, seed), "b2": c.run_day(scen, "b2", seed), "cassia": c.run_day(scen, "cassia", seed)}
    finally:
        CFG["sol_err"], CFG["temp_err"] = old

def run_all(n):
    rows = []
    for seed in range(1, n + 1):
        for m, r in run_case(seed=seed).items():
            rows.append(dict(scenario=SCEN, seed=seed, method=m, **{k: r[k] for k in KEYS}))
    with open(os.path.join(OUT, "difficult_case.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    return rows

def render(rows):
    n = len({r["seed"] for r in rows})
    mean = lambda m, k: st.mean(r[k] for r in rows if r["method"] == m)
    body = [[lbl] + [f"{mean(m, k):.{d}f}" for m in ("b1", "b2", "cassia")]
            for lbl, k, d in [("Cost (SAR/day)", "cost", 0), ("Grid energy (kWh)", "grid_kWh", 0), ("City water (L)", "city_L", 0),
                              ("Water shortfall (L)", "short_L", 0), ("MD water (L)", "md_L", 0), ("Unmet heating (kWh)", "unmet_heat", 0),
                              ("PUE", "pue", 2), ("Deadline misses", "deadline_misses", 1),
                              ("Throttled critical jobs", "throttled_critical", 1), ("Thermal violations", "thermal_violations", 1)]]
    text = "\n".join([f"# Difficult case: {SCEN} with wrong forecasts (solar +-{SOL_ERR:.0%}, temperature +-{TEMP_ERR:.0f} C), mean of {n} seeds", "",
                      table(["Measure", "B1", "B2", "CASSIA"], body), ""])
    open(os.path.join(OUT, "difficult_case.md"), "w").write(text); print(text)

if __name__ == "__main__":
    render(run_all(int(sys.argv[1]) if len(sys.argv) > 1 else 10))
