# CASSIA: notes to carry into the report

## Limitations (state these explicitly)
1. CSP is not proven optimal. Search stops at a node budget; it returns the best schedule found plus a proven
   gap bound (relaxation that ignores job windows/contiguity). Tested exact against brute force on small cases.
   Extending the budget 15x changed S1 cost by <0.01%. Write "within X% of optimal (proven bound)".
2. A* water offset (future extension: tank-aware state). A* credits MD water only against the SAME hour's
   evaporative demand; water that would be stored in the tank is not credited. Conservative: plan cost >= real cost
   from the water side. The simulator does credit tank water. Tank-aware A* needs state (hour, TES, tank), a new
   admissible heuristic and re-proved admissibility, and a larger search space. A* is exactly optimal for its own
   simplified cost (verified against exhaustive DP on 30 random cases + brute force; h <= true cost-to-go everywhere).
3. A* is optimal only for the heat plan, not the whole pipeline (as already stated in Report 3).
4. MD at 30-45 degC return-air temperature is below normal MD feed temperatures; STEC uses the low-DeltaT (high-energy)
   end of [26]. Heat-pump upgrade is a future extension.

## Modelling choices / assumptions
- Day-ahead job knowledge: the day's job list (arrivals, durations, deadlines) is known at 00:00; hourly replanning
  corrects forecast errors, jobs already started are frozen.
- Forecast error: independent per hour, uniform +-10% solar, +-1 degC temperature (a simplification; real errors are
  correlated). Current hour is observed exactly.
- Heating-loop demand fixed at 100 kW_th every hour (assumption). Unmet heating priced at 0.23 SAR/kWh_th.
- Solar has no battery; surplus is curtailed. Tank: MD water enters tank, tank used first, then city, then reserve.
- Cooling blending: free or evaporative as primary (possibly partial), chiller trims; rule R4 picks the cheapest
  effective cost; 1.5 degC hysteresis on entry, 2 h minimum dwell.
- DECISION (option C): one water weight w_W = 3 for ALL scenarios (was 1,1,5,1,5). Reasons: at true price (w_W=1) CASSIA
  uses more city water than B1 in S1/S2/S4, conflicting with Report 1; the sweep shows behaviour flips at w_W ~ 4.06, so 3 sits safely
  below the cliff; at w_W=3 CASSIA uses less grid power than B1 in every scenario. w_W=3 is a scarcity weight (assumption), not a price:
  state the justification (Saudi water is subsidised desalinated water, so its tariff likely understates its true cost; unsourced).
  Report w_W=1 (true price) and the 0-10 sweep as sensitivity. At true prices water is only ~1-2% of cost.
- Workload is trace-informed synthetic (two classes, 100 kW blocks, uniform arrivals). Tri-modal sizes and diurnal
  arrivals are future extensions.

## Findings from the evaluation (10 seeds) and the water-weight sweep (5 seeds)
- A* vs B3 (uniform-cost search): identical plans and cost by design (h=0 only removes the heuristic); the benefit is search
  effort: 43% fewer nodes, about 33% less runtime, A* cost gap to exhaustive search 0 over 1,200 replans.
- CASSIA vs B1 gain (9-22%) is inflated: B1 has no heat routing so it carries 2,400 kWh unmet heating (~550 SAR/day).
  The like-for-like measure of A* is CASSIA vs B2 (greedy heat): 1.4-2.5%.
- At true prices (w_W = 1) CASSIA uses MORE city water than B1 in S1/S2/S4 (S1: 17.5k L vs 4.5k L) because evaporative
  cooling saves electricity worth more than its water. This conflicts with Report 1's municipal-water objective unless
  the water weight is raised. Water is only ~1-2% of cost at true prices.
- Sweep result: behaviour changes in steps and flips at w_W ~ 4 (break-even 4.06). Above 4 the rule base picks the chiller
  and results are identical for w_W = 5..10 (grid +4-13% vs w_W = 1, no city water, no MD).
  w_W = 3 beats B1 on BOTH grid and city water in S1 (grid -5.2%, city -68%) and S2; w_W = 4 does in S1, S2 and S4.
  Under S3/S5 w_W = 3-4 gives lower true-price cost than the locked 5 (S3 4,439-4,445 vs 4,558 SAR; S5 5,411-5,445 vs 5,564).
- Solar utilisation is 100% for every method (facility demand always exceeds PV), so it does not separate methods.
- Hard constraints held in every run: 0 deadline misses, 0 throttled critical jobs, 0 thermal violations.

## After switching to w_W = 3 (all scenarios)
- S5 and S3 also use the low city supply (600 L/h) and low initial tank (5,000 L): S5 is the combined stress case (assumption).
- The sweep table (sweep.md) is unaffected: it overrides the weight itself. The w_W=3 rows ARE the main configuration.

## Main results with w_W = 3 (10 seeds; results.md is the source) - the earlier numbers above were at the old weights
- Cost vs B1: S1 16.3%, S2 17.3%, S3 16.3%, S4 17.7%, S5 11.1%. Like-for-like A* gain vs B2 (greedy heat): 1.4-3.1%. CASSIA = B3 cost (0.0%).
- Grid power below B1 in S1, S2, S4, S5 (-5.0%, -8.9%, -10.1%, -2.9%); S3 is +1.0% (19,501 vs 19,299 kWh) but B1 runs 2,620 L short there.
- City water: S1 1,112 L vs 3,734 L (-70%); S2 equal (0); S3 144 L vs 6,114 L; S4 539 L vs 0 and S5 180 L vs 0 (B1 uses the chiller
  all day in the hot scenarios, so it buys no water; CASSIA trades a little water for 3-10% less grid power).
- A* vs uniform-cost search: 47.9% fewer nodes, 5.19 s vs 7.83 s; A* gap to exhaustive search 0 over 1,200 replans;
  largest proven CSP gap 1.8%; no CSP fallbacks; no deadline misses, throttled critical jobs or thermal violations.
- B1 costs are re-priced with w_W = 3 (S3 B1 cost therefore changed from 5,507 to 5,397 vs the w=1/5 run).

## Step 11: forecast-error sensitivity (uncertainty.py, 5 seeds, all five scenarios)
- Solar error 0-30%: no systematic effect. CASSIA cost changes by about 1 SAR in S1, S3, S4; identical in S2; under 0.3% with no trend in S5. Likely reason (inferred, not separately tested): PV (800 kWp) never exceeds demand, so solar is a constant offset to grid power and does not change which decision is cheapest.
- Temperature error 0-3 C: small effect. S1-S3 CASSIA cost rises about 0.8-1.0% from +-1 to +-3 C and the saving vs B2 drops about 0.3-0.7 points; S4 and S5 show no clear trend; cost is not strictly monotone in the error (seed noise).
- Savings vs B1 stay 16-18% (S1-S4) and 11-12% (S5); vs B2 0.9-3.3%. Result is robust to forecast error everywhere.
- Workload forecast error not modelled (day-ahead job knowledge assumption). Future extension: workload forecast uncertainty (planners see a perturbed job list, the simulator runs the true one).
