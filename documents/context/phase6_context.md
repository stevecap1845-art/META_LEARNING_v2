# Phase 6 context: the baselines

Plan: [../planning/phase6/phase6_plan.md](../planning/phase6/phase6_plan.md).
Rules: [../planning/phase1/rules.md](../planning/phase1/rules.md).
Results: [`results/phase6/`](../../results/phase6/).
Status: closed on 2026-12-22. The work was done on the branch
`phase6-baselines` (cut from `main` at `34ee768`) and merged into `main`.
The SBS's runs were run by the owner (§5).

## 1. Timeline

| Date | What |
|---|---|
| 2026-12-21 | Phase 6 plan drafted and decided: the SBS's runs at the full budget on the training problems and, kept unopened, on the test problems now; irace left out; a missing feature filled with the median of that feature over the training problems of the same dimension (`rules.md`, dated entry for rule 10, for problem 163) |
| 2026-12-21 | Code written and tested (§2, §3): the SBS of every fold is CMAES; a sample of CMAES's runs at the full budget continues the same runs of Phase 5 exactly. 187 tests pass |
| 2026-12-21 | The SBS's runs, by the owner on this computer: 17:06 to 22:28, in one go (§5) |
| 2026-12-22 | The report: every SBS run present once and checked, no failure; with the SBS at B the gap is 0.513 (§5, §6) |
| 2026-12-22 | Phase 6 closed: committed, merged into `main` and pushed (§7) |

## 2. Code written, 2026-12-21

| File | What it does |
|---|---|
| `scripts/phase6_baselines.py` | `runs`: chooses the SBS of each fold from Phase 5's training scores (rule 7: the lowest mean score over the other three folds' training problems, a tie going to the first candidate), then runs it 30 times at the full budget B = 2,000 × d with rule 9's seeds on its fold's training problems, then on its fold's MA-BBOB and BBOB test problems. It goes through Phase 5's runner, unchanged: each run written as it ends, a stopped job carried on by the same command, every row checked, the computer kept awake and every process at full speed, all logical processors but one. A small subclass of the runner's job list gives each problem only its fold's SBS, and stops a resume if the run file holds another candidate's run. `report`: `integrity_sbs.txt` (the SBS's runs checked; the test runs counted only), the SBS's score tables (`performance_sbs_train.csv`, and the sealed `performance_sbs_test.csv` and `performance_sbs_test_bbob.csv`), `baselines.json` and `baselines_report.txt`: the SBS of each fold, the VBS, random choice, and the gap between SBS and VBS with the SBS at B and at B − S, the share of problems where the SBS is 0.25 or more behind, the share of the gap random choice closes and the SBS's mean scaled rank, overall, by fold, by dimension and by family. It also compares each SBS run at B with the same run at B − S in Phase 5 |
| `tests/test_phase6.py` | 10 tests: the SBS of each fold chosen on the other three, and a tie going to the first; only the SBS run on each problem, at the budget given; every run once with its seed and budget, and a finished job running nothing more; a run of another candidate stopping the resume; the integrity lines and the SBS's scores against `aad.scoring`; the baselines and their sums by hand (VBS, random choice, the gaps, the share closed, the scaled rank); the report end to end on one problem per fold, with different SBSs; `report` refusing `--workers` |
| `.gitignore` | `results/phase6/runs_*.csv` and `results/phase6/*.log` stay out of git |

## 3. Checks, 2026-12-21

All in a scratch folder, never in `results/phase6/`:

- The 10 tests pass, and so does the whole suite (187 tests).
- On the real training scores, the SBS of every fold is CMAES, and so is the
  SBS over all 1,440 problems. The three jobs are 43,200 runs on the
  training problems, 21,600 on the MA-BBOB test problems and 2,160 on the
  BBOB test problems, all at B, d = 20 first.
- A sample at B: CMAES on the 6 trial problems, 5 runs each, through the real
  runner, in 19 s on 23 workers. Every run used exactly B (10,000, 20,000
  and 40,000 evaluations). Against the same runs at B − S in Phase 5, 26
  ended the same and 4 better, none worse: with rule 9's seeds, a run at B is
  the Phase 5 run carried on for 50 × d more evaluations.
- The report on the real training scores, before any SBS run: 23 s. The
  columns at B − S match the preview: a gap of 0.531 over all problems
  (0.252, 0.469, 0.789 and 0.614 by fold; 0.618, 0.513 and 0.462 in
  d = 5, 10 and 20); random choice averages −2.02 against −5.77 for the SBS
  at B − S; and the largest family gap is Rastrigin's (F3), 2.94.

## 4. How to run Phase 6

On this computer, which has Phase 5's score table, power check and training
run files. Open PowerShell in the project folder (type `powershell` in File
Explorer's address bar there). Keep the computer plugged in and leave the
window open; Ctrl+C stops a job, and the same command carries on.

1. The SBS's runs, about 5.5 hours: 3.5 for the training problems, then 1.9
   for the test problems.

       .venv\Scripts\python.exe scripts\phase6_baselines.py runs

   Progress shows in the window every 5 minutes and goes to
   `results\phase6\runs_sbs.log`.

2. The report, a minute:

       .venv\Scripts\python.exe scripts\phase6_baselines.py report

   `results\phase6\integrity_sbs.txt` must say "complete, and every run
   checks out" for all three sets. `baselines_report.txt` is the report to
   read. The test problems' score tables stay unopened until Phase 10.

3. Copy `results\phase6\runs_sbs_train.csv`, `runs_sbs_test.csv` and
   `runs_sbs_test_bbob.csv` to your backup place.

## 5. The SBS's runs, 2026-12-21, and their checks, 2026-12-22

The owner ran `runs` on this computer (PC032: i7-13700, 24 logical
processors, 23 workers, High performance power plan), then `report`.

| Set | Runs | Time | Checks (`integrity_sbs.txt`) |
|---|---|---|---|
| Training problems | 43,200 | 3.5 h, 17:06 to 20:37 | complete, no failure |
| MA-BBOB test problems | 21,600 | 1.8 h, 20:37 to 22:23 | complete, no failure; counted only |
| BBOB test problems | 2,160 | 5 minutes, 22:23 to 22:28 | complete, no failure; counted only |

- The job ran in one go, 5.4 hours against the plan's 5.5. No worker
  stopped, and no line was left half-written.
- The SBS of every fold is CMAES, as in the dry run.
- Same seed, two budgets: of the 43,200 training runs at B, 36,030 ended
  the same as the same run at B − S in Phase 5 and 7,170 better; none
  worse. Each run at B carries on Phase 5's run.
- The log's 12 slowdown warnings, all in the training set, were false
  alarms. The runner measures each run against the median of the first
  three runs of the same candidate and dimension in a session. In d = 20
  those three took 4.5, 5.0 and 6.5 s, but the median d = 20 run took
  13.5 s, and the same three problems took 12.5 to 12.8 s in runs 1 to 29:
  those first runs most likely had the processor nearly to themselves while
  the other workers were starting. The median time per run did not change
  from the first five rounds to the last five (13.5 and 13.6 s in d = 20,
  4.7 s in d = 10, 1.8 s in d = 5), so the computer never slowed down. In
  Phase 5, with 92 candidates, most of these yardsticks were set once the
  computer was busy; here each dimension has one candidate and so one
  yardstick. The results are not affected: a run's result depends only on
  its seed, as the same-seed check shows. If a later phase runs one
  candidate per dimension again, the yardstick should leave out each
  session's first runs.

## 6. The baselines on the training problems, 2026-12-22

From `results/phase6/baselines_report.txt`, over all 1,440 training
problems:

| SBS at B | SBS at B − S | VBS | Random choice | Gap | Gap at B − S |
|---|---|---|---|---|---|
| −5.790 | −5.772 | −6.303 | −2.017 | 0.513 | 0.531 |

- The full budget moves CMAES 0.018 closer to the optimum, so the gap
  shrinks from 0.531 to 0.513.
- By fold the gap is 0.238, 0.451, 0.762 and 0.599; by dimension 0.603,
  0.497 and 0.438 (d = 5, 10, 20).
- CMAES is 0.25 or more behind the VBS on 23% of the problems, most often
  in F4 (78%), F20 (70%), F3 (67%) and F22 (45%). The largest family gaps
  are F3 2.94, F4 2.49, F22 1.47, F2 1.18 and F20 0.95.
- Random choice closes −7.36 of the gap, so it is far worse than the SBS.
  CMAES's mean scaled rank among the 92 is 0.081.
- Two things to read with care. In F6, F13 and F14 the gap is just below 0
  (−0.003 to −0.009): CMAES is the best there, and with the full budget it
  ends a little ahead of the VBS, whose runs are at B − S. And a family's
  share of the gap closed means little when its gap is close to 0 (F5:
  −61.3 on a gap of 0.016); the overall share uses the overall gap.

## 7. Closing, 2026-12-22

With the owner's approval the work was committed on the branch, merged into
`main` and pushed, which closed Phase 6. Every item under the plan's "Done
when" holds:

- The SBS of each fold is chosen as rules 7 and 11 say, on training scores
  only: CMAES for all four folds.
- The SBS's runs at B are complete on the training and the test problems:
  66,960 runs, each present once with rule 9's seed and the budget B, none
  failed. The test runs have only been counted.
- The VBS, random choice, the gaps (overall, by fold, by family and by
  dimension) and rule 11's summaries are in `baselines.json` and
  `baselines_report.txt`.
- 187 tests pass.

For the write-up: the SBS's runs carry on Phase 5's runs with the same
seeds, so on the training problems each one ended the same as at B − S or
better (7,170 of 43,200 better, none worse). The bar for the meta-learner
and the LLM is the gap with the SBS at B, 0.513 on the training problems;
a family's share of the gap closed means little when its gap is near 0.

Still open: the three raw run files and the log are on this computer only,
outside git, until the owner copies them to the backup place. The runner's
speed check gives false alarms when each dimension has one candidate (§5);
it stays as it is unless a later phase runs one candidate per dimension
again.
