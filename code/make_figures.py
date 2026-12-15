"""Builds the figures used in the report, slides and poster from results/*.csv (and one live S1 run for the hourly plot).
Usage: python make_figures.py   -> figures/*.png and figures/*.pdf"""
import os, csv, statistics as st
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import controller as c

HERE = os.path.dirname(os.path.abspath(__file__)); RES = os.path.join(HERE, "results"); FIG = os.path.join(HERE, "figures")
os.makedirs(FIG, exist_ok=True)
TEAL, NAVY, SAND, GREY, RED = "#0F766E", "#0B1F3A", "#E9B44C", "#9AA5B1", "#C2410C"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False})

def save(fig, name):
    for ext in ("png", "pdf"):
        fig.savefig(os.path.join(FIG, f"{name}.{ext}"), dpi=300, bbox_inches="tight")
    plt.close(fig)

def rows(name):
    with open(os.path.join(RES, name)) as f:
        return list(csv.DictReader(f))

def architecture():
    fig, ax = plt.subplots(figsize=(7.4, 3.5)); ax.set_xlim(-1, 101); ax.set_ylim(0, 46); ax.axis("off")
    def box(x, y, w, h, title, body, fc, tc="white"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2", fc=fc, ec="none"))
        ax.text(x + w / 2, y + h - 3, title, ha="center", va="top", color=tc, fontsize=8, fontweight="bold")
        ax.text(x + w / 2, y + h - 8, body, ha="center", va="top", color=tc, fontsize=7, linespacing=1.3)
    def arrow(x1, y1, x2, y2, rad=0.0, color=NAVY):
        ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=9, lw=1.2, color=color,
                                     connectionstyle=f"arc3,rad={rad}"))
    box(0, 17, 17, 26, "Inputs", "Jobs and\ndeadlines\n\nForecast\nweather, solar\n\nTank, TES,\nprices", "#E2E8F0", NAVY)
    box(22, 25, 19, 18, "1. Rule base", "cooling mode:\nfree / evap / chiller\nwater source:\ncity / tank / MD", TEAL)
    box(46, 25, 19, 18, "2. CSP schedule", "start hour of each\nflexible job\nhard: deadlines,\n500 kW ceiling", TEAL)
    box(70, 25, 19, 18, "3. A* heat plan", "state (hour, TES)\nheat to loop, MD\nor storage", TEAL)
    box(22, 2, 67, 15, "Simulator, run on the ACTUAL weather", "workload, solar, cooling, water (tank, MD), heat and TES models\nmetrics: cost, grid kWh, city water, deadlines, throttling, thermal", NAVY)
    box(93.5, 17, 6.5, 26, "", "", "#E2E8F0")
    ax.text(96.75, 30, "Next\nhour", ha="center", va="center", fontsize=8, fontweight="bold", color=NAVY, rotation=90)
    arrow(17.8, 34, 21.6, 34); arrow(41.4, 34, 45.6, 34); arrow(65.4, 34, 69.6, 34)
    arrow(55.5, 24.4, 55.5, 17.6); arrow(79.5, 24.4, 79.5, 17.6); arrow(31.5, 24.4, 31.5, 17.6)
    arrow(89.6, 8, 96.7, 16.4, rad=-0.2); arrow(96.7, 43.6, 8.5, 43.8, rad=0.0, color=GREY)
    ax.text(52, 45.3, "state update and new forecasts: replan every hour", ha="center", fontsize=7, color="#52606D")
    save(fig, "fig_architecture")

def results_fig():
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.2, 2.7), gridspec_kw={"width_ratios": [1.35, 1]})
    R = rows("results.csv"); D = rows("difficult_case.csv")
    labels = ["S1", "S2", "S3", "S4", "S5", "S5\nwrong\nforecast"]
    def m(rs, s, meth): return st.mean(float(r["cost"]) for r in rs if r["scenario"] == s and r["method"] == meth)
    data = {meth: [m(R, s, meth) for s in labels[:5]] + [m(D, "S5", meth)] for meth in ("b1", "b2", "cassia")}
    w = 0.26; xs = range(6)
    for i, (meth, col, lab) in enumerate([("b1", GREY, "B1 fixed policy"), ("b2", SAND, "B2 greedy heat"), ("cassia", TEAL, "CASSIA")]):
        a.bar([x + (i - 1) * w for x in xs], data[meth], w, color=col, label=lab)
    for x, (u, v) in enumerate(zip(data["b1"], data["cassia"])):
        a.text(x, u + 90, f"-{100*(1-v/u):.0f}%", ha="center", fontsize=7, color=TEAL, fontweight="bold")
    a.set_xticks(list(xs)); a.set_xticklabels(labels, fontsize=7.5); a.set_ylim(0, 7600); a.set_ylabel("Weighted cost (SAR/day)")
    a.legend(frameon=False, fontsize=7, loc="upper left", ncol=3, columnspacing=0.8, handlelength=1); a.set_title("(a) Cost per scenario (labels: CASSIA vs B1)", fontsize=8.5, loc="left")
    S = [r for r in rows("sweep.csv") if r["scenario"] == "S1"]
    ws = sorted({int(r["w"]) for r in S if r["method"] == "cassia"})
    grid = [st.mean(float(r["grid"]) for r in S if r["method"] == "cassia" and int(r["w"]) == x) for x in ws]
    city = [st.mean(float(r["city"]) for r in S if r["method"] == "cassia" and int(r["w"]) == x) / 1000 for x in ws]
    b.plot(ws, [g / 1000 for g in grid], "-o", color=NAVY, ms=3.5, label="grid energy (MWh)")
    b.set_xticks([0, 2, 4, 6, 8, 10]); b.set_xlabel("water weight $w_W$"); b.set_ylabel("grid energy (MWh/day)", color=NAVY)
    b2 = b.twinx(); b2.spines["right"].set_visible(True); b2.plot(ws, city, "-s", color=TEAL, ms=3.5); b2.set_ylabel("city water (m$^3$/day)", color=TEAL)
    b.axvline(3, color=RED, ls="--", lw=0.9); b.text(3.15, 17.0, "$w_W$=3\n(used)", color=RED, fontsize=7, va="bottom")
    b.set_title("(b) Trade-off in S1", fontsize=8.5, loc="left")
    fig.tight_layout(); save(fig, "fig_results")

def tradeoff():
    """Stand-alone version of panel (b): saving grid energy costs city water (scenario S1, water-weight sweep)."""
    S = [r for r in rows("sweep.csv") if r["scenario"] == "S1" and r["method"] == "cassia"]
    ws = sorted({int(r["w"]) for r in S})
    grid = [st.mean(float(r["grid"]) for r in S if int(r["w"]) == x) / 1000 for x in ws]
    city = [st.mean(float(r["city"]) for r in S if int(r["w"]) == x) / 1000 for x in ws]
    fig, a = plt.subplots(figsize=(4.6, 3.6)); a.plot(ws, grid, "-o", color=NAVY, ms=4)
    a.set_xlabel("how much we value saving city water ($w_W$)"); a.set_ylabel("grid energy (MWh/day)", color=NAVY)
    b = a.twinx(); b.spines["right"].set_visible(True); b.plot(ws, city, "-s", color=TEAL, ms=4); b.set_ylabel("city water (m$^3$/day)", color=TEAL)
    a.set_title("Saving electricity costs water, and the reverse", fontsize=9, loc="left")
    fig.tight_layout(); save(fig, "fig_tradeoff")

def dispatch():
    r = c.run_day("S1", "cassia", 1); tr = r["trace"]; h = [t["hour"] for t in tr]
    col = {"free": TEAL, "evap": SAND, "chiller": GREY}
    fig, ax = plt.subplots(3, 1, figsize=(7.2, 3.6), sharex=True, gridspec_kw={"height_ratios": [1.4, 0.45, 1.2]})
    ax[0].bar(h, [t["it_kW"] for t in tr], color=NAVY, width=0.8); ax[0].set_ylabel("IT load (kW)")
    ax[0].set_title("CASSIA, scenario S1 (normal day), one run", fontsize=8.5, loc="left")
    for t in tr: ax[1].bar(t["hour"], 1, color=col[t["mode"]], width=0.8)
    ax[1].set_yticks([]); ax[1].set_ylabel("cooling\nmode", rotation=0, labelpad=26, va="center")
    for k, lab in (("free", "free"), ("evap", "evaporative"), ("chiller", "chiller")): ax[1].bar(0, 0, color=col[k], label=lab)
    ax[1].legend(ncol=3, frameon=False, fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.1))
    ax[2].step(h, [t["tes_level"] * 50 for t in tr], where="mid", color=TEAL, lw=1.6, label="thermal storage (kWh)")
    ax[2].bar(h, [t["md_kW"] for t in tr], color=SAND, width=0.5, label="heat to MD (kW)")
    ax[2].set_ylim(0, 760); ax[2].set_ylabel("heat plan"); ax[2].set_xlabel("hour of day"); ax[2].legend(frameon=False, fontsize=7, loc="upper right", ncol=2)
    fig.tight_layout(); save(fig, "fig_dispatch")

if __name__ == "__main__":
    architecture(); results_fig(); tradeoff(); dispatch(); print("figures written to", FIG)
