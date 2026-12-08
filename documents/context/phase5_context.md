# Phase 5 context: the performance dataset

Plan: [../planning/phase5/phase5_plan.md](../planning/phase5/phase5_plan.md).
Rules: [../planning/phase1/rules.md](../planning/phase1/rules.md).
Results: [`results/phase5/`](../../results/phase5/).
Status: the code is written and tested on the branch `phase5-performance`
(cut from `main` at `a23b87a`), not yet committed. The trial, the training
runs and the test runs are the owner's to run (§4).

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

## 2. Code written, 2026-12-07

| File | What it does |
|---|---|
| `scripts/phase5_runs.py` | `trial`, `check`, `train --part K` and `test`. The training runs are split into four parts, one per computer (the owner's request of 2026-12-08): part K is every fourth training problem, 360 problems with 120 in each dimension and 5 of each family's 20, all candidates and 30 runs each, in `runs_train_partK.csv`; part 1 holds the trial's 6 problems. `check` runs run 0 of every candidate on trial problems 252 and 1212 in a temporary folder, says whether all 184 runs equal the trial's in every value but the time, and how long a part would take on that computer. `check`, `train` and `test` use all logical processors but one unless `--workers` says otherwise; every job logs the computer, its processor, memory, power plan and package versions (advising High performance if the plan is Balanced or Power saver), and each progress line says how long the runs take against the session's first runs of the same candidate and dimension, with a warning from 1.3 times as long. Each run is written to its file as soon as it ends, and the file is forced onto the disk every minute. A restart removes a half-written last line and any zero bytes a power cut left, checks every row already written (problem, candidate, run, seed, budget, no run twice) and runs only the rest. Runs go in rounds (run 0 of everything, then run 1, ...), d = 20 first within a round. A run that kills its worker process is run again alone, and recorded as a failure (rule 12) if it kills that one too; three such runs in a row stop the job. The first run of every job goes alone, so a broken set-up records nothing. The job keeps the computer awake, turns off the console's QuickEdit mode (a click in the window would pause it), asks Windows to run every process, the main one and each worker, at full speed even when its window is not in front (the owner's go-ahead of 2026-12-08; without it Windows 11 moves background runs to the slow cores, §3), renews its worker processes every 50,000 runs, and logs its progress to the screen and a `.log` file. Each worker quits as soon as the main process is gone, so a job killed from outside leaves no workers behind |
| `scripts/phase5_report.py` | `trial`: the trial's report: each problem (makeup, formula, optimum, seeds), then every algorithm's f, the best value each run found, in each of its runs, with its median f, failures and seconds per run, algorithms in order of their median f, a tie going to the lower mean f, a failed run counting as the worst f on the problem (rule 12); no features (the owner's request of 2026-12-07). Below each problem, the best algorithm, those level on both sharing the place, and the next one (the owner's request of 2026-12-08). Then the checks and the speed with 15 and 23 workers, with the training time worked out from it. `train`: reads the four parts' run files found in `results/phase5/` together, flags a run found in another part's file, and writes `integrity_train.txt` (with each part's count), `performance_train.csv` and `training_report.txt`, which gives each training problem, its 32 kept features and then every candidate's results on it, ranked, problem after problem; `train --part K` does the same for one part, in files ending in `_partK`, on the computer that runs it. It can be run during the training runs to see the results so far. `test`: counts and failures only, and the score tables |
| `scripts/phase4_problem_report.py` | split into `describe(row)`, which Phase 5's report reuses, and the rest; its own reports come out unchanged, byte for byte |
| `tests/test_phase5.py` | 24 tests, two of them added with the trial report's new layout (every run's f printed as the run file holds it, no features, "-" for runs not done; the best algorithm below each problem, checked with a tie and with failed runs), one with the full-speed request (Windows reports it in force in every worker of the runner, and not in a worker left to it) and seven with the four parts (the parts together are the 1,440 problems once, each balanced, the trial's problems in part 1; `train` refusing to start without a part; the slowdown measure and its warning; the check finding any changed value but not a changed time; part files read together, a run in another part's file flagged; one part's report end to end): the order of the jobs and the training layout's 3,974,400 runs; the row checks (seed, budget, a run twice); the trial's problems; repairing a half-written line and zero bytes; every run once with its seed and budget; a finished job running nothing more; resuming after a cut line and zero bytes with the same results; a run written twice stopping the resume; a run that kills its worker recorded as a failure; the test runs refusing to start without the power check; the scores of rules 11 and 12 against `aad.scoring`; the report's order (problem, features, results); the integrity counts; the ranks |
| `.gitignore` | `results/phase5/runs_*.csv` and `results/phase5/*.log` stay out of git |

## 3. Checks, 2026-12-07

All in a scratch folder, never in `results/phase5/`:

- The 24 tests pass, and so does the whole suite (166 tests, 2026-12-08).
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
      folder to the same place,
      `D:\META_LEARNING_v2\Meta_Learning-20260807T110346Z-1-001\Meta_Learning`
      (its `.venv`, `python-3.11.9`, `aad`, `scripts` and `results` folders
      are the ones that matter). If that computer has no D: drive, put the
      folder anywhere and change the first line of `.venv\pyvenv.cfg` to
      `home = <the new folder>\python-3.11.9`. Then, as on this computer:
      plugged in, Windows Update paused, and the power plan set to High
      performance (Control Panel, Power Options).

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

4. After the power check (which writes `results/phase5/power_check.json`),
   on this computer:

       .venv\Scripts\python.exe scripts\phase5_runs.py test
       .venv\Scripts\python.exe scripts\phase5_report.py test

   and copy `runs_test.csv` and `runs_test_bbob.csv` to your backup place.
