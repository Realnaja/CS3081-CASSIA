import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pytest
import controller as c
from config import CFG
from data import scenario_day

@pytest.fixture(scope="module")
def runs():
    return {(s, m): (c.run_b1(s, 1) if m == "b1" else c.run_day(s, m, 1, verify=(m == "cassia")))
            for s in ("S1", "S3", "S5") for m in ("b1", "b2", "b3", "cassia")}

def test_forecast_from_hour_observed_exactly_and_bounded():
    a = scenario_day("S1"); f = c.forecast_from(a, 7, 1)
    assert f.pv[7] == a.pv[7] and f.T_db[7] == a.T_db[7] and f.T_db[:8] == a.T_db[:8]
    assert all(abs(x - y) <= 1.0 + 1e-9 for x, y in zip(f.T_db, a.T_db))
    assert all(w <= d for w, d in zip(f.T_wb, f.T_db))

@pytest.mark.parametrize("key", [(s, m) for s in ("S1", "S3", "S5") for m in ("b1", "b2", "b3", "cassia")])
def test_hard_constraints_everywhere(runs, key):
    r = runs[key]
    assert r["deadline_misses"] == 0 and r["throttled_critical"] == 0 and r["thermal_violations"] == 0

def test_energy_balance(runs):
    for r in runs.values():
        assert r["grid_kWh"] + r["solar_kWh"] == pytest.approx(r["demand_kWh"])
        assert r["cost"] >= 0

def test_cassia_beats_b1_and_b2(runs):
    for s in ("S1", "S3", "S5"):
        assert runs[(s, "cassia")]["cost"] < runs[(s, "b1")]["cost"]
        assert runs[(s, "cassia")]["cost"] <= runs[(s, "b2")]["cost"] + 1e-6

def test_astar_exact_and_cheaper_search_than_ucs(runs):
    for s in ("S1", "S3", "S5"):
        r = runs[(s, "cassia")]
        assert r["max_astar_gap"] < 1e-9                         # equals exhaustive search at every replan
        assert r["astar_nodes"] <= r["ucs_nodes"]
        assert runs[(s, "b3")]["cost"] == pytest.approx(r["cost"], rel=1e-3)   # h=0 reaches the same plans

def test_s3_water_stress_handled(runs):
    assert runs[("S3", "b1")]["short_L"] > 0 and runs[("S3", "cassia")]["short_L"] == 0

def test_replanning_is_reproducible():
    a = c.run_day("S1", "cassia", 2); b = c.run_day("S1", "cassia", 2)
    assert a["cost"] == pytest.approx(b["cost"]) and a["csp_fallbacks"] == 0
