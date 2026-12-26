# Phase 7 plan: the surrogate and the meta-learner

Drafted 2026-12-22 and decided on 2026-12-24. Phase 7 builds the
meta-learner of RQ1 and tries it on the training problems only. A surrogate
learns, from the 32 landscape features of rule 10, how well each of the 92
candidates does on a problem, and the meta-learner uses it to pick a
candidate for a problem it has never seen. Every check leaves one fold out
at a time (rule 7), so each prediction comes from models that never saw that
problem's family. As before, I write and test the code, and you run the one
longer job, under an hour on this computer.

## Goal

At the end of Phase 7:

- the surrogate, in a random forest (RF) and a Gaussian process (GP)
  version, trained four times, each time on three folds' training problems,
  with its predictions for every training problem of the fourth fold;
- the meta-learner's variants scored on those held-out problems as rule 11
  says, against Phase 6's SBS at the full budget and VBS;
- a check of whether the surrogate's uncertainty is higher where its pick is
  wrong, which RQ2b depends on;
- one backend and one variant chosen by the rule below, and frozen for
  Phase 10;
- defects D8 and D9 dealt with;
- `results/phase7/cv_results.json` and a report you can read.

## Decisions, 2026-12-24

| # | Decision | Answer | Where |
|---|---|---|---|
| 1 | How the surrogate is built | One model per candidate: 92 small models per fold, each learning one candidate's score from the 32 features. RF and GP are built the same way, so they compare fairly, and a GP stays practical at 1,080 problems per model | this plan; the project plan |
| 2 | Which of Phase 4's 10 feature samples per training problem the models learn from | The first sample of each problem, so the models learn with the same sampling noise a test problem's single sample has. The Phase 4 plan left this to Phases 7 and 8; Phase 8 decides it for the LLM | this plan |
| 3 | Which variants of the meta-learner to compare | All three in Design 4: the top pick; CMAES unless the gain is 0.25 or more; a race of the top 3, which is the project plan's "short search" in a form that fits the budget | this plan; the project plan |
| 4 | `EA_Designer` and defect D8 | A new small selector for the 92 candidates. `EA_Designer` stays as it is, unused by the study, and D8 is closed without a fix, as D7 was | this plan; the project plan |

The options weighed: for 1, one joint model fed the features plus a code for
the candidate, which could share what similar candidates have in common, but
a GP cannot fit its 99,360 rows, so only the RF could be tried; for 2, the
mean of the 10 samples, which is cleaner than any test problem's sample, or
all 10 as rows, too much for the GP, so RF and GP would learn from different
data; for 3, leaving out the race or the CMAES-unless variant; for 4,
rewriting `EA_Designer` into the selector, and its old tests with it.

Already settled, so not asked:

- The score to predict is rule 11's: a candidate's mean score over its 30
  runs at B − S, from `results/phase5/performance_train.csv`.
- Missing features follow rule 10's dated entry of 2026-12-21. Problem 163
  lacks 6 of the 32 kept features (its level-set ones); each is filled with
  the median over the training problems of its dimension that the model
  learns from.
- The dimension is not an input. Rule 10 lets the models see the 32 kept
  features only, and a check on 2026-12-22 found that the features alone
  tell the dimension of 99.7 to 100% of held-out problems, so it would add
  nothing.
- The GP sees each feature mapped to a normal shape by its rank
  (scikit-learn's quantile transform, fit on the problems the model learns
  from): 3 features have values more than 10 standard deviations from their
  mean, up to 24, which would swamp a GP. The RF uses the features as they
  are, since it only uses the order of each feature's values. The report
  repeats this check and the one on the dimension.
- Model settings, fixed now and never tuned. RF: 500 trees, at least 2
  problems per leaf, scikit-learn's other defaults, seed 42 as in the
  present code, one thread (D9); its uncertainty is the spread of the
  trees' predictions. GP: a constant times a Matérn kernel (ν = 2.5, one
  length scale), plus a white-noise term for the noise in the scores; 5
  restarts of its optimizer from seed 42; its uncertainty is the posterior
  standard deviation. Both uncertainties in score units (D9).
- How the choice is made, set before any result: the backend and variant
  with the lowest mean score over the 1,440 held-out training problems,
  which is also the largest share of the gap closed. If others are less than
  0.01 behind it, the simplest of them all is taken: any RF variant before
  any GP one, then the top pick, then CMAES-unless, then the race. The
  choice is frozen even if nothing beats the SBS; that is a result too.
- No new runs. Every score comes from Phase 5's stored runs, the race's
  included.

## Time

| Step | Time |
|---|---|
| Code and tests | about a day |
| The cross-validation: 4 folds × 92 candidates × 2 backends = 736 models | about 40 minutes on this computer, timed on 2026-12-24 with made-up data of the same size; you run it |
| The report: the variants scored | half a minute |

So Phase 7 takes about 2 days, well within the project plan's 1 to 2 weeks.
The job uses 8 processes, not the 23 of Phases 5 and 6: the Gaussian
processes wait for the computer's memory, so 23 get through 11% less work a
minute than 8.

## Where Phase 7 starts

- `results/phase5/performance_train.csv`: every candidate's score on every
  training problem, from 30 runs at B − S, none failed.
- `results/phase5/runs_train_part1.csv` to `runs_train_part4.csv`, on this
  computer only: each run's best f − f_opt after every 5% of its budget,
  which the race needs.
- `results/phase4/features_train.csv`: 10 feature samples per training
  problem; the 32 kept features are listed in `features_kept.json`.
- `results/phase6/performance_sbs_train.csv` and `baselines.json`: the SBS at
  B on every training problem (CMAES, for every fold), the VBS and random
  choice. The gap is 0.513.
- `aad/surrogate_model.py`: `SurrogateModel`, with RF and GP backends and
  defect D9. `aad/meta_learner.py`: `EA_Designer`, with defect D8.
  `aad/scoring.py`: `gap_closed` and `scaled_rank`.
- What Phase 6 found: CMAES is 0.25 or more behind the VBS on 23% of the
  training problems, most often in F4, F20, F3 and F22. So the
  meta-learner's job is mostly to spot those problems and switch. Elsewhere
  a switch can gain less than 0.25, and a wrong one can cost a lot: random
  choice averages −2.02, against −5.79 for CMAES at B.

## Design

1. Folds. For each fold k, the models learn from the other three folds'
   1,080 training problems and predict the 360 of fold k. Every training
   problem is predicted once, by models that never saw its family (rule 7).
2. The surrogate (decisions 1 and 2): for each candidate, a model from the
   32 features to the candidate's score, in an RF and a GP version with the
   settings above. For a held-out problem it gives each candidate's
   predicted score and its uncertainty. A held-out problem's features also
   come from its first sample, since a method gets one sample on a test
   problem (rule 4).
3. The meta-learner reads a problem's 92 predictions and picks. Its features
   cost S = 50 × d, so its pick runs with B − S, and its score on a problem
   is the stored Phase 5 score of the candidate it picked (rule 11). The
   feature sample's own points are not counted, for any method.
4. The variants (decision 3):
   - Top pick: the candidate with the lowest predicted score.
   - CMAES unless: the top pick only if its predicted score beats CMAES's
     (the SBS of every fold) by 0.25 or more, rule 14's smallest difference
     worth finding; otherwise CMAES, at B − S.
   - Race of the top 3: the three best-predicted candidates each run 5% of
     B − S, and the one with the lowest f − f_opt at that point carries on
     to the last 5% mark that keeps the whole within B. That is 90% of B − S
     in d = 10 and 20, and 85% in d = 5, where rounding puts the 90% mark
     one evaluation over B. A tie goes to the better-predicted candidate.
     Each race run starts exactly like the stored Phase 5 run of its
     candidate, problem and seed, so the race is scored exactly from the
     stored 5% marks, run by run with the same seeds. Its result in a run is
     the best point among everything it ran.
5. Scoring, for each backend and variant on the 1,440 held-out problems:
   the mean score; the share of the SBS-to-VBS gap closed, against the SBS
   at B; the mean scaled rank of the result among the 92 candidates' scores
   (rule 11; the race's result is ranked as one more entry); the share of
   problems 0.25 or more behind the VBS; and the number of families on which
   it beats the SBS. Overall, by fold, by dimension and by family. For
   description only, never for the choice: how often each variant ends 0.25
   or more better or worse than the SBS; and how well the surrogate
   predicts (its mean error, and the rank correlation between the predicted
   and the real scores of the 92 candidates on a problem), next to a
   prediction without features, each candidate's mean score over the
   problems the models learn from.
6. The uncertainty check (RQ2b; the project plan's task 3): for every
   held-out problem, the uncertainty of the top pick and whether the pick
   was wrong, meaning 0.25 or more behind the VBS. How well the uncertainty
   tells wrong picks from right ones: the area under the ROC curve, with a
   bootstrap 95% interval over families (2,000 draws, seed 7), and the mean
   loss in each quarter of uncertainty. Described, not tested; Phase 9
   builds on it.
7. D9: `predict_with_uncertainty` gives the spread in score units; the RF
   runs on one thread with a fixed seed, so two fits predict exactly alike;
   the GP's optimizer gets a fixed seed. A test for each.
8. D8 (decision 4): the study's selector never treats a prediction as a
   measured result, and its per-candidate models make the features count.
9. Freezing. The chosen backend and variant are frozen as code, settings
   and seeds at Phase 7's closing commit, together with the stored held-out
   predictions. The fitted models are not kept: the chosen backend's 368
   would take about 8 GB (RF) or 3.5 GB (GP). Phase 10 fits each fold's
   models again, first checks that they give Phase 7's stored predictions
   exactly, and then predicts that fold's test problems.

## Tasks

1. Your decisions 1 to 4: done 2026-12-24.
2. Code and tests: D9 fixed in `aad/surrogate_model.py`; the selector,
   `aad/selector.py`; `scripts/phase7_cv.py` with two commands, `cv` and
   `report`; and `tests/test_phase7.py`: done 2026-12-24. Then, with your
   approval, the plan and the code are committed, so git shows that the
   choice rule came before any result.
3. You run the cross-validation: one command, on this computer, which has
   Phase 5's run files: done 2026-12-24.
4. You run the report, and we look at it together; the choice follows the
   rule above: done 2026-12-26, the result kept as it is.
5. Close: commit, merge into `main` and push, with your approval: done
   2026-12-26.

## Outputs

| File | What it is | In git? |
|---|---|---|
| `results/phase7/cv_predictions.csv` | for every held-out training problem and candidate, each backend's predicted score and uncertainty | yes |
| `results/phase7/cv_results.json` | each backend and variant scored, overall and by fold, dimension and family; the uncertainty check; the choice, with its settings and seeds | yes |
| `results/phase7/cv_report.txt` | the same in words and tables, to read | yes |
| `results/phase7/*.log` | the job's progress | no |
| `documents/context/phase7_context.md` | what was done, found and decided | yes |

## Done when

- D9 is fixed, with tests, and D8 is dealt with as decision 4 says.
- The RF and GP surrogates are evaluated by leaving one fold out at a time
  on the 1,440 training problems, and each variant is scored as rule 11
  says.
- The uncertainty check is done.
- One backend and one variant are chosen by the rule above, with the
  evidence in `cv_results.json` and the report, and frozen as Design 9
  says.
- All tests pass.

## Not in Phase 7

- Anything about the test problems: their features, predictions and results
  wait for Phase 10.
- The LLM (Phase 8) and the combination (Phase 9). The stored held-out
  predictions let Phase 9 score the LLM's picks with the surrogate (RQ2a).
- New runs, and tuning the model settings.

## Stop points

| Step | Ask before going on? |
|---|---|
| Your decisions 1 to 4 | done 2026-12-24 |
| Write the code and tests, on the branch `phase7-surrogate` | no; done 2026-12-24 |
| Commit the plan and the code, before any result exists | yes; approved 2026-12-24 |
| You run the cross-validation | done 2026-12-24 |
| We look at the report together | yes; done 2026-12-26 |
| Commit, merge into `main` and push | yes; approved 2026-12-26 |
