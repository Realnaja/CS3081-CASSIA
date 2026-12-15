import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pytest
from config import CFG, stage_cost
from data import scenario_day, forecast
from workload import make_jobs, it_load_profile

def test_days():
    for s in CFG["scen_day"]:
        d = scenario_day(s); assert len(d.T_db) == len(d.pv) == 24
    assert abs(sum(scenario_day("S1").pv) - 3480) < 5
    assert abs(sum(scenario_day("S2").pv) - 1913) < 5
    assert abs(sum(scenario_day("S4").pv) - 3982) < 5
    assert sum(scenario_day("S5").pv) == pytest.approx(sum(scenario_day("S2").pv))
    assert max(scenario_day("S4").T_db) > 45

def test_forecast_bounds():
    d = scenario_day("S1"); f = forecast(d, 3)
    assert all(abs(a - b) <= 1.0 + 1e-9 for a, b in zip(d.T_db, f.T_db))
    assert all(fp <= p * 1.1 + 1e-9 for fp, p in zip(f.pv, d.pv)) and f.pv[0] == 0
    assert all(w <= t for w, t in zip(f.T_wb, f.T_db))

@pytest.mark.parametrize("s,n", [("S1", 24), ("S4", 28)])
def test_jobs(s, n):
    J = make_jobs(s, 1); assert len(J) == n
    assert all(j.deadline <= 24 and j.arrive + j.dur <= j.deadline for j in J)
    assert all(j.deadline == j.arrive + j.dur for j in J if j.critical)
    starts = {j.id: j.arrive for j in J}
    # critical jobs alone never exceed the ceiling
    crit = [j for j in J if j.critical]
    assert max(it_load_profile(crit, starts)) <= CFG["P_peak"]
    assert make_jobs(s, 1) == J                          # reproducible

def test_cost_nonneg():
    assert stage_cost("S1", 0, 0) == 0 and stage_cost("S5", 10, 10, 1, 1, 1) > 0
