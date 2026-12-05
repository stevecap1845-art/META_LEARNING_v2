"""
budget.py
---------
Counting function evaluations (rules.md, rule 4).

``EvaluationCounter`` wraps an ioh problem and offers the interface the
algorithm classes use (``evaluate`` and ``bounds``). It counts every call,
stops the run at exactly its budget by raising ``Budget``, and keeps the
best point's fitness value and f - f_opt, with the best f - f_opt after every
5% of the budget. A run's result is read from the counter, never from the
algorithm's own report (defect D15).
"""

import math

import numpy as np


class Budget(Exception):
    """Raised when a run asks for one evaluation more than its budget."""


class NonFiniteValue(ArithmeticError):
    """Raised when the objective returns NaN or infinity (rule 12)."""


class EvaluationCounter:
    """An ioh problem with an evaluation budget.

    The algorithm sees the problem's fitness value f(x), as in any black-box
    setting; the counter records f - f_opt alongside it.

    Parameters
    ----------
    problem : ioh problem
        Called with a point; ``problem.optimum.y`` is f_opt and
        ``problem.bounds`` holds the box.
    budget : int
        Number of evaluations the run may make.
    """

    CHECKPOINTS = 20  # the best f - f_opt after every 5% of the budget

    def __init__(self, problem, budget: int):
        if budget < 1:
            raise ValueError(f"budget must be at least 1, got {budget}")
        self.problem = problem
        self.budget = int(budget)
        self.f_opt = float(problem.optimum.y)
        self.lower = np.asarray(problem.bounds.lb, dtype=float)
        self.upper = np.asarray(problem.bounds.ub, dtype=float)
        self.calls = 0
        self.outside = 0  # evaluated points outside the box
        self.best_fitness = math.inf
        self.best_error = math.inf
        self.checkpoints = [None] * self.CHECKPOINTS
        # evaluation numbers after which each checkpoint is taken
        self._marks = [math.ceil(self.budget * k / self.CHECKPOINTS)
                       for k in range(1, self.CHECKPOINTS + 1)]
        self._next_mark = 0

    def bounds(self):
        return self.lower, self.upper

    def is_multiobjective(self):
        return False

    @property
    def dimension(self):
        return len(self.lower)

    def evaluate(self, x):
        if self.calls >= self.budget:
            raise Budget
        x = np.asarray(x, dtype=float)
        self.calls += 1
        if np.any(x < self.lower) or np.any(x > self.upper):
            self.outside += 1
        fitness = float(self.problem(x))
        if not math.isfinite(fitness):
            raise NonFiniteValue(f"objective returned {fitness} at evaluation {self.calls}")
        error = fitness - self.f_opt
        if error < self.best_error:
            self.best_error, self.best_fitness = error, fitness
        while self._next_mark < self.CHECKPOINTS and self.calls >= self._marks[self._next_mark]:
            self.checkpoints[self._next_mark] = self.best_error
            self._next_mark += 1
        return fitness
