"""
scripts/phase5_power_check.py
-----------------------------
Phase 5's power check (rules.md, rule 17; its method set with the owner on
2026-12-18), from the training runs only, before any test run. From the
repository root, after `phase5_report.py train`:

    .venv\\Scripts\\python.exe scripts\\phase5_power_check.py

Rule 14's final test compares two methods by their family scores (a
family's mean score over its test problems in the three dimensions), with a
two-sided Wilcoxon signed-rank test on the 24 paired family scores at Holm's
strictest level, 0.05 / 3. Would it find a true difference of 0.25, the
smallest worth finding, at least 80% of the time with 5 MA-BBOB test
problems per family and dimension, or are all 10 needed?

The methods do not exist yet, so pairs of candidates stand in for them: the
45 pairs among the 10 candidates with the best mean score over the 1,440
training problems. For one pair, the score difference on each training
problem is split into its family's part (the mean of the differences in
each dimension, the three dimensions weighted equally, as in a family score)
and what is left in each problem. The family parts keep their spread and are
shifted so that their median is 0.25. A simulated test set draws n of the 20
leftover differences of each family and dimension, with replacement and
scaled by sqrt(20 / 19) so that their spread is not understated; a family's
value is its part plus the mean of its 3n draws, and the test is run on the
24 values. Power is the share of 2,000 simulated test sets in which the test
finds the difference, for n = 5 and n = 10. If the median power over the 45
pairs is below 80% with n = 5, the test runs use all 10 test problems per
family and dimension.

For context only, not for the decision, the report adds the power with the
same 0.25 in every family, the pairs' spread between problems kept and the
spread between families left out: what the number of test problems alone
does.

Writes results/phase5/power_check.txt, and power_check.json, whose
per_family (5 or 10) the test runs read.
"""

import csv
import datetime
import itertools
import json
import math
import os
import statistics
import sys

import numpy as np
from scipy import stats

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from aad.candidates import CANDIDATES  # noqa: E402

OUT_DIR = os.path.join(ROOT, "results", "phase5")
DIFFERENCE = 0.25        # rule 14: the smallest difference worth finding
ALPHA = 0.05 / 3         # rule 14: Holm's strictest level over the three tests
TARGET = 0.80            # rule 17: the power wanted
TOP = 10                 # the best candidates, whose 45 pairs stand in for the two methods
SIMULATIONS = 2000
SIZES = (5, 10)          # MA-BBOB test problems per family and dimension
SEED = 17
DIMENSIONS = ("5", "10", "20")
FAMILIES = [str(f) for f in range(1, 25)]
PER_CELL = 20            # training problems per family and dimension


def read_table(path):
    """The candidates, the problems (index, family, dimension) and each
    candidate's score on each problem (rule 11, failed runs as rule 12 says),
    from the training score table."""
    with open(path, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    candidates = list(dict.fromkeys(r["candidate"] for r in rows))
    problems = list(dict.fromkeys((r["index"], r["family"], r["dimension"]) for r in rows))
    score = {(r["candidate"], r["index"]): r["mean_score"] for r in rows}
    if len(candidates) != len(CANDIDATES) or len(problems) != len(FAMILIES) * len(DIMENSIONS) * PER_CELL \
            or len(score) != len(candidates) * len(problems) or "" in score.values():
        raise SystemExit(f"{path} is not complete: run phase5_report.py train once every training run is in")
    return candidates, problems, np.array([[float(score[c, p[0]]) for p in problems] for c in candidates])


def cells_of(problems):
    """For each family, 1 to 24, the columns of its problems in each dimension."""
    cells = [[[j for j, p in enumerate(problems) if p[1:] == (f, d)] for d in DIMENSIONS] for f in FAMILIES]
    if any(len(cell) != PER_CELL for family in cells for cell in family):
        raise SystemExit(f"every family should have {PER_CELL} training problems in each dimension")
    return cells


def spreads(diff, cells):
    """(standard deviation of the family parts, pooled standard deviation of
    what is left in each problem) of one pair's differences *diff*."""
    parts = [np.mean([diff[c].mean() for c in family]) for family in cells]
    left = np.concatenate([diff[c] - diff[c].mean() for family in cells for c in family])
    cells_count = len(cells) * len(cells[0])
    return float(np.std(parts, ddof=1)), float(math.sqrt((left ** 2).sum() / (left.size - cells_count)))


def power(diff, cells, n, rng, simulations=SIMULATIONS):
    """The share of simulated test sets, n problems per family and dimension,
    in which rule 14's test finds the difference; *diff* is one pair's score
    difference on every training problem, *cells* the columns of each family
    and dimension."""
    parts = np.array([np.mean([diff[c].mean() for c in family]) for family in cells])
    parts = parts - np.median(parts) + DIFFERENCE
    values = np.empty((simulations, len(cells)))
    for f, family in enumerate(cells):
        draws = [rng.choice((diff[c] - diff[c].mean()) * math.sqrt(len(c) / (len(c) - 1)), size=(simulations, n))
                 for c in family]
        values[:, f] = parts[f] + np.concatenate(draws, axis=1).mean(axis=1)
    return float((stats.wilcoxon(values, axis=1).pvalue < ALPHA).mean())


def main(out_dir=OUT_DIR):
    candidates, problems, scores = read_table(os.path.join(out_dir, "performance_train.csv"))
    cells = cells_of(problems)
    mean = scores.mean(axis=1)
    top = sorted(range(len(candidates)), key=lambda i: mean[i])[:TOP]
    rng = np.random.default_rng(SEED)
    pairs = []
    for a, b in itertools.combinations(top, 2):
        diff = scores[a] - scores[b]
        pairs.append((a, b, *spreads(diff, cells), *(power(diff, cells, n, rng) for n in SIZES)))
    median = {n: statistics.median(p[4 + k] for p in pairs) for k, n in enumerate(SIZES)}
    per_family = SIZES[0] if median[SIZES[0]] >= TARGET else SIZES[1]
    today = datetime.date.today().isoformat()

    # context only: the same difference in every family, the spread between problems kept
    same, rng = {n: [] for n in SIZES}, np.random.default_rng(SEED)
    for a, b in itertools.combinations(top, 2):
        diff = scores[a] - scores[b]
        flat = diff.copy()
        for family in cells:
            for c in family:
                flat[c] = diff[c] - diff[c].mean() + DIFFERENCE
        for n in SIZES:
            same[n].append(power(flat, cells, n, rng))

    width = max(len(candidates[i]) for i in top) * 2 + 4
    lines = ["Phase 5: the power check (rules.md, rule 17; its method set with the owner on 2026-12-18)",
             f"Worked out on {today} from the training score table (performance_train.csv), before any test run.",
             "",
             "Question: would rule 14's test, a two-sided Wilcoxon signed-rank test on the 24 paired family",
             f"scores at Holm's strictest level 0.05/3, find a true difference of {DIFFERENCE} at least "
             f"{TARGET:.0%} of the time",
             f"with {SIZES[0]} MA-BBOB test problems per family and dimension, or are all {SIZES[1]} needed?",
             "",
             f"Stand-ins for the two methods: the {len(pairs)} pairs among the {TOP} candidates with the best mean "
             "score over the",
             f"{len(problems):,} training problems. Each pair's score differences keep their spread between "
             "families and between",
             f"problems; the family parts are shifted to a median of {DIFFERENCE}; {SIMULATIONS:,} simulated test "
             f"sets per pair and size (seed {SEED}).",
             "Power = the share of simulated test sets in which the test finds the difference.",
             "",
             f"The {TOP} candidates with the best mean score (rule 11; lower is better):"]
    lines += [f"  {rank:>2}  {candidates[i]:{width // 2}s} {mean[i]:8.3f}" for rank, i in enumerate(top, 1)]
    lines += ["",
              "Spread of the pair's score differences: between families (standard deviation of the 24 family "
              "parts) and",
              "between problems of one family and dimension (pooled standard deviation of what is left).",
              f"  {'pair':{width}s} {'between':>8} {'between':>8} {'power with':>11} {'power with':>11}",
              f"  {'':{width}s} {'families':>8} {'problems':>8} {f'{SIZES[0]} per fam.':>11} "
              f"{f'{SIZES[1]} per fam.':>11}"]
    for a, b, family_sd, problem_sd, p5, p10 in pairs:
        lines.append(f"  {candidates[a] + ' vs ' + candidates[b]:{width}s} {family_sd:8.3f} {problem_sd:8.3f} "
                     f"{p5:11.3f} {p10:11.3f}")
    lines.append(f"  {f'median over the {len(pairs)} pairs':{width}s} {'':8s} {'':8s} "
                 f"{median[SIZES[0]]:11.3f} {median[SIZES[1]]:11.3f}")
    verdict = "reaches" if per_family == SIZES[0] else "is below"
    lines += ["",
              f"Decision: the median power with {SIZES[0]} test problems per family and dimension is "
              f"{median[SIZES[0]]:.3f}, which {verdict}",
              f"{TARGET:.2f}, so the test runs use {per_family} MA-BBOB test problems per family and dimension "
              f"({per_family * len(FAMILIES) * len(DIMENSIONS)} problems), plus the 72 BBOB test problems."]
    if median[SIZES[1]] < TARGET:
        lines.append(f"With {SIZES[1]} the median power is {median[SIZES[1]]:.3f}, also below {TARGET:.2f}: "
                     "rule 17 allows no more, and the write-up reports it.")
    wide = sum(p[2] >= 2 * DIFFERENCE for p in pairs)
    lines += ["",
              "Why the power is so low: two fixed candidates differ much more from one family to another (the "
              "spread",
              f"between families above is {2 * DIFFERENCE} or more for {wide} of the {len(pairs)} pairs) than the "
              f"{DIFFERENCE} looked for, so a test over 24 families cannot pick out",
              f"a median difference of {DIFFERENCE} from it, however many test problems there are. Where the "
              "family differences lean",
              "the other way, less noise only holds the test there, which is why some pairs do slightly worse "
              f"with {SIZES[1]}.",
              "",
              f"For context, not for the decision: with the same {DIFFERENCE} in every family (each pair's "
              "spread between problems",
              "kept, the spread between families left out), what the number of test problems alone does:"]
    for n in SIZES:
        values = sorted(same[n])
        lines.append(f"  {n:>2} per family: median power {statistics.median(values):.3f}, lowest {values[0]:.3f}, "
                     f"{sum(v >= TARGET for v in values)} of {len(values)} pairs at {TARGET:.2f} or more")
    with open(os.path.join(out_dir, "power_check.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    with open(os.path.join(out_dir, "power_check.json"), "w", encoding="utf-8") as fh:
        json.dump({"per_family": per_family, "decided": today,
                   "median_power": {str(n): round(median[n], 4) for n in SIZES},
                   "median_power_same_difference_in_every_family": {
                       str(n): round(statistics.median(same[n]), 4) for n in SIZES},
                   "target": TARGET, "difference": DIFFERENCE, "alpha": ALPHA, "pairs": len(pairs),
                   "candidates": [candidates[i] for i in top], "simulations": SIMULATIONS, "seed": SEED},
                  fh, indent=2)
        fh.write("\n")
    print("\n".join(lines))
    print("written: power_check.txt, power_check.json")


if __name__ == "__main__":
    main()
