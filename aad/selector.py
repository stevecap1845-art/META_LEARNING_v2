"""
selector.py
-----------
The study's meta-learner (RQ1): it picks one of the 92 candidates for a
problem from the scores the surrogate predicts for them (lower is better).
Phase 7 compares three ways of picking (its plan, decision 3):

- top pick: the best-predicted candidate;
- SBS unless: the SBS, unless the top pick is predicted 0.25 or more better;
- race: the three best-predicted candidates each run the first 5% of their
  budget, and the leader carries on.

A prediction is never taken for a result (defect D8): a pick's score always
comes from real runs.
"""

import math

import numpy as np

from .budget import EvaluationCounter
from .features import POINTS_PER_DIMENSION

FULL = 2000    # B = 2,000 x d (rule 3)
MARGIN = 0.25  # the smallest difference worth finding (rule 14)
RACERS = 3


def fill_missing(X, dimensions, train):
    """The features with each missing (NaN) value replaced by the median of
    that feature over the problems of the same dimension in *train*, the mask
    of the problems the model learns from (rule 10, entry of 2026-12-21).
    *X* is problems x features; *dimensions* holds each problem's dimension."""
    X = np.array(X, dtype=float)
    dimensions, train = np.asarray(dimensions), np.asarray(train)
    for problem, feature in zip(*np.nonzero(np.isnan(X))):
        alike = train & (dimensions == dimensions[problem])
        X[problem, feature] = np.nanmedian(X[alike, feature])
    return X


def top_pick(predicted) -> int:
    """The candidate with the lowest predicted score; a tie goes to the first."""
    return int(np.argmin(predicted))


def sbs_unless(predicted, sbs: int) -> int:
    """The top pick if it is predicted 0.25 or more better than *sbs*, else *sbs*."""
    best = top_pick(predicted)
    return best if predicted[sbs] - predicted[best] >= MARGIN else sbs


def racers(predicted):
    """The three best-predicted candidates, best first."""
    return np.argsort(predicted, kind="stable")[:RACERS]


def race_end(dimension: int) -> int:
    """The 5% mark (1 to 20) the race's winner runs to: the last one that
    keeps the feature sample, the other racers' first 5% and the winner's run
    within B. The marks are those of an ``EvaluationCounter`` at B - S."""
    sample = POINTS_PER_DIMENSION * dimension
    budget = FULL * dimension - sample
    marks = [math.ceil(budget * k / EvaluationCounter.CHECKPOINTS)
             for k in range(1, EvaluationCounter.CHECKPOINTS + 1)]
    return sum(sample + (RACERS - 1) * marks[0] + mark <= FULL * dimension for mark in marks)


def race(at_start, at_end):
    """The race on one problem, run by run. *at_start* and *at_end* hold the
    racers' best f - f_opt at the first 5% mark and at the winner's last mark
    (racers in the order of ``racers`` x runs). The lowest at the first mark
    carries on, a tie going to the better predicted. Returns (the winning
    racer of each run, its best f - f_opt at its last mark), which is also
    the best of everything the race ran."""
    winner = np.argmin(at_start, axis=0)
    return winner, np.asarray(at_end)[winner, np.arange(len(winner))]
