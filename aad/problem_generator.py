"""
problem_generator.py
--------------------
The study's problems (rules.md: rules 6, 7 and 9, with the dated entries of
2026-12-07).

- ``draw_folds``: the four folds of rule 7.
- ``train_problems``, ``test_problems``, ``bbob_test_problems``: the position,
  seed and index of every problem in the three sets; ``sample_seeds``: their
  feature sample seeds.
- ``draw_makeup``: an MA-BBOB problem's functions, weights, BBOB instances and
  optimum, drawn from its seed. ``build`` turns a makeup into ioh's
  ``ManyAffine`` problem.
- ``problem_row`` and ``rebuild``: a problem's row in a problem file, and the
  problem rebuilt from that row. Later phases rebuild problems from the
  files, never from the seeds.
"""

import ioh
import numpy as np

DIMENSIONS = (5, 10, 20)
FAMILIES = tuple(range(1, 25))
# BBOB's five groups (rule 7)
GROUPS = ((1, 2, 3, 4, 5), (6, 7, 8, 9), (10, 11, 12, 13, 14), (15, 16, 17, 18, 19),
          (20, 21, 22, 23, 24))
FOLD_SEED = 1
TRAIN_PER_FAMILY = 20
TEST_PER_FAMILY = 10      # all generated; the power check (rule 17) sets whether 5 or 10 are run
SAMPLES_PER_TRAIN_PROBLEM = 10
BBOB_TEST_INSTANCE = 2
INSTANCE_LOW, INSTANCE_HIGH = 3, 100  # MA-BBOB's BBOB instances, both ends included
OPTIMUM_BOX = 4.0         # the optimum is drawn uniformly in [-4, 4]^d


def draw_folds() -> dict:
    """The four folds of rule 7, drawn with one generator, numpy's
    ``default_rng(1)``: each group's functions are permuted, groups in order 1
    to 5, and the first four go to folds 1 to 4; then the four left over, in
    group order, are permuted and go one to each fold.

    Returns {fold: its six functions in ascending order}.
    """
    rng = np.random.default_rng(FOLD_SEED)
    folds = {1: [], 2: [], 3: [], 4: []}
    left_over = []
    for group in GROUPS:
        order = [int(f) for f in rng.permutation(group)]
        for fold, function in zip(folds, order[:4]):
            folds[fold].append(function)
        left_over += order[4:]
    for fold, function in zip(folds, rng.permutation(left_over)):
        folds[fold].append(int(function))
    return {fold: tuple(sorted(functions)) for fold, functions in folds.items()}


def fold_of(function: int, folds: dict) -> int:
    return next(fold for fold, functions in folds.items() if function in functions)


def train_problems() -> list:
    """The 1,440 training problems. Position k = 480 × dimension position +
    20 × (family − 1) + replicate; seed 10,000 + k, index 72 + k. Their
    feature sample seeds come from ``sample_seeds``."""
    out = []
    for p, d in enumerate(DIMENSIONS):
        for family in FAMILIES:
            for r in range(TRAIN_PER_FAMILY):
                k = 480 * p + 20 * (family - 1) + r
                out.append({"set": "train", "position": k, "dimension": d, "family": family,
                            "replicate": r, "seed": 10_000 + k, "index": 72 + k})
    return out


def test_problems() -> list:
    """The 720 MA-BBOB test problems. Position t = 240 × dimension position +
    10 × (family − 1) + replicate; seed 90,000 + t, index 2,000 + t."""
    out = []
    for p, d in enumerate(DIMENSIONS):
        for family in FAMILIES:
            for r in range(TEST_PER_FAMILY):
                t = 240 * p + 10 * (family - 1) + r
                out.append({"set": "test", "position": t, "dimension": d, "family": family,
                            "replicate": r, "seed": 90_000 + t, "index": 2_000 + t})
    return out


def bbob_test_problems() -> list:
    """The 72 BBOB test problems: ioh's 24 functions, instance 2. Position
    u = 24 × dimension position + (function − 1); index 3,000 + u. They have
    no problem seed."""
    out = []
    for p, d in enumerate(DIMENSIONS):
        for function in FAMILIES:
            u = 24 * p + function - 1
            out.append({"set": "test_bbob", "position": u, "dimension": d, "family": function,
                        "instance": BBOB_TEST_INSTANCE, "index": 3_000 + u})
    return out


def draw_makeup(seed: int, family: int, dimension: int, folds: dict) -> dict:
    """An MA-BBOB problem's makeup, drawn from numpy's ``default_rng(seed)`` in
    the order rule 6 gives (2026-12-07): the number of other functions (0, 1
    or 2, equally likely); which ones, without replacement, from the other
    five functions of the family's fold; one weight per function, uniform in
    [0, 1) and scaled to sum to 1, the largest to the family function and the
    rest to the others in the order drawn; one BBOB instance for each of the
    24 functions, uniform in 3 to 100; the optimum, uniform in [-4, 4]^d.

    Returns {"functions", "weights"} (family first), "instances" (24, for F1
    to F24; only those of the problem's functions matter) and "xopt".
    """
    rng = np.random.default_rng(seed)
    pool = [f for f in folds[fold_of(family, folds)] if f != family]
    n_others = int(rng.integers(0, 3))
    others = [int(f) for f in rng.choice(pool, size=n_others, replace=False)]
    drawn = rng.uniform(0.0, 1.0, size=1 + n_others)
    drawn = drawn / drawn.sum()
    top = int(np.argmax(drawn))
    weights = [float(drawn[top])] + [float(w) for w in np.delete(drawn, top)]
    instances = [int(i) for i in rng.integers(INSTANCE_LOW, INSTANCE_HIGH + 1, size=24)]
    xopt = [float(x) for x in rng.uniform(-OPTIMUM_BOX, OPTIMUM_BOX, size=dimension)]
    return {"functions": [family] + others, "weights": weights, "instances": instances,
            "xopt": xopt}


def build(makeup: dict):
    """ioh's ManyAffine problem for *makeup*, with ioh's default scale factors."""
    weights = [0.0] * 24
    for function, weight in zip(makeup["functions"], makeup["weights"]):
        weights[function - 1] = weight
    return ioh.problem.ManyAffine(makeup["xopt"], weights, makeup["instances"],
                                  len(makeup["xopt"]))


def check_makeup(makeup: dict, family: int, dimension: int, folds: dict) -> list:
    """What is wrong with *makeup* under rule 6, as a list of messages (empty
    if nothing). Builds the problem to check its optimum."""
    errors = []
    functions, weights = makeup["functions"], makeup["weights"]
    fold = folds[fold_of(family, folds)]
    if functions[0] != family or not 1 <= len(functions) <= 3 or len(set(functions)) != len(functions):
        errors.append(f"functions {functions}: the family first, then 0 to 2 others, all different")
    if any(f not in fold for f in functions):
        errors.append(f"functions {functions} not all in the family's fold {fold}")
    if len(weights) != len(functions) or min(weights) <= 0 or abs(sum(weights) - 1) > 1e-12:
        errors.append(f"weights {weights}: one per function, positive, summing to 1")
    if weights and weights[0] < max(weights):
        errors.append(f"weights {weights}: the family function's is not the largest")
    if len(makeup["instances"]) != 24 or not all(INSTANCE_LOW <= i <= INSTANCE_HIGH
                                                 for i in makeup["instances"]):
        errors.append("instances: 24 values from 3 to 100")
    xopt = makeup["xopt"]
    if len(xopt) != dimension or max(abs(x) for x in xopt) > OPTIMUM_BOX:
        errors.append(f"optimum: {dimension} values in [-4, 4]")
    problem = build(makeup)
    if list(problem.optimum.x) != xopt or problem(xopt) != problem.optimum.y:
        errors.append("ioh's optimum is not at the drawn location, or f there is not its value")
    return errors


def _join(values) -> str:
    return ";".join(repr(v) for v in values)


def problem_row(spec: dict, folds: dict, makeup: dict = None) -> dict:
    """A problem's row in its problem file. Floats are written in full, so
    that ``rebuild`` gives exactly the same problem."""
    row = {"set": spec["set"], "position": spec["position"], "index": spec["index"],
           "dimension": spec["dimension"], "family": spec["family"],
           "fold": fold_of(spec["family"], folds)}
    if spec["set"] == "test_bbob":
        row["instance"] = spec["instance"]
    else:
        row.update({"seed": spec["seed"], "replicate": spec["replicate"],
                    "functions": _join(makeup["functions"]), "weights": _join(makeup["weights"]),
                    "instances": _join(makeup["instances"]), "xopt": _join(makeup["xopt"])})
    row["f_opt"] = repr(float(rebuild(row).optimum.y))
    return row


def rebuild(row: dict):
    """The ioh problem of a row of a problem file."""
    if row["set"] == "test_bbob":
        return ioh.get_problem(int(row["family"]), int(row["instance"]), int(row["dimension"]))
    return build({"functions": [int(v) for v in row["functions"].split(";")],
                  "weights": [float(v) for v in row["weights"].split(";")],
                  "instances": [int(v) for v in row["instances"].split(";")],
                  "xopt": [float(v) for v in row["xopt"].split(";")]})


def sample_seeds(problem: dict) -> list:
    """The feature sample seeds of a problem, given as its spec or its row in
    a problem file (rule 9): 100,000 + 10k + s for s = 0 to 9 for training
    problem k; one seed, 150,000 + t or 160,000 + u, for a test problem."""
    position = int(problem["position"])
    if problem["set"] == "train":
        return [100_000 + 10 * position + s for s in range(SAMPLES_PER_TRAIN_PROBLEM)]
    return [(150_000 if problem["set"] == "test" else 160_000) + position]
