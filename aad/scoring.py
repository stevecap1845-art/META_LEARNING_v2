"""
scoring.py
----------
Scores (rules.md, rule 11), with failed runs and invalid answers scored as
rule 12 says. Lower is better everywhere: -8 means the optimum was reached.
"""

import math

import numpy as np
from scipy.stats import rankdata

FLOOR = 1e-8


def run_score(f_minus_fopt: float) -> float:
    """log10 of a run's distance to the optimum, floored at 1e-8."""
    return math.log10(max(f_minus_fopt, FLOOR))


def run_scores(records: list) -> list:
    """Scores of all runs on one problem, in order. A failed run gets the
    worst score among the runs on that problem that did not fail (rule 12)."""
    ok = [run_score(r["f_minus_fopt"]) for r in records if r["failure"] is None]
    if not ok:
        raise ValueError("every run on this problem failed; it has no score")
    worst = max(ok)
    return [worst if r["failure"] is not None else run_score(r["f_minus_fopt"])
            for r in records]


def candidate_score(scores) -> float:
    """A candidate's score on a problem: the mean of its runs' scores."""
    return float(np.mean(scores))


def random_choice_score(candidate_scores) -> float:
    """What a random pick scores on a problem: the mean of all candidates'
    scores. An invalid LLM answer gets this score (rule 12)."""
    return float(np.mean(candidate_scores))


def gap_closed(method, sbs, vbs) -> float:
    """Share of the SBS-to-VBS gap a method closes, on scores averaged over
    all problems: 1 is the VBS, 0 the SBS, below 0 worse than the SBS."""
    gap = np.mean(sbs) - np.mean(vbs)
    return float((np.mean(sbs) - np.mean(method)) / gap) if gap > 0 else math.nan


def scaled_rank(candidate_scores, chosen: int) -> float:
    """Rank of candidate *chosen* among all candidates on one problem, scaled
    from 0 (best) to 1 (worst). Tied candidates share their average rank."""
    ranks = rankdata(candidate_scores, method="average")
    return float((ranks[chosen] - 1) / (len(candidate_scores) - 1))
