"""
random_search.py
----------------
Random search, the screening pilot's reference (rules.md, rule 13): points
drawn uniformly in the problem's box, from a generator seeded with the run's
seed, until the evaluation counter ends the run at its budget. It is not one
of the 92 candidates.
"""

import numpy as np


class RandomSearch:
    """Same interface as the other algorithm classes.

    Parameters
    ----------
    config : dict
        ``seed`` (int) is required; other keys are ignored.
    """

    def __init__(self, config: dict):
        self.config = config
        self.seed = int(config["seed"])
        self.history: list = []

    def run(self, problem):
        """Evaluate random points until *problem* stops the run, as
        ``EvaluationCounter`` does at its budget."""
        lower, upper = (np.asarray(b, dtype=float) for b in problem.bounds())
        rng = np.random.default_rng(self.seed)
        while True:
            problem.evaluate(rng.uniform(lower, upper))

    def __repr__(self):
        return f"RandomSearch(seed={self.seed})"
