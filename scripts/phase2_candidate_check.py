"""Phase 2 candidate check: every one of the 92 candidates on ioh's F1 and F15
(instance 1) in d = 5 and 20, at its full budget of 2,000 × d evaluations,
twice with the same seed. Checks that each run uses exactly its budget,
evaluates no point outside [-5, 5]^d, does not fail, and repeats exactly.

These are checks of the code, not study data. Run from the repository root:

    .venv\\Scripts\\python.exe scripts\\phase2_candidate_check.py

Writes results/phase2/candidate_check.csv (one row per candidate, function
and dimension) and results/phase2/candidate_check.txt (the summary).
"""

import csv
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import ioh

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from aad.candidates import CANDIDATES  # noqa: E402
from aad.runner import run_candidate  # noqa: E402
from aad.seeds import run_seed  # noqa: E402

OUT = os.path.join(ROOT, "results", "phase2")
PROBLEMS = [(1, 5), (15, 5), (1, 20), (15, 20)]  # (function, dimension)
WORKERS = 15
BY_ID = {c.id: c for c in CANDIDATES}


def check(job):
    candidate_id, fid, d = job
    budget = 2000 * d
    seed = run_seed(PROBLEMS.index((fid, d)), 0)
    runs = [run_candidate(BY_ID[candidate_id], ioh.get_problem(fid, 1, d), budget, seed)
            for _ in range(2)]
    first, again = ({k: v for k, v in r.items() if k != "seconds"} for r in runs)
    return {
        "candidate": candidate_id, "function": fid, "dimension": d, "budget": budget,
        "seed": seed, "evaluations": runs[0]["evaluations"],
        "exact_budget": runs[0]["evaluations"] == budget,
        "identical_rerun": first == again, "outside": runs[0]["outside"],
        "failure": runs[0]["failure"] or "", "restarts": runs[0]["restarts"],
        "f_minus_fopt": runs[0]["f_minus_fopt"], "seconds": runs[0]["seconds"],
    }


def summary(rows, wall):
    lines = [f"Phase 2 candidate check: {len(CANDIDATES)} candidates x ioh F1 and F15 (instance 1) "
             f"x d = 5 and 20, budget 2,000 x d, each run twice with the same seed",
             f"Rows: {len(rows)}"]
    for label, ok in (("used exactly its budget", lambda r: r["exact_budget"]),
                      ("repeated exactly", lambda r: r["identical_rerun"]),
                      ("no point outside [-5, 5]^d", lambda r: r["outside"] == 0),
                      ("no failure", lambda r: not r["failure"])):
        bad = [f"{r['candidate']} F{r['function']} d={r['dimension']}" for r in rows if not ok(r)]
        lines.append(f"{label}: {len(rows) - len(bad)} of {len(rows)}"
                     + (f"; not: {', '.join(bad)}" if bad else ""))
    cmaes = [r["restarts"] for r in rows if r["candidate"] == "CMAES"]
    lines.append(f"pycma restarts per run: {min(cmaes)} to {max(cmaes)}")
    slowest = sorted(rows, key=lambda r: -r["seconds"])[:5]
    lines.append("Slowest runs: " + ", ".join(
        f"{r['candidate']} F{r['function']} d={r['dimension']} {r['seconds']:.1f} s" for r in slowest))
    cpu = 2 * sum(r["seconds"] for r in rows)
    lines.append(f"CPU time for both runs: {cpu / 60:.1f} minutes; wall time with {WORKERS} workers: "
                 f"{wall / 60:.1f} minutes")
    return lines


def main():
    jobs = [(c.id, fid, d) for c in CANDIDATES for fid, d in PROBLEMS]
    jobs.sort(key=lambda j: -j[2])  # longest runs first
    start = time.perf_counter()
    with ProcessPoolExecutor(max_workers=WORKERS) as pool:
        rows = list(pool.map(check, jobs))
    wall = time.perf_counter() - start
    rows.sort(key=lambda r: ([c.id for c in CANDIDATES].index(r["candidate"]), r["dimension"],
                             r["function"]))
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "candidate_check.csv"), "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    lines = summary(rows, wall)
    with open(os.path.join(OUT, "candidate_check.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
