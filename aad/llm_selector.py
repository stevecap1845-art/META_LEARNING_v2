"""
llm_selector.py
---------------
The study's LLM recommender (RQ1; rules.md, rule 15): the question put to
the LLM about a problem, and the pick made from its answers.

The question holds the 32 kept features with a one-line meaning each, the
dimension, the budget, how a result is judged, and the 92 candidates. It
never says which problem it is, and it holds no result of any run.
``scripts/phase8_ask.py`` puts the questions to the LLM and reads its answers.
"""

import math

import numpy as np

from .candidates import CANDIDATES
from .features import POINTS_PER_DIMENSION
from .selector import FULL

PROMPT_VERSION = 1  # goes up by one whenever the wording changes
REPEATS = 5         # each question is asked this many times
RUNS = 30           # a candidate's runs per problem (rule 8)

ALGORITHMS = {
    "ABC": "artificial bee colony",
    "AO": "Aquila optimizer",
    "AOA": "arithmetic optimization algorithm",
    "ARO": "artificial rabbits optimization",
    "BBO": "biogeography-based optimization",
    "CMAES": "CMA-ES",
    "DE": "differential evolution (DE/rand/1, F = 0.5, CR = 0.9)",
    "EO": "equilibrium optimizer",
    "GA": "genetic algorithm with tournament selection, uniform crossover and mutation that redraws single "
          "variables at random",
    "GJO": "golden jackal optimization",
    "GWO": "grey wolf optimizer",
    "HBA": "honey badger algorithm",
    "HHO": "Harris hawks optimization",
    "JADE": "JADE, an adaptive differential evolution",
    "L_SHADE": "L-SHADE, a variant of SHADE",
    "MPA": "marine predators algorithm",
    "MVO": "multi-verse optimizer",
    "PSO": "particle swarm optimization",
    "RIME": "RIME, an optimizer modelled on the growth of rime ice",
    "SA": "simulated annealing",
    "SCA": "sine cosine algorithm",
    "SHADE": "SHADE, an adaptive differential evolution with a success history",
    "SMA": "slime mould algorithm",
    "WOA": "whale optimization algorithm",
}
OPERATORS = {"sbx": "SBX", "gaussian": "Gaussian"}  # the others are written as they are

# What each kept feature (rule 10) is, from pflacco 1.2.2's own code
MEANINGS = {
    "ela_meta.lin_simple.adj_r2":
        "how well a linear model fits the sample: adjusted R2, 1 is a perfect fit and 0 is no fit",
    "ela_meta.lin_simple.intercept": "the linear model's value at the centre of the box",
    "ela_meta.lin_simple.coef.max": "the linear model's largest coefficient, in absolute value",
    "ela_meta.lin_simple.coef.max_by_min":
        "the linear model's largest coefficient divided by its smallest, both in absolute value",
    "ela_meta.lin_w_interact.adj_r2": "adjusted R2 of a linear model with the products of two variables added",
    "ela_meta.quad_simple.adj_r2": "adjusted R2 of a quadratic model without products of different variables",
    "ela_meta.quad_w_interact.adj_r2": "adjusted R2 of the quadratic model with the products of every two of its "
                                       "terms added",
    "ela_distr.skewness": "skewness of the objective values; above 0: a few points are much worse than the rest, "
                          "below 0: a few are much better",
    "ela_distr.kurtosis": "excess kurtosis of the objective values; 0 for a normal distribution, higher for "
                          "heavier tails",
    "ela_level.mmce_lda_25": "share of points on the wrong side when a linear boundary separates the best 25% of the "
                             "points from the rest, cross-validated; calling every point one of the rest gives 0.25",
    "ela_level.mmce_qda_25": "the same share with a quadratic boundary, best 25% against the rest",
    "ela_level.lda_qda_25": "the linear boundary's share divided by the quadratic one's, best 25% against the rest; "
                            "above 1: the quadratic boundary separates better",
    "ela_level.mmce_lda_50": "share of points on the wrong side when a linear boundary separates the better half of "
                             "the points from the worse half, cross-validated; 0.5 is chance",
    "ela_level.mmce_qda_50": "the same share with a quadratic boundary, better half against worse half",
    "ela_level.lda_qda_50": "the linear boundary's share divided by the quadratic one's, better half against worse "
                            "half; above 1: the quadratic boundary separates better",
    "pca.expl_var.cor_init": "share of the principal components needed to explain 90% of the variance of the "
                             "variables and the objective value together",
    "pca.expl_var_PC1.cor_init": "share of that variance explained by the first principal component; higher when the "
                                 "objective value follows the variables linearly",
    "nbc.nn_nb.sd_ratio": "standard deviation of the points' distances to their nearest neighbour, divided by that "
                          "of their distances to their nearest better neighbour",
    "nbc.nb_fitness.cor": "correlation between a point's objective value and the number of points whose nearest "
                          "better neighbour it is; more negative: better points are that for more points",
    **{f"disp.{how}_{average}_{share}":
       f"{average} distance between the best {int(share)}% of the points, {word} the {average} distance between all "
       f"points; below {limit}: the best points lie closer together"
       for how, word, limit in (("ratio", "divided by", 1), ("diff", "minus", 0))
       for average in ("mean", "median") for share in ("05", "10", "25")},
    "ic.eps_ratio": "log10 of a slope, from a path that steps from each point to a near one: the largest slope that "
                    "can count as flat while more than half of the path's changes between up and down remain; higher: "
                    "steeper ups and downs",
}


def describe(candidate, dimension: int) -> str:
    """What the question says about *candidate*: its algorithm with its
    population and, where it has a choice of them, its operators."""
    if candidate.algorithm == "ea":
        selection, crossover, mutation = (OPERATORS.get(name, name) for name in candidate.operators)
        text = f"evolutionary algorithm with {selection} selection, {crossover} crossover and {mutation} mutation"
    else:
        text = ALGORITHMS[candidate.algorithm]
    if candidate.algorithm == "CMAES":  # pycma's default population, and rule 4's restarts
        return (f"{text}, starting with its default population of {4 + int(3 * math.log(dimension))}; when it stops "
                "early, it restarts with twice the population")
    shrinks = ", which does not shrink here" if candidate.algorithm == "L_SHADE" else ""  # mealpy keeps it constant
    return f"{text}, population {candidate.population}{shrinks}"


def question(dimension: int, features: dict, seed: int) -> str:
    """The question about a problem with these *features* ({name: value}). The
    candidates stand in a random order drawn from *seed*, the call's own."""
    sample = POINTS_PER_DIMENSION * dimension
    order = np.random.default_rng(seed).permutation(len(CANDIDATES))
    return "\n".join([
        "Choose an optimisation algorithm for a minimisation problem.",
        "",
        f"You are not told which problem it is. You see {len(features)} features computed from a sample of the "
        f"problem, and a list of {len(CANDIDATES)} algorithms to choose from.",
        "",
        f"The problem has {dimension} continuous variables, each between -5 and 5. The sample has {sample:,} points "
        "spread evenly over this box. Before the features were computed, the objective values of the sample were "
        "scaled so that the lowest is 0 and the highest is 1. The best points are those with the lowest values.",
        "",
        f"The algorithm you choose runs {RUNS} times on the problem, each time with "
        f"{FULL * dimension - sample:,} function evaluations and without the points of the sample. A run's result is "
        "log10 of the distance between the best value it found and the lowest possible value; a distance below 1e-8 "
        f"counts as 1e-8. The algorithm's result is the mean over the {RUNS} runs. Lower is better.",
        "",
        "Features:",
        *(f"{name} = {value:.4g} ({MEANINGS[name]})" for name, value in features.items()),
        "",
        "Algorithms, each with fixed settings that were not tuned for any problem:",
        *(f"{CANDIDATES[c].id}: {describe(CANDIDATES[c], dimension)}" for c in order),
        "",
        "Which three of these algorithms do you expect to get the lowest result on this problem? Give their names "
        "exactly as in the list, the best one first, as JSON and nothing else:",
        '{"first": "...", "second": "...", "third": "..."}'])


def pick(first_choices):
    """The LLM's pick on a problem: the most frequent of its valid first
    choices, given in the order of the calls with None for an invalid call. A
    tie goes to the name that came first. None if no call was valid."""
    valid = [name for name in first_choices if name is not None]
    return max(valid, key=valid.count, default=None)
