# Phase 7 context: the surrogate and the meta-learner

Plan: [../planning/phase7/phase7_plan.md](../planning/phase7/phase7_plan.md).
Rules: [../planning/phase1/rules.md](../planning/phase1/rules.md).
Results: [`results/phase7/`](../../results/phase7/).
Status: closed on 2026-12-26. The work was done on the branch
`phase7-surrogate` (cut from `main` at `aeb6379`) and merged into `main`.
The cross-validation was run by the owner (§5). The plan's rule chooses the
Gaussian process with SBS unless, which ends level with the SBS (§6).

## 1. Timeline

| Date | What |
|---|---|
| 2026-12-22 | Phase 7 plan drafted |
| 2026-12-24 | The four decisions taken, all as recommended, and the plan approved: one surrogate model per candidate; the first of each training problem's 10 feature samples; three variants of the meta-learner; a new small selector, with `EA_Designer` unused and D8 closed without a fix |
| 2026-12-24 | Code written and tested (§2, §3); D9 fixed. 222 tests pass |
| 2026-12-24 | The plan and the code committed on the branch (`bf9ea01`), before any result existed |
| 2026-12-24 | The cross-validation and the report, by the owner on this computer (§5) |
| 2026-12-24 | The report checked and read (§5, §6): the rule chooses the Gaussian process with SBS unless; it closes −3% of the gap |
| 2026-12-26 | The owner keeps the result as it is. Phase 7 closed: committed, merged into `main` and pushed (§8) |

## 2. Code written, 2026-12-24

| File | What it does |
|---|---|
| `aad/surrogate_model.py` | D9 fixed: the uncertainty comes back in score units; the random forest runs on one thread and the Gaussian process's optimizer starts from a fixed seed, so two fits predict exactly alike. The plan's settings: 500 trees on the features as they are; for the Gaussian process, each feature's ranks mapped to a normal shape and a noise term in the kernel |
| `aad/selector.py` | The study's meta-learner. The three variants (top pick, SBS unless, race), how far the race's winner runs, and the filling of a missing feature (rule 10, entry of 2026-12-21) |
| `scripts/phase7_cv.py` | `cv`: 736 models, one per backend, fold and candidate, each learning from the other three folds' 1,080 training problems and predicting its own fold's 360. Every finished model is kept at once in `cv_models.jsonl`, so a stopped job carries on with the same command; at the end the predictions go to `cv_predictions.csv` in full precision and that file is removed. `report`: the three variants with both backends scored as rule 11 says, the race from the 5% marks of Phase 5's stored runs, the surrogate's own accuracy, the uncertainty check, and the choice by the plan's rule |
| `tests/test_phase7.py` | 35 tests: D9 and the plan's settings (these 7 fail on the old surrogate); the three variants and their ties; a run stopped at a mark standing where the stored run stood; the missing features filled from the model's own training problems; no model learning from its own fold; a stopped job ending with the same numbers; the scores, the choice, the uncertainty check and the accuracy by hand; and the report end to end on a small made-up study, against the same figures worked out the long way |
| `tests/test_aad.py` | The made-up data of `test_gp_fit_predict` changed (seed 1 for 0): with the noise term, the old data made the fit warn |
| `.gitignore` | `results/phase7/*.log` and `cv_models.jsonl` stay out of git |

## 3. Checks, 2026-12-24

All in a scratch folder, never in `results/phase7/`, with made-up scores or
made-up predictions:

- The race can be scored from Phase 5's stored runs: each of the 92
  candidates, stopped at 5%, 85% and 90% of B − S (d = 5, F3 and F8, 552
  stopped runs), had found exactly what its whole run had found by then.
- `cv` on 240 made-up problems, three times: straight through on 12 workers;
  killed after 18 seconds and carried on with 7; and on 8. The three
  prediction files are the same, byte for byte.
- `report` on the real scores with made-up predictions takes half a minute.
  Its figures for the SBS (at B and at B − S), the VBS and random choice
  equal those of `results/phase6/baselines.json` in all 32 groups. 48 of its
  races, worked out again from the raw run files by a separate script, came
  out the same.
- These tries found two faults, both fixed. The rank correlation was
  undefined, because on problem 163 (F5 alone, d = 5) all 92 candidates
  reach the optimum and there is no order to predict; that problem is left
  out of it. And each worker process took 1.6 GB of memory before doing
  anything, since numpy's library sets memory aside for 24 threads: with 23
  workers, 0.9 GB of this computer's 15.7 GB was left. Limited to one
  thread, a worker takes 0.15 GB, and 0.27 GB at its peak.
- More workers do not help, because the Gaussian processes wait for the
  memory: 8 workers make 18.1 steps of the fitting a second, 12 make 17.6,
  16 make 16.9 and 23 make 16.1. The job uses 8, about 1.5 GB in all. At the
  real size, 8 fits at once took 46 s each, so the 368 Gaussian processes
  need about 35 minutes and the forests 2 or 3.
- pandas' usual way of reading numbers gets the last digit wrong in about
  half of the stored values. The report reads them exactly, since the race
  compares them.

## 4. How to run Phase 7

On this computer, which has Phase 5's training run files. Open PowerShell in
the project folder (type `powershell` in File Explorer's address bar there).
Keep the computer plugged in and leave the window open; Ctrl+C stops the job,
and the same command carries on.

1. The cross-validation, about 40 minutes:

       .venv\Scripts\python.exe scripts\phase7_cv.py cv

   Progress shows in the window every 5 minutes and goes to
   `results\phase7\cv.log`. It ends with "written: cv_predictions.csv".
   `ConvergenceWarning` lines at the end count the Gaussian processes whose
   optimizer stopped at the limit of a setting; their predictions are used
   as they are.

2. The report, half a minute:

       .venv\Scripts\python.exe scripts\phase7_cv.py report

   `results\phase7\cv_report.txt` is the report to read. It opens with the
   choice of one backend and one variant.

## 5. The cross-validation and its checks, 2026-12-24

The owner ran `cv` on this computer (PC032, 8 workers) from 17:25 to 17:59,
in one go, and then `report`. All 736 models were fitted
(`results/phase7/cv.log`).

- `ConvergenceWarning` came up in 17 of the 368 Gaussian processes; the log
  does not say which. A fit that failed outright would predict the same
  score for every problem, and none of the 368 does: the smallest spread
  over a model's 360 held-out problems is a standard deviation of 0.36.
- The figures for the top pick and SBS unless, the surrogate's accuracy and
  the ROC areas came out the same from a separate script that reads
  `cv_predictions.csv` and Phase 5's scores and uses none of the project's
  code. 48 races, worked out again from the raw run files by another script,
  were the same too.
- Four of the models, two of each backend and one from each fold, fitted
  again in a new process, gave exactly the stored numbers. Phase 10 fits the
  models again, so it depends on this.
- Features and scores are lined up. 92 random forests that had seen every
  family, with a quarter of each family's problems held out, had a mean
  error of 1.05, against 1.64 without features, and SBS unless then closed
  24% of the gap on those 360 problems. So the features do help when the
  families are known. This was a check in a scratch folder and had no part
  in the choice; if the write-up is to use the comparison, it has to be run
  in full and stored first.
- 222 tests pass.

## 6. What the held-out problems show, 2026-12-24

From `results/phase7/cv_report.txt`, over all 1,440 training problems, each
predicted by models that never saw its family:

| | Mean score | Gap closed | Scaled rank | 0.25 or more behind the VBS | Families better / worse than the SBS |
|---|---|---|---|---|---|
| SBS at B (CMAES) | −5.790 | 0% | 0.083 | 23% | |
| SBS at B − S | −5.772 | −4% | 0.081 | 23% | 0 / 23 |
| RF, top pick | −5.583 | −40% | 0.087 | 38% | 4 / 20 |
| RF, SBS unless | −5.643 | −29% | 0.085 | 34% | 4 / 20 |
| RF, race | −5.490 | −59% | 0.088 | 44% | 5 / 19 |
| GP, top pick | −5.742 | −9% | 0.071 | 31% | 6 / 17 |
| **GP, SBS unless** | −5.774 | −3% | 0.071 | 29% | 5 / 18 |
| GP, race | −5.624 | −32% | 0.075 | 40% | 5 / 18 |
| VBS | −6.303 | 100% | 0.026 | 0% | 20 / 3 |

The plan's rule chooses the Gaussian process with SBS unless. It has the
lowest mean score, and the next option is 0.032 behind, more than the 0.01
within which a simpler one would be taken.

For RQ1:

- The chosen meta-learner ends level with the SBS. Its switches away from
  CMAES win 39% of the gap and lose 38%, and paying for the feature sample
  costs 4%. Its mean scaled rank is a little better than the SBS's (0.071
  against 0.083). In the median family its score is 0.075 worse, with a 95%
  interval over families of 0.001 to 0.154, inside rule 14's ±0.25.
- It leaves CMAES on 479 of the 1,440 problems (33%). Of these switches 22%
  end 0.25 or more better than CMAES at the same budget, and 35% as much
  worse. CMAES is 0.25 or more behind the VBS on 336 problems, and the
  meta-learner switches on half of them.
- It closes 23% of the gap in d = 5, 2% in d = 10 and −45% in d = 20.
- The gains are in F3 (−3.90 to −5.62), F4 (−1.80 to −2.84), F22 and F20.
  The largest losses are in F24 (−3.90 to −2.93), F8 (−6.67 to −5.73) and
  F17 (−6.70 to −6.23).
- F24 and F8 look, by their features, like families where another algorithm
  does beat CMAES. Of the 10 training problems nearest to each F24 problem,
  25.5% come from F4 or F22, and for F8 28.7% come from F20 or F22; an even
  spread over the 18 families the models learned from would give 11.1%.
- Cenikj et al. found the same with several kinds of features, ELA ones
  among them: on problems unlike the training ones, no feature-based method
  they tried beat the SBS [cenikj2025wall].
- Phase 10 also tests on families the models never saw (rule 7), so a
  result close to this one is to be expected there.

For RQ2, which Phase 9 takes up:

- RQ2b needs the surrogate to be more uncertain where its pick is wrong, and
  it is not. With the GP the top pick is wrong on 47% of the problems in the
  least uncertain quarter and on 20% in the most uncertain, the reverse of
  what is needed (ROC area 0.356, 95% interval 0.302 to 0.421). The RF's
  uncertainty does no better than chance (0.522, 0.444 to 0.602).
- RQ2a has the surrogate score the LLM's suggestions. Its predictions are
  closer to the real scores than each candidate's mean score, which uses no
  features (a mean error of 1.52 for the GP and 1.55 for the RF, against
  1.77), but they put the 92 candidates in no better order (rank agreement
  0.809 for the GP, 0.793 for the RF, 0.809 without features).
- The race is the worst variant with both backends, and Phase 9's third
  variant is also a race. Two thirds of what the GP's race loses against
  its top pick is lost on F11, where CMAES is in the race on all 60 problems
  but leads after 5% of the budget in only 42% of the runs.

The figures on the switches, the median family, the nearest problems and F11
are not in the report. They were worked out from `cv_results.json`, Phase
4's features and Phase 5's scores after the result was known, and they
decided nothing.

## 7. Could it do better? A quick look, 2026-12-24

After the result the owner asked whether the meta-learner can be improved.
Five ideas were tried in a scratch folder on the stored predictions and
Phase 5's stored runs. Where an idea has a setting, each fold's was chosen
on the held-out problems of the other three folds. The intervals come from
drawing the 24 families again.

| Idea | Gap closed | 95% interval |
|---|---|---|
| as chosen by the rule: GP, SBS unless, a gain of 0.25 | −3.1% | −77% to 27% |
| a stricter switch (0.5 was chosen in every fold) | 5.7% | −48% to 30% |
| the mean of the GP's and the RF's predictions (0.5 in every fold) | 2.7% | −56% to 28% |
| only CMAES and a few of the next best to choose from (5 in every fold) | 6.5% | −67% to 37% |
| forests that predict the gain over CMAES itself, for 5 algorithms | −3.1% | −70% to 29% |
| where the predicted gain is 0.5 or more, CMAES and the other algorithm each run half the budget (chosen in every fold) | 7.0% | −21% to 17% |

The best of them has a mean score 0.05 better than the chosen version, which
is small next to the spread between families, so none of these gains can be
told from chance. Sharing the budget with the next best algorithm on every
problem, which needs no features, closes −37% at best.

This is not a result: nothing was stored, and the choice of §6 stands. If the
write-up reports it, it has to be run again and stored. Phase 9 can take up
the last idea, since its third variant also shares the budget between two
recommendations.

## 8. Closing, 2026-12-26

The owner kept the result as it is. With their approval the work was
committed on the branch, merged into `main` and pushed, which closed
Phase 7. Every item under the plan's "Done when" holds:

- D9 is fixed, with tests. D8 is closed without a fix, since the study uses
  the new selector and leaves `EA_Designer` unused.
- The random forest and the Gaussian process are evaluated by leaving one
  fold out at a time on the 1,440 training problems, and the three variants
  are scored with each of them as rule 11 says.
- The uncertainty check is done: the surrogate's uncertainty does not show
  which of its picks are wrong (§6).
- The plan's rule chooses the Gaussian process with SBS unless. The evidence
  is in `cv_results.json` and `cv_report.txt`.
- That choice is frozen with the closing commit: the code in
  `aad/surrogate_model.py` and `aad/selector.py`; the settings, seeds and
  library versions in `cv_results.json`; and the held-out predictions in
  `cv_predictions.csv`.
- 222 tests pass.

For Phase 10: it fits each fold's 92 Gaussian processes again and first
checks that they give the stored predictions exactly. An exact repeat has
been checked on this computer only (PC032, §5), so the safe place to fit
them is here, with the same library versions.

For the write-up: the method and the choice rule were committed (`bf9ea01`)
before any result existed, and nothing was changed after it. The five ideas
of §7 came after the result and are not part of the method.

For Phases 8 and 9: Phase 8 still has to decide which of a training
problem's 10 feature samples the LLM sees, since the plan's decision 2
covers the surrogate only. Phase 9's plan has to allow for two findings of
§6: the surrogate's uncertainty cannot tell when to doubt a pick, and the
race was the worst variant.
