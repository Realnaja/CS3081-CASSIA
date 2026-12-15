"""Synthetic trace-informed workload: critical and flexible 100 kW jobs, uniform arrivals."""
import random
from dataclasses import dataclass
from config import CFG

@dataclass(frozen=True)
class Job:
    id: int
    critical: bool
    kw: float
    dur: int          # hours
    arrive: int       # earliest start hour
    deadline: int     # finish-by hour (exclusive), <= 24
    @property
    def latest_start(self): return self.deadline - self.dur

def _greedy_ok(jobs):
    """EDF feasibility check against the dynamic power ceiling (necessary, not exact)."""
    cap, load = CFG["dyn_cap_kW"], [0.0] * 48
    for j in jobs:
        if j.critical:
            for h in range(j.arrive, j.arrive + j.dur): load[h] += j.kw
    if max(load) > cap: return False
    for j in sorted((x for x in jobs if not x.critical), key=lambda x: x.deadline):
        for s in range(j.arrive, j.latest_start + 1):
            if all(load[h] + j.kw <= cap for h in range(s, s + j.dur)):
                for h in range(s, s + j.dur): load[h] += j.kw
                break
        else: return False
    return True

def make_jobs(scen, seed=0, tries=2000):
    nc, nf = CFG["scen_jobs"][scen]; kw = CFG["job_kw"]
    for t in range(tries):
        r = random.Random(seed * 100003 + t); jobs = []
        for i in range(nc):
            d = r.randint(*CFG["crit"]["dur"]); a = r.randint(0, 24 - d)
            jobs.append(Job(i, True, kw, d, a, a + d))
        for i in range(nf):
            d = r.randint(*CFG["flex"]["dur"]); s = r.randint(*CFG["flex"]["slack"])
            a = r.randint(0, max(0, 24 - d - s))
            jobs.append(Job(nc + i, False, kw, d, a, min(24, a + d + s)))
        if _greedy_ok(jobs): return jobs
    raise RuntimeError(f"no feasible workload for {scen}")

def it_load_profile(jobs, starts):
    """Hourly IT power (kW) given start hour per job id."""
    p = [CFG["P_idle"]] * 24
    for j in jobs:
        for h in range(starts[j.id], starts[j.id] + j.dur): p[h] += j.kw
    return p
