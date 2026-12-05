# Phase 1 plan: experimental rules

Drafted 2026-11-23, revised 2026-11-26, and revised again on 2026-12-04 after
you went through every decision once more. Phase 1 runs no code. It ends with
`planning/phase1/rules.md`, the rules every later phase follows. Once
`rules.md` is committed it is not edited: a change, or a decision deferred to
a later phase, is added at its end as a dated entry with the reason, written
before anyone looks at the data it affects (decision 16).

## Goal

Decide, before any study data exists, everything that could otherwise be
chosen after seeing results: which candidates are compared, on which problems,
with what budget, how a run is scored, how the methods are compared and
tested, and what the LLM is shown.

## Where the decisions stand (2026-12-04)

### Decided

| # | Decision | Answer |
|---|---|---|
| 1 | Candidates | 92: 24 `ea`, 22 mealpy algorithms × population 20, 50 or 100, SA once, and pycma's CMA-ES; mealpy's CMA_ES is dropped. Population is a choice |
| 2 | Fixed settings | mealpy's defaults, except DE's F, which goes from 0.1 to 0.5 |
| 3 | Budget | the same for every candidate: 2,000 × d evaluations per run, so 10,000, 20,000 and 40,000 in dimensions 5, 10 and 20 |
| 5 | Dimensions | 5, 10 and 20, all three always (first decided 2026-11-25) |
| 7 | Train/test split | four folds over the 24 BBOB functions |
| 9 | Seeds | separate ranges that never overlap; Python's and numpy's global generators reset before every run |
| 10 | Features | the 7 pflacco groups that use only the sample, from a Sobol sample of 50 × d points, f scaled to [0, 1] |
| 11 | Score | log10 of the distance to the optimum, floored at 1e-8, averaged over a candidate's runs |
| 14 | Statistics | Wilcoxon signed-rank tests on the 24 family scores with Holm's correction; the smallest difference worth finding is 0.25 on the log10 scale |
| 16 | Changes | dated entries at the end of `rules.md`, written before the data they affect |
| | What the work becomes | a thesis, and a paper drawn from it |
| | Deadline | under 3 months |
| | Computer | Intel i7-13700 (8 performance and 8 efficiency cores, 24 threads), 16 GB of memory, Intel UHD 770 graphics only, 929 GB free on D: |

### Deferred, each with the point by which it is decided

| # | Decision | Decided by | Why then |
|---|---|---|---|
| 4 | How the budget is counted | Phase 2, before the run code is written | Phase 2 builds the counter; the practice runs' version is the starting proposal |
| 12 | Failed runs and invalid LLM answers | Phase 2, before any Phase 3 run | Phase 3's screening already meets crashes |
| 13 | Screening rule | the start of Phase 3, before any screening run | the rule must not be chosen after seeing which candidates fail |
| 17 | Power check | the start of Phase 3 | the pilot that feeds it runs in Phase 3 |
| 6 | Problems | before Phase 4 | Phase 4 computes the features on the problems |
| 8 | Runs per candidate and problem | before Phase 5 | Phase 3 measures how much runs vary; Phase 5 builds the dataset |
| 15 | LLM provider, model, repeats and spending cap | the start of Phase 8, before any LLM call | nothing before Phase 8 depends on it |

Each deferred decision keeps its proposal below, so the later choice starts
from it.

## What Phase 0 hands to this phase

| From Phase 0 | What Phase 1 decides |
|---|---|
| D16: every mealpy setting except population and generations stays at mealpy's default; DE's default F = 0.1 is far below the usual values; SA ignores its population | the fixed settings of each candidate (decisions 1 and 2) |
| D15 and D17: an algorithm can report a best it never evaluated; algorithms spend different numbers of evaluations per generation, and several plan their search on the generation count | how the budget is counted and enforced (decision 4); Phase 2 implements it |
| D18: AO, AOA and mealpy's CMA_ES were worse than random search in the Phase 0 check | the rule Phase 3 uses to drop candidates (decision 13) |
| D12: 16 of the 24 home-made BBOB classes are wrong | problems come from ioh only (decision 6) |
| D4 and D10: the prompt contains the problem's name, a failed LLM call becomes a rule-based pick, and failed runs are not recorded | what the LLM sees and how failures are scored (decisions 12 and 15) |
| R2 | closed for the budget and the dimensions; the LLM part is deferred to Phase 8 (decision 15) |

## What the practice tests added (26 November to 1 December)

Practice runs on the `practice-runner` branch tested the budget rules before
this revision. They used plain BBOB functions only and produced no study data.

| Finding | Effect on the rules |
|---|---|
| With populations 20, 50 and 100 and a budget of 2,000 × population, the largest population won because it got the most evaluations: SHADE's best population flipped from 20 to 100 when only the rule changed | the budget is the same for every candidate (decision 3) |
| 2,700 runs (F10, F15, F21; SHADE, PSO, GWO, DE, GA; 30 runs; d = 5, 10, 20): 2,000 × population cost 7.4 times the CPU of 2,000 × d, left 112 runs tied at the optimum against 34, and changed no winner | 2,000 × d (decision 3) |
| mealpy's CMA_ES crashed in all 12 long runs tried in d = 5 and 10 (100,000 and 140,000 evaluations; its covariance matrix stopped being positive definite) and made no progress after 40,000 evaluations in the 6 runs tried in d = 20 | mealpy's CMA_ES dropped, pycma's CMA-ES added (decision 1) |
| mealpy's SHADE draws from numpy's global generator, so a result depended on which jobs had run before it in the same worker | global generators reset before every run (decision 9) |
| DE with its default F = 0.1 gave the same result at 10,000 and at 100,000 evaluations | F = 0.5 (decision 2) |
| A long run read at a shorter budget is not the shorter run: GWO plans its search over all its generations and was still exploring | every budget gets its own runs (decision 4's proposal) |
| The best single run can mislead: on F15 in d = 10, GWO had the best run (2.31) but a median of 32.9, against SHADE's 13.7 | the score is the mean over runs (decision 11) |
| pflacco gave 55 features, identical when computed twice; its quadratic model with interactions has 820 terms in d = 20 for 1,000 sample points | Phase 4's stability check decides whether that feature stays (decision 10) |
| ioh's F10, F15 and F21 match the official COCO code in every line checked, and runs end exactly on the local-minimum values the definitions predict | problems come from ioh (decision 6's proposal) |

## Lessons from round one

Round one also used a fixed budget, 5,000 evaluations per run, and found no
significant result. Its summaries in `../../history/round1_v1/` point to these
causes, and each one shapes a decision below.

| What happened in round one | Cause | Here |
|---|---|---|
| Little to win: the single best solver (SBS) was already the best choice on 11 of 72 rows, and the median gap to the best possible choice was 0.006 on a 0 to 1 scale | only the algorithm was chosen (population fixed at 50), from 22 algorithms, on 24 functions | the algorithm and its population are chosen, from 92 candidates (decision 1); Phase 6 measures the gap before any selector is built |
| Ties in low dimensions and little progress in high ones: on F5, 17 or 18 of 22 algorithms tied at the optimum | the same 5,000 evaluations in dimensions 5, 10 and 20, which is 250 per dimension at d = 20 | the budget grows with the dimension: 2,000 × d (decision 3) |
| Noisy labels: with 5 runs, the best algorithm picked was within 1% of the 15-run best only 83.3% of the time, against 97.2% with 10 runs | too few runs per cell | proposal: 10 runs on development problems and 30 on test problems, decided before Phase 5 (decision 8) |
| Scores that hid losses: a wrong pick cost 6.63 ranks on average, a right one gained 4.71 | scores were ranks | scores on the log10 scale of the distance to the optimum, which keep the size of a loss (decision 11) |
| A non-significant result that said nothing about size: +2.1% of the gap closed, p = 0.526 | no smallest effect worth finding, no power check | a smallest effect of 0.25, every result reported with its 95% interval, and a power check in Phase 3 (decisions 14 and 17) |

## What this plan changes in the project plan's list

The Phase 1 section of [../project_plan.md](../project_plan.md) lists 11
decisions. Checked against the code, the Phase 0 results, round one and the
practice tests, five things change:

1. The planned statistics could never give a significant result. The plan
   tests per-family means with the Wilcoxon signed-rank test, on families held
   out once. If a fifth of the 24 functions are held out, that is 5 pairs, and
   the smallest two-sided p-value the test can produce is 2/2^5 = 0.0625,
   whatever the data. Holding out more families leaves fewer for training, and
   Holm's correction over three tests raises the bar further. Decision 7
   replaces the single split with four folds, which gives 24 test families.
2. Candidates: 92, not 96. SA's three population sizes are one candidate run
   three times (D16), so SA counts once; mealpy's CMA_ES is dropped and
   pycma's CMA-ES added; DE gets a usual value of F (decisions 1 and 2).
3. The budget is 2,000 × d, not the plan's example of 1,000 × d (decision 3).
4. Rules that were missing: how the budget is counted (D15, D17), how failed
   runs and invalid LLM answers are scored, the Phase 3 screening rule (D18),
   what each run records, how a rule may change later, and when each deferred
   decision is made.
5. One detail was wrong: `requirements.txt` pins `google-genai` 2.21.0 and
   `openai` 3.6.0, but the code imports the older `google.generativeai`, which
   is not installed (D4). Phase 8 rewrites the call for the provider chosen.

## Decisions

Each decision says whether it is decided, with the date, or deferred, with
the point by which it is decided. A deferred decision keeps its proposal and
the alternatives discussed.

### 1. Candidates (decided 2026-12-04)

92 candidates before screening.

| Candidates | Count |
|---|---|
| `ea`: 8 operator combinations (2 selections × 2 crossovers × 2 mutations) × population 20, 50 or 100 | 24 |
| 22 mealpy algorithms × population 20, 50 or 100 | 66 |
| mealpy SA, once, with its default population of 2: it works on a single solution, so a larger population only spends evaluations at the start | 1 |
| CMA-ES from the `cma` package (pycma), with its own default population size | 1 |

- Population is a choice: the recommenders pick an algorithm and its
  population. Under the equal budget the number of generations is not a
  setting; it follows from the budget and the population (decision 4).
- mealpy's CMA_ES is dropped. In the practice runs it crashed in all 12 long
  runs tried in d = 5 and 10 and made no progress in d = 20, and in Phase 0 it was
  worse than random search (D18). A correct CMA-ES is usually among the
  strongest methods on BBOB-type problems; without one, the SBS would be
  weaker than in published studies and any selector would look better than it
  is.
- pycma is not installed yet. Phase 2 adds `cma` to `.venv` and to
  `requirements.txt`.
- Random search is not a candidate; it is the reference in screening and in
  reports.

### 2. Fixed settings of each candidate (decided 2026-12-04)

mealpy's defaults, except DE's scale factor F, which goes from 0.1 to 0.5 (F
is usually 0.5 or more, Storn and Price 1997). In the practice runs DE with
F = 0.1 gave the same result at 10,000 and at 100,000 evaluations. Everything
else stays at its default, including PSO's w = 0.4 and c1 = c2 = 2.05, which
are unusual as a pair but each within published values. The `ea` keeps its
textbook operator values (phase0_context §8.2). `rules.md` lists every
candidate's final values.

One detail is still open and is settled with decision 4 in Phase 2: pycma's
CMA-ES has no default start point or initial step size. Proposal: a start
point drawn uniformly in [−4, 4]^d from the run's seed, an initial step size
of 2, the bounds [−5, 5], and pycma's defaults for everything else, including
its population size.

Why a rule instead of tuning: tuning each algorithm on BBOB functions would use
the functions the test problems are built from. A rule fixed in advance gives
every method the same untuned set to choose from.

### 3. Budget (decided 2026-12-04)

Every run of every candidate gets the same budget, B = 2,000 × d evaluations:
10,000, 20,000 and 40,000 in dimensions 5, 10 and 20.

| Design | What the practice tests and costs showed |
|---|---|
| Equal, 2,000 × d (chosen) | fair; every dimension separated the algorithms clearly (best against runner-up p ≤ 0.004) |
| Equal, 1,000 × d | fair and half the cost, but untested, and it gives d = 5 the 5,000 evaluations that left round one's results noisy |
| 2,000 × population | the largest population wins by spending more; 7.4 times the CPU |
| Budget levels (5,000, 10,000 and 20,000 in every dimension) | fair within a level, about three times the compute |

The feature sample of 50 × d points is 2.5% of B. COCO also reports budgets
as evaluations per dimension.

If Phase 3 shows the study does not fit the time available, the cuts are made
in this order, using timing alone: first the development problems per family
are halved; then the test runs are halved. Dimension 20, the budget and the
development runs are never cut.

### 4. How the budget is counted (deferred to Phase 2, before the run code is written)

Proposal, which the practice runs already followed (2,700 of 2,700 runs used
exactly their budget):

- An evaluation is one call of the objective. The feature sample, any trial
  runs and the final run all count.
- Every method gets the same total budget B. A method that uses features
  spends S evaluations on the sample (decision 10) and B − S on the run of the
  candidate it chose. The SBS uses no features, so its run gets all of B.
- A run stops at its last allowed evaluation, even in the middle of a
  generation. No call beyond the budget is made.
- Each algorithm's number of generations is set from its budget and its
  evaluations per generation, because several algorithms plan their search on
  the generation count (D17). A long run is never cut short to score a
  smaller budget; every budget gets its own runs. Phase 2 checks the real
  count.
- An algorithm that stops on its own before its budget is restarted until the
  budget is used, so every candidate can spend all of it. Only pycma's CMA-ES
  does this among the candidates (it stops once it has converged); its
  built-in restarts double the population each time (IPOP).
- A run's result is the best value among the points it evaluated, recorded by
  a wrapper around the objective, never the algorithm's own report (D15). The
  wrapper also stores that point's fitness value f(x).
- Every run records its best value so far at every 5% of its budget and at
  the end, so later phases can score races and partial budgets from the stored
  runs.
- The feature sample is not reused as the first population. Reuse would
  recover part of the sample's cost [kerschke2019automated], but it changes
  how every candidate starts and needs a hook in every algorithm.

Alternatives discussed: reuse the sample as the first population; or leave the
sample out of the budget, which would give feature-based methods free
evaluations and break the equal budget. For an algorithm that stops early, the
alternative to restarts is to keep its best value and leave the rest of its
budget unused.

### 5. Dimensions (decided 2026-11-25, confirmed 2026-12-04)

Dimensions 5, 10 and 20, all three always. If compute runs short, the cuts are
made elsewhere, never in dimension 20. RQ3 reports results for each dimension.

### 6. Problems (deferred to before Phase 4)

Proposal: every problem is an MA-BBOB problem from ioh
(`ioh.problem.ManyAffine`), built with the constructor that takes the 24
weights, the 24 BBOB instances, the optimum's location and the dimension
[vermetten2023mabbob, dietrich2024training]. The home-made BBOB classes are
not used (D12). The search space is [−5, 5]^d, as in BBOB.

Each problem mixes 1 to 3 BBOB functions, all from the same fold
(decision 7):

1. Its family function f, which gets the largest weight.
2. 0 to 2 other functions drawn from f's fold.
3. Random weights, the largest given to f; random BBOB instances; the optimum
   placed at random in [−4, 4]^d, as in BBOB.

ioh's other constructor, `ManyAffine(instance, d)`, is not used: it draws its
functions from all 24, so one problem could mix training and test functions.

Counts: 20 development problems per family and dimension (480 per dimension,
1,440 in all) and 5 test problems per family and dimension (120 per
dimension, 360 in all). Test problems use their own seeds and stay sealed
until Phase 10.

Alternatives discussed:

- Plain BBOB instances only: the standard benchmark and easy to compare with
  published work, but only 24 landscapes, so a model can learn to recognise
  the function instead of reading the features.
- MA-BBOB as proposed, plus plain BBOB instance 1 of all 24 functions as a
  second test set, reported separately, for comparison with published work.

Cost: one MA-BBOB evaluation in ioh took 22, 38 and 75 microseconds in
d = 5, 10 and 20, against 1 to 3 for a plain BBOB function (measured
2026-12-04 on one core). Most of a run's time is the algorithm's own work, so
MA-BBOB runs take about 1.25 to 1.4 times as long as plain BBOB runs (see
"Cost on this computer").

### 7. Families and the train/test split (decided 2026-12-04)

Four folds over the 24 BBOB functions.

- The 24 functions are split into 4 folds of 6. Each fold gets one function
  from each of BBOB's five groups (separable; low or moderate conditioning;
  high conditioning; multimodal with adequate global structure; multimodal with
  weak global structure) plus one more, assigned with a recorded seed.
- A problem's family is its largest-weight function (with plain BBOB
  problems, the function itself), so there are 24 families, and every problem
  is built from one fold's functions only (decision 6).
- To test on a fold, the meta-learner and the SBS are trained on the
  development problems of the other three folds, then applied to the sealed
  test problems of that fold. Doing this for all four folds tests every
  family once, each time on problems built only from functions the
  meta-learner never saw [petelin2025pitfalls].
- The LLM has no training step. Its prompt is developed on a small part of
  the development problems (Phase 8), and it answers every test problem.
- During development (Phases 6 to 9), the same leave-one-fold-out scheme runs
  on the development problems only.

Why: a single held-out split leaves too few test families for the statistics
(see "What this plan changes"). Four folds give 24. The price is that no
problem mixes functions from different folds.

### 8. Runs per candidate and problem (deferred to before Phase 5)

Proposal: 10 runs on each development problem and 30 on each test problem.
Round one found that 5 runs pick the right best candidate too rarely (83.3%
against 97.2% with 10), and 30 runs make each test score precise. Phase 3
measures the spread between seeds first.

Alternatives discussed: 15 and 30 (about 1.3 times the compute of the
proposal); 5 and 15 (half the compute, but round one's noisy labels).

### 9. Seeds (decided 2026-12-04)

Separate seed ranges that never overlap, and every seed written into the row
it produced.

| Purpose | Seeds |
|---|---|
| Fold assignment | 1 |
| Development problems | 10,000 to 19,999 |
| Test problems (sealed) | 90,000 to 99,999 |
| Feature samples, including Phase 4's 10 per problem | 100,000 to 199,999 |
| Runs | from 1,000,000, computed from the problem and the run number; every candidate gets the same seed on the same problem and run |
| LLM calls | the provider's seed option, if it has one, with the repeat number (set with decision 15) |

Before every run, Python's and numpy's global random generators are reset with
the run's seed, as well as the seed given to the algorithm. mealpy's SHADE
draws from numpy's global generator, so without the reset a result depended on
which jobs had run before it in the same worker (found in the practice runs).
Phase 2 checks that the ranges do not overlap.

### 10. Features (decided 2026-12-04)

- The pflacco groups [prager2024pflacco] that need no evaluations beyond the
  sample: ELA meta-model, ELA distribution, ELA level set, PCA, nearest-better
  clustering, dispersion and information content (55 features in the practice
  run). Not used: groups that spend extra evaluations (ELA local search,
  curvature and convexity, hill climbing, gradients, local optima networks)
  and cell mapping, which needs several points in each of 3^d or more cells,
  far more than this sample has in dimension 5 and above.
- One Sobol sample of S = 50 × d points per problem: 250, 500 and 1,000 in
  dimensions 5, 10 and 20, which is 2.5% of the budget [renau2020sampling].
- The sample's f values are scaled to [0, 1] before any feature is computed.
  MA-BBOB problems differ in scale, and a feature that depends on the scale
  would let a model tell problems apart by scale alone.
- pflacco runs in its own environment (`.venv-pflacco`), because it needs
  older numpy and pandas than the main one.
- Phase 4 computes the features from 10 sample seeds per problem and drops a
  feature if it is constant, missing on more than 5% of problems, or unstable:
  its spread across one problem's sample seeds is more than half its spread
  across problems (comparing standard deviations). pflacco's quadratic model
  with interactions has 820 terms in d = 20 for 1,000 points, so it is the
  first feature this check should look at.

### 11. Performance measure (decided 2026-12-04)

- A run's score is log10 of its precision at the end of its budget, where the
  precision is f_best − f_opt with a floor of 1e-8, so the score runs from −8
  (optimum reached to BBOB's usual final target) upward. MA-BBOB problems
  provide f_opt.
- A candidate's score on a problem is the mean of its runs' scores, not its
  best run, which rewards luck and spread.
- A method's score on a problem is the score of the candidate it chose, taken
  from the stored runs, so choosing needs no new runs. The only extra runs are
  the SBS's, at the full budget (decision 4).
- Two methods are compared by the difference of their scores on the same
  problem. A difference of logs does not change when f is multiplied by a
  constant, so the comparison is scale-free [petelin2025pitfalls].
- Summaries: the share of the SBS-to-VBS gap closed, computed on scores
  averaged over all test problems (per problem, the gap can be close to zero);
  and the rank of the chosen candidate among all candidates on each problem,
  scaled from 0 (best) to 1 (worst).
- The VBS is, for each problem, the best candidate's score at B − S.

### 12. Failed runs and invalid answers (deferred to Phase 2, before any Phase 3 run)

Proposal:

- A run that crashes or returns a non-finite value is recorded as a failure,
  with its error. It is scored as the worst score of any run on that problem,
  and every report counts failures.
- An LLM answer that names no valid candidate, or a call that fails, is
  recorded as invalid. That pick is scored as random choice: the mean score of
  all candidates on the problem. It is never replaced by another method's
  pick, and the invalid rate is reported.

Alternatives discussed: leave failed runs out, or run them again with a new
seed. Both hide how unreliable a candidate is.

### 13. Screening rule for Phase 3 (deferred to the start of Phase 3, before any screening run)

Proposal: Phase 3 runs every candidate on the 24 BBOB functions from ioh
(instance 1) in dimension 5, with 5 seeds and budget B − S (9,750), and runs
random search with the same budget as the bar. A candidate is dropped if:

- any of its runs crashes or gives a non-finite value after Phase 2's fixes,
  or
- its median score is not better than random search's median on any of the 24
  functions.

Two candidates whose median scores differ by less than 0.1 on every function
are duplicates, and the one listed first is kept. Every dropped candidate is
listed with its numbers.

Why so lenient: a candidate that is poor on average can still be the best
choice on some problems, and those problems are what selection is for.
Screening uses the plain BBOB functions that all problems are built from, but
it applies to every method alike, so it favours none of them.

Alternatives discussed: keep only the best N candidates by mean rank, which is
cheaper but removes such specialists; or no screening, which keeps broken
candidates in every run.

### 14. Statistics (decided 2026-12-04)

- The unit is the family. A method's family score is its mean score over the
  family's test problems in all three dimensions, so there are 24 pairs per
  comparison.
- Three confirmatory tests: RQ1, meta-learner against LLM; RQ2, the combined
  method against the meta-learner and against the LLM. Each is a two-sided
  Wilcoxon signed-rank test on the 24 paired family scores, with Holm's
  correction over the three, at α = 0.05.
- The smallest difference worth finding is 0.25 on the log10 scale, a factor
  of about 1.8 in the distance to the optimum.
- Effect sizes: the median paired difference with a bootstrap 95% interval
  over families, and the share of the gap closed. A result that is not
  significant is reported with its interval too, and "no meaningful
  difference" is claimed only if the whole interval lies within ±0.25.
- Everything else is descriptive: results by dimension, by BBOB group and by
  surrogate uncertainty (RQ3), invalid rates and cost.
- Families in one fold share a trained meta-learner, so their scores are not
  fully independent. This is stated as a limitation.
- Phase 9 writes the exact pre-registration (which combined method, the final
  test list) before Phase 10 opens the test set.

### 15. LLM (deferred to the start of Phase 8, before any LLM call)

To decide then: the provider and model, the number of repeats and the
spending cap, after looking up the chosen model's current prices. Gemini's and
OpenAI's client libraries are already pinned; Claude needs the `anthropic`
package; a local open model would run on the CPU, because this computer has
no separate graphics card.

Proposal, whichever provider is chosen:

- The exact model version is pinned and recorded with every call.
- The prompt holds only the feature names with a one-line meaning each, their
  values, the dimension, the budget and the candidate list. No problem name or
  description (D4).
- Each question is asked 5 times with the same sampling settings (temperature
  0 where the model allows it). The LLM's pick is its most frequent valid
  answer, ties going to the earliest, and agreement between repeats is
  reported.
- Every call is stored: prompt, settings, raw answer, parsed pick, model
  version, time, tokens and cost. The file is backed up, since it is the only
  copy of paid answers.
- Calls stop at the spending cap.

Size with the proposals of decisions 6 and 8: 1,800 calls for the test set
(360 problems × 5) and up to 7,200 for the development set, each prompt a few
thousand tokens (92 candidates and a few dozen features).

### 16. Changes after this phase (decided 2026-12-04)

- `rules.md` is not edited once committed. A change is a dated entry at its
  end, with the reason, written before anyone looks at the data it affects.
- Each deferred decision is added the same way, by the point the table at the
  top gives for it.
- Three changes are allowed without asking: the cuts in decision 3's order,
  for time reasons; removals from the candidate list through the screening
  rule; and more test problems through the power check (decision 17). Any
  other change needs your approval and is reported as a deviation in the
  write-up.
- The test problems are generated in Phase 5 and not opened until Phase 10.

### 17. Power check (deferred to the start of Phase 3)

Proposal: before the big run, Phase 3 uses the pilot to measure how much
scores vary between runs, between problems of one family and between
families, and simulates the final Wilcoxon test with those spreads. If the
chance of finding a true difference of 0.25 at Holm's strictest level
(α = 0.05/3) is below 80%, the test problems per family go from 5 to 10 before
Phase 5 starts. More problems, not more runs, is the fix, because the test
compares families and problems within a family.

Alternatives discussed: a fixed test size with no check; or twice the test
problems from the start, whether needed or not.

## Cost on this computer

In the practice runs (27 November, 15 workers busy), one evaluation took 86,
94 and 178 microseconds in d = 5, 10 and 20 on plain BBOB functions,
counting the algorithm's own work. On MA-BBOB problems the function itself
costs 22, 38 and 75 microseconds instead of 1 to 3 (measured 2026-12-04), so
an evaluation takes about 107, 130 and 250 microseconds.

| Setup (92 candidates, d = 5, 10 and 20, B = 2,000 × d) | CPU hours | Days on 15 workers |
|---|---|---|
| Proposals of decisions 6 and 8: MA-BBOB, 20 development problems per family, 10 development and 30 test runs | about 2,930 | about 8 |
| The same on plain BBOB functions | about 2,120 | about 6 |
| MA-BBOB after the first cut (10 development problems per family) | about 2,100 | about 6 |
| MA-BBOB after both cuts (also 15 test runs) | about 1,470 | about 4 |

Screening, features, the SBS's full-budget runs and the power-check pilot add
to this. Phase 3 replaces every figure here with measured ones.

## Timeline

The work is for a thesis and a paper drawn from it, to be finished in under 3
months. The project plan's Phases 2 to 10 take about 6 to 10 weeks with Phases
3 and 4 run side by side and Phases 7 and 8 side by side, and the write-up 3
to 6 weeks: 9 to 16 weeks in all. The deadline holds only near the short end,
so:

- Phase 11 (real-world check and tool) is skipped unless time is left after
  Phase 10.
- Phases 3 and 4 run side by side, and so do Phases 7 and 8.
- The cut order in decision 3 is ready if Phase 3's timing shows the study does
  not fit.
- The deferred decisions are made on time, at the points listed at the top, so
  no phase waits on them.

## Outputs

| File | What it is |
|---|---|
| `documents/planning/phase1/rules.md` | the rules, one section per decision, with the answers you approved and the deferred decisions with their deadlines |
| `documents/context/phase1_context.md` | what was decided, when and why, including what you changed in this plan |
| `documents/planning/project_plan.md` | the Phase 1 section and the later phases updated to agree with the rules, for example the four folds in Phases 5, 7 and 10, the power check in Phase 3 and the deferred decisions at the start of Phases 2, 3, 4, 5 and 8 |
| `documents/CURRENT_STATE.md` | R2 closed and Phase 1 marked done |

## Done when

Every decision has an answer you approved or is deferred with the point by
which it is decided, `rules.md` is committed and pushed, and the project plan
agrees with it.

## Stop points

| Step | Ask before going on? |
|---|---|
| Approve this plan, with your answers to the questions | done 2026-12-04 |
| Write `rules.md` and update the project plan | done 2026-12-05 |
| Commit and push `rules.md`, which is frozen from then on | done 2026-12-05, with your approval |
