# Phase 4 plan: problems and landscape features, training and test apart

Drafted 2026-12-07, revised the same day after your correction, and decided
the same day. Phase 4
builds the problem generator of rule 6 and draws the folds of rule 7. It
then makes the training problems (rule 6's development problems) and the
test problems as separate files, the training set first, each with its
pflacco features, and checks on the training problems that the features are
stable and affordable.

## Your change: separate files, training first, testing right after

Until now the rules had the test problems generated in Phase 5, and the
practice generator of 2026-12-04 made every set in one run and one file.
With your change:

1. Phase 4 makes the training problems and their features first, in their
   own files. Then it makes the test problems and their features, in
   separate files. The training files hold nothing about the test problems.
2. Phase 5 runs every candidate on the training problems first: about 3.6
   days on 15 workers.
3. Right after those runs, Phase 5 runs every candidate on the test
   problems: about 3 more days. The results are stored and stay unopened.
4. Phases 6 to 9 use the training files only. Phase 10 opens the test
   results and tests the frozen methods once.

The test set exists early, so three things keep it clean:

- It is fixed before any training result exists: generated in Phase 4 from
  seeds fixed now (Design).
- Nothing about it is looked at before Phase 10. The feature stability test
  uses the training problems only, Phases 6 to 9 read the training files
  only, and the test runs only write their results.
- Every problem file holds everything needed to rebuild each problem (its
  functions, weights, instances, optimum and optimum value). Later phases
  rebuild the problems from these files, and a test checks that a rebuilt
  problem gives the stored values.

What this changes elsewhere:

| Where | Until now | With your change |
|---|---|---|
| `rules.md`, rules 6 and 16 | test problems generated in Phase 5, unopened until Phase 10 | a dated entry: generated in Phase 4, after the training problems and in their own files; still unopened until Phase 10 |
| `rules.md`, rule 10 | 10 sample seeds per problem; the stability test does not say on which problems | a dated entry: the stability test uses the training problems only (decision 3); a test problem's features come from one sample, as a method gets one on it (rule 4) |
| `rules.md`, rule 17 | decided before Phase 5, before any test problem is generated | a dated entry: decided right after the training runs, before any test run (decision 1) |
| Phase 4 | features for the training and the test problems | the same, with the problems generated here and the two sets in separate files, training first |
| Phase 5 | the training set, then the test set | the same order: the training runs, the power check, then the test runs straight after |
| Project plan, "How every phase is run" | test problems built in Phase 5 | test problems generated in Phase 4 and run in Phase 5, unopened until Phase 10 |

Computing time, from the Phase 3 estimate with rule 8's proposal (10 runs on
training problems, 30 on test problems): the training runs take about 3.6
days on 15 workers (1,285 CPU hours), then the test runs about 3 days (964
CPU hours for the MA-BBOB test problems, 124 for the BBOB set): 6.6 days in
all, or 9.3 if 10 test problems per family are run. The SBS's own runs at
the full budget are not included.

## Goal

At the end of Phase 4:

- the four folds of rule 7, drawn once and recorded;
- the generator, tested;
- the training file: 1,440 problems, with their seeds, indices, folds and
  makeup, and their features from 10 sample seeds each;
- the test files, made after the training file: the 720 MA-BBOB test
  problems (10 per family and dimension; the power check sets whether 5 or
  10 are run) and the 72 BBOB problems of instance 2, with their features
  from one sample each;
- the features kept by rule 10's stability test, decided on the training
  problems only, and the cost of each feature group.

## Decisions, 2026-12-07

| # | Decision | Answer | In `rules.md` |
|---|---|---|---|
| | Your change | The training and the test problems are made in Phase 4 as separate files, the training set first. Phase 5 runs the training set, then the test set right after; the test results stay unopened until Phase 10 | dated entry for rules 6 and 16 |
| 1 | Rule 17, the power check | Decided right after the training runs, before any test run, from how much scores vary between the 20 training problems of a family. It sets whether the first 5 or all 10 MA-BBOB test problems per family are run. Phase 4 generates 10 per family and dimension, so the test files never change | dated entry |
| 2 | Generator details that rule 6 left open | 0, 1 or 2 other functions, equally likely, drawn from the family's fold. All weights drawn at random from 0 to 1 and scaled to sum to 1, the largest given to the family function, so its weight can be as low as about a third. BBOB instances drawn from 3 to 100, so instance 1 (the screening pilot) and instance 2 (the BBOB test set) are never used. ioh's default scale factors | dated entry, and a section with the exact draws, seeds and indices |
| 3 | Rule 10's stability test | On the training problems only, per dimension: computed on the 480 training problems of each dimension, and a feature is dropped if it fails in any of the three, since every part of the study uses all three (rule 5). A test problem's features come from one sample | dated entry |

## Where Phase 4 starts

- Rule 6 is decided: MA-BBOB problems built with `ioh.problem.ManyAffine`
  from 24 weights, 24 BBOB instances, the optimum's location and the
  dimension. A check on 2026-12-07 with ioh 0.3.22: the optimum lies exactly
  at the location given; its value is near zero but not exactly 0 (5e-12 and
  5e-11 in the two cases tried), and the evaluation counter already takes it
  as f_opt; the box is [−5, 5]^d; and the same inputs give the same values.
- The pflacco bridge from Phase 2 (`aad/features.py`): one sample of an
  MA-BBOB problem gave all 55 features, none missing, identical when computed
  twice, in about 1.2, 1.4 and 3.5 seconds in d = 5, 10 and 20.
- No fold has been drawn yet. Rule 7 draws them with seed 1 before any
  problem is generated.
- `practice/generate_problems.py` (2026-12-04) is practice code: its folds
  and seeds do not follow rules 7 and 9, and it is not used.
- Defect D7 (the home-made features in `aad/landscape_features.py`) is closed
  without a fix: the study computes its features with pflacco only (rule 10).
- The Phase 3 pilot used problem indices 0 to 71.

## Design

New code:

| File | What it does | Rule |
|---|---|---|
| `aad/problem_generator.py` | draws the folds (seed 1, rule 7's procedure, groups in order 1 to 5); gives the seed and index of every training and test problem; builds an MA-BBOB problem from its seed, as rule 6 and decision 2 say, and a BBOB test problem from ioh's instance 2; rebuilds any problem from its row in a problem file | 6, 7, 9 |
| `scripts/phase4_problems.py` | run once with `train`, then once with `test`: writes that set's problem files (seed, index, dimension, family, fold, functions, weights, instances, optimum and its value) and checks them | 6, 7 |
| `scripts/phase4_features.py` | run with `train` (10 sample seeds per problem) or `test` (one sample per problem), on 15 workers; writes each result at once and skips finished ones when restarted | 10 |
| `scripts/phase4_report.py` | the stability test on the training features, the list of kept features and the cost of each feature group | 10 |

Seeds and indices (rule 9), fixed now for both sets. The dimension position
is 0, 1 and 2 for d = 5, 10 and 20.

| Problems | Order and position | Problem seed | Problem index | Feature sample seeds |
|---|---|---|---|---|
| Training, 1,440 | dimension, family (F1 to F24), replicate (0 to 19): position k = 0 to 1,439 | 10,000 + k | 72 + k (72 to 1,511) | 100,000 + 10k + s for samples s = 0 to 9 (100,000 to 114,399) |
| MA-BBOB test, 10 per family and dimension (720) | t = 240 × dimension position + 10 × (family − 1) + replicate (0 to 9) | 90,000 + t | 2,000 + t | 150,000 + t, one sample |
| BBOB test, instance 2, 72 | u = 24 × dimension position + (function − 1) | none: ioh's instance 2 | 3,000 + u | 160,000 + u, one sample |
The generator's tests check, each failing if the generator is wrong:

- the folds follow rule 7: four folds of six functions, every fold with at
  least one function from each BBOB group, the same every time;
- the same seed builds the same problem, and a problem built alone equals
  the same problem built with the whole set;
- every function in a problem comes from its family's fold, and the family
  function has the largest weight;
- the optimum lies at the drawn location in [−4, 4]^d, and f there equals
  ioh's optimum value;
- a problem rebuilt from its row in a problem file gives the stored optimum
  value and the same f values;
- every seed and index lies in its range, and the training and test files
  share no seed, index or problem;
- a training problem runs through `run_candidate` with exactly its budget.

## Tasks

1. Your decisions go into `rules.md` as dated entries, with the changes to
   rules 6, 10, 16 and 17 above (done 2026-12-07), and the project plan is
   updated for Phases 4 and 5; committed and pushed with your approval.
2. A branch, `phase4-features`, cut from `main`.
3. `aad/problem_generator.py`, with the tests above.
4. The training set: the folds, `problems_train.csv`, then its features
   (14,400 samples: 1,440 problems × 10 seeds, about 8 CPU hours, about half
   an hour on 15 workers), then the stability test, the kept features and
   the cost of each group.
5. The test set, after the training set and in separate files:
   `problems_test.csv` and `problems_test_bbob.csv`, then their features
   (one sample each, a few minutes). They are checked only for completeness.
6. `phase4_context.md`, `CURRENT_STATE.md`, `results/README.md` and the
   project plan brought up to date.

## Outputs

| File | What it is |
|---|---|
| `aad/problem_generator.py` | the new module |
| `scripts/phase4_problems.py`, `scripts/phase4_features.py`, `scripts/phase4_report.py` | the problems, the features and the report |
| `tests/` | a test for every change |
| `results/phase4/folds.json` | the four folds |
| `results/phase4/problems_train.csv` | the 1,440 training problems |
| `results/phase4/features_train.csv` | the 55 features of each of the 14,400 training samples, with any failure recorded |
| `results/phase4/feature_stability.csv` | per feature and dimension: share missing, spread within and between training problems, kept or dropped and why |
| `results/phase4/features_kept.json` | the features the meta-learner and the LLM see |
| `results/phase4/feature_cost.csv` | seconds per feature group and dimension; every group uses only the sample's 50 × d evaluations |
| `results/phase4/feature_report.txt` | the report's summary (added while coding) |
| `results/phase4/problems_train_report.txt`, `results/phase4/problems_test_report.txt` | every training problem written out, and the test sets in summary only (added at your request, 2026-12-07) |
| `results/phase4/problems_test.csv` | the 720 MA-BBOB test problems |
| `results/phase4/problems_test_bbob.csv` | the 72 BBOB test problems, instance 2 |
| `results/phase4/features_test.csv`, `results/phase4/features_test_bbob.csv` | the 55 features of each test problem, from its one sample |
| `documents/planning/phase1/rules.md` | dated entries for your change and decisions 1 to 3 |
| `documents/context/phase4_context.md` | what was done, found and decided |

## Done when

- Your change and decisions 1 to 3 are in `rules.md`, and the project plan
  shows them.
- The folds are drawn. The training file holds the 1,440 training problems,
  and the test files the 720 MA-BBOB test problems and the 72 BBOB problems, all
  with the seeds and indices above, all passing the generator's checks, with
  no seed, index or problem shared between training and test.
- Every training problem has features from all 10 sample seeds, and every
  test problem from its one sample, with any failure recorded.
- The kept features and the cost of each group are listed, decided on the
  training problems only.
- All tests pass.

## Not in Phase 4

- Running the candidates on any problem: Phase 5, the training set first and
  the test set right after.
- Rule 8 (runs): decided before Phase 5, as before. Rule 17 (power check):
  right after Phase 5's training runs, before any test run.
- How the meta-learner and the LLM use the 10 samples of a training
  problem: decided in Phases 7 and 8. On a test problem a method gets one
  sample (rule 4).
- Your files in `practice/` stay as they are.

## Time

The project plan gives Phase 4 three to five days. The features take about
half an hour of computing; most of the work is the generator and its checks.
The aim is about three days, including the time you need for the decisions.

## Stop points

| Step | Ask before going on? |
|---|---|
| Your decisions 1 to 3 | done 2026-12-07 |
| Commit and push the `rules.md` entries, the project plan's changes and this plan | yes |
| Write the code and tests; make the training set, then the test set, on the branch | done 2026-12-07 |
| A feature group fails often, or costs far more than measured above | not reached: the level-set group failed on one problem only, and one sample alone costs what was measured; the full run took 68 minutes instead of half an hour (`phase4_context.md` §3, §5) |
| Merge the branch into `main` and push | done 2026-12-07, with your approval |
