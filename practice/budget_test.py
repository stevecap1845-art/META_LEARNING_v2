"""Budget-rule test, start to finish, in one file.

What it does, in order:
  1. Problems: BBOB F10 (rotated ellipsoid), F15 (rotated Rastrigin) and F21
     (Gallagher's 101 peaks) from ioh, instance 1, in d = 5, 10 and 20.
  2. Features: one Sobol sample of 50 x d points per problem, evaluated here.
     pflacco needs its own environment (.venv-pflacco), so this file runs
     itself there to compute 55 landscape features from each sample.
  3. Runs: SHADE, PSO, GWO, DE and GA from mealpy with default settings,
     except DE with F = 0.5 and CR = 0.9 (see SETTINGS), 30 runs each, under two budget rules. Rule A gives every run 2,000 x d
     evaluations, rule B gives 2,000 x population. Population is 50, 70 and
     90 in d = 5, 10 and 20. A counter stops every run at exactly its budget
     and records the fitness value f(x) of the best point and f - f_opt.
  4. Report: every run's fitness value and f - f_opt, each algorithm's best,
     median and worst, and the best run of each block marked.

Run from the repository root. It takes about 32 minutes with 15 workers and
prints its progress as it goes:

    .venv\\Scripts\\python.exe practice\\budget_test.py

Writes, in practice/: budget_test_samples.csv, budget_test_features.csv,
budget_test_runs.csv (one row per run) and budget_test_report.txt.
Change the settings below to run a different test.
"""

import contextlib
import csv
import importlib
import io
import math
import os
import random
import statistics
import subprocess
import sys
import time
import warnings
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np

# ---------------------------------------------------------------- settings
FUNCTIONS = (10, 15, 21)              # BBOB function numbers, instance 1
POP_BY_DIM = {5: 50, 10: 70, 20: 90}  # dimension: population
ALGORITHMS = {                        # name: (mealpy module, class)
    "SHADE": ("mealpy.evolutionary_based.SHADE", "OriginalSHADE"),
    "PSO": ("mealpy.swarm_based.PSO", "OriginalPSO"),
    "GWO": ("mealpy.swarm_based.GWO", "OriginalGWO"),
    "DE": ("mealpy.evolutionary_based.DE", "OriginalDE"),
    "GA": ("mealpy.evolutionary_based.GA", "BaseGA"),
}
SETTINGS = {                          # changed from mealpy's defaults; others keep theirs
    "DE": {"wf": 0.5, "cr": 0.9},     # mealpy's default F = 0.1 stalls early (de_f_test.py)
}
RULES = {                             # rule: evaluations per run
    "A: 2000 x d": lambda d, pop: 2000 * d,
    "B: 2000 x population": lambda d, pop: 2000 * pop,
}
RUNS = 30                             # run k uses seed k - 1
WORKERS = 15
FEATURE_POINTS = 50                   # feature sample: 50 x d points
FEATURE_SEED = 100_000

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "budget_test")
PFLACCO_PYTHON = os.path.join(os.path.dirname(HERE), ".venv-pflacco", "Scripts", "python.exe")


# ------------------------------------------------- steps 1-2: problems, features
def write_samples(path):
    """One scrambled Sobol sample of 50 x d points in [-5, 5]^d per dimension,
    evaluated on every function as f - f_opt."""
    import ioh
    from scipy.stats import qmc

    width = max(POP_BY_DIM)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["function", "dim", "y"] + [f"x{i}" for i in range(1, width + 1)])
        for d in POP_BY_DIM:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")  # Sobol prefers 2^k points; the size is fixed at 50 x d
                points = qmc.Sobol(d, seed=FEATURE_SEED).random(FEATURE_POINTS * d) * 10 - 5
            for fid in FUNCTIONS:
                p = ioh.get_problem(fid, 1, d)
                for x in points:
                    writer.writerow([fid, d, p(x) - p.optimum.y] + list(x) + [""] * (width - d))


def compute_features(samples_path, features_path):
    """Runs in .venv-pflacco. Scales each sample's f values to [0, 1], then
    computes the pflacco groups that need no evaluations beyond the sample."""
    import pandas as pd
    from pflacco.classical_ela_features import (calculate_dispersion, calculate_ela_distribution,
                                                calculate_ela_level, calculate_ela_meta,
                                                calculate_information_content, calculate_nbc,
                                                calculate_pca)

    samples = pd.read_csv(samples_path, float_precision="round_trip")
    rows = []
    for (fid, d), g in samples.groupby(["function", "dim"]):
        X = g[[f"x{i}" for i in range(1, d + 1)]].reset_index(drop=True)
        y = g["y"].reset_index(drop=True)
        y = (y - y.min()) / (y.max() - y.min())
        np.random.seed(FEATURE_SEED)  # some groups draw random numbers; fixed so reruns agree
        features = {}
        for group in (calculate_ela_meta, calculate_ela_distribution, calculate_ela_level,
                      calculate_pca, calculate_nbc, calculate_dispersion):
            features.update(group(X, y))
        features.update(calculate_information_content(X, y, seed=FEATURE_SEED))
        rows.append({"function": fid, "dim": d, "sample_size": len(g),
                     **{k: v for k, v in features.items() if ".costs_" not in k}})
    pd.DataFrame(rows).to_csv(features_path, index=False)
    print(f"   pflacco: {len(rows[0]) - 3} features for each of {len(rows)} problems")


# ------------------------------------------------------------- step 3: runs
class Budget(Exception):
    """Raised when a run asks for one evaluation more than its budget."""


class Counter:
    """The objective handed to the algorithm: counts every call, stops the run
    at exactly its budget, and keeps the best point's fitness and f - f_opt."""

    def __init__(self, fid, d, budget):
        import ioh

        self.problem = ioh.get_problem(fid, 1, d)
        self.f_opt = self.problem.optimum.y
        self.budget, self.calls = budget, 0
        self.best_error = self.best_fitness = math.inf

    def evaluate(self, x):
        if self.calls >= self.budget:
            raise Budget
        self.calls += 1
        fitness = float(self.problem(np.asarray(x, dtype=float)))
        error = fitness - self.f_opt
        if error < self.best_error:
            self.best_error, self.best_fitness = error, fitness
        # The algorithms minimise f - f_opt. Subtracting the constant f_opt
        # doesn't change how these five algorithms search.
        return error


def budget_of(job):
    _, rule, d, _, _ = job
    return RULES[rule](d, POP_BY_DIM[d])


def run(job):
    from mealpy import FloatVar

    fid, rule, d, alg, seed = job
    pop, budget = POP_BY_DIM[d], budget_of(job)
    module, cls = ALGORITHMS[alg]
    # Enough generations to reach the budget; the counter stops the run at
    # exactly the budget, in the middle of the last generation if needed.
    model = getattr(importlib.import_module(module), cls)(epoch=-(-budget // pop) - 1, pop_size=pop,
                                                          **SETTINGS.get(alg, {}))
    c = Counter(fid, d, budget)
    # Some mealpy code draws from the global generators, not only from the
    # seed given to solve(), so they are reset for every run.
    random.seed(seed)
    np.random.seed(seed)
    start = time.perf_counter()
    try:
        with contextlib.redirect_stdout(io.StringIO()), warnings.catch_warnings():
            warnings.simplefilter("ignore")
            model.solve({"obj_func": c.evaluate, "bounds": FloatVar(lb=(-5.0,) * d, ub=(5.0,) * d),
                         "minmax": "min", "log_to": None}, seed=seed)
    except Budget:
        pass
    return {"function": fid, "dim": d, "rule": rule, "algorithm": alg, "pop": pop, "run": seed + 1,
            "seed": seed, "budget": budget, "evaluations": c.calls, "fitness": c.best_fitness,
            "f_minus_fopt": c.best_error, "seconds": round(time.perf_counter() - start, 3)}


def progress(rows, left, total, start):
    """Runs done so far and an estimate of the time left, from the measured
    speed in each dimension."""
    speed = {}
    for d in POP_BY_DIM:
        done = [r for r in rows if r["dim"] == d]
        if done:
            speed[d] = sum(r["seconds"] for r in done) / sum(r["evaluations"] for r in done)
    slowest = max(speed.values())
    minutes_left = sum(budget_of(j) * speed.get(j[2], slowest) for j in left) / WORKERS / 60
    return (f"   {len(rows):,} of {total:,} runs done ({len(rows) / total:.0%}), "
            f"{(time.perf_counter() - start) / 60:.1f} min so far, about {minutes_left:.0f} min left")


def run_all():
    jobs = [(fid, rule, d, alg, seed) for fid in FUNCTIONS for rule in RULES for d in POP_BY_DIM
            for alg in ALGORITHMS for seed in range(RUNS)]
    jobs.sort(key=lambda j: -budget_of(j) * j[2])  # longest runs first
    rows, start, step = [], time.perf_counter(), max(1, len(jobs) // 20)
    with ProcessPoolExecutor(max_workers=WORKERS) as pool:
        futures = {pool.submit(run, job): job for job in jobs}
        for future in as_completed(futures):
            rows.append(future.result())
            if len(rows) % step == 0 or len(rows) == len(jobs):
                left = [job for f, job in futures.items() if not f.done()]
                print(progress(rows, left, len(jobs), start), flush=True)
    rows.sort(key=lambda r: (r["function"], r["dim"], r["rule"], r["algorithm"], r["run"]))
    return rows, time.perf_counter() - start


# ----------------------------------------------------------- step 4: report
def fmt(value):
    return f"{value:.3g}"


def which_runs(errors, target):
    """'run 4', or 'runs 2, 7, 9' when several runs share the value."""
    runs = [k for k, v in enumerate(errors, 1) if v == target]
    if len(runs) == 1:
        return f"run {runs[0]}"
    more = f" and {len(runs) - 5} more" if len(runs) > 5 else ""
    return "runs " + ", ".join(str(k) for k in runs[:5]) + more


def report(rows, features, wall):
    import ioh

    out = []
    say = out.append
    say("Budget-rule test: problems -> pflacco features -> runs under rules A and B -> results")
    say(f"Functions F{', F'.join(map(str, FUNCTIONS))} (instance 1); dimension: population "
        + ", ".join(f"{d}: {p}" for d, p in POP_BY_DIM.items()) + f"; {RUNS} runs per algorithm and rule")
    say("")
    say(f"1-2. Problems and landscape features ({FEATURE_POINTS} x d Sobol points per problem; "
        "all features are in budget_test_features.csv)")
    say(f"{'problem':28s} | {'f_opt':>8s} | {'points':>6s} | {'quadratic fit':>13s} | {'skewness':>8s} | "
        f"{'nearest-better cor':>18s}")
    for fid in FUNCTIONS:
        for d in POP_BY_DIM:
            p, f = ioh.get_problem(fid, 1, d), features[fid, d]
            say(f"{f'F{fid} {p.meta_data.name}, d = {d}':28s} | {p.optimum.y:8.2f} | {f['sample_size']:>6s} | "
                f"{float(f['ela_meta.quad_w_interact.adj_r2']):13.3f} | {float(f['ela_distr.skewness']):8.3f} | "
                f"{float(f['nbc.nb_fitness.cor']):18.3f}")
    say("")
    say("3-4. Every run: fitness value = f(x) at the best point the run found;")
    say("     f - f_opt = fitness value minus the optimum value (0 is the optimum, lower is better).")
    say("     Run k uses seed k - 1, the same for every algorithm and both rules.")
    for fid in FUNCTIONS:
        for d, pop in POP_BY_DIM.items():
            p = ioh.get_problem(fid, 1, d)
            say("")
            say(f"===== F{fid} {p.meta_data.name}, d = {d}, population {pop}, f_opt = {p.optimum.y:.15g} =====")
            for rule in RULES:
                block = {alg: [r for r in rows if (r["function"], r["dim"], r["rule"], r["algorithm"])
                               == (fid, d, rule, alg)] for alg in ALGORITHMS}
                top = min(r["f_minus_fopt"] for rr in block.values() for r in rr)
                say("")
                say(f"Rule {rule}: {RULES[rule](d, pop):,} evaluations per run")
                for alg, rr in block.items():
                    errors = [r["f_minus_fopt"] for r in rr]
                    say(alg)
                    for r in rr:
                        say(f"    run {r['run']:2d}: fitness value = {r['fitness']:.15g}")
                        say(f"            f - f_opt     = {fmt(r['f_minus_fopt'])}")
                    best = min(errors)
                    say(f"    best {fmt(best)} ({which_runs(errors, best)}), median {fmt(statistics.median(errors))}, "
                        f"worst {fmt(max(errors))}" + ("   <== BEST" if best == top else ""))
                winners = [(alg, [r["f_minus_fopt"] for r in rr]) for alg, rr in block.items()
                           if min(r["f_minus_fopt"] for r in rr) == top]
                fitness = next(r["fitness"] for rr in block.values() for r in rr if r["f_minus_fopt"] == top)
                say(f"Best run under rule {rule[0]}: " + "; ".join(f"{a} {which_runs(e, top)}" for a, e in winners)
                    + f", fitness value {fitness:.15g}, f - f_opt = {fmt(top)}")
    say("")
    for d in POP_BY_DIM:
        rr = [r for r in rows if r["dim"] == d]
        say(f"Speed in d = {d}: {sum(r['seconds'] for r in rr) / sum(r['evaluations'] for r in rr) * 1e6:.0f} "
            "microseconds per evaluation")
    for rule in RULES:
        rr = [r for r in rows if r["rule"] == rule]
        say(f"Rule {rule}: {sum(r['evaluations'] for r in rr):,} evaluations, "
            f"{sum(r['seconds'] for r in rr) / 3600:.2f} CPU hours, every run used exactly its budget: "
            f"{all(r['evaluations'] == r['budget'] for r in rr)}")
    say(f"Wall time of the runs with {WORKERS} workers: {wall / 60:.1f} minutes")
    return out


def main():
    print("1-2. Problems and features")
    write_samples(f"{OUT}_samples.csv")
    subprocess.run([PFLACCO_PYTHON, os.path.abspath(__file__), "--features",
                    f"{OUT}_samples.csv", f"{OUT}_features.csv"], check=True)
    with open(f"{OUT}_features.csv", encoding="utf-8") as fh:
        features = {(int(r["function"]), int(r["dim"])): r for r in csv.DictReader(fh)}

    print(f"3. Runs: {len(FUNCTIONS) * len(POP_BY_DIM) * len(RULES) * len(ALGORITHMS) * RUNS:,} runs "
          f"on {WORKERS} workers")
    rows, wall = run_all()
    with open(f"{OUT}_runs.csv", "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    print("4. Report")
    lines = report(rows, features, wall)
    with open(f"{OUT}_report.txt", "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines[-7:]))
    print(f"Done. Results: {OUT}_report.txt")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--features"]:
        compute_features(sys.argv[2], sys.argv[3])
    else:
        main()
