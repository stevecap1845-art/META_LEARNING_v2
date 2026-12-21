# Phase 5 context: the performance dataset

Plan: [../planning/phase5/phase5_plan.md](../planning/phase5/phase5_plan.md).
Rules: [../planning/phase1/rules.md](../planning/phase1/rules.md).
Results: [`results/phase5/`](../../results/phase5/).
Status: closed on 2026-12-21. The work was done on the branch
`phase5-performance` (cut from `main` at `a23b87a`) and merged into `main`.
The trial, the training runs and the test runs were run by the owner (§3,
§4).

## 1. Timeline

| Date | What |
|---|---|
| 2026-12-07 | Phase 5 plan drafted and decided: rule 8, 30 runs on every training and test problem; the power check (rule 17) decided with the owner after the training runs; the raw runs kept on this computer, outside git, with the owner's backup; a trial first, whose report the owner checks |
| 2026-12-07 | The owner asked to run the trial, the training and the test runs themself, with a report giving each problem, its features and then its results, and with every job able to carry on after any stop. The code written and tested for that (§2, §3); nothing run in `results/phase5/` |
| 2026-12-07 | The owner started the trial at 18:32; it stopped at 18:39 with 1,036 of its 5,520 runs written (no Ctrl+C message, so its window was most likely closed). The same command carries on from there |
| 2026-12-07 | At the owner's request, the trial report shows every algorithm's f in every run, and no features; the training report and the score table stay as they are until the owner has looked at it. A hard-kill check found that a job killed from outside left its worker processes behind; fixed, and checked (§2, §3). 157 tests pass |
| 2026-12-08 | The trial had ended on 2026-12-07 at 19:44 with all 5,520 runs, every one checked; its report was still the one built at 18:52 from the first 1,036 runs, so it showed runs 0 and 1 only. Rebuilt. At the owner's request, the trial report names the best algorithm below each problem, and the next one (§2). The trial's speed gives 24.8 days of training with 15 workers and 31.5 with 23, but the same runs went 2 to 2.6 times faster in short tests than late in the trial. A 30-minute test found why: Windows moves the runs to the slow cores as background work; asking it not to brings back the full speed (§3) |
| 2026-12-08 | At the owner's go-ahead, the runner asks Windows to run every process at full speed even when its window is not in front (§2). The trial's run 0, run again with it, came out identical to the trial apart from the time, and its speed puts the training at about 14.5 days on 15 workers (§3). 159 tests pass |
| 2026-12-08 | At the owner's request, the training runs are split over four computers, by problem, with the problems, the runs (30) and the seeds as planned: part K is every fourth training problem, run with `train --part K`; part 1 holds the trial's problems. A `check` command shows that a computer gives the trial's results exactly, and how long a part takes there; every job now uses all logical processors but one (23 gave about 6% more runs per hour than 15) and warns if its runs slow down. The report puts the four parts' files together (§2, §3, §4). On this computer the check found all 184 runs identical and a part about 3.2 days long. 166 tests pass |
| 2026-12-12 to 2026-12-18 | The training runs, by the owner, on four computers other than this one (§3): all 3,974,400 runs present once, none failed, and the trial's 5,520 runs found identical in part 1's. Next: the power check (rule 17) |
| 2026-12-18 | The power check (rule 17), its method approved by the owner (the 45 pairs among the 10 best candidates stand in for the two methods; the median pair's power decides): median power 0.009 with 5 MA-BBOB test problems per family and dimension, below 80%, so all 10 are run, 720 problems with the 72 BBOB ones (§3; `rules.md`, dated entry). 171 tests pass |
| 2026-12-18 | The owner weighed 15 test problems per family against 10 and kept 10. With the same 0.25 in every family, 15 would raise the weakest pair's power from about 0.91 to 0.98, but it would need 360 new test problems with new seeds and features, a change to rules 6 and 17, and about 45% more test runs, and it does nothing for the spread between families |
| 2026-12-18 | At the owner's request, the test runs are split over the four computers like the training runs: `test --part K` runs every fourth problem of each test file (180 MA-BBOB and 18 BBOB problems with 10 per family), each set into a run file of its own, and logs the power check's setting and the part's problem counts; the report puts the parts together and still shows counts and failures only (§2, §4). The rebuilt training report came out byte for byte the same |
| 2026-12-18 to 2026-12-20 | The test runs, by the owner, each part on the computer that ran the same training part (§3) |
| 2026-12-21 | The combined test report: all 2,185,920 test runs present once (1,987,200 MA-BBOB and 198,720 BBOB), none failed; counts and failures only, no test result opened. The four logs show no slowdown and no stopped worker. 173 tests pass; every item of the plan's "Done when" holds (§5) |
| 2026-12-21 | At the owner's request, the training results in the trial report's form: `training_results.txt`, written by `phase5_report.py train` next to the other training reports (§2). It opens with the results at a glance and then gives each problem with every algorithm's f; no features. The trial report and the three training files it rebuilds came out byte for byte the same. 177 tests pass |
| 2026-12-21 | Phase 5 closed: committed, merged into `main` and pushed, with the owner's approval (§5) |

## 2. Code written, 2026-12-07

| File | What it does |
|---|---|
| `scripts/phase5_runs.py` | `trial`, `check`, `train --part K` and `test --part K`. The test runs are split the same way (the owner's request of 2026-12-18): part K is every fourth problem of each test file, written to `runs_test_partK.csv` (MA-BBOB, the problems the power check sets) and `runs_test_bbob_partK.csv`, its log giving the power check's setting and the part's problem counts. The training runs are split into four parts, one per computer (the owner's request of 2026-12-08): part K is every fourth training problem, 360 problems with 120 in each dimension and 5 of each family's 20, all candidates and 30 runs each, in `runs_train_partK.csv`; part 1 holds the trial's 6 problems. `check` runs run 0 of every candidate on trial problems 252 and 1212 in a temporary folder, says whether all 184 runs equal the trial's in every value but the time, and how long a part would take on that computer. `check`, `train` and `test` use all logical processors but one unless `--workers` says otherwise; every job logs the computer, its processor, memory, power plan and package versions (advising High performance if the plan is Balanced or Power saver), and each progress line says how long the runs take against the session's first runs of the same candidate and dimension, with a warning from 1.3 times as long. Each run is written to its file as soon as it ends, and the file is forced onto the disk every minute. A restart removes a half-written last line and any zero bytes a power cut left, checks every row already written (problem, candidate, run, seed, budget, no run twice) and runs only the rest. Runs go in rounds (run 0 of everything, then run 1, ...), d = 20 first within a round. A run that kills its worker process is run again alone, and recorded as a failure (rule 12) if it kills that one too; three such runs in a row stop the job. The first run of every job goes alone, so a broken set-up records nothing. The job keeps the computer awake, turns off the console's QuickEdit mode (a click in the window would pause it), asks Windows to run every process, the main one and each worker, at full speed even when its window is not in front (the owner's go-ahead of 2026-12-08; without it Windows 11 moves background runs to the slow cores, §3), renews its worker processes every 50,000 runs, and logs its progress to the screen and a `.log` file. Each worker quits as soon as the main process is gone, so a job killed from outside leaves no workers behind |
| `scripts/phase5_report.py` | `trial`: the trial's report: each problem (makeup, formula, optimum, seeds), then every algorithm's f, the best value each run found, in each of its runs, with its median f, failures and seconds per run, algorithms in order of their median f, a tie going to the lower mean f, a failed run counting as the worst f on the problem (rule 12); no features (the owner's request of 2026-12-07). Below each problem, the best algorithm, those level on both sharing the place, and the next one (the owner's request of 2026-12-08). Then the checks and the speed with 15 and 23 workers, with the training time worked out from it. `train`: reads the four parts' run files found in `results/phase5/` together, flags a run found in another part's file, and writes `integrity_train.txt` (with each part's count), `performance_train.csv`, `training_report.txt`, which gives each training problem, its 32 kept features and then every candidate's results on it, ranked, problem after problem, and `training_results.txt` (the owner's request of 2026-12-21), the results in the trial report's form: first the results at a glance (how often the optimum was reached, how often the best place is shared, which algorithms are best on how many problems, every algorithm's average place, the best average place in each family and dimension), then each problem with every algorithm's median, best and worst f, runs at f_opt, failures and seconds per run, by the trial report's order and best rule, no features; `train --part K` does the same for one part, in files ending in `_partK`, on the computer that runs it. It can be run during the training runs to see the results so far. `test`: the four parts' test run files together, counts and failures only with each part's count, and the score tables `performance_test.csv` and `performance_test_bbob.csv`, unopened until Phase 10; `test --part K` writes only `integrity_test_partK.txt`, on the computer that runs the part |
| `scripts/phase4_problem_report.py` | split into `describe(row)`, which Phase 5's report reuses, and the rest; its own reports come out unchanged, byte for byte |
| `scripts/phase5_power_check.py` | rule 17, written 2026-12-18 once the owner had approved its method: from `performance_train.csv`, the power of rule 14's test with 5 and with 10 MA-BBOB test problems per family and dimension, the 45 pairs among the 10 best candidates standing in for the two methods (their spread between families and between problems kept, the family parts shifted to a median of 0.25, 2,000 simulated test sets per pair, seed 17). Writes `power_check.txt`, with the same power for a difference equal in every family as context, and `power_check.json`, whose `per_family` the test runs read |
| `tests/test_phase5.py` | 35 tests. Four of 2026-12-21 cover `training_results.txt`: shared places for algorithms level in median and mean f; every algorithm's median, best and worst f as the run file holds them; the summary's counts; and the trial report, rebuilt from its run file, byte for byte as committed. Two of 2026-12-18 cover the split test runs: the four test parts together are every test problem once, each balanced by dimension; the test report, of one part and of all four, shows counts and failures only and writes the score tables only with the four parts together. `train` and `test` refuse to start without a part. Five more, of 2026-12-18, check the power check on made-up differences (no noise: always found; much noise: seldom; 10 problems finding more than 5; a spread between families that more problems cannot overcome) and run it on a copy of the real table. Of the others, two were added with the trial report's new layout (every run's f printed as the run file holds it, no features, "-" for runs not done; the best algorithm below each problem, checked with a tie and with failed runs), one with the full-speed request (Windows reports it in force in every worker of the runner, and not in a worker left to it) and seven with the four parts (the parts together are the 1,440 problems once, each balanced, the trial's problems in part 1; `train` refusing to start without a part; the slowdown measure and its warning; the check finding any changed value but not a changed time; part files read together, a run in another part's file flagged; one part's report end to end): the order of the jobs and the training layout's 3,974,400 runs; the row checks (seed, budget, a run twice); the trial's problems; repairing a half-written line and zero bytes; every run once with its seed and budget; a finished job running nothing more; resuming after a cut line and zero bytes with the same results; a run written twice stopping the resume; a run that kills its worker recorded as a failure; the test runs refusing to start without the power check; the scores of rules 11 and 12 against `aad.scoring`; the report's order (problem, features, results); the integrity counts; the ranks |
| `.gitignore` | `results/phase5/runs_*.csv` and `results/phase5/*.log` stay out of git |

## 3. Checks, 2026-12-07

All in a scratch folder, never in `results/phase5/`:

- The 35 tests pass, and so does the whole suite (177 tests, 2026-12-21).
- A hard kill: a job of 80 runs was killed with no warning, like a power cut
  for the program, once 21 of its runs were written; the file still ended on
  a full line. The same command then wrote the other 59. Every run was in the
  file once, and identical, apart from its time, to the same job run without
  a stop.
- The first hard kills left the killed job's 3 worker processes behind, idle
  but holding about 180 MB of memory each (6 found and stopped at 18:52).
  Since the fix, none is left 3 seconds after a kill.
- The reports end to end on a few real-budget runs: two faults were found
  and fixed. An empty value did not keep its column's width, and the longest
  candidate name is 37 characters, not 33.

Speed, 2026-12-08 (scratch runs; no other job of the project ran during the
trial):

- One run alone costs what Phase 3 measured: an MA-BBOB evaluation takes 15
  to 21 µs more than plain BBOB at d = 5, 30 to 49 µs at d = 10 and 47 to
  72 µs at d = 20 (Phase 3 used 21, 36 and 72 µs).
- The same 46 runs (d = 20, problem 1,212, every second candidate) took 9.8 s
  each on average in the trial's run 1 on 15 workers, 21 s in its runs 3 and
  4, and 32.6 s in runs 5 to 9 on 23 workers. In short tests they took 9.2 to
  9.6 s on 15 workers and 12.6 to 12.8 s on 23, with numpy's own threads or
  one thread per worker alike; one 15-worker test took 18.4 s and its repeat
  9.6 s. So late in the trial the computer ran 2 to 2.6 times slower than in
  the short tests.
- The cause: Windows 11 treats the runs as background work and moves them to
  the processor's 8 slow cores. In a 30-minute test on 15 workers the runs
  kept their speed for 23 minutes and then, 8 seconds after the owner's last
  keyboard or mouse input, took 2.1 times as long, with the fast cores' clock
  falling and the slow cores' rising; the CPU thermal zone stayed near 75,
  Windows reported no throttling for heat, and no other program was busy.
  With every process asking Windows not to slow it down
  (`SetProcessInformation`, power throttling of execution speed off), the
  same 46 runs took 8.4 and 9.1 s each, against 19.5 and 18.8 s without, on
  the same idle computer.
- With the request in the runner (§2), the trial's run 0 (all 92 candidates
  on the 6 problems, 552 runs) ran again on 15 workers in 183 s and came out
  identical to the trial apart from the time. Its times per run, 1.19, 3.29
  and 9.70 s at d = 5, 10 and 20, put the training at about 5,200 hours of
  runs: about 14.5 days on 15 workers, against about 31 at the slower speed.
  23 workers gave about 5% more runs per hour in the short tests, and fewer
  than 15 in the trial.
- Workers, with the full-speed request: the trial's run 1 (552 runs) took
  172 and 182 s on 23 workers (11,534 and 10,908 runs per hour) and 187 s on
  15 (10,612): 23 give about 6% more, so every job now uses all logical
  processors but one. A part, a quarter of the training, comes to about 3.2
  to 3.5 days on 23 workers on this computer.
- The `check` command on this computer (PC032, i7-13700, 15.7 GB, High
  performance): all 184 runs identical to the trial's, in 74 s on 23
  workers; a part estimated at 3.2 days.

The training runs, 2026-12-12 to 2026-12-18, from the four parts' logs and
the combined report:

| Part | Computer (as logged) | Ran | Hours of running |
|---|---|---|---|
| 1 | DESKTOP-83MS62K | 2026-12-12 15:50 to 2026-12-16 01:49, stopped once (below) | 80.3 |
| 2 | DESKTOP-9VD6OI0 | 2026-12-12 15:56 to 2026-12-16 01:06, stopped once (below) | 79.6 |
| 3 | Administrator | 2026-12-14 19:15 to 2026-12-18 02:42 | 79.5 |
| 4 | Administrator | 2026-12-14 16:22 to 2026-12-17 23:07 | 78.7 |

- All four parts ran on computers other than this one, each an i7-13700
  with 24 logical processors and 15.7 GB, on High performance, with 23
  workers and the same Python 3.11.9, numpy 2.4.6, ioh 0.3.22, mealpy 3.0.2
  and cma 4.6.0. Parts 3 and 4 both log the name "Administrator"; their
  hours overlap at full speed, so they were two computers of that name.
- Parts 1 and 2 stopped at the same minute, 2026-12-14 09:02, most likely a
  power cut or a restart, and were carried on at 10:41 and 10:38 by the same
  command.
- No slowdown warning: in every 5-minute line the runs took at most 1.02
  times as long as at their session's start (median 1.00 or 1.01 per part).
- The combined report (`phase5_report.py train`, 2026-12-18): 3,974,400 runs
  present once, 993,600 in each part's file, none failed (rule 12), and the
  trial's 5,520 runs identical in part 1's, which ran on another computer
  than the trial.

The power check (rule 17), 2026-12-18 (`results/phase5/power_check.txt`):

- The 10 candidates with the best mean score over the training problems:
  CMAES, SHADE-p50, JADE-p50, L_SHADE-p50, DE-p50, JADE-p20, L_SHADE-p20,
  SHADE-p20, SHADE-p100 and L_SHADE-p100; their 45 pairs stand in for the
  two methods.
- Median power over the pairs: 0.009 with 5 MA-BBOB test problems per family
  and dimension and 0.001 with 10, so all 10 are run (720 problems, with the
  72 BBOB ones: 2,185,920 runs).
- The power is so low because two fixed candidates differ much more from
  one family to another than the 0.25 looked for: the spread between
  families is 0.5 or more for 38 of the 45 pairs. More test problems cannot
  remove that, and where the family differences lean the other way less
  noise only holds the test there, so some pairs do slightly worse with 10.
- As context, with the same 0.25 in every family: median power 0.834 with 5
  (27 of the 45 pairs at 80% or more, the lowest 0.630) and 0.984 with 10
  (all 45, the lowest 0.901). Either way the answer is 10. Rule 14's test may
  miss a difference that varies between families as much as two fixed
  candidates do, whatever the test size; the write-up reports this.

The test runs, 2026-12-18 to 2026-12-20, from the four parts' logs and the
combined test report; no test result was opened:

| Part | Computer (as logged) | Ran | Hours of running |
|---|---|---|---|
| 1 | DESKTOP-83MS62K | 2026-12-18 17:19 to 2026-12-20 11:26, stopped by Ctrl+C after 7 minutes and carried on 10 minutes later | 42.0 |
| 2 | DESKTOP-9VD6OI0 | 2026-12-18 17:39 to 2026-12-20 11:08 | 41.5 |
| 3 | Administrator | 2026-12-18 17:48 to 2026-12-20 11:29 | 41.7 |
| 4 | Administrator | 2026-12-18 17:51 to 2026-12-20 11:06 | 41.2 |

- Each part ran on the computer that ran the same training part, once its
  two scripts and `power_check.json` were brought up to date. On part 2's
  computer a SHA-256 fingerprint of the `aad` code, the two scripts, the
  three problem files and `power_check.json` matched this computer's.
- Each log gives the power check's setting (10 per family) and the part's
  180 MA-BBOB and 18 BBOB test problems; the MA-BBOB runs took about 39.5
  hours of each part and the BBOB runs about 2.
- No slowdown warning: the runs took at most 1.03 times as long as at their
  session's start, and no worker process stopped.
- The combined test report (`phase5_report.py test`, 2026-12-21): 1,987,200
  MA-BBOB and 198,720 BBOB test runs present once, 496,800 and 49,680 in
  each part's files, none failed (rule 12). The score tables
  `performance_test.csv` and `performance_test_bbob.csv` are written and
  stay unopened until Phase 10.

## 4. How to run Phase 5

Open PowerShell in the project folder:

    cd D:\META_LEARNING_v2\Meta_Learning-20260807T110346Z-1-001\Meta_Learning

Before the long runs: keep the computer plugged in, pause Windows Update
(Settings, Windows Update, Pause updates) for the weeks the runs take, and
leave the window open. The job keeps the computer from going to sleep by
itself. To stop a job, press Ctrl+C; to go on, run the same command again.
After a power cut or a closed window, also run the same command again.

1. The trial, about an hour (done on 2026-12-07):

       .venv\Scripts\python.exe scripts\phase5_runs.py trial
       .venv\Scripts\python.exe scripts\phase5_report.py trial

   Then read `results/phase5/trial_report.txt`. Its speed section was
   measured before the runner asked Windows for full speed, so its training
   times are too long; with the request, 15 workers take about 14.5 days (§3).

2. The training runs, on four computers (the owner's decision of
   2026-12-08): part 1 on this computer, which ran the trial and holds its
   problems, and parts 2, 3 and 4 on three others. On a computer like this
   one a part takes about 3.5 days.

   a. On each of the other three computers, once: copy the whole project
      folder (1.2 GB, about 40,000 files; `.venv-pflacco` and `practice` may
      be left out) to the same place,
      `D:\META_LEARNING_v2\Meta_Learning-20260807T110346Z-1-001\Meta_Learning`
      (its `.venv`, `python-3.11.9`, `aad`, `scripts` and `results` folders
      are the ones that matter). If that computer has no D: drive, put the
      folder at a short path, such as `C:\ML\Meta_Learning` (at most about
      120 characters, as the longest file inside adds 138), open
      `.venv\pyvenv.cfg` in Notepad and replace every
      `D:\META_LEARNING_v2\Meta_Learning-20260807T110346Z-1-001\Meta_Learning`
      with the new path (Ctrl+H, Replace All). Checked on 2026-12-12: a copy
      at another path, so changed, used its own Python and packages and gave
      the trial's results exactly; without the change Python stops with "No
      Python at ...". Then, as on this computer: plugged in, Windows Update
      paused, and the power plan set to High performance (Control Panel,
      Power Options). To open PowerShell in the folder, type `powershell` in
      File Explorer's address bar there and press Enter. Locking the screen
      is fine; signing out or restarting stops the job, and the same command
      carries on.

   b. On every computer, before its part, check that it gives the trial's
      results exactly (about 2 minutes):

          .venv\Scripts\python.exe scripts\phase5_runs.py check

      It must say "all 184 runs are identical to the trial's on this
      computer"; it also says how long a part would take there. If it
      reports differences, do not run a part on that computer.

   c. Start the part, one per computer:

          .venv\Scripts\python.exe scripts\phase5_runs.py train --part 1

      with `--part 2`, `--part 3` and `--part 4` on the others. It uses all
      the computer's logical processors but one, at full speed, writes
      `results/phase5/runs_train_part1.csv` (and so on), and logs its
      progress every 5 minutes, with a warning if the runs slow down. To see
      a part's results so far on its computer, in a second PowerShell window:

          .venv\Scripts\python.exe scripts\phase5_report.py train --part 1

3. When the four parts end: on each computer, run its part's report once
   more and check that `results/phase5/integrity_train_partK.txt` says
   "complete, and every run checks out". Copy `runs_train_part2.csv`,
   `runs_train_part3.csv` and `runs_train_part4.csv` into `results/phase5/`
   on this computer, and all four to your backup place. Then, on this
   computer:

       .venv\Scripts\python.exe scripts\phase5_report.py train

   and check that `integrity_train.txt` says "complete, and every run checks
   out", with the trial's runs identical. Then the power check is decided
   together.

4. The test runs, after the power check (which writes
   `results/phase5/power_check.json`; on 2026-12-18 it set 10 MA-BBOB test
   problems per family and dimension: 720 problems with the 72 BBOB ones,
   2,185,920 runs). They are split over the four computers in the same way
   (the owner's decision of 2026-12-18): part K is every fourth problem of
   each test file, 180 MA-BBOB and 18 BBOB problems, about 2 days.

   a. Bring each of the four computers up to date: copy
      `scripts\phase5_runs.py`, `scripts\phase5_report.py` and
      `results\phase5\power_check.json` from this computer into the same
      places in its project folder, replacing the old ones.
   b. On each, run `check` again: it must say "all 184 runs are identical
      to the trial's on this computer".
   c. Start its part, one per computer:

          .venv\Scripts\python.exe scripts\phase5_runs.py test --part 1

      with `--part 2`, `--part 3` and `--part 4` on the others. It runs the
      part's MA-BBOB test problems into `runs_test_partK.csv`, then its BBOB
      ones into `runs_test_bbob_partK.csv`, and logs to
      `runs_test_partK.log`. Nothing on the screen or in the log shows a
      result; do not open the two run files.
   d. When a part ends, on its computer:

          .venv\Scripts\python.exe scripts\phase5_report.py test --part 1

      `integrity_test_partK.txt` must say "complete, and every run checks
      out" for both test sets. Copy the two run files and the log into
      `results\phase5\` on this computer.
   e. With all four parts here, on this computer:

          .venv\Scripts\python.exe scripts\phase5_report.py test

      `integrity_test.txt` must say "complete, and every run checks out" for
      both sets. It also writes the score tables, `performance_test.csv` and
      `performance_test_bbob.csv`, which stay unopened until Phase 10. Copy
      the eight run files to your backup place.

## 5. Closing, 2026-12-21

With the owner's approval the work was committed on the branch, merged into
`main` and pushed, which closed Phase 5. Every item under the plan's "Done
when" holds:

- Rule 8 was in `rules.md` before any Phase 5 run (2026-12-07), and rule 17
  before any test run (2026-12-18).
- The owner saw the trial's report before the training runs.
- Every candidate × training problem × run is present exactly once, at its
  exact budget and with the seed of rule 9: 3,974,400 runs, none failed.
- The same holds for the 720 MA-BBOB and 72 BBOB test problems the power
  check set: 2,185,920 runs, none failed. Their results have only been
  counted.
- The score tables are written: `performance_train.csv`, and the sealed
  `performance_test.csv` and `performance_test_bbob.csv`; and the training
  results can be read problem by problem in `training_results.txt`.
- The raw runs are on this computer, outside git, and the owner keeps the
  backup copy (decision 3).
- 177 tests pass.

For the write-up: the runs were split over four computers of one model, by
problem, each computer first shown to give the trial's results exactly; the
time per run therefore comes from four computers. And, from rule 17's dated
entry, rule 14's test may miss a difference that varies between families as
much as two fixed candidates do.

Still open: the treatment of a missing feature (problem 163's level-set
features), before Phase 7 trains anything; the SBS's own runs at the full
budget (rule 4), in Phase 6; and, optional, f values next to the scores in
`performance_train.csv` (the other report choice of 2026-12-07; the training
results in the trial report's form are in `training_results.txt`).
