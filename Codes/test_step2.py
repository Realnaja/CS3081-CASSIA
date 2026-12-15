import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pytest
import cooling, water, heat, simulator as sim
from config import CFG
from data import _load
from demo_step2 import run

def test_return_temps():                       # locked table: 30 / 34.5 / 39 degC
    assert [round(cooling.t_ret(p), 1) for p in (500, 750, 1000)] == [30.0, 34.5, 39.0]

def test_thresholds_match_locked_table():
    assert [round(cooling.limit("free", p), 1) for p in (500, 750, 1000)] == [20.0, 17.0, 14.0]
    assert [round(cooling.limit("evap", p), 1) for p in (500, 750, 1000)] == [21.4, 19.5, 17.6]

def test_hours_match_nasa_analysis():          # 2171/1326/585 free, 5029/4066/3293 evap
    d = _load()
    for P, f, e in [(500, 2171, 5029), (750, 1326, 4066), (1000, 585, 3293)]:
        assert int((d.Td <= cooling.limit("free", P)).sum()) == f
        assert int((d.Tw <= cooling.limit("evap", P)).sum()) == e

def test_capacity_shape():
    assert cooling.capacity("free", 750, 10) == 750                       # cold: full
    assert cooling.capacity("free", 750, cooling.t_ret(750)) == 0         # ambient = return: zero
    assert 0 < cooling.capacity("evap", 750, 25) < 750
    assert cooling.capacity("chiller", 1000, 45) == 1100

def test_operate_energy_and_water():
    r = cooling.operate("evap", 750, 30, 15)
    assert r["kw_e"] == pytest.approx(75.0) and r["water_L"] == pytest.approx(1350.0) and r["unmet"] == 0
    r = cooling.operate("chiller", 750, 40, 28)
    assert r["kw_e"] == pytest.approx(750 / 2.6) and r["water_L"] == 0
    r = cooling.operate("evap", 750, 40, 35)                              # wet-bulb above return air: chiller trims all
    assert r["q_primary"] == 0 and r["q_chiller"] == 750

def test_mode_pue_values():
    assert [round(1 + 1 / CFG["COP"][m], 2) for m in cooling.MODES] == [1.09, 1.10, 1.38]

def test_chiller_never_unmet_within_range():
    for P in (500, 800, 1000):
        for m in cooling.MODES: assert cooling.operate(m, P, 46, 33)["unmet"] == 0

def test_heat_numbers():
    assert heat.recoverable(756) == pytest.approx(0.7 * 256) and heat.recoverable(1000) == 350
    assert heat.recoverable(500) == 0 and heat.recoverable_q(756) == 150

def test_heat_balance_and_bounds():
    assert heat.apply(3, 150, 100, 0, 1)["dumped"] == 0                   # 100 + 50 stored
    assert heat.apply(3, 150, 100, 100, 0) is None                        # needs 200 > 150
    assert heat.apply(12, 150, 0, 0, 1) is None and heat.apply(0, 150, 0, 0, -1) is None
    assert heat.apply(3, 0, 100, 0, -2)["dumped"] == 0                    # discharge 100 serves the loop
    assert all(heat.apply(4, 150, *a) is not None for a in heat.feasible_actions(4, 150))

def test_water_conservation():
    w = water.step(12500, 1000, 0, "S1")
    assert w["tank_L"] == 11500 and w["city_L"] == 0 and w["short_L"] == 0
    w = water.step(3000, 2000, 0, "S1")                                   # tank reserve 2500 protected, city covers
    assert w["city_L"] == 1500 and w["tank_L"] == 2500
    w = water.step(2500, 5000, 0, "S3")                                   # city limit 600, reserve then used
    assert w["city_L"] == 600 and w["tank_L"] == 0 and w["short_L"] == pytest.approx(1900)
    assert water.step(24900, 0, 500, "S1")["tank_L"] == 25000             # tank cap

def test_md_numbers():
    L, e = water.md_output(300); assert L == pytest.approx(500) and e == pytest.approx(0.75)

def test_energy_balance_every_hour():
    s = sim.initial_state("S1")
    s2, r = sim.step(s, 800, 30, 20, 400, "evap", sim.Alloc(loop_kW=50, md_kW=0, delta=0), "S1")
    assert r["grid_kWh"] + r["solar_kWh"] == pytest.approx(r["demand_kWh"])
    assert r["solar_kWh"] + r["curtailed_kWh"] == pytest.approx(400)
    assert s2.hour == 1 and r["cost"] >= 0

def test_infeasible_action_rejected():
    with pytest.raises(ValueError):
        sim.step(sim.initial_state("S1"), 600, 30, 20, 0, "chiller", sim.Alloc(md_kW=300), "S1")

@pytest.mark.parametrize("s", ["S1", "S2", "S3", "S4", "S5"])
def test_full_day_runs_plausibly(s):
    t = run(s)
    pue = 1 + t["cool_kWh"] / t["it_kWh"]
    assert 1.09 <= pue <= 1 + 1 / CFG["COP"]["chiller"] + 1e-9 and t["cooling_unmet"] == 0 and t["cost"] > 0
