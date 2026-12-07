"""
tests/test_phase4.py
--------------------
Tests for the Phase 4 code: the folds, the problem generator, the problem
files and the pflacco bridge's timing.
Run with:  python -m pytest tests/ -v
"""

import csv
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import ioh
import numpy as np
import pytest

import phase4_problem_report
import phase4_problems
import phase4_report
from aad import problem_generator as gen
from aad.candidates import RANDOM_SEARCH
from aad.features import compute_features, compute_features_timed, pflacco_python, sobol_sample
from aad.runner import run_candidate
from aad.seeds import RANGES

FOLDS = gen.draw_folds()


def _in_range(seed, purpose):
    first, last = RANGES[purpose]
    return first <= seed <= last


def _values(problem, points):
    return [problem(list(x)) for x in points]


class TestFolds:
    def test_rule_7(self):
        assert sorted(f for fold in FOLDS.values() for f in fold) == list(range(1, 25))
        assert all(len(fold) == 6 for fold in FOLDS.values())
        for fold in FOLDS.values():
            # one function of every group, and one more from group 1, 3, 4 or 5
            per_group = [sum(f in group for f in fold) for group in gen.GROUPS]
            assert min(per_group) == 1 and sorted(per_group) == [1, 1, 1, 1, 2]
            assert per_group[1] == 1
        extra_groups = sorted(next(g for g, group in enumerate(gen.GROUPS, 1)
                                   if sum(f in group for f in fold) == 2) for fold in FOLDS.values())
        assert extra_groups == [1, 3, 4, 5]

    def test_same_every_time(self):
        assert gen.draw_folds() == FOLDS


class TestLayout:
    def test_counts_and_formulas(self):
        train, test, bbob = gen.train_problems(), gen.test_problems(), gen.bbob_test_problems()
        assert (len(train), len(test), len(bbob)) == (1_440, 720, 72)
        assert [p["position"] for p in train] == list(range(1_440))
        assert [p["position"] for p in test] == list(range(720))
        assert [p["position"] for p in bbob] == list(range(72))
        first, last = train[0], train[-1]
        assert (first["seed"], first["index"], first["dimension"], first["family"]) == (10_000, 72, 5, 1)
        assert (last["seed"], last["index"], last["dimension"], last["family"]) == (11_439, 1_511, 20, 24)
        assert gen.sample_seeds(first) == list(range(100_000, 100_010))
        assert gen.sample_seeds(last) == list(range(114_390, 114_400))
        # d = 10, family 7, replicate 3: t = 240 + 60 + 3
        t = next(p for p in test if (p["dimension"], p["family"], p["replicate"]) == (10, 7, 3))
        assert (t["position"], t["seed"], t["index"], gen.sample_seeds(t)) == (303, 90_303, 2_303, [150_303])
        u = bbob[-1]
        assert (u["dimension"], u["family"], u["instance"], u["index"], gen.sample_seeds(u)) == \
            (20, 24, 2, 3_071, [160_071])

    def test_ranges_and_no_overlap(self):
        train, test, bbob = gen.train_problems(), gen.test_problems(), gen.bbob_test_problems()
        assert all(_in_range(p["seed"], "development problems") for p in train)
        assert all(_in_range(p["seed"], "test problems") for p in test)
        samples = [s for p in train + test + bbob for s in gen.sample_seeds(p)]
        assert len(samples) == len(set(samples)) == 14_400 + 720 + 72
        assert all(_in_range(s, "feature samples") for s in samples)
        indices = [p["index"] for p in train + test + bbob]
        assert len(indices) == len(set(indices)) and min(indices) == 72  # 0 to 71: the pilot


class TestMakeup:
    @staticmethod
    def _makeup(spec):
        return gen.draw_makeup(spec["seed"], spec["family"], spec["dimension"], FOLDS)

    def test_every_training_problem_passes_the_checks(self):
        sizes = set()
        for spec in gen.train_problems():
            makeup = self._makeup(spec)
            assert gen.check_makeup(makeup, spec["family"], spec["dimension"], FOLDS) == []
            sizes.add(len(makeup["functions"]))
        assert sizes == {1, 2, 3}

    def test_same_seed_same_problem_alone_or_in_the_set(self):
        specs = gen.train_problems()
        whole_set = [self._makeup(s) for s in specs]
        for k in (0, 517, 1_439):
            assert self._makeup(specs[k]) == whole_set[k]
        points = np.random.default_rng(0).uniform(-5, 5, (20, 20))
        a, b = gen.build(whole_set[1_439]), gen.build(self._makeup(specs[1_439]))
        assert _values(a, points) == _values(b, points)

    def test_the_check_catches_a_wrong_makeup(self):
        spec = gen.train_problems()[0]
        makeup = self._makeup(spec)
        outsider = next(f for f in range(1, 25) if gen.fold_of(f, FOLDS) != gen.fold_of(spec["family"], FOLDS))
        bad = dict(makeup, functions=[spec["family"], outsider], weights=[0.4, 0.6])
        assert len(gen.check_makeup(bad, spec["family"], spec["dimension"], FOLDS)) == 2

    def test_rebuilt_from_its_row_in_a_file(self, tmp_path):
        rows = [gen.problem_row(spec, FOLDS, self._makeup(spec))
                for spec in gen.train_problems()[::300]]
        rows += [gen.problem_row(spec, FOLDS) for spec in gen.bbob_test_problems()[::30]]
        path = tmp_path / "problems.csv"
        fields = sorted({k for r in rows for k in r})
        with open(path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
        with open(path, encoding="utf-8") as fh:
            read_back = list(csv.DictReader(fh))
        rng = np.random.default_rng(1)
        for row, original in zip(read_back, rows):
            problem = gen.rebuild(row)
            d = int(row["dimension"])
            points = rng.uniform(-5, 5, (10, d))
            assert float(row["f_opt"]) == problem.optimum.y
            if row["set"] == "test_bbob":
                reference = ioh.get_problem(int(row["family"]), 2, d)
            else:
                reference = gen.build(self._makeup(next(s for s in gen.train_problems()
                                                        if s["index"] == original["index"])))
            assert _values(problem, points) == _values(reference, points)

    def test_runs_through_run_candidate(self):
        spec = gen.train_problems()[100]
        record = run_candidate(RANDOM_SEARCH, gen.build(self._makeup(spec)), 300, 1)
        assert record["failure"] is None and record["evaluations"] == 300
        assert record["f_minus_fopt"] >= 0


@pytest.fixture(scope="module")
def problem_dir(tmp_path_factory):
    """The training files, then the test files, made once in a scratch folder."""
    folder = tmp_path_factory.mktemp("phase4")
    phase4_problems.main("train", str(folder))
    phase4_problems.main("test", str(folder))
    return folder


class TestProblemFiles:
    def test_test_set_needs_the_training_set_first(self, tmp_path):
        with pytest.raises(SystemExit, match="training set first"):
            phase4_problems.main("test", str(tmp_path))

    def test_training_then_test_files(self, problem_dir):
        read = phase4_problems.read
        train = read(problem_dir / "problems_train.csv")
        test = read(problem_dir / "problems_test.csv")
        bbob = read(problem_dir / "problems_test_bbob.csv")
        assert (len(train), len(test), len(bbob)) == (1_440, 720, 72)
        assert {r["set"] for r in train} == {"train"} and {r["set"] for r in test} == {"test"}
        assert not {r["index"] for r in train} & {r["index"] for r in test + bbob}
        with pytest.raises(SystemExit, match="exists"):  # never overwritten
            phase4_problems.main("train", str(problem_dir))


class TestProblemReports:
    def test_printed_formula_matches_ioh(self, problem_dir):
        rows = phase4_problems.read(problem_dir / "problems_train.csv")
        rng = np.random.default_rng(2)
        for row in rows[::240]:
            problem = gen.rebuild(row)
            for x in rng.uniform(-5, 5, (3, int(row["dimension"]))):
                assert phase4_problem_report.formula_value(row, list(x)) == pytest.approx(problem(list(x)), rel=1e-9)

    def test_test_report_lists_no_test_problem(self, problem_dir):
        for name, n in (("features_test.csv", 720), ("features_test_bbob.csv", 72)):
            with open(problem_dir / name, "w", newline="", encoding="utf-8") as fh:
                fh.write("index,failure\n" + "x,\n" * n)
        lines = phase4_problem_report.test_report(str(problem_dir))
        text = "\n".join(lines)
        assert "=====" not in text and len(lines) < 40
        test = phase4_problems.read(problem_dir / "problems_test.csv")
        assert not any(r["xopt"].split(";")[0][:7] in text for r in test)
        assert "no problem index, seed or optimum is shared" in text
        assert "720 samples, one per problem" in text and "0 failed" in text


class TestStabilityTest:
    """Rule 10's test, per dimension (dated entry of 2026-12-07), on made-up
    features: 30 problems x 10 samples in d = 5 and d = 10."""

    @staticmethod
    def _rows():
        rng = np.random.default_rng(0)
        rows = []
        for d in (5, 10):
            for p in range(30):
                for s in range(10):
                    small, large = rng.normal(0, 0.01), rng.normal(0, 1.0)
                    rows.append({
                        "dimension": str(d), "index": str(1000 * d + p), "sample": str(s), "failure": "",
                        "stable": str(p + small),
                        "noisy": str(0.01 * p + large),
                        "constant": "1.0",
                        "gappy": "nan" if p < 3 and s == 0 else str(p + small),    # 10% of problems
                        "rare_gap": "" if p == 0 and s == 0 else str(p + small),   # 3% of problems
                        "split": str(p + small if d == 5 else 0.01 * p + large)})
        return rows

    def test_kept_and_dropped(self):
        names = ["stable", "noisy", "constant", "gappy", "rare_gap", "split"]
        table, kept, dropped = phase4_report.stability(self._rows(), names)
        assert kept == ["stable", "rare_gap"]
        assert all("unstable" in why for why in dropped["noisy"]) and len(dropped["noisy"]) == 2
        assert dropped["constant"] == ["d = 5: constant", "d = 10: constant"]
        assert dropped["gappy"] == ["d = 5: missing on 10.0% of problems",
                                    "d = 10: missing on 10.0% of problems"]
        assert len(dropped["split"]) == 1 and dropped["split"][0].startswith("d = 10: unstable")
        assert len(table) == 2 * len(names)


needs_pflacco = pytest.mark.skipif(not os.path.exists(pflacco_python()),
                                   reason=".venv-pflacco is not installed")


class TestFeatureTiming:
    @needs_pflacco
    def test_features_and_seconds_per_group(self):
        X = sobol_sample(3, seed=100_000)
        f = (X ** 2).sum(axis=1)
        features, seconds, failed = compute_features_timed(X, f, seed=100_000)
        assert failed == {}
        assert len(features) == 55 and features == compute_features(X, f, seed=100_000)
        assert sorted(seconds) == sorted(["ela_meta", "ela_distr", "ela_level", "pca", "nbc", "disp", "ic"])
        assert all(s >= 0 for s in seconds.values())

    @needs_pflacco
    def test_a_failing_group_loses_only_its_own_features(self):
        # training problem 163 (d = 5, F5 alone): in its samples many points
        # sit exactly at the optimum, and pflacco's level-set group fails
        spec = gen.train_problems()[91]
        assert (spec["index"], spec["dimension"], spec["family"]) == (163, 5, 5)
        problem = gen.build(gen.draw_makeup(spec["seed"], 5, 5, FOLDS))
        X = sobol_sample(5, seed=100_910)
        f = np.array([problem(x) for x in X])
        features, seconds, failed = compute_features_timed(X, f, seed=100_910)
        assert list(failed) == ["ela_level"] and "ela_level" not in seconds
        assert len(features) == 55 - 9
        assert not any(k.startswith("ela_level.") for k in features)
        with pytest.raises(RuntimeError, match="ela_level"):
            compute_features(X, f, seed=100_910)
