# Phase 2 context: code foundations

Plan: [../planning/phase2/phase2_plan.md](../planning/phase2/phase2_plan.md).
Rules: [../planning/phase1/rules.md](../planning/phase1/rules.md).
Results: [`results/phase2/`](../../results/phase2/).
Status: closed on 2026-12-05, when the branch `phase2-code-foundations` (cut
from `main` at `06430e3`) was merged into `main` and pushed with the owner's
approval (§8).

## 1. Timeline

| Date | What |
|---|---|
| 2026-12-05 | Phase 2 plan drafted; rules 4 and 12 decided, all as proposed, and added to `rules.md` as dated entries; committed and pushed on `main` (`06430e3`) |
| 2026-12-05 | Branch `phase2-code-foundations` created; pycma installed and tried (§2, §3) |
| 2026-12-05 | The owner committed the pycma pin and this record (`00a1773`) and the practice script `practice/budget_test.py` (`b635836`), and pushed the branch |
| 2026-12-05 | New modules and defect fixes written (§4, §5); candidate check run (§6); tests passed three times (§7) |
| 2026-12-05 | SA's points outside the box left as mealpy makes them (owner's decision); everything committed, merged into `main` and pushed, closing Phase 2 (§8) |

## 2. pycma installed, 2026-12-05

With the owner's approval, `cma` 4.6.0 was installed into `.venv` with
`pip install --no-deps cma==4.6.0`, so pip downloaded only that package: the
wheel `cma-4.6.0-py3-none-any.whl`, 357 kB, from PyPI. Its only required
dependency, numpy, was already installed (2.4.6). `cma==4.6.0` is pinned in
`requirements.txt`. Afterwards `pip check` found no broken requirements, and
`pip freeze` equals `requirements.txt` exactly (60 pins).

## 3. First trial of pycma, 2026-12-05

A short scratch script, run before any Phase 2 code, checked what the plan
assumes about pycma:

- Default population: 8, 10 and 12 in d = 5, 10 and 20, as rule 4 states.
- With IPOP restarts (`restarts=1000, incpopsize=2`), the start point drawn
  uniformly in [−4, 4]^d from the seed, step size 2 and bounds [−5, 5],
  CMA-ES used its whole budget on ioh's F1 and F15 in d = 5 (10,000
  evaluations) and on F15 in d = 20 (40,000). An exception raised by the
  objective at the budget stopped `cma.fmin` cleanly, so the planned counter
  works with pycma as it does with mealpy.
- Two runs with the same seed gave identical results in all three cases.
- One seed only, so not a result: on F15 in d = 20 it reached f − f_opt =
  8.75, while SHADE's best in the 30 practice runs was 30.2.

## 4. Code written, 2026-12-05

New modules:

| Module | What it does | Rules |
|---|---|---|
| `aad/seeds.py` | the seed ranges, `run_seed(p, r)` = 1,000,000 + 1,000 × p + r, and `check_ranges()` | 9 |
| `aad/budget.py` | `EvaluationCounter`: wraps an ioh problem, counts every call, raises `Budget` at the budget, raises `NonFiniteValue` on NaN or infinity, keeps the best fitness value, f − f_opt, the best f − f_opt after every 5% of the budget (after evaluation ⌈B × k / 20⌉, k = 1 to 20) and the number of points outside the box | 4, 12 |
| `aad/candidates.py` | the 92 candidates as data, mealpy settings changed from the defaults (only DE's `wf` = 0.5), each algorithm's evaluations per generation, and the generation count ⌈(B − population) ÷ evaluations per generation⌉ | 1, 2, 4 |
| `aad/pycma_algorithm.py` | pycma's `fmin2` with IPOP restarts (`incpopsize=2`); every start and restart draws its start point uniformly in [−4, 4]^d from a generator seeded with the run's seed, as pycma's documentation recommends for restarts | 1, 2, 4 |
| `aad/runner.py` | `run_candidate(candidate, problem, budget, seed)`: seeds Python's and numpy's global generators, builds the candidate, runs it inside the counter, and returns one record; any error becomes a recorded failure | 4, 9, 12 |
| `aad/scoring.py` | run score log10(max(f − f_opt, 1e-8)); run scores of one problem with failed runs given the worst score that did not fail; candidate and random-choice scores; the share of the gap closed; the scaled rank | 11, 12 |
| `aad/features.py`, `scripts/pflacco_worker.py` | the pflacco bridge: a scrambled Sobol sample of 50 × d points; the worker, run with `.venv-pflacco`'s Python, scales f to [0, 1] and computes the 7 groups | 10 |

Changes to existing code:

| File | Change | Defect |
|---|---|---|
| `aad/evolutionary_algorithm.py` | `build_algorithm` raises ValueError when `algorithm` is missing, and builds pycma's CMA-ES for `"CMAES"` | D1 |
| `aad/mealpy_algorithms.py` | `MealpyAlgorithm` takes `seed` (passed to `solve`) and `settings` (passed to the mealpy class) | D5, D16 |
| `aad/config_space.py` | `EA_CONFIG_SPACE` names its algorithm, `"ea"`; mealpy's CMA_ES leaves the extended space's list | D3, rule 1 |
| `aad/meta_learner.py` | `EA_Designer.evaluate_candidate` builds through `build_algorithm` | D2 |
| `aad/llm_designer.py` | the rule-based proposal names the EA, whose operators it chooses | D3 |
| `aad/evaluation.py` | a run that raises or returns NaN is recorded in `failures` and the other runs go on; results carry `n_failures`; `compare_configs` ranks by the mean, not the best run; the unused import is gone | D10 |
| `aad/problems.py` | the home-made BBOB classes are marked as test and demo code | D12 |
| `tests/test_aad.py` | the `EvaluationFramework` tests name the EA (required since D1); the GP test is seeded | D1, D13 |

D6, D15 and D17 are covered by the counter and the generation counts. The new
tests are in `tests/test_phase2.py`.

## 5. Where the code differs from the plan

- `EvaluationFramework` was fixed where it stands instead of being rebuilt on
  the runner. It serves the home-made problems, which have no known optimum,
  so rule 11's score cannot be computed for them, and the study does not use
  it: Phases 3 and 5 call the runner directly.
- For D3, the plan had the designers default to the extended space. Instead
  `EA_CONFIG_SPACE` itself now names `"ea"`, so the default space names the
  algorithm without changing what the designers do; Phases 7 and 8 rework
  them around the 92 candidates.
- The algorithms see the fitness value f(x) itself, the usual black-box
  setting, as in COCO, and the counter records f − f_opt beside it. The
  practice runs handed them f − f_opt instead. Algorithms that only compare
  values or use their differences, as SHADE and mealpy's roulette selection
  (used by ABC) do, give the same runs either way up to rounding; the other
  candidates were not checked for this.
- Noted for Phase 8: `LLMDesigner._llm_proposal` asks the LLM for a fixed list
  of keys without `algorithm`, so with `EA_CONFIG_SPACE` naming the
  algorithm its answers would fail validation and fall back to the rule-based
  proposal. Phase 8 rewrites this call anyway (D4).

## 6. Candidate check, 2026-12-05

`scripts/phase2_candidate_check.py` ran every one of the 92 candidates on
ioh's F1 and F15 (instance 1) in d = 5 and 20, at the full budget of
2,000 × d, twice with the same seed: 368 cases, 736 runs, 34.5 CPU minutes,
2.4 minutes on 15 workers (`results/phase2/candidate_check.csv` and `.txt`).

| Check | Result |
|---|---|
| Used exactly its budget | 368 of 368 |
| Repeated exactly with the same seed | 368 of 368 |
| No failure | 368 of 368 |
| No point evaluated outside [−5, 5]^d | 366 of 368: SA in d = 20 evaluated 13 points outside on F1 and 7 on F15, of 40,000 each |

pycma's CMA-ES restarted 2 to 3 times per run. The slowest candidate is SMA,
up to 23 seconds for one run at d = 20.

SA's points outside the box come from mealpy, not from the new code:
mealpy's `OriginalSA` makes a new point by adding a random step to the
current one and does not move it back inside the bounds
(`mealpy/physics_based/SA.py:73`), while mealpy's other algorithms do. BBOB
functions are defined outside the box too, and several add a penalty there
(F21, Gallagher's 101 peaks, for one). On 2026-12-05 the owner decided to
leave SA as mealpy implements it: such points are evaluated as they are and
counted, and the counter records how many there are (`rules.md`, dated
entry for rule 4).

## 7. Tests, 2026-12-05

The full suite, 118 tests (the 54 from Phase 0 and 64 new ones), passed in
three runs out of three, with no warnings (`results/phase2/test_report.txt`).
The new tests also measured each mealpy algorithm's evaluations per
generation at populations 20, 50 and 100: every fixed rate matched rule 4's
exactly, and HHO's stayed between the assumed 1.7 populations and 2.
`pip freeze` of `.venv` equals `requirements.txt`
(`results/phase2/venv_main_freeze.txt`).

## 8. Closing, 2026-12-05

With the owner's approval the work was committed on the branch, merged into
`main` and pushed, which closed Phase 2. Decided on the way: SA's few points
outside [−5, 5]^d (§6) are left as mealpy makes them. Nothing is open. Phase
3 starts with rules 13 (screening) and 17 (power check), decided before any
screening run.
