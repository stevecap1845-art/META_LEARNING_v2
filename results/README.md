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

## Inherited (not evidence)

| Folder | What it is |
|---|---|
| `inherited/snapshot_2026-08-07/` | 60 files (1 JSON, 59 PNGs) found in `results/` when the repository was created. They come from at least two runs of earlier code with no seeds recorded, and every "final evaluation" in them ran PSO. They are kept for the record only; [`inherited/snapshot_2026-08-07/README.md`](inherited/snapshot_2026-08-07/README.md) gives the details. |
