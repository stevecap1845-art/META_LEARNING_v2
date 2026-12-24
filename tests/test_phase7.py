"""
tests/test_phase7.py
--------------------
Tests for the Phase 7 code: the surrogate (defect D9 and the settings the
plan fixes), the selector's three ways of picking, the leave-one-fold-out
training and the report. The data here is made up and small, and everything
is written to scratch folders, never to results/phase7.
Run with:  python -m pytest tests/ -v
"""

import contextlib
import csv
import json
import math
import os
import random
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import ioh
import numpy as np
import pytest

import phase5_runs
import phase6_baselines
import phase7_cv as p7
from aad.budget import Budget, EvaluationCounter
from aad.candidates import CANDIDATES, candidate_config
from aad.evolutionary_algorithm import build_algorithm
from aad.runner import run_candidate
from aad.selector import fill_missing, race, race_end, racers, sbs_unless, top_pick
from aad.surrogate_model import SurrogateModel


def made_up(n=60, features=4, seed=0):
    """Features and scores with a pattern a model can learn."""
    rng = np.random.default_rng(seed)
    X = rng.normal(size=(n, features))
    return X, -4 + 2 * X[:, 0] + np.sin(2 * X[:, 1]) + 0.1 * rng.normal(size=n)


@pytest.mark.filterwarnings("ignore::sklearn.exceptions.ConvergenceWarning")  # tiny sets: a GP setting ends at its limit
class TestSurrogate:
    @pytest.mark.parametrize("kind", ["rf", "gp"])
    def test_uncertainty_is_in_score_units(self, kind):
        """D9: scores 128 times as large have an uncertainty 128 times as large
        (a power of two, so the arithmetic is exact and both models fit alike)."""
        X, y = made_up()
        new = made_up(n=20, seed=1)[0]
        small, large = SurrogateModel(kind), SurrogateModel(kind)
        small.fit(X, y)
        large.fit(X, 128 * y)
        mean, spread = small.predict_with_uncertainty(new)
        mean_large, spread_large = large.predict_with_uncertainty(new)
        assert spread_large == pytest.approx(128 * spread)
        assert mean_large == pytest.approx(128 * mean)

    def test_two_rf_fits_predict_exactly_alike(self):
        """D9: on several threads, the trees' predictions were added up in a changing order."""
        X, y = made_up(n=200)
        new = made_up(n=2000, seed=1)[0]
        first, second = SurrogateModel("rf"), SurrogateModel("rf")
        first.fit(X, y)
        second.fit(X, y)
        assert (first.predict(new) == second.predict(new)).all()

    def test_two_gp_fits_predict_exactly_alike(self):
        """D9: the GP's optimizer starts from the same points whatever numpy's global generator holds."""
        rng = np.random.default_rng(1)
        X = rng.normal(size=(12, 4))
        y = np.sin(3 * X[:, 0]) + rng.normal(size=12)  # few and noisy: here the restarts change the result
        results = []
        for state in (1, 2):
            np.random.seed(state)
            model = SurrogateModel("gp")
            model.fit(X, y)
            results.append(model.predict_with_uncertainty(made_up(n=50, seed=1)[0]))
        assert (results[0][0] == results[1][0]).all() and (results[0][1] == results[1][1]).all()

    def test_gp_sees_only_the_order_of_a_features_values(self):
        """So a value 24 standard deviations out cannot swamp it: stretching a feature changes nothing."""
        X, y = made_up()
        rng = np.random.default_rng(2)
        new = np.column_stack([rng.permutation(column) for column in X.T])  # new problems, values seen in training
        stretch = lambda F: np.column_stack([F[:, :2], np.exp(5 * F[:, 2]), F[:, 3]])  # noqa: E731
        plain, other = SurrogateModel("gp"), SurrogateModel("gp")
        plain.fit(X, y)
        other.fit(stretch(X), y)
        assert other.predict(stretch(new)) == pytest.approx(plain.predict(new), rel=1e-6)

    def test_gp_leaves_room_for_noise(self):
        """Two problems with the same features and different scores: the GP goes between them."""
        X, y = made_up()
        X, y = np.vstack([X, X[:1], X[:1]]), np.append(y, [y[0] + 1, y[0] - 1])
        model = SurrogateModel("gp")
        model.fit(X, y)
        mean, spread = model.predict_with_uncertainty(X[:1])
        assert abs(mean[0] - y[0]) < 0.9 and spread[0] > 0.1

    def test_the_settings_the_plan_fixes(self):
        """Frozen for Phase 10, which must reproduce Phase 7's predictions with them."""
        X, y = made_up()
        forest, process = SurrogateModel("rf"), SurrogateModel("gp")
        forest.fit(X, y)
        process.fit(X, y)
        rf, gp = forest._model.get_params(), process._model.get_params()
        assert (rf["n_estimators"], rf["min_samples_leaf"], rf["random_state"], rf["n_jobs"]) == (500, 2, 42, 1)
        assert (gp["n_restarts_optimizer"], gp["random_state"]) == (5, 42)
        assert str(gp["kernel"]) == "1**2 * Matern(length_scale=1, nu=2.5) + WhiteKernel(noise_level=1)"


class TestPicking:
    def test_top_pick_is_the_lowest_predicted_score(self):
        assert top_pick([-3.0, -5.0, -4.0]) == 1
        assert top_pick([-3.0, -5.0, -5.0]) == 1  # a tie: the first in the list

    def test_the_sbs_stays_unless_the_gain_is_a_quarter_or_more(self):
        assert sbs_unless([-5.0, -5.24, -1.0], sbs=0) == 0
        assert sbs_unless([-5.0, -5.25, -1.0], sbs=0) == 1
        assert sbs_unless([-1.0, -5.0, -4.0], sbs=1) == 1  # the SBS is itself the top pick

    def test_racers_are_the_three_best_predicted_in_order(self):
        assert list(racers([-3.0, -5.0, -4.0, -5.0, -1.0])) == [1, 3, 2]


class TestRace:
    def test_the_winners_last_mark_keeps_the_whole_within_the_budget(self):
        """Feature sample, two losers' 5% and the winner's run. d = 5: 250 + 2 x 488 + 8,775 = 10,001 at the
        90% mark, one over B, so 85%. d = 10: 500 + 2 x 975 + 17,550 = 20,000 = B, so 90%; d = 20 likewise."""
        assert [race_end(d) for d in (5, 10, 20)] == [17, 18, 18]

    def test_the_leader_at_the_first_mark_carries_on(self):
        at_start = [[1.0, 2.0, 3.0], [2.0, 1.0, 3.0], [3.0, 3.0, 3.0]]  # racers, best predicted first, x runs
        at_end = [[0.1, 0.2, 0.3], [0.4, 0.5, 0.6], [0.0, 0.0, 0.0]]
        winner, result = race(at_start, at_end)
        assert list(winner) == [0, 1, 0]  # run 2: all level, so the best predicted
        assert list(result) == [0.1, 0.5, 0.3]

    @pytest.mark.parametrize("name", ["CMAES", "L_SHADE-p20", "DE-p50", "HHO-p20", "SA-p2",
                                      "ea-tournament-sbx-gaussian-p20"])
    def test_a_run_stopped_at_a_mark_has_found_what_the_whole_run_had_by_then(self, name):
        """What lets the race be scored from the stored runs' 5% marks."""
        candidate = next(c for c in CANDIDATES if c.id == name)
        budget, seed = 1000, 7
        whole = run_candidate(candidate, ioh.get_problem(15, 1, 5), budget, seed)
        for mark in (1, 17):
            counter = EvaluationCounter(ioh.get_problem(15, 1, 5), math.ceil(budget * mark / 20))
            random.seed(seed)
            np.random.seed(seed)
            with contextlib.suppress(Budget):  # the race stops it here
                build_algorithm(candidate_config(candidate, budget, seed)).run(counter)
            assert counter.best_error == whole["checkpoints"][mark - 1]


class TestMissingFeatures:
    def test_filled_with_the_median_of_the_same_dimension_in_training(self):
        """Rule 10's entry of 2026-12-21. Problem 4 (d = 5) is held out: its own value 100 must not count,
        and nor must the d = 10 problems'."""
        nan = np.nan
        X = np.array([[1.0, 7.0], [2.0, nan], [6.0, 9.0], [nan, 5.0], [100.0, nan], [50.0, 1.0]])
        dimensions = np.array([5, 5, 5, 5, 5, 10])
        train = np.array([True, True, True, True, False, True])
        filled = fill_missing(X, dimensions, train)
        assert filled[3, 0] == 2.0                      # median of 1, 2 and 6
        assert filled[1, 1] == filled[4, 1] == 7.0      # median of 7, 9 and 5, for the held-out problem too
        assert np.isnan(X[3, 0])                        # the features passed in are left as they were
        kept = ~np.isnan(X)
        assert (filled[kept] == X[kept]).all()


def six_problems():
    """Problems in folds 1 to 3, two each, one feature that tells the problems apart."""
    problems = [{"index": str(k), "dimension": "5", "family": str(k + 1), "fold": str(k // 2 + 1)} for k in range(6)]
    return problems, np.arange(6.0).reshape(-1, 1)


class TestTraining:
    def test_no_model_learns_from_its_own_fold(self):
        """Every score is ten times the problem's fold. A forest averages what it learned from, so its predictions
        for a fold must lie between the other folds' scores, never at its own."""
        problems, X = six_problems()
        scores = np.array([[10.0, 10, 20, 20, 30, 30]] * 2)
        jobs = p7.jobs(problems, X, scores)
        assert len(jobs) == 2 * 3 * 2  # backends x folds x candidates
        for job in jobs:
            if job["kind"] == "rf":
                others = {10.0, 20.0, 30.0} - {10.0 * int(job["fold"])}
                predicted = p7.fit_one(job)["score"]
                assert len(predicted) == 2 and min(others) <= min(predicted) and max(predicted) <= max(others)

    def test_missing_features_are_filled_from_the_training_problems_only(self):
        problems, X = six_problems()
        X[0, 0] = np.nan  # fold 1; the others are 1 (fold 1), 2 and 3 (fold 2), 4 and 5 (fold 3)
        jobs = {job["fold"]: job for job in p7.jobs(problems, X, np.zeros((1, 6)))}
        assert jobs["1"]["X_new"][0, 0] == 3.5       # median of 2, 3, 4 and 5: fold 1's own 1 does not count
        assert jobs["2"]["X_train"][0, 0] == 4.0     # median of 1, 4 and 5
        assert jobs["3"]["X_train"][0, 0] == 2.0     # median of 1, 2 and 3

    def test_a_stopped_job_carries_on_and_ends_with_the_same_numbers(self, tmp_path):
        rng = np.random.default_rng(3)
        problems, X = six_problems()
        scores = rng.normal(size=(2, 6))
        journal, lines = tmp_path / "models.jsonl", []
        whole = p7.train(problems, X, scores, str(journal), workers=2, log=lines.append)
        assert "0 of 12 models already done" in lines[0]
        text = journal.read_text(encoding="utf-8").splitlines(keepends=True)
        warned = sum("ConvergenceWarning" in json.loads(line)["warnings"] for line in text)
        assert warned > 0 and lines[-1] == f"ConvergenceWarning while fitting {warned} of the 6 GP models"
        journal.write_text("".join(text[:5]) + text[5][:200], encoding="utf-8")  # stopped while writing the sixth
        lines.clear()
        again = p7.train(problems, X, scores, str(journal), workers=2, log=lines.append)
        assert "5 of 12 models already done" in lines[0]
        for kind in ("rf", "gp"):
            for before, after in zip(whole[kind], again[kind]):
                assert before.shape == (2, 6) and not np.isnan(before).any() and (before == after).all()

    def test_predictions_come_back_from_the_file_exactly(self, tmp_path):
        rng = np.random.default_rng(4)
        problems, _ = six_problems()
        predicted = {kind: (rng.normal(size=(len(CANDIDATES), 6)), rng.random((len(CANDIDATES), 6)))
                     for kind in ("rf", "gp")}
        path = str(tmp_path / "cv_predictions.csv")
        p7.write_predictions(path, problems, predicted)
        back = p7.read_predictions(path, problems)
        assert all((back[kind][i] == predicted[kind][i]).all() for kind in ("rf", "gp") for i in (0, 1))
        with open(path, newline="", encoding="utf-8") as fh:
            row = list(csv.DictReader(fh))[len(CANDIDATES)]  # the second problem's first candidate
        assert (row["index"], row["fold"], row["candidate"]) == ("1", "1", CANDIDATES[0].id)
        assert float(row["gp_uncertainty"]) == predicted["gp"][1][0, 1]


    def test_a_worker_loads_numpy_with_one_thread(self):
        """With a thread per processor, every worker takes 1.6 GB instead of 0.15 before it does anything."""
        code = ("import sys; sys.path.insert(0, 'scripts'); import phase7_cv, threadpoolctl; "
                "print({p['num_threads'] for p in threadpoolctl.threadpool_info() if p['user_api'] == 'blas'})")
        clean = {k: v for k, v in os.environ.items() if k != "OPENBLAS_NUM_THREADS"}
        out = subprocess.run([sys.executable, "-c", code], cwd=p7.ROOT, env=clean, capture_output=True, text=True)
        assert out.stdout.strip() == "{1}", out.stderr


class TestLoading:
    def test_each_problem_gets_the_32_kept_features_of_its_first_sample(self):
        problems, scores, X, kept = p7.load()
        assert X.shape == (1440, 32) and scores.shape == (92, 1440) and len(kept) == 32
        missing = [(problems[k]["index"], kept[j]) for k, j in zip(*np.nonzero(np.isnan(X)))]
        assert {index for index, _ in missing} == {"163"} and len(missing) == 6
        assert all(name.startswith("ela_level.") for _, name in missing)
        with open(os.path.join(phase5_runs.P4_DIR, "features_train.csv"), newline="", encoding="utf-8") as fh:
            row = next(r for r in csv.DictReader(fh) if r["index"] == "1032")
        k = [p["index"] for p in problems].index("1032")
        assert row["sample"] == "0" and list(X[k]) == [float(row[name]) for name in kept]


class TestScoringTheVariants:
    def test_one_problem_by_hand(self):
        scores = np.array([[-4.0], [-5.0], [-6.0], [-1.0]])           # 4 candidates, the SBS is the first
        predicted = np.array([[-5.0], [-5.2], [-4.0], [-4.5]])        # so candidates 1, 0 and 3 race
        start = np.array([[[10, 1.0]], [[5, 5.0]], [[0, 0.0]], [[7, 0.5]]])  # 2 runs: 1 leads, then 3
        end = np.array([[[1, 1.0]], [[1e-3, 1.0]], [[0, 0.0]], [[1, 1e-9]]])
        played = p7.play(predicted, [0], scores, start, end)
        assert played["top pick"]["picks"] == [1] and played["SBS unless"]["picks"] == [0]  # a gain of 0.2 only
        assert played["race"]["picks"] == [{"racers": [1, 0, 3], "won": [1, 0, 1]}]
        assert {v: played[v]["score"][0] for v in p7.VARIANTS} == {"top pick": -5, "SBS unless": -4, "race": -5.5}
        # the race's -5.5 (the mean of -3 and the floor, -8) is ranked as a fifth entry, second of five
        assert {v: played[v]["rank"][0] for v in p7.VARIANTS} == pytest.approx(
            {"top pick": 1 / 3, "SBS unless": 2 / 3, "race": 1 / 4})

    def test_the_summary_by_hand(self):
        base = {"sbs": np.array([-5.0, -4, -8, -3]), "vbs": np.array([-6.0, -5, -8, -4]),
                "family": np.array([1, 1, 2, 3])}
        score, rank = np.array([-5.5, -4.5, -8, -2.75]), np.array([0.1, 0.2, 0.3, 0.4])
        assert p7.summary(score, rank, base, np.ones(4, bool)) == pytest.approx(
            {"problems": 4, "mean_score": -5.1875, "gap_closed": 0.25, "scaled_rank": 0.25,
             "behind_vbs": 0.75, "better_than_sbs": 0.5, "worse_than_sbs": 0.25,  # each by 0.25 or more
             "families_better": 1, "families_worse": 1})  # family 2 is level
        assert p7.summary(score, rank, base, base["family"] == 1)["gap_closed"] == 0.5


class TestTheChoice:
    def test_the_lowest_mean_score_wins(self):
        means = dict(zip(p7.METHODS, (-5.8, -5.9, -5.7, -5.6, -5.95, -5.85)))
        assert p7.choose(means) == ("gp", "SBS unless")

    def test_the_simpler_one_wins_when_less_than_a_hundredth_apart(self):
        """The plan's order: the RF before the GP, then the top pick, SBS unless, the race."""
        assert p7.choose(dict(zip(p7.METHODS, (-5.5, -5.5, -5.892, -5.898, -5.9, -5.9)))) == ("rf", "race")
        assert p7.choose(dict(zip(p7.METHODS, (-5.5, -5.5, -5.888, -5.5, -5.892, -5.9)))) == ("gp", "SBS unless")


class TestUncertaintyCheck:
    def test_the_area_and_the_quarters_by_hand(self):
        uncertainty = np.array([0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1])
        loss = np.array([2.0, 1.0, 0.2, 0.3, 0.1, 0.0, 0.1, 0.0])  # wrong (0.25 or more): the 1st, 2nd and 4th
        check = p7.uncertainty_check(uncertainty, loss, np.arange(8) % 2)
        assert check["wrong"] == 3 / 8
        assert check["roc_area"] == pytest.approx(14 / 15)  # of 15 wrong-right pairs, only the 4th and 3rd are reversed
        assert check["mean_loss_by_quarter"] == pytest.approx([0.05, 0.05, 0.25, 1.5])  # least uncertain first

    def test_the_interval_draws_whole_families(self):
        """The uncertainty tells right from wrong in one family and has it the wrong way round in the other. Drawn
        again as families, the area is anything from 0 to 1; problem by problem it would stay near a half."""
        loss = np.array([0.0] * 50 + [1.0] * 50)
        uncertainty = np.concatenate([np.arange(100), -np.arange(100)])
        check = p7.uncertainty_check(uncertainty, np.tile(loss, 2), np.repeat([1, 2], 100))
        assert check["interval"] == [0, 1]


class TestSurrogateAccuracy:
    def test_the_error_and_the_rank_agreement_by_hand(self):
        scores = np.array([[1.0, 1, 5], [2, 2, 5], [3, 3, 5]])
        predicted = np.array([[1.5, 2, 5], [2.5, 3, 5], [3.5, 1, 8]])  # the right order; half wrong; no order to tell
        assert p7.accuracy(predicted, scores) == pytest.approx(
            {"mean_error": (3 * 0.5 + 4 + 3) / 9, "rank_agreement": (1 - 0.5) / 2})  # the third problem is left out


@pytest.fixture()
def small_study(tmp_path):
    """All 92 candidates, 30 runs each, on 8 made-up problems, two per fold, in files like the study's own: Phase
    4's features, Phase 5's score table and runs, Phase 6's baselines, and made-up predictions."""
    rng = np.random.default_rng(5)
    dims, families, folds = (5, 10, 20, 5, 10, 20, 5, 10), (5, 6, 1, 7, 2, 4, 3, 8), (1, 1, 2, 2, 3, 3, 4, 4)
    problems = [{"set": "train", "index": str(10 + k), "dimension": str(d), "family": str(f), "fold": str(g)}
                for k, (d, f, g) in enumerate(zip(dims, families, folds))]
    f = 10 ** rng.uniform(-9, 1, (len(CANDIDATES), 8, 30))
    marks = {"best_at_90pct": f * 1.5, "best_at_85pct": f * 2, "best_at_5pct": f * 10 ** rng.uniform(1, 3, f.shape)}
    scores = np.round(np.log10(np.maximum(f, 1e-8)).mean(axis=2), 6)

    def write(path, fields, rows):
        path.parent.mkdir(exist_ok=True)
        with open(path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fields, restval="")
            writer.writeheader()
            writer.writerows(rows)

    names = ["feature_a", "feature_b"]
    write(tmp_path / "p4" / "features_train.csv", ["index", "sample"] + names,
          [{"index": p["index"], "sample": s, "feature_a": float(p["dimension"]) + s, "feature_b": k + s}
           for k, p in enumerate(problems) for s in (0, 1)])
    (tmp_path / "p4" / "features_kept.json").write_text(json.dumps({"kept": names}), encoding="utf-8")
    write(tmp_path / "p5" / "performance_train.csv", list(problems[0]) + ["candidate", "mean_score"],
          [{**p, "candidate": c.id, "mean_score": scores[i, k]} for k, p in enumerate(problems)
           for i, c in enumerate(CANDIDATES)])
    for part in range(1, 5):
        write(tmp_path / "p5" / f"runs_train_part{part}.csv", phase5_runs.FIELDS,
              [{**p, "candidate": c.id, "run": r, "f_minus_fopt": f[i, k, r],
                **{name: values[i, k, r] for name, values in marks.items()}}
               for k, p in enumerate(problems) if k % 4 == part - 1 for i, c in enumerate(CANDIDATES) for r in range(30)])
    sbs, _ = phase6_baselines.choose_sbs(scores, [p["fold"] for p in problems])
    (tmp_path / "p6").mkdir()
    (tmp_path / "p6" / "baselines.json").write_text(json.dumps(
        {"sbs": {"by_fold": {g: CANDIDATES[c].id for g, c in sbs.items()}}, "sbs_runs_at_b_complete": True,
         "problems": [{"index": p["index"], "sbs_b": float(scores[sbs[p["fold"]], k]) - 0.01}
                      for k, p in enumerate(problems)]}), encoding="utf-8")
    predicted = {"rf": (scores + rng.normal(0, 0.3, scores.shape), rng.random(scores.shape)),
                 "gp": (rng.normal(size=scores.shape), rng.random(scores.shape))}
    (tmp_path / "p7").mkdir()
    p7.write_predictions(str(tmp_path / "p7" / "cv_predictions.csv"), problems, predicted)
    return tmp_path, problems, scores, f, marks, predicted, sbs


def make_report(folder):
    return p7.report(str(folder / "p7"), str(folder / "p4"), str(folder / "p5"), str(folder / "p6"))


class TestReport:
    @pytest.mark.filterwarnings("ignore:Only one class")  # with 8 problems, some draws hold no wrong pick
    def test_end_to_end(self, small_study):
        folder, problems, scores, f, marks, predicted, sbs = small_study
        make_report(folder)
        assert sorted(x.name for x in (folder / "p7").iterdir()) == ["cv_predictions.csv", "cv_report.txt",
                                                                    "cv_results.json"]
        result = json.loads((folder / "p7" / "cv_results.json").read_text(encoding="utf-8"))
        for kind in ("rf", "gp"):
            top, unless, raced = [], [], []
            for k, p in enumerate(problems):  # the three variants once more, the long way
                order = sorted(range(92), key=lambda c: predicted[kind][0][c, k])
                own = sbs[p["fold"]]
                gain = predicted[kind][0][own, k] - predicted[kind][0][order[0], k]
                top.append(scores[order[0], k])
                unless.append(scores[order[0] if gain >= 0.25 else own, k])
                mark = marks["best_at_85pct" if p["dimension"] == "5" else "best_at_90pct"]
                leaders = [min(order[:3], key=lambda c: marks["best_at_5pct"][c, k, r]) for r in range(30)]
                raced.append(np.mean([math.log10(max(mark[c, k, r], 1e-8)) for r, c in enumerate(leaders)]))
            for variant, expected in zip(p7.VARIANTS, (top, unless, raced)):
                stored = [p["methods"][f"{kind}, {variant}"]["score"] for p in result["problems"]]
                assert stored == pytest.approx(expected, abs=1e-6)
                assert result["methods"][f"{kind}, {variant}"]["all"]["mean_score"] == pytest.approx(
                    np.mean(expected), abs=1e-6)
            tops = [int(np.argmin(predicted[kind][0][:, k])) for k in range(8)]
            ordered = sorted(range(8), key=lambda k: predicted[kind][1][tops[k], k])  # by the top pick's uncertainty
            losses = [scores[tops[k], k] - min(scores[:, k]) for k in ordered]
            assert result["uncertainty"][kind]["mean_loss_by_quarter"] == pytest.approx(
                [np.mean(losses[i:i + 2]) for i in (0, 2, 4, 6)])
            assert result["surrogate"][kind]["mean_error"] == pytest.approx(np.mean(abs(predicted[kind][0] - scores)))
        flat = [np.mean([scores[c, j] for j, q in enumerate(problems) if q["fold"] != p["fold"]]) - scores[c, k]
                for k, p in enumerate(problems) for c in range(92)]
        assert result["surrogate"]["without features"]["mean_error"] == pytest.approx(np.mean(np.abs(flat)))
        assert result["methods"]["SBS at B"]["all"]["mean_score"] == pytest.approx(
            np.mean([scores[sbs[p["fold"]], k] for k, p in enumerate(problems)]) - 0.01, abs=1e-6)
        means = {m: result["methods"][", ".join(m)]["all"]["mean_score"] for m in p7.METHODS}
        assert (result["choice"]["backend"], result["choice"]["variant"]) == p7.choose(means)
        assert set(result["methods"]["rf, race"]) >= {"all", "fold 1", "d = 20", "F8 Rosenbrock"}
        assert result["choice"]["settings"]["rf"]["n_estimators"] == 500
        text = (folder / "p7" / "cv_report.txt").read_text(encoding="utf-8")
        assert f"The choice: {result['choice']['backend'].upper()}, {result['choice']['variant']}\n" in text

    def test_stops_when_the_runs_do_not_give_the_score_table(self, small_study):
        folder = small_study[0]
        path = folder / "p5" / "runs_train_part2.csv"
        lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
        path.write_text("".join(lines[:-1]), encoding="utf-8")  # one run is missing
        with pytest.raises(SystemExit, match="score table"):
            make_report(folder)

    def test_takes_no_workers(self, capsys):
        with pytest.raises(SystemExit):
            p7.main(["report", "--workers", "2"])
        assert "--workers goes with cv only" in capsys.readouterr().err
