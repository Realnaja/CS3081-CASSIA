"""CASSIA locked parameters (Task 1, sub-steps 1-7). Small set: 1 MW. All numbers live here.
Status tags: S = sourced, D = derived, A = assumption (see CASSIA_TASKS.docx)."""

CFG = dict(
    # simulation settings (project decision, Report 3)
    dt_h=1, horizon_h=24, replan_every_h=1,
    # 1 site
    site="Jubail, Saudi Arabia", lat=27.02, lon=49.62, data_year=2025,
    # 2 facility and cooling
    P_peak=1000.0, P_idle=500.0,                       # kW (A; idle 50% S: Barroso & Holzle 2007)
    T_in_max=27.0, T_sup=24.0, dT_rec_max=3.0, dT_srv_peak=12.0,   # degC / K
    eta_dry=0.6, eta_evap=0.7, hyst=1.5, min_dwell_h=2, Q_chill_max=1100.0,
    COP=dict(free=10.8, evap=10.0, chiller=2.6),
    COP_range=dict(free=(7.4, 21.6), evap=(7.0, 18.6), chiller=(2.0, 4.3)),
    water_L_per_kWh=dict(free=0.0, evap=1.8, chiller=0.0), water_evap_range=(1.4, 4.7),
    # 3 workload (trace-informed synthetic, uniform arrivals)
    job_kw=100.0,
    crit=dict(dur=(1, 2), slack=(0, 0)), flex=dict(dur=(2, 4), slack=(4, 12)),
    scen_jobs=dict(S1=(7, 17), S2=(7, 17), S3=(7, 17), S4=(8, 20), S5=(8, 20)),  # (critical, flexible)
    dyn_cap_kW=500.0,
    # 4 solar and weather
    PV_kWp=800.0, PV_PR=0.78, sol_err=0.10, temp_err=1.0,
    scen_day=dict(S1="2025-04-22", S2="2025-03-21", S3="2025-04-22", S4="2025-07-30", S5="2025-07-30"),
    # (S2 uses 21 Mar weather and solar; S5 uses 30 Jul weather with the 21 Mar solar profile; S3 = S1 weather with low city supply)
    # 5 water
    STEC=0.60, STEC_range=(0.11, 0.89), e_MD=0.0015,        # kWh_th/L, kWh_e/L
    MD_levels_kW=(0, 100, 200, 300),
    city_max_Lph=dict(default=2500, S3=600, S5=600),        # S5 stress assumed to include low supply
    tank_L=25000, tank_init_L=dict(default=12500, S3=5000, S5=5000), tank_min_L=2500,
    # 6 heat and storage
    f_rec=0.70, Q_rec_max=350.0, TES_kWh=600, TES_step=50, TES_init=150, TES_loss_per_h=0.008,
    loop_kW=(0, 50, 100), loop_demand_kW=100.0,   # levels the loop can take; demand per hour (A)
    # 7 prices and cost
    p_elec=0.23,        # SAR/kWh industrial, from 1 Jan 2027 (Argaam); was 0.20 (Marafiq, 28 May 2025). Flat, no time-of-use found
    p_elec_sens=(0.23, 0.33),   # A: commercial above 6,000 kWh not confirmed
    p_water=0.00895,    # SAR/L: 8.04 SAR/m3 industrial potable + 25% x 3.64 SAR/m3 industrial wastewater (blowdown share)
    p_heat=0.23,        # SAR/kWh_th: unmet heating demand priced as electric resistance heat (D)
    p_short=0.09,       # SAR/L penalty for any water shortfall (A, ~10x p_water)
    w_E=1.0, w_W=dict(default=3.0),   # A: one scarcity weight for all scenarios; break-even vs chiller ~4.06; w_W=1 (true price) and sweep 0-10 are sensitivities
)

def scenario_value(d, scen):
    """Per-scenario override helper: d has a 'default' key and optional scenario keys."""
    return d.get(scen, d["default"])


def stage_cost(scen, grid_kWh, city_L, unmet_heat_kWh=0.0, tes_kWh=0.0, short_L=0.0):
    """Non-negative stage cost in SAR (A* needs g >= 0)."""
    c = CFG
    return (c["w_E"] * c["p_elec"] * grid_kWh
            + scenario_value(c["w_W"], scen) * c["p_water"] * city_L
            + c["p_heat"] * unmet_heat_kWh
            + c["p_heat"] * c["TES_loss_per_h"] * tes_kWh
            + c["p_short"] * short_L)
