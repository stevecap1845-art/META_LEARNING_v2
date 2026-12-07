"""Phase 4: pflacco features (rules.md, rule 10, with the dated entry of
2026-12-07). From the repository root, the training set first:

    .venv\\Scripts\\python.exe scripts\\phase4_features.py train
    .venv\\Scripts\\python.exe scripts\\phase4_features.py test

train: 10 samples for each of the 1,440 training problems, written to
results/phase4/features_train.csv (about half an hour on 15 workers). test:
one sample for each test problem, written to features_test.csv and
features_test_bbob.csv (a few minutes). A sample is a scrambled Sobol sample
of 50 x d points, with its seed from rule 9; the 55 features of the seven
pflacco groups are computed from it in .venv-pflacco. Each result is written
at once, a failure is recorded with its error, and a restart skips the
samples already written. A pflacco group that fails on a sample is
recorded in its failure column and loses only its own features.
"""

import csv
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from aad import problem_generator as gen  # noqa: E402
from aad.features import compute_features, compute_features_timed, sobol_sample  # noqa: E402

OUT_DIR = os.path.join(ROOT, "results", "phase4")
WORKERS = 15
GROUPS = ("ela_meta", "ela_distr", "ela_level", "pca", "nbc", "disp", "ic")
FILES = {"train": [("problems_train.csv", "features_train.csv")],
         "test": [("problems_test.csv", "features_test.csv"),
                  ("problems_test_bbob.csv", "features_test_bbob.csv")]}
ID_FIELDS = ["set", "index", "dimension", "family", "fold", "sample", "sample_seed", "seconds",
             "failure"]


def feature_names():
    """The 55 feature names in pflacco's order, from a small probe sample
    (seed 0, outside every range of rule 9; its features are not kept)."""
    X = sobol_sample(2, 0)
    return list(compute_features(X, (X ** 2).sum(axis=1), 0))


def run_one(task):
    """One sample of one problem: its features and the seconds each group
    took. A group that fails is named in ``failure`` with its error and loses
    only its own features."""
    row, sample, seed = task
    out = {k: row[k] for k in ("set", "index", "dimension", "family", "fold")}
    out.update({"sample": sample, "sample_seed": seed, "failure": ""})
    start = time.perf_counter()
    try:
        problem = gen.rebuild(row)
        X = sobol_sample(int(row["dimension"]), seed)
        f = np.array([problem(x) for x in X])
        features, seconds, failed = compute_features_timed(X, f, seed)
        out.update(features)
        out.update({f"seconds_{g}": s for g, s in seconds.items()})
        out["failure"] = "; ".join(f"{g}: {error}" for g, error in failed.items())
    except Exception as exc:  # recorded; the other samples go on
        out["failure"] = f"{type(exc).__name__}: {exc}"
    out["seconds"] = time.perf_counter() - start
    return out


def done_samples(path):
    if not os.path.exists(path):
        return set()
    with open(path, encoding="utf-8") as fh:
        return {(r["index"], int(r["sample"])) for r in csv.DictReader(fh)}


def compute(problems_path, out_path, names, workers):
    with open(problems_path, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    tasks = [(row, s, seed) for row in rows for s, seed in enumerate(gen.sample_seeds(row))]
    done = done_samples(out_path)
    todo = [t for t in tasks if (t[0]["index"], t[1]) not in done]
    todo.sort(key=lambda t: -int(t[0]["dimension"]))  # d = 20 first, so short ones fill the end
    print(f"{os.path.basename(out_path)}: {len(tasks):,} samples, {len(tasks) - len(todo):,} "
          f"already written, {len(todo):,} to compute on {workers} workers", flush=True)
    new_file = not os.path.exists(out_path)
    fields = ID_FIELDS + [f"seconds_{g}" for g in GROUPS] + names
    failures, start, step = 0, time.perf_counter(), max(1, len(todo) // 20)
    with open(out_path, "a", newline="", encoding="utf-8") as fh, \
            ProcessPoolExecutor(max_workers=workers) as pool:
        writer = csv.DictWriter(fh, fieldnames=fields)
        if new_file:
            writer.writeheader()
        futures = [pool.submit(run_one, task) for task in todo]
        for n, future in enumerate(as_completed(futures), 1):
            out = future.result()
            writer.writerow(out)
            fh.flush()
            failures += bool(out["failure"])
            if n % step == 0 or n == len(todo):
                minutes = (time.perf_counter() - start) / 60
                print(f"  {n:,} of {len(todo):,} samples, {minutes:.0f} min so far, "
                      f"about {minutes * (len(todo) - n) / n:.0f} min left, {failures} failed",
                      flush=True)
    return failures


def main(which, out_dir=OUT_DIR, workers=WORKERS):
    if which not in FILES:
        raise SystemExit("usage: phase4_features.py train | test")
    if which == "test" and not os.path.exists(os.path.join(out_dir, "features_train.csv")):
        raise SystemExit("compute the training features first: phase4_features.py train")
    for problems, _ in FILES[which]:
        if not os.path.exists(os.path.join(out_dir, problems)):
            raise SystemExit(f"{problems} is missing: run phase4_problems.py {which} first")
    names = feature_names()
    for problems, features in FILES[which]:
        compute(os.path.join(out_dir, problems), os.path.join(out_dir, features), names, workers)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
