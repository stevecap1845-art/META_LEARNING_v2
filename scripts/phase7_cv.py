"""Phase 7: the surrogate and the meta-learner, tried on the training problems
(rules.md, rules 4, 7, 10, 11 and 14; the Phase 7 plan, decided 2026-12-24).
From the repository root:

    .venv\\Scripts\\python.exe scripts\\phase7_cv.py cv
    .venv\\Scripts\\python.exe scripts\\phase7_cv.py report

cv: the surrogate, leaving one fold out at a time (rule 7). For each backend
(random forest, Gaussian process), fold and candidate, one model learns the
candidate's score from the 32 kept features of the other three folds' 1,080
training problems and predicts the fold's own 360: 736 models in all. The
features are those of each problem's first sample, a missing one filled as
rule 10 says. Writes results/phase7/cv_predictions.csv: for every training
problem and candidate, each backend's predicted score and its uncertainty.
Every finished model is kept at once, so a stopped job carries on with the
same command.
report: the meta-learner's three variants (aad/selector.py) with both
backends, scored on those predictions as rule 11 says, against the SBS at
the full budget and the VBS (Phase 6); the race from the 5% marks of Phase
5's stored runs. Whether the uncertainty is higher where the pick is wrong
(RQ2b). The choice of one backend and one variant, by the plan's rule. Writes
cv_results.json and cv_report.txt.

Nothing here reads a test file.
"""

import argparse
import csv
import json
import os
import platform
import sys
import time
import warnings
from collections import Counter
from importlib.metadata import version

os.environ["OPENBLAS_NUM_THREADS"] = "1"  # before numpy loads: with its own threads every worker takes 1.6 GB

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.stats import rankdata  # noqa: E402
from sklearn.ensemble import RandomForestClassifier  # noqa: E402
from sklearn.exceptions import ConvergenceWarning  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402
from threadpoolctl import threadpool_limits  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import phase5_runs as p5  # noqa: E402
import phase6_baselines as p6  # noqa: E402
from aad.candidates import CANDIDATES  # noqa: E402
from aad.scoring import FLOOR, candidate_score, gap_closed, run_score, scaled_rank  # noqa: E402
from aad.selector import MARGIN, RACERS, fill_missing, race, race_end, racers, sbs_unless, top_pick  # noqa: E402
from aad.surrogate_model import SurrogateModel  # noqa: E402

OUT_DIR = os.path.join(ROOT, "results", "phase7")
KINDS = ("rf", "gp")  # the simpler and quicker one first
VARIANTS = ("top pick", "SBS unless", "race")  # the simplest first
METHODS = tuple((kind, variant) for kind in KINDS for variant in VARIANTS)
CLOSE = 0.01     # mean scores less than this apart: the simpler method is chosen
FAR = p6.FAR     # 0.25, rule 14's smallest difference worth finding
RESAMPLES, RESAMPLING_SEED = 2000, 7
WORKERS = 8      # more are no faster: the Gaussian processes wait for the memory (measured 2026-12-24)
CANDIDATE_POSITION = {c.id: i for i, c in enumerate(CANDIDATES)}
PROBLEM_FIELDS = ["index", "dimension", "family", "fold"]
PREDICTION_FIELDS = PROBLEM_FIELDS + ["candidate"] + [f"{kind}_{what}" for kind in KINDS
                                                      for what in ("score", "uncertainty")]


# ---------------------------------------------------------------- the training data

def load(p4_dir=p5.P4_DIR, p5_dir=p5.OUT_DIR):
    """The training problems, in the order of Phase 5's score table; every
    candidate's score on each (candidates x problems); each problem's kept
    features from its first sample (problems x features, NaN where missing);
    and the features' names."""
    problems, scores = p6.read_train_scores(os.path.join(p5_dir, "performance_train.csv"))
    with open(os.path.join(p4_dir, "features_kept.json"), encoding="utf-8") as fh:
        kept = json.load(fh)["kept"]
    first = {r["index"]: r for r in p5.read_rows(os.path.join(p4_dir, "features_train.csv")) if r["sample"] == "0"}
    X = np.array([[float(first[p["index"]][name] or "nan") for name in kept] for p in problems])
    return problems, scores, X, kept


# ---------------------------------------------------------------- leaving one fold out

def jobs(problems, X, scores):
    """One job per backend, fold and candidate (the rows of *scores*), holding
    all its model may see: the features and scores of the other folds'
    problems, and the features of the fold's own."""
    folds = np.array([p["fold"] for p in problems])
    out = []
    for kind in KINDS:
        for fold in sorted(set(folds.tolist())):
            train = folds != fold
            filled = fill_missing(X, [p["dimension"] for p in problems], train)
            X_train, X_new = filled[train], filled[~train]
            out += [{"kind": kind, "fold": fold, "candidate": CANDIDATES[c].id,
                     "X_train": X_train, "y_train": scores[c, train], "X_new": X_new} for c in range(len(scores))]
    return out


def fit_one(job):
    """Fit a job's model and predict its fold's problems, on one thread, so
    that the same job always gives exactly the same numbers."""
    start = time.perf_counter()
    model = SurrogateModel(job["kind"])
    with threadpool_limits(1), warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always", ConvergenceWarning)
        model.fit(job["X_train"], job["y_train"])
        score, uncertainty = model.predict_with_uncertainty(job["X_new"])
    return {"kind": job["kind"], "fold": job["fold"], "candidate": job["candidate"],
            "seconds": round(time.perf_counter() - start, 1), "warnings": sorted({w.category.__name__ for w in seen}),
            "score": score.tolist(), "uncertainty": uncertainty.tolist()}


def train(problems, X, scores, journal, workers, log):
    """Fit every model not yet in the file *journal*, adding each one to it as
    soon as it is done. Returns {backend: (predicted scores, uncertainties)},
    each candidates x problems."""
    key = lambda r: (r["kind"], r["fold"], r["candidate"])  # noqa: E731
    done = {}
    if os.path.exists(journal):
        p5.repair_tail(journal)  # a line half written when the job stopped
        with open(journal, encoding="utf-8") as fh:
            done = {key(r): r for r in map(json.loads, fh)}
    every = jobs(problems, X, scores)
    todo = [job for job in every if key(job) not in done]
    log(f"{len(done)} of {len(every)} models already done, {len(todo)} to fit on {workers} workers")
    last = time.time()
    with open(journal, "a", encoding="utf-8", newline="\n") as fh:
        def sink(result):
            nonlocal last
            fh.write(json.dumps(result) + "\n")
            fh.flush()
            done[key(result)] = result
            if time.time() - last >= p5.REPORT_SECONDS or len(done) == len(every):
                last = time.time()
                gp = [r["seconds"] for r in done.values() if r["kind"] == "gp"]
                left = (len(every) - len(done)) * np.mean(gp) / workers / 60 if gp else None
                log(f"{len(done)} of {len(every)} models done" + (f", about {left:.0f} minutes left" if left else ""))

        stopped, _ = p5._pool_pass(iter(todo), [], workers, fit_one, sink, len(todo))
    if stopped:
        raise SystemExit("a worker process stopped. Every finished model is kept: run the same command to go on")
    for (kind, warning), n in sorted(Counter((r["kind"], w) for r in done.values() for w in r["warnings"]).items()):
        log(f"{warning} while fitting {n} of the {len(every) // 2} {kind.upper()} models")
    folds = np.array([p["fold"] for p in problems])
    out = {kind: (np.full(scores.shape, np.nan), np.full(scores.shape, np.nan)) for kind in KINDS}
    for job in every:
        c, held = CANDIDATE_POSITION[job["candidate"]], folds == job["fold"]
        for values, name in zip(out[job["kind"]], ("score", "uncertainty")):
            values[c, held] = done[key(job)][name]
    return out


# ---------------------------------------------------------------- the predictions' file

def write_predictions(path, problems, predicted):
    """cv_predictions.csv: one row per problem and candidate, every number in full."""
    with open(path + ".part", "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(PREDICTION_FIELDS)
        for k, problem in enumerate(problems):
            for c, candidate in enumerate(CANDIDATES):
                writer.writerow([problem[f] for f in PROBLEM_FIELDS] + [candidate.id]
                                + [float(values[c, k]) for kind in KINDS for values in predicted[kind]])
    os.replace(path + ".part", path)  # only a whole file ever gets the name


def read_predictions(path, problems):
    """cv_predictions.csv, as ``train`` returns it."""
    rows = p5.read_rows(path)
    expected = [(p["index"], c.id) for p in problems for c in CANDIDATES]
    if [(r["index"], r["candidate"]) for r in rows] != expected:
        raise SystemExit(f"{path} does not hold every candidate on every training problem")
    column = lambda name: np.array([float(r[name]) for r in rows]).reshape(len(problems), -1).T  # noqa: E731
    return {kind: (column(f"{kind}_score"), column(f"{kind}_uncertainty")) for kind in KINDS}


def cv(out_dir, workers, log, p4_dir=p5.P4_DIR, p5_dir=p5.OUT_DIR):
    """The cv command; see the module's description."""
    path = os.path.join(out_dir, "cv_predictions.csv")
    if os.path.exists(path):
        log("cv_predictions.csv is already there, whole: nothing to do. The report command comes next")
        return
    problems, scores, X, _ = load(p4_dir, p5_dir)
    journal = os.path.join(out_dir, "cv_models.jsonl")
    write_predictions(path, problems, train(problems, X, scores, journal, workers, log))
    os.remove(journal)
    log("written: cv_predictions.csv. The report command comes next")


# ---------------------------------------------------------------- scoring the meta-learner

def read_marks(problems, scores, p5_dir):
    """What the race needs of Phase 5's stored training runs: every run's best
    f - f_opt at the first 5% mark, and at the mark the race's winner runs to
    in the problem's dimension, each candidates x problems x runs. Stops
    unless the runs give the score table."""
    position = {p["index"]: k for k, p in enumerate(problems)}
    last = {d: p5.CHECKPOINTS[race_end(d) - 1] for d in sorted({int(p["dimension"]) for p in problems})}
    start, end, final = np.full((3, len(CANDIDATES), len(problems), p5.RUNS), np.nan)
    columns = ["index", "dimension", "candidate", "run", "f_minus_fopt", p5.CHECKPOINTS[0], *set(last.values())]
    for part in range(1, p5.PARTS + 1):
        rows = pd.read_csv(p5.train_path(p5_dir, part), usecols=columns, dtype={"index": str},
                           float_precision="round_trip")  # pandas' usual reading is off in the last digit
        at = rows["candidate"].map(CANDIDATE_POSITION), rows["index"].map(position), rows["run"]
        start[at], final[at] = rows[p5.CHECKPOINTS[0]], rows["f_minus_fopt"]
        for d, column in last.items():
            mine = rows["dimension"] == d
            end[tuple(a[mine] for a in at)] = rows[column][mine]
    again = np.log10(np.maximum(final, FLOOR)).mean(axis=2)
    if not np.allclose(again, scores, rtol=0, atol=1e-6) or np.isnan(start).any() or np.isnan(end).any():
        raise SystemExit(f"the training runs in {p5_dir} do not give the score table performance_train.csv")
    return start, end


def entry_rank(scores, value):
    """The scaled rank among all candidates' *scores* of a result that is not
    one of them: its rank as one more entry."""
    return scaled_rank(np.append(scores, value), len(scores))


def play(predicted, sbs, scores, start, end):
    """The three variants on every problem, from one backend's predicted
    scores (candidates x problems). *sbs* holds each problem's SBS, *start*
    and *end* the runs' marks (``read_marks``). Returns {variant: what it
    picked, its score and its scaled rank on each problem}."""
    every = np.arange(scores.shape[1])
    out = {}
    for variant, picks in (("top pick", [top_pick(predicted[:, k]) for k in every]),
                           ("SBS unless", [sbs_unless(predicted[:, k], sbs[k]) for k in every])):
        out[variant] = {"picks": picks, "score": scores[picks, every],
                        "rank": np.array([scaled_rank(scores[:, k], picks[k]) for k in every])}
    picks, raced = [], []
    for k in every:
        three = racers(predicted[:, k])
        winner, result = race(start[three, k], end[three, k])
        picks.append({"racers": three.tolist(), "won": np.bincount(winner, minlength=RACERS).tolist()})
        raced.append(round(candidate_score([run_score(f) for f in result]), 6))  # rounded like the score table
    out["race"] = {"picks": picks, "score": np.array(raced),
                   "rank": np.array([entry_rank(scores[:, k], raced[k]) for k in every])}
    return out


def summary(score, rank, base, mask):
    """A method over the problems in *mask*: rule 11's summaries; the shares of
    problems where it is 0.25 or more behind the VBS, or better or worse than
    the SBS at B; and the number of families it is better or worse on."""
    score, rank, sbs, vbs, family = (x[mask] for x in (score, rank, base["sbs"], base["vbs"], base["family"]))
    change = np.array([score[family == f].mean() - sbs[family == f].mean() for f in np.unique(family)])
    return {"problems": len(score), "mean_score": float(score.mean()), "gap_closed": gap_closed(score, sbs, vbs),
            "scaled_rank": float(rank.mean()), "behind_vbs": float((score - vbs >= FAR).mean()),
            "better_than_sbs": float((sbs - score >= FAR).mean()), "worse_than_sbs": float((score - sbs >= FAR).mean()),
            "families_better": int((change < 0).sum()), "families_worse": int((change > 0).sum())}


def choose(means):
    """The plan's rule, on each method's mean score over all problems: the
    lowest, but one less than 0.01 behind it is chosen instead if it is
    simpler (METHODS lists the simplest first)."""
    best = min(means.values())
    return next(m for m in METHODS if means[m] - best < CLOSE)


def accuracy(predicted, scores):
    """How well *predicted* gives the real *scores* (candidates x problems):
    the mean absolute error, and the rank correlation between the two on a
    problem, averaged over the problems where the candidates differ."""
    differ = np.ptp(scores, axis=0) > 0  # on problem 163 every candidate reaches the optimum
    a, b = rankdata(predicted[:, differ], axis=0), rankdata(scores[:, differ], axis=0)
    a, b = a - a.mean(axis=0), b - b.mean(axis=0)
    agreement = (a * b).sum(axis=0) / np.sqrt((a ** 2).sum(axis=0) * (b ** 2).sum(axis=0))
    return {"mean_error": float(np.abs(predicted - scores).mean()), "rank_agreement": float(agreement.mean())}


def uncertainty_check(uncertainty, loss, family):
    """Is the uncertainty of the top pick higher where the pick is wrong, that
    is 0.25 or more behind the VBS (RQ2b)? *loss* is how far behind it is.
    The area under the ROC curve, with a 95% interval from drawing whole
    families again; and the loss in each quarter of the problems, from the
    least to the most uncertain."""
    wrong = loss >= FAR
    members = [np.flatnonzero(family == f) for f in np.unique(family)]
    rng = np.random.default_rng(RESAMPLING_SEED)
    areas = []
    for _ in range(RESAMPLES):
        drawn = np.concatenate([members[i] for i in rng.integers(len(members), size=len(members))])
        areas.append(roc_auc_score(wrong[drawn], uncertainty[drawn]))
    quarters = np.array_split(np.argsort(uncertainty, kind="stable"), 4)
    return {"wrong": float(wrong.mean()), "roc_area": float(roc_auc_score(wrong, uncertainty)),
            "interval": np.percentile(areas, [2.5, 97.5]).tolist(),
            "mean_loss_by_quarter": [float(loss[q].mean()) for q in quarters],
            "wrong_by_quarter": [float(wrong[q].mean()) for q in quarters]}


def feature_checks(problems, X, kept):
    """Two facts behind the plan's settings: how often the features alone tell
    a problem's dimension, asked of a random forest that never saw its
    family; and the features with a value more than 10 standard deviations
    from their mean, with the largest such distance."""
    dimension, folds = (np.array([p[name] for p in problems]) for name in ("dimension", "fold"))
    told = {}
    for fold in sorted(set(folds.tolist())):
        forest = RandomForestClassifier(n_estimators=500, random_state=42)
        forest.fit(X[folds != fold], dimension[folds != fold])
        told[fold] = float((forest.predict(X[folds == fold]) == dimension[folds == fold]).mean())
    distance = np.nanmax(np.abs(X - np.nanmean(X, axis=0)), axis=0) / np.nanstd(X, axis=0)
    return {"dimension_told_by_fold": told,
            "far_features": {name: round(float(d), 1) for name, d in zip(kept, distance) if d > 10}}


# ---------------------------------------------------------------- the report

def report(out_dir=OUT_DIR, p4_dir=p5.P4_DIR, p5_dir=p5.OUT_DIR, p6_dir=p6.OUT_DIR):
    """cv_results.json and cv_report.txt; see the module's description."""
    problems, scores, X, kept = load(p4_dir, p5_dir)
    path = os.path.join(out_dir, "cv_predictions.csv")
    if not os.path.exists(path):
        raise SystemExit("there is no cv_predictions.csv yet: run the cv command first")
    predicted = read_predictions(path, problems)
    with open(os.path.join(p6_dir, "baselines.json"), encoding="utf-8") as fh:
        phase6 = json.load(fh)
    if not phase6["sbs_runs_at_b_complete"] or [p["index"] for p in phase6["problems"]] != [
            p["index"] for p in problems]:
        raise SystemExit(f"baselines.json in {p6_dir} is not complete: run Phase 6's report first")
    start, end = read_marks(problems, scores, p5_dir)

    every, folds = np.arange(len(problems)), np.array([p["fold"] for p in problems])
    sbs = np.array([CANDIDATE_POSITION[phase6["sbs"]["by_fold"][fold]] for fold in folds])
    base = {"sbs": np.array([p["sbs_b"] for p in phase6["problems"]]), "vbs": scores.min(axis=0),
            "family": np.array([int(p["family"]) for p in problems])}
    methods = {"SBS at B": {"score": base["sbs"], "rank": np.array([entry_rank(scores[:, k], base["sbs"][k])
                                                                   for k in every])},
               "SBS at B - S": {"score": scores[sbs, every], "rank": np.array([scaled_rank(scores[:, k], sbs[k])
                                                                              for k in every])},
               "random choice": {"score": scores.mean(axis=0), "rank": np.full(len(every), 0.5)},
               "VBS": {"score": base["vbs"], "rank": np.array([scaled_rank(scores[:, k], scores[:, k].argmin())
                                                              for k in every])}}
    for kind in KINDS:
        played = play(predicted[kind][0], sbs, scores, start, end)
        methods.update({f"{kind}, {variant}": played[variant] for variant in VARIANTS})
    groups = p6.groups(problems)
    summed = {name: {group: summary(m["score"], m["rank"], base, mask) for group, mask in groups}
              for name, m in methods.items()}
    backend, variant = choose({m: summed[", ".join(m)]["all"]["mean_score"] for m in METHODS})

    flat = np.empty_like(scores)  # without features: each candidate's mean over the problems the models learn from
    for fold in set(folds.tolist()):
        flat[:, folds == fold] = scores[:, folds != fold].mean(axis=1, keepdims=True)
    accuracies = {**{kind: accuracy(predicted[kind][0], scores) for kind in KINDS},
                  "without features": accuracy(flat, scores)}
    checks = {}
    for kind in KINDS:
        top = methods[f"{kind}, top pick"]
        checks[kind] = uncertainty_check(predicted[kind][1][top["picks"], every], top["score"] - base["vbs"],
                                         base["family"])
    features = feature_checks(problems, X, kept)

    name = lambda picks: ({"racers": [CANDIDATES[c].id for c in picks["racers"]], "won": picks["won"]}  # noqa: E731
                          if isinstance(picks, dict) else CANDIDATES[picks].id)
    result = {
        "choice": {"backend": backend, "variant": variant,
                   "rule": "the lowest mean score over all problems; one less than 0.01 behind it is chosen instead "
                           "if it is simpler (RF before GP; then top pick, SBS unless, race)",
                   "settings": {**{kind: {k: str(v) if k == "kernel" else v for k, v in
                                          SurrogateModel(kind)._model.get_params(deep=False).items()}
                                   for kind in KINDS},
                                "sbs_unless_margin": MARGIN, "racers": RACERS,
                                "race_winner_runs_to": {f"d = {d}": f"{5 * race_end(d)}% of B - S" for d in (5, 10, 20)}},
                   "versions": {"python": platform.python_version(),
                                **{lib: version(lib) for lib in ("numpy", "scipy", "scikit-learn")}}},
        "methods": {m: {group: {k: p6.clean(v) for k, v in s.items()} for group, s in by_group.items()}
                    for m, by_group in summed.items()},
        "surrogate": accuracies, "uncertainty": checks, "features": features,
        "problems": [{**{f: p[f] for f in PROBLEM_FIELDS}, "sbs": CANDIDATES[sbs[k]].id, "sbs_b": base["sbs"][k],
                      "vbs": base["vbs"][k],
                      "methods": {m: {"pick": name(methods[m]["picks"][k]), "score": methods[m]["score"][k]}
                                  for m in map(", ".join, METHODS)}} for k, p in enumerate(problems)]}
    with open(os.path.join(out_dir, "cv_results.json"), "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=1)
        fh.write("\n")
    top = {kind: Counter(CANDIDATES[c].id for c in methods[f"{kind}, top pick"]["picks"]) for kind in KINDS}
    sbs_name = " or ".join(sorted({CANDIDATES[c].id for c in sbs}))
    with open(os.path.join(out_dir, "cv_report.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(report_lines(summed, backend, variant, sbs_name, accuracies, checks, top, features)) + "\n")
    print(f"The choice: {backend.upper()}, {variant}\nwritten: cv_results.json, cv_report.txt")


def report_lines(summed, backend, variant, sbs_name, accuracies, checks, top, features):
    """cv_report.txt, line by line."""
    label = lambda method: method.replace("rf,", "RF,").replace("gp,", "GP,")  # noqa: E731
    ours, everything = [", ".join(m) for m in METHODS], {m: s["all"] for m, s in summed.items()}
    chosen, n = everything[f"{backend}, {variant}"], everything["VBS"]["problems"]
    lines = ["Phase 7: the surrogate and the meta-learner, on the training problems (rules.md, rules 4, 7, 10, 11, 14)",
             "",
             "Scores are rule 11's: log10 of f - f_opt, floored at 1e-8, the mean over 30 runs; lower is better, and",
             "-8 is the optimum. 0.25 is the smallest difference worth finding (rule 14), a factor of about 1.8 in",
             "the distance to the optimum.",
             "- The surrogate predicts every candidate's score on a problem from the problem's features. Its models",
             "  learned from the other three folds only, so they never saw the problem's family. RF is the random",
             "  forest, GP the Gaussian process.",
             "- top pick: the meta-learner takes the candidate with the best predicted score.",
             f"- SBS unless: it takes the SBS ({sbs_name}), unless the top pick is predicted 0.25 or more better.",
             "- race: the three best-predicted candidates each run the first 5% of their budget; the leader carries",
             "  on as far as the whole stays within B.",
             "- These three spend S = 50 x d evaluations on the features, so their runs are Phase 5's, at B - S =",
             "  1,950 x d. The SBS uses no features, so its runs get all of B = 2,000 x d (rule 4). SBS at B - S is",
             "  what always taking the SBS would score after paying for the features.",
             "- VBS is the best candidate on each problem, at B - S. The gap is the SBS's score at B minus the VBS's.",
             "  The share of it that a method closes is 1 for the VBS, 0 for the SBS at B, below 0 for worse.", "",
             f"The choice: {backend.upper()}, {variant}",
             f"  It closes {chosen['gap_closed']:.1%} of the gap, with a mean score of {chosen['mean_score']:.3f} against "
             f"{everything['SBS at B']['mean_score']:.3f} for the SBS at B.",
             "  The rule, set before any result: the lowest mean score over all problems; one less than 0.01 behind",
             "  it is chosen instead if it is simpler (RF before GP; then top pick, SBS unless, race). The choice was",
             "  made on these problems, which flatters its score here a little; Phase 10's test problems will not.", "",
             f"All {n:,} problems",
             f"  {'':14s} {'mean':>7} {'gap':>7} {'':>6} {'behind':>7} {'better':>9} {'worse':>9} {'families':>9} "
             f"{'families':>9}",
             f"  {'':14s} {'score':>7} {'closed':>7} {'rank':>6} {'VBS':>7} {'than SBS':>9} {'than SBS':>9} "
             f"{'better':>9} {'worse':>9}"]
    for method, s in everything.items():
        lines.append(f"  {label(method):14s} {s['mean_score']:7.3f} {p6.fmt(s['gap_closed'], 7, 2)} "
                     f"{s['scaled_rank']:6.3f} {s['behind_vbs']:7.0%} {s['better_than_sbs']:9.0%} "
                     f"{s['worse_than_sbs']:9.0%} {s['families_better']:9d} {s['families_worse']:9d}")
        if method == "VBS":
            lines.append("")
    lines += ["rank: the mean scaled rank among the 92 candidates, 0 the best and 1 the worst (rule 11); the SBS at B",
              "and the race are ranked as one more entry. behind VBS: the share of problems where the method is 0.25",
              "or more behind the VBS. better, worse than SBS: 0.25 or more better or worse than the SBS at B. The",
              "families: those whose mean score is better or worse than the SBS's at B, by however little."]
    width = max(map(len, summed["VBS"]))
    header = f"  {'':{width}s} {{}} " + " ".join(f"{label(m).split(', ')[0]:>8}" for m in ours)
    names = " ".join(f"{m.split(', ')[1].replace('SBS unless', 'unless'):>8}" for m in ours)
    for title, first, key, decimals in (("Mean score", ("SBS at B", "VBS"), "mean_score", 3),
                                        ("Share of the gap closed", ("problems", "gap"), "gap_closed", 2)):
        lines += ["", title, header.format(" " * 17), f"  {'group':{width}s} {first[0]:>8} {first[1]:>8} {names}"]
        for group in summed["VBS"]:
            at_b, vbs = (summed[m][group]["mean_score"] for m in ("SBS at B", "VBS"))
            lead = (f"{at_b:8.3f} {vbs:8.3f}" if key == "mean_score"
                    else f"{summed['VBS'][group]['problems']:8,d} {at_b - vbs:8.3f}")
            lines.append(f"  {group:{width}s} {lead} "
                         + " ".join(p6.fmt(summed[m][group][key], 8, decimals) for m in ours))
            if group in ("all", "fold 4", "d = 20"):
                lines.append("")
    lines += ["Where the gap is close to 0, the share closed means little.", "",
              "How well the surrogate predicts",
              f"  {'':16s} {'mean error':>10} {'rank agreement':>14}"]
    lines += [f"  {who.upper() if who in KINDS else who:16s} {a['mean_error']:10.3f} {a['rank_agreement']:14.3f}"
              for who, a in accuracies.items()]
    lines += ["mean error: how far a predicted score is from the real one, on average over all candidates and problems.",
              "rank agreement: the rank correlation between the predicted and the real scores of the 92 candidates on a",
              "problem, averaged over the problems (one where all 92 tie is left out): 1 is the same order, 0 no",
              "relation. without features: every candidate's mean score over the problems the models learned from, the",
              "same prediction for every problem.",
              "", "Is the uncertainty higher where the top pick is wrong, 0.25 or more behind the VBS? (RQ2b)",
              f"  {'':4s} {'wrong':>6} {'ROC area':>9} {'95% interval':>14}   mean loss, from the least to the most "
              "uncertain quarter"]
    for kind, c in checks.items():
        lines.append(f"  {kind.upper():4s} {c['wrong']:6.0%} {c['roc_area']:9.3f} "
                     f"{'{:.3f} to {:.3f}'.format(*c['interval']):>14}   "
                     + " ".join(f"{loss:6.3f}" for loss in c["mean_loss_by_quarter"]))
    lines += ["ROC area: of a wrong and a right pick, how often the wrong one is the more uncertain; 0.5 is chance. The",
              f"interval comes from drawing the families again {RESAMPLES:,} times. The loss is the top pick's score minus",
              "the VBS's.", "", "What the top pick takes most often"]
    lines += [f"  {kind.upper()}: {len(count)} different candidates; "
              + ", ".join(f"{c} {k / n:.0%}" for c, k in count.most_common(5)) for kind, count in top.items()]
    told, far = features["dimension_told_by_fold"], features["far_features"]
    lines += ["", "Two facts about the features behind the plan's settings",
              "  The dimension is not given to the models: from the features alone, a random forest that never saw a",
              "  problem's family tells its dimension on " + ", ".join(f"{share:.1%}" for share in told.values())
              + " of the problems (folds 1 to 4).",
              f"  The GP gets each feature's ranks, mapped to a normal shape: {len(far)} features have a value more than",
              "  10 standard deviations from their mean"
              + (" (" + ", ".join(f"{f}: {d:.0f}" for f, d in far.items()) + ")." if far else ".")]
    return lines


# ---------------------------------------------------------------- the command

def main(argv=None):
    parser = argparse.ArgumentParser(description="Phase 7: the surrogate's cross-validation, and its report")
    parser.add_argument("which", choices=("cv", "report"))
    parser.add_argument("--workers", type=int,
                        help=f"cv: worker processes, {WORKERS} if not given; more are no faster")
    args = parser.parse_args(argv)
    if args.which == "report" and args.workers is not None:
        parser.error("--workers goes with cv only")
    os.makedirs(OUT_DIR, exist_ok=True)
    if args.which == "report":
        report()
        return
    most = max(1, (os.cpu_count() or 2) - 1)
    workers = min(WORKERS, most) if args.workers is None else args.workers
    if not 1 <= workers <= most:
        raise SystemExit(f"--workers must be from 1 to {most} on this computer")
    log_path = os.path.join(OUT_DIR, "cv.log")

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
            log("Windows did not take the request to run at full speed: the job may take twice as long "
                "while this window is not in front")
        try:
            cv(OUT_DIR, workers, log)
        except KeyboardInterrupt:
            log("stopped by Ctrl+C; every finished model is kept. Run the same command to go on.")


if __name__ == "__main__":
    main()
