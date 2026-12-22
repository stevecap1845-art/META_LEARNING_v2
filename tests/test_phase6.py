"""
tests/test_phase6.py
--------------------
Tests for the Phase 6 code: choosing the SBS of each fold, the SBS's runs at
the full budget (only the SBS on each problem, carried on after a stop), and
the baselines and their report. The runs here are tiny (budget 60) and go to
a scratch folder, never to results/phase6.
Run with:  python -m pytest tests/ -v
"""

import csv
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import numpy as np
import pytest

import phase5_runs
import phase6_baselines as p6
from aad.candidates import CANDIDATES
from aad.scoring import gap_closed, run_scores, scaled_rank

TRAIN = phase5_runs.read_rows(os.path.join(phase5_runs.P4_DIR, "problems_train.csv"))
A = TRAIN[0]                                     # problem 72, F1, fold 2
B = next(r for r in TRAIN if r["fold"] == "1")   # a fold 1 problem
SMALL = 60


def small_budget(dimension):
    return SMALL


def _read(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


@pytest.fixture(scope="module")
def tiny_sbs(tmp_path_factory):
    """Candidate 0 as the SBS on A and the last candidate on B, 2 runs each at
    budget 60, written by the runner into a scratch run file."""
    folder = tmp_path_factory.mktemp("phase6")
    path = str(folder / "runs_sbs_train.csv")
    layout = p6.SbsLayout([A, B], range(2), [0, len(CANDIDATES) - 1], budget_of=small_budget)
    written, _, _ = phase5_runs.execute(layout, path, 2, "tiny", log=lambda line: None)
    assert written == 4
    return folder, path


class TestChoosingTheSbs:
    def test_each_fold_from_the_other_three(self):
        scores = np.array([[0, 0, 5, 5, 5, 5, 5, 5],     # best on fold 1 only
                           [5, 5, 0, 0, 0, 0, 0, 0],     # best on folds 2 to 4
                           [1, 1, 1, 1, 1, 1, 1, 1]], float)
        folds = ["1", "1", "2", "2", "3", "3", "4", "4"]
        by_fold, overall = p6.choose_sbs(scores, folds)
        assert by_fold == {"1": 1, "2": 2, "3": 2, "4": 2} and overall == 2

    def test_a_tie_goes_to_the_first(self):
        scores = np.array([[2.0, 1.0], [1.0, 2.0], [1.0, 2.0]])  # candidates 1 and 2 tie on fold 1's problem
        assert p6.choose_sbs(scores, ["1", "2"]) == ({"1": 0, "2": 1}, 0)  # overall all three tie: the first


class TestSbsRuns:
    def test_only_the_sbs_runs(self):
        layout = p6.SbsLayout([A, B], range(3), [0, 5], budget_of=small_budget)
        jobs = list(layout.jobs())
        assert layout.left() == 6 and len(jobs) == 6
        assert {(c, i) for c, i, _, _ in jobs} == {(0, A["index"]), (5, B["index"])}
        assert all(b == SMALL for _, _, _, b in jobs)

    def test_the_full_budget(self):
        assert [p6.full_budget(d) for d in (5, 10, 20)] == [10_000, 20_000, 40_000]

    def test_every_run_once_and_nothing_more(self, tiny_sbs):
        _, path = tiny_sbs
        rows = _read(path)
        assert {(r["candidate"], r["index"]) for r in rows} == {(CANDIDATES[0].id, A["index"]),
                                                                (CANDIDATES[-1].id, B["index"])}
        assert all(int(r["budget"]) == SMALL and int(r["seed"]) == phase5_runs.run_seed(int(r["index"]), int(r["run"]))
                   for r in rows)
        layout = p6.SbsLayout([A, B], range(2), [0, len(CANDIDATES) - 1], budget_of=small_budget)
        written, _, _ = phase5_runs.execute(layout, path, 2, "tiny", log=lambda line: None)
        assert written == 0

    def test_a_run_of_another_candidate_stops_the_resume(self, tiny_sbs, tmp_path):
        _, path = tiny_sbs
        rows = _read(path)
        stray = dict(next(r for r in rows if r["index"] == A["index"]), candidate=CANDIDATES[3].id)
        wrong = tmp_path / "wrong.csv"
        with open(wrong, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=phase5_runs.FIELDS)
            writer.writeheader()
            writer.writerows(rows + [stray])
        layout = p6.SbsLayout([A, B], range(2), [0, len(CANDIDATES) - 1], budget_of=small_budget)
        with pytest.raises(SystemExit, match="not the SBS"):
            phase5_runs.execute(layout, str(wrong), 2, "tiny", log=lambda line: None)

    def test_integrity_and_scores(self, tiny_sbs):
        _, path = tiny_sbs
        chosen = [0, len(CANDIDATES) - 1]
        _, lines, complete, sbs = p6.sbs_runs(path, [A, B], chosen, "tiny", runs=range(2), budget_of=small_budget)
        assert complete and "complete, and every run checks out" in lines[-1]
        rows = _read(path)
        for k, problem in enumerate((A, B)):
            mine = [r for r in rows if r["index"] == problem["index"]]
            expected = run_scores([{"f_minus_fopt": float(r["f_minus_fopt"]), "failure": None} for r in mine])
            assert sbs[k] == pytest.approx(np.mean(expected))
        _, _, complete, sbs = p6.sbs_runs(path, [A, B], chosen, "tiny", runs=range(3), budget_of=small_budget)
        assert not complete and np.isnan(sbs).all()  # run 2 missing everywhere


class TestBaselines:
    def test_per_problem_and_summed(self):
        scores = np.array([[-2.0, -1.0], [-4.0, -1.0], [0.0, -3.0]])  # 3 candidates x 2 problems
        chosen = [0, 0]
        base = p6.baselines(scores, [-2.5, -1.5], chosen)
        assert list(base["vbs"]) == [-4.0, -3.0] and list(base["sbs_minus"]) == [-2.0, -1.0]
        assert base["random"] == pytest.approx([-2.0, -5 / 3])
        assert list(base["rank"]) == [scaled_rank(scores[:, 0], 0), scaled_rank(scores[:, 1], 0)] == [0.5, 0.75]
        s = p6.summary(base, np.array([True, True]))
        assert s["gap"] == pytest.approx(-2.0 - -3.5) and s["gap_b_minus_s"] == pytest.approx(-1.5 - -3.5)
        assert s["sbs_far_behind"] == 1.0
        assert s["random_closes"] == pytest.approx(gap_closed(base["random"], [-2.5, -1.5], [-4.0, -3.0]))
        missing = p6.summary(p6.baselines(scores, [np.nan, np.nan], chosen), np.array([True, True]))
        assert missing["with_sbs_runs_at_b"] == 0 and np.isnan(missing["gap"]) and missing["vbs"] == -3.5


class TestReport:
    def test_end_to_end(self, tmp_path):
        # one training problem per fold; X = candidate 0, Y = the last candidate
        rows = [next(r for r in TRAIN if r["fold"] == f) for f in ("1", "2", "3", "4")]
        x, y = 0, len(CANDIDATES) - 1
        made_up = {(x, 0): -12.0, (y, 1): -5.0, (y, 2): -5.0, (y, 3): -5.0}  # every other score is 0
        # fold 1 takes its SBS from folds 2 to 4, where Y is best; folds 2 to 4 from the other three, where X is
        chosen = [y, x, x, x]
        folder, p5_dir = tmp_path / "phase6", tmp_path / "phase5"
        folder.mkdir()
        p5_dir.mkdir()
        (p5_dir / "power_check.json").write_text('{"per_family": 10}', encoding="utf-8")
        with open(p5_dir / "performance_train.csv", "w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(p6.TABLE_FIELDS)
            for k, row in enumerate(rows):
                for i, c in enumerate(CANDIDATES):
                    writer.writerow(["train", row["index"], row["dimension"], row["family"], row["fold"], c.id,
                                     30, 0, made_up.get((i, k), 0.0), 0, 0, 0, 1])
        layout = p6.SbsLayout(rows, range(2), chosen, budget_of=small_budget)
        phase5_runs.execute(layout, str(folder / "runs_sbs_train.csv"), 2, "tiny", log=lambda line: None)
        p6.report(str(folder), str(p5_dir), runs=range(2), budget_of=small_budget)
        result = json.loads((folder / "baselines.json").read_text(encoding="utf-8"))
        assert result["sbs"] == {"by_fold": {"1": CANDIDATES[y].id, "2": CANDIDATES[x].id, "3": CANDIDATES[x].id,
                                             "4": CANDIDATES[x].id}, "over_all_problems": CANDIDATES[y].id}
        first, second = result["problems"][:2]
        assert (first["sbs"], first["vbs"], first["vbs_candidates"]) == (CANDIDATES[y].id, -12.0, [CANDIDATES[x].id])
        assert first["random"] == pytest.approx(-12 / 92, abs=1e-6) and first["sbs_b_minus_s"] == 0.0  # 6 decimals
        scores_first = np.zeros(len(CANDIDATES))
        scores_first[x] = -12.0
        assert first["sbs_scaled_rank"] == pytest.approx(scaled_rank(scores_first, y), abs=1e-6)
        assert (second["sbs"], second["vbs"], second["sbs_b_minus_s"]) == (CANDIDATES[x].id, -5.0, 0.0)
        assert result["sbs_runs_at_b_complete"] is True and result["same_runs_at_two_budgets"] is None
        sbs_b = [p["sbs_b"] for p in result["problems"]]
        vbs = [p["vbs"] for p in result["problems"]]
        assert result["summary"]["all"]["gap"] == pytest.approx(np.mean(sbs_b) - np.mean(vbs), abs=1e-5)
        assert result["summary"]["fold 1"]["problems"] == 1 and result["summary"]["d = 5"]["problems"] >= 1
        text = (folder / "baselines_report.txt").read_text(encoding="utf-8")
        assert "The SBS of each fold" in text and f"fold 1 (F{rows[0]['family']}" in text
        integrity = (folder / "integrity_sbs.txt").read_text(encoding="utf-8")
        assert "Training problems" in integrity and "complete, and every run checks out" in integrity
        assert "Test, MA-BBOB problems" in integrity and "not complete yet" in integrity
        assert (folder / "performance_sbs_test.csv").exists() and (folder / "performance_sbs_test_bbob.csv").exists()

    def test_report_takes_no_workers(self):
        with pytest.raises(SystemExit):
            p6.main(["report", "--workers", "2"])
