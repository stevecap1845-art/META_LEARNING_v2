"""Phase 4 report (rules.md, rule 10, with the dated entry of 2026-12-07):
the stability test on the training features, the features kept, the cost of
each feature group, and a completeness check of the test feature files.

Reads results/phase4/features_train.csv and, once they exist, the test
feature files, and writes in results/phase4: feature_stability.csv,
features_kept.json, feature_cost.csv and feature_report.txt. The test files
are only counted: their feature values are not used. Run from the repository
root:

    .venv\\Scripts\\python.exe scripts\\phase4_report.py
"""

import csv
import json
import math
import os
import statistics
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from phase4_features import GROUPS, ID_FIELDS  # noqa: E402

OUT_DIR = os.path.join(ROOT, "results", "phase4")
MISSING_LIMIT = 0.05   # dropped if missing on more than 5% of problems
UNSTABLE_LIMIT = 0.5   # dropped if the spread within problems is more than half that between them


def read(path):
    with open(path, encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def feature_names(rows):
    skip = set(ID_FIELDS) | {f"seconds_{g}" for g in GROUPS}
    return [k for k in rows[0] if k not in skip]


def number(text):
    """A feature value, or None if it is missing (empty, NaN or infinite)."""
    try:
        value = float(text)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def stability(rows, names):
    """Rule 10's test, separately in each dimension (dated entry of 2026-12-07).

    A feature is missing on a problem if any of the problem's samples lacks
    it. Within one dimension it fails if it is constant, missing on more than
    5% of the problems, or unstable: the mean over problems of the standard
    deviation across a problem's samples is more than half the standard
    deviation of the per-problem means. It is kept only if it fails in no
    dimension. Returns (table rows, kept names, {dropped name: reasons}).
    """
    by_problem = defaultdict(lambda: defaultdict(list))  # dimension -> index -> rows
    for r in rows:
        by_problem[int(r["dimension"])][r["index"]].append(r)
    table, reasons = [], defaultdict(list)
    for d in sorted(by_problem):
        problems = list(by_problem[d].values())
        for name in names:
            values = [[number(r[name]) for r in samples] for samples in problems]
            present = [[v for v in vs if v is not None] for vs in values]
            missing = sum(len(p) < len(vs) for p, vs in zip(present, values)) / len(problems)
            missing_samples = sum(len(vs) - len(p) for p, vs in zip(present, values)) \
                / sum(len(vs) for vs in values)
            flat = [v for p in present for v in p]
            within = statistics.fmean([statistics.stdev(p) for p in present if len(p) >= 2] or [0.0])
            means = [statistics.fmean(p) for p in present if p]
            between = statistics.stdev(means) if len(means) >= 2 else 0.0
            ratio = within / between if between > 0 else math.inf
            fails = []
            if not flat or max(flat) == min(flat):
                fails.append("constant")
            if missing > MISSING_LIMIT:
                fails.append(f"missing on {100 * missing:.1f}% of problems")
            if "constant" not in fails and ratio > UNSTABLE_LIMIT:
                fails.append(f"unstable, ratio {ratio:.2f}")
            reasons[name] += [f"d = {d}: {f}" for f in fails]
            table.append({"feature": name, "dimension": d, "problems": len(problems),
                          "missing_problems": round(missing, 4),
                          "missing_samples": round(missing_samples, 4),
                          "within_sd": within, "between_sd": between,
                          "ratio": round(ratio, 4) if math.isfinite(ratio) else "inf",
                          "verdict": "; ".join(fails) or "kept"})
    kept = [n for n in names if not reasons[n]]
    return table, kept, {n: reasons[n] for n in names if reasons[n]}


def cost(rows):
    """Mean seconds per sample of each pflacco group, and of the whole sample
    (drawing it, evaluating f and running pflacco), per dimension."""
    out = []
    for d in sorted({int(r["dimension"]) for r in rows}):
        ok = [r for r in rows if int(r["dimension"]) == d and not r["failure"]]
        for g in GROUPS:
            out.append({"group": g, "dimension": d, "evaluations_per_sample": 50 * d,
                        "seconds_per_sample": statistics.fmean(float(r[f"seconds_{g}"]) for r in ok)})
        out.append({"group": "whole sample", "dimension": d, "evaluations_per_sample": 50 * d,
                    "seconds_per_sample": statistics.fmean(float(r["seconds"]) for r in ok)})
    return out


def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main(out_dir=OUT_DIR):
    train = read(os.path.join(out_dir, "features_train.csv"))
    names = feature_names(train)
    table, kept, dropped = stability(train, names)
    costs = cost(train)
    write_csv(os.path.join(out_dir, "feature_stability.csv"), table)
    write_csv(os.path.join(out_dir, "feature_cost.csv"), costs)
    with open(os.path.join(out_dir, "features_kept.json"), "w", encoding="utf-8") as fh:
        json.dump({"rule": "rules.md, rule 10 and its dated entry of 2026-12-07: on the training "
                           "problems only, in each dimension; dropped if constant, missing on more "
                           "than 5% of problems or unstable (ratio above 0.5) in any dimension",
                   "kept": kept, "dropped": dropped}, fh, indent=1)

    problems = {d: len({r["index"] for r in train if int(r["dimension"]) == d}) for d in (5, 10, 20)}
    failed = [r for r in train if r["failure"]]
    by_group = defaultdict(set)  # group -> (problem index, sample) where it failed
    for r in failed:
        for part in r["failure"].split("; "):
            by_group[part.split(":")[0]].add((r["index"], r["sample"]))
    lines = ["Phase 4: features of the training problems (rules.md, rule 10)",
             f"{len(train):,} samples: " + ", ".join(f"{n} problems in d = {d}" for d, n in problems.items())
             + f", 10 samples each; {len(failed)} with a failure"]
    for group, where in by_group.items():
        indices = sorted({i for i, _ in where}, key=int)
        lines.append(f"   {group} failed on {len(where)} samples of {len(indices)} problems "
                     f"(index {', '.join(indices)}); their other groups' features are kept")
    lines += ["", f"1. Stability test, in each dimension: {len(kept)} of {len(names)} features kept"]
    for name, why in dropped.items():
        lines.append(f"   dropped {name}: " + "; ".join(why))
    lines += ["", "2. Seconds per sample (pflacco's own timing per group; the whole sample includes "
                  "drawing it, evaluating f and starting .venv-pflacco)",
              "   " + f"{'group':14s}" + "".join(f"{f'd = {d}':>10s}" for d in (5, 10, 20))]
    for g in GROUPS + ("whole sample",):
        per = {c["dimension"]: c["seconds_per_sample"] for c in costs if c["group"] == g}
        lines.append("   " + f"{g:14s}" + "".join(f"{per[d]:10.3f}" for d in (5, 10, 20)))
    lines.append("   Every group uses only the sample's 50 x d evaluations: 250, 500 and 1,000.")

    test_lines = []
    for problems_file, features_file in (("problems_test.csv", "features_test.csv"),
                                         ("problems_test_bbob.csv", "features_test_bbob.csv")):
        path = os.path.join(out_dir, features_file)
        if os.path.exists(path):
            rows = read(path)
            expected = len(read(os.path.join(out_dir, problems_file)))
            test_lines.append(f"   {features_file}: {len(rows)} of {expected} samples, "
                              f"{sum(bool(r['failure']) for r in rows)} failed (feature values not used)")
    if test_lines:
        lines += ["", "3. Test feature files, completeness only"] + test_lines
    with open(os.path.join(out_dir, "feature_report.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
