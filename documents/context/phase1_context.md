# Phase 1 context: experimental rules

Plan: [../planning/phase1/phase1_plan.md](../planning/phase1/phase1_plan.md).
Rules: [../planning/phase1/rules.md](../planning/phase1/rules.md).
Results: none. Phase 1 runs no study code; the practice runs that informed the
budget (§3) used plain BBOB functions only and are not study data.
Status: closed on 2026-12-05, when `rules.md` was committed and pushed with
the owner's approval. `rules.md` is frozen from then on.

## 1. Timeline

| Date | What |
|---|---|
| 2026-11-23 | First draft of the Phase 1 plan, committed on `main` (`339303e`) |
| 2026-11-25 | Owner's decision: dimensions 5, 10 and 20 always; if compute is short, never cut d = 20 |
| 2026-11-26 | Plan revised: lessons from round one, four folds instead of one held-out split, 17 decisions, a cost table |
| 2026-11-26 to 2026-12-01 | Practice runs on the `practice-runner` branch to test the budget rules (§3) |
| 2026-12-01 | `practice/budget_test.py`: one script for the whole practice pipeline; the earlier practice scripts and results deleted at the owner's request |
| 2026-12-04 | The owner went through every decision again: 10 decided, 7 deferred to the phase that needs them (§2); MA-BBOB evaluation cost measured |
| 2026-12-05 | Plan checked and corrected (§4); `rules.md` written; project plan and `CURRENT_STATE.md` updated; all committed and pushed with the owner's approval, closing Phase 1 |

## 2. Decisions, 2026-12-04

Decided:

| Rule | Owner's answer | Against the plan of 2026-11-26 |
|---|---|---|
| 1 Candidates | 92: pycma's CMA-ES added, mealpy's CMA_ES dropped; population a choice of 20, 50 or 100 | the plan had 95, with mealpy's CMA_ES left to screening |
| 2 Fixed settings | mealpy 3.0.2 defaults, DE's F = 0.5 | as recommended |
| 3 Budget | 2,000 × d | the plan recommended 1,000 × d; the practice runs changed the recommendation |
| 5 Dimensions | 5, 10 and 20 | confirmed |
| 7 Split | four folds | as recommended |
| 9 Seeds | separate ranges, global generators reset before every run | the reset was added after the practice runs |
| 10 Features | 7 pflacco groups, 50 × d Sobol points | as recommended |
| 11 Score | mean over runs of the log10 distance to the optimum | as recommended |
| 14 Statistics | Wilcoxon signed-rank with Holm's correction; smallest difference worth finding 0.25 | as recommended |
| 16 Changes | dated entries before the data they affect | as recommended, with the deferred decisions added the same way |

Also decided: the work becomes a thesis and a paper drawn from it, and it is
to be finished in under 3 months.

Deferred, by the owner's choice, to the phase that works on them:

| Rule | Decided by |
|---|---|
| 4 How the budget is counted | Phase 2, before the run code is written |
| 12 Failed runs and invalid answers | Phase 2, before any Phase 3 run |
| 13 Screening | the start of Phase 3 |
| 17 Power check | the start of Phase 3 |
| 6 Problems | before Phase 4 |
| 8 Runs per candidate and problem | before Phase 5 |
| 15 LLM provider, model, repeats and spending cap | the start of Phase 8 |

Each keeps the plan's proposal and alternatives, so the later choice starts
from them. Rule 16 makes each a dated entry in `rules.md`, written before any
data it affects exists.

## 3. Practice runs, 26 November to 1 December

These runs tested the budget rules on plain BBOB functions from ioh. They are
on the `practice-runner` branch and are not part of `results/`.

1. Two rules on F15 in d = 5 and 10, with SHADE, PSO and GWO at populations
   20, 50 and 100, 10 seeds. With 2,000 × d, SHADE did best with population 20
   (median 1.08 in d = 5, 8.29 in d = 10); with 2,000 × population, with
   population 100 (2.46e-5 and 3.19), the setting that got five times the
   evaluations.
2. Cross-checks of that run: medians recomputed with pandas; 24 of 24 reruns
   identical; f(x_opt) − f_opt = 0 for ioh's F15; scipy's differential
   evolution showed the same reversal; Mann-Whitney tests. The checks found
   that mealpy's SHADE draws from numpy's global generator, so a result
   depended on the jobs run before it in the same worker. Resetting the global
   generators before every run fixed it; only SHADE's numbers changed.
3. Population fixed per dimension (50, 70 and 90 in d = 5, 10 and 20): both
   rules are fair, and SHADE was best in every cell. GWO read at the shorter
   budget inside its longer runs was worse than its own short runs (10.6
   against 5.53, 43 against 32.7, 139 against 111), because it plans its
   search over all its generations.
4. 2,700 runs: F10, F15 and F21; SHADE, PSO, GWO, DE and GA; 30 runs; d = 5,
   10 and 20; both rules; 31.9 minutes on 15 workers. SHADE had the lowest
   median in all 18 blocks. 2,000 × population used 7.0 CPU hours against
   0.94 and left 112 runs tied at the optimum against 34. mealpy's CMA_ES,
   first chosen as the fifth algorithm, crashed in all 12 long runs tried in
   d = 5 and 10 (covariance matrix not positive definite) and made no progress
   after 40,000 evaluations in d = 20, so GA replaced it. pflacco gave 55
   features per problem, identical when computed twice.
5. Checks of the 2,700 runs: every number in the per-run report matched the
   raw runs; 45 of 45 randomly chosen reruns were identical, and 180 of 180
   overlapping runs matched the earlier run. ioh's F10, F15 and F21 match the
   official COCO source in every line checked. Runs end exactly on the local
   minima the definitions predict: on F15, PSO's runs on sums of the
   one-dimensional Rastrigin minima (92 of 124), and on F21, SHADE's and PSO's
   runs on the peak levels T_osz(10 − w_i)² (173 and 168 of 180). Five pflacco
   features recomputed by hand matched to about 1e-15; pflacco's quadratic
   model with interactions has 820 terms in d = 20 for 1,000 points.
6. `practice/budget_test.py` (2026-12-01) runs the whole practice pipeline in
   one command and stores each run's fitness value and f − f_opt. A 2-run test
   reproduced the 2,700-run results exactly (180 of 180).
7. MA-BBOB cost (2026-12-04): one evaluation of ioh's `ManyAffine` took 22,
   38 and 75 microseconds in d = 5, 10 and 20, against 1 to 3 for a plain
   BBOB function. With the algorithms' own work (86 to 178 microseconds per
   evaluation in the practice runs), MA-BBOB runs take about 1.25 to 1.4 times
   as long.

## 4. Check of the plan, 2026-12-05

Before `rules.md` was written, the plan was checked against the code and the
project plan. The mealpy registry has 24 algorithms, 22 without SA and CMA_ES,
which confirms 92 candidates; `cma` is not installed. Four statements were
narrowed to what the evidence shows (the CMA_ES crashes, budgets per
dimension in COCO, the match with COCO's code, and the reason screening on
plain BBOB is fair). One gap was added: pycma has no default start point or
step size and stops once it converges, so its settings and a restart rule are
open points for Phase 2 (rules 2 and 4).

## 5. What `rules.md` adds to the plan

Three details the plan gave only in words are now exact:

- the run seed, 1,000,000 + 1,000 × p + r for problem index p and run number
  r (rule 9);
- how the folds are drawn with seed 1 (rule 7);
- the feature stability test: the mean within-problem standard deviation
  across sample seeds against the standard deviation of the per-problem means
  (rule 10).

For the deferred rules, `rules.md` records what is already fixed elsewhere:
research gap condition 3 (the feature sample counts against the budget) for
rule 4; condition 4 (the prompt holds only feature values and the candidate
list) for rule 15; and the project plan's rules on recording failures and
listing screening removals for rules 12 and 13. Condition 4 is narrower than
the plan's LLM proposal, which adds the features' meanings, the dimension and
the budget; rule 15 lists this as a point to settle in Phase 8.

## 6. Defects

| Defect | Change |
|---|---|
| D5 (Phase 2) | also: mealpy's SHADE draws from numpy's global generator; rule 9 resets the global generators before every run |
| D16 (Phase 1) | settled by rule 2; Phase 2 passes the settings to mealpy |
| D18 (Phase 3) | mealpy's CMA_ES is no longer a candidate (rule 1); AO and AOA go to screening |

Phase 2 also adds `cma` to `.venv` and `requirements.txt` and settles pycma's
start point, step size and restarts (rules 2 and 4).

## 7. Open items

| Item | When |
|---|---|
| Rules 4 and 12 | Phase 2 |
| Rules 13 and 17 | the start of Phase 3 |
| Rule 6 | before Phase 4 |
| Rule 8 | before Phase 5 |
| Rule 15 | the start of Phase 8 |
| `practice/budget_test.py` on `practice-runner`: keep in git or not | the owner |
