# Phase 7 context: the surrogate and the meta-learner

Plan: [../planning/phase7/phase7_plan.md](../planning/phase7/phase7_plan.md).
Rules: [../planning/phase1/rules.md](../planning/phase1/rules.md).
Results: `results/phase7/`, none yet.
Status: the code is written and tested on the branch `phase7-surrogate` (cut
from `main` at `aeb6379`). No model has been trained on the study's data. The
owner runs the cross-validation next (§4).

## 1. Timeline

| Date | What |
|---|---|
| 2026-12-22 | Phase 7 plan drafted |
| 2026-12-24 | The four decisions taken, all as recommended, and the plan approved: one surrogate model per candidate; the first of each training problem's 10 feature samples; three variants of the meta-learner; a new small selector, with `EA_Designer` unused and D8 closed without a fix |
| 2026-12-24 | Code written and tested (§2, §3); D9 fixed. 222 tests pass |
| 2026-12-24 | The plan and the code committed on the branch, before any result exists |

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
