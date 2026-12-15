"""Step 11: forecast-error sensitivity. Varies solar and temperature forecast error (planners only; the simulator always
uses actual weather) on all five scenarios and compares CASSIA with B1 and B2. B1 ignores forecasts, so it is the fixed reference.
Usage: python uncertainty.py [n_seeds] (runs everything) | python uncertainty.py --render (rebuild uncertainty.md from csv)"""
import os, sys, csv, statistics as st
from config import CFG
import controller as c
from mdtable import table

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")   # output folder
os.makedirs(OUT, exist_ok=True)

SCEN = ["S1", "S2", "S3", "S4", "S5"]
CASES = [("solar", 0.0, 1.0), ("solar", 0.10, 1.0), ("solar", 0.20, 1.0), ("solar", 0.30, 1.0),
         ("temp", 0.10, 0.0), ("temp", 0.10, 2.0), ("temp", 0.10, 3.0)]   # (varied, sol_err, temp_err); base case = (0.10, 1.0)

def run_all(n):
    rows = []; b1 = {}
    for s in SCEN:
        for seed in range(1, n + 1):
            b1[s, seed] = c.run_b1(s, seed)["cost"]
    for s in SCEN:
        for var, es, et in CASES:
            CFG["sol_err"], CFG["temp_err"] = es, et
            for seed in range(1, n + 1):
                a = c.run_day(s, "cassia", seed); b = c.run_day(s, "b2", seed)
                rows.append(dict(scenario=s, varied=var, sol_err=es, temp_err=et, seed=seed,
                                 b1=b1[s, seed], b2=b["cost"], cassia=a["cost"]))
    with open(os.path.join(OUT, "uncertainty.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    return rows

def load():
    with open(os.path.join(OUT, "uncertainty.csv")) as f:
        return [{k: (v if k in ("scenario", "varied") else float(v)) for k, v in r.items()} for r in csv.DictReader(f)]

def render(rows):
    n = len({r["seed"] for r in rows}); out = [f"# Forecast-error sensitivity (mean of {n} seeds, cost in SAR/day)", ""]
    for s in SCEN:
        t = []
        for var, es, et in CASES:
            g = [r for r in rows if r["scenario"] == s and r["sol_err"] == es and r["temp_err"] == et]
            m = lambda k: st.mean(r[k] for r in g)
            t.append([f"{es*100:.0f}%", f"{et:.0f}", f"{m('b1'):.0f}", f"{m('b2'):.0f}", f"{m('cassia'):.0f}",
                      f"{(1-m('cassia')/m('b1'))*100:.1f}%", f"{(1-m('cassia')/m('b2'))*100:.1f}%"])
        out += [f"## {s}", "", table(["Solar error", "Temp error C", "B1", "B2", "CASSIA", "Saving vs B1", "Saving vs B2"], t), ""]
    text = "\n".join(out); open(os.path.join(OUT, "uncertainty.md"), "w").write(text); print(text)

if __name__ == "__main__":
    if "--render" in sys.argv: render(load())
    else: render(run_all(int(sys.argv[1]) if len(sys.argv) > 1 else 5))
