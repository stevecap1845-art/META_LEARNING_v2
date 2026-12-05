# Phase 2 plan: code foundations

Drafted 2026-12-05 for review. Phase 2 makes the code able to run the study
fairly, under the rules in [../phase1/rules.md](../phase1/rules.md). Every
change comes with a test. It runs only small test problems and produces no
study data.

## Goal

At the end of Phase 2, one function call runs any of the 92 candidates on an
ioh problem, with exactly its budget and a given seed, and returns one record:
the best fitness value, f − f_opt, the evaluations used, the best value at
every 5% of the budget, the time, and any failure. The same call with the same
seed gives the same record. Two helpers sit beside it: the bridge that
computes pflacco features in `.venv-pflacco`, and the scoring of rule 11.

## Where Phase 2 starts

The rules it implements: 1 (92 candidates), 2 (fixed settings), 3 (2,000 × d
evaluations), 9 (seeds), 10 (features) and 11 (score). Rules 4 and 12 were
deferred to the start of this phase and are decided first (below).

The defects Phase 0 sent here:

| Defect | What it is | What Phase 2 does |
|---|---|---|
| D1 | A configuration with no `algorithm` key builds PSO (`aad/evolutionary_algorithm.py:221`) | an error instead of a silent PSO |
| D2 | `EA_Designer` always runs the EA (`aad/meta_learner.py:118`) | it builds through `build_algorithm` |
| D3 | The designers default to a configuration space with no `algorithm` key | they default to the space that names the algorithm; their rework around the 92 candidates is Phase 7's and 8's |
| D5 | No seeds; mealpy never repeats; mealpy's SHADE also uses numpy's global generator | seeds passed to every algorithm, global generators reset before every run (rule 9) |
| D6 | No evaluation budget: 30 to 420 evaluations for the same settings | the counter of rule 4 |
| D10 | `EvaluationFramework` reports the best of its runs, ignores NaN, and one exception stops everything (`aad/evaluation.py:99`) | built on the runner: mean score, failures recorded and counted |
| D12 | 16 of the 24 home-made BBOB classes are wrong | the study uses ioh only; the classes are marked as test and demo code |
| D13 | `test_gp_fit_predict` is unseeded; 30 of 53 public names untested | every change comes with a test; the GP test gets a seed |
| D15 | An algorithm can report a best worse than the best point it evaluated | the result comes from the counter, never from the algorithm |
| D16 | Settings: DE's F = 0.1, SA ignores its population | rule 2's settings passed to mealpy |
| D17 | Evaluations per generation differ, and several algorithms plan on the generation count | generations set from the budget (rule 4) |

What the practice runs already showed works (`practice/budget_test.py`):

- a counting wrapper around the objective that raises an exception at the
  budget stopped 2,700 of 2,700 runs at exactly their budget, even in the
  middle of a generation;
- a seed passed to mealpy plus a reset of the global generators made 45 of 45
  randomly chosen reruns identical;
- running pflacco through `.venv-pflacco`'s Python gave identical features
  when computed twice.

Phase 2 turns these into tested modules. Both algorithm classes already
evaluate through `problem.evaluate` (`aad/evolutionary_algorithm.py:143` and
`:170`, `aad/mealpy_algorithms.py:267`), so one wrapper around the problem
enforces the budget for the `ea` and for mealpy alike, and pycma's CMA-ES gets
the same wrapper.

## Decisions, taken 2026-12-05

You accepted every proposal below on 2026-12-05. `rules.md` records them as
dated entries.

### Rule 4: how the budget is counted

Item by item. It is the Phase 1 plan's proposal for rule 4, with the exact
numbers code needs added (items d, f and i).

| Item | Decision |
|---|---|
| a. What counts | every call of the objective: the feature sample, any trial runs and the final run (already fixed by research gap condition 3) |
| b. Feature-based methods | S = 50 × d evaluations go to the feature sample and B − S to the run of the chosen candidate. The SBS uses no features, so its run gets all of B. The Phase 5 dataset is run at B − S, so a method's score is read from it directly; only the SBS needs extra runs at B |
| c. Where a run stops | at its last allowed evaluation, even in the middle of a generation; no call beyond the budget is made |
| d. Generations | set from the budget: generations = ⌈(budget − first population's evaluations) ÷ evaluations per generation⌉, so the run always reaches its budget and the counter stops it there. Per generation, from the Phase 0 audit: one population for the `ea` and most mealpy algorithms, two for ABC, one population plus one evaluation for EO, one evaluation for SA, and for HHO, whose count varies between 1.7 and 1.9 populations, the lower 1.7. Phase 2 measures every candidate again |
| e. A run's result | the best value among the points it evaluated, kept by the counter, with that point's fitness value f(x); never the algorithm's own report |
| f. What a run records | candidate, problem, seed, budget, evaluations used, best fitness, f − f_opt, the best f − f_opt at every 5% of the budget (20 checkpoints), time, restarts (pycma) and failure |
| g. The feature sample | not reused as a first population |
| h. A candidate that stops early | restarted until the budget is used. Only pycma's CMA-ES stops early; its own restarts double the population each time (IPOP) |
| i. pycma's settings | start point drawn uniformly in [−4, 4]^d from the run's seed, initial step size 2, bounds [−5, 5], pycma's defaults otherwise (population 8, 10 and 12 in d = 5, 10 and 20) |

Alternatives discussed in Phase 1: reuse the feature sample as a first
population; leave the sample out of the budget (breaks research gap
condition 3); let pycma stop early and leave the rest of its budget unused.

### Rule 12: failed runs and invalid answers

| Item | Decision |
|---|---|
| a. A failed run | a run that raises an error or produces a non-finite value is recorded as a failure with its error message, and the runner goes on with the next run |
| b. Its score | the worst score among the runs on that problem that did not fail |
| c. Reports | every report counts failures per candidate |
| d. An invalid LLM answer | an answer that names no valid candidate, or a call that fails, is recorded as invalid and scored as random choice: the mean score of all candidates on the problem. It is never replaced by another method's pick, and the invalid rate is reported |

Alternatives discussed in Phase 1: leave failed runs out, or run them again
with a new seed. Both hide how unreliable a candidate is.

## Design

Recommendation: keep the existing algorithm classes and add small modules
around them, instead of rewriting the algorithm layer.

New modules:

| Module | What it holds | Rule |
|---|---|---|
| `aad/seeds.py` | the seed ranges, the run seed 1,000,000 + 1,000 × p + r, and a check that the ranges never overlap | 9 |
| `aad/budget.py` | `Budget`, the exception raised at the budget; `EvaluationCounter`, which wraps an ioh problem, counts every call, stops the run at its budget and keeps the best f − f_opt, its fitness and the checkpoints | 4 |
| `aad/candidates.py` | the 92 candidates as data (id, algorithm, population, settings) and each one's generations for a given budget | 1, 2, 4d |
| `aad/pycma_algorithm.py` | CMA-ES through pycma with rule 4i's settings and IPOP restarts, behind the same `run(problem)` as the other classes | 1, 4h, 4i |
| `aad/runner.py` | `run_candidate(candidate, problem, budget, seed)`: resets the global generators, builds the algorithm, runs it inside the counter, catches the budget exception and failures, returns the record of rule 4f | 4, 9, 12 |
| `aad/scoring.py` | run score log10(max(f − f_opt, 1e-8)), candidate score, differences, the share of the SBS-to-VBS gap closed, the scaled rank | 11 |
| `aad/features.py` and `scripts/pflacco_worker.py` | the bridge: the main side writes the Sobol sample and its values, calls the worker with `.venv-pflacco`'s Python, and reads the 7 groups back. The worker is a standalone script that imports only pflacco, numpy and pandas, because `aad` needs packages `.venv-pflacco` does not have | 10 |

Changes to existing code:

- `MealpyAlgorithm` takes a seed and the settings of rule 2 (DE's F = 0.5)
  and passes the seed to `solve` (D5, D16).
- `build_algorithm` raises an error when `algorithm` is missing (D1).
- `EA_Designer` builds through `build_algorithm` (D2); `EA_Designer` and
  `LLMDesigner` default to the space that names the algorithm, from which
  mealpy's CMA_ES is removed (D3, rule 1).
- `EvaluationFramework` runs through the runner, reports the mean score of
  rule 11 and counts failures, and a failing run no longer stops it (D10). Its
  unused import goes.
- The home-made BBOB classes in `aad/problems.py` say they are for tests and
  demos only (D12).

The study's problems come from ioh (rule 6 is decided before Phase 4). The
counter works for any ioh problem, plain BBOB now and MA-BBOB later. The
seeded problem generator is Phase 4's.

## Tasks

1. Decide rules 4 and 12 and add them to `rules.md` as dated entries.
2. Install pycma: `cma` 4.6.0 from PyPI (one 0.36 MB wheel, needs only
   numpy), pinned in `requirements.txt`; `pip check` clean and `pip freeze`
   equal to the pins, as in Phase 0.
3. Work on a branch, `phase2-code-foundations`, cut from `main`.
4. `aad/seeds.py`, with tests.
5. `aad/budget.py`, with tests: the exact count, the stop in the middle of a
   generation, the best value and its fitness, the checkpoints.
6. `aad/candidates.py`, with tests: 92 candidates, no mealpy CMA_ES, DE with
   F = 0.5, SA once with population 2, the generation formula.
7. `aad/pycma_algorithm.py`, with tests: restarts until the budget is used,
   bounds kept, repeatable with the same seed.
8. `MealpyAlgorithm` and `build_algorithm` changes, with tests.
9. `aad/runner.py`, with tests: a problem that raises, or returns NaN, gives a
   failure record and the next run still runs.
10. `EvaluationFramework`, `EA_Designer` and `LLMDesigner` changes, with their
    existing tests updated where the behaviour changes on purpose.
11. `aad/scoring.py`, with tests against values worked out by hand.
12. The pflacco bridge, with a test that the same seed gives identical
    features.
13. The GP test seeded (D13) and the BBOB classes marked (D12).
14. Candidate check, `scripts/phase2_candidate_check.py`: every candidate on
    ioh's F1 and F15 in d = 5 and 20 at its full budget, twice with the same
    seed. About 18 million evaluations, roughly 50 CPU minutes, a few minutes
    on 15 workers.
15. The test suite three times, as in Phase 0, and the reports below.
16. `phase2_context.md`, `CURRENT_STATE.md`, `results/README.md` and the
    project plan brought up to date.

## Outputs

| File | What it is |
|---|---|
| `aad/seeds.py`, `budget.py`, `candidates.py`, `pycma_algorithm.py`, `runner.py`, `scoring.py`, `features.py` | the new modules |
| `scripts/pflacco_worker.py`, `scripts/phase2_candidate_check.py` | the pflacco worker and the candidate check |
| `tests/` | a test for every change |
| `results/phase2/test_report.txt` | the test suite's output, three runs |
| `results/phase2/candidate_check.csv` | per candidate, problem and dimension: evaluations used, identical on rerun, any point outside [−5, 5]^d, time |
| `requirements.txt` | `cma` pinned |
| `documents/planning/phase1/rules.md` | dated entries for rules 4 and 12 |
| `documents/context/phase2_context.md` | what was done, found and decided |

## Done when

- Rules 4 and 12 are decided and in `rules.md`.
- All tests pass, three runs out of three.
- Every one of the 92 candidates, on ioh's F1 and F15 in d = 5 and 20 at its
  full budget, uses exactly its budget, evaluates no point outside
  [−5, 5]^d, and gives an identical record when run twice with the same seed.
  (2026-12-05: met, except that mealpy's SA evaluates a few points outside
  the box in d = 20; you decided to leave SA as mealpy implements it.)
- The pflacco bridge gives identical features when run twice.
- Each Phase 2 defect (D1, D2, D3, D5, D6, D10, D12, D13, D15, D16, D17) has a
  fix and a test.

## Not in Phase 2

- The problems (rule 6) and their generator: Phase 4.
- Screening, timing and the power check: Phase 3.
- The LLM call (D4): Phase 8. The surrogate's defects (D8, D9): Phase 7. The
  home-made features (D7): Phase 4, if used. ZDT and `experiment_runner.py`
  (D11, D14): Phase 11.
- `practice/budget_test.py`: the new modules replace what it does; whether it
  stays in git is your call (R6).

## Time

The project plan gives Phase 2 one to two weeks. With the deadline of under 3
months, the aim is about one week: the decisions and pycma first, the modules
and tests next, the candidate check and reports last.

## Stop points

| Step | Ask before going on? |
|---|---|
| Approve this plan, with your answers on rules 4 and 12 | answers given 2026-12-05 |
| Add rules 4 and 12 to `rules.md`, commit and push | done 2026-12-05 (`06430e3`) |
| Download and install `cma` 4.6.0 | done 2026-12-05 |
| Write the code and tests on the branch | done 2026-12-05 |
| Merge the branch into `main` and push | done 2026-12-05, with your approval |
