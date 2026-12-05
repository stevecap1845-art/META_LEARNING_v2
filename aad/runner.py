"""
runner.py
---------
Run one candidate on one problem with an exact budget and a seed
(rules.md, rules 4, 9 and 12), and return one record.
"""

import contextlib
import io
import random
import time
import warnings

import numpy as np

from .budget import Budget, EvaluationCounter
from .candidates import Candidate, candidate_config
from .evolutionary_algorithm import build_algorithm


def problem_id(problem) -> str:
    """Short name of an ioh problem: function, instance and dimension."""
    meta = problem.meta_data
    return f"F{meta.problem_id}_i{meta.instance}_d{meta.n_variables}"


def run_candidate(candidate: Candidate, problem, budget: int, seed: int) -> dict:
    """Run *candidate* on the ioh *problem* with *budget* evaluations.

    Python's and numpy's global generators are seeded with *seed* before the
    run, as well as the algorithm itself (rule 9). The run stops at exactly
    its budget (rule 4). An error, or a NaN or infinite value, is recorded as
    a failure, and the caller goes on with the next run (rule 12).

    Returns
    -------
    dict with the candidate, problem, seed, budget, evaluations used, best
    fitness value, f - f_opt, the best f - f_opt after every 5% of the budget
    (``checkpoints``), time in seconds, restarts (pycma only), points
    evaluated outside the box, and ``failure`` (None, or the error).
    """
    counter = EvaluationCounter(problem, budget)
    random.seed(seed)
    np.random.seed(seed)
    algorithm = None
    failure = None
    start = time.perf_counter()
    try:
        algorithm = build_algorithm(candidate_config(candidate, budget, seed))
        with contextlib.redirect_stdout(io.StringIO()), warnings.catch_warnings():
            warnings.simplefilter("ignore")
            algorithm.run(counter)
    except Budget:
        pass
    except Exception as exc:  # rule 12: record it, never stop the caller
        failure = f"{type(exc).__name__}: {exc}"
    return {
        "candidate": candidate.id,
        "problem": problem_id(problem),
        "seed": seed,
        "budget": budget,
        "evaluations": counter.calls,
        "best_fitness": counter.best_fitness,
        "f_minus_fopt": counter.best_error,
        "checkpoints": list(counter.checkpoints),
        "seconds": round(time.perf_counter() - start, 3),
        "restarts": getattr(algorithm, "restarts", 0),
        "outside": counter.outside,
        "failure": failure,
    }
