# Phase 4 context: problems and landscape features

Plan: [../planning/phase4/phase4_plan.md](../planning/phase4/phase4_plan.md).
Rules: [../planning/phase1/rules.md](../planning/phase1/rules.md).
Results: [`results/phase4/`](../../results/phase4/).
Status: closed on 2026-12-07, when the branch `phase4-features` (cut from
`main` at `ba9446b`) was merged into `main` and pushed with the owner's
approval (§6).

## 1. Timeline

| Date | What |
|---|---|
| 2026-12-07 | Phase 4 plan drafted. The owner corrected the first draft: the training and the test problems are both made in Phase 4, as separate files, the training set first, and Phase 5 runs the test set right after the training set |
| 2026-12-07 | Decisions: rule 17 (power check) decided right after the training runs, with 10 test problems per family generated; weights drawn all at random; the stability test per dimension, on the training problems only. Added to `rules.md` and committed and pushed on `main` (`ba9446b`) |
| 2026-12-07 | Branch `phase4-features` created; the generator, the problem, feature and report scripts and their tests written (§2); the folds and the training problems made, and a feature trial run (§3) |
| 2026-12-07 | The training features computed: 14,400 samples in 68 minutes; one problem's level-set group failed, and the bridge was changed so that a failing group loses only its own features (§3, §5). The stability test keeps 32 of 55 features (§3) |
| 2026-12-07 | The test files made after the training set: 720 MA-BBOB and 72 BBOB problems, and their features, one sample each, none failed (§4); 140 tests pass |
| 2026-12-07 | At the owner's request, readable reports of the problems: every training problem written out, and the test sets in summary only, as the owner chose, so the test set stays sealed (§4, §5); 142 tests pass |
| 2026-12-07 | Committed on the branch, merged into `main` and pushed with the owner's approval, which closed Phase 4 (§6) |

## 2. Code written, 2026-12-07

| File | What it does |
|---|---|
| `aad/problem_generator.py` | the folds of rule 7; the position, seed and index of every training and test problem, and their feature sample seeds; an MA-BBOB problem's makeup drawn from its seed in the order rule 6 gives; `check_makeup`, which checks a makeup against rule 6 and builds the problem to check its optimum; a problem's row in a problem file, and the problem rebuilt from that row |
| `scripts/phase4_problems.py` | `train` draws the folds and writes `folds.json` and `problems_train.csv`; `test` needs those two files and writes `problems_test.csv` and `problems_test_bbob.csv`, after checking that the folds are unchanged and that no index, seed or optimum is shared with the training set. Every problem is checked before it is written, and an existing file is never overwritten |
| `scripts/phase4_features.py` | `train`: 10 samples per training problem; `test`: one sample per test problem, and only once the training features exist. 15 workers; each result written at once; a failure recorded with its error; a restart skips the samples already written |
| `scripts/phase4_report.py` | the stability test on the training features, the kept features, the cost of each group, and a count of the test feature files' rows and failures (their values are not used) |
| `scripts/phase4_problem_report.py` | `problems_train_report.txt`: every training problem written out, with its functions, weights, instances, formula, optimum and f_opt, seeds, any failure, and the mean over its samples of nine kept features; `problems_test_report.txt`: the two test sets in summary only. Both check the stored problems again before writing |
| `aad/features.py`, `scripts/pflacco_worker.py` | the bridge now also returns the seconds pflacco measured for each group (`compute_features_timed`); `compute_features` returns the same 55 features as before. pflacco runs on one thread, so that a feature does not depend on how many runs share the computer, and a failure in `.venv-pflacco` is reported with its error |
| `tests/test_phase4.py` | 16 tests, the last two added with the problem reports (the printed formula against ioh's values; the test report listing no test problem): the folds against rule 7; the counts, formulas, seed ranges and indices of the three sets, with no overlap; every training makeup passing the checks; the same seed giving the same problem, alone or in the whole set; the check catching a wrong makeup; a problem rebuilt from its row in a file giving the same values; a training problem running through `run_candidate` with exactly its budget; the test files refused before the training files, and files never overwritten; the stability test on made-up features; the bridge's timing; a failing group losing only its own features |

## 3. The training set, 2026-12-07

The folds, drawn once with seed 1 (`results/phase4/folds.json`):

| Fold | Functions |
|---|---|
| 1 | F5, F6, F10, F12, F16, F20 |
| 2 | F1, F7, F13, F19, F21, F22 |
| 3 | F2, F4, F9, F11, F15, F23 |
| 4 | F3, F8, F14, F17, F18, F24 |

Each fold has one function of every BBOB group, and one more, from groups 3,
5, 1 and 4 in turn, as rule 7 says.

`problems_train.csv` holds the 1,440 training problems, 20 per family and
dimension, all passing the generator's checks. 449 have one function, 499
two and 492 three; the family function's weight runs from 0.343 to 1, with a
median of 0.689.

A trial on 12 problems × 10 samples, computed twice on 15 workers, gave
identical features, no missing value and no failure, at 2.5, 3.0 and 7.4
seconds per sample in d = 5, 10 and 20 with 15 samples running at once. The
full run then computed all 14,400 samples in 68 minutes.

One problem failed: index 163, in d = 5, made of F5 (the linear slope)
alone. F5 is flat beyond its optimum, and 37 of the 250 points of each
sample sit exactly at the optimum value. pflacco's level-set group splits
off the lowest 10% of a sample and resamples it in 10 folds; with so many
equal lowest values that part is too small, and the group stops with an
error. At first the error cost the whole sample. The bridge was changed so
that a failing group loses only its own 9 features (§5), and the 10 samples
were computed again: each now has 46 of the 55 features, with the error
recorded. Six samples from the first run, computed again with the changed
bridge, gave identical features, so the other samples were kept.

The stability test (rule 10 and its dated entry: on the training problems,
per dimension) keeps 32 of the 55 features (`features_kept.json`,
`feature_stability.csv`, `feature_report.txt`):

- 3 are constant: PCA of the sample points alone, which do not depend on the
  problem.
- 3 more PCA features of the points alone are pure sample noise, with a
  ratio of about 3.
- 17 are unstable, with ratios from 0.50 to 1.11; two of them fail in one
  dimension only (`ela_meta.lin_simple.coef.min` in d = 20,
  `ela_meta.quad_simple.cond` in d = 5).
- None is dropped for missing values: problem 163's level-set features are
  missing on 1 of the 480 problems of d = 5.

Kept per group: dispersion 12, meta-model 7, level set 6, distribution 2,
PCA 2, nearest-better clustering 2, information content 1.

Cost (`feature_cost.csv`): pflacco's own time per sample is 0.48, 0.70 and
4.28 seconds in d = 5, 10 and 20, of which the meta-model with interaction
terms takes 2.5 seconds in d = 20. A whole sample, with drawing the points,
evaluating f and starting `.venv-pflacco`, took 2.6, 2.8 and 7.3 seconds
with 15 running at once. Every group needs only the sample's 50 × d
evaluations: 250, 500 and 1,000.

## 4. The test set, 2026-12-07

Made after the training set, in separate files. `problems_test.csv` holds
the 720 MA-BBOB test problems, 10 per family and dimension (the power check
decides after the training runs whether 5 or all 10 are run): 246 with one
function, 233 with two and 241 with three; the family function's weight
runs from 0.345 to 1, with a median of 0.723. `problems_test_bbob.csv` holds
the 72 BBOB problems of instance 2. No index, seed or optimum is shared with
the training set.

Their features, one sample each (`features_test.csv`,
`features_test_bbob.csv`): 720 and 72 samples, none failed. The report only
counts these files; their feature values have not been used.

## 5. Where the code differs from the plan

- The training features took 68 minutes, against the plan's half hour. The
  plan's figure came from one sample computed alone; with 15 at once each
  takes about twice as long. One sample alone, the cost a method pays on a
  problem, is as measured: 1.2, 1.4 and 3.5 seconds.
- A failing pflacco group loses only its own features, and the sample's
  failure column names the group and its error (problem 163, §3). The plan
  did not foresee a failing group. `compute_features` still raises if any
  group fails, so code that needs all 55 features sees the failure.
- pflacco runs on one thread, so a feature does not depend on how many runs
  share the computer.
- The report also writes `feature_report.txt`, a summary to read.
- The problem files hold all 24 BBOB instances of each MA-BBOB problem, so
  a rebuilt problem is exactly the one generated, although only the
  instances of its own functions affect f (checked on 2026-12-07).
- Two problem reports were added at the owner's request. For the test sets
  the owner chose a summary only, so the test set stays sealed.
- The formula the reports print is ioh 0.3.22's, read from its source
  (`many_affine.hpp`): each component's distance to its optimum is kept
  between 1e-12 and 1e20, and f_opt = 10^(−40 Σ wᵢ/sᵢ − 8). It matches
  ioh's values to about 1e-12. The practice report of 2026-12-04
  (`practice/problems/report.txt`) printed a different formula, adding 1e-8
  inside the logarithm, which does not match ioh: it gives f(x*) = 1e-8
  where ioh gives about 3e-12. The practice files are not used by the study.

Open for a later phase: how the meta-learner and the LLM treat a missing
feature, such as problem 163's level-set features. Phase 7 decides it
before any training.

## 6. Closing, 2026-12-07

With the owner's approval the work was committed on the branch, merged into
`main` and pushed, which closed Phase 4. Every item under the plan's "Done
when" holds: the owner's change and decisions 1 to 3 are in `rules.md` and
the project plan; the folds are drawn; the training file holds 1,440
problems and the test files 720 MA-BBOB and 72 BBOB problems, all passing
the generator's checks and sharing nothing; every training problem has
features from 10 samples and every test problem from one, with problem
163's level-set failure recorded; the stability test, on the training
problems only, keeps 32 of 55 features, and each group's cost is listed;
142 tests pass. Still open: rule 8 (runs) before Phase 5 starts, rule 17
(power check) right after Phase 5's training runs, and the treatment of a
missing feature before Phase 7 trains anything.
