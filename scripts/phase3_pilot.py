"""Phase 3 screening pilot (rules.md, rule 13): all 92 candidates and random
search on the 24 BBOB functions from ioh, instance 1, in d = 5, 10 and 20,
5 runs each, with budget B - S = 1,950 x d.

Each finished run is written at once to results/phase3/pilot_runs.csv. Run it
again after an interruption and it skips the runs already written. Run from
the repository root (about 1.5 hours on 15 workers; it prints its progress):

    .venv\\Scripts\\python.exe scripts\\phase3_pilot.py
"""

import csv
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

import ioh

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from aad.candidates import CANDIDATES, RANDOM_SEARCH  # noqa: E402
from aad.runner import run_candidate  # noqa: E402
from aad.seeds import run_seed  # noqa: E402

OUT = os.path.join(ROOT, "results", "phase3", "pilot_runs.csv")
FUNCTIONS = range(1, 25)
DIMENSIONS = (5, 10, 20)
INSTANCE = 1
RUNS = 5
WORKERS = 15
BY_ID = {c.id: c for c in CANDIDATES + (RANDOM_SEARCH,)}
CHECKPOINTS = [f"best_at_{5 * k}pct" for k in range(1, 21)]
FIELDS = (["candidate", "function", "dimension", "instance", "problem_index", "run", "seed",
           "budget", "evaluations", "best_fitness", "f_minus_fopt", "seconds", "restarts",
           "outside", "failure"] + CHECKPOINTS)


def budget(d):
    return 1950 * d


def problem_index(fid, d):
    """The 72 pilot problems take indices 0 to 71 (rule 9)."""
    return DIMENSIONS.index(d) * len(FUNCTIONS) + fid - 1


def run_one(job):
    candidate_id, fid, d, run = job
    p = problem_index(fid, d)
    seed = run_seed(p, run)
    record = run_candidate(BY_ID[candidate_id], ioh.get_problem(fid, INSTANCE, d), budget(d), seed)
    row = {"candidate": candidate_id, "function": fid, "dimension": d, "instance": INSTANCE,
           "problem_index": p, "run": run, "seed": seed}
    row.update({k: record[k] for k in ("budget", "evaluations", "best_fitness", "f_minus_fopt",
                                       "seconds", "restarts", "outside")})
    row["failure"] = record["failure"] or ""
    row.update(zip(CHECKPOINTS, record["checkpoints"]))
    return row


def done_jobs(path):
    if not os.path.exists(path):
        return set()
    with open(path, encoding="utf-8") as fh:
        return {(r["candidate"], int(r["function"]), int(r["dimension"]), int(r["run"]))
                for r in csv.DictReader(fh)}


def main(candidate_ids=None, out=OUT, workers=WORKERS):
    ids = candidate_ids or [c.id for c in CANDIDATES] + [RANDOM_SEARCH.id]
    jobs = [(c, fid, d, r) for c in ids for d in DIMENSIONS for fid in FUNCTIONS for r in range(RUNS)]
    done = done_jobs(out)
    todo = [j for j in jobs if j not in done]
    todo.sort(key=lambda j: -j[2])  # d = 20 first, so the short runs fill the end
    print(f"{len(jobs):,} runs in the pilot, {len(done & set(jobs)):,} already written, "
          f"{len(todo):,} to run on {workers} workers", flush=True)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    new_file = not os.path.exists(out)
    seconds = {d: [0.0, 0] for d in DIMENSIONS}  # time and count of finished runs, per dimension
    start, step = time.perf_counter(), max(1, len(todo) // 50)
    with open(out, "a", newline="", encoding="utf-8") as fh, \
            ProcessPoolExecutor(max_workers=workers) as pool:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        if new_file:
            writer.writeheader()
        futures = [pool.submit(run_one, job) for job in todo]
        for n, future in enumerate(as_completed(futures), 1):
            row = future.result()
            writer.writerow(row)
            fh.flush()
            seconds[row["dimension"]][0] += row["seconds"]
            seconds[row["dimension"]][1] += 1
            if n % step == 0 or n == len(todo):
                left = sum(1 for f in futures if not f.done())
                mean = {d: s / c for d, (s, c) in seconds.items() if c}
                pending = [j for j, f in zip(todo, futures) if not f.done()]
                cpu_left = sum(mean.get(j[2], max(mean.values())) for j in pending)
                print(f"  {n:,} of {len(todo):,} runs done, {(time.perf_counter() - start) / 60:.0f} min so far, "
                      f"about {cpu_left / workers / 60:.0f} min left ({left:,} runs)", flush=True)
    print(f"Done in {(time.perf_counter() - start) / 60:.1f} minutes. Runs: {out}")


if __name__ == "__main__":
    main()
