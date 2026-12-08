"""Phase 4: readable reports of the problems (rules.md, rule 6 and its dated
entries of 2026-12-07). Writes, in results/phase4:

- problems_train_report.txt: every training problem written out, with its
  makeup, formula, optimum, seeds and the mean over its 10 samples of nine of
  the kept features;
- problems_test_report.txt: a summary of the two test sets only. The test
  problems stay unopened until Phase 10, so no single test problem is listed
  and no feature value is shown.

Both reports first check the stored problems again. Run from the repository
root after phase4_problems.py, phase4_features.py and phase4_report.py:

    .venv\\Scripts\\python.exe scripts\\phase4_problem_report.py
"""

import collections
import csv
import json
import math
import os
import statistics
import sys

import ioh

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from aad import problem_generator as gen  # noqa: E402

OUT_DIR = os.path.join(ROOT, "results", "phase4")
# ioh 0.3.22's default scale factors for F1 to F24 (default_scales in many_affine.hpp)
SCALES = (11.0, 17.5, 12.3, 12.6, 11.5, 15.3, 12.1, 15.3, 15.2, 17.4, 13.4, 20.4, 12.9, 10.4,
          12.3, 10.3, 9.8, 10.6, 10.0, 14.7, 10.7, 10.8, 9.0, 12.1)
NAMES = {f: ioh.get_problem(f, 1, 2).meta_data.name for f in gen.FAMILIES}
SHOWN = {"ela_meta.quad_w_interact.adj_r2": "quadratic fit with interactions (adj. R2)",
         "ela_meta.lin_simple.adj_r2": "linear fit (adj. R2)",
         "ela_distr.skewness": "skewness of f",
         "ela_distr.kurtosis": "kurtosis of f",
         "ela_level.mmce_lda_25": "level set: LDA error, 25% split",
         "pca.expl_var_PC1.cor_init": "PCA: first component's share, x and f",
         "nbc.nb_fitness.cor": "nearest-better correlation",
         "disp.ratio_mean_05": "dispersion ratio, best 5%",
         "ic.eps_ratio": "information content: eps ratio"}
FORMULA = ["  f(x) = 10^(10 * sum_i w_i * (log10(df_i(x)) + 8) / s_i - 8)",
           "  df_i(x) = f_i(x - x* + x_i*) - f_i*, kept between 1e-12 and 1e20",
           "  f_i is BBOB function i with its instance, x_i* and f_i* its own optimum and optimum",
           "  value, s_i ioh's scale factor for function i, w_i its weight, and x* the problem's",
           "  optimum, drawn uniformly in [-4, 4]^d. At x* every df_i is 1e-12, so",
           "  f_opt = 10^(-40 * sum_i w_i / s_i - 8). (ioh 0.3.22, ManyAffine; checked against",
           "  ioh's own values to a relative difference of about 1e-12.)"]
CHECKS = ("the family function first and weighing most; every function from the family's fold; "
          "weights positive and summing to 1; instances from 3 to 100; the optimum inside "
          "[-4, 4]^d; ioh's optimum at x* and f(x*) equal to it; the stored f_opt equal to the "
          "rebuilt problem's")


def read(path):
    with open(path, encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def load_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def stored_folds(out_dir):
    return {int(k): tuple(v) for k, v in load_json(os.path.join(out_dir, "folds.json"))["folds"].items()}


def makeup_of(row):
    return {"functions": [int(v) for v in row["functions"].split(";")],
            "weights": [float(v) for v in row["weights"].split(";")],
            "instances": [int(v) for v in row["instances"].split(";")],
            "xopt": [float(v) for v in row["xopt"].split(";")]}


def formula_value(row, x):
    """f(x) by the formula the report prints, for checking it against ioh."""
    makeup, total = makeup_of(row), 0.0
    for f, w in zip(makeup["functions"], makeup["weights"]):
        component = ioh.get_problem(f, makeup["instances"][f - 1], len(x))
        shifted = [xi - xs + ci for xi, xs, ci in zip(x, makeup["xopt"], component.optimum.x)]
        df = min(max(component(shifted) - component.optimum.y, 1e-12), 1e20)
        total += w * (math.log10(df) + 8) / SCALES[f - 1]
    return 10 ** (10 * total - 8)


def recheck(rows, folds):
    """Check stored MA-BBOB rows again: rule 6, and the stored f_opt."""
    errors = []
    for row in rows:
        problem_errors = gen.check_makeup(makeup_of(row), int(row["family"]), int(row["dimension"]), folds)
        if float(row["f_opt"]) != gen.rebuild(row).optimum.y:
            problem_errors.append("stored f_opt differs from the rebuilt problem's")
        errors += [f"problem {row['index']}: {e}" for e in problem_errors]
    return errors


def folds_line(folds):
    return "; ".join(f"{k}: " + ", ".join(f"F{f}" for f in v) for k, v in folds.items())


def describe(row):
    """The lines that describe a training problem: its makeup, formula,
    optimum and seeds."""
    makeup = makeup_of(row)
    d, family = int(row["dimension"]), int(row["family"])
    parts = list(zip(makeup["functions"], makeup["weights"]))
    made_of = ", ".join(f"{100 * w:.1f}% F{f} {NAMES[f]} (instance {makeup['instances'][f - 1]})"
                        for f, w in parts)
    terms = " + ".join(f"{w:.3f}*(log10(df{f}(x)) + 8)/{SCALES[f - 1]}" for f, w in parts)
    xs = [f"{x:.3f}" for x in makeup["xopt"]]
    xs_lines = [", ".join(xs[i:i + 10]) for i in range(0, d, 10)]
    seeds = gen.sample_seeds(row)
    lines = [f"===== Problem {row['index']}: training, d = {d}, family F{family} {NAMES[family]}, "
             f"fold {row['fold']}, replicate {row['replicate']} =====",
             f"made of : {made_of}",
             f"f(x)    : 10^(10*[{terms}] - 8)"]
    for i, chunk in enumerate(xs_lines):
        start = "optimum : x* = (" if i == 0 else "                "
        lines.append(start + chunk + ("," if i < len(xs_lines) - 1 else ")"))
    lines += [f"          f_opt = f(x*) = {float(row['f_opt']):.5g}",
              f"seeds   : problem {int(row['seed']):,}; feature samples {seeds[0]:,} to {seeds[-1]:,} "
              f"({50 * d:,} Sobol points each)"]
    return lines


def problem_block(row, samples):
    lines = describe(row)
    failed = collections.Counter(part.split(":")[0] for s in samples if s["failure"]
                                 for part in s["failure"].split("; "))
    for group, n in failed.items():
        lines.append(f"failures: {group} failed on {n} of {len(samples)} samples; its features are missing there")
    shown = []
    for key, label in SHOWN.items():
        values = [float(s[key]) for s in samples if s[key] not in ("", "nan")]
        shown.append(f"{label} = {statistics.fmean(values):.4g}" if values else f"{label} = missing")
    lines.append(f"features: mean of {len(samples)} samples: " + "; ".join(shown[:4]) + ";")
    lines.append("          " + "; ".join(shown[4:]))
    return lines


def train_report(out_dir):
    folds = stored_folds(out_dir)
    rows = read(os.path.join(out_dir, "problems_train.csv"))
    features = collections.defaultdict(list)
    for s in read(os.path.join(out_dir, "features_train.csv")):
        features[s["index"]].append(s)
    kept = set(load_json(os.path.join(out_dir, "features_kept.json"))["kept"])
    if not set(SHOWN) <= kept:
        raise SystemExit(f"shown features not kept: {sorted(set(SHOWN) - kept)}")
    errors = recheck(rows, folds)
    if errors:
        raise SystemExit("stored training problems fail their checks:\n" + "\n".join(errors[:20]))
    sizes = collections.Counter(len(r["functions"].split(";")) for r in rows)
    lines = ["Phase 4: the 1,440 training problems (rules.md, rule 6 and its dated entries of 2026-12-07)",
             "Made by scripts/phase4_problems.py train; listed by scripts/phase4_problem_report.py.",
             "Exact values (weights, optimum, all 24 instances) are in problems_train.csv; this listing",
             "rounds them.", "", "How each problem is built:"] + FORMULA + [
             "", f"Folds: {folds_line(folds)}",
             f"Counts: {len(rows):,} problems, 480 in each of d = 5, 10 and 20, 20 per family and "
             f"dimension; {sizes[1]} with one function, {sizes[2]} with two, {sizes[3]} with three.",
             f"Checks, rerun on the stored rows: all {len(rows):,} pass ({CHECKS}).",
             "Features: 10 Sobol samples of 50 x d points per problem; shown is the mean over the samples",
             "of nine of the 32 kept features (all 55 features of every sample are in features_train.csv).",
             ""]
    for row in rows:
        lines += problem_block(row, features[row["index"]]) + [""]
    return lines


def test_report(out_dir):
    folds = stored_folds(out_dir)
    train = read(os.path.join(out_dir, "problems_train.csv"))
    test = read(os.path.join(out_dir, "problems_test.csv"))
    bbob = read(os.path.join(out_dir, "problems_test_bbob.csv"))
    errors = recheck(test, folds)
    errors += [f"BBOB problem {r['index']}: stored f_opt differs from ioh's" for r in bbob
               if float(r["f_opt"]) != gen.rebuild(r).optimum.y]
    if errors:
        raise SystemExit("stored test problems fail their checks:\n" + "\n".join(errors[:20]))
    shared = [key for key in ("index", "seed", "xopt")
              if {r[key] for r in train} & {r.get(key) for r in test + bbob}]
    cells = collections.Counter((r["dimension"], r["family"]) for r in test)
    sizes = collections.Counter(len(r["functions"].split(";")) for r in test)
    family_w = [float(r["weights"].split(";")[0]) for r in test]
    used = [makeup_of(r)["instances"][f - 1] for r in test for f in makeup_of(r)["functions"]]
    coords = [x for r in test for x in makeup_of(r)["xopt"]]
    feature_lines = []
    for name, seeds in (("features_test.csv", "150,000 to 150,719"), ("features_test_bbob.csv", "160,000 to 160,071")):
        rows = read(os.path.join(out_dir, name))
        feature_lines.append(f"   {name}: {len(rows)} samples, one per problem, sample seeds {seeds}, "
                             f"{sum(bool(r['failure']) for r in rows)} failed")
    return ["Phase 4: the test problems, summary only (rules.md, dated entries of 2026-12-07)",
            "The test problems stay unopened until Phase 10, so this report lists no single test",
            "problem and shows no feature value. Made by scripts/phase4_problems.py test, after the",
            "training files; summarised by scripts/phase4_problem_report.py.", "",
            "1. MA-BBOB test set (problems_test.csv), built as the training problems are:"] + FORMULA + [
            f"   {len(test)} problems in d = 5, 10 and 20: "
            + (f"{min(cells.values())}" if min(cells.values()) == max(cells.values())
               else f"{min(cells.values())} to {max(cells.values())}")
            + f" per family and dimension, in all {len(cells)} cells.",
            "   The power check (rule 17), right after the training runs, sets whether the first 5",
            "   or all 10 per family are run.",
            f"   functions per problem: one {sizes[1]}, two {sizes[2]}, three {sizes[3]}",
            f"   family function's weight: smallest {min(family_w):.3f}, median "
            f"{statistics.median(family_w):.3f}, largest {max(family_w):.3f}",
            f"   BBOB instances of the functions used: {min(used)} to {max(used)}",
            f"   optimum coordinates: {min(coords):.3f} to {max(coords):.3f}",
            f"   problem seeds {min(int(r['seed']) for r in test):,} to {max(int(r['seed']) for r in test):,}; "
            f"problem indices {min(int(r['index']) for r in test):,} to {max(int(r['index']) for r in test):,}",
            f"   checks, rerun on the stored rows: all {len(test)} pass ({CHECKS}).", "",
            "2. BBOB test set (problems_test_bbob.csv)",
            f"   {len(bbob)} problems: ioh's 24 BBOB functions, instance 2, in d = 5, 10 and 20; problem",
            f"   indices {min(int(r['index']) for r in bbob):,} to {max(int(r['index']) for r in bbob):,}; "
            "the stored f_opt equals ioh's for all of them.", "",
            "3. Apart from the training set",
            "   " + ("no problem index, seed or optimum is shared with problems_train.csv." if not shared
                     else f"SHARED with the training set: {shared}"), "",
            "4. Features (values not shown)"] + feature_lines


def main(out_dir=OUT_DIR):
    for name, lines in (("problems_train_report.txt", train_report(out_dir)),
                        ("problems_test_report.txt", test_report(out_dir))):
        with open(os.path.join(out_dir, name), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        print(f"{name}: {len(lines):,} lines")


if __name__ == "__main__":
    main()
