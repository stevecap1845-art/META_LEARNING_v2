"""Phase 5: the performance dataset (rules.md, rules 4, 8, 9 and 12, with the
dated entries of 2026-12-07). Every candidate is run on every problem, 30
runs each, at the budget B - S = 1,950 x d. From the repository root:

    .venv\\Scripts\\python.exe scripts\\phase5_runs.py trial
    .venv\\Scripts\\python.exe scripts\\phase5_runs.py check
    .venv\\Scripts\\python.exe scripts\\phase5_runs.py train --part 1
    .venv\\Scripts\\python.exe scripts\\phase5_runs.py test --part 1

trial: all 92 candidates on 6 training problems, runs 0 to 4 on 15 workers,
then runs 5 to 9 on 23, written to results/phase5/trial_runs.csv; each part's
time goes to trial_parts.csv, from which the report estimates the training
time. About 20 minutes.
check: whether this computer gives the trial's results exactly (run 0 of
every candidate on trial problems 252 and 1212, every value but the time),
and how long a training part would take on it. Run it on each computer
before its part.
train --part K: the training runs are split over four computers (the
owner's decision of 2026-12-08). Part K is every fourth training problem
(positions K - 1, K + 3, ...): 360 problems, 120 in each dimension and 5 of
each family's 20, with all candidates and 30 runs each, written to
results/phase5/runs_train_partK.csv (about a million rows, 460 MB). Part 1
holds the trial's problems: run it on the computer that ran the trial.
test --part K: needs results/phase5/power_check.json, written by the power
check (rule 17). The test runs are split over four computers in the same way
(the owner's decision of 2026-12-18): part K's share of the MA-BBOB test
problems the power check sets, then its share of the 72 BBOB test problems,
every fourth problem of each file, 30 runs each, written to
runs_test_partK.csv and runs_test_bbob_partK.csv. With 10 per family, a part
is 180 MA-BBOB and 18 BBOB problems. The test results stay unopened until
Phase 10; nothing here shows them.

Every run is written as soon as it ends. Stopped for any reason (Ctrl+C, a
closed window, a power cut), the same command carries on where it stopped: it
removes a half-written last line, skips every run already written and runs
the rest. Runs go in rounds, run 0 of every candidate on every problem, then
run 1, and so on, so a job stopped early leaves whole rounds behind. A run
that makes its worker process die is run again alone, and if it kills that
worker too it is recorded as a failure (rule 12). While the job runs, the
computer is kept from going to sleep, and every process asks Windows to run
it at full speed even when its window is not in front; check, train and test
use all the computer's logical processors but one unless --workers says
otherwise. Progress goes to the screen and to a .log file next to the runs,
with a warning if the runs slow down.
"""

import argparse
import collections
import contextlib
import csv
import json
import math
import multiprocessing
import multiprocessing.connection
import os
import signal
import statistics
import sys
import tempfile
import threading
import time
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from aad import problem_generator as gen  # noqa: E402
from aad.candidates import CANDIDATES  # noqa: E402
from aad.runner import run_candidate  # noqa: E402
from aad.seeds import run_seed  # noqa: E402

P4_DIR = os.path.join(ROOT, "results", "phase4")
OUT_DIR = os.path.join(ROOT, "results", "phase5")
RUNS = 30                  # rule 8, for training and test problems alike
PARTS = 4                 # the training runs' parts, one per computer (the owner's decision of 2026-12-08)
CHECK_PROBLEMS = ("252", "1212")  # trial problems (d = 5 and 20) whose run 0 the check repeats
SLOW_WARNING = 1.3         # warn when runs take this many times as long as at a session's start
QUEUED_PER_WORKER = 4      # runs handed out ahead, so no worker waits for work
RENEW_EVERY = 50_000       # fresh worker processes after this many runs, against slow memory growth
FSYNC_SECONDS = 60         # how often the run file is forced onto the disk
REPORT_SECONDS = 300       # how often progress is printed
DYING_LIMIT = 3            # stop if this many runs in a row kill their worker even alone
# the trial: (dimension, family) of 6 training problems, replicate 0 of each
TRIAL_PROBLEMS = ((5, 10), (5, 21), (10, 10), (10, 21), (20, 10), (20, 21))
TRIAL_PARTS = ((range(0, 5), 15), (range(5, 10), 23))  # (runs, workers)
CHECKPOINTS = [f"best_at_{5 * k}pct" for k in range(1, 21)]
FIELDS = ["set", "index", "dimension", "family", "fold", "candidate", "run", "seed", "budget",
          "evaluations", "best_fitness", "f_minus_fopt", "seconds", "restarts", "outside",
          "failure"] + CHECKPOINTS
CRASH = ("WorkerStopped: the worker process stopped during this run, first with other runs "
         "and then alone")


def budget(dimension) -> int:
    """B - S = 1,950 x d, the budget of every Phase 5 run (rule 4)."""
    return 1950 * int(dimension)


def read_rows(path):
    with open(path, encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def part_of(row) -> int:
    """The part (1 to 4) of a training or test problem: every fourth problem
    in its file's order. A training part has 120 problems in each dimension
    and 5 of each family's 20; a test part, 60 MA-BBOB problems in each
    dimension (2 or 3 of each family's 10) and 6 BBOB problems."""
    return int(row["position"]) % PARTS + 1


def part_path(out_dir, name, part):
    return os.path.join(out_dir, f"{name}_part{part}.csv")


def train_path(out_dir, part):
    return part_path(out_dir, "runs_train", part)


# ---------------------------------------------------------------- workers

_PROBLEMS = {}


def _watch_parent():
    """Quit this worker as soon as the main process is gone, so that a job
    killed from outside (Task Manager, for instance) leaves no workers behind."""
    parent = multiprocessing.parent_process()
    if parent is not None:
        multiprocessing.connection.wait([parent.sentinel])
        os._exit(1)


def full_speed() -> bool:
    """Ask Windows to run this process at full speed when its window is not in
    front or nobody uses the computer. Without it, Windows 11 treats the runs
    as background work and puts them on the processor's slow cores, where
    they took twice as long (measured 2026-12-08). True if Windows took it."""
    if os.name != "nt":
        return True
    import ctypes
    from ctypes import wintypes

    class PowerThrottling(ctypes.Structure):  # PROCESS_POWER_THROTTLING_STATE
        _fields_ = [("Version", wintypes.ULONG), ("ControlMask", wintypes.ULONG), ("StateMask", wintypes.ULONG)]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.SetProcessInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    kernel.SetProcessInformation.restype = wintypes.BOOL
    state = PowerThrottling(1, 1, 0)  # version 1; execution-speed throttling (bit 1) taken in hand, and off
    return bool(kernel.SetProcessInformation(kernel.GetCurrentProcess(), 4,  # 4 = ProcessPowerThrottling
                                             ctypes.byref(state), ctypes.sizeof(state)))


def _init_worker(rows):
    full_speed()  # every worker asks for itself: Windows judges each process on its own
    signal.signal(signal.SIGINT, signal.SIG_IGN)  # Ctrl+C is the main process's to handle
    threading.Thread(target=_watch_parent, daemon=True).start()
    _PROBLEMS.update({row["index"]: row for row in rows})


def run_one(job):
    """One run. *job* is (candidate position, problem index, run, budget)."""
    c, index, r, run_budget = job
    row = _PROBLEMS[index]
    seed = run_seed(int(index), r)
    record = run_candidate(CANDIDATES[c], gen.rebuild(row), run_budget, seed)
    out = {"set": row["set"], "index": index, "dimension": row["dimension"], "family": row["family"],
           "fold": row["fold"], "candidate": CANDIDATES[c].id, "run": r, "seed": seed}
    out.update({k: record[k] for k in ("budget", "evaluations", "best_fitness", "f_minus_fopt",
                                       "seconds", "restarts", "outside")})
    out["failure"] = record["failure"] or ""
    out.update(zip(CHECKPOINTS, record["checkpoints"]))
    return out


def crash_row(job, row):
    """The failure row of a run that killed its worker process twice."""
    c, index, r, run_budget = job
    return {"set": row["set"], "index": index, "dimension": row["dimension"], "family": row["family"],
            "fold": row["fold"], "candidate": CANDIDATES[c].id, "run": r,
            "seed": run_seed(int(index), r), "budget": run_budget, "failure": CRASH}


# ---------------------------------------------------------------- the run file

def repair_tail(path) -> int:
    """Cut a half-written last line, and any zero bytes a power cut left,
    off the end of *path*, so that the next row starts on a fresh line.
    Returns the number of bytes removed."""
    size = os.path.getsize(path)
    start = max(0, size - 1_048_576)
    with open(path, "r+b") as fh:
        fh.seek(start)
        tail = fh.read()
        if b"\x00" in tail:
            tail = tail[:tail.index(b"\x00")]
        cut = tail.rfind(b"\n") + 1
        if cut == 0 and start > 0:
            raise SystemExit(f"{path}: no complete line in its last megabyte; the file needs a look")
        if start + cut != size:
            fh.truncate(start + cut)
            fh.flush()
            os.fsync(fh.fileno())
    return size - (start + cut)


class Layout:
    """The runs one command must produce: the problems, the candidates, the
    run numbers and their budgets, and which of them are already written."""

    def __init__(self, rows, runs, candidates=None, budget_of=budget):
        self.rows = rows
        self.runs = list(runs)
        self.candidates = list(range(len(CANDIDATES))) if candidates is None else list(candidates)
        self.budget_of = budget_of
        self.position = {row["index"]: k for k, row in enumerate(rows)}
        self.cand_position = {c.id: i for i, c in enumerate(CANDIDATES)}
        self.dims = np.array([int(row["dimension"]) for row in rows])
        self.done = np.zeros((len(CANDIDATES), len(rows), RUNS), dtype=bool)
        self.time_sum = np.zeros((len(CANDIDATES), 3))   # seconds of written runs, per dimension 5, 10, 20
        self.time_runs = np.zeros((len(CANDIDATES), 3))

    def jobs(self):
        """The runs still to do, in rounds: every candidate on every problem
        for run 0, then run 1, and so on; within a round d = 20 first. Each
        job is (candidate position, problem index, run, budget)."""
        order = sorted(range(len(self.rows)), key=lambda k: -self.dims[k])
        for r in self.runs:
            for k in order:
                row = self.rows[k]
                for c in self.candidates:
                    if not self.done[c, k, r]:
                        yield c, row["index"], r, self.budget_of(row["dimension"])

    def _missing(self):
        """Runs still to do, per (candidate, problem)."""
        block = self.done[np.ix_(self.candidates, np.arange(len(self.rows)), self.runs)]
        return (~block).sum(axis=2)

    def left(self) -> int:
        return int(self._missing().sum())

    def mark(self, row):
        """Check a row (its values as strings) against rules 4 and 9 and mark
        its run done. Raises ValueError if it does not belong here."""
        index, c = row["index"], self.cand_position.get(row["candidate"])
        k = self.position.get(index)
        if k is None or c is None:
            raise ValueError(f"unknown problem {index} or candidate {row['candidate']}")
        r, d = int(row["run"]), int(self.dims[k])
        if not 0 <= r < RUNS or int(row["seed"]) != run_seed(int(index), r):
            raise ValueError(f"run {r} of {row['candidate']} on problem {index}: wrong run or seed")
        if int(row["budget"]) != self.budget_of(d) or int(row["dimension"]) != d:
            raise ValueError(f"run {r} of {row['candidate']} on problem {index}: wrong budget or dimension")
        if self.done[c, k, r]:
            raise ValueError(f"run {r} of {row['candidate']} on problem {index} is written twice")
        self.done[c, k, r] = True
        if not row["failure"]:
            slot = (5, 10, 20).index(d) if d in (5, 10, 20) else 0
            self.time_sum[c, slot] += float(row["seconds"])
            self.time_runs[c, slot] += 1

    def read(self, path):
        """Mark every run already in *path*, after repairing its end.
        Returns (bytes removed from the end, rows read)."""
        if not os.path.exists(path) or os.path.getsize(path) == 0:
            return 0, 0
        removed = repair_tail(path)
        rows = 0
        with open(path, newline="", encoding="utf-8") as fh:
            reader = csv.reader(fh)
            header = next(reader, None)
            if header is None:
                return removed, 0
            if header != FIELDS:
                raise SystemExit(f"{path}: its columns are not the ones this script writes")
            for line, values in enumerate(reader, 2):
                if len(values) != len(FIELDS):
                    raise SystemExit(f"{path}, line {line}: {len(values)} values instead of {len(FIELDS)}")
                try:
                    self.mark(dict(zip(FIELDS, values)))
                except ValueError as exc:
                    raise SystemExit(f"{path}, line {line}: {exc}")
                rows += 1
        return removed, rows

    def cpu_left(self):
        """Seconds of runs still to do, from each candidate's mean time per
        run in each dimension so far; None before any run is written."""
        if self.time_runs.sum() == 0:
            return None
        overall = self.time_sum.sum() / self.time_runs.sum()
        mean = np.where(self.time_runs > 0, self.time_sum / np.maximum(self.time_runs, 1), overall)
        slots = np.array([(5, 10, 20).index(d) if d in (5, 10, 20) else 0 for d in self.dims])
        per_run = mean[np.ix_(self.candidates, range(3))][:, slots]   # (candidates, problems)
        return float((self._missing() * per_run).sum())


class SpeedWatch:
    """Whether the runs slow down: each run's time against the first three
    runs of the same candidate in the same dimension in this session."""

    def __init__(self):
        self.first = collections.defaultdict(list)
        self.ratios = []

    def add(self, row):
        if row.get("failure") or not row.get("seconds"):
            return
        first = self.first[row["candidate"], str(row["dimension"])]
        if len(first) < 3:
            first.append(float(row["seconds"]))
        else:
            self.ratios.append(float(row["seconds"]) / statistics.median(first))

    def slowdown(self):
        """The median of those ratios since the last call (1 = as fast as at
        the start), or None if fewer than 30 runs came in."""
        ratios, self.ratios = self.ratios, []
        return statistics.median(ratios) if len(ratios) >= 30 else None


class Sink:
    """Checks each finished run, appends it to the run file, forces the file
    onto the disk every minute, and prints progress."""

    def __init__(self, path, layout, label, log):
        self.layout, self.label, self.log = layout, label, log
        self.fh = open(path, "a", newline="", encoding="utf-8")
        self.writer = csv.DictWriter(self.fh, fieldnames=FIELDS)
        if self.fh.tell() == 0:
            self.writer.writeheader()
        self.written, self.cpu = 0, 0.0
        self.start = self.last_sync = self.last_report = time.time()
        self.total = layout.left()
        self.speed = SpeedWatch()

    def __call__(self, row):
        self.layout.mark({k: "" if v is None else str(v) for k, v in row.items()})
        self.writer.writerow(row)
        self.fh.flush()
        self.written += 1
        self.cpu += float(row.get("seconds") or 0)
        self.speed.add(row)
        now = time.time()
        if now - self.last_sync >= FSYNC_SECONDS:
            os.fsync(self.fh.fileno())
            self.last_sync = now
        if now - self.last_report >= REPORT_SECONDS:
            self.report(now)

    def report(self, now=None):
        now = now or time.time()
        self.last_report = now
        wall = now - self.start
        line = (f"{self.label}: {self.written:,} of {self.total:,} runs written this session "
                f"in {wall / 3600:.1f} h")
        cpu_left = self.layout.cpu_left()
        if self.cpu > 0 and wall > 60 and cpu_left is not None:
            line += f"; about {cpu_left / (self.cpu / wall) / 3600:.1f} h left"
        slow = self.speed.slowdown()
        if slow is not None:
            line += f"; runs take {slow:.2f} times as long as at the start of this session"
        self.log(line)
        if slow is not None and slow >= SLOW_WARNING:
            self.log(f"{self.label}: WARNING: the runs have slowed to {1 / slow:.0%} of their speed at the start "
                     "of this session. Check that no other program keeps the computer busy, that it is not too "
                     "hot (air vents free) and that Task Manager does not show python in efficiency mode; "
                     "Ctrl+C and the same command again start a fresh session")

    def close(self):
        self.fh.flush()
        os.fsync(self.fh.fileno())
        self.fh.close()


# ---------------------------------------------------------------- running

def _pool_pass(jobs, rows, workers, run_fn, sink, limit):
    """Run jobs from the iterator *jobs* on fresh worker processes until it
    is used up or *limit* runs have been handed out. Returns (the jobs that
    were out when a worker process died, whether the iterator is used up)."""
    pool = ProcessPoolExecutor(max_workers=workers, initializer=_init_worker, initargs=(rows,))
    pending, held, handed, used_up, interrupted = {}, None, 0, False, False
    try:
        while True:
            while len(pending) < workers * QUEUED_PER_WORKER and handed < limit and not used_up:
                held = next(jobs, None)
                if held is None:
                    used_up = True
                    break
                pending[pool.submit(run_fn, held)] = held
                held = None
                handed += 1
            if not pending:
                return [], used_up
            # the timeout lets Ctrl+C through on Windows
            finished, _ = wait(pending, timeout=1.0, return_when=FIRST_COMPLETED)
            for future in finished:
                held = pending.pop(future)
                sink(future.result())
                held = None
    except BrokenProcessPool:
        return list(pending.values()) + ([held] if held is not None else []), False
    except KeyboardInterrupt:
        interrupted = True
        raise
    finally:
        pool.shutdown(wait=not interrupted, cancel_futures=True)


def _alone(job, rows, run_fn):
    """Run one job on a worker process of its own; None if that worker dies too."""
    pool = ProcessPoolExecutor(max_workers=1, initializer=_init_worker, initargs=(rows,))
    try:
        return pool.submit(run_fn, job).result()
    except BrokenProcessPool:
        return None
    finally:
        pool.shutdown(wait=True, cancel_futures=True)


def execute(layout, out_path, workers, label, run_fn=run_one, log=print):
    """Run every run of *layout* not yet in *out_path*, appending each one to
    it. Returns (runs written, their seconds summed, wall seconds) for this
    session."""
    started = time.time()
    removed, already = layout.read(out_path)
    if removed:
        log(f"{label}: removed a half-written last line ({removed} bytes) from {os.path.basename(out_path)}")
    sink = Sink(out_path, layout, label, log)
    log(f"{label}: {already:,} runs already written, {sink.total:,} to run on {workers} workers")
    by_index = {row["index"]: row for row in layout.rows}
    jobs = layout.jobs()
    try:
        first = next(jobs, None)  # the first run goes alone, so a broken set-up records nothing
        if first is not None:
            result = _alone(first, layout.rows, run_fn)
            if result is None:
                raise SystemExit(f"{label}: the first run's worker process died, and nothing was "
                                 "recorded; check the set-up before starting again")
            sink(result)
        used_up, dying = first is None, 0
        while not used_up:
            stopped, used_up = _pool_pass(jobs, layout.rows, workers, run_fn, sink, RENEW_EVERY)
            for job in stopped:
                name = f"{CANDIDATES[job[0]].id}, run {job[2]} on problem {job[1]}"
                log(f"{label}: a worker process stopped; running {name} again alone")
                result = _alone(job, layout.rows, run_fn)
                if result is not None:
                    dying = 0
                    sink(result)
                    continue
                dying += 1
                sink(crash_row(job, by_index[job[1]]))
                log(f"{label}: {name} stopped its worker again; recorded as a failure (rule 12)")
                if dying >= DYING_LIMIT:
                    raise SystemExit(f"{label}: {dying} runs in a row stopped their worker process; "
                                     "stopped, please look at the set-up")
            if stopped:
                used_up = False
    finally:
        sink.report()
        sink.close()
    log(f"{label}: {sink.written:,} runs written this session; {layout.left():,} left")
    return sink.written, sink.cpu, time.time() - started


# ---------------------------------------------------------------- the three commands

def trial_rows():
    rows = read_rows(os.path.join(P4_DIR, "problems_train.csv"))
    wanted = [(str(d), str(f)) for d, f in TRIAL_PROBLEMS]
    picked = [r for r in rows if r["replicate"] == "0" and (r["dimension"], r["family"]) in wanted]
    picked.sort(key=lambda r: wanted.index((r["dimension"], r["family"])))
    if len(picked) != len(TRIAL_PROBLEMS):
        raise SystemExit("the trial's problems are not all in problems_train.csv")
    return picked


def run_trial(out_dir, log, candidates=None):
    """The trial's two parts. *candidates* (positions) is for tests only."""
    rows = trial_rows()
    out_path = os.path.join(out_dir, "trial_runs.csv")
    parts_path = os.path.join(out_dir, "trial_parts.csv")
    most = max(1, (os.cpu_count() or 2) - 1)
    for number, (runs, workers) in enumerate(TRIAL_PARTS, 1):
        workers = min(workers, most)
        written, cpu, wall = execute(Layout(rows, runs, candidates=candidates), out_path, workers,
                                     f"trial part {number}", log=log)
        if written:  # each session's time, for the speed of each number of workers
            new = not os.path.exists(parts_path)
            with open(parts_path, "a", newline="", encoding="utf-8") as fh:
                writer = csv.writer(fh)
                if new:
                    writer.writerow(["part", "runs", "workers", "runs_written", "wall_seconds", "run_seconds"])
                writer.writerow([number, f"{runs.start}-{runs.stop - 1}", workers, written,
                                 round(wall, 1), round(cpu, 1)])


def different_runs(expected, got):
    """The runs of *expected* (rows of a run file) missing from *got* or
    different there in any value but the time."""
    found = {(r["candidate"], r["index"], r["run"]): r for r in got}
    out = []
    for r in expected:
        other = found.get((r["candidate"], r["index"], r["run"]))
        if other is None or any(r[k] != other[k] for k in FIELDS if k != "seconds"):
            out.append(f"{r['candidate']}, run {r['run']}, problem {r['index']}")
    return out


def run_check(out_dir, workers, log):
    """Whether this computer gives the trial's results exactly, and how long
    a training part would take on it."""
    trial_path = os.path.join(out_dir, "trial_runs.csv")
    if not os.path.exists(trial_path):
        raise SystemExit("results/phase5/trial_runs.csv is missing: copy the whole project folder")
    expected = [r for r in read_rows(trial_path) if r["index"] in CHECK_PROBLEMS and r["run"] == "0"]
    rows = [r for r in trial_rows() if r["index"] in CHECK_PROBLEMS]
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "check_runs.csv")
        execute(Layout(rows, range(1)), path, workers, "check", log=log)
        got = read_rows(path)
    differ = different_runs(expected, got)
    if differ:
        log(f"check: {len(differ)} of {len(expected)} runs DIFFER from the trial's on this computer "
            f"(e.g. {'; '.join(differ[:5])}): do not run a training part here")
    else:
        log(f"check: all {len(expected)} runs are identical to the trial's on this computer")
    seconds = {(r["candidate"], r["dimension"]): float(r["seconds"]) for r in got if not r["failure"]}
    per_problem = sum(seconds[c.id, "5"] + math.sqrt(seconds[c.id, "5"] * seconds[c.id, "20"]) + seconds[c.id, "20"]
                      for c in CANDIDATES if (c.id, "5") in seconds and (c.id, "20") in seconds)
    log(f"check: at this speed a training part (360 problems x {len(CANDIDATES)} candidates "
        f"x {RUNS} runs) takes about {per_problem * 120 * RUNS / workers / 86400:.1f} days on {workers} workers "
        "(d = 10 estimated from d = 5 and 20)")


def power_check(out_dir):
    """The power check's result (rule 17): the MA-BBOB test problems run per
    family and dimension, 5 or 10."""
    check_path = os.path.join(out_dir, "power_check.json")
    if not os.path.exists(check_path):
        raise SystemExit("results/phase5/power_check.json is missing: the power check (rule 17) "
                         "is decided after the training runs, before any test run")
    with open(check_path, encoding="utf-8") as fh:
        per_family = json.load(fh)["per_family"]
    if per_family not in (5, 10):
        raise SystemExit(f"power_check.json: per_family must be 5 or 10, not {per_family}")
    return per_family


def test_sets(per_family, part=None):
    """The two test sets as (run file name, problems): the first *per_family*
    MA-BBOB test problems of each family and dimension, and the 72 BBOB test
    problems; only *part*'s problems if given."""
    mabbob = [r for r in read_rows(os.path.join(P4_DIR, "problems_test.csv")) if int(r["replicate"]) < per_family]
    bbob = read_rows(os.path.join(P4_DIR, "problems_test_bbob.csv"))
    if part is not None:
        mabbob, bbob = ([r for r in rows if part_of(r) == part] for rows in (mabbob, bbob))
    return [("runs_test", mabbob), ("runs_test_bbob", bbob)]


def run_test(out_dir, workers, log, part):
    """One part of the test runs: its MA-BBOB test problems, then its BBOB
    test problems, each set in a run file of its own."""
    per_family = power_check(out_dir)
    sets = test_sets(per_family, part)
    log(f"test part {part} of {PARTS}: the power check sets {per_family} MA-BBOB test problems per family "
        f"and dimension; this part runs {len(sets[0][1])} of them and {len(sets[1][1])} BBOB test problems")
    labels = {"runs_test": f"MA-BBOB, {per_family} per family", "runs_test_bbob": "BBOB, instance 2"}
    for name, rows in sets:
        execute(Layout(rows, range(RUNS)), part_path(out_dir, name, part), workers,
                f"test part {part} of {PARTS} ({labels[name]})", log=log)


@contextlib.contextmanager
def keep_awake():
    """Keep Windows from going to sleep while the runs go (the screen may still turn off)."""
    if os.name != "nt":
        yield
        return
    import ctypes
    set_state = ctypes.windll.kernel32.SetThreadExecutionState
    set_state.argtypes, set_state.restype = [ctypes.c_uint32], ctypes.c_uint32
    continuous, system_required = 0x80000000, 0x00000001
    set_state(continuous | system_required)
    try:
        yield
    finally:
        set_state(continuous)


@contextlib.contextmanager
def no_quick_edit():
    """Turn off the console's QuickEdit mode while the runs go: with it on,
    a click in the window pauses the program until a key is pressed."""
    if os.name != "nt":
        yield
        return
    import ctypes
    kernel = ctypes.windll.kernel32
    kernel.GetStdHandle.argtypes, kernel.GetStdHandle.restype = [ctypes.c_int32], ctypes.c_void_p
    kernel.GetConsoleMode.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
    kernel.SetConsoleMode.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    handle = kernel.GetStdHandle(-10)  # standard input
    mode = ctypes.c_uint32()
    if not handle or not kernel.GetConsoleMode(handle, ctypes.byref(mode)):
        yield  # not a console window
        return
    kernel.SetConsoleMode(handle, (mode.value | 0x0080) & ~0x0040)  # extended flags on, QuickEdit off
    try:
        yield
    finally:
        kernel.SetConsoleMode(handle, mode.value)


def machine():
    """This computer and its set-up, for the log, so that each part's log says
    where it ran; and advice if its power plan holds the processor back."""
    import platform
    from importlib.metadata import version
    text, advice = f"computer {platform.node()}: {os.cpu_count()} logical processors", None
    if os.name == "nt":
        import ctypes
        import subprocess
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
            text += f", {winreg.QueryValueEx(key, 'ProcessorNameString')[0].strip()}"

        class Memory(ctypes.Structure):  # MEMORYSTATUSEX
            _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                (name, ctypes.c_ulonglong) for name in ("total", "free", "page_total", "page_free",
                                                        "virtual_total", "virtual_free", "extended_free")]

        memory = Memory(ctypes.sizeof(Memory))
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory)):
            text += f", {memory.total / 2 ** 30:.1f} GB of memory"
        try:
            scheme = subprocess.run(["powercfg", "/getactivescheme"], capture_output=True, text=True,
                                    timeout=30).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            scheme = ""
        text += f"; power plan: {scheme.split('(')[-1].rstrip(')') if '(' in scheme else 'unknown'}"
        # Windows' own Balanced and Power saver plans
        if any(guid in scheme.lower() for guid in ("381b4222-f694-41f0-9685-ff5bb260df2e",
                                                    "a1841308-3541-4fab-bc81-f71556f20b4a")):
            advice = "for the most speed, set the power plan to High performance (Control Panel, Power Options)"
    text += f"; Python {platform.python_version()}, " + ", ".join(
        f"{name} {version(name)}" for name in ("numpy", "ioh", "mealpy", "cma"))
    return text, advice


def main(argv=None):
    parser = argparse.ArgumentParser(description="Phase 5 runs: trial, check, train or test")
    parser.add_argument("which", choices=("trial", "check", "train", "test"))
    parser.add_argument("--part", type=int, choices=range(1, PARTS + 1),
                        help="train and test: the part this computer runs, 1 to 4")
    parser.add_argument("--workers", type=int,
                        help="worker processes for check, train and test; all logical processors but one if not given")
    args = parser.parse_args(argv)
    if args.which in ("train", "test") and args.part is None:
        parser.error(f"{args.which} needs --part 1, 2, 3 or 4: the part this computer runs")
    if args.part is not None and args.which not in ("train", "test"):
        parser.error("--part goes with train and test only")
    most = max(1, (os.cpu_count() or 2) - 1)
    workers = most if args.workers is None else args.workers
    if not 1 <= workers <= most:
        raise SystemExit(f"--workers must be from 1 to {most} on this computer")
    os.makedirs(OUT_DIR, exist_ok=True)
    log_path = os.path.join(OUT_DIR, {"trial": "trial_runs", "check": "check", "test": f"runs_test_part{args.part}",
                                      "train": f"runs_train_part{args.part}"}[args.which] + ".log")

    def log(line):
        stamped = f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {line}"
        print(stamped, flush=True)
        with open(log_path, "a", encoding="utf-8") as fh:
            fh.write(stamped + "\n")

    with keep_awake(), no_quick_edit():
        about, advice = machine()
        log(about + ("" if args.which == "trial" else f"; {workers} workers"))
        if advice:
            log(advice)
        if not full_speed():
            log("Windows did not take the request to run at full speed: the runs may take twice as long "
                "while this window is not in front")
        try:
            if args.which == "trial":
                if args.workers is not None:
                    log("the trial always uses 15 and then 23 workers; --workers is not used")
                run_trial(OUT_DIR, log)
            elif args.which == "check":
                run_check(OUT_DIR, workers, log)
            elif args.which == "train":
                rows = [r for r in read_rows(os.path.join(P4_DIR, "problems_train.csv")) if part_of(r) == args.part]
                execute(Layout(rows, range(RUNS)), train_path(OUT_DIR, args.part), workers,
                        f"training part {args.part} of {PARTS}", log=log)
            else:
                run_test(OUT_DIR, workers, log, args.part)
        except KeyboardInterrupt:
            log("stopped by Ctrl+C; every run written so far is kept. Run the same command to go on.")


if __name__ == "__main__":
    main()
