# Results manifest

This file lists every result file in the repository: what it is, whether it is
current evidence, and what it costs to rebuild. Add a row whenever a phase
writes a file.

## Layout

```
results/
├── README.md               this manifest
├── phase<N>/               output of phase N only (tracked in git)
├── inherited/              files that arrived with the code; NOT evidence
└── experiment_runner/      scratch output of experiment_runner.py (git-ignored)
```

Everything here is tracked in git except `experiment_runner/`. If a phase later
writes files that git should not track, such as crash journals, add a
`.gitignore` rule then, and back up any journal that holds the only copy of
something (for example paid API answers).

## Phase 0

| File | What it is | Current? | Cost to rebuild |
|---|---|---|---|
| `phase0/environment/python_version.txt` | Python build used by both venvs (3.11.9, `tags/v3.11.9:de54cf5`) | yes | seconds |
| `phase0/environment/venv_main_freeze.txt` | `pip freeze` of `.venv`; equals `requirements.txt` exactly | no: superseded on 2026-12-05 by `phase2/venv_main_freeze.txt`, after `cma` was added | seconds |
| `phase0/environment/venv_pflacco_freeze.txt` | `pip freeze` of `.venv-pflacco`; equals `requirements-pflacco.txt` exactly | yes | seconds |
| `phase0/pytest_baseline.txt` | `pytest tests -v`: 54 passed, no warnings | yes, re-run 2026-11-20 on the current code | about 10 s |
| `phase0/health_report.{txt,json}` | health check C1 to C5 from `scripts/phase0_health_check.py`: 70 pass, 72 flag, 0 fail | yes, 2026-11-20, seed 0, commit `79db7fd` (now `606e64d`, same files) plus uncommitted changes | about 1 min, all four files together |
| `phase0/algorithm_runs.csv` | C3: one row per run, 32 algorithms × 2 problems × 2 runs (evaluations counted, best reported and best evaluated, seconds) | yes, same run | with the above |
| `phase0/pytest_runs.txt` | C5: full output of `pytest tests` run three times | yes, same run | with the above |
| `phase0/audit_report.txt` | follow-up audit from `scripts/phase0_audit.py`: printed summary of all parts below | yes, 2026-11-20, seed 0, commit `c111ef8` plus the audit script, committed unchanged on 2026-11-23 | about 6 min, all audit files together |
| `phase0/audit_bbob.csv` | audit part 1: each of the 24 BBOB classes against ioh (instance 1) or the official definition, dimensions 5 and 10 | yes, same run | with the above |
| `phase0/audit_algorithm_defaults.csv` | audit part 2a: the mealpy parameters the framework leaves at their defaults | yes, same run | with the above |
| `phase0/audit_evaluations_per_epoch.csv` | audit part 2b: evaluations each algorithm spends per generation through the framework | yes, same run | with the above |
| `phase0/audit_equal_budget_runs.csv` | audit part 2c: every algorithm at 5,000 evaluations on ioh F1, F10 and F15 (d = 5), 5 seeds, against random search | yes, same run | with the above |
| `phase0/audit_runner_trace.csv` | audit part 3: what `run_experiment` builds and runs for each of its 24 default problems | yes, same run | with the above |

## Phase 2

| File | What it is | Current? | Cost to rebuild |
|---|---|---|---|
| `phase2/venv_main_freeze.txt` | `pip freeze` of `.venv` after `cma` 4.6.0 was added; equals `requirements.txt` exactly (60 pins) | yes, 2026-12-05 | seconds |
| `phase2/test_report.txt` | `pytest tests -v` run three times: 118 passed each time, no warnings | yes, 2026-12-05, branch `phase2-code-foundations` on `06430e3` plus the uncommitted Phase 2 changes | about 40 s |
| `phase2/candidate_check.csv` | `scripts/phase2_candidate_check.py`: each of the 92 candidates on ioh F1 and F15 (instance 1), d = 5 and 20, budget 2,000 × d, run twice with the same seed; evaluations, exact budget, identical rerun, points outside the box, failure, restarts, f − f_opt, seconds | yes, same code | about 2.5 min on 15 workers |
| `phase2/candidate_check.txt` | the check's summary: exact budget 368 of 368, identical rerun 368 of 368, no failure 368 of 368, no point outside the box 366 of 368 (SA in d = 20) | yes, same run | with the above |

## Phase 3

| File | What it is | Current? | Cost to rebuild |
|---|---|---|---|
| `phase3/pilot_runs.csv` | `scripts/phase3_pilot.py`, the screening pilot (rule 13): 92 candidates and random search × 24 BBOB functions (ioh, instance 1) × d = 5, 10, 20 × 5 runs = 33,480 rows, budget 1,950 × d. Per run: problem index, seed, evaluations, best f and f − f_opt, seconds, restarts, points outside the box, failure, and the best f − f_opt after each 5 % of the budget. 15.5 MB | yes, 2026-12-05, branch `phase3-screening-pilot` on `477906a` plus the uncommitted Phase 3 changes | about 83 min on 15 workers |
| `phase3/pilot_report.txt` | `scripts/phase3_report.py`: what the screening rule was set from (failures, each candidate against random search, near-duplicates, spread between seeds), then the time per evaluation and the Phase 5 cost | yes, same runs | under a minute, all four files together |
| `phase3/screening.json` | the screening rule applied: 92 kept, 0 dropped, with the number of the 72 problems on which each candidate beats random search | yes, same runs | with the above |
| `phase3/timing.csv` | seconds per run and microseconds per evaluation, per candidate (and random search) and dimension | yes, same runs | with the above |
| `phase3/cost_estimate.txt` | Phase 5's cost for the 92 kept candidates: 2,373 CPU hours, 6.6 days on 15 workers | yes, same runs | with the above |

## Phase 4

The training files were made first, the test files after them (rules.md,
dated entries of 2026-12-07). The test files are not opened until Phase 10.

| File | What it is | Current? | Cost to rebuild |
|---|---|---|---|
| `phase4/folds.json` | the four folds of rule 7, drawn with seed 1 | yes, 2026-12-07, branch `phase4-features` on `ba9446b` plus the uncommitted Phase 4 changes | seconds, with the next file |
| `phase4/problems_train.csv` | `scripts/phase4_problems.py train`: the 1,440 training problems. Per problem: position, index, seed, dimension, family, fold, replicate, its functions and weights (family first), the BBOB instances of all 24 functions, the optimum's location and value, written in full so that `aad.problem_generator.rebuild` gives exactly the same problem | yes, same | seconds |
| `phase4/features_train.csv` | `scripts/phase4_features.py train`: the 55 pflacco features of 10 samples per training problem (14,400 rows), with each sample's seed, the seconds of the whole sample and of each group, and any failure. Problem 163's 10 samples lack the 9 level-set features, which failed. 15.3 MB | yes, same | about 70 min on 15 workers |
| `phase4/feature_stability.csv` | `scripts/phase4_report.py`: rule 10's stability test per feature and dimension: share of problems and samples missing, spread within and between problems, their ratio, the verdict | yes, same features | seconds, all four report files together |
| `phase4/features_kept.json` | the 32 features kept, which the meta-learner and the LLM see, and the reasons each of the other 23 was dropped | yes, same | with the above |
| `phase4/feature_cost.csv` | seconds per sample of each pflacco group and of the whole sample, per dimension; every group uses only the sample's 50 × d evaluations | yes, same | with the above |
| `phase4/feature_report.txt` | the report's summary: failures, the features dropped and why, the cost table, and the test files' completeness | yes, same | with the above |
| `phase4/problems_test.csv` | `scripts/phase4_problems.py test`, made after the training files: the 720 MA-BBOB test problems (10 per family and dimension; the power check sets whether 5 or 10 are run), in the same format as the training file | yes, same | seconds, with the next file |
| `phase4/problems_test_bbob.csv` | the 72 BBOB test problems, ioh's instance 2: position, index, dimension, function, fold, instance and optimum value | yes, same | with the above |
| `phase4/features_test.csv`, `phase4/features_test_bbob.csv` | `scripts/phase4_features.py test`: the 55 features of one sample per test problem (720 and 72 rows), none failed. Not opened until Phase 10 | yes, same | about 3 min on 15 workers |
| `phase4/problems_train_report.txt` | `scripts/phase4_problem_report.py`: every training problem written out: its functions, weights and instances, its formula, optimum and f_opt, its seeds, any failure, and the mean over its 10 samples of nine kept features. 1.3 MB | yes, same | under a minute, both reports together |
| `phase4/problems_test_report.txt` | the test sets in summary only (counts, makeup ranges, the checks rerun, no overlap with training, the feature files' completeness); no single test problem and no feature value, since the test problems stay unopened until Phase 10 | yes, same | with the above |

## Phase 5

Written by `scripts/phase5_runs.py` and `scripts/phase5_report.py`, which the
owner runs (`documents/context/phase5_context.md` §4). The raw run files are
kept out of git (Phase 5 plan, decision 3): keep a backup copy of them.

| File | What it is | Current? | Cost to rebuild |
|---|---|---|---|
| `phase5/trial_runs.csv`, `phase5/trial_parts.csv` | the trial: 92 candidates × 6 training problems × runs 0 to 9, and the time of each part (15 and 23 workers) | yes, 2026-12-07 | about 1 hour, before the runner asked Windows for full speed |
| `phase5/trial_report.txt` | the trial problem by problem (every run's f, the best algorithm), its checks, and the training time worked out from its speed, which was measured before the full-speed request and so comes out too long | yes, 2026-12-08 | under a minute |
| `phase5/runs_train_part1.csv` to `phase5/runs_train_part4.csv` | every training run, 92 candidates × 1,440 problems × 30 runs, in four parts run on four computers: part K is every fourth problem, 360 problems, about a million rows and 470 MB. Not in git | yes, 2026-12-12 to 2026-12-18, on four other computers | about 3.3 days, the four parts at once |
| `phase5/integrity_train.txt`, `phase5/performance_train.csv`, `phase5/training_report.txt` | the training runs' checks (each part's count, and the trial's runs found identical); each candidate's score on each problem; each problem, its features and then every candidate's results on it. Made on this computer once the four part files are here | yes, 2026-12-18: complete, no failure | a few minutes |
| `phase5/training_results.txt` | the training results in the trial report's form: first the results at a glance (how often the optimum was reached, how often the best place is shared, the best algorithms, every algorithm's average place, the best in each family and dimension), then each training problem with every algorithm's median, best and worst f, runs at f_opt, failures and seconds per run, and the best algorithm; no features. 14.6 MB | yes, 2026-12-21 | under a minute (`phase5_report.py train`) |
| `phase5/*_part1.*` to `phase5/*_part4.*` | one part's own reports, made on the computer that runs it (`phase5_report.py train --part K`). Not in git | | |
| `phase5/power_check.txt`, `phase5/power_check.json` | the power check (rule 17) and its result, which the test runs read: 10 MA-BBOB test problems per family and dimension | yes, 2026-12-18 | seconds (`scripts/phase5_power_check.py`) |
| `phase5/runs_test_part1.csv` to `phase5/runs_test_part4.csv`, `phase5/runs_test_bbob_part1.csv` to `phase5/runs_test_bbob_part4.csv` | every test run (720 MA-BBOB and 72 BBOB problems, 2,185,920 runs) in four parts run on four computers: part K is every fourth problem of each test file, 180 MA-BBOB and 18 BBOB problems. Unopened until Phase 10. Not in git | yes, 2026-12-18 to 2026-12-20, on four other computers | about 1.75 days, the four parts at once |
| `phase5/integrity_test.txt`, `phase5/performance_test.csv`, `phase5/performance_test_bbob.csv` | the test runs' checks (counts and failures only, each part's count) and their score tables, unopened until Phase 10 | yes, 2026-12-21: complete, no failure | a few minutes |
| `phase5/*.log` | each job's progress, as printed on the screen. Not in git | | |

## Phase 6

Written by `scripts/phase6_baselines.py`, which the owner runs
(`documents/context/phase6_context.md` §4). The raw run files are kept out
of git, like Phase 5's: keep a backup copy of them.

| File | What it is | Current? | Cost to rebuild |
|---|---|---|---|
| `phase6/runs_sbs_train.csv` | the SBS's runs at the full budget B = 2,000 × d on the training problems: CMAES, the SBS of every fold, 1,440 problems × 30 runs. Not in git | yes, 2026-12-21, on this computer | 3.5 hours on one computer |
| `phase6/runs_sbs_test.csv`, `phase6/runs_sbs_test_bbob.csv` | the same on the 720 MA-BBOB and 72 BBOB test problems, unopened until Phase 10. Not in git | yes, 2026-12-21, on this computer | 1.9 hours |
| `phase6/integrity_sbs.txt` | the checks of the SBS's runs (the test runs counted only), and each SBS run at B against the same run at B − S in Phase 5 | yes, 2026-12-22: complete, no failure | a minute (`phase6_baselines.py report`) |
| `phase6/performance_sbs_train.csv`, `phase6/performance_sbs_test.csv`, `phase6/performance_sbs_test_bbob.csv` | the SBS's score on each problem at B, one row per problem; the test tables unopened until Phase 10 | yes, 2026-12-22 | with the above |
| `phase6/baselines.json`, `phase6/baselines_report.txt` | the SBS of each fold, the VBS, random choice and the gap between SBS and VBS, per problem and summed up overall, by fold, by dimension and by family | yes, 2026-12-22 | with the above |
| `phase6/runs_sbs.log` | the job's progress, as printed on the screen. Not in git | | |

## Phase 7

Written by `scripts/phase7_cv.py`, which the owner runs
(`documents/context/phase7_context.md` §4). Training problems only.

| File | What it is | Current? | Cost to rebuild |
|---|---|---|---|
| `phase7/cv_predictions.csv` | the surrogate's predicted score and uncertainty for each of the 1,440 training problems and 92 candidates, as a random forest and as a Gaussian process, from models that never saw the problem's family | yes, 2026-12-24 | 35 minutes on one computer (`phase7_cv.py cv`) |
| `phase7/cv_results.json`, `phase7/cv_report.txt` | the three variants of the meta-learner with both backends, scored per problem and summed up overall, by fold, by dimension and by family; the surrogate's accuracy; the uncertainty check; the chosen backend and variant with their settings | yes, 2026-12-24 | half a minute (`phase7_cv.py report`) |
| `phase7/cv.log` | the job's progress, as printed on the screen. Not in git | | |

## Phase 8

Written by `scripts/phase8_llm.py` on this computer and `scripts/phase8_ask.py`
on the H100's computer (`documents/context/phase8_context.md` §4). Training
problems only.

| File | What it is | Current? | Cost to rebuild |
|---|---|---|---|
| `phase8/questions.jsonl` | every question to the LLM: 12 with made-up feature values for the first session, and each of the 1,440 training problems five times, each time with the candidates in another order. 100 MB. Not in git | yes, 2026-12-29, version 1 of the wording | seconds (`phase8_llm.py prompts`) |
| `phase8/prompt.txt` | one of the questions, to read | yes, 2026-12-29, version 1 of the wording | with the above |
| `phase8/llm_first_session.jsonl` | the first session's 43 calls in full, with made-up feature values | yes, 2026-12-29 | 40 minutes on a part of an H100 (`phase8_ask.py check`) |
| `phase8/llm_calls_train.jsonl` | every call about a training problem in full: the question, the settings and the whole answer with its thinking. 43 MB after the trial. Not in git; the only copy besides the one on the H100's computer | the trial's 1,440 calls, 2026-12-31; the full run's come next | 9 hours on a part of an H100 (`phase8_ask.py trial`) |
| `phase8/llm_answers_train.csv` | one row per call: the problem, the repeat, the seed, with or without thinking, the three names, tokens and seconds | as above | seconds (`phase8_llm.py report`) |
| `phase8/llm_results.json`, `phase8/llm_report.txt` | the LLM's picks scored next to CMAES, the best candidate per problem, random choice and the meta-learner; how often its calls agree; rule 15's choice between thinking and not thinking | as above | with the above |

## Inherited (not evidence)

| Folder | What it is |
|---|---|
| `inherited/snapshot_2026-08-07/` | 60 files (1 JSON, 59 PNGs) found in `results/` when the repository was created. They come from at least two runs of earlier code with no seeds recorded, and every "final evaluation" in them ran PSO. They are kept for the record only; [`inherited/snapshot_2026-08-07/README.md`](inherited/snapshot_2026-08-07/README.md) gives the details. |
