"""Phase 4: the problem files (rules.md, rules 6, 7 and 9, with the dated
entries of 2026-12-07). Run it once for the training set, then once for the
test set, from the repository root:

    .venv\\Scripts\\python.exe scripts\\phase4_problems.py train
    .venv\\Scripts\\python.exe scripts\\phase4_problems.py test

train draws the folds and writes results/phase4/folds.json and
problems_train.csv (1,440 problems). test needs those two files and writes
problems_test.csv (720 MA-BBOB problems) and problems_test_bbob.csv (72 BBOB
problems, instance 2). Every problem written is checked first, and a file
that exists is never overwritten: delete it to make it again.
"""

import collections
import csv
import json
import os
import statistics
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from aad import problem_generator as gen  # noqa: E402

OUT_DIR = os.path.join(ROOT, "results", "phase4")
MABBOB_FIELDS = ["set", "position", "index", "seed", "dimension", "family", "fold", "replicate",
                 "functions", "weights", "instances", "xopt", "f_opt"]
BBOB_FIELDS = ["set", "position", "index", "dimension", "family", "fold", "instance", "f_opt"]


def mabbob_rows(specs, folds):
    """Rows of MA-BBOB problems, each checked against rule 6."""
    rows, errors = [], []
    for spec in specs:
        makeup = gen.draw_makeup(spec["seed"], spec["family"], spec["dimension"], folds)
        errors += [f"{spec['set']} {spec['position']}: {e}"
                   for e in gen.check_makeup(makeup, spec["family"], spec["dimension"], folds)]
        rows.append(gen.problem_row(spec, folds, makeup))
    if errors:
        raise SystemExit("problems failed their checks:\n" + "\n".join(errors[:20]))
    return rows


def refuse_existing(*paths):
    for path in paths:
        if os.path.exists(path):
            raise SystemExit(f"{path} exists; delete it first to make it again")


def write(path, fields, rows):
    refuse_existing(path)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def read(path):
    with open(path, encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def summary(rows):
    """A few lines on what a set of MA-BBOB problems is made of."""
    sizes = collections.Counter(len(r["functions"].split(";")) for r in rows)
    family_weights = [float(r["weights"].split(";")[0]) for r in rows]
    per_cell = collections.Counter((r["dimension"], r["family"]) for r in rows)
    return [f"  {len(rows):,} problems, {min(per_cell.values())} to {max(per_cell.values())} "
            f"per family and dimension",
            "  functions per problem: " + ", ".join(f"{n}: {sizes[n]}" for n in sorted(sizes)),
            f"  family function's weight: smallest {min(family_weights):.3f}, "
            f"median {statistics.median(family_weights):.3f}"]


def make_train(out_dir):
    folds_path = os.path.join(out_dir, "folds.json")
    train_path = os.path.join(out_dir, "problems_train.csv")
    refuse_existing(folds_path, train_path)
    folds = gen.draw_folds()
    rows = mabbob_rows(gen.train_problems(), folds)
    os.makedirs(out_dir, exist_ok=True)
    with open(folds_path, "w", encoding="utf-8") as fh:
        json.dump({"rule": "rules.md, rule 7: drawn once with numpy's default_rng(1)",
                   "groups": gen.GROUPS, "folds": folds}, fh, indent=1)
    write(train_path, MABBOB_FIELDS, rows)
    return ["Training set", "  folds: " + "; ".join(f"{k}: {list(v)}" for k, v in folds.items())] \
        + summary(rows)


def make_test(out_dir):
    train_path = os.path.join(out_dir, "problems_train.csv")
    folds_path = os.path.join(out_dir, "folds.json")
    if not (os.path.exists(train_path) and os.path.exists(folds_path)):
        raise SystemExit("make the training set first: phase4_problems.py train")
    test_path = os.path.join(out_dir, "problems_test.csv")
    bbob_path = os.path.join(out_dir, "problems_test_bbob.csv")
    refuse_existing(test_path, bbob_path)
    folds = gen.draw_folds()
    with open(folds_path, encoding="utf-8") as fh:
        stored = {int(k): tuple(v) for k, v in json.load(fh)["folds"].items()}
    if stored != folds:
        raise SystemExit("folds.json differs from the folds drawn now")
    rows = mabbob_rows(gen.test_problems(), folds)
    bbob_rows = [gen.problem_row(spec, folds) for spec in gen.bbob_test_problems()]
    train = read(train_path)
    for key in ("index", "seed", "xopt"):
        shared = {r[key] for r in train} & {r.get(key) for r in rows + bbob_rows}
        if shared:
            raise SystemExit(f"training and test problems share a {key}: {sorted(shared)[:5]}")
    write(test_path, MABBOB_FIELDS, rows)
    write(bbob_path, BBOB_FIELDS, bbob_rows)
    return ["Test set (MA-BBOB)"] + summary(rows) + \
        [f"Test set (BBOB, instance {gen.BBOB_TEST_INSTANCE}): {len(bbob_rows)} problems",
         "  no index, seed or optimum shared with the training set"]


def main(which, out_dir=OUT_DIR):
    if which not in ("train", "test"):
        raise SystemExit("usage: phase4_problems.py train | test")
    lines = make_train(out_dir) if which == "train" else make_test(out_dir)
    print("\n".join(lines))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
