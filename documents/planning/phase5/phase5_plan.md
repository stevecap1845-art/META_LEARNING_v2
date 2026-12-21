# Phase 5 plan: the performance dataset

Drafted 2026-12-07 and decided the same day. Phase 5 runs every candidate on
every problem: first a trial whose results you check, then the 1,440
training problems, then, once you have decided the power check (rule 17),
the test problems straight away. The test results are stored and stay
unopened until Phase 10. As you asked on 2026-12-07, I write and test the
code, and you run the trial, the training and the test runs yourself.

## Goal

At the end of Phase 5:

- all 92 candidates run on all 1,440 training problems, 30 runs each, at the
  budget B − S = 1,950 × d (rule 4); every run recorded with its seed, its
  result and its 20 checkpoints, failures included;
- the power check decided with you and applied: whether 5 or 10 MA-BBOB
  test problems per family and dimension are run;
- the same runs on those test problems and on the 72 BBOB test problems,
  stored and unopened;
- integrity checks passed on both sets;
- tables of each candidate's score on each problem (rule 11, failed runs as
  rule 12 says): the training table for Phases 6 to 9, the test tables for
  Phase 10.

## Decisions, 2026-12-07

| # | Decision | Answer | Where |
|---|---|---|---|
| 1 | Rule 8: runs per candidate and problem | 30 on each training problem and 30 on each test problem; the SBS's own full-budget runs (rule 4) get the same numbers | `rules.md`, dated entry |
| 2 | Rule 17: how the power check works | Asked after the training runs, before any test run, as `rules.md`'s dated entry of 2026-12-07 already says. The runs therefore stop after the training set, and the test runs start once you have decided | `rules.md`, existing entry |
| 3 | Where the raw runs are kept | On this computer, outside git, and you copy them to a second place, such as an external drive or a cloud folder, after each stage. Git holds the score tables, which every later phase works from | this plan; a `.gitignore` rule and `results/README.md` with the code |
| | Your addition: a trial first | Before the training runs, a trial whose results you check. It also measures how fast the runs go with 15 workers and with 23 | this plan |
| | Your addition of 2026-12-08: four computers | The training runs are split over four computers, by problem: part K is every fourth training problem (positions K − 1, K + 3, ...), 360 problems with 120 in each dimension and 5 of each family's 20, each with all 92 candidates and 30 runs, so the problems, the candidates, the runs and the seeds stay as planned. Part 1 holds the trial's 6 problems and runs on the computer that ran the trial. Each computer first checks that it gives the trial's results exactly, and uses all its logical processors but one at full speed. The four run files are put together on one computer for the report | this plan; `scripts/phase5_runs.py` |
| | Your addition of 2026-12-18: the test runs on four computers too | Split by problem like the training runs: part K is every fourth problem of each test file, 180 MA-BBOB and 18 BBOB problems with 10 per family. Each computer first passes the check again. The test report puts the parts together and still shows counts and failures only | this plan; `scripts/phase5_runs.py` |

What Phase 3 measured, for decision 1: the standard deviation of one
candidate's run scores on one problem has a median of 0.33, 0.21 and 0.16 in
d = 5, 10 and 20 (90th percentile 1.21, 0.70 and 0.54). A candidate's score
on a problem is the mean of its runs (rule 11), so its uncertainty (one
standard error) is that spread divided by √runs:

| Runs | d = 5 | d = 10 | d = 20 |
|---|---|---|---|
| 10 | 0.10 | 0.07 | 0.05 |
| 30 | 0.06 | 0.04 | 0.03 |

With 30 runs a typical score is uncertain by 0.03 to 0.06, against 0.25 for
the smallest difference the study cares about (rule 14). For the noisiest
tenth of candidates and problems the figures are about 3.5 times larger.

## Time

From the Phase 3 speeds (plain BBOB with 15 workers busy, plus the extra
time of an MA-BBOB evaluation measured on 2026-12-04):

| Runs | CPU hours | Days with 15 workers | Days with 23 workers |
|---|---|---|---|
| Training: 1,440 problems × 30 runs | 3,855 | 10.7 | about 8.2 to 9.3 |
| Test: 5 per family, plus the BBOB set, × 30 runs | 1,088 | 3.0 | about 2.3 to 2.6 |
| Test: 10 per family, plus the BBOB set, × 30 runs | 2,052 | 5.7 | about 4.4 to 5.0 |
| All, with 5 test problems per family | 4,943 | 13.7 | about 10.5 to 11.9 |
| All, with 10 test problems per family | 5,907 | 16.4 | about 12.6 to 14.3 |

The processor (Intel i7-13700) has 16 cores, 8 fast ones that can each run
two jobs at once and 8 slower ones: 24 threads in all. 23 workers leave one
thread for the computer itself. More workers do not speed the runs up in
proportion, because two jobs on one fast core share it; the figures for 23
workers assume 15 to 30% more runs per hour, and the trial measures the real
gain. The computer has 15.7 GB of memory, enough for 23 workers, and 997 GB
free on D:, against about 3 GB of raw runs.

With the runs started around 2026-12-09, the training set would be done
around 2026-12-17 to 2026-12-20 and the test set around 2026-12-20 to
2026-12-27, depending on the workers and the power check. That leaves about
nine to ten weeks of the three months for Phases 6 to 10 and the write-up.

Measured on 2026-12-08, after the trial: the training set takes about 5,200
hours of runs, so about 14.5 days on 15 workers, with the runner asking
Windows to keep its processes at full speed (`documents/context/phase5_context.md`, §3).
Started on 2026-12-09, it would end around 2026-12-23. Split over four
computers like this one, each using 23 workers (your request of 2026-12-08),
it takes about 3.5 days.

## Where Phase 5 starts

- The problem files of Phase 4: `problems_train.csv`, `problems_test.csv`
  (720 problems, 10 per family and dimension) and `problems_test_bbob.csv`.
  `aad.problem_generator.rebuild` gives each problem from its row.
- `run_candidate` (Phase 2) runs a candidate with an exact budget and seed;
  the Phase 3 pilot's runner wrote each run at once and resumed after a
  restart, and Phase 5's follows it.
- Run seeds (rule 9): 1,000,000 + 1,000 × p + r, for problem index p and run
  r. The indices come from Phase 4: training 72 to 1,511, MA-BBOB test 2,000
  to 2,719, BBOB test 3,000 to 3,071.

## Design

New code:

| File | What it does | Rule |
|---|---|---|
| `scripts/phase5_runs.py` | run with `trial`, `train` or `test`: every candidate × problem × run on the chosen number of workers, each run written at once, a restart carrying on where the last one stopped; `test` needs the power check's result and runs only the test problems it sets | 4, 8, 9, 12 |
| `scripts/phase5_report.py` | run with `trial`, `train` or `test`: the trial's report; the integrity checks; the score tables; and, at your request, a report that gives each training problem, its features, then the results of every candidate on it, problem after problem. For the test set, counts and failures only | 9, 11, 12 |
| `scripts/phase5_power_check.py` | rule 17, written once you have decided how it works, after the training runs | 17 |

Stopping and resuming, at your request. Every run is written to its file as
soon as it ends, and the file is forced onto the disk every minute. After a
stop of any kind (Ctrl+C, a closed window, a power cut), the same command
carries on: it removes a half-written last line and any zero bytes a power
cut left at the end of the file, checks every row already written (its
problem, candidate, run, seed and budget, and that no run is there twice),
and runs only the rest. Runs go in rounds, run 0 of every candidate on every
problem, then run 1, and so on, so a stopped job leaves whole rounds behind.
A run that makes its worker process die is run again alone, and if it kills
that worker too it is recorded as a failure (rule 12); if three runs in a
row do that, the job stops and asks for a look at the set-up. The job keeps
the computer from going to sleep and turns off the console's QuickEdit mode,
in which a click in the window would pause it. Every process asks Windows to
run it at full speed even when its window is not in front (added 2026-12-08:
without it, Windows 11 put the trial's runs on the slow cores and they took
twice as long). Fresh worker processes take
over every 50,000 runs, against slow memory growth.

Each run's row, as in the Phase 3 pilot: set, problem index, dimension,
family, fold, candidate, run, seed, budget, evaluations, best f, f − f_opt,
seconds, restarts, points outside the box, failure, and the best f − f_opt
after every 5% of the budget.

The trial: all 92 candidates on 6 training problems, families F10 (rotated
ellipsoid) and F21 (Gallagher 101 peaks), replicate 0, in each dimension
(problems 252, 472, 732, 952, 1,212 and 1,432), runs 0 to 9, written to its
own file. Runs 0 to 4 go on 15 workers and runs 5 to 9 on 23, so the speed
of both is measured on the same problems. About 20 to 45 minutes. Its report shows you each problem and then, per
candidate, the best f it found in every run (your choice of 2026-12-07, with
no features), its failures and its time per run, and below each problem the
best algorithm and the next one (your request of 2026-12-08); then whether every run used
exactly its budget, and the runs per hour with 15 and with 23 workers, with
the training time recomputed from them. The trial uses the
real seeds, so the training runs later repeat the same 5,520 runs, and the
integrity check confirms they come out identical.

The integrity checks: every candidate × problem × run is present exactly
once; every run used exactly its budget, unless it failed; every seed is the
one rule 9 gives; failures are counted per candidate (rule 12). For the test
set they count rows and failures and do not look at scores.

Rule 17 is decided with you after the training runs: from how much scores
vary between the 20 training problems of a family, it sets whether 5 or 10
test problems per family are run (`rules.md`, dated entry of 2026-12-07).
One way to do it, from the first draft of this plan: simulate rule 14's test,
with pairs of good candidates standing in for the two methods, and run 10
per family if 5 would find a true difference of 0.25 less than 80% of the
time at Holm's strictest level (0.05 / 3). Decided this way on 2026-12-18,
with the 45 pairs among the 10 best candidates and the median pair's power
(your choices): 0.009 with 5, so all 10 are run (`rules.md`, dated entry;
`results/phase5/power_check.txt`).

Running it: you start each job from a PowerShell window in the project
folder; the commands are in `documents/context/phase5_context.md`. The
computer must stay on: the job keeps it from going to sleep, and you pause
Windows Update's restarts for the weeks it runs. After any interruption, the
same command carries on. Once you have decided the power check, the test
runs go the same way.

Raw runs (decision 3): `runs_train.csv` and the test run files stay in
`results/phase5/` on this computer, kept out of git by a `.gitignore` rule;
you copy them to your second place after each stage. Only the score tables,
the trial, the power check and the reports go into git.

## Tasks

1. Rule 8 into `rules.md` as a dated entry (done 2026-12-07, uncommitted);
   the project plan updated; committed and pushed with your approval.
2. A branch, `phase5-performance`, cut from `main`.
3. `scripts/phase5_runs.py` and `scripts/phase5_report.py`, with tests
   (done 2026-12-07).
4. You run the trial and its report; we look at it and you choose the number
   of workers.
5. You run the training runs; the report gives their integrity check, the
   score table and the problem-by-problem report; you back up the raw runs.
6. The power check, decided with you; then you run the test runs, and the
   report checks them.
7. `phase5_context.md`, `CURRENT_STATE.md`, `results/README.md` and the
   project plan brought up to date.

## Outputs

| File | What it is | In git? |
|---|---|---|
| `results/phase5/trial_runs.csv`, `results/phase5/trial_parts.csv`, `results/phase5/trial_report.txt` | the trial's 5,520 runs, the time of each part, and its report | yes |
| `results/phase5/runs_train.csv` | every training run: about 4 million rows, 1.8 GB | no: this computer and your backup |
| `results/phase5/runs_test.csv`, `results/phase5/runs_test_bbob.csv` | every test run, unopened until Phase 10: 0.55 GB, or 1 GB with 10 per family | no: this computer and your backup |
| `results/phase5/*.log` | the jobs' progress, as printed on the screen | no |
| `results/phase5/integrity_train.txt` | the checks of the training runs, and the trial's runs found identical in them | yes |
| `results/phase5/performance_train.csv` | each candidate's score on each training problem (rule 11, failures as rule 12): mean of its runs, their standard deviation, best and worst run, the number of runs and failures, mean seconds; 132,480 rows | yes |
| `results/phase5/training_report.txt` | each training problem, its features, then every candidate's results on it, problem after problem (about 15 MB) | yes |
| `results/phase5/training_results.txt` | added 2026-12-21 at your request: the training results in the trial report's form, a summary first, then each problem with every algorithm's f (about 15 MB) | yes |
| `results/phase5/power_check.txt`, `results/phase5/power_check.json` | the power check and its result, which the test runs read | yes |
| `results/phase5/integrity_test.txt` | the checks of the test runs: counts and failures only | yes |
| `results/phase5/performance_test.csv`, `results/phase5/performance_test_bbob.csv` | the score tables of the test problems, unopened until Phase 10 | yes |
| `documents/planning/phase1/rules.md` | the dated entry for rule 8, and rule 17's once decided | yes |
| `documents/context/phase5_context.md` | what was done, found and decided | yes |

The project plan named the score files `performance_train.json` and
`performance_test.json`; they become CSV files, like every other table in
`results/`.

## Done when

- Rule 8 is in `rules.md` before any Phase 5 run, and rule 17 before any test
  run.
- You have seen the trial's report before the training runs.
- Every candidate × training problem × run is present exactly once, at its
  exact budget and with the seed of rule 9, failures recorded.
- The same holds for the test problems the power check sets, and the test
  results have only been counted.
- The score tables are written, the raw runs are backed up, and all tests
  pass.

## Not in Phase 5

- The SBS's own runs at the full budget (rule 4): Phase 6 picks the SBS from
  the training scores, and its full-budget runs follow then; those on test
  problems stay unopened.
- Looking at any test result: Phase 10.
- How a missing feature is treated: before Phase 7 trains anything.
- Your files in `practice/` stay as they are.

## Stop points

| Step | Ask before going on? |
|---|---|
| Your decisions 1 to 3 | done 2026-12-07 |
| Commit and push the `rules.md` entry, the project plan's changes and this plan | yes |
| Write the code and tests, on the branch | done 2026-12-07 |
| You run the trial; we look at its report and you choose the workers, then you start the training runs, which keep the computer busy for 8 to 11 days (about 3.5 on four computers, 2026-12-08) | yes |
| Training runs done and checked: you decide the power check | yes; done 2026-12-18 |
| You start the test runs, straight after your decision | no; done 2026-12-18 to 2026-12-20, checked 2026-12-21 |
| Many runs fail, or an integrity check fails | yes, only then |
| Merge the branch into `main` and push | yes; done 2026-12-21 |
