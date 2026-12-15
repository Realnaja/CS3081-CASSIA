"""Builds the main results table of the report (LaTeX) from results/results.csv and results/difficult_case.csv.
Usage: python make_tables.py  -> results/table_main.tex"""
import os, csv, statistics as st
HERE = os.path.dirname(os.path.abspath(__file__)); RES = os.path.join(HERE, "results")
rd = lambda n: list(csv.DictReader(open(os.path.join(RES, n))))
R, D = rd("results.csv"), rd("difficult_case.csv")
def mean(rows, scen, meth, key):
    return st.mean(float(r[key]) for r in rows if r["scenario"] == scen and r["method"] == meth)
def block(rows, scen):
    out = {}
    for m in ("b1", "b2", "cassia"):
        f = lambda k: mean(rows, scen, m, k)
        out[m] = [f"{f('cost'):,.0f}", f"{f('grid_kWh'):,.0f}", f"{f('city_L'):,.0f}", f"{f('unmet_heat'):,.0f}", f"{f('pue'):.2f}",
                  f"{f('deadline_misses') + f('throttled_critical') + f('thermal_violations'):.0f}"]
    return out
a, b = block(R, "S1"), block(D, "S5")
labels = ["Weighted cost (SAR/day)", "Grid energy (kWh)", "City water (L)", "Unmet heating (kWh)", "PUE",
          "Misses + throttling + thermal"]
lines = [r"\begin{table*}[t]", r"\centering\small\setlength{\tabcolsep}{5pt}", r"\begin{tabular}{lrrrrrr}", r"\toprule",
         r" & \multicolumn{3}{c}{Normal case (S1)} & \multicolumn{3}{c}{Difficult case (S5, wrong forecasts)} \\",
         r"\cmidrule(lr){2-4}\cmidrule(lr){5-7}", r"Measure & B1 & B2 & CASSIA & B1 & B2 & CASSIA \\", r"\midrule"]
for i, lab in enumerate(labels):
    cells = []
    for blk in (a, b):                      # bold the lowest (best) value in each block of three
        vals = [blk[m][i] for m in ("b1", "b2", "cassia")]; nums = [float(v.replace(",", "")) for v in vals]
        cells += [r"\textbf{" + v + "}" if n == min(nums) and len(set(nums)) > 1 else v for v, n in zip(vals, nums)]
    lines.append(lab + " & " + " & ".join(cells) + r" \\")
lines += [r"\bottomrule", r"\end{tabular}",
          r"\caption{CASSIA against the two baselines. Means over 10 seeds (same jobs and forecasts for every method). The difficult case plans S5 with solar forecasts off by up to $\pm$30\% and temperature forecasts off by up to $\pm$3\,\textdegree C. Cost uses $w_W=3$. Source: \texttt{results/results.csv}, \texttt{results/difficult\_case.csv}.}",
          r"\label{tab:res}", r"\end{table*}"]
open(os.path.join(RES, "table_main.tex"), "w").write("\n".join(lines) + "\n"); print("\n".join(lines))
