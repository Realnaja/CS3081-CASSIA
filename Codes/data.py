"""Scenario weather and PV (NASA POWER, Jubail 2025) with forecast error."""
import os, random
from dataclasses import dataclass
import pandas as pd
from config import CFG

_HERE = os.path.dirname(os.path.abspath(__file__))
_CSV = os.path.join(_HERE, "data", "jubail_2025_hourly.csv")
if not os.path.exists(_CSV):                       # also works if the CSV sits next to the code
    _CSV = os.path.join(_HERE, "jubail_2025_hourly.csv")
_DF = None

def _load():
    global _DF
    if _DF is None:
        d = pd.read_csv(_CSV, skiprows=12)
        d["date"] = pd.to_datetime(dict(year=d.YEAR, month=d.MO, day=d.DY)).dt.strftime("%Y-%m-%d")
        _DF = d.rename(columns={"ALLSKY_SFC_SW_DWN": "G", "T2M": "Td", "T2MWET": "Tw"})
    return _DF

def _day(date):
    d = _load(); x = d[d.date == date].sort_values("HR")
    if len(x) != 24: raise ValueError(f"{date}: {len(x)} hours")
    return x

def pv_kw(G_series):
    """Hourly PV output (kW) from irradiance in Wh/m2 per hour."""
    return [g / 1000.0 * CFG["PV_kWp"] * CFG["PV_PR"] for g in G_series]

# S2/S5 take their solar profile from the low-solar day; S1/S3/S4 from their own day.
_SOLAR_DAY = dict(S1=None, S2="2025-03-21", S3=None, S4=None, S5="2025-03-21")

@dataclass
class DayData:
    scenario: str
    T_db: list      # degC, 24 values
    T_wb: list
    pv: list        # kW, 24 values

def scenario_day(scen):
    wx = _day(CFG["scen_day"][scen])
    sol = _day(_SOLAR_DAY[scen]) if _SOLAR_DAY[scen] else wx
    return DayData(scen, wx.Td.tolist(), wx.Tw.tolist(), pv_kw(sol.G.tolist()))

def forecast(day, seed=0):
    """Forecast = actual with uniform error: PV x(1+U(-e,e)) per hour, temperatures +U(-1,1) degC.
    Errors are reproducible (seeded) and applied identically to every method."""
    r = random.Random(seed); es, et = CFG["sol_err"], CFG["temp_err"]
    pv = [max(0.0, p * (1 + r.uniform(-es, es))) for p in day.pv]
    td = [t + r.uniform(-et, et) for t in day.T_db]
    tw = [min(t + r.uniform(-et, et), a) for t, a in zip(day.T_wb, td)]   # wet-bulb never above dry-bulb
    return DayData(day.scenario, td, tw, pv)
