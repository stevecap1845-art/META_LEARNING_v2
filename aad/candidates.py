"""
candidates.py
-------------
The study's 92 candidates (rules.md, rules 1 and 2) and each one's number of
generations for a given budget (rule 4).

A candidate is one algorithm with one population size:

- the repository's ``ea``: 2 selections × 2 crossovers × 2 mutations, each
  with population 20, 50 or 100 (24);
- 22 mealpy algorithms, each with population 20, 50 or 100 (66);
- mealpy's SA once, with its default population of 2 (1);
- CMA-ES from pycma, with pycma's own population size (1).

mealpy's CMA_ES is not a candidate (rule 1).
"""

import itertools
import math
from dataclasses import dataclass

POPULATIONS = (20, 50, 100)

EA_OPERATORS = tuple(itertools.product(
    ("tournament", "roulette"), ("sbx", "uniform"), ("gaussian", "polynomial")))

MEALPY_ALGORITHMS = (
    "ABC", "AO", "AOA", "ARO", "BBO", "DE", "EO", "GA", "GJO", "GWO", "HBA",
    "HHO", "JADE", "L_SHADE", "MPA", "MVO", "PSO", "RIME", "SCA", "SHADE",
    "SMA", "WOA",
)

# Settings changed from mealpy 3.0.2's defaults (rule 2); every other setting
# keeps its default.
CHANGED_SETTINGS = {"DE": (("wf", 0.5),)}

SA_POPULATION = 2


@dataclass(frozen=True)
class Candidate:
    id: str
    algorithm: str            # "ea", a mealpy key, or "CMAES" for pycma
    population: int = None    # None for pycma, which sets its own
    operators: tuple = ()     # ea only: (selection, crossover, mutation)
    settings: tuple = ()      # mealpy only: (name, value) pairs changed from the defaults


def _all_candidates():
    out = [Candidate(f"ea-{'-'.join(ops)}-p{pop}", "ea", pop, operators=ops)
           for ops in EA_OPERATORS for pop in POPULATIONS]
    out += [Candidate(f"{key}-p{pop}", key, pop, settings=CHANGED_SETTINGS.get(key, ()))
            for key in MEALPY_ALGORITHMS for pop in POPULATIONS]
    out.append(Candidate(f"SA-p{SA_POPULATION}", "SA", SA_POPULATION))
    out.append(Candidate("CMAES", "CMAES"))
    return tuple(out)


CANDIDATES = _all_candidates()

# Random search: the screening pilot's reference, not a candidate (rule 13)
RANDOM_SEARCH = Candidate("random-search", "random")

# Algorithms that run until the budget ends them, with no generation count
NO_GENERATIONS = ("CMAES", "random")


def evaluations_per_generation(algorithm: str, population: int) -> float:
    """Evaluations one generation spends, from the Phase 0 audit and checked
    again in Phase 2: one population for most algorithms, two for ABC, one
    population plus one evaluation for EO, one evaluation for SA. HHO's count
    varies between 1.7 and 1.9 populations; the lower value makes every run
    reach its budget."""
    if algorithm == "ABC":
        return 2 * population
    if algorithm == "EO":
        return population + 1
    if algorithm == "HHO":
        return 1.7 * population
    if algorithm == "SA":
        return 1
    return population


def generations(candidate: Candidate, budget: int):
    """⌈(budget − first population) ÷ evaluations per generation⌉, so the run
    reaches its budget and the evaluation counter stops it there (rule 4).
    None for pycma, which restarts until the budget is used, and for random
    search."""
    if candidate.algorithm in NO_GENERATIONS:
        return None
    rest = budget - candidate.population
    per_generation = evaluations_per_generation(candidate.algorithm, candidate.population)
    return max(1, math.ceil(rest / per_generation))


def candidate_config(candidate: Candidate, budget: int, seed: int) -> dict:
    """The configuration ``build_algorithm`` takes for this candidate."""
    config = {"algorithm": candidate.algorithm, "seed": seed}
    if candidate.algorithm in NO_GENERATIONS:
        return config
    config["population_size"] = candidate.population
    config["max_generations"] = generations(candidate, budget)
    if candidate.algorithm == "ea":
        config.update(zip(("selection", "crossover", "mutation"), candidate.operators))
    else:
        config["settings"] = dict(candidate.settings)
    return config
