"""
pycma_algorithm.py
------------------
CMA-ES from pycma (the ``cma`` package), with the settings of rules.md,
rules 2 and 4: each start point drawn uniformly in [-4, 4]^d from the run's
seed, initial step size 2, the problem's bounds, pycma's defaults otherwise.
When CMA-ES stops on its own it restarts with twice the population (IPOP),
until the evaluation counter ends the run at its budget.
"""

import numpy as np

START_RANGE = 4.0    # start points are drawn uniformly in [-4, 4]^d
STEP_SIZE = 2.0      # initial step size
MAX_RESTARTS = 1000  # never reached: the budget ends the run first


class PycmaAlgorithm:
    """Same interface as ``EvolutionaryAlgorithm`` and ``MealpyAlgorithm``.

    Parameters
    ----------
    config : dict
        ``seed`` (int) is required; other keys are ignored.

    Attributes
    ----------
    restarts : int
        Restarts made so far in the current run.
    """

    def __init__(self, config: dict):
        self.config = config
        self.seed = int(config["seed"])
        self.restarts = 0
        self.history: list = []

    def run(self, problem):
        """Run on *problem*, which must stop the run at its budget, as
        ``EvaluationCounter`` does. Returns (best_solution, best_fitness) if
        pycma ever finishes on its own."""
        import cma  # local import keeps cma optional at module load

        lower, upper = (np.asarray(b, dtype=float) for b in problem.bounds())
        rng = np.random.default_rng(self.seed)
        starts = 0

        def start_point():
            nonlocal starts
            starts += 1
            self.restarts = starts - 1
            return rng.uniform(-START_RANGE, START_RANGE, len(lower))

        options = {"bounds": [list(lower), list(upper)], "seed": self.seed, "verbose": -9}
        x_best, es = cma.fmin2(lambda x: problem.evaluate(x), start_point, STEP_SIZE,
                               options, restarts=MAX_RESTARTS, incpopsize=2)
        return np.asarray(x_best, dtype=float), float(es.result.fbest)

    def __repr__(self):
        return f"PycmaAlgorithm(seed={self.seed})"
