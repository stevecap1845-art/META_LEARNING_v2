# Experimental rules

Written and committed on 2026-12-05, from the Phase 1 plan approved on
2026-12-04 ([phase1_plan.md](phase1_plan.md)). Every later phase follows these
rules.

Once this file is committed it is not edited. A change, or a decision that is
deferred below, is added under "Later decisions and changes" at the end, as a
dated entry with its reason, written before any data it affects exists
(rule 16). Where this file and another document disagree, this file wins.

A rule marked "Deferred" is decided at the point it gives. Its proposal and
the alternatives discussed are in the Phase 1 plan, under the same number.

## Summary

| # | Rule | Status |
|---|---|---|
| 1 | Candidates | decided |
| 2 | Fixed settings | decided; pycma's start point and step size are decided with rule 4 |
| 3 | Budget | decided |
| 4 | How the budget is counted | deferred to Phase 2, before the run code is written |
| 5 | Dimensions | decided |
| 6 | Problems | deferred to before Phase 4 |
| 7 | Families and the train/test split | decided |
| 8 | Runs per candidate and problem | deferred to before Phase 5 |
| 9 | Seeds | decided |
| 10 | Features | decided |
| 11 | Performance measure | decided |
| 12 | Failed runs and invalid answers | deferred to Phase 2, before any Phase 3 run |
| 13 | Screening | deferred to the start of Phase 3, before any screening run |
| 14 | Statistics | decided |
| 15 | LLM | deferred to the start of Phase 8, before any LLM call |
| 16 | Changes | decided |
| 17 | Power check | deferred to the start of Phase 3 |

## 1. Candidates

The candidate set before screening has 92 members. A candidate is one
algorithm with one population size, and the recommenders choose a candidate.

| Group | Candidates | Count |
|---|---|---|
| `ea`, this repository's evolutionary algorithm | 2 selections × 2 crossovers × 2 mutations (rule 2), each with population 20, 50 or 100 | 24 |
| mealpy | ABC, AO, AOA, ARO, BBO, DE, EO, GA, GJO, GWO, HBA, HHO, JADE, L_SHADE, MPA, MVO, PSO, RIME, SCA, SHADE, SMA and WOA, each with population 20, 50 or 100 | 66 |
| mealpy SA | once, with its default population of 2 | 1 |
| CMA-ES from pycma (the `cma` package) | once, with pycma's default population size | 1 |

- mealpy's CMA_ES is not a candidate.
- The number of generations is not a setting. It follows from the budget and
  the population (rule 4).
- Random search is not a candidate. It is the reference in screening and in
  reports.
- Candidates are removed only through the screening rule (rule 13), and every
  removal is listed with its numbers.

## 2. Fixed settings

Every candidate runs with fixed settings, set before any study data exists
and never tuned.

mealpy algorithms use the defaults of mealpy 3.0.2, the version pinned in
`requirements.txt`, with one exception: DE's scale factor F (`wf`) is 0.5
instead of 0.1. Options that mealpy reads from keyword arguments, such as GA's
selection method, also stay at their defaults.

| Algorithm | mealpy class | Settings besides population and generations |
|---|---|---|
| ABC | `swarm_based.ABC.OriginalABC` | n_limits = 25 |
| AO | `swarm_based.AO.OriginalAO` | none |
| AOA | `math_based.AOA.OriginalAOA` | alpha = 5, miu = 0.5, moa_min = 0.2, moa_max = 0.9 |
| ARO | `swarm_based.ARO.OriginalARO` | none |
| BBO | `bio_based.BBO.OriginalBBO` | p_m = 0.01, n_elites = 2 |
| DE | `evolutionary_based.DE.OriginalDE` | wf = 0.5 (mealpy's default is 0.1), cr = 0.9, strategy = 0 (DE/rand/1) |
| EO | `physics_based.EO.OriginalEO` | none |
| GA | `evolutionary_based.GA.BaseGA` | pc = 0.95, pm = 0.025 |
| GJO | `swarm_based.GJO.OriginalGJO` | none |
| GWO | `swarm_based.GWO.OriginalGWO` | none |
| HBA | `swarm_based.HBA.OriginalHBA` | none |
| HHO | `swarm_based.HHO.OriginalHHO` | none |
| JADE | `evolutionary_based.DE.JADE` | miu_f = 0.5, miu_cr = 0.5, pt = 0.1, ap = 0.1 |
| L_SHADE | `evolutionary_based.SHADE.L_SHADE` | miu_f = 0.5, miu_cr = 0.5 |
| MPA | `swarm_based.MPA.OriginalMPA` | none |
| MVO | `physics_based.MVO.OriginalMVO` | wep_min = 0.2, wep_max = 1.0 |
| PSO | `swarm_based.PSO.OriginalPSO` | c1 = 2.05, c2 = 2.05, w = 0.4 |
| RIME | `physics_based.RIME.OriginalRIME` | sr = 5.0 |
| SCA | `math_based.SCA.OriginalSCA` | none |
| SHADE | `evolutionary_based.SHADE.OriginalSHADE` | miu_f = 0.5, miu_cr = 0.5 |
| SMA | `bio_based.SMA.OriginalSMA` | p_t = 0.03 |
| WOA | `swarm_based.WOA.OriginalWOA` | none |
| SA | `physics_based.SA.OriginalSA` | temp_init = 100, step_size = 0.1; population 2 |

The values are those recorded in `results/phase0/audit_algorithm_defaults.csv`.

The `ea` uses its operators with these values (`aad/ea_components.py`):

| Operator | Options | Values |
|---|---|---|
| Selection | tournament, roulette | tournament of 3; roulette weights each individual by the worst fitness minus its own |
| Crossover | SBX, uniform | applied to a pair with probability 0.9; SBX with η = 15, each variable crossed with probability 0.5; uniform swaps each variable with probability 0.5 |
| Mutation | polynomial, Gaussian | polynomial with η = 20, each variable mutated with probability 1/d; Gaussian mutates each variable with probability 0.1, with a standard deviation of 10% of the range |

pycma's CMA-ES uses pycma's defaults, in the version Phase 2 pins when it adds
the package. pycma sets no default start point or initial step size; both are
decided in Phase 2 together with rule 4.

## 3. Budget

Every run of every candidate gets the same budget, B = 2,000 × d function
evaluations:

| Dimension | 5 | 10 | 20 |
|---|---|---|---|
| Evaluations per run | 10,000 | 20,000 | 40,000 |

If Phase 3 shows that the study does not fit the time available, cuts are made
in this order, chosen on timing alone: first the development problems per
family are halved; then the test runs are halved. Dimension 20, the budget and
the development runs are never cut.

## 4. How the budget is counted

Deferred to Phase 2, before the run code is written.

Already fixed by the research gap (`research/research_gap.md` §4, condition
3): every method gets the same budget, counted in function evaluations,
including the pflacco sample, any trial runs and the final run.

To decide in Phase 2: when a run stops, how each algorithm's generations are
set from the budget, where a run's result is read from, what each run
records, whether the feature sample is reused as a first population, whether
an algorithm that stops early is restarted, and pycma's start point and step
size (rule 2).

## 5. Dimensions

Dimensions 5, 10 and 20, all three in every part of the study. If compute
runs short, cuts are made elsewhere (rule 3), never in dimension 20.

## 6. Problems

Deferred to before Phase 4, which computes the features on the problems.

Already fixed by other rules and by Phase 0: problems come from ioh, and the
repository's own BBOB classes are not used (D12). The search space is
[−5, 5]^d. Every problem belongs to the family of one BBOB function and is
built only from the functions of one fold (rule 7). Test problems are
generated in Phase 5 with their own seeds and stay unopened until Phase 10
(rule 16).

To decide: MA-BBOB mixtures, plain BBOB instances, or MA-BBOB with plain BBOB
as a second test set; and the number of development and test problems per
family and dimension.

## 7. Families and the train/test split

- The 24 BBOB functions are split into 4 folds of 6, using BBOB's five groups:
  separable (F1 to F5); low or moderate conditioning (F6 to F9); high
  conditioning (F10 to F14); multimodal with adequate global structure (F15 to
  F19); multimodal with weak global structure (F20 to F24).
- The folds are drawn once, with seed 1 and numpy's `default_rng`, before any
  problem is generated. Within each group the functions are shuffled and the
  first four go to folds 1 to 4. The four functions left over, one each from
  groups 1, 3, 4 and 5, are shuffled and go one to each fold. The assignment
  is recorded with the problems.
- A problem's family is the BBOB function with the largest weight in it; for
  a plain BBOB problem, the function itself. There are 24 families.
- To test on fold k, the meta-learner, the SBS and the combined method are
  trained on the development problems of the other three folds and applied to
  the test problems of fold k. Doing this for all four folds tests every family
  once, each time on functions the trained methods never saw.
- The LLM has no training step. Its prompt is developed on a small part of
  the development problems (Phase 8), and it answers every test problem.
- During development (Phases 6 to 9), the same leave-one-fold-out scheme runs
  on the development problems only.

## 8. Runs per candidate and problem

Deferred to before Phase 5, after Phase 3 has measured how much runs vary.

Already fixed by rule 9: on a given problem, every candidate gets the same
runs with the same seeds.

## 9. Seeds

Seeds come from ranges that never overlap, and every seed is stored in the row
it produced.

| Purpose | Seeds |
|---|---|
| Fold assignment | 1 |
| Development problems | 10,000 to 19,999 |
| Test problems | 90,000 to 99,999 |
| Feature samples, including Phase 4's 10 per problem | 100,000 to 199,999 |
| Runs | 1,000,000 + 1,000 × p + r |
| LLM calls | decided with rule 15 |

- p is the problem's index and r the run number, both counted from 0. Every
  problem in the study, including screening and pilot problems, has its own
  index, recorded with it. So every candidate gets the same seed on the same
  problem and run.
- Before every run, Python's `random` module and numpy's global generator are
  seeded with the run's seed, as well as the seed passed to the algorithm.
  mealpy's SHADE draws from numpy's global generator, and without this reset a
  result depended on which jobs had run before it in the same worker (found in
  the practice runs, 2026-11-26).
- Phase 2 checks that the ranges never overlap.

## 10. Features

- pflacco 1.2.2 in `.venv-pflacco`, the version pinned in
  `requirements-pflacco.txt`, with each group's default settings. Seven
  groups, which need no evaluations beyond the sample: ELA meta-model
  (`calculate_ela_meta`), ELA distribution (`calculate_ela_distribution`), ELA
  level set (`calculate_ela_level`), PCA (`calculate_pca`), nearest-better
  clustering (`calculate_nbc`), dispersion (`calculate_dispersion`) and
  information content (`calculate_information_content`).
- Not used: ELA local search, curvature, convexity, hill climbing, gradients,
  local optima networks and cell mapping.
- One scrambled Sobol sample (`scipy.stats.qmc.Sobol`) of S = 50 × d points
  in [−5, 5]^d per problem and sample seed: 250, 500 and 1,000 points in
  dimensions 5, 10 and 20. Any random draw inside pflacco is seeded from the
  same seed.
- The sample's f values are scaled to [0, 1] (minimum to maximum within the
  sample) before any feature is computed.
- Phase 4 computes the features from 10 sample seeds per problem and drops a
  feature if it is constant, missing on more than 5% of problems, or unstable:
  the mean over problems of its standard deviation across one problem's 10
  sample seeds is more than half the standard deviation of its per-problem
  means across problems. The features kept are the only ones the meta-learner
  and the LLM see.

## 11. Performance measure

- A run's score is log10(max(f_best − f_opt, 1e-8)), where f_best is the best
  value among the points the run evaluated and f_opt is the problem's optimum
  value. Scores run from −8 upward; lower is better.
- A candidate's score on a problem is the mean of its runs' scores.
- A method's score on a problem is the score of the candidate it chose, taken
  from the stored runs. Which budget the stored runs and the SBS's runs use
  follows rule 4.
- Two methods are compared by the difference of their scores on the same
  problem.
- The SBS is the candidate with the best mean score over the development
  problems it is trained on (rule 7). The VBS is, for each problem, the
  candidate with the best score.
- Summaries: the share of the SBS-to-VBS gap closed, computed on scores
  averaged over all test problems; and the rank of the chosen candidate among
  all candidates on each problem, scaled from 0 (best) to 1 (worst).

## 12. Failed runs and invalid answers

Deferred to Phase 2, before any Phase 3 run.

Already fixed by the project plan: a failed run is recorded as a failure and
never silently replaced, and an invalid or failed LLM answer is recorded as
such, never replaced by a rule-based pick (D10, D4).

To decide: how a failed run and an invalid answer are scored.

## 13. Screening

Deferred to the start of Phase 3, before any screening run.

Already fixed by the project plan: every candidate removed is listed with its
evidence.

## 14. Statistics

- The unit is the family. A method's family score is its mean score over the
  family's test problems in all three dimensions, which gives 24 pairs per
  comparison.
- Three confirmatory tests: RQ1, the meta-learner against the LLM; RQ2, the
  combined method against the meta-learner and against the LLM. Each is a
  two-sided Wilcoxon signed-rank test on the 24 paired family scores, with
  Holm's correction over the three, at α = 0.05.
- The smallest difference worth finding is 0.25 on the log10 scale, a factor
  of about 1.8 in the distance to the optimum.
- Effect sizes: the median paired difference with a bootstrap 95% interval
  over families, and the share of the gap closed. A result that is not
  significant is reported with its interval too, and "no meaningful
  difference" is claimed only if the whole interval lies within ±0.25.
- Everything else is descriptive: results by dimension, by BBOB group and by
  surrogate uncertainty (RQ3), invalid rates and cost.
- Families in one fold share a trained meta-learner, so their scores are not
  fully independent. The write-up states this as a limitation.
- Phase 9 writes the exact pre-registration (which combined method, the final
  test list) before Phase 10 opens the test problems.

## 15. LLM

Deferred to the start of Phase 8, before any LLM call.

Already fixed by the research gap (`research/research_gap.md` §4, condition
4): the prompt holds only feature values and the candidate list, with no
problem name or description; both methods choose from the same candidates;
each question is asked several times; and every call and answer is stored.

To decide: the provider and the pinned model version, the number of repeats
and how the pick is made from them, the sampling settings, the spending cap,
the seeds of the calls, and whether the prompt also holds the features'
meanings, the dimension and the budget.

## 16. Changes

- This file is not edited once committed. A change, or a deferred decision,
  is a dated entry under "Later decisions and changes", with its reason,
  written before any data it affects exists.
- Three changes are allowed without asking: the cuts in rule 3's order, for
  time reasons; removals through the screening rule; and more test problems
  through the power check (rule 17, once decided). Any other change needs the
  owner's approval and is reported as a deviation in the write-up.
- The test problems are generated in Phase 5 and not opened until Phase 10.

## 17. Power check

Deferred to the start of Phase 3, where the pilot that feeds it runs.

## Later decisions and changes

| Date | Rule | Decision or change | Reason |
|---|---|---|---|
| 2026-12-05 | 4 | decided, below | deferred to the start of Phase 2, before the run code is written; decided before any study run |
| 2026-12-05 | 12 | decided, below | deferred to Phase 2, before any Phase 3 run; decided before any study run |
| 2026-12-05 | 4 | points outside the box: an algorithm's points outside [−5, 5]^d are evaluated as they are and counted, not moved back inside; the counter records how many | Phase 2's candidate check found mealpy's SA stepping outside the box (13 and 7 of 40,000 points in d = 20); the owner chose to leave SA as mealpy implements it. Decided before any study run |
| 2026-12-05 | 6 | decided, below | due before Phase 4, which runs beside Phase 3; decided before any problem is generated |
| 2026-12-05 | 3 | time available for Phase 5: no limit is set, so the cuts in rule 3 are not used | the owner's decision; Phase 5 is estimated at about a week of computing |
| 2026-12-05 | 13 | the screening pilot's protocol is fixed, below; the rule that drops candidates is set by the owner after seeing the pilot's results | the owner's choice. This departs from rule 16, which writes rules before the data they affect is seen, and the write-up reports it as a deviation. Every method chooses from the same candidate list, so screening favours none of them |
| 2026-12-05 | 17 | deadline moved: decided before Phase 5 starts, before any test problem is generated | the owner's choice; it was due at the start of Phase 3 |
| 2026-12-05 | 13 | the screening rule, set after the pilot: a candidate is dropped if any of its runs fails, or if its median score beats random search's on none of the 72 pilot problems; of two candidates whose median scores differ by less than 0.1 on every problem, the one listed first is kept. Result: no candidate dropped; all 92 go to Phase 5 | the owner's decision after seeing the pilot report. It is the rule the Phase 1 plan proposed before any data; only its confirmation came after the results, which the write-up reports as a deviation from rule 16 |
| 2026-12-07 | 6, 16 | the test problems of both test sets are generated in Phase 4, after the development problems and in files of their own, not in Phase 5. Phase 5 runs every candidate on the development problems first and on the test problems right after; the test results stay unopened until Phase 10, and Phases 6 to 9 use the development files only | the owner's decision, made before any problem is generated; the write-up reports it as a deviation (rule 16) |
| 2026-12-07 | 6 | the generator's details, seeds and indices, below | rule 6 left them open; decided before any problem is generated. The owner chose weights drawn all at random over a family weight of at least 0.5 |
| 2026-12-07 | 10 | the stability test uses the development problems only and is computed separately in each dimension (480 problems each); a feature is dropped if it is constant, missing on more than 5% of problems, or unstable in any of the three dimensions. A test problem's features come from one sample (seed below), as a method gets one sample on a test problem (rule 4) | rule 10 did not say on which problems the test runs or whether dimensions are pooled; pooled, differences between dimensions would count as differences between problems. Decided before any feature is computed |
| 2026-12-07 | 8 | decided: 30 runs on each development problem and 30 on each test problem, every candidate with the same runs and seeds (rule 9); the SBS's own full-budget runs (rule 4) get the same numbers | the owner's decision, made before any Phase 5 run. Phase 3 measured the spread between seeds (median standard deviation of one candidate's run scores on one problem: 0.33, 0.21 and 0.16 in d = 5, 10 and 20), so a score from 30 runs is uncertain by about 0.03 to 0.06 |
| 2026-12-07 | 17 | deadline moved again: decided right after Phase 5's runs on the development problems and before any test run, from how much scores vary between the 20 development problems of a family. It sets whether the first 5 or all 10 MA-BBOB test problems per family and dimension are run. Phase 4 generates 10, so the test files never change; replicates 5 to 9 are used only if the power check calls for them | the owner's decision. The test problems are now generated in Phase 4, and only the development runs show how much the problems of one family differ. No test result exists when it is decided |
| 2026-12-18 | 17 | decided and applied. Method: the 45 pairs among the 10 candidates with the best mean score over the 1,440 development problems stand in for the two methods; each pair's score differences keep their spread between families and between problems, the family parts shifted to a median of 0.25; 2,000 simulated test sets per pair with 5 and with 10 MA-BBOB test problems per family and dimension, each tested with rule 14's two-sided Wilcoxon signed-rank test on the 24 family values at 0.05/3; all 10 are run if the median power over the pairs is below 80% with 5 (`scripts/phase5_power_check.py`, seed 17). Result: median power 0.009 with 5 and 0.001 with 10, so all 10 MA-BBOB test problems per family and dimension are run (720), with the 72 BBOB test problems. With the same 0.25 in every family, the median power is 0.834 with 5 and 0.984 with 10. Two fixed candidates' differences spread between families by 0.5 or more for 38 of the 45 pairs, so rule 14's test over 24 families may miss a difference of 0.25 that varies that much between families, whatever the test size; the write-up reports this | the method set by the owner on 2026-12-18, after the development runs and before any test run; no test result exists |
| 2026-12-21 | 10 | a missing feature value is filled with the median of that feature over the development problems of the same dimension that the model is trained on, so no problem and no feature is dropped. It concerns problem 163 (F5 alone, d = 5), whose 9 level-set features Phase 4 could not compute | the owner's decision, made before Phase 7 trains anything and before any test result is opened. Problem 163 is the one development problem on which all 92 candidates tie, so it carries nothing about which candidate to choose |
| 2026-12-29 | 15 | decided, below: Qwen3.8-27B on a shared H100, asked for a ranked top 3 five times per problem | deferred to the start of Phase 8, before any LLM call; the owner's decisions, made before any LLM call |
| 2026-12-29 | 15 | the LLM runs on a part of a shared H100 (a MIG instance with 40 or 47 GB), the one that is free when a job starts, and not on a whole card of 80 GB. The 48 hours that decide the size of the full run are hours on such a part. The model, its version, its settings, the question and the trial stay as decided | the H100s of that computer are divided into such parts, and each user has one at a time, as its manual and the first look at it showed. Written before any LLM call |

### Rule 15, decided 2026-12-29: the LLM

- The LLM of RQ1 is Qwen3.8-27B in its maker's FP8 version
  (`Qwen/Qwen3.8-27B-FP8` on Hugging Face, commit
  c3a462cc3d38cf351f3b26cbd763469eeb74ef81, Apache 2.0), run with vLLM 0.36.0
  on one shared NVIDIA H100 (80 GB). Only this model enters RQ1's test
  (rule 14). If it cannot be run there, or its answers do not keep to the
  list of candidates, Qwen3.6-27B (`Qwen/Qwen3.6-27B-FP8`, commit
  a56219b8202864dc6d3e565be5ff1eea01f54cb4) takes its place before any study
  problem is asked. If the H100 cannot be used by 2027-01-04, a paid model
  takes its place, by a new entry.
- The spending cap is 0: no paid call is made.
- A second LLM, for description only, may follow. It is decided by a new
  entry before it is asked anything and before Phase 9's pre-registration.
- The question holds the dimension, the bounds of the variables, the budget of
  the pick (B − S), how a result is judged (rule 11), the kept features with
  their values (four significant digits) and a one-line meaning each, and the
  92 candidates with their algorithm, population and operators. It never holds
  the problem's name, family or number, the word BBOB, a run result or a
  solved example. The candidates stand in a random order drawn from the
  call's seed.
- This goes further than condition 4 of the research gap, which has only the
  feature values and the candidate list. What it adds says nothing about which
  problem it is, except the dimension, and the features alone give that away
  for 99.7 to 100% of held-out problems (Phase 7). The write-up says so.
- The features are those of a training problem's first sample, the ones the
  meta-learner saw, with a missing value filled in the same way (the entry of
  2026-12-21).
- The answer is a ranked top 3 in JSON, and the server allows only names from
  the list. A call is valid if its answer is complete and its first name is
  one of the 92.
- Each question is asked five times. The pick is the most frequent first
  choice among the valid calls; a tie goes to the name that came in the
  earliest repeat. A problem without a valid call counts as an invalid answer
  (rule 12).
- An answer, valid or not, is never asked for again. A call that gets no
  answer, because the server is down or returns an error, is stored as failed
  and asked again; if it never gets one, it is an invalid call.
- Seeds: repeat j (0 to 4) on problem p has the seed 5,000,000 + 10 × p + j.
  It draws the order of the candidates and is the seed of the sampling. The
  range starts right after the seeds of the runs (rule 9), since no problem's
  index reaches 4,000.
- Sampling is what the model card advises: with thinking, temperature 1.0,
  top-p 0.95 and top-k 20; without, 0.7, 0.80 and 20; min-p 0 and repetition
  penalty 1.0. The presence penalty is 0 in both. The card advises 1.5 without
  thinking, which would push the second and third names away from names that
  share words with the first. The thinking is limited to 8,192 tokens.
- Whether the LLM thinks before it answers is settled by a trial on the first
  two training problems of each family and dimension (144), five calls each
  way. The version with the lower mean score is taken; if the two are less
  than 0.1 apart, the one without thinking. If more than 5% of the chosen
  version's calls are invalid, the wording is corrected and the trial run
  again, at most twice, and every version stays on record.
- The chosen version then answers the rest of the 1,440 training problems. If
  the trial's time shows that this needs more than 48 hours of the card, it
  answers only the first 10 problems of each family and dimension (720, the
  144 among them).
- Every call is stored: the whole question, the settings, the seed, the whole
  response with its thinking, the versions of the model and of vLLM, the
  tokens and the time.
- Before any study problem is asked, a first session with made-up feature
  values checks that the answers keep to the list, whether a repeated call
  gives the same answer, that the limit on the thinking works, and the speed.
- The wording, the model and the settings are frozen when Phase 8 closes.
  Phase 10 asks the test problems in the same way.

### Rule 6, 2026-12-07: the generator's details, seeds and indices

- The folds are drawn as rule 7 says, with one generator, numpy's
  `default_rng(1)`: each group's functions are permuted, groups in order 1
  to 5, then the four left over, in group order, are permuted. The
  assignment is recorded with the problems.
- Each MA-BBOB problem's draws come from numpy's `default_rng` seeded with
  the problem's seed, in this order: the number of other functions (0, 1 or
  2, equally likely); which ones, without replacement, from the other five
  functions of the family's fold; the weights; one BBOB instance for each of
  the 24 functions; the optimum's location, uniform in [−4, 4]^d.
- Weights: one number per function in the problem, drawn uniformly from 0
  to 1 and scaled to sum to 1. The largest goes to the family function, the
  rest to the other functions in the order they were drawn. A problem with
  one function has weight 1. Functions not in the problem have weight 0.
- Instances are drawn uniformly from 3 to 100, so instance 1 (the screening
  pilot) and instance 2 (the BBOB test set) are never used. Only the
  instances of the functions in the problem matter.
- ioh's default scale factors.
- Seeds and indices (rule 9). The dimension position is 0, 1 and 2 for
  d = 5, 10 and 20.
  - Development problem k = 0 to 1,439, in the order dimension, family,
    replicate (0 to 19): problem seed 10,000 + k, problem index 72 + k,
    feature sample seeds 100,000 + 10k + s for s = 0 to 9.
  - MA-BBOB test problem t = 240 × dimension position + 10 × (family − 1) +
    replicate (0 to 9): problem seed 90,000 + t, problem index 2,000 + t,
    feature sample seed 150,000 + t.
  - BBOB test problem u = 24 × dimension position + (function − 1), ioh's
    instance 2: problem index 3,000 + u, feature sample seed 160,000 + u.

### Rule 6, decided 2026-12-05: problems

- Development and test problems are MA-BBOB problems from ioh, built with
  `ioh.problem.ManyAffine` from the 24 weights, the 24 BBOB instances, the
  optimum's location and the dimension. ioh's other constructor,
  `ManyAffine(instance, d)`, is not used.
- Each problem mixes 1 to 3 BBOB functions, all from one fold (rule 7): its
  family function, which gets the largest weight, and 0 to 2 other functions
  drawn from that fold. The weights, the BBOB instances and the optimum's
  location, uniform in [−4, 4]^d, are drawn from the problem's seed.
- 20 development and 5 test problems per family and dimension: 1,440 and 360
  in all. The power check (rule 17) may raise the test problems to 10 per
  family.
- A second test set, reported separately: the 24 BBOB functions from ioh,
  instance 2, in d = 5, 10 and 20 (72 problems). Instance 1 is not used for
  it, because the screening pilot runs on instance 1. Like every test
  problem, these stay unopened until Phase 10.
- The search space is [−5, 5]^d. Problem seeds come from the ranges of rule
  9.

### Rule 13, 2026-12-05: the screening pilot

- All 92 candidates and random search (points drawn uniformly in
  [−5, 5]^d, with the same budget and seeds) on the 24 BBOB functions from
  ioh, instance 1, in d = 5, 10 and 20.
- 5 runs per candidate, function and dimension, with budget B − S =
  1,950 × d, the budget of the Phase 5 dataset runs.
- Every run is recorded as rule 4 says, failures included.
- The rule that drops candidates is set after the owner has seen these
  results, and is added here as a dated entry before Phase 5.

### Rule 4, decided 2026-12-05: how the budget is counted

- Every call of the objective counts against the budget: the feature sample,
  any trial runs and the final run.
- A method that uses features spends S = 50 × d evaluations on the sample and
  gives the candidate it chose B − S. The SBS uses no features, so its run
  gets all of B. The Phase 5 dataset is run at B − S, and the SBS gets its own
  runs at B.
- A run stops at its last allowed evaluation, even in the middle of a
  generation. No call beyond the budget is made.
- A run's number of generations is ⌈(budget − evaluations of the first
  population) ÷ evaluations per generation⌉, so every run reaches its budget
  and is stopped there. Evaluations per generation are those Phase 2 measures
  for each candidate. The Phase 0 audit found one population for the `ea` and
  most mealpy algorithms, two for ABC, one population plus one evaluation for
  EO, one evaluation for SA, and between 1.7 and 1.9 populations for HHO,
  which takes the lower value.
- A run's result is the best value among the points it evaluated, with that
  point's fitness value f(x), kept by the evaluation counter, never the
  algorithm's own report.
- Each run records its candidate, problem, seed, budget, evaluations used,
  best fitness value, f − f_opt, the best f − f_opt after every 5% of the
  budget, time, number of restarts and any failure.
- The feature sample is not reused as a first population.
- A candidate that stops on its own before its budget is restarted until the
  budget is used. Among the candidates only pycma's CMA-ES does this; it
  restarts with twice the population each time (IPOP).
- pycma's CMA-ES (rule 2) starts from a point drawn uniformly in [−4, 4]^d
  from the run's seed, with an initial step size of 2 and the bounds
  [−5, 5], and uses pycma's defaults otherwise.

### Rule 12, decided 2026-12-05: failed runs and invalid answers

- A run that raises an error or produces a non-finite value is recorded as a
  failure with its error message, and the runner goes on with the next run.
- A failed run's score is the worst score among the runs on that problem that
  did not fail.
- Every report counts failures per candidate.
- An LLM answer that names no valid candidate, or a call that fails, is
  recorded as invalid and scored as random choice: the mean score of all
  candidates on the problem. It is never replaced by another method's pick,
  and the invalid rate is reported.
