"""Phase 3 pilot report: what the owner set the screening rule from
(rules.md, rule 13), the screening rule applied, the timing and the Phase 5
cost estimate.

Reads results/phase3/pilot_runs.csv and writes, in results/phase3:
pilot_report.txt, screening.json, timing.csv and cost_estimate.txt. Run from
the repository root after scripts/phase3_pilot.py:

    .venv\\Scripts\\python.exe scripts\\phase3_report.py
"""

import csv
import itertools
import json
import os
import statistics
import sys
from collections import Counter, defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from aad.candidates import CANDIDATES, RANDOM_SEARCH  # noqa: E402
from aad.scoring import run_scores  # noqa: E402
from aad.screening import screen  # noqa: E402

DIMENSIONS = (5, 10, 20)
WORKERS = 15
# Phase 5 with rule 6's problems and rule 8's proposal (10 development, 30 test runs)
DEV_RUNS, TEST_RUNS = 4_800, 3_600      # per candidate and dimension: 480 x 10, 120 x 30
BBOB_CHECK_RUNS = 24 * 30               # the sealed BBOB test set, instance 2
MABBOB_EXTRA = {5: 21e-6, 10: 36e-6, 20: 72e-6}  # MA-BBOB's extra seconds per evaluation (2026-12-04)


def load(path):
    with open(path, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        for k in ("function", "dimension", "run", "budget", "evaluations"):
            r[k] = int(r[k])
        for k in ("f_minus_fopt", "seconds"):
            r[k] = float(r[k])
        r["failure"] = r["failure"] or None
    return rows


def scored(rows):
    """Each run's score, with failed runs scored as rule 12 says, per problem."""
    by_problem = defaultdict(list)
    for r in rows:
        by_problem[r["function"], r["dimension"]].append(r)
    for problem_rows in by_problem.values():
        for r, s in zip(problem_rows, run_scores(problem_rows)):
            r["score"] = s
    return by_problem


def medians(by_problem):
    """Median score of every candidate (and random search) on every problem."""
    out = defaultdict(dict)
    for problem, problem_rows in by_problem.items():
        per = defaultdict(list)
        for r in problem_rows:
            per[r["candidate"]].append(r["score"])
        for cid, scores in per.items():
            out[cid][problem] = statistics.median(scores)
    return out


def report(rows):
    by_problem = scored(rows)
    med = medians(by_problem)
    problems = sorted(by_problem)
    ids = [c.id for c in CANDIDATES if c.id in med]
    ref = med[RANDOM_SEARCH.id]
    out = []
    say = out.append
    say("Phase 3 screening pilot: report for the screening decision (rules.md, rule 13)")
    say(f"{len(ids)} candidates and random search; 24 BBOB functions (ioh, instance 1) x d = 5, 10, 20 "
        f"= {len(problems)} problems; 5 runs each, budget 1,950 x d; {len(rows):,} runs")
    say("Score = log10(f - f_opt), floored at 1e-8: lower is better, -8 is the optimum (rule 11).")

    failed = defaultdict(list)
    for r in rows:
        if r["failure"]:
            failed[r["candidate"]].append(r)
    say("")
    say("1. Failures (rule 12: recorded, scored as the worst successful run on that problem)")
    if not failed:
        say("   none")
    for cid, fr in sorted(failed.items()):
        say(f"   {cid}: {len(fr)} runs, e.g. F{fr[0]['function']} d={fr[0]['dimension']}: {fr[0]['failure']}")

    best = {p: min(med[c][p] for c in ids) for p in problems}
    beats = {c: {d: sum(med[c][p] < ref[p] for p in problems if p[1] == d) for d in DIMENSIONS} for c in ids}
    best_on = {c: sum(med[c][p] == best[p] for p in problems) for c in ids}
    mean = {c: {d: statistics.fmean(med[c][p] for p in problems if p[1] == d) for d in DIMENSIONS} for c in ids}
    say("")
    say("2. Each candidate against random search (median score per problem, 5 runs)")
    say("   beats RS = problems where its median is lower than random search's, of 24 per dimension")
    say("   best on = problems where its median is the lowest of all candidates (ties count for each)")
    say("   mean = mean of its median scores over the 24 functions")
    say(f"   {'candidate':36s} {'beats RS d5/d10/d20':>20s} {'total':>6s} {'best on':>8s}   "
        f"{'mean d5':>8s} {'d10':>7s} {'d20':>7s}")
    rs_mean = {d: statistics.fmean(ref[p] for p in problems if p[1] == d) for d in DIMENSIONS}
    say(f"   {'random search (reference)':36s} {'':>20s} {'':>6s} {'':>8s}   "
        f"{rs_mean[5]:8.2f} {rs_mean[10]:7.2f} {rs_mean[20]:7.2f}")
    for c in sorted(ids, key=lambda c: (sum(beats[c].values()), -sum(mean[c].values()))):
        b = beats[c]
        say(f"   {c:36s} {b[5]:>8d} / {b[10]:>2d} / {b[20]:>2d} {sum(b.values()):>6d} {best_on[c]:>8d}   "
            f"{mean[c][5]:8.2f} {mean[c][10]:7.2f} {mean[c][20]:7.2f}")
    never = [c for c in ids if sum(beats[c].values()) == 0]
    say(f"   Beat random search on no problem: {len(never)} ({', '.join(never) or 'none'})")
    say(f"   Best on at least one problem: {sum(1 for c in ids if best_on[c])} of {len(ids)} candidates")

    say("")
    say("3. Near-duplicates: pairs whose medians differ by less than 0.1 on every problem")
    pairs = [(a, b) for a, b in itertools.combinations(ids, 2)
             if all(abs(med[a][p] - med[b][p]) < 0.1 for p in problems)]
    say("   " + ("; ".join(f"{a} and {b}" for a, b in pairs) if pairs else "none"))

    say("")
    say("4. Spread between the 5 seeds: standard deviation of the run scores of one candidate on one problem")
    for d in DIMENSIONS:
        sds = []
        for p in problems:
            if p[1] != d:
                continue
            per = defaultdict(list)
            for r in by_problem[p]:
                per[r["candidate"]].append(r["score"])
            sds += [statistics.stdev(s) for c, s in per.items() if c != RANDOM_SEARCH.id]
        sds.sort()
        say(f"   d = {d:2d}: median {statistics.median(sds):.2f}, 90th percentile {sds[int(0.9 * len(sds))]:.2f}, "
            f"largest {sds[-1]:.2f} (log10 units)")
    return out


def timing(rows):
    """Seconds per run and microseconds per evaluation, per candidate and dimension."""
    acc = defaultdict(lambda: [0.0, 0, 0])
    for r in rows:
        a = acc[r["candidate"], r["dimension"]]
        a[0] += r["seconds"]
        a[1] += r["evaluations"]
        a[2] += 1
    return {k: (s / n, s / e) for k, (s, e, n) in acc.items()}


def cost(times, ids):
    """Phase 5's CPU hours for the candidates *ids*, from their pilot speeds."""
    total = 0.0
    for c in ids:
        for d in DIMENSIONS:
            per_eval = times[c, d][1]
            evaluations = 1950 * d
            total += (DEV_RUNS + TEST_RUNS) * evaluations * (per_eval + MABBOB_EXTRA[d])
            total += BBOB_CHECK_RUNS * evaluations * per_eval
    return total / 3600


def main(runs_path=None, out_dir=None):
    out_dir = out_dir or os.path.join(ROOT, "results", "phase3")
    rows = load(runs_path or os.path.join(out_dir, "pilot_runs.csv"))
    lines = report(rows)
    times = timing(rows)
    ids = [c.id for c in CANDIDATES if (c.id, 5) in times]
    with open(os.path.join(out_dir, "timing.csv"), "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["candidate", "dimension", "seconds_per_run", "microseconds_per_evaluation"])
        for c in ids + [RANDOM_SEARCH.id]:
            for d in DIMENSIONS:
                if (c, d) in times:
                    writer.writerow([c, d, round(times[c, d][0], 3), round(times[c, d][1] * 1e6, 1)])
    med = medians(scored(rows))
    failures = Counter(r["candidate"] for r in rows if r["failure"])
    kept, dropped = screen(ids, med, med[RANDOM_SEARCH.id], failures)
    with open(os.path.join(out_dir, "screening.json"), "w", encoding="utf-8") as fh:
        json.dump({"rule": "rules.md, rule 13, set on 2026-12-05 after the pilot: dropped if any run "
                           "fails or its median beats random search's on none of the 72 problems; of two "
                           "candidates within 0.1 of each other on every problem, the first listed is kept",
                   "problems": len(med[RANDOM_SEARCH.id]), "kept": kept, "dropped": dropped}, fh, indent=1)
    kept_ids = [k["candidate"] for k in kept]
    hours = cost(times, kept_ids)
    cost_lines = [
        "Phase 5 cost estimate from the pilot's speeds (plain BBOB), with MA-BBOB's extra cost per "
        "evaluation added for the MA-BBOB problems (rule 6), measured 2026-12-04",
        f"Candidates: the {len(kept_ids)} kept by the screening rule (rule 13; {len(dropped)} dropped); "
        "budget 1,950 x d; 480 development problems x 10 runs and 120 test problems x 30 runs per dimension "
        "(rules 6 and 8 proposals), plus the sealed BBOB test set (24 functions, instance 2) x 30 runs",
        f"CPU hours: {hours:,.0f}; on {WORKERS} workers: {hours / WORKERS / 24:.1f} days",
        "Not included: the SBS's own runs at the full budget (one candidate) and the feature samples.",
    ]
    slow = sorted(ids, key=lambda c: -times[c, 20][1])[:5]
    lines += ["", "5. Time per evaluation (all of it in results/phase3/timing.csv)"]
    for d in DIMENSIONS:
        lines.append(f"   d = {d:2d}: mean over candidates "
                     f"{statistics.fmean(times[c, d][1] for c in ids) * 1e6:.0f} microseconds")
    lines.append("   slowest in d = 20: " + ", ".join(f"{c} {times[c, 20][1] * 1e6:.0f}" for c in slow))
    lines += ["", "6. " + cost_lines[2] + " (details in cost_estimate.txt)"]
    with open(os.path.join(out_dir, "cost_estimate.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(cost_lines) + "\n")
    with open(os.path.join(out_dir, "pilot_report.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
