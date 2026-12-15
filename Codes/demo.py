"""CASSIA demo (about 15 seconds). Runs two cases and prints what the agent decides each hour and why.
  Case 1 (normal):    S1, a normal spring day in Jubail, forecasts with the usual small errors.
  Case 2 (difficult): S5, a hot, low-solar day with scarce city water, planned on WRONG forecasts
                      (solar off by up to 30%, temperature off by up to 3 C).
Each case compares CASSIA with the fixed-policy baseline B1 and the greedy-heat baseline B2.
Usage: python demo.py [--seed N] [--quiet]   (--quiet hides the hourly table)"""
import sys
import controller as c
import difficult_case as dc
from config import CFG

def show_hours(trace):
    print(" hour  IT kW  mode      heat->loop  heat->MD  TES lvl  grid kWh  rule that fired")
    for t in trace:
        print(f"  {t['hour']:02d}   {t['it_kW']:5.0f}  {t['mode']:8s}  {t['loop_kW']:9.0f}  {t['md_kW']:8.0f}  {t['tes_level']:7d}  {t['grid_kWh']:8.0f}  {t['rule'][:48]}")

def show_summary(res):
    rows = [("Cost (SAR/day)", "cost", 0), ("Grid energy (kWh)", "grid_kWh", 0), ("City water (L)", "city_L", 0),
            ("Water shortfall (L)", "short_L", 0), ("Unmet heating (kWh)", "unmet_heat", 0),
            ("Deadline misses", "deadline_misses", 0), ("Throttled critical jobs", "throttled_critical", 0),
            ("Thermal violations", "thermal_violations", 0)]
    print(f"\n {'Measure':<26}{'B1':>10}{'B2':>10}{'CASSIA':>10}")
    for lbl, k, d in rows:
        print(f" {lbl:<26}" + "".join(f"{res[m][k]:>10.{d}f}" for m in ("b1", "b2", "cassia")))
    saved = lambda m: 100 * (1 - res["cassia"]["cost"] / res[m]["cost"])
    print(f"\n CASSIA saves {saved('b1'):.1f}% against B1 and {saved('b2'):.1f}% against B2.")
    ca = res["cassia"]
    print(f" Planner check: A* expanded {ca['astar_nodes']:.0f} nodes, proven CSP gap <= {100*ca['max_csp_gap']:.1f}%, "
          f"CSP fallbacks {ca['csp_fallbacks']}.")

def main():
    seed = int(sys.argv[sys.argv.index("--seed") + 1]) if "--seed" in sys.argv else 1
    quiet = "--quiet" in sys.argv
    print("=" * 100 + f"\nCASE 1 (normal): scenario S1, seed {seed}, forecast error +-{CFG['sol_err']:.0%} solar, +-{CFG['temp_err']:.0f} C\n" + "=" * 100)
    res = dc.run_case("S1", CFG["sol_err"], CFG["temp_err"], seed)   # normal case
    if not quiet: show_hours(res["cassia"]["trace"])
    show_summary(res)
    print("\n" + "=" * 100 + f"\nCASE 2 (difficult): scenario S5, seed {seed}, WRONG forecasts: +-{dc.SOL_ERR:.0%} solar, +-{dc.TEMP_ERR:.0f} C; city water limited to 600 L/h\n" + "=" * 100)
    res = dc.run_case("S5", dc.SOL_ERR, dc.TEMP_ERR, seed)   # difficult case: wrong forecasts
    if not quiet: show_hours(res["cassia"]["trace"])
    show_summary(res)

if __name__ == "__main__":
    main()
