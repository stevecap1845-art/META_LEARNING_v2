"""Phase 5 reports (rules.md, rules 9, 11 and 12, with the dated entries of
2026-12-07). From the repository root, after the matching run command:

    .venv\\Scripts\\python.exe scripts\\phase5_report.py trial
    .venv\\Scripts\\python.exe scripts\\phase5_report.py train
    .venv\\Scripts\\python.exe scripts\\phase5_report.py train --part 2
    .venv\\Scripts\\python.exe scripts\\phase5_report.py test
    .venv\\Scripts\\python.exe scripts\\phase5_report.py test --part 2

trial: trial_report.txt: each of the 6 trial problems, then every
algorithm's f (the best fitness value the run found) in every run, and the
best algorithm; then the checks, the speed with 15 and with 23 workers, and
the training time worked out from them.
train: the training runs of the four parts, runs_train_part1.csv to
runs_train_part4.csv, the ones found in results/phase5: integrity_train.txt
(every run present once and in its part's file, budgets, seeds, failures,
and the trial's runs repeated identically), performance_train.csv (each
candidate's score on each problem) and training_report.txt: each training
problem with its features, then the results of every candidate on it,
problem after problem; and training_results.txt, the results in the trial
report's form: a summary (the optimum reached, the best algorithms, every
algorithm's average place, the best in each family and dimension), then each
problem and every algorithm's f (median, best and worst run, runs at f_opt),
with the best algorithm, no features. With --part, the same for one part, in
files ending in _partK, as on the computer that runs that part. It may be
run while the training runs go, to see the results so far.
test: the test runs of the four parts (runs_test_partK.csv and
runs_test_bbob_partK.csv), the ones found in results/phase5:
integrity_test.txt, with each part's count, and the score tables
performance_test.csv and performance_test_bbob.csv. With --part, only
integrity_test_partK.txt, as on the computer that runs that part. The test
results stay unopened until Phase 10, so this report shows counts and
failures only, never a score.

Scores follow rule 11 (log10 of f - f_opt, floored at 1e-8; a candidate's
score on a problem is the mean of its runs) and rule 12 (a failed run scores
as the worst run that did not fail on that problem).
"""

import argparse
import collections
import csv
import json
import math
import os
import statistics
import sys
import textwrap
import warnings

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from aad.candidates import CANDIDATES  # noqa: E402
from aad.seeds import run_seed  # noqa: E402
from phase4_problem_report import NAMES, describe  # noqa: E402
from phase5_runs import (FIELDS, OUT_DIR, P4_DIR, PARTS, RUNS, TRIAL_PARTS, budget, part_of,  # noqa: E402
                         part_path, power_check, read_rows, test_sets, train_path, trial_rows)

FLOOR = 1e-8
EXAMPLES = 10   # examples shown per kind of integrity problem
NAME_WIDTH = max(len(c.id) for c in CANDIDATES)


class Runs:
    """Run files read into arrays over (candidate, problem, run), with every
    row checked against rules 4 and 9 on the way. *path* is one file or a
    list of files; *allowed*, if given, maps each file to the problem indices
    that belong in it (a training part's problems)."""

    def __init__(self, path, rows, runs=range(RUNS), budget_of=budget, allowed=None):
        self.path, self.rows, self.runs = path, rows, list(runs)
        shape = (len(CANDIDATES), len(rows), RUNS)
        self.count = np.zeros(shape, np.int16)
        self.failed = np.zeros(shape, bool)
        self.error = np.full(shape, np.nan)        # f - f_opt of runs that did not fail
        self.best_fitness = np.full(shape, np.nan)
        self.evaluations = np.full(shape, -1, np.int64)
        self.seconds = np.full(shape, np.nan)
        self.issues = collections.defaultdict(list)  # kind -> examples
        self.tail = []                               # files whose last line is half written
        self.position = {row["index"]: k for k, row in enumerate(rows)}
        for one in [path] if isinstance(path, str) else path:
            self._read(one, budget_of, None if allowed is None else allowed[one])

    def _read(self, path, budget_of, allowed):
        rows, position = self.rows, self.position
        cand = {c.id: i for i, c in enumerate(CANDIDATES)}
        col = {name: i for i, name in enumerate(FIELDS)}
        if not os.path.exists(path):
            return
        with open(path, newline="", encoding="utf-8") as fh:
            reader = csv.reader(fh)
            header = next(reader, None)
            if header is not None and header != FIELDS:
                raise SystemExit(f"{path}: its columns are not those of phase5_runs.py")
            bad_lines, last = [], 1
            for line, v in enumerate(reader, 2):
                last = line
                if len(v) != len(FIELDS):
                    bad_lines.append(line)
                    continue
                if allowed is not None and v[col["index"]] not in allowed:
                    self.issues["a run in another part's file"].append(f"{os.path.basename(path)}, line {line}")
                    continue
                k, c = position.get(v[col["index"]]), cand.get(v[col["candidate"]])
                if k is None or c is None:
                    self.issues["unknown problem or candidate"].append(f"{os.path.basename(path)}, line {line}")
                    continue
                r, d = int(v[col["run"]]), int(rows[k]["dimension"])
                where = f"{v[col['candidate']]}, run {r}, problem {v[col['index']]}"
                if r not in self.runs or int(v[col["seed"]]) != run_seed(int(v[col["index"]]), r):
                    self.issues["wrong run number or seed"].append(where)
                    continue
                if int(v[col["budget"]]) != budget_of(d) or int(v[col["dimension"]]) != d:
                    self.issues["wrong budget or dimension"].append(where)
                    continue
                self.count[c, k, r] += 1
                if v[col["failure"]]:
                    self.failed[c, k, r] = True
                    continue
                self.error[c, k, r] = float(v[col["f_minus_fopt"]])
                self.best_fitness[c, k, r] = float(v[col["best_fitness"]])
                self.evaluations[c, k, r] = int(v[col["evaluations"]])
                self.seconds[c, k, r] = float(v[col["seconds"]])
                if self.evaluations[c, k, r] != budget_of(d):
                    self.issues["did not use exactly its budget"].append(
                        f"{where}: {self.evaluations[c, k, r]} of {budget_of(d)}")
        if bad_lines and bad_lines[-1] == last:
            self.tail.append(os.path.basename(path))
            bad_lines = bad_lines[:-1]
        for line in bad_lines:
            self.issues["a line with the wrong number of values"].append(f"{os.path.basename(path)}, line {line}")

    @property
    def expected(self):
        mask = np.zeros(self.count.shape, bool)
        mask[:, :, self.runs] = True
        return mask

    def summary(self):
        """(runs present once, present more than once, missing)."""
        expected = self.expected
        return (int(((self.count == 1) & expected).sum()), int((self.count > 1).sum()),
                int(((self.count == 0) & expected).sum()))

    def scores(self):
        """Every run's score (rule 11), failed runs scored as rule 12 says;
        NaN where a run is missing."""
        present = self.count > 0
        with np.errstate(invalid="ignore"):
            score = np.log10(np.maximum(self.error, FLOOR))
        for k in range(len(self.rows)):
            ok = present[:, k, :] & ~self.failed[:, k, :]
            if ok.any():
                block = score[:, k, :]
                block[present[:, k, :] & self.failed[:, k, :]] = block[ok].max()
        return np.where(present, score, np.nan)

    def table(self):
        """Per (candidate, problem): runs, failures, mean, sd, best and worst
        score, and mean seconds per run that did not fail."""
        score = self.scores()
        present = self.count > 0
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)  # all-NaN slices of problems not yet run
            runs = present.sum(axis=2)
            return {"runs": runs,
                    "failures": (present & self.failed).sum(axis=2),
                    "mean": np.nanmean(score, axis=2),
                    "sd": np.where(runs >= 2, np.nanstd(score, axis=2, ddof=1), np.nan),
                    "best": np.nanmin(score, axis=2),
                    "worst": np.nanmax(score, axis=2),
                    "seconds": np.nanmean(np.where(present & ~self.failed, self.seconds, np.nan), axis=2)}


def ranks(values):
    """Competition ranks (1, 2, 2, 4) of *values*, lowest first; NaN last."""
    order = sorted(range(len(values)), key=lambda i: (math.isnan(values[i]), values[i]))
    out, previous = [0] * len(values), None
    for place, i in enumerate(order, 1):
        key = None if math.isnan(values[i]) else round(values[i], 6)
        out[i] = out[order[place - 2]] if place > 1 and key is not None and key == previous else place
        previous = key
    return out


def fmt(value, width, decimals):
    """*value* right-aligned in *width* characters, or "-" if it is missing."""
    value = float(value)
    return "-".rjust(width) if math.isnan(value) else f"{value:{width}.{decimals}f}"


def feature_lines(samples, kept):
    """The kept features of a problem, each the mean over its samples, two per line."""
    cells = []
    for name in kept:
        values = [float(s[name]) for s in samples if s.get(name) not in (None, "", "nan")]
        cells.append(f"{name} = {statistics.fmean(values):.4g}" if values else f"{name} = missing")
    width = max(len(c) for c in cells) + 3
    return ["  " + cells[i].ljust(width) + (cells[i + 1] if i + 1 < len(cells) else "")
            for i in range(0, len(cells), 2)]


def results_lines(runs, table, k, run_label):
    """The results of every candidate on problem *k*, best first."""
    row = runs.rows[k]
    d, index = int(row["dimension"]), int(row["index"])
    n = table["runs"][:, k]
    means = [float(x) for x in table["mean"][:, k]]
    seeds = (run_seed(index, runs.runs[0]), run_seed(index, runs.runs[-1]))
    lines = [f"results : {len(CANDIDATES)} candidates x {run_label} at {budget(d):,} evaluations "
             f"(B - S = 1,950 x d); run seeds {seeds[0]:,} to {seeds[1]:,}"]
    if n.min() < len(runs.runs):
        lines.append(f"          so far: {int(n.min())} to {int(n.max())} of {len(runs.runs)} runs per candidate")
    done = [m for m in means if not math.isnan(m)]
    if done:
        best = min(range(len(means)), key=lambda i: (math.isnan(means[i]), means[i]))
        all_opt = int(sum(1 for i in range(len(CANDIDATES))
                          if n[i] and table["worst"][i, k] <= math.log10(FLOOR) + 1e-9))
        lines.append(f"          best: {CANDIDATES[best].id} ({means[best]:.3f}); median candidate: "
                     f"{statistics.median(done):.3f}; candidates within 1e-8 of f_opt in every run: {all_opt}")
    lines.append(f"  {'rank':>4}  {'candidate':{NAME_WIDTH}s} {'score':>7} {'sd':>6} {'best':>7} {'worst':>7} "
                 f"{'runs':>4} {'fails':>5} {'s/run':>6}")
    rank = ranks(means)
    for i in sorted(range(len(CANDIDATES)), key=lambda i: (rank[i], i)):
        shown = "-" if math.isnan(means[i]) else str(rank[i])
        lines.append(f"  {shown:>4}  {CANDIDATES[i].id:{NAME_WIDTH}s} {fmt(means[i], 7, 3)} "
                     f"{fmt(table['sd'][i, k], 6, 3)} {fmt(table['best'][i, k], 7, 3)} "
                     f"{fmt(table['worst'][i, k], 7, 3)} {int(n[i]):>4} "
                     f"{int(table['failures'][i, k]):>5} {fmt(table['seconds'][i, k], 6, 2)}")
    return lines


def how_it_did(runs, k, i, median):
    """Algorithm *i*'s result on problem *k* in words, for the best lines."""
    present, failed = runs.count[i, k, runs.runs] > 0, runs.failed[i, k, runs.runs]
    done, fails = int(present.sum()), int(failed.sum())
    f_opt = float(runs.rows[k]["f_opt"])
    at_opt = int((present & ~failed & (runs.best_fitness[i, k, runs.runs] == f_opt)).sum())
    of = f"{done} runs" + (" so far" if done < len(runs.runs) else "")
    if at_opt == done:
        words = f"f = f_opt in all {of}"
    elif median == f_opt:
        words = f"median f = f_opt, reached in {at_opt} of {of}"
    else:
        words = f"median f {median:.4e}"
    return words + (f", {fails} failed" if fails else "")


def f_order(runs, k):
    """The algorithms' f on problem *k*, ready to be ordered: (every run's f,
    a failed run counted as the worst f of any run on the problem (rule 12)
    and NaN for a run not done; each algorithm's median and mean of those;
    the algorithms in order of median f, lowest first, a tie going to the
    lower mean f, those with no run last)."""
    present = runs.count[:, k, :] > 0
    ok = present & ~runs.failed[:, k, :]
    f = runs.best_fitness[:, k, :]
    counted = np.where(present & runs.failed[:, k, :], f[ok].max() if ok.any() else np.nan, f)[:, runs.runs]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)  # algorithms with no run yet
        medians, means = np.nanmedian(counted, axis=1), np.nanmean(counted, axis=1)
    order = sorted(range(len(CANDIDATES)),
                   key=lambda i: (1, 0.0, 0.0, i) if math.isnan(medians[i]) else (0, medians[i], means[i], i))
    return counted, medians, means, order


def best_of(order, medians, means):
    """(the algorithms with a result, in order; the best: those level with
    the first in both median and mean f)."""
    ranked = [i for i in order if not math.isnan(medians[i])]
    if not ranked:
        return [], []
    top = ranked[0]
    return ranked, [i for i in ranked if (medians[i], means[i]) == (medians[top], means[top])]


def best_lines(runs, k, medians, means, order):
    """The best algorithm on problem *k*, those level with it sharing the
    place, and the next one, in words."""
    ranked, tied = best_of(order, medians, means)
    if not ranked:
        return []
    top = ranked[0]
    words = how_it_did(runs, k, top, medians[top])
    best = (f"best    : {CANDIDATES[top].id}, {words}" if len(tied) == 1 else
            f"best    : {len(tied)} algorithms tie, each with {words}: " + ", ".join(CANDIDATES[i].id for i in tied))
    lines = textwrap.wrap(best, 120, subsequent_indent=" " * 10, break_long_words=False, break_on_hyphens=False)
    if len(ranked) > len(tied):
        nxt = ranked[len(tied)]
        lines.append(f"next    : {CANDIDATES[nxt].id}, {how_it_did(runs, k, nxt, medians[nxt])}")
    return lines


def places(ranked, medians, means):
    """Each algorithm's place on one problem, 1 = best, from *ranked* (the
    algorithms in order); those level in median and mean f share the average
    of their places."""
    out, j = {}, 0
    while j < len(ranked):
        g, level = j, (medians[ranked[j]], means[ranked[j]])
        while g + 1 < len(ranked) and (medians[ranked[g + 1]], means[ranked[g + 1]]) == level:
            g += 1
        for i in ranked[j:g + 1]:
            out[i] = (j + g) / 2 + 1
        j = g + 1
    return out


def run_f_lines(runs, table, k):
    """Every run's f on problem *k*: one line per algorithm with the best f
    each of its runs found, in order of their median f, lowest first, a tie
    going to the lower mean f; then the best algorithm and the next one. A
    failed run shows "failed" and counts as the worst f of any run on the
    problem (rule 12); a run not done yet shows "-"."""
    row = runs.rows[k]
    present = runs.count[:, k, :] > 0
    ok = present & ~runs.failed[:, k, :]
    f = runs.best_fitness[:, k, :]
    _, medians, means, order = f_order(runs, k)
    lines = [f"results : f, the best value each run found within {budget(row['dimension']):,} evaluations "
             f"(B - S = 1,950 x d); lower is better"]
    if ok.any():
        i, r = np.unravel_index(int(np.nanargmin(np.where(ok, f, np.nan))), f.shape)
        lines.append(f"          lowest f in any run: {f[i, r]:.4e} ({CANDIDATES[i].id}, run {r}); "
                     f"f_opt = {float(row['f_opt']):.4e}")
    lines.append("          algorithms in order of their median f over the runs, lowest first, a tie going to "
                 "the lower mean f;")
    lines.append("          failed = the run failed, and counts as the worst f of any run on this problem "
                 "(rule 12); - = not run yet")
    lines.append(f"  {'algorithm':{NAME_WIDTH}s}" + "".join(f"{'run ' + str(r):>11}" for r in runs.runs)
                 + f"{'median f':>11} {'fails':>5} {'s/run':>6}")
    for i in order:
        cells = ["-".rjust(11) if not present[i, r] else "failed".rjust(11) if runs.failed[i, k, r]
                 else f"{f[i, r]:11.4e}" for r in runs.runs]
        median = "-" if math.isnan(medians[i]) else f"{medians[i]:.4e}"
        lines.append(f"  {CANDIDATES[i].id:{NAME_WIDTH}s}" + "".join(cells)
                     + f"{median:>11} {int(table['failures'][i, k]):>5} {fmt(table['seconds'][i, k], 6, 2)}")
    return lines + best_lines(runs, k, medians, means, order)


def summary_f_lines(runs, table, k):
    """Problem *k*'s results in f, one line per algorithm: the median, best
    and worst f of its runs, how many reached f_opt, its failed runs and
    seconds per run, in the order of f_order; then the best algorithm and
    the next one. An algorithm with no run yet shows "-"."""
    row = runs.rows[k]
    f_opt = float(row["f_opt"])
    ok = (runs.count[:, k, :] > 0) & ~runs.failed[:, k, :]
    f = runs.best_fitness[:, k, :]
    counted, medians, means, order = f_order(runs, k)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)  # algorithms with no run yet
        best, worst = np.nanmin(counted, axis=1), np.nanmax(counted, axis=1)
    at_opt = (ok[:, runs.runs] & (f[:, runs.runs] == f_opt)).sum(axis=1)
    lines = [f"results : f over the {len(runs.runs)} runs, each within {budget(row['dimension']):,} evaluations "
             f"(B - S = 1,950 x d); lower is better"]
    if ok.any():
        i, r = np.unravel_index(int(np.nanargmin(np.where(ok, f, np.nan))), f.shape)
        lines.append(f"          lowest f in any run: {f[i, r]:.4e} ({CANDIDATES[i].id}, run {r}); f_opt = {f_opt:.4e}")
    lines.append(f"  {'algorithm':{NAME_WIDTH}s} {'median f':>11} {'best f':>11} {'worst f':>11} {'at f_opt':>9} "
                 f"{'fails':>5} {'s/run':>6}")
    for i in order:
        if math.isnan(medians[i]):
            values = "".join(f"{'-':>12}" for _ in range(3)) + f"{'-':>10}"
        else:
            values = f" {medians[i]:11.4e} {best[i]:11.4e} {worst[i]:11.4e} {int(at_opt[i]):>9}"
        lines.append(f"  {CANDIDATES[i].id:{NAME_WIDTH}s}{values} {int(table['failures'][i, k]):>5} "
                     f"{fmt(table['seconds'][i, k], 6, 2)}")
    return lines + best_lines(runs, k, medians, means, order)


def problem_f_lines(runs, table, results):
    """Each problem (its makeup, formula, optimum and seeds), then its results
    as *results*(runs, table, k) gives them; no features."""
    lines = []
    for k, row in enumerate(runs.rows):
        index = int(row["index"])
        describe_lines = [line for line in describe(row) if not line.startswith("seeds")]
        seeds = f"seeds   : problem {int(row['seed']):,}; runs {run_seed(index, runs.runs[0]):,} to " \
                f"{run_seed(index, runs.runs[-1]):,} (run r has seed {run_seed(index, 0):,} + r)"
        lines += describe_lines + [seeds] + results(runs, table, k) + [""]
    return lines


def trial_problem_lines(runs, table):
    """The trial report's body: each problem, then every algorithm's f in
    every run; no features."""
    return problem_f_lines(runs, table, run_f_lines)


def summary_lines(runs):
    """The training results at a glance, by the order and the best rule of
    the problem blocks: how often the optimum was reached, which algorithms
    are best on how many problems, every algorithm's average place, and the
    algorithm with the best average place in each family and dimension."""
    dims = ("5", "10", "20")
    n = len(CANDIDATES)
    wins, alone = np.zeros((n, 4), int), np.zeros(n, int)       # columns: all, d = 5, 10, 20
    place_sum, place_n = np.zeros((n, 4)), np.zeros((n, 4))
    cell_sum, cell_n = collections.defaultdict(lambda: np.zeros(n)), collections.defaultdict(lambda: np.zeros(n))
    solved, unreached, shared = collections.Counter(), collections.Counter(), []
    for k, row in enumerate(runs.rows):
        d = row["dimension"]
        slot = 1 + dims.index(d)
        _, medians, means, order = f_order(runs, k)
        ranked, tied = best_of(order, medians, means)
        if not ranked:
            continue
        for i in tied:
            wins[i, 0] += 1
            wins[i, slot] += 1
        if len(tied) == 1:
            alone[tied[0]] += 1
        shared.append(len(tied))
        cell = (int(row["family"]), d)
        for i, p in places(ranked, medians, means).items():
            place_sum[i, [0, slot]] += p
            place_n[i, [0, slot]] += 1
            cell_sum[cell][i] += p
            cell_n[cell][i] += 1
        present = (runs.count[:, k, :] > 0)[:, runs.runs]
        at_opt = present & ~runs.failed[:, k, runs.runs] & (runs.best_fitness[:, k, runs.runs] == float(row["f_opt"]))
        top = ranked[0]  # f_opt in every run it has, none failed
        solved[d] += bool(present[top].any() and (at_opt[top] == present[top]).all())
        unreached[d] += not at_opt.any()
    total = len(runs.rows)
    by_dim = lambda counts: ", ".join(f"d = {d}: {counts[d]:,}" for d in dims)  # noqa: E731
    lines = ["The results at a glance", "",
             f"The optimum: on {sum(solved.values()):,} of the {total:,} problems the best algorithm reached f_opt in "
             f"all its runs ({by_dim(solved)});",
             f"on {sum(unreached.values()):,} no run of any algorithm reached it ({by_dim(unreached)}).",
             f"{int((wins[:, 0] > 0).sum())} of the {n} algorithms are best, alone or level with others, on at least "
             "one problem.",
             f"The best place is held by one algorithm on {sum(s == 1 for s in shared):,} problems, shared by 2 to "
             f"{n // 2} on {sum(1 < s <= n // 2 for s in shared):,}, and by more than half of the {n} on "
             f"{sum(s > n // 2 for s in shared):,}",
             "(easy problems, where nearly all reach f_opt in every run). A shared place counts for each algorithm "
             "in it, so weak",
             "algorithms appear below too; the alone column counts only the problems where an algorithm is the "
             "only best.", "",
             "Best on how many problems (with others level with it, or alone):",
             f"  {'algorithm':{NAME_WIDTH}s} {'best on':>8} {'alone':>6} {'d = 5':>7} {'d = 10':>7} {'d = 20':>7}"]
    for i in sorted(np.flatnonzero(wins[:, 0]), key=lambda i: (-wins[i, 0], -alone[i], i)):
        lines.append(f"  {CANDIDATES[i].id:{NAME_WIDTH}s} {wins[i, 0]:>8,} {alone[i]:>6,} "
                     + " ".join(f"{wins[i, s]:>7,}" for s in (1, 2, 3)))
    with np.errstate(invalid="ignore", divide="ignore"):
        average = place_sum / place_n
    lines += ["", f"Average place over the problems (1 = best of all {n}; algorithms level in median and mean f "
                  "share their places):",
              f"  {'rank':>4}  {'algorithm':{NAME_WIDTH}s} {'all':>7} {'d = 5':>7} {'d = 10':>7} {'d = 20':>7}"]
    by_place = sorted(range(n), key=lambda i: (math.isnan(average[i, 0]), average[i, 0], i))
    for rank, i in enumerate(by_place, 1):
        lines.append(f"  {rank:>4}  {CANDIDATES[i].id:{NAME_WIDTH}s} " + " ".join(fmt(average[i, s], 7, 2)
                                                                             for s in range(4)))
    cells = {}
    for cell, total_place in cell_sum.items():
        with np.errstate(invalid="ignore", divide="ignore"):
            mean_place = np.where(cell_n[cell] > 0, total_place / cell_n[cell], np.inf)
        best = int(np.argmin(mean_place))
        cells[cell] = f"{CANDIDATES[best].id} ({mean_place[best]:.1f})"
    width = max([len(c) for c in cells.values()] + [6])
    families = sorted({cell[0] for cell in cells})
    name_width = max(len(f"F{f} {NAMES[f]}") for f in families) if families else 6
    lines += ["", "Best average place in each family and dimension (over its problems; the place in brackets):",
              (f"  {'family':{name_width}s}  " + "  ".join(f"{'d = ' + d:{width}s}" for d in dims)).rstrip()]
    for f in families:
        lines.append(f"  {f'F{f} {NAMES[f]}':{name_width}s}  "
                     + "  ".join(f"{cells.get((f, d), '-'):{width}s}" for d in dims).rstrip())
    return lines


def problem_report(runs, table, features, kept, run_label):
    """Problem after problem: the problem, its features, then the results."""
    lines = []
    for k, row in enumerate(runs.rows):
        samples = features.get(row["index"], [])
        lines += describe(row)
        lines.append(f"features: the {len(kept)} kept features (rule 10), mean of {len(samples)} samples:")
        lines += feature_lines(samples, kept)
        failed = collections.Counter(part.split(":")[0] for s in samples if s["failure"]
                                     for part in s["failure"].split("; "))
        for group, count in failed.items():
            lines.append(f"  ({group} failed on {count} of {len(samples)} samples; its features are missing there)")
        lines += results_lines(runs, table, k, run_label) + [""]
    return lines


def integrity_lines(runs, name):
    once, twice, missing = runs.summary()
    total = len(CANDIDATES) * len(runs.rows) * len(runs.runs)
    failures = runs.count.astype(bool) & runs.failed
    lines = [f"{name}: {len(CANDIDATES)} candidates x {len(runs.rows):,} problems x {len(runs.runs)} runs "
             f"= {total:,} runs expected",
             f"  present once: {once:,}; more than once: {twice:,}; missing: {missing:,}"]
    for kind, examples in runs.issues.items():
        lines.append(f"  {kind}: {len(examples):,} (e.g. {'; '.join(examples[:EXAMPLES])})")
    if runs.tail:
        lines.append(f"  a half-written last line in {', '.join(runs.tail)} (the run command removes it "
                     "when it starts again)")
    per_candidate = failures.sum(axis=(1, 2))
    lines.append(f"  failed runs (rule 12): {int(per_candidate.sum()):,}" +
                 ("" if not per_candidate.any() else "; " + ", ".join(
                     f"{CANDIDATES[i].id} {int(per_candidate[i])}" for i in np.flatnonzero(per_candidate))))
    complete = missing == 0 and twice == 0 and not runs.issues
    if twice or runs.issues:
        verdict = "PROBLEMS FOUND; see above"
    elif missing:
        verdict = f"every run so far checks out; not complete yet ({missing:,} runs to go)"
    else:
        verdict = "complete, and every run checks out"
    lines.append("  verdict: " + verdict)
    return lines, complete


def part_lines(runs, parts, files):
    """Each part's runs present once, against those it should hold; *files*
    maps each part's run file to its problem indices, in the order of *parts*."""
    expected, lines = runs.expected, []
    for p, (path, indices) in zip(parts, files.items()):
        ks = sorted(runs.position[i] for i in indices)
        once = int(((runs.count[:, ks, :] == 1) & expected[:, ks, :]).sum())
        lines.append(f"  part {p}, {os.path.basename(path)}{'' if os.path.exists(path) else ' (not here yet)'}: "
                     f"{once:,} of {len(CANDIDATES) * len(ks) * len(runs.runs):,} runs")
    return lines


def write_table(path, runs, table):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["set", "index", "dimension", "family", "fold", "candidate", "runs", "failures",
                         "mean_score", "sd_score", "best_score", "worst_score", "mean_seconds"])
        for k, row in enumerate(runs.rows):
            for i, cand in enumerate(CANDIDATES):
                values = [table[key][i, k] for key in ("mean", "sd", "best", "worst")]
                writer.writerow([row["set"], row["index"], row["dimension"], row["family"], row["fold"],
                                 cand.id, int(table["runs"][i, k]), int(table["failures"][i, k])]
                                + ["" if math.isnan(x) else round(float(x), 6) for x in values]
                                + ["" if math.isnan(table["seconds"][i, k]) else round(float(table["seconds"][i, k]), 3)])


def load_features():
    by_index = collections.defaultdict(list)
    for s in read_rows(os.path.join(P4_DIR, "features_train.csv")):
        by_index[s["index"]].append(s)
    with open(os.path.join(P4_DIR, "features_kept.json"), encoding="utf-8") as fh:
        kept = json.load(fh)["kept"]
    return by_index, kept


def trial_estimate(runs, parts):
    """Training time from the trial, for each part's number of workers: the
    mean seconds per run of each candidate in each dimension, times the
    training runs (480 problems per dimension x 30 runs), divided by how many
    runs went on at once in that part (seconds of runs / wall seconds)."""
    out = []
    dims = np.array([int(row["dimension"]) for row in runs.rows])
    for number, (part_runs, _) in enumerate(TRIAL_PARTS, 1):
        sessions = [p for p in parts if int(p["part"]) == number]
        if not sessions:
            continue
        wall = sum(float(p["wall_seconds"]) for p in sessions)
        run_seconds = sum(float(p["run_seconds"]) for p in sessions)
        written = sum(int(p["runs_written"]) for p in sessions)
        workers = int(sessions[-1]["workers"])
        seconds = runs.seconds[:, :, list(part_runs)]
        cpu = 0.0
        for d in (5, 10, 20):
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)
                mean = np.nanmean(seconds[:, dims == d, :].reshape(len(CANDIDATES), -1), axis=1)
            mean = np.where(np.isnan(mean), np.nanmean(mean), mean)
            cpu += float(mean.sum()) * 480 * RUNS
        at_once = run_seconds / wall if wall else float("nan")
        out.append({"part": number, "workers": workers, "runs": written, "wall": wall,
                    "per_hour": written / wall * 3600 if wall else float("nan"), "at_once": at_once,
                    "cpu_hours": cpu / 3600, "days": cpu / at_once / 86400 if at_once else float("nan")})
    return out


def report_trial(out_dir):
    rows = trial_rows()
    runs = Runs(os.path.join(out_dir, "trial_runs.csv"), rows, runs=range(10))
    table = runs.table()
    lines = ["Phase 5 trial (rules.md, rules 8 and 9): all 92 candidates on 6 training problems, runs 0 to 9,",
             "runs 0 to 4 on 15 workers and runs 5 to 9 on 23. The training runs repeat these runs exactly.",
             "f is the best fitness value a run found within its budget; f_opt is the problem's optimum",
             "value, so f - f_opt is how far the run stayed from the optimum. Lower is better.",
             "Below each problem's table: the best algorithm, the one with the lowest median f (a tie goes",
             "to the lower mean f; algorithms equal in both share the place), then the next one.", ""]
    lines += trial_problem_lines(runs, table)
    checks, complete = integrity_lines(runs, "Checks of the trial runs")
    lines += ["", "Checks"] + checks
    parts_path = os.path.join(out_dir, "trial_parts.csv")
    parts = read_rows(parts_path) if os.path.exists(parts_path) else []
    speed = ["Speed, and the training time worked out from it (1,440 problems x 30 runs)"]
    for e in trial_estimate(runs, parts):
        speed.append(f"  part {e['part']}, {e['workers']} workers: {e['runs']:,} runs in {e['wall'] / 60:.1f} min, "
                     f"{e['per_hour']:,.0f} runs per hour, {e['at_once']:.1f} runs going at once on average")
        speed.append(f"    training: about {e['cpu_hours']:,.0f} hours of runs, so about {e['days']:.1f} days "
                     f"with {e['workers']} workers")
    if not parts:
        speed.append("  no timing yet (trial_parts.csv is written when a part ends)")
    lines += [""] + speed
    path = os.path.join(out_dir, "trial_report.txt")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(checks + [""] + speed))
    print(f"written: {path}")


def report_train(out_dir, part=None):
    """The training runs: the four parts' files together (those found so far),
    or one part only, as on the computer that runs it."""
    parts = [part] if part else list(range(1, PARTS + 1))
    rows = [r for r in read_rows(os.path.join(P4_DIR, "problems_train.csv")) if part_of(r) in parts]
    files = {train_path(out_dir, p): {r["index"] for r in rows if part_of(r) == p} for p in parts}
    runs = Runs(list(files), rows, allowed=files)
    table = runs.table()
    checks, complete = integrity_lines(runs, f"Training runs, part {part} of {PARTS}" if part
                                       else f"Training runs, all {PARTS} parts")
    checks[2:2] = part_lines(runs, parts, files)
    trial_path = os.path.join(out_dir, "trial_runs.csv")
    k_of = {row["index"]: k for k, row in enumerate(rows)}
    if os.path.exists(trial_path) and all(row["index"] in k_of for row in trial_rows()):
        trial = Runs(trial_path, trial_rows(), runs=range(10))
        pairs = same = 0
        differ = []
        for kt, row in enumerate(trial.rows):
            k = k_of[row["index"]]
            both = (trial.count[:, kt, :10] == 1) & (runs.count[:, k, :10] == 1)
            for i, r in zip(*np.nonzero(both)):
                pairs += 1
                a = (trial.failed[i, kt, r], trial.error[i, kt, r], trial.evaluations[i, kt, r], trial.best_fitness[i, kt, r])
                b = (runs.failed[i, k, r], runs.error[i, k, r], runs.evaluations[i, k, r], runs.best_fitness[i, k, r])
                if all(x == y or (isinstance(x, float) and math.isnan(x) and math.isnan(y)) for x, y in zip(a, b)):
                    same += 1
                else:
                    differ.append(f"{CANDIDATES[i].id}, run {r}, problem {row['index']}")
        checks.append(f"  trial runs repeated in the training runs: {pairs:,} so far, identical: {same:,}"
                      + (f"; DIFFERENT: {'; '.join(differ[:EXAMPLES])}" if differ else ""))
    suffix = f"_part{part}" if part else ""
    write_table(os.path.join(out_dir, f"performance_train{suffix}.csv"), runs, table)
    with open(os.path.join(out_dir, f"integrity_train{suffix}.txt"), "w", encoding="utf-8") as fh:
        fh.write("Phase 5: integrity of the training runs (rules.md, rules 4, 8, 9 and 12)\n"
                 + "\n".join(checks) + "\n")
    features, kept = load_features()
    lines = ["Phase 5: the training problems and the results on them (rules.md, rules 8, 11 and 12)"
             + (f"; part {part} of {PARTS}" if part else ""),
             "Each problem: its makeup, formula, optimum and seeds; its 32 kept features (mean of its",
             "10 samples, Phase 4); then every candidate's results over its runs, best first.",
             "Scores: log10(f - f_opt), floored at 1e-8 (rule 11); lower is better, -8 is the optimum;",
             "a failed run scores as the worst run on that problem that did not fail (rule 12).",
             "score = mean over the runs; sd, best and worst = over the runs; s/run = seconds per run.",
             ""] + checks + [""]
    lines += problem_report(runs, table, features, kept, "30 runs")
    with open(os.path.join(out_dir, f"training_report{suffix}.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    results = ["Phase 5: the training results, problem by problem (rules.md, rules 8 and 12)"
               + (f"; part {part} of {PARTS}" if part else ""),
               f"All {len(CANDIDATES)} candidates on the training problems, {len(runs.runs)} runs each, at the budget "
               "B - S = 1,950 x d.",
               "f is the best fitness value a run found within its budget; f_opt is the problem's optimum value, so",
               "f - f_opt is how far the run stayed from the optimum. Lower is better.",
               "For each algorithm on a problem: the median f of its runs, its best and worst run, how many of its",
               "runs reached f_opt (at f_opt), its failed runs and its seconds per run; a failed run counts as the",
               "worst f of any run on the problem (rule 12). The algorithms are in order of their median f, lowest",
               "first, a tie going to the lower mean f; the best is the first, and those level with it in both share",
               "its place. Phase 6 picks the single best solver from the rule 11 scores in performance_train.csv,",
               "which can order close algorithms differently.", ""] + checks + ["", ""]
    results += summary_lines(runs) + ["", ""] + problem_f_lines(runs, table, summary_f_lines)
    with open(os.path.join(out_dir, f"training_results{suffix}.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(results) + "\n")
    print("\n".join(checks))
    print(f"written: integrity_train{suffix}.txt, performance_train{suffix}.csv, training_report{suffix}.txt, "
          f"training_results{suffix}.txt")


def report_test(out_dir, part=None):
    """The test runs: the four parts' files together (those found so far), or
    one part only, as on the computer that runs it. Counts and failures only,
    never a score: the test results stay unopened until Phase 10. With the
    four parts together, the score tables are written too, for Phase 10."""
    per_family = power_check(out_dir)
    parts = [part] if part else list(range(1, PARTS + 1))
    labels = {"runs_test": f"MA-BBOB test, {per_family} per family", "runs_test_bbob": "BBOB test, instance 2"}
    lines = ["Phase 5: integrity of the test runs (rules.md, rules 4, 8, 9 and 12). The test results stay",
             "unopened until Phase 10: counts and failures only, no score.", ""]
    written = []
    for name, rows in test_sets(per_family):
        rows = [r for r in rows if part_of(r) in parts]
        files = {part_path(out_dir, name, p): {r["index"] for r in rows if part_of(r) == p} for p in parts}
        runs = Runs(list(files), rows, allowed=files)
        checks, _ = integrity_lines(runs, labels[name] + (f", part {part} of {PARTS}" if part
                                                          else f", all {PARTS} parts"))
        checks[2:2] = part_lines(runs, parts, files)
        lines += checks + [""]
        if part is None:
            table = name.replace("runs_", "performance_") + ".csv"
            write_table(os.path.join(out_dir, table), runs, runs.table())
            written.append(table)
    integrity = f"integrity_test{f'_part{part}' if part else ''}.txt"
    with open(os.path.join(out_dir, integrity), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))
    print("written: " + ", ".join([integrity] + written))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Phase 5 reports: trial, train or test")
    parser.add_argument("which", choices=("trial", "train", "test"))
    parser.add_argument("--part", type=int, choices=range(1, PARTS + 1),
                        help="train and test: report this part alone, as on the computer that runs it")
    args = parser.parse_args(argv)
    if args.part and args.which == "trial":
        parser.error("--part goes with train and test only")
    if args.which == "train":
        report_train(OUT_DIR, args.part)
    elif args.which == "test":
        report_test(OUT_DIR, args.part)
    else:
        report_trial(OUT_DIR)


if __name__ == "__main__":
    main()
