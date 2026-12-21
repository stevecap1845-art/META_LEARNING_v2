"""
tests/test_phase5.py
--------------------
Tests for the Phase 5 code: the order and checks of the runs, resuming after
a stop or a power cut, a run that kills its worker, the workers' request to
run at full speed, the scores of rule 11 and 12, and the problem-by-problem
report. The runs here are tiny (2 candidates,
budget 60) and go to a scratch folder, never to results/phase5.
Run with:  python -m pytest tests/ -v
"""

import collections
import csv
import json
import os
import shutil
import sys
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import numpy as np
import pytest

import phase5_power_check
import phase5_report
import phase5_runs
from aad.candidates import CANDIDATES
from aad.scoring import run_scores
from aad.seeds import run_seed

TRAIN = phase5_runs.read_rows(os.path.join(phase5_runs.P4_DIR, "problems_train.csv"))
SMALL_BUDGET = 60
CANDS = (0, len(CANDIDATES) - 1)          # an ea variant and pycma's CMA-ES
DIES = (0, "73", 1)                       # (candidate, problem index, run) that kills its worker


def small_budget(dimension):
    return SMALL_BUDGET


def _dies_on_one(job):
    """A run function whose worker process dies on one particular run."""
    if (job[0], job[1], job[2]) == DIES:
        os._exit(3)
    return phase5_runs.run_one(job)


def _throttling_state():
    """(control mask, state mask) of this process's power throttling, as
    Windows reports it: (0, 0) Windows decides, (1, 0) full speed asked for."""
    import ctypes
    from ctypes import wintypes

    class State(ctypes.Structure):
        _fields_ = [("Version", wintypes.ULONG), ("ControlMask", wintypes.ULONG), ("StateMask", wintypes.ULONG)]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.GetProcessInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    kernel.GetProcessInformation.restype = wintypes.BOOL
    state = State(1, 0, 0)
    assert kernel.GetProcessInformation(kernel.GetCurrentProcess(), 4, ctypes.byref(state), ctypes.sizeof(state))
    return state.ControlMask, state.StateMask


def _layout(rows, runs):
    return phase5_runs.Layout(rows, runs, candidates=CANDS, budget_of=small_budget)


def _read(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _key(row):
    return row["candidate"], row["index"], int(row["run"])


def _without_time(row):
    return {k: v for k, v in row.items() if k != "seconds"}


class TestLayout:
    def test_training_layout_counts_and_rounds(self):
        layout = phase5_runs.Layout(TRAIN, range(phase5_runs.RUNS))
        assert layout.left() == 92 * 1_440 * 30
        jobs = layout.jobs()
        first = [next(jobs) for _ in range(92 * 480 + 1)]
        assert all(j[2] == 0 for j in first)                        # run 0 of everything first
        assert {TRAIN[int(j[1]) - 72]["dimension"] for j in first[:92 * 480]} == {"20"}  # d = 20 first
        assert (first[0][0], first[0][2], first[0][3]) == (0, 0, 39_000)   # budget 1,950 x 20
        assert TRAIN[int(first[-1][1]) - 72]["dimension"] == "10"          # then d = 10
        assert [j[0] for j in first[:92]] == list(range(92))      # every candidate on a problem

    def test_mark_checks_rows(self):
        layout = _layout(TRAIN[:2], range(3))
        row = {"index": "72", "candidate": CANDIDATES[0].id, "run": "1", "seed": str(run_seed(72, 1)),
               "budget": str(SMALL_BUDGET), "dimension": "5", "failure": "", "seconds": "0.1"}
        layout.mark(row)
        assert layout.left() == 2 * 2 * 3 - 1
        with pytest.raises(ValueError, match="twice"):
            layout.mark(row)
        with pytest.raises(ValueError, match="seed"):
            layout.mark(dict(row, run="2", seed="1"))
        with pytest.raises(ValueError, match="budget"):
            layout.mark(dict(row, run="2", seed=str(run_seed(72, 2)), budget="9750"))

    def test_trial_problems(self):
        rows = phase5_runs.trial_rows()
        assert [(r["dimension"], r["family"], r["replicate"]) for r in rows] == \
            [(str(d), str(f), "0") for d, f in phase5_runs.TRIAL_PROBLEMS]

    def test_four_parts(self):
        assert phase5_runs.PARTS == 4
        parts = [[r for r in TRAIN if phase5_runs.part_of(r) == p] for p in range(1, 5)]
        assert sorted(r["index"] for part in parts for r in part) == sorted(r["index"] for r in TRAIN)
        for part in parts:  # 360 problems: 5 of the 20 of every family in every dimension
            counts = collections.Counter((r["dimension"], r["family"]) for r in part)
            assert len(part) == 360 and len(counts) == 72 and set(counts.values()) == {5}
        assert {r["index"] for r in phase5_runs.trial_rows()} <= {r["index"] for r in parts[0]}
        assert phase5_runs.Layout(parts[1], range(phase5_runs.RUNS)).left() == 92 * 360 * 30
        assert phase5_runs.train_path("out", 3) == os.path.join("out", "runs_train_part3.csv")

    def test_four_test_parts(self):
        whole = phase5_runs.test_sets(10)
        assert [(name, len(rows)) for name, rows in whole] == [("runs_test", 720), ("runs_test_bbob", 72)]
        for k, (name, rows) in enumerate(whole):
            parts = [phase5_runs.test_sets(10, p)[k][1] for p in range(1, 5)]
            assert sorted(r["index"] for part in parts for r in part) == sorted(r["index"] for r in rows)
            for part in parts:  # 60 MA-BBOB or 6 BBOB problems in each dimension
                dims = collections.Counter(r["dimension"] for r in part)
                assert dims == {d: len(rows) // 12 for d in ("5", "10", "20")}
        assert phase5_runs.part_path("out", "runs_test_bbob", 2) == os.path.join("out", "runs_test_bbob_part2.csv")

    def test_train_and_test_need_their_part(self):
        for argv in (["train"], ["train", "--part", "5"], ["check", "--part", "1"], ["test"],
                     ["test", "--part", "0"], ["trial", "--part", "1"]):
            with pytest.raises(SystemExit):
                phase5_runs.main(argv)


class TestRepairTail:
    def test_half_written_line_and_zero_bytes(self, tmp_path):
        path = tmp_path / "runs.csv"
        path.write_bytes(b"a,b\n1,2\n3,4\n5,")
        assert phase5_runs.repair_tail(str(path)) == 2
        assert path.read_bytes() == b"a,b\n1,2\n3,4\n"
        path.write_bytes(b"a,b\n1,2\n3,4" + b"\x00" * 100)
        phase5_runs.repair_tail(str(path))
        assert path.read_bytes() == b"a,b\n1,2\n"
        path.write_bytes(b"a,b")  # the header itself half written
        phase5_runs.repair_tail(str(path))
        assert path.read_bytes() == b""
        path.write_bytes(b"a,b\n1,2\n")  # nothing to repair
        assert phase5_runs.repair_tail(str(path)) == 0


@pytest.fixture(scope="module")
def tiny_runs(tmp_path_factory):
    """2 candidates x 2 training problems (d = 5) x 3 runs at budget 60."""
    folder = tmp_path_factory.mktemp("phase5")
    path = str(folder / "runs.csv")
    written, _, _ = phase5_runs.execute(_layout(TRAIN[:2], range(3)), path, 2, "tiny", log=lambda line: None)
    assert written == 12
    return folder, path


class TestRuns:
    def test_every_run_once_with_its_seed_and_budget(self, tiny_runs):
        _, path = tiny_runs
        rows = _read(path)
        assert len(rows) == 12 and len({_key(r) for r in rows}) == 12
        for r in rows:
            assert int(r["seed"]) == run_seed(int(r["index"]), int(r["run"]))
            assert r["failure"] == "" and int(r["evaluations"]) == SMALL_BUDGET == int(r["budget"])
        assert list(rows[0]) == phase5_runs.FIELDS

    def test_nothing_left_runs_nothing(self, tiny_runs):
        _, path = tiny_runs
        written, _, _ = phase5_runs.execute(_layout(TRAIN[:2], range(3)), path, 2, "tiny", log=lambda line: None)
        assert written == 0 and len(_read(path)) == 12

    def test_resumes_after_a_power_cut(self, tiny_runs, tmp_path):
        _, path = tiny_runs
        full = {_key(r): r for r in _read(path)}
        lines = open(path, "rb").read().splitlines(keepends=True)
        cut = tmp_path / "cut.csv"
        # the header, 6 whole rows, half of the 7th, and zero bytes a power cut can leave
        cut.write_bytes(b"".join(lines[:7]) + lines[7][:40] + b"\x00" * 64)
        written, _, _ = phase5_runs.execute(_layout(TRAIN[:2], range(3)), str(cut), 2, "tiny", log=lambda line: None)
        assert written == 6
        rows = _read(cut)
        assert len(rows) == 12 and {_key(r) for r in rows} == set(full)
        for r in rows:  # the runs done again are the same runs
            assert _without_time(r) == _without_time(full[_key(r)])

    def test_a_duplicate_stops_the_resume(self, tiny_runs, tmp_path):
        _, path = tiny_runs
        lines = open(path, "rb").read().splitlines(keepends=True)
        dup = tmp_path / "dup.csv"
        dup.write_bytes(b"".join(lines) + lines[3])
        with pytest.raises(SystemExit, match="twice"):
            phase5_runs.execute(_layout(TRAIN[:2], range(3)), str(dup), 2, "tiny", log=lambda line: None)

    def test_a_run_that_kills_its_worker_is_a_failure(self, tmp_path, monkeypatch):
        monkeypatch.setattr(phase5_runs, "QUEUED_PER_WORKER", 1)
        path = str(tmp_path / "crash.csv")
        messages = []
        written, _, _ = phase5_runs.execute(_layout(TRAIN[1:2], range(3)), path, 2, "crash",
                                            run_fn=_dies_on_one, log=messages.append)
        rows = {_key(r): r for r in _read(path)}
        assert written == 6 and len(rows) == 6
        dead = rows[(CANDIDATES[DIES[0]].id, DIES[1], DIES[2])]
        assert dead["failure"] == phase5_runs.CRASH and dead["evaluations"] == ""
        assert all(r["failure"] == "" for k, r in rows.items() if k != (CANDIDATES[DIES[0]].id, DIES[1], DIES[2]))
        assert any("again alone" in m for m in messages)

    @pytest.mark.skipif(os.name != "nt", reason="a Windows setting")
    def test_every_worker_asks_for_full_speed(self):
        with ProcessPoolExecutor(2) as pool:  # a worker left to Windows
            assert pool.submit(_throttling_state).result() == (0, 0)
        with ProcessPoolExecutor(2, initializer=phase5_runs._init_worker, initargs=([],)) as pool:
            assert {pool.submit(_throttling_state).result() for _ in range(4)} == {(1, 0)}

    def test_speed_watch(self):
        watch = phase5_runs.SpeedWatch()
        row = {"candidate": CANDIDATES[0].id, "dimension": "5", "failure": ""}
        for _ in range(3 + 40):
            watch.add(dict(row, seconds=2.0))
        assert watch.slowdown() == 1.0
        for _ in range(40):
            watch.add(dict(row, seconds=3.0))
        watch.add(dict(row, seconds="", failure=phase5_runs.CRASH))  # a failed run counts for nothing
        assert watch.slowdown() == 1.5
        assert watch.slowdown() is None  # nothing new since

    def test_a_slowdown_is_reported(self, tmp_path):
        messages = []
        sink = phase5_runs.Sink(str(tmp_path / "runs.csv"), _layout(TRAIN[:1], range(1)), "tiny", messages.append)
        for seconds in [1.0] * 3 + [2.0] * 40:
            sink.speed.add({"candidate": CANDIDATES[0].id, "dimension": "5", "failure": "", "seconds": seconds})
        sink.report()
        sink.close()
        assert "runs take 2.00 times as long as at the start of this session" in messages[0]
        assert "WARNING" in messages[1]

    def test_check_finds_any_difference(self, tiny_runs):
        _, path = tiny_runs
        rows = _read(path)
        assert phase5_runs.different_runs(rows, rows) == []
        changed = [dict(r) for r in rows]
        changed[2]["best_fitness"] = "1.0"
        changed[5]["seconds"] = "99"  # the time does not count
        assert len(phase5_runs.different_runs(rows, changed)) == 1
        assert len(phase5_runs.different_runs(rows, rows[:-1])) == 1  # a run missing

    def test_test_runs_need_the_power_check(self, tmp_path):
        with pytest.raises(SystemExit, match="power_check.json"):
            phase5_runs.run_test(str(tmp_path), 2, print, 1)


class TestReport:
    def test_scores_follow_rules_11_and_12(self, tiny_runs, tmp_path):
        _, path = tiny_runs
        rows = _read(path)
        rows[4]["failure"] = "Error: made up"  # one failed run
        failed = tmp_path / "failed.csv"
        with open(failed, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=phase5_runs.FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        runs = phase5_report.Runs(str(failed), TRAIN[:2], runs=range(3), budget_of=small_budget)
        scores = runs.scores()
        cand = {c.id: i for i, c in enumerate(CANDIDATES)}
        for k, index in enumerate(("72", "73")):
            mine = [r for r in rows if r["index"] == index]
            expected = run_scores([{"f_minus_fopt": float(r["f_minus_fopt"]),
                                    "failure": r["failure"] or None} for r in mine])
            got = [scores[cand[r["candidate"]], k, int(r["run"])] for r in mine]
            assert got == pytest.approx(expected)
        table = runs.table()
        assert int(table["failures"].sum()) == 1 and int(table["runs"].sum()) == 12

    def test_problem_then_features_then_results(self, tiny_runs):
        _, path = tiny_runs
        runs = phase5_report.Runs(path, TRAIN[:2], runs=range(3), budget_of=small_budget)
        features, kept = phase5_report.load_features()
        text = "\n".join(phase5_report.problem_report(runs, runs.table(), features, kept, "3 runs"))
        a, b = text.index("===== Problem 72:"), text.index("===== Problem 73:")
        assert a < text.index("features:", a) < text.index("results :", a) < b
        assert b < text.index("features:", b) < text.index("results :", b)
        assert len(kept) == 32 and text.count(" = missing") == 0
        assert CANDIDATES[CANDS[0]].id in text and CANDIDATES[CANDS[1]].id in text

    def test_trial_report_lists_every_runs_f(self, tiny_runs):
        _, path = tiny_runs
        runs = phase5_report.Runs(path, TRAIN[:2], runs=range(3), budget_of=small_budget)
        text = "\n".join(phase5_report.trial_problem_lines(runs, runs.table()))
        assert "feature" not in text and "score" not in text
        a, b = text.index("===== Problem 72:"), text.index("===== Problem 73:")
        assert a < text.index("results :", a) < b < text.index("results :", b)
        assert "seeds   : problem 10,000; runs 1,072,000 to 1,072,002" in text
        for r in _read(path):  # every run's f, as the run file holds it
            assert f"{float(r['best_fitness']):11.4e}" in text
        lines = text.splitlines()
        ran = next(line.split() for line in lines if line.split()[:1] == [CANDIDATES[CANDS[0]].id])
        assert len(ran) == 7 and all(float(v) >= 0 for v in ran[1:5])   # 3 runs, the median, fails, s/run
        idle = next(line.split() for line in lines if line.split()[:1] == [CANDIDATES[1].id])
        assert idle[1:5] == ["-", "-", "-", "-"]                         # not run: no f yet

    def test_trial_report_names_the_best(self, tiny_runs, tmp_path):
        _, path = tiny_runs
        rows = _read(path)
        a, b = (CANDIDATES[c].id for c in CANDS)
        f_of = {(r["candidate"], r["index"], r["run"]): r["best_fitness"] for r in rows}
        for r in rows:
            if r["index"] == "72" and r["candidate"] == b:   # problem 72: b's runs copy a's, so they tie
                r["best_fitness"] = f_of[(a, "72", r["run"])]
            if r["index"] == "73" and r["candidate"] == a:   # problem 73: all of a's runs fail
                r["failure"] = "Error: made up"
        changed = tmp_path / "changed.csv"
        with open(changed, "w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=phase5_runs.FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        runs = phase5_report.Runs(str(changed), TRAIN[:2], runs=range(3), budget_of=small_budget)
        first, second = "\n".join(phase5_report.trial_problem_lines(runs, runs.table())).split("===== Problem 73:")
        assert "best    : 2 algorithms tie, each with median f " in first
        assert first.rstrip().endswith(f": {a}, {b}") and "next    :" not in first  # nobody else ran
        median_b = np.median([float(r["best_fitness"]) for r in rows if r["index"] == "73" and r["candidate"] == b])
        assert f"best    : {b}, median f {median_b:.4e}" in second
        assert f"next    : {a}, median f " in second and second.rstrip().endswith(", 3 failed")  # rule 12

    def test_part_files_read_together(self, tiny_runs, tmp_path):
        _, path = tiny_runs
        rows = _read(path)
        part = {r["index"]: phase5_runs.part_of(r) for r in TRAIN[:2]}
        assert part == {"72": 1, "73": 2}
        files = {phase5_runs.train_path(str(tmp_path), p): {i for i, q in part.items() if q == p} for p in (1, 2)}
        for p, file in enumerate(files, 1):
            with open(file, "w", newline="", encoding="utf-8") as fh:
                writer = csv.DictWriter(fh, fieldnames=phase5_runs.FIELDS)
                writer.writeheader()
                writer.writerows(r for r in rows if part[r["index"]] == p)
                if p == 1:  # problem 73 belongs to part 2: one of its runs in part 1's file is flagged
                    writer.writerow(next(r for r in rows if r["index"] == "73"))
        runs = phase5_report.Runs(list(files), TRAIN[:2], runs=range(3), budget_of=small_budget, allowed=files)
        assert runs.summary()[:2] == (12, 0)
        assert list(runs.issues) == ["a run in another part's file"] and len(runs.issues["a run in another part's file"]) == 1

    def test_train_report_of_one_part(self, tiny_runs, tmp_path, monkeypatch):
        real = phase5_report.Runs
        monkeypatch.setattr(phase5_report, "Runs", lambda path, rows, runs=range(3), budget_of=small_budget,
                            allowed=None: real(path, rows, runs, budget_of, allowed))
        _, path = tiny_runs
        shutil.copy(path, phase5_runs.train_path(str(tmp_path), 2))  # problem 72 (part 1) and 73 (part 2)
        phase5_report.report_train(str(tmp_path), part=2)
        text = (tmp_path / "integrity_train_part2.txt").read_text(encoding="utf-8")
        assert "Training runs, part 2 of 4" in text
        assert f"part 2, runs_train_part2.csv: 6 of {92 * 360 * 3:,} runs" in text
        assert "a run in another part's file: 6" in text  # problem 72's runs
        report = (tmp_path / "training_report_part2.txt").read_text(encoding="utf-8")
        assert "===== Problem 73:" in report and "===== Problem 72:" not in report
        assert (tmp_path / "performance_train_part2.csv").exists()

    def test_test_report_counts_only(self, tmp_path, monkeypatch):
        real = phase5_report.Runs
        monkeypatch.setattr(phase5_report, "Runs", lambda path, rows, runs=range(3), budget_of=small_budget,
                            allowed=None: real(path, rows, runs, budget_of, allowed))
        (tmp_path / "power_check.json").write_text('{"per_family": 10}', encoding="utf-8")
        first, second = phase5_runs.test_sets(10)[0][1][:2]  # positions 0 and 1: parts 1 and 2
        for part, row in ((1, first), (2, second)):
            phase5_runs.execute(_layout([row], range(3)), phase5_runs.part_path(str(tmp_path), "runs_test", part),
                                2, "tiny test", log=lambda line: None)
        phase5_report.report_test(str(tmp_path), part=1)
        text = (tmp_path / "integrity_test_part1.txt").read_text(encoding="utf-8")
        assert "MA-BBOB test, 10 per family, part 1 of 4" in text
        assert f"part 1, runs_test_part1.csv: 6 of {92 * 180 * 3:,} runs" in text
        assert f"part 1, runs_test_bbob_part1.csv (not here yet): 0 of {92 * 18 * 3:,} runs" in text
        assert "score" not in text.replace("no score", "")  # counts and failures only
        assert not list(tmp_path.glob("performance_test*"))  # a part writes no score table
        phase5_report.report_test(str(tmp_path))
        text = (tmp_path / "integrity_test.txt").read_text(encoding="utf-8")
        assert "all 4 parts" in text and f"part 2, runs_test_part2.csv: 6 of {92 * 180 * 3:,} runs" in text
        assert (tmp_path / "performance_test.csv").exists() and (tmp_path / "performance_test_bbob.csv").exists()

    def test_places_share_ties(self):
        assert phase5_report.places([0, 1, 2], [1.0, 1.0, 2.0], [1.0, 1.0, 3.0]) == {0: 1.5, 1: 1.5, 2: 3.0}
        assert phase5_report.places([2, 0], [5.0, 1.0, 0.5], [5.0, 1.0, 0.5]) == {2: 1.0, 0: 2.0}

    def test_training_results_per_problem(self, tiny_runs):
        _, path = tiny_runs
        runs = phase5_report.Runs(path, TRAIN[:2], runs=range(3), budget_of=small_budget)
        text = "\n".join(phase5_report.problem_f_lines(runs, runs.table(), phase5_report.summary_f_lines))
        a, b = text.index("===== Problem 72:"), text.index("===== Problem 73:")
        assert a < text.index("results : f over the 3 runs", a) < text.index("best    :", a) < b
        assert "median f      best f     worst f  at f_opt" in text and "feature" not in text
        rows = {r["candidate"]: [] for r in _read(path) if r["index"] == "72"}
        for r in _read(path):
            if r["index"] == "72":
                rows[r["candidate"]].append(float(r["best_fitness"]))
        block = text[a:b].splitlines()
        for name, values in rows.items():  # median, best and worst f as the run file holds them
            line = next(line.split() for line in block if line.split()[:1] == [name])
            assert line[1:4] == [f"{np.median(values):.4e}", f"{min(values):.4e}", f"{max(values):.4e}"]
            assert line[4:6] == ["0", "0"]  # no run at f_opt with a budget of 60, none failed
        idle = next(line.split() for line in block if line.split()[:1] == [CANDIDATES[1].id])
        assert idle[1:5] == ["-", "-", "-", "-"]

    def test_summary_at_a_glance(self, tiny_runs):
        _, path = tiny_runs
        runs = phase5_report.Runs(path, TRAIN[:2], runs=range(3), budget_of=small_budget)
        lines = phase5_report.summary_lines(runs)
        text = "\n".join(lines)
        assert "on 0 of the 2 problems the best algorithm reached f_opt" in text
        assert "on 2 no run of any algorithm reached it" in text
        wins = [line.split() for line in lines[lines.index(next(x for x in lines if x.startswith("Best on"))) + 2:]
                if line.split()[:1] in ([CANDIDATES[c].id] for c in CANDS)]
        assert sum(int(w[1]) for w in wins[:2]) == 2  # 2 problems, one best each (no tie here)
        places = {line.split()[1]: line.split()[2] for line in lines
                  if line.split()[:1] and line.split()[0].isdigit() and len(line.split()) == 6}
        assert {places[CANDIDATES[c].id] for c in CANDS} <= {"1.00", "1.50", "2.00"}
        assert places[CANDIDATES[1].id] == "-"  # never ran
        assert any(line.startswith("  F1 Sphere") for line in lines)

    def test_trial_report_unchanged(self, tmp_path):
        trial = os.path.join(phase5_runs.OUT_DIR, "trial_runs.csv")
        report = os.path.join(phase5_runs.OUT_DIR, "trial_report.txt")
        if not (os.path.exists(trial) and os.path.exists(report)):
            pytest.skip("the trial's files are not here")
        for name in ("trial_runs.csv", "trial_parts.csv"):
            shutil.copy(os.path.join(phase5_runs.OUT_DIR, name), tmp_path / name)
        phase5_report.report_trial(str(tmp_path))
        assert (tmp_path / "trial_report.txt").read_bytes() == open(report, "rb").read()

    def test_integrity_counts(self, tiny_runs):
        _, path = tiny_runs
        runs = phase5_report.Runs(path, TRAIN[:2], runs=range(3), budget_of=small_budget)
        once, twice, missing = runs.summary()
        assert (once, twice) == (12, 0) and missing == 92 * 2 * 3 - 12  # only 2 of 92 candidates ran
        lines, complete = phase5_report.integrity_lines(runs, "tiny")
        assert not complete and not runs.issues and not runs.tail

    def test_ranks(self):
        assert phase5_report.ranks([0.5, -1.0, 0.5, float("nan"), 2.0]) == [2, 1, 2, 5, 4]


def _made_up(problem_sd, family_parts=None, seed=0):
    """One made-up pair's differences on 24 families x 3 dimensions x 20
    problems: the family parts (all 0.25 if not given) plus noise of
    *problem_sd* per problem; and the columns of each family and dimension."""
    rng = np.random.default_rng(seed)
    parts = np.full(24, 0.25) if family_parts is None else np.asarray(family_parts, float)
    diff = np.repeat(parts, 60) + rng.normal(0, problem_sd, 24 * 60)
    cells = [[list(range(60 * f + 20 * d, 60 * f + 20 * d + 20)) for d in range(3)] for f in range(24)]
    return diff, cells


class TestPowerCheck:
    def power(self, diff, cells, n):
        return phase5_power_check.power(diff, cells, n, np.random.default_rng(1))

    def test_no_noise_always_found(self):
        diff, cells = _made_up(1e-6)
        assert self.power(diff, cells, 5) == 1.0

    def test_much_noise_seldom_found(self):
        diff, cells = _made_up(50.0)
        assert self.power(diff, cells, 5) < 0.1 and self.power(diff, cells, 10) < 0.1

    def test_ten_problems_find_more(self):
        diff, cells = _made_up(2.0)
        five, ten = self.power(diff, cells, 5), self.power(diff, cells, 10)
        assert 0.1 < five < 0.9 and ten > five + 0.15

    def test_spread_between_families_is_kept(self):
        # half the families +3, half -3, no noise within them: more problems cannot help
        diff, cells = _made_up(1e-6, family_parts=[3.0, -3.0] * 12)
        assert self.power(diff, cells, 10) < 0.2

    def test_on_the_real_training_table(self, tmp_path, monkeypatch):
        table = os.path.join(phase5_runs.OUT_DIR, "performance_train.csv")
        if not os.path.exists(table):
            pytest.skip("the training score table is not made yet")
        shutil.copy(table, tmp_path / "performance_train.csv")
        monkeypatch.setattr(phase5_power_check, "SIMULATIONS", 200)
        phase5_power_check.main(str(tmp_path))
        result = json.loads((tmp_path / "power_check.json").read_text(encoding="utf-8"))
        assert result["per_family"] == (5 if result["median_power"]["5"] >= 0.8 else 10)
        assert result["pairs"] == 45 and len(result["candidates"]) == 10
        assert "Decision:" in (tmp_path / "power_check.txt").read_text(encoding="utf-8")
