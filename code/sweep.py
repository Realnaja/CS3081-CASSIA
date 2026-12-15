"""Water-weight sweep: same w_W for every scenario, CASSIA vs B1. Writes sweep.csv and sweep.md.
'True-price cost' re-prices each outcome at w_W = 1 (excludes the small storage-loss term), so plans made under
different weights can be compared on one scale. Usage: python sweep.py [n_seeds]  (runs everything) | python sweep.py --render  (rebuild sweep.md from sweep.csv)"""
import os, sys, csv, statistics as st
from config import CFG
import controller as c
from mdtable import table

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")   # output folder
os.makedirs(OUT, exist_ok=True)

WEIGHTS = [0, 1, 2, 3, 4, 5, 6, 8, 10]
SCEN = ["S1", "S2", "S3", "S4", "S5"]

def true_cost(r):
    return (CFG["p_elec"] * r["grid_kWh"] + CFG["p_water"] * r["city_L"] + CFG["p_heat"] * r["unmet_heat"]
            + CFG["p_short"] * r["short_L"])

def run_all(n):
    rows = []
    for s in SCEN:
        for seed in range(1, n + 1):
            b = c.run_b1(s, seed)
            rows.append(dict(scenario=s, seed=seed, method="b1", w="", grid=b["grid_kWh"], city=b["city_L"],
                             short=b["short_L"], md=b["md_L"], pue=b["pue"], true_cost=true_cost(b)))
        for w in WEIGHTS:
            CFG["w_W"] = dict(default=float(w))
            for seed in range(1, n + 1):
                r = c.run_day(s, "cassia", seed)
                rows.append(dict(scenario=s, seed=seed, method="cassia", w=w, grid=r["grid_kWh"], city=r["city_L"],
                                 short=r["short_L"], md=r["md_L"], pue=r["pue"], true_cost=true_cost(r)))
    with open(os.path.join(OUT, "sweep.csv"), "w", newline="") as f:
        w_ = csv.DictWriter(f, fieldnames=list(rows[0])); w_.writeheader(); w_.writerows(rows)
    return rows

def load():
    with open(os.path.join(OUT, "sweep.csv")) as f:
        return [{k: (v if k in ("scenario", "method") else (float(v) if v != "" else None)) for k, v in r.items()}
                for r in csv.DictReader(f)]

def render(rows):
    n = len({r["seed"] for r in rows})
    m = lambda s, meth, w, k: st.mean(r[k] for r in rows if r["scenario"] == s and r["method"] == meth and r["w"] == w)
    out = [f"# Water-weight sweep (mean of {n} seeds)", ""]
    for s in SCEN:
        t = [["B1 (fixed policy)"] + [f"{m(s,'b1',None,k):.{d}f}" for k, d in (("grid",0),("city",0),("short",0),("md",0),("pue",2),("true_cost",0))]]
        for w in WEIGHTS:
            t.append([f"CASSIA w_W={w}"] + [f"{m(s,'cassia',float(w),k):.{d}f}" for k, d in (("grid",0),("city",0),("short",0),("md",0),("pue",2),("true_cost",0))])
        out += [f"## {s}", "", table(["Run", "Grid kWh", "City water L", "Shortfall L", "MD L", "PUE", "True-price cost SAR"], t), ""]
    text = "\n".join(out); open(os.path.join(OUT, "sweep.md"), "w").write(text); print(text)

if __name__ == "__main__":
    if "--render" in sys.argv: render(load())
    else: render(run_all(int(sys.argv[1]) if len(sys.argv) > 1 else 5))
