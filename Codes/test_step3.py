import sys, os, random, itertools; sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pytest
import rules, csp, astar, heat, cooling
from config import CFG
from data import scenario_day, forecast
from workload import Job, make_jobs, it_load_profile
from demo_step3 import cassia_day
import demo_step2

# ---------------- rule base
def test_rule_cheapest_mode_depends_on_water_weight(monkeypatch):
    assert CFG["w_W"]["default"] == 3.0 and rules.choose_mode(750, 40, 15, "S1")[0] == "evap"   # default 3: below break-even
    monkeypatch.setitem(CFG, "w_W", dict(default=1.0)); assert rules.choose_mode(750, 40, 15, "S1")[0] == "evap"
    monkeypatch.setitem(CFG, "w_W", dict(default=5.0)); assert rules.choose_mode(750, 40, 15, "S1")[0] == "chiller"  # above ~4.06
def test_rule_free_when_cold():
    assert rules.choose_mode(750, 10, 8, "S1")[0] == "free"
def test_rule_hysteresis_entry():
    # scanning ambient temperature, a mode that is already running keeps running to a warmer ambient
    def last_free(prev):
        last = None
        for T in [x / 4 for x in range(20, 161)]:
            if rules.choose_mode(750, T, 8, "S1", prev=prev, dwell=5)[0] == "free": last = T
        return last
    assert last_free("free") > last_free("chiller")
def test_rule_dwell_hold():
    m, r = rules.choose_mode(750, 30, 15, "S1", prev="evap", dwell=1)
    assert m == "evap" and r.startswith("R1")
def test_rule_water_guard():
    assert rules.choose_mode(750, 40, 15, "S1", water_ok=False)[0] == "chiller"
    assert rules.water_source(2500, 1350, "S3") == "shortfall" and rules.water_source(2500, 1350, "S1") == "city"
    assert rules.water_source(12500, 1350, "S1") == "tank" and rules.water_source(2500, 5000, "S3") == "shortfall"
def test_plan_modes_length_and_rules():
    d = scenario_day("S1"); m, r = rules.plan_modes([750.0] * 24, d.T_db, d.T_wb, "S1", 12500)
    assert len(m) == len(r) == 24 and set(m) <= set(cooling.MODES)

# ---------------- CSP
def _small(seed, n=5):
    r = random.Random(seed); J = []
    for i in range(n):
        d = r.randint(1, 3); a = r.randint(8, 12); s = r.randint(1, 3)
        J.append(Job(i, False, 100.0, d, a, a + d + s))
    return J
def _brute(jobs, modes, fc, scen, t0=0):
    doms = [range(j.arrive, j.latest_start + 1) for j in jobs]; best = float("inf")
    for combo in itertools.product(*doms):
        load = [0.0] * 24
        for j, s in zip(jobs, combo):
            for h in range(s, s + j.dur): load[h] += j.kw
        if max(load) > CFG["dyn_cap_kW"]: continue
        best = min(best, sum(csp.hour_cost(t, load[t], modes[t - t0], fc, scen)[0] for t in range(t0, 24)))
    return best
@pytest.mark.parametrize("seed", range(6))
def test_csp_matches_brute_force(seed):
    d = forecast(scenario_day("S1"), seed); J = _small(seed)
    modes = ["evap" if t % 2 else "chiller" for t in range(24)]
    r = csp.solve(J, modes, d, "S1")
    assert r["optimal"] and r["cost"] == pytest.approx(_brute(J, modes, d, "S1"))
def test_hour_cost_monotone_and_never_unmet():
    d = scenario_day("S4")
    for mode in cooling.MODES:
        for t in range(24):
            cs = [csp.hour_cost(t, L, mode, d, "S1") for L in range(0, 501, 100)]
            assert all(b[0] >= a[0] - 1e-9 for a, b in zip(cs, cs[1:])) and all(c[1] == 0 for c in cs)
def test_csp_constraints_on_full_day():
    for s in ("S1", "S4"):
        d = scenario_day(s); J = make_jobs(s, 1); modes = ["chiller"] * 24
        r = csp.solve(J, modes, d, s)
        assert r is not None
        P = it_load_profile(J, r["starts"])
        assert max(P) <= CFG["P_peak"] + 1e-9
        for j in J:
            st = r["starts"][j.id]
            assert j.arrive <= st and st + j.dur <= j.deadline
            if j.critical: assert st == j.arrive                         # zero throttling
def test_csp_reports_gap_bound():
    d = scenario_day("S1"); J = make_jobs("S1", 1); r = csp.solve(J, ["chiller"] * 24, d, "S1")
    assert r["lower_bound"] <= r["cost"] + 1e-9 and 0 <= r["gap"] < 1
def test_csp_not_worse_than_start_on_arrival():
    d = scenario_day("S1"); J = make_jobs("S1", 1); modes = ["chiller"] * 24
    r = csp.solve(J, modes, d, "S1"); arr = {j.id: j.arrive for j in J}
    base = sum(csp.hour_cost(t, p - 500, "chiller", d, "S1")[0] for t, p in enumerate(it_load_profile(J, arr)))
    assert r["cost"] <= base + 1e-9
def test_csp_replanning_freezes_started_jobs():
    d = scenario_day("S1"); J = make_jobs("S1", 1); modes = ["chiller"] * 24
    full = csp.solve(J, modes, d, "S1")
    t0 = 10; fixed = {j.id: full["starts"][j.id] for j in J if full["starts"][j.id] < t0}
    r = csp.solve(J, modes[t0:], d, "S1", t0=t0, fixed_starts=fixed)
    assert r is not None and all(r["starts"][i] == s for i, s in fixed.items())

# ---------------- A*
def _inst(seed, n=8):
    r = random.Random(seed)
    q = [r.choice([0, 50, 100, 150, 200, 250, 300, 350]) for _ in range(n)]
    D = [r.choice([0, 0, 800, 1360, 1800]) for _ in range(n)]
    return q, D, r.randint(0, heat.N_LEVELS)
@pytest.mark.parametrize("seed", range(15))
@pytest.mark.parametrize("scen", ["S1", "S3"])
def test_astar_optimal_vs_exhaustive(seed, scen):
    q, D, l0 = _inst(seed); opt, _ = astar.exhaustive(q, D, l0, scen)
    a = astar.solve(q, D, l0, scen); u = astar.solve(q, D, l0, scen, use_h=False)
    assert a["cost"] == pytest.approx(opt) and u["cost"] == pytest.approx(opt)
    assert a["expanded"] <= u["expanded"]
@pytest.mark.parametrize("seed", range(15))
def test_heuristic_admissible_everywhere(seed):
    q, D, l0 = _inst(seed, 10); _, V = astar.exhaustive(q, D, l0, "S1")
    from config import scenario_value
    h = astar.make_h(q, D, scenario_value(CFG["w_W"], "S1"), 0)
    for (i, l), true in V.items():
        if true < float("inf"): assert h(i, l) <= true + 1e-9
def test_astar_plan_is_feasible_and_cost_matches():
    q, D, l0 = _inst(3, 12); a = astar.solve(q, D, l0, "S1"); lv, tot = l0, 0.0
    from config import scenario_value; w = scenario_value(CFG["w_W"], "S1")
    for i, act in enumerate(a["actions"]):
        assert heat.apply(lv, q[i], *act) is not None; lv += act[2]
        tot += astar.hour_cost(i, lv, act, D[i], w)
    assert tot == pytest.approx(a["cost"])
def test_astar_brute_force_tiny():
    from config import scenario_value
    q, D, l0 = [150, 100, 0], [1360, 0, 1360], 2; w = scenario_value(CFG["w_W"], "S1")
    best = float("inf")
    def rec(i, lv, c):
        nonlocal best
        if i == 3: best = min(best, c); return
        for a in heat.feasible_actions(lv, q[i]): rec(i + 1, lv + a[2], c + astar.hour_cost(i, lv + a[2], a, D[i], w))
    rec(0, l0, 0.0)
    assert astar.solve(q, D, l0, "S1")["cost"] == pytest.approx(best)

# ---------------- pipeline
@pytest.mark.parametrize("s", ["S1", "S2", "S3", "S4", "S5"])
def test_cassia_not_worse_than_naive(s):
    n = demo_step2.run(s); c = cassia_day(s)
    assert c["cooling_unmet"] == 0 and c["cost"] <= n["cost"] + 1e-6
