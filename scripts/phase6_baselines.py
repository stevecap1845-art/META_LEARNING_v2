"""Phase 6: the baselines (rules.md, rules 4, 7, 8, 9, 11 and 12; the Phase 6
plan, decided 2026-12-21). From the repository root:

    .venv\\Scripts\\python.exe scripts\\phase6_baselines.py runs
    .venv\\Scripts\\python.exe scripts\\phase6_baselines.py report

runs: the SBS's own runs at the full budget B = 2,000 x d (rule 4). The SBS
of each fold is chosen as rule 7 says, from Phase 5's training scores: the
candidate with the lowest mean score over the training problems of the
other three folds (rule 11). It runs 30 times (rule 8), with rule 9's seeds,
on its fold's training problems, then on its fold's test problems: the
MA-BBOB test problems the power check sets, and the BBOB test problems. The
runs go to results/phase6/runs_sbs_train.csv, runs_sbs_test.csv and
runs_sbs_test_bbob.csv through Phase 5's runner, so a stopped job carries on
with the same command; every process asks Windows for full speed, the
computer is kept awake, and all logical processors but one are used unless
--workers says otherwise. The test runs stay unopened until Phase 10.
report: integrity_sbs.txt (the SBS's runs checked; on the test problems,
counts and failures only); performance_sbs_train.csv and the sealed
performance_sbs_test.csv and performance_sbs_test_bbob.csv (the SBS's score
on each problem); baselines.json and baselines_report.txt: the SBS of each
fold, the VBS, random choice and the gap between SBS and VBS, overall, by
fold, by dimension and by family.
"""

import argparse
import csv
import json
import math
import os
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import phase5_runs as p5  # noqa: E402
from aad.candidates import CANDIDATES  # noqa: E402
from aad.scoring import gap_closed, random_choice_score, scaled_rank  # noqa: E402
from phase4_problem_report import NAMES  # noqa: E402
from phase5_report import Runs  # noqa: E402

OUT_DIR = os.path.join(ROOT, "results", "phase6")
P5_DIR = p5.OUT_DIR
FULL = 2000      # B = 2,000 x d (rule 3); the SBS spends nothing on features, so its runs get all of B (rule 4)
FAR = 0.25       # rule 14: the smallest difference worth finding
SETS = (("runs_sbs_train", "training"), ("runs_sbs_test", "test, MA-BBOB"), ("runs_sbs_test_bbob", "test, BBOB"))
TABLE_FIELDS = ["set", "index", "dimension", "family", "fold", "candidate", "runs", "failures", "mean_score",
                "sd_score", "best_score", "worst_score", "mean_seconds"]


def full_budget(dimension) -> int:
    """B = 2,000 x d, the SBS's budget (rules 3 and 4)."""
    return FULL * int(dimension)


# ---------------------------------------------------------------- choosing the SBS

def read_train_scores(path):
    """Phase 5's training scores at B - S (rule 11, failures as rule 12 says):
    (the problems in the table's order, each with its set, index, dimension,
    family and fold; the scores, candidates in CANDIDATES order x problems)."""
    with open(path, newline="", encoding="utf-8") as fh:
        table = list(csv.DictReader(fh))
    problems, seen = [], set()
    for r in table:
        if r["index"] not in seen:
            seen.add(r["index"])
            problems.append({k: r[k] for k in ("set", "index", "dimension", "family", "fold")})
    score = {(r["candidate"], r["index"]): r["mean_score"] for r in table}
    if len(score) != len(CANDIDATES) * len(problems) or "" in score.values():
        raise SystemExit(f"{path} is not complete: every candidate needs a score on every training problem")
    return problems, np.array([[float(score[c.id, p["index"]]) for p in problems] for c in CANDIDATES])


def choose_sbs(scores, folds):
    """The SBS of each fold (rules 7 and 11): the candidate with the lowest
    mean score over the problems of the other three folds, a tie going to the
    first in the list; and, for description, the SBS over all problems.
    *folds* holds each problem's fold. Returns ({fold: candidate position},
    candidate position)."""
    folds = np.asarray(folds)
    by_fold = {k: int(np.argmin(scores[:, folds != k].mean(axis=1))) for k in sorted(set(folds.tolist()))}
    return by_fold, int(np.argmin(scores.mean(axis=1)))


# ---------------------------------------------------------------- the SBS's runs at B

class SbsLayout(p5.Layout):
    """The SBS's runs: on each problem, only the SBS of its fold, *chosen*
    giving it (a candidate position) problem by problem."""

    def __init__(self, rows, runs, chosen, budget_of=full_budget):
        super().__init__(rows, runs, candidates=sorted(set(chosen)), budget_of=budget_of)
        self.chosen = list(chosen)

    def jobs(self):
        order = sorted(range(len(self.rows)), key=lambda k: -self.dims[k])
        for r in self.runs:
            for k in order:
                c = self.chosen[k]
                if not self.done[c, k, r]:
                    yield c, self.rows[k]["index"], r, self.budget_of(self.rows[k]["dimension"])

    def _missing(self):
        mask = np.array([[c == chosen for chosen in self.chosen] for c in self.candidates])
        return super()._missing() * mask

    def mark(self, row):
        k, c = self.position.get(row["index"]), self.cand_position.get(row["candidate"])
        if k is not None and c is not None and c != self.chosen[k]:
            raise ValueError(f"{row['candidate']} on problem {row['index']} is not the SBS of its fold")
        super().mark(row)


def sbs_sets(by_fold, p5_dir=P5_DIR):
    """The three sets the SBS runs on, as (run file name, label, problems, the
    SBS of each problem): the training problems, then the MA-BBOB test
    problems the power check sets, then the BBOB test problems."""
    train = p5.read_rows(os.path.join(p5.P4_DIR, "problems_train.csv"))
    (_, mabbob), (_, bbob) = p5.test_sets(p5.power_check(p5_dir))
    return [(name, label, rows, [by_fold[r["fold"]] for r in rows])
            for (name, label), rows in zip(SETS, (train, mabbob, bbob))]


def run_sbs(out_dir, workers, log, p5_dir=P5_DIR):
    """The SBS's runs at B on the training problems, then on the test problems."""
    problems, scores = read_train_scores(os.path.join(p5_dir, "performance_train.csv"))
    by_fold, _ = choose_sbs(scores, [p["fold"] for p in problems])
    log("the SBS of each fold, chosen on the other three folds' training problems (rule 7): "
        + "; ".join(f"fold {k}: {CANDIDATES[c].id}" for k, c in by_fold.items()))
    for name, label, rows, chosen in sbs_sets(by_fold, p5_dir):
        p5.execute(SbsLayout(rows, range(p5.RUNS), chosen), os.path.join(out_dir, name + ".csv"), workers,
                   f"SBS at B, {label}", log=log)


# ---------------------------------------------------------------- reading the SBS's runs

def sbs_runs(path, rows, chosen, label, runs=range(p5.RUNS), budget_of=full_budget):
    """The SBS's runs in *path*, read and checked: (the Runs, the integrity
    lines, whether complete, the SBS's score on each problem: the mean of its
    run scores (rules 11 and 12), NaN where not all its runs are in)."""
    found = Runs(path, rows, runs=runs, budget_of=budget_of)
    k = np.arange(len(rows))
    cols = found.runs
    count = found.count[chosen, k][:, cols]
    once, missing = int((count == 1).sum()), int((count == 0).sum())
    twice = int((found.count > 1).sum())
    others = int(found.count.sum() - found.count[chosen, k].sum())
    failures = int((found.failed[chosen, k][:, cols] & (count > 0)).sum())
    lines = [f"{label} ({os.path.basename(path)}): {len(rows):,} problems x {len(cols)} runs = "
             f"{len(rows) * len(cols):,} runs of the SBS expected",
             f"  present once: {once:,}; more than once: {twice:,}; missing: {missing:,}"]
    if others:
        lines.append(f"  runs of a candidate that is not the problem's SBS: {others:,}")
    for kind, examples in found.issues.items():
        lines.append(f"  {kind}: {len(examples):,} (e.g. {'; '.join(examples[:10])})")
    if found.tail:
        lines.append(f"  a half-written last line in {', '.join(found.tail)} (the run command removes it when it "
                     "starts again)")
    lines.append(f"  failed runs (rule 12): {failures:,}")
    complete = missing == 0 and twice == 0 and others == 0 and not found.issues
    if twice or others or found.issues:
        verdict = "PROBLEMS FOUND; see above"
    elif missing:
        verdict = f"every run so far checks out; not complete yet ({missing:,} runs to go)"
    else:
        verdict = "complete, and every run checks out"
    lines.append("  verdict: " + verdict)
    with np.errstate(invalid="ignore"):
        scores = found.scores()[chosen, k][:, cols]
    return found, lines, complete, scores.mean(axis=1)  # NaN where a run is missing


def write_sbs_table(path, found, chosen):
    """The SBS's score on each problem, one row per problem, with the columns
    of Phase 5's score tables."""
    table = found.table()
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(TABLE_FIELDS)
        for k, row in enumerate(found.rows):
            c = chosen[k]
            values = [table[key][c, k] for key in ("mean", "sd", "best", "worst", "seconds")]
            writer.writerow([row["set"], row["index"], row["dimension"], row["family"], row["fold"],
                             CANDIDATES[c].id, int(table["runs"][c, k]), int(table["failures"][c, k])]
                            + ["" if math.isnan(x) else round(float(x), 6) for x in values])


def same_runs_at_two_budgets(sbs, chosen, p5_dir=P5_DIR):
    """Each SBS run at B against the same run (same seed) at B - S in Phase 5:
    (runs compared, ended worse at B, ended the same, ended better), or None
    if Phase 5's training run files are not here. Training problems only."""
    rows = sbs.rows
    files = {p5.train_path(p5_dir, p): {r["index"] for r in rows if p5.part_of(r) == p}
             for p in range(1, p5.PARTS + 1)}
    if not all(os.path.exists(f) for f in files):
        return None
    before = Runs(list(files), rows, allowed=files)
    k = np.arange(len(rows))
    cols = sbs.runs
    ok = lambda r: (r.count[chosen, k][:, cols] == 1) & ~r.failed[chosen, k][:, cols]  # noqa: E731
    both = ok(sbs) & ok(before)
    f_b, f_minus = sbs.best_fitness[chosen, k][:, cols][both], before.best_fitness[chosen, k][:, cols][both]
    return int(both.sum()), int((f_b > f_minus).sum()), int((f_b == f_minus).sum()), int((f_b < f_minus).sum())


# ---------------------------------------------------------------- the baselines

def baselines(scores, sbs_b, chosen):
    """Per training problem: the VBS (its lowest candidate score, at B - S),
    random choice (the mean of all candidates' scores), the SBS's score at
    B - S and at B, and the scaled rank of the SBS's candidate among all
    candidates (rule 11). *scores*: candidates x problems at B - S; *sbs_b*:
    the SBS's score at B on each problem, NaN where not all its runs are in;
    *chosen*: the SBS of each problem."""
    k = np.arange(scores.shape[1])
    return {"vbs": scores.min(axis=0),
            "random": np.array([random_choice_score(scores[:, j]) for j in k]),
            "sbs_minus": scores[chosen, k],
            "sbs_b": np.asarray(sbs_b, float),
            "rank": np.array([scaled_rank(scores[:, j], chosen[j]) for j in k])}


def summary(base, mask):
    """The baselines averaged over the problems in *mask*. The numbers at B use
    only the problems whose SBS runs at B are all in."""
    m = mask & ~np.isnan(base["sbs_b"])
    mean = lambda x, w: float(np.mean(x[w])) if w.any() else math.nan  # noqa: E731
    out = {"problems": int(mask.sum()), "with_sbs_runs_at_b": int(m.sum()),
           "vbs": mean(base["vbs"], mask), "random": mean(base["random"], mask),
           "sbs_b_minus_s": mean(base["sbs_minus"], mask),
           "gap_b_minus_s": mean(base["sbs_minus"] - base["vbs"], mask),
           "sbs_scaled_rank": mean(base["rank"], mask),
           "sbs_b": math.nan, "gap": math.nan, "sbs_far_behind": math.nan,
           "random_closes": math.nan, "sbs_b_minus_s_closes": math.nan}
    if m.any():
        out.update({"sbs_b": mean(base["sbs_b"], m), "gap": mean(base["sbs_b"] - base["vbs"], m),
                    "sbs_far_behind": mean((base["sbs_b"] - base["vbs"] >= FAR).astype(float), m),
                    "random_closes": gap_closed(base["random"][m], base["sbs_b"][m], base["vbs"][m]),
                    "sbs_b_minus_s_closes": gap_closed(base["sbs_minus"][m], base["sbs_b"][m], base["vbs"][m])})
    return out


def groups(problems):
    """The groups the baselines are summed up over: all problems, each fold,
    each dimension and each family, as (name, mask)."""
    fold = np.array([p["fold"] for p in problems])
    dim = np.array([p["dimension"] for p in problems])
    family = np.array([int(p["family"]) for p in problems])
    out = [("all", np.ones(len(problems), bool))]
    out += [(f"fold {k}", fold == k) for k in sorted(set(fold.tolist()))]
    out += [(f"d = {d}", dim == d) for d in sorted(set(dim.tolist()), key=int)]
    out += [(f"F{f} {NAMES[f]}", family == f) for f in sorted(set(family.tolist()))]
    return out


def clean(value):
    """A number for JSON: rounded, and None for NaN."""
    if isinstance(value, float):
        return None if math.isnan(value) else round(value, 6)
    return value


# ---------------------------------------------------------------- the report

def report(out_dir=OUT_DIR, p5_dir=P5_DIR, runs=range(p5.RUNS), budget_of=full_budget):
    """integrity_sbs.txt, the SBS's score tables, baselines.json and
    baselines_report.txt; see the module's description."""
    problems, scores = read_train_scores(os.path.join(p5_dir, "performance_train.csv"))
    by_fold, overall = choose_sbs(scores, [p["fold"] for p in problems])
    by_index = {r["index"]: r for r in p5.read_rows(os.path.join(p5.P4_DIR, "problems_train.csv"))}
    rows = [by_index[p["index"]] for p in problems]
    chosen = [by_fold[p["fold"]] for p in problems]
    sbs, checks, complete, sbs_b = sbs_runs(os.path.join(out_dir, "runs_sbs_train.csv"), rows, chosen,
                                            "Training problems", runs, budget_of)
    write_sbs_table(os.path.join(out_dir, "performance_sbs_train.csv"), sbs, chosen)
    written = ["integrity_sbs.txt", "performance_sbs_train.csv"]
    for (name, label), (_, test_rows) in zip(SETS[1:], p5.test_sets(p5.power_check(p5_dir))):
        test_chosen = [by_fold[r["fold"]] for r in test_rows]
        found, lines, _, _ = sbs_runs(os.path.join(out_dir, name + ".csv"), test_rows, test_chosen,
                                      label[0].upper() + label[1:] + " problems", runs, budget_of)
        checks += [""] + lines
        table = name.replace("runs_", "performance_") + ".csv"
        write_sbs_table(os.path.join(out_dir, table), found, test_chosen)  # sealed until Phase 10
        written.append(table)
    paired = same_runs_at_two_budgets(sbs, chosen, p5_dir)
    if paired is None:
        checks += ["", "Phase 5's training run files are not here, so the SBS's runs at B were not compared "
                       "with the same runs at B - S."]
    elif paired[0] == 0:
        checks += ["", "Same seed, two budgets: no SBS run at B is in yet to compare with the same run at B - S."]
    else:
        compared, worse, same, better = paired
        checks += ["", f"Same seed, two budgets: of {compared:,} SBS runs at B compared with the same run at B - S "
                       f"in Phase 5, {better:,} ended better at B, {same:,} the same and {worse:,} worse."]
    with open(os.path.join(out_dir, "integrity_sbs.txt"), "w", encoding="utf-8") as fh:
        fh.write("Phase 6: integrity of the SBS's runs at B (rules.md, rules 4, 8, 9 and 12)\n\n"
                 + "\n".join(checks) + "\n")

    base = baselines(scores, sbs_b, chosen)
    summed = [(name, summary(base, mask)) for name, mask in groups(problems)]
    result = {"sbs": {"by_fold": {k: CANDIDATES[c].id for k, c in by_fold.items()},
                      "over_all_problems": CANDIDATES[overall].id},
              "budgets": {"sbs": "B = 2,000 x d", "vbs_and_random_choice": "B - S = 1,950 x d, Phase 5's runs"},
              "sbs_runs_at_b_complete": complete,
              "same_runs_at_two_budgets": None if paired is None else dict(
                  zip(("compared", "worse_at_b", "same", "better_at_b"), paired)),
              "summary": {name: {key: clean(value) for key, value in s.items()} for name, s in summed},
              "problems": [{"index": p["index"], "dimension": int(p["dimension"]), "family": int(p["family"]),
                            "fold": p["fold"], "sbs": CANDIDATES[chosen[j]].id,
                            "sbs_b": clean(float(base["sbs_b"][j])),
                            "sbs_b_minus_s": clean(float(base["sbs_minus"][j])),
                            "vbs": clean(float(base["vbs"][j])),
                            "vbs_candidates": [CANDIDATES[i].id for i in np.flatnonzero(scores[:, j] == base["vbs"][j])],
                            "random": clean(float(base["random"][j])),
                            "sbs_scaled_rank": clean(float(base["rank"][j]))}
                           for j, p in enumerate(problems)]}
    with open(os.path.join(out_dir, "baselines.json"), "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=1)
        fh.write("\n")
    written.append("baselines.json")

    with open(os.path.join(out_dir, "baselines_report.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(report_lines(problems, by_fold, overall, checks, summed, complete)) + "\n")
    written.append("baselines_report.txt")
    print("\n".join(checks))
    print("written: " + ", ".join(written))


def report_lines(problems, by_fold, overall, checks, summed, complete):
    """baselines_report.txt, line by line."""
    lines = ["Phase 6: the baselines, on the training problems (rules.md, rules 4, 7, 11 and 14)", "",
             "Scores are rule 11's: log10 of f - f_opt, floored at 1e-8, the mean over a candidate's 30 runs;",
             "lower is better, and -8 is the optimum. 0.25 is the smallest difference worth finding (rule 14),",
             "a factor of about 1.8 in the distance to the optimum.",
             "- SBS, the single best solver: for each fold, the candidate with the best mean score on the other",
             "  three folds' training problems (rule 7). It uses no features, so its own runs get the full budget",
             "  B = 2,000 x d (rule 4), with the same seeds as Phase 5's runs (rule 9).",
             "- VBS, the virtual best solver: the best candidate on each problem, the ceiling. Its runs are",
             "  Phase 5's, at B - S = 1,950 x d, as for any method that spends S = 50 x d evaluations on the",
             "  features.",
             "- Random choice: the mean score of all 92 candidates on a problem, what a random pick gets on",
             "  average; Phase 5's runs at B - S too, 2.5% fewer evaluations than a pick without features gets.",
             "- The gap: the SBS's score at B minus the VBS's, averaged over the problems. It is what the",
             "  meta-learner and the LLM try to close. The share of the gap a method closes is 1 for the VBS,",
             "  0 for the SBS, and below 0 for a method worse than the SBS.", "",
             "The SBS of each fold"]
    for k, c in by_fold.items():
        families = sorted({int(p["family"]) for p in problems if p["fold"] == k})
        lines.append(f"  fold {k} ({', '.join(f'F{f}' for f in families)}): {CANDIDATES[c].id}")
    lines += [f"  over all {len(problems):,} training problems, for description: {CANDIDATES[overall].id}", "",
              "Checks of the SBS's runs at B; on the test problems, counts and failures only (unopened until "
              "Phase 10)"] + ["  " + line if line else "" for line in checks]
    lines += ["", "The baselines, averaged over the problems of each group"]
    if not complete:
        lines.append("  The SBS's runs at B are not all in yet: the columns at B use only the problems whose 30 "
                     "runs are all in.")
    width = max(len(name) for name, _ in summed)
    lines += [f"  {'':{width}s} {'':>8} {'SBS':>7} {'SBS':>7} {'':>7} {'':>7} {'':>7} {'gap':>7} {'SBS':>7} "
              f"{'random':>7} {'SBS':>7}",
              f"  {'group':{width}s} {'problems':>8} {'at B':>7} {'at B-S':>7} {'VBS':>7} {'random':>7} "
              f"{'gap':>7} {'at B-S':>7} {'behind':>7} {'closes':>7} {'rank':>7}"]
    for name, s in summed:
        far = "-" if math.isnan(s["sbs_far_behind"]) else f"{s['sbs_far_behind']:.0%}"
        lines.append(f"  {name:{width}s} {s['problems']:>8,} {fmt(s['sbs_b'], 7, 3)} {fmt(s['sbs_b_minus_s'], 7, 3)} "
                     f"{fmt(s['vbs'], 7, 3)} {fmt(s['random'], 7, 3)} {fmt(s['gap'], 7, 3)} "
                     f"{fmt(s['gap_b_minus_s'], 7, 3)} {far:>7} {fmt(s['random_closes'], 7, 2)} "
                     f"{fmt(s['sbs_scaled_rank'], 7, 3)}")
        if name in ("all", "fold 4", "d = 20"):
            lines.append("")
    lines += ["SBS behind: the share of problems where the SBS at B is 0.25 or more behind the VBS. random closes:",
              "the share of the gap random choice closes. SBS rank: the mean scaled rank of the SBS's candidate among",
              "all 92 at B - S, 0 the best and 1 the worst (rule 11)."]
    return lines


def fmt(value, width, decimals):
    """*value* right-aligned in *width* characters, or "-" if it is missing."""
    value = float(value)
    return "-".rjust(width) if math.isnan(value) else f"{value:{width}.{decimals}f}"


# ---------------------------------------------------------------- the command

def main(argv=None):
    parser = argparse.ArgumentParser(description="Phase 6: the SBS's runs at B, and the baselines' report")
    parser.add_argument("which", choices=("runs", "report"))
    parser.add_argument("--workers", type=int,
                        help="runs: worker processes; all logical processors but one if not given")
    args = parser.parse_args(argv)
    if args.which == "report" and args.workers is not None:
        parser.error("--workers goes with runs only")
    os.makedirs(OUT_DIR, exist_ok=True)
    if args.which == "report":
        report(OUT_DIR)
        return
    most = max(1, (os.cpu_count() or 2) - 1)
    workers = most if args.workers is None else args.workers
    if not 1 <= workers <= most:
        raise SystemExit(f"--workers must be from 1 to {most} on this computer")
    log_path = os.path.join(OUT_DIR, "runs_sbs.log")

    def log(line):
        stamped = f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {line}"
        print(stamped, flush=True)
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(stamped + "\n")

    with p5.keep_awake(), p5.no_quick_edit():
        about, advice = p5.machine()
        log(f"{about}; {workers} workers")
        if advice:
            log(advice)
        if not p5.full_speed():
            log("Windows did not take the request to run at full speed: the runs may take twice as long "
                "while this window is not in front")
        try:
            run_sbs(OUT_DIR, workers, log)
        except KeyboardInterrupt:
            log("stopped by Ctrl+C; every run written so far is kept. Run the same command to go on.")


if __name__ == "__main__":
    main()
