# Phase 1 plan: experimental rules

Drafted 2026-11-23 for review. Phase 1 runs no code. It ends with
`planning/phase1/rules.md`, the rules every later phase follows. Once
`rules.md` is committed it is not edited: a later change is added at its end
as a dated entry with the reason, written before anyone looks at the data the
change affects.

## Goal

Decide, before any study data exists, everything that could otherwise be
chosen after seeing results: which candidates are compared, on which problems,
with what budget, how a run is scored, how the methods are compared and
tested, and what the LLM is shown.

## What Phase 0 hands to this phase

| From Phase 0 | What Phase 1 decides |
|---|---|
| D16: every mealpy setting except population and generations stays at mealpy's default; DE's default F = 0.1 is far below the usual values; SA ignores its population | the fixed settings of each candidate (decisions 1 and 2) |
| D15 and D17: an algorithm can report a best it never evaluated; algorithms spend different numbers of evaluations per generation, and several plan their search on the generation count | how the budget is counted and enforced (decision 4); Phase 2 implements it |
| D18: AO, AOA and mealpy's CMA_ES were worse than random search in the Phase 0 check | the rule Phase 3 uses to drop candidates (decision 13) |
| D12: 16 of the 24 home-made BBOB classes are wrong | problems come from ioh only (decision 6) |
| D4 and D10: the prompt contains the problem's name, a failed LLM call becomes a rule-based pick, and failed runs are not recorded | what the LLM sees and how failures are scored (decisions 12 and 15) |
| R2, open with you | LLM, budget per run, dimensions (decisions 3, 5 and 15) |

## What this review changes in the project plan's list

The Phase 1 section of [../project_plan.md](../project_plan.md) lists 11
decisions. Checked against the code and the Phase 0 results, four things
change:

1. The planned statistics could never give a significant result. The plan
   tests per-family means with the Wilcoxon signed-rank test, on families held
   out once. If a fifth of the 24 functions are held out, that is 5 pairs, and
   the smallest two-sided p-value the test can produce is 2/2^5 = 0.0625,
   whatever the data. Holding out more families leaves fewer for training, and
   Holm's correction over three tests raises the bar further. Decision 7
   replaces the single split with four folds, which gives 24 test families.
2. Candidates: 95, not 96. SA's three population sizes are one candidate run
   three times (D16), so SA counts once; DE gets a usual value of F; and a
   working CMA-ES is proposed (decisions 1 and 2).
3. Rules that were missing: how the budget is counted (D15, D17), how failed
   runs and invalid LLM answers are scored, the Phase 3 screening rule (D18),
   what each run records, and how a rule may change later.
4. One detail was wrong: `requirements.txt` pins `google-genai` 2.21.0 and
   `openai` 3.6.0, but the code imports the older `google.generativeai`, which
   is not installed (D4). Phase 8 rewrites the call for the provider chosen.

## Decisions

Each decision has a recommendation and the reason for it. The ones marked
"your call" need your answer; the others are proposals you can accept or
change.

### 1. Candidates

Recommendation: 95 candidates before screening.

| Candidates | Count |
|---|---|
| `ea`: 8 operator combinations (2 selections × 2 crossovers × 2 mutations) × population 20, 50 or 100 | 24 |
| 23 mealpy algorithms × population 20, 50 or 100 | 69 |
| mealpy SA, once, with its default population of 2: it works on a single solution, so a larger population only spends evaluations at the start | 1 |
| CMA-ES from the `cma` package (pycma), with its own default population size (your call, below) | 1 |

The number of generations is no longer a setting. Under a fixed budget it
follows from the budget and the population (decision 4). Random search is not
a candidate; it is the reference in screening and in reports.

Your call: add pycma's CMA-ES? mealpy's CMA_ES was worse than random search on
the rotated ellipsoid and the rotated Rastrigin in Phase 0, while a correct
CMA-ES is usually among the strongest methods on BBOB-type problems. Without
one, the single best solver (SBS) is likely weaker than in published studies,
and a weak SBS makes any selector look better than it is. The `cma` package is
not installed yet. I recommend adding it and leaving mealpy's CMA_ES to the
screening like every other candidate.

### 2. Fixed settings of each candidate (D16)

Recommendation: mealpy's defaults, except where a default is outside the
values the algorithm's own literature uses. In the defaults Phase 0 listed
(`results/phase0/audit_algorithm_defaults.csv`), one is clearly outside: DE's
scale factor F = 0.1, which becomes 0.5 (F is usually 0.5 or more, Storn and
Price 1997). Everything else stays at its default, including PSO's w = 0.4
and c1 = c2 = 2.05, which are unusual as a pair but each within published
values. The `ea` keeps its textbook operator values (phase0_context §8.2).
`rules.md` lists every candidate's final values.

Why a rule instead of tuning: tuning each algorithm on BBOB functions would use
the functions the test problems are built from. A rule fixed in advance gives
every method the same untuned set to choose from.

### 3. Budget per run (your call, R2)

Recommendation: B = 1,000 × d evaluations per method and problem, which is
5,000 in dimension 5 and 10,000 in dimension 10. This is the budget the
Phase 0 check used; at it, the stronger candidates got close to the optimum
on the simple functions (phase0_context §8.2).

The budget is fixed here. If Phase 3 shows the study does not fit the time
available, the cuts are made in this order, using timing alone: dimension 20
(if chosen), then the number of development problems per family, down to 10.
The budget itself does not change.

### 4. How the budget is counted (D15, D17)

- An evaluation is one call of the objective. The feature sample, any trial
  runs and the final run all count.
- Every method gets the same total budget B. A method that uses features
  spends S evaluations on the sample (decision 10) and B − S on the run of the
  candidate it chose. The SBS uses no features, so its run gets all of B.
- A run stops at its last allowed evaluation, even in the middle of a
  generation. No call beyond the budget is made.
- Each algorithm's number of generations is set from its budget and its
  evaluations per generation, because several algorithms plan their search on
  the generation count (D17). Phase 2 implements this and checks the real
  count.
- A run's result is the best value among the points it evaluated, recorded by
  a wrapper around the objective, never the algorithm's own report (D15).
- Every run records its best value so far at every 5% of its budget and at
  the end. Later phases can then score races and partial budgets from the
  stored runs without running anything again.
- The feature sample is not reused as the first population. Reuse would
  recover part of the sample's cost [kerschke2019automated], but it changes
  how every candidate starts and needs a hook in every algorithm. Cold starts
  are simpler and keep the feature cost visible.

### 5. Dimensions (your call, R2)

Recommendation: 5 and 10. RQ3 needs at least two. Add 20 only if Phase 3 shows
there is time: it alone would cost more than 5 and 10 together.

### 6. Problems

Recommendation: every problem is an MA-BBOB problem from ioh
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

Counts: 20 development problems per family and dimension (480 per dimension)
and 5 test problems per family and dimension (120 per dimension). Test
problems use their own seeds and stay sealed until Phase 10.

### 7. Families and the train/test split

Recommendation: four folds over the 24 BBOB functions.

- The 24 functions are split into 4 folds of 6. Each fold gets one function
  from each of BBOB's five groups (separable; low or moderate conditioning;
  high conditioning; multimodal with adequate global structure; multimodal with
  weak global structure) plus one more, assigned with a recorded seed.
- A problem's family is its largest-weight function, so there are 24 families,
  and every problem is built from one fold's functions only (decision 6).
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
(see "What this review changes"). Four folds give 24. The price is that no
problem mixes functions from different folds, which narrows the problems
compared with MA-BBOB's own random draws.

### 8. Runs per candidate and problem

Recommendation: at least 5 runs on each development problem and 10 on each
test problem. Phase 3 measures the spread between seeds and may raise these
numbers if the spread is large and time allows, never lower them. The score of
a candidate on a problem is the mean over its runs (decision 11).

### 9. Seeds

Recommendation: separate seed ranges that never overlap, and every seed
written into the row it produced.

| Purpose | Seeds |
|---|---|
| Fold assignment | 1 |
| Development problems | 10,000 to 19,999 |
| Test problems (sealed) | 90,000 to 99,999 |
| Feature samples, including Phase 4's 10 per problem | 100,000 to 199,999 |
| Runs | from 1,000,000, computed from the problem and the run number; every candidate gets the same seed on the same problem and run |
| LLM calls | the provider's seed option, if it has one, with the repeat number |

Phase 2 checks that the ranges do not overlap.

### 10. Features

Recommendation:

- The pflacco groups [prager2024pflacco] that need no evaluations beyond the
  sample: ELA meta-model, ELA distribution, ELA level set, PCA, nearest-better
  clustering, dispersion and information content. Not used: groups that spend
  extra evaluations (ELA local search, curvature and convexity, hill climbing,
  gradients, local optima networks) and cell mapping, which needs several
  points in each of 3^d or more cells, far more than this sample has in
  dimension 5 and above.
- One Sobol sample of S = 50 × d points per problem: 250 in dimension 5 and
  500 in dimension 10, which is 5% of the budget [renau2020sampling].
- The sample's f values are scaled to [0, 1] before any feature is computed.
  MA-BBOB problems differ in scale, and a feature that depends on the scale
  would let a model tell problems apart by scale alone.
- Phase 4 computes the features from 10 sample seeds per problem and drops a
  feature if it is constant, missing on more than 5% of problems, or unstable:
  its spread across one problem's sample seeds is more than half its spread
  across problems (comparing standard deviations).

### 11. Performance measure

Recommendation:

- A run's score is log10 of its precision at the end of its budget, where the
  precision is f_best − f_opt with a floor of 1e-8, so the score runs from −8
  (optimum reached to BBOB's usual final target) upward. MA-BBOB problems
  provide f_opt.
- A candidate's score on a problem is the mean of its runs' scores.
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

### 12. Failed runs and invalid answers (D4, D10)

- A run that crashes or returns a non-finite value is recorded as a failure,
  with its error. It is scored as the worst score of any run on that problem,
  and every report counts failures.
- An LLM answer that names no valid candidate, or a call that fails, is
  recorded as invalid. That pick is scored as random choice: the mean score of
  all candidates on the problem. It is never replaced by another method's
  pick, and the invalid rate is reported.

### 13. Screening rule for Phase 3 (D18)

Recommendation: Phase 3 runs every candidate on the 24 BBOB functions from ioh
(instance 1) in dimension 5, with 5 seeds and budget B − S, and runs random
search with the same budget as the bar. A candidate is dropped if:

- any of its runs crashes or gives a non-finite value after Phase 2's fixes,
  or
- its median score is not better than random search's median on any of the 24
  functions.

Two candidates whose median scores differ by less than 0.1 on every function
are duplicates, and the one listed first is kept. Every dropped candidate is
listed with its numbers.

Why so lenient: a candidate that is poor on average can still be the best
choice on some problems, and those problems are what selection is for. The
rule removes only candidates that are useless everywhere. Screening uses the
plain BBOB functions that all problems are built from, but it applies to every
method alike, so it favours none of them.

### 14. Statistics

Recommendation:

- The unit is the family. A method's family score is its mean score over the
  family's test problems in both dimensions, so there are 24 pairs per
  comparison.
- Three confirmatory tests: RQ1, meta-learner against LLM; RQ2, the combined
  method against the meta-learner and against the LLM. Each is a two-sided
  Wilcoxon signed-rank test on the 24 paired family scores, with Holm's
  correction over the three, at α = 0.05.
- Effect sizes: the median paired difference with a bootstrap 95% interval
  over families, and the share of the gap closed.
- Everything else is descriptive: results by dimension, by BBOB group and by
  surrogate uncertainty (RQ3), invalid rates and cost.
- Families in one fold share a trained meta-learner, so their scores are not
  fully independent. This is stated as a limitation.
- Phase 9 writes the exact pre-registration (which combined method, the final
  test list) before Phase 10 opens the test set.

### 15. LLM (your call, R2)

You choose the provider and model. Whichever it is:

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
- Calls stop at a spending cap you set.

Size: 1,200 calls for the test set (240 problems × 5) and up to 4,800 for the
development set, each prompt a few thousand tokens (95 candidates and a few
dozen features). The cost depends on the model you pick.

### 16. Changes after this phase

- `rules.md` is not edited once committed. A change is a dated entry at its
  end, with the reason, written before anyone looks at the data it affects.
- Two changes are allowed without asking: the cuts in decision 3's order, for
  time reasons, and removals from the candidate list through the screening
  rule. Any other change needs your approval and is reported as a deviation
  in the write-up.
- The test problems are generated in Phase 5 and not opened until Phase 10.

## Rough cost

The equal-budget part of the Phase 0 audit ran 2,623,969 evaluations in about
3.7 minutes on this computer, one core, dimension 5
(`results/phase0/audit_equal_budget_runs.csv`, timed from its files' write
times): about 84 microseconds per evaluation. With 95 candidates and the
counts above:

| | Dimension 5 | Dimension 10 |
|---|---|---|
| Development: 480 problems × 5 runs | 1.08 billion evaluations | 2.17 billion |
| Test: 120 problems × 10 runs | 0.54 billion | 1.08 billion |
| CPU hours at 84 µs per evaluation | about 38 | about 76, likely more |

That is about 115 CPU hours for dimensions 5 and 10: roughly 15 hours on 8
cores, or 30 on 4. Dimension 20 would add about 150 more. Screening, features
and the SBS's full-budget runs add a few hours. Phase 3 replaces these figures
with measured ones.

## What I need from you before writing rules.md

1. LLM provider and model, and a spending cap.
2. Budget: 1,000 × d, or another value.
3. Dimensions: 5 and 10, or 20 as well.
4. Add pycma's CMA-ES: yes or no.
5. Four folds (decision 7) instead of one held-out split: yes or no.
6. Your computer and time: how many CPU cores can run for how many days, and
   the deadline. This decides whether the problem counts in decision 6 fit.
7. Thesis or paper.

## Outputs

| File | What it is |
|---|---|
| `documents/planning/phase1/rules.md` | the rules, one section per decision, with the answers you approve |
| `documents/context/phase1_context.md` | what was decided, when and why, including what you changed in this plan |
| `documents/planning/project_plan.md` | the Phase 1 section and the later phases updated to agree with the rules, for example the four folds in Phases 5, 7 and 10 |
| `documents/CURRENT_STATE.md` | R2 closed and Phase 1 marked done |

## Done when

Every decision above has an answer you approved, `rules.md` is committed and
pushed, and the project plan agrees with it.

## Stop points

| Step | Ask before going on? |
|---|---|
| Approve this plan, with your answers to the questions above | yes |
| Write `rules.md` and update the project plan | no |
| Commit and push `rules.md`, which is frozen from then on | yes |
