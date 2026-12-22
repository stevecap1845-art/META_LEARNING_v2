# Phase 6 plan: the baselines

Drafted 2026-12-21 and decided the same day. Phase 6 sets the bar that the meta-learner (Phase 7) and
the LLM (Phase 8) have to beat, on the training problems only: the single
best solver (SBS), the virtual best solver (VBS), random choice, and the gap
between SBS and VBS. It also runs what Phase 5 left to it: the SBS's own runs
at the full budget (rule 4). As in Phase 5, I write and test the code, and
you run the runs yourself, about 5.5 hours on one computer.

## Goal

At the end of Phase 6:

- the SBS of each fold, chosen as rule 7 says on the training problems of the
  other three folds by rule 11's mean score, and the SBS over all 1,440
  training problems, for description;
- the SBS's own runs at the full budget B = 2,000 × d (rule 4), 30 per
  problem with rule 9's seeds (rule 8), on the training problems and on the
  test problems, which stay unopened;
- for every training problem: the VBS, the score of random choice and the
  SBS's score;
- the gap between SBS and VBS overall, by fold, by family and by dimension,
  with rule 11's summaries (the share of the gap closed, the scaled rank);
- `results/phase6/baselines.json` and a short report you can read.

## Decisions, 2026-12-21

| # | Decision | Answer | Where |
|---|---|---|---|
| 1 | The SBS's full-budget runs on the test problems | Now, with the training ones, stored unopened until Phase 10, as the Phase 5 plan said: one more job of about 1.9 hours, and nothing is left to run before Phase 10 | this plan |
| 2 | irace, task 5 of the project plan (optional) | Left out: neither R nor irace is installed here, tuning would take days of runs, and no research question needs it; the 92 candidates already cover the settings your working plan searches. The write-up says so | this plan; the project plan |
| 3 | Problem 163's 9 missing level-set features (due before Phase 7) | Each missing value is filled with the median of that feature over the training problems of the same dimension that the model is trained on; no problem and no feature is dropped. Problem 163 (the linear slope, F5, alone in d = 5) is also the one problem where all 92 candidates tie, so it carries nothing about which one to choose | `rules.md`, dated entry for rule 10 |

The options weighed: for 1, running them at Phase 10 instead; for 2, tuning
one configurable algorithm with irace on the training problems; for 3,
leaving problem 163 out of the meta-learner's training, or dropping the 9
features for every problem.

Already settled, so not asked:

- The SBS is the candidate with the lowest mean score over the problems it is
  chosen on (rule 11), one per fold (rule 7). A tie, which is unlikely with
  scores like these, goes to the first candidate in the list.
- The VBS of a problem is its lowest candidate score. Its runs are those of
  Phase 5, at B − S, as for any method that spends S on the features.
- Random choice scores the mean of the 92 candidates' scores on a problem: the
  score a uniformly random pick gets on average, with no luck in it
  (`aad/scoring.py`, `random_choice_score`, written in Phase 2). It uses the
  Phase 5 runs at B − S, 2.5% fewer evaluations than a pick without features
  would get; the report says so.
- The SBS's runs use rule 9's seed for their problem and run, the same seeds
  as the Phase 5 runs, so every comparison with Phase 5 is paired.

## Time

| Step | Time |
|---|---|
| Code and tests | about a day |
| The SBS's runs at B on the 1,440 training problems | about 3.5 hours on one computer with 23 workers |
| The same on the 792 test problems (decision 1: now) | about 1.9 hours |
| The report | minutes |

The run times come from CMAES's Phase 5 times, scaled from 1,950 × d to
2,000 × d. They hold if the SBS of every fold is CMAES, as a preview of
2026-12-21 found; another SBS would change them a little. So Phase 6 takes
about 2 days, within the project plan's 2 to 3.

## Where Phase 6 starts

- `results/phase5/performance_train.csv`: every candidate's score (rule 11,
  failures by rule 12; none failed) on every training problem, the mean of
  30 runs at B − S.
- The folds, in the `fold` column of the problem files (rule 7): fold 1 is
  F5, F6, F10, F12, F16 and F20; fold 2 F1, F7, F13, F19, F21 and F22; fold 3
  F2, F4, F9, F11, F15 and F23; fold 4 F3, F8, F14, F17, F18 and F24.
- `aad/scoring.py`: `random_choice_score`, `gap_closed` and `scaled_rank`.
- `scripts/phase5_runs.py`: the runner, which carries on after any stop and
  checks every row; Phase 6 uses it with one candidate and the budget B.
- The preview of 2026-12-21: CMAES is the SBS for every fold; with its runs
  at B − S, the gap to the VBS is 0.53 over all training problems (0.62,
  0.51 and 0.46 in d = 5, 10 and 20), and CMAES is 0.25 or more behind the
  VBS on 23% of them.

## Design

1. The SBS. For each fold k, the candidate with the lowest mean score over
   the training problems of the other three folds; and, for description,
   over all 1,440.
2. Its runs at B. The SBS of fold k runs on fold k's training problems and
   on fold k's test problems: its MA-BBOB test problems, and the BBOB test
   problems of its families. That is 30 runs each at B = 2,000 × d, with the
   seed of rule 9, through the Phase 5 runner: written as they end, carried
   on after any stop, every row checked. With rule 9's seeds, a CMA-ES run
   at B is the same run as at B − S given 50 × d more evaluations, so it
   should end no worse; the report counts any run that does.
3. The VBS, random choice and the SBS's score on every training problem.
4. The gap, SBS at B minus VBS, averaged over the problems: overall, by
   fold, by dimension and by family. Next to it, the same with the SBS at
   B − S, which shows what the feature sample S costs a method. Also the
   share of problems where the SBS is 0.25 or more behind the VBS, the share
   of the gap that random choice and the SBS at B − S close, and the mean
   scaled rank of the SBS's candidate.
5. The checks: every SBS run present once, with its seed and the budget B,
   failures counted. The test runs are only counted; no score of theirs is
   shown.

## Tasks

1. Your decisions 1 to 3: done 2026-12-21.
2. Code and tests: `scripts/phase6_baselines.py` with two commands, `runs`
   (the SBS's runs at B) and `report`, and `tests/test_phase6.py`. Done
   2026-12-21 (`documents/context/phase6_context.md`).
3. You run the SBS's runs: one command, on this computer, which has Phase 5's
   score table and training run files. Done 2026-12-21, in 5.4 hours.
4. You run the report, and we look at it together. Report run 2026-12-22
   (`documents/context/phase6_context.md` §5 and §6).
5. Close: commit, merge into `main` and push, with your approval. Done
   2026-12-22.

## Outputs

| File | What it is | In git? |
|---|---|---|
| `results/phase6/runs_sbs_train.csv` | the SBS's runs at B on the training problems: 43,200 runs | no: this computer and your backup |
| `results/phase6/runs_sbs_test.csv`, `results/phase6/runs_sbs_test_bbob.csv` | the same on the test problems, 23,760 runs (decision 1), unopened until Phase 10 | no: this computer and your backup |
| `results/phase6/*.log` | the jobs' progress | no |
| `results/phase6/integrity_sbs.txt` | the checks of the SBS's runs; for the test problems, counts and failures only | yes |
| `results/phase6/performance_sbs_train.csv` | the SBS's score on every training problem at B | yes |
| `results/phase6/performance_sbs_test.csv`, `results/phase6/performance_sbs_test_bbob.csv` | the same on the test problems, unopened until Phase 10 | yes |
| `results/phase6/baselines.json` | the SBS of each fold, the VBS, random choice and the gaps, by problem and summed up | yes |
| `results/phase6/baselines_report.txt` | the same in words and tables, to read | yes |
| `documents/context/phase6_context.md` | what was done, found and decided | yes |

## Done when

- The SBS of each fold is chosen as rules 7 and 11 say, on training scores
  only.
- The SBS's runs at B are complete on the training and the test problems:
  every run present once, with rule 9's seed and the budget B, failures
  recorded; the test runs only counted.
- The VBS, random choice, the gaps (overall, by fold, by family and by
  dimension) and rule 11's summaries are in `baselines.json` and the report.
- All tests pass.

## Not in Phase 6

- Opening any test result: Phase 10.
- The meta-learner (Phase 7) and the LLM (Phase 8).
- irace (decision 2: left out).
- Filling problem 163's missing features (decision 3): the meta-learner's
  training, in Phase 7, does it.

## Stop points

| Step | Ask before going on? |
|---|---|
| Your decisions 1 to 3 | done 2026-12-21 |
| Write the code and tests, on the branch `phase6-baselines` | no |
| You run the SBS's runs | yes: I give you the command |
| We look at the report together | yes |
| Commit, merge into `main` and push | yes |
