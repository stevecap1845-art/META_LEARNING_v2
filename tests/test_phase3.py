"""
tests/test_phase3.py
--------------------
Tests for the Phase 3 code: random search, the screening pilot's reference.
Run with:  python -m pytest tests/ -v
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import ioh
import pytest

import phase3_pilot
import phase3_report
from aad.candidates import CANDIDATES, RANDOM_SEARCH, candidate_config, generations
from aad.evolutionary_algorithm import build_algorithm
from aad.random_search import RandomSearch
from aad.runner import run_candidate
from aad.screening import screen


def _without_time(record):
    return {k: v for k, v in record.items() if k != "seconds"}


class TestRandomSearch:
    def test_uses_exactly_its_budget_inside_the_box(self):
        record = run_candidate(RANDOM_SEARCH, ioh.get_problem(15, 1, 5), 1_950, 1)
        assert record["failure"] is None
        assert record["evaluations"] == 1_950
        assert record["outside"] == 0

    def test_same_seed_same_run_other_seed_other_run(self):
        a = run_candidate(RANDOM_SEARCH, ioh.get_problem(15, 1, 5), 500, 1)
        b = run_candidate(RANDOM_SEARCH, ioh.get_problem(15, 1, 5), 500, 1)
        c = run_candidate(RANDOM_SEARCH, ioh.get_problem(15, 1, 5), 500, 2)
        assert _without_time(a) == _without_time(b)
        assert a["f_minus_fopt"] != c["f_minus_fopt"]

    def test_is_the_reference_not_a_candidate(self):
        assert RANDOM_SEARCH not in CANDIDATES
        assert generations(RANDOM_SEARCH, 9_750) is None
        assert isinstance(build_algorithm(candidate_config(RANDOM_SEARCH, 9_750, 1)), RandomSearch)


class TestPilot:
    def test_problem_indices_are_0_to_71(self):
        indices = [phase3_pilot.problem_index(f, d) for d in (5, 10, 20) for f in range(1, 25)]
        assert indices == list(range(72))

    def test_budget_is_b_minus_s(self):
        assert [phase3_pilot.budget(d) for d in (5, 10, 20)] == [9_750, 19_500, 39_000]


class TestPilotReport:
    @staticmethod
    def _row(candidate, f_minus_fopt, failure=None):
        return {"candidate": candidate, "function": 1, "dimension": 5,
                "f_minus_fopt": f_minus_fopt, "failure": failure}

    def test_medians_with_a_failed_run(self):
        rows = [self._row("A", 1.0), self._row("A", 100.0), self._row("A", float("inf"), "Error: x"),
                self._row("B", 1e-12), self._row("B", 1e-12), self._row("B", 10.0)]
        med = phase3_report.medians(phase3_report.scored(rows))
        # A's failed run takes the worst successful score on the problem, 2.0
        assert med["A"][1, 5] == pytest.approx(2.0)
        assert med["B"][1, 5] == -8.0


class TestScreening:
    # two problems; random search's median score is 1.0 on both
    REFERENCE = {"p": 1.0, "q": 1.0}

    def test_the_rule(self):
        medians = {
            "good": {"p": 0.0, "q": 0.5},
            "twin": {"p": 0.05, "q": 0.55},     # within 0.1 of "good" on both
            "one_win": {"p": 0.9, "q": 3.0},    # beats random search on one problem
            "never": {"p": 1.0, "q": 2.0},      # equal is not better
            "broken": {"p": -8.0, "q": -8.0},
        }
        kept, dropped = screen(list(medians), medians, self.REFERENCE, {"broken": 2})
        assert [k["candidate"] for k in kept] == ["good", "one_win"]
        reasons = {d["candidate"]: d["reason"] for d in dropped}
        assert reasons == {"twin": "near-duplicate of good",
                           "never": "beats random search on no problem",
                           "broken": "2 failed runs"}

    def test_keeps_everything_when_nothing_qualifies(self):
        medians = {"a": {"p": 0.0, "q": 0.0}, "b": {"p": 0.5, "q": -1.0}}
        kept, dropped = screen(["a", "b"], medians, self.REFERENCE, {})
        assert [k["candidate"] for k in kept] == ["a", "b"] and dropped == []
