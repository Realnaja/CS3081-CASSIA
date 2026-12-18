# CASSIA: Intelligent Resource Management for AI Data Centers

CS3081 Artificial Intelligence, Effat College of Engineering, Fall 2026
Instructor: Dr Naila Marir
Group: 1, Sections: 1 and 2

## Links

- [GitHub](https://github.com/Realnaja/CS3081-CASSIA)
- Video: [Watch the video](https://drive.google.com/file/d/1lsKsVybq8VyTzlZJd6aJ5VDT0ntLyt01/view?usp=sharing)

## About the project

AI data centers use a lot of electricity and cooling water, and in Jubail, Saudi Arabia, that water comes from energy-hungry desalination. CASSIA is a classical AI agent (no machine learning) that replans every hour for a simulated 1 MW data center. It combines a rule base (cooling mode and water source), a constraint satisfaction problem (when to start flexible jobs) and A* search (where to send waste heat). Compared with a fixed policy it cuts daily cost by 11 to 18% and has no deadline misses, throttling or thermal violations in any run.

## How to install

Python 3.9 or newer is needed.

```bash
pip install -r requirements.txt
```

On Windows, if `pip` is not recognized, use `py -m pip install -r requirements.txt` instead.

## How to run the demo

```bash
python Codes/demo.py
```

On Windows, if `python` is not recognized, use `py Codes/demo.py`. Run both commands from the folder that contains `README.md` and `Codes`.

You should see: an hourly plan table for a normal day (scenario S1) and a difficult day (scenario S5 with wrong solar and temperature forecasts), then a cost comparison of the fixed policy (B1), the greedy heat policy (B2) and CASSIA. Add `--seed N` to change the random seed or `--quiet` to print only the summaries.

Other commands: `python Codes/difficult_case.py` (difficult case, 10 seeds) and `python -m pytest Codes` (110 tests).

## Files

All code and data are in the `Codes/` folder:

- `rules.py`, `csp.py`, `astar.py`: the three AI parts (rule base, CSP scheduler, A* heat allocator)
- `simulator.py`, `controller.py`: the simulator and the hourly replanning loop
- `evaluate.py`, `sweep.py`, `uncertainty.py`: experiments S1 to S5 and the forecast-error test
- `demo.py`, `difficult_case.py`: the live demo
- `jubail_2025_hourly.csv`: the weather data
- `test_step1.py` to `test_step4.py`: the tests
- `results.csv`, `sweep.csv`, `uncertainty.csv`, `difficult_case.csv` and `fig_*.png`: saved results and figures used in the report

## Libraries

pandas, numpy, matplotlib, pytest (all listed in requirements.txt). Weather data: NASA POWER hourly data for Jubail, 2025, stored in `Codes/jubail_2025_hourly.csv`.

## Team

| Name | Student ID | What she did |
|---|---|---|
| Reema Abualnaja | S24209805 | Simulator, baselines B1 to B3 and the hourly replanning loop. |
| Jumaana Musa | S24109373 | Rule base, CSP scheduler and A* allocator; proved and validated A*. |
| Busra Suleymanoglu | S24109510 | Parameters and data; S1 to S5 experiments and the forecast-error test. |

We all worked on the final report, slides and poster together.
