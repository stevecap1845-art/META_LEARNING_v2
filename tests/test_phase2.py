"""
tests/test_phase2.py
--------------------
Tests for the Phase 2 code foundations: seeds, the evaluation counter, the
92 candidates, pycma, the runner, scoring, the pflacco bridge, and the fixes
to defects D1, D2, D3, D10 and D16.
Run with:  python -m pytest tests/ -v
"""

import math
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import ioh
import numpy as np
import pytest

from aad.budget import Budget, EvaluationCounter, NonFiniteValue
from aad.candidates import (CANDIDATES, MEALPY_ALGORITHMS, POPULATIONS, Candidate,
                            candidate_config, evaluations_per_generation, generations)
from aad.config_space import EA_CONFIG_SPACE, MEALPY_ALGORITHM_KEYS
from aad.evaluation import EvaluationFramework
from aad.evolutionary_algorithm import EvolutionaryAlgorithm, build_algorithm
from aad.features import compute_features, pflacco_python, sobol_sample
from aad.llm_designer import LLMDesigner
from aad.mealpy_algorithms import MealpyAlgorithm
from aad.meta_learner import EA_Designer
from aad.problems import SphereProblem
from aad.pycma_algorithm import PycmaAlgorithm
from aad.runner import run_candidate
from aad.scoring import (candidate_score, gap_closed, random_choice_score, run_score,
                         run_scores, scaled_rank)
from aad.seeds import check_ranges, run_seed

BY_ID = {c.id: c for c in CANDIDATES}


class FakeProblem:
    """An ioh-like problem whose objective is given as a function."""

    def __init__(self, objective, dim=2, f_opt=1.0):
        self.objective = objective
        self.optimum = SimpleNamespace(y=f_opt)
        self.bounds = SimpleNamespace(lb=np.full(dim, -5.0), ub=np.full(dim, 5.0))
        self.meta_data = SimpleNamespace(problem_id=0, instance=1, n_variables=dim)
        self.calls = 0

    def __call__(self, x):
        self.calls += 1
        return self.objective(self.calls, np.asarray(x))


def sphere_plus_one(_, x):
    return float(np.sum(x ** 2)) + 1.0


# ---------------------------------------------------------------------------
# Seeds (rule 9)
# ---------------------------------------------------------------------------

class TestSeeds:
    def test_run_seed_formula(self):
        assert run_seed(0, 0) == 1_000_000
        assert run_seed(3, 7) == 1_003_007

    def test_run_seed_rejects_bad_input(self):
        with pytest.raises(ValueError):
            run_seed(-1, 0)
        with pytest.raises(ValueError):
            run_seed(0, 1000)

    def test_ranges_do_not_overlap(self):
        check_ranges()

    def test_overlap_is_caught(self):
        with pytest.raises(ValueError):
            check_ranges({"a": (1, 10), "b": (5, 20)})


# ---------------------------------------------------------------------------
# Evaluation counter (rule 4)
# ---------------------------------------------------------------------------

class TestEvaluationCounter:
    def test_stops_at_exactly_the_budget(self):
        counter = EvaluationCounter(FakeProblem(sphere_plus_one), budget=10)
        for _ in range(10):
            counter.evaluate([1.0, 1.0])
        with pytest.raises(Budget):
            counter.evaluate([1.0, 1.0])
        assert counter.calls == 10

    def test_keeps_best_fitness_and_distance_to_optimum(self):
        counter = EvaluationCounter(FakeProblem(sphere_plus_one), budget=10)
        returned = [counter.evaluate(x) for x in ([2.0, 0.0], [1.0, 0.0], [3.0, 0.0])]
        assert returned == [5.0, 2.0, 10.0]  # the algorithm sees f(x) itself
        assert counter.best_fitness == 2.0
        assert counter.best_error == 1.0     # f - f_opt, with f_opt = 1

    def test_checkpoints_every_five_percent(self):
        counter = EvaluationCounter(FakeProblem(sphere_plus_one), budget=40)
        for k in range(40):
            counter.evaluate([10.0 / (k + 1), 0.0])  # improves at every call
        assert len(counter.checkpoints) == 20
        assert all(c is not None for c in counter.checkpoints)
        assert counter.checkpoints == sorted(counter.checkpoints, reverse=True)
        assert counter.checkpoints[0] == pytest.approx((10.0 / 2) ** 2)  # after 2 of 40
        assert counter.checkpoints[-1] == counter.best_error

    def test_non_finite_value_raises(self):
        counter = EvaluationCounter(FakeProblem(lambda n, x: math.nan), budget=10)
        with pytest.raises(NonFiniteValue):
            counter.evaluate([0.0, 0.0])

    def test_counts_points_outside_the_box(self):
        counter = EvaluationCounter(FakeProblem(sphere_plus_one), budget=10)
        counter.evaluate([6.0, 0.0])
        counter.evaluate([0.0, 0.0])
        assert counter.outside == 1


# ---------------------------------------------------------------------------
# Candidates (rules 1, 2 and 4)
# ---------------------------------------------------------------------------

class TestCandidates:
    def test_there_are_92_with_unique_ids(self):
        assert len(CANDIDATES) == 92
        assert len({c.id for c in CANDIDATES}) == 92

    def test_composition(self):
        algorithms = [c.algorithm for c in CANDIDATES]
        assert algorithms.count("ea") == 24
        assert sum(algorithms.count(k) for k in MEALPY_ALGORITHMS) == 66
        assert algorithms.count("SA") == 1 and BY_ID["SA-p2"].population == 2
        assert algorithms.count("CMAES") == 1
        assert "CMA_ES" not in algorithms

    def test_de_uses_f_one_half(self):
        for pop in POPULATIONS:
            config = candidate_config(BY_ID[f"DE-p{pop}"], 10_000, 1)
            assert config["settings"] == {"wf": 0.5}
            assert MealpyAlgorithm(config)._make_model().wf == 0.5

    def test_other_mealpy_settings_stay_at_defaults(self):
        for key in MEALPY_ALGORITHMS:
            if key != "DE":
                assert candidate_config(BY_ID[f"{key}-p20"], 10_000, 1)["settings"] == {}

    def test_generations_from_the_budget(self):
        assert generations(BY_ID["PSO-p50"], 10_000) == 199    # (10,000 - 50) / 50
        assert generations(BY_ID["ABC-p50"], 10_000) == 100    # / 100
        assert generations(BY_ID["EO-p50"], 10_000) == 196     # / 51
        assert generations(BY_ID["HHO-p50"], 10_000) == 118    # / 85
        assert generations(BY_ID["SA-p2"], 10_000) == 9_998    # / 1
        assert generations(BY_ID["CMAES"], 10_000) is None

    def test_ea_config_names_its_operators(self):
        config = candidate_config(BY_ID["ea-roulette-uniform-polynomial-p100"], 10_000, 1)
        assert (config["selection"], config["crossover"], config["mutation"]) == (
            "roulette", "uniform", "polynomial")
        assert isinstance(build_algorithm(config), EvolutionaryAlgorithm)

    @pytest.mark.parametrize("key", MEALPY_ALGORITHMS + ("SA",))
    def test_evaluations_per_generation_as_assumed(self, key):
        """Rule 4 sets generations from these rates; measure them again.
        A measured rate below the one assumed would leave budget unused."""
        pops = (2,) if key == "SA" else POPULATIONS
        for pop in pops:
            calls = []
            for gens in (2, 4):
                counter = EvaluationCounter(ioh.get_problem(1, 1, 5), budget=10 ** 9)
                MealpyAlgorithm({"algorithm": key, "population_size": pop,
                                 "max_generations": gens, "seed": 1}).run(counter)
                calls.append(counter.calls)
            measured = (calls[1] - calls[0]) / 2
            assumed = evaluations_per_generation(key, pop)
            if key == "HHO":
                assert assumed <= measured <= 2 * pop
            else:
                assert measured == assumed
                assert calls[0] - 2 * assumed == pop  # first population


# ---------------------------------------------------------------------------
# pycma (rules 1, 2 and 4)
# ---------------------------------------------------------------------------

class TestPycma:
    def test_restarts_until_the_budget_is_used(self):
        counter = EvaluationCounter(ioh.get_problem(15, 1, 5), budget=3_000)
        algorithm = PycmaAlgorithm({"seed": 1})
        with pytest.raises(Budget):
            algorithm.run(counter)
        assert counter.calls == 3_000
        assert algorithm.restarts >= 1
        assert counter.outside == 0

    def test_built_by_name(self):
        assert isinstance(build_algorithm({"algorithm": "CMAES", "seed": 1}), PycmaAlgorithm)


# ---------------------------------------------------------------------------
# Runner (rules 4, 9 and 12)
# ---------------------------------------------------------------------------

def _without_time(record):
    return {k: v for k, v in record.items() if k != "seconds"}


class TestRunner:
    @pytest.mark.parametrize("cid", ["ea-roulette-uniform-polynomial-p50", "DE-p20", "ABC-p100",
                                     "HHO-p50", "EO-p100", "SA-p2", "CMAES"])
    def test_exact_budget_and_repeatable(self, cid):
        first = run_candidate(BY_ID[cid], ioh.get_problem(15, 1, 5), 1_000, run_seed(0, 0))
        again = run_candidate(BY_ID[cid], ioh.get_problem(15, 1, 5), 1_000, run_seed(0, 0))
        assert first["failure"] is None
        assert first["evaluations"] == 1_000
        assert first["outside"] == 0
        assert _without_time(first) == _without_time(again)

    def test_a_different_seed_gives_a_different_run(self):
        a = run_candidate(BY_ID["PSO-p20"], ioh.get_problem(15, 1, 5), 1_000, run_seed(0, 0))
        b = run_candidate(BY_ID["PSO-p20"], ioh.get_problem(15, 1, 5), 1_000, run_seed(0, 1))
        assert a["f_minus_fopt"] != b["f_minus_fopt"]

    def test_an_error_is_recorded_not_raised(self):
        def breaks_at_call_5(n, x):
            if n == 5:
                raise RuntimeError("broken objective")
            return sphere_plus_one(n, x)
        record = run_candidate(BY_ID["PSO-p20"], FakeProblem(breaks_at_call_5), 1_000, 1)
        assert record["failure"] == "RuntimeError: broken objective"
        assert record["evaluations"] == 5

    def test_nan_is_recorded_as_a_failure(self):
        record = run_candidate(BY_ID["PSO-p20"], FakeProblem(lambda n, x: math.nan), 1_000, 1)
        assert record["failure"].startswith("NonFiniteValue")


# ---------------------------------------------------------------------------
# Scoring (rules 11 and 12)
# ---------------------------------------------------------------------------

class TestScoring:
    def test_run_score(self):
        assert run_score(100.0) == pytest.approx(2.0)
        assert run_score(1e-12) == -8.0  # floored at 1e-8
        assert run_score(0.0) == -8.0

    def test_failed_run_gets_the_worst_score(self):
        records = [{"f_minus_fopt": 1.0, "failure": None},
                   {"f_minus_fopt": 100.0, "failure": None},
                   {"f_minus_fopt": math.inf, "failure": "RuntimeError: x"}]
        assert run_scores(records) == [0.0, 2.0, 2.0]

    def test_all_failed_raises(self):
        with pytest.raises(ValueError):
            run_scores([{"f_minus_fopt": math.inf, "failure": "x"}])

    def test_means(self):
        assert candidate_score([1.0, 2.0, 3.0]) == 2.0
        assert random_choice_score([0.0, -8.0, 2.0]) == pytest.approx(-2.0)

    def test_gap_closed(self):
        assert gap_closed(method=[1.0], sbs=[2.0], vbs=[0.0]) == 0.5
        assert gap_closed(method=[0.0], sbs=[2.0], vbs=[0.0]) == 1.0
        assert math.isnan(gap_closed(method=[1.0], sbs=[1.0], vbs=[1.0]))

    def test_scaled_rank(self):
        assert scaled_rank([0.0, 1.0, 2.0], chosen=0) == 0.0
        assert scaled_rank([0.0, 1.0, 2.0], chosen=2) == 1.0
        assert scaled_rank([0.0, 1.0, 1.0], chosen=1) == 0.75  # tied: average rank 2.5


# ---------------------------------------------------------------------------
# pflacco bridge (rule 10)
# ---------------------------------------------------------------------------

needs_pflacco = pytest.mark.skipif(not os.path.exists(pflacco_python()),
                                   reason=".venv-pflacco is not installed")


class TestFeatures:
    def test_sobol_sample(self):
        X = sobol_sample(3, seed=100_000)
        assert X.shape == (150, 3)
        assert X.min() >= -5.0 and X.max() <= 5.0
        assert np.array_equal(X, sobol_sample(3, seed=100_000))
        assert not np.array_equal(X, sobol_sample(3, seed=100_001))

    @needs_pflacco
    def test_features_repeat_and_ignore_the_scale_of_f(self):
        problem = ioh.get_problem(10, 1, 2)
        X = sobol_sample(2, seed=100_000)
        f = np.array([problem(x) for x in X])
        first = compute_features(X, f, seed=100_000)
        again = compute_features(X, f, seed=100_000)
        rescaled = compute_features(X, 3 * f + 7, seed=100_000)
        assert len(first) == 55
        assert first.keys() == again.keys() == rescaled.keys()
        for key in first:
            assert first[key] == again[key] or (math.isnan(first[key]) and math.isnan(again[key]))
            assert rescaled[key] == pytest.approx(first[key], rel=1e-6, abs=1e-9, nan_ok=True)


# ---------------------------------------------------------------------------
# Fixes to the older code (D1, D2, D3, D10)
# ---------------------------------------------------------------------------

class TestDefectFixes:
    def test_d1_missing_algorithm_raises(self):
        with pytest.raises(ValueError):
            build_algorithm({"population_size": 10})

    def test_d1_mealpy_by_name(self):
        assert isinstance(build_algorithm({"algorithm": "PSO"}), MealpyAlgorithm)

    def test_d2_designer_builds_what_the_config_names(self):
        designer = EA_Designer(population_size=2, generations=1, runs_per_eval=1,
                               use_surrogate=False)
        perf = designer.evaluate_candidate(
            {"algorithm": "PSO", "population_size": 10, "max_generations": 5},
            SphereProblem(dim=3))
        assert np.isfinite(perf)
        with pytest.raises(ValueError):
            designer.evaluate_candidate({"algorithm": "no_such_algorithm"}, SphereProblem(dim=3))

    def test_d3_spaces_name_the_algorithm(self):
        assert EA_CONFIG_SPACE["algorithm"] == ["ea"]
        assert "CMA_ES" not in MEALPY_ALGORITHM_KEYS
        config = LLMDesigner().propose_algorithm("simple smooth problem")
        assert config["algorithm"] == "ea"
        assert isinstance(build_algorithm(config), EvolutionaryAlgorithm)

    def test_d10_failures_are_counted_not_raised(self):
        class Broken(SphereProblem):
            def evaluate(self, solution):
                raise RuntimeError("broken")

        metrics = EvaluationFramework(n_runs=3).evaluate(
            {"algorithm": "ea", "population_size": 6, "max_generations": 2}, Broken(dim=2))
        assert metrics["n_failures"] == 3
        assert math.isnan(metrics["mean_fitness"])

    def test_d10_ranked_by_mean_not_best(self):
        class Fixed(EvaluationFramework):
            def evaluate(self, ea_config, problem, verbose=False):
                return {"best_fitness": ea_config["best"], "mean_fitness": ea_config["mean"]}

        configs = [{"best": 0.0, "mean": 9.0}, {"best": 5.0, "mean": 5.0},
                   {"best": math.nan, "mean": math.nan}]
        ranked = Fixed().compare_configs(configs, SphereProblem(dim=2), verbose=False)
        assert [r[0]["mean"] for r in ranked][:2] == [5.0, 9.0]
        assert math.isnan(ranked[-1][0]["mean"])
