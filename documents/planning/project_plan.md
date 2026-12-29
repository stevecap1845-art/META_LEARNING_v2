# Project plan

Written 2026-11-20 from [../research/research_gap.md](../research/research_gap.md).
Keys in brackets point to [../research/references.bib](../research/references.bib).
The plan before the restart is kept in
[../archive/project_plan_before_restart.md](../archive/project_plan_before_restart.md)
and is not used.

## Goal

Meta-learner or LLM? Given an unseen continuous optimisation problem, choose an
algorithm and its settings from the problem's pflacco landscape features, once
with a meta-learner trained across many problems and once with an LLM given
the same features. Compare the two at an equal budget, test whether combining
them beats both, and find out where each one wins.

| # | Research question |
|---|---|
| RQ1 | On unseen problems and at an equal budget, how does a pflacco-based meta-learner compare with an LLM given the same features? |
| RQ2 | Does combining them beat both: the LLM's suggestions scored by the surrogate, or the surrogate's uncertainty deciding which recommendation to trust? |
| RQ3 | On which kinds of problems, and in which dimensions, does each one win? |

## How the working plan maps onto the phases

| Step of the working plan | Phase |
|---|---|
| 1. Extract landscape features with pflacco | 4 |
| 2. Run algorithm + setting combinations several times and find the best | 3 (pilot), 5 (full dataset), 6 (best per problem) |
| 3. Build the surrogate and the meta-learner side by side | 7 |
| 4. Give the same features to an LLM and get its recommendation | 8 |
| 5. Compare the two and choose the better one | 9 (on training data), 10 (on unseen problems) |

## Phases at a glance

| Phase | Name | Question it answers | Depends on | Effort (rough) |
|---|---|---|---|---|
| 0 | Environment and code health | Does the code run, and what is broken? | none | 1 to 2 days (done) |
| 1 | Experimental rules | What are the rules every later phase follows? | 0 | 1 to 2 days (done) |
| 2 | Code foundations | Can every candidate run fairly, seeded and within budget? | 1 | 1 to 2 weeks (done) |
| 3 | Screening and timing pilot | Which candidates work, and what does the full study cost? | 2 | 3 to 5 days (done) |
| 4 | Landscape features | Are the pflacco features stable and affordable? | 2 | 3 to 5 days (done) |
| 5 | Performance dataset | How does each candidate do on each problem? | 3, 4 | about 2 weeks, mostly compute (done) |
| 6 | Baselines | What is the bar to beat? | 5 | 2 to 3 days (done) |
| 7 | Surrogate and meta-learner | How well does the meta-learner choose on problems it has not seen? | 5, 6 | 1 to 2 weeks (done) |
| 8 | LLM recommender | How well does the LLM choose from features alone? | 4, 6 | 1 to 2 weeks |
| 9 | Combining the two | Which combination works best on training data? | 7, 8 | 1 week |
| 10 | Main experiment | RQ1 to RQ3 on unseen problems, run once | 9 | 1 week |
| 11 | Real-world check and tool (optional) | Do the findings hold on real problems, and does the runner work end to end? | 10 | 1 to 2 weeks, only if time is left |
| 12 | Write-up | Thesis chapters and a paper drawn from them | 10 | 3 to 6 weeks |

Phases 3 and 4 are independent of each other, and so are Phases 7 and 8. The
work is to be finished in under 3 months (decided 2026-12-04), so each pair
runs side by side and Phase 11 is skipped unless time is left after Phase 10:
Phases 2 to 10 take about 6 to 10 weeks and the write-up 3 to 6. The efforts
are guesses for one person working part time; Phase 3 replaces the compute
estimates with measured ones.

```
0 → 1 → 2 → 3 ┐
          └→ 4 ┴→ 5 → 6 ┬→ 7 ┐
                        └→ 8 ┴→ 9 → 10 → 11
                                      └→ 12
```

## How every phase is run

- Before starting, write `planning/phase<N>/phase<N>_plan.md`: the tasks in
  more detail, the decisions needed, and the checks that mark it done.
- While working, keep `context/phase<N>_context.md`: what was done, found and
  decided, with dates and commits.
- Results go only into `results/phase<N>/`, and each file is listed in
  `results/README.md`.
- A phase is done when every item under "Done when" holds. Then update
  `CURRENT_STATE.md`, commit and push.
- Seeds everywhere. A failed run is recorded as a failure, never silently
  replaced.
- The test problems, generated in Phase 4 and run in Phase 5, are not looked
  at until Phase 10.

## Phase 0: Environment and code health

Show that the environment can be rebuilt and find out what in the code is
broken, before any research. Done: the checks ran on 2026-11-20 and the phase
was closed on 2026-11-23 (see
[../context/phase0_context.md](../context/phase0_context.md)).

Tasks:
1. Done: Python 3.11.9 in the project folder, `.venv` and `.venv-pflacco` from
   the pinned files, git and GitHub, baseline tests (54 pass).
2. Done 2026-11-20: Part B of `planning/phase0/phase0_plan.md` rewritten from
   this repository's code, with a defect register (D1 to D14), and run. The
   defects (D1 to D15 after the run, D1 to D18 after the follow-up audit in
   task 5) and the phase that fixes each are in the Phase 0 context document,
   §6.
3. Done 2026-11-20 (health check C1 and C3): import every module; run every
   algorithm on a tiny problem twice with the same seed and check it
   finishes, gives a finite result, repeats exactly and stays within its
   budget.
4. Done 2026-11-20: list every defect found, including the four known ones in
   `CURRENT_STATE.md`, and decide for each: fix in Phase 2, or leave.
   Outcome: each defect is fixed in the phase that first uses that part of
   the code, so some go to phases other than 2 (context §6).
5. Done 2026-11-20, added after task 2: a follow-up audit of the 24 BBOB
   classes, the algorithms' settings and what `experiment_runner.py` runs
   (`scripts/phase0_audit.py`, context §8).

Outputs: `results/phase0/health_report.txt` and the audit files
`results/phase0/audit_*`, a defect list with decisions in the Phase 0 context
document.

Done when: every module imports, every algorithm has been run, and every
defect has a decision.

## Phase 1: Experimental rules

Fix the rules before any data exists, so that no choice is made after seeing
results. This phase is a decision document, with no code. Done: the rules
were committed and pushed on 2026-12-05 in [phase1/rules.md](phase1/rules.md),
which closed the phase. The plan, with
every proposal and the alternatives discussed, is
[phase1/phase1_plan.md](phase1/phase1_plan.md), and the record is
[../context/phase1_context.md](../context/phase1_context.md).

Decided on 2026-12-04: 92 candidates, with population a choice of 20, 50 or
100 (rule 1); mealpy's defaults with DE's F = 0.5 (rule 2); 2,000 × d
evaluations per run (rule 3); dimensions 5, 10 and 20 (rule 5); four folds
over the 24 BBOB functions (rule 7); seed ranges and a reset of the global
generators before every run (rule 9); 7 pflacco groups from 50 × d Sobol
points (rule 10); the mean log10 distance to the optimum as the score (rule
11); Wilcoxon signed-rank tests on 24 family scores with Holm's correction and
a smallest difference of 0.25 (rule 14); dated entries for any change (rule
16).

Deferred to the phase that needs them, each decided before the data it
affects exists:

| Rule | Decided |
|---|---|
| 4 How the budget is counted | Phase 2, before the run code is written |
| 12 Failed runs and invalid answers | Phase 2, before any Phase 3 run |
| 13 Screening, 17 Power check | at the start of Phase 3 |
| 6 Problems | before Phase 4 |
| 8 Runs per candidate and problem | before Phase 5 |
| 15 LLM provider, model, repeats and spending cap | at the start of Phase 8 |

Outputs: `planning/phase1/rules.md`, `context/phase1_context.md`.

Done when: every decision has an answer or is deferred with the point by which
it is decided, and `rules.md` is committed and pushed.

## Phase 2: Code foundations

Make the code able to run the study fairly. Every change comes with a test.
Done: closed on 2026-12-05
([phase2/phase2_plan.md](phase2/phase2_plan.md),
[../context/phase2_context.md](../context/phase2_context.md)); the new modules
are in `aad/` and the checks in `results/phase2/`.

Tasks:
1. First decide rules 4 (how the budget is counted) and 12 (failed runs and
   invalid answers), and add them to `rules.md` as dated entries.
2. Fix the defects that Phase 0 sent here, starting with the PSO fallback in
   `build_algorithm` (`aad/evolutionary_algorithm.py:221`).
3. A fixed evaluation budget for every candidate, `ea`, mealpy and pycma
   alike, counted as rule 4 says, with a check that counts real evaluations.
4. Seeds passed to every algorithm, with the global generators reset before
   every run (rule 9), so that the same seed gives the same result.
5. The 92 candidates of rules 1 and 2 as one module that every later phase
   imports, including DE with F = 0.5 and pycma's CMA-ES (`cma` added to
   `.venv` and `requirements.txt`).
6. A bridge to `.venv-pflacco`: run pflacco there and write the features to a
   file the main environment reads (rule 10).
7. Failed runs recorded as failures and scored as rule 12 says (today a
   failure becomes 1e12 with no warning).
8. Scoring helpers for the performance measure of rule 11.

The seeded problem generator moves to Phase 4, which starts by deciding the
problems (rule 6).

Outputs: code changes and tests, `results/phase2/test_report.txt`.

Done when: all tests pass, and every candidate runs on a tiny problem within
budget and repeats exactly with the same seed.

## Phase 3: Screening and timing pilot

Find out which candidates are worth keeping and what the full study will cost,
before spending the compute. Done: closed on 2026-12-07
([phase3/phase3_plan.md](phase3/phase3_plan.md),
[../context/phase3_context.md](../context/phase3_context.md)); the results are
in `results/phase3/`. All 92 candidates are kept, and Phase 5 is estimated at
about 6.6 days on 15 workers, with no time limit set. The power check (task 4)
moved to before Phase 5 by a dated entry for rule 17.

Tasks:
1. First decide rules 13 (screening) and 17 (power check), before any
   screening run, and add them to `rules.md`.
2. Run every candidate on a small pilot set (for example the 24 plain BBOB
   functions in dimension 5) with a few seeds.
3. Drop candidates by the screening rule. Each one dropped is listed with its
   evidence.
4. Measure the time per run and the spread of results between seeds, and run
   the power check.
5. From those, estimate the compute for Phase 5, as input to rule 8 (runs).
   If it does not fit, cut in rule 3's order; dimension 20 and the budget are
   never cut.

Outputs: `results/phase3/screening.json`, a timing table, a cost estimate,
the final candidate list.

Done when: the candidate list is final and the Phase 5 cost fits the time
available.

## Phase 4: Landscape features

Generate the training and the test problems as separate files, the training
set first, compute pflacco features for both, and check on the training
problems that the features are stable and affordable. Plan:
[phase4/phase4_plan.md](phase4/phase4_plan.md). Done: closed on 2026-12-07
([../context/phase4_context.md](../context/phase4_context.md)); the results
are in `results/phase4/`. 1,440 training problems with features from 10
samples each, then 720 MA-BBOB and 72 BBOB test problems with one sample
each; the stability test keeps 32 of the 55 features.

Tasks:
1. First decide rule 6 (problems) and add it to `rules.md`. Done 2026-12-05;
   the generator's details, rule 10's stability test and the timing of rule
   17 followed on 2026-12-07.
2. A seeded problem generator for those problems, with the four folds of rule
   7 (moved from Phase 2).
3. The training set: its problem file, then the feature groups of rule 10
   from 10 Sobol sample seeds per problem. Drop the features that rule 10's
   stability test rejects, on the training problems only, and record each
   feature group's cost.
4. The test set, after the training set and in separate files: the MA-BBOB
   test problems (10 per family and dimension, for the power check) and the
   72 BBOB problems of instance 2, with features from one sample each.

Outputs: `results/phase4/problems_train.csv` and `features_train.csv`, a
stability table and the kept features; `problems_test.csv`,
`problems_test_bbob.csv` and their features.

Done when: every problem has its feature rows, the training and test files
share no problem, and the kept features and their cost are listed.

## Phase 5: Performance dataset

Step 2 of the working plan at full scale: run every candidate on every problem
several times. This dataset feeds every later phase.

Plan: [phase5/phase5_plan.md](phase5/phase5_plan.md).

Tasks:
1. First decide rule 8 (runs per candidate and problem) and add it to
   `rules.md`. Done 2026-12-07: 30 runs on each training and each test
   problem.
2. A runner that runs in parallel, writes each result as soon as it finishes,
   and resumes after an interruption.
3. A trial on a few training problems, whose results the owner checks before
   the training runs; it also measures the speed with 15 and 23 workers.
   Done 2026-12-07 and 2026-12-08: 5,520 runs, all checked. It also showed
   Windows running the runs at half speed in the background, which the
   runner now prevents.
4. Build the training set: every candidate × every development problem × the
   runs of rule 8, split over four computers by problem (about 3.5 days,
   2026-12-08). Done 2026-12-18: all 3,974,400 runs, none failed.
5. Right after, decide rule 17 (power check) with the owner, from how much
   scores vary between the development problems of a family: it sets whether
   5 or 10 MA-BBOB test problems per family are run. Done 2026-12-18: 10.
6. Build the test set the same way, straight after, then leave it unopened
   until Phase 10. Split over four computers like the training (2026-12-18).
   Done 2026-12-21: all 2,185,920 runs, none failed, only counted.
7. Integrity checks: no missing cells, every failure recorded, seeds as
   rule 9 says. Done 2026-12-21, for both sets.

Outputs: `results/phase5/performance_train.csv`,
`results/phase5/performance_test.csv` and the BBOB test set's, an integrity
report. The raw runs stay on the owner's computer, outside git, with a
backup.

Done when: both sets are complete and pass the integrity checks.

## Phase 6: Baselines

Set the bar the meta-learner and the LLM have to beat, on training data only.

Plan: [phase6/phase6_plan.md](phase6/phase6_plan.md). It also runs the SBS's
own runs at the full budget (rule 4), which Phase 5 left to it.

Tasks:
1. SBS: the single candidate that is best on average.
2. VBS: the best candidate for each problem. It is the ceiling, and it is what
   step 2 of the working plan finds when it tries everything.
3. Random choice.
4. The gap between SBS and VBS, overall, by family and by dimension. A small
   gap means there is little to win.
5. Optionally, irace tuned on the training problems [lopezibanez2016irace].
   Left out, the owner's decision of 2026-12-21: neither R nor irace is
   installed, tuning would take days of runs, and no research question
   needs it.

Outputs: `results/phase6/baselines.json` and a short report.

Done when: SBS, VBS and random are computed and the size of the gap is known.

## Phase 7: Surrogate and meta-learner (RQ1)

Step 3 of the working plan. Train a surrogate across problems and use it to
recommend a candidate for problems it has not seen.

Plan: [phase7/phase7_plan.md](phase7/phase7_plan.md).

Tasks:
1. Train `SurrogateModel` on (features, candidate) → performance, with random
   forest and Gaussian process versions. One model per candidate, the owner's
   decision of 2026-12-24.
2. Evaluate by leaving one fold out at a time (rule 7), inside the
   development problems only.
3. Check whether the surrogate's uncertainty (`predict_with_uncertainty`) is
   higher where its recommendation is wrong. RQ2b depends on this.
4. Start `EA_Designer` from the trained surrogate and compare two variants: the
   surrogate's top pick directly, and the surrogate plus a short search on the
   problem, with the search cost counted in the budget.
   Changed, the owner's decision of 2026-12-24: a new small selector does
   this, and `EA_Designer` stays unused (D8). The short search is a race of
   the top 3, and a third variant keeps the SBS unless the surrogate predicts
   a gain of 0.25 or more.
5. Freeze the chosen surrogate and variant.

Outputs: `results/phase7/cv_results.json`, the frozen model, a report.

Done when: one surrogate and one meta-learner variant are chosen on training
data and saved, with the evidence for the choice.

## Phase 8: LLM recommender (RQ1)

Step 4 of the working plan. The LLM recommends a candidate from the feature
values alone.

Plan: [phase8/phase8_plan.md](phase8/phase8_plan.md).

Tasks:
1. First decide rule 15 (provider, model, repeats, spending cap and what the
   prompt holds), before any LLM call, and add it to `rules.md`. Decided on
   2026-12-29: Qwen3.8-27B on an H100, at no cost, asked five times per
   problem. The question adds the features' meanings, the dimension and the
   budget to the feature values. A new module does this, and `LLMDesigner`
   stays unused (D4).
2. A prompt as rule 15 says, with no problem name.
3. Validate each answer against the candidate list. An invalid or failed
   answer is recorded as such, never replaced by a rule-based pick.
4. Store every call: prompt, settings, raw answer, parsed pick, model version,
   time and tokens.
5. Develop the prompt on a small part of the development problems only. Then
   measure accuracy on the development families, how often repeated calls
   agree, the invalid-answer rate and the cost.
6. Freeze the prompt and model.

Outputs: `results/phase8/llm_calls_train.jsonl` (backed up, since it is the
only copy of the answers), a report, the frozen prompt.

Done when: the prompt is frozen and the training-set results and costs are
known.

## Phase 9: Combining the two (RQ2)

Step 5 of the working plan, decided on training data.

Variants:
1. The LLM's suggestions are added to the meta-learner's candidates and the
   surrogate scores them all.
2. The surrogate's uncertainty decides which recommendation to trust.
3. Both recommendations run for a short time and the better one gets the rest
   of the budget, with the race counted in the budget.

Tasks:
1. Evaluate each variant by leaving one fold out at a time (rule 7), within
   the development problems.
2. Choose one combined method.
3. Write the pre-registration for Phase 10: the exact methods, measures,
   tests and decision rules. It is not edited once committed.

Outputs: `results/phase9/combination_cv.json`,
`planning/phase10/preregistration.md`.

Done when: the pre-registration is committed.

## Phase 10: Main experiment (RQ1, RQ2, RQ3)

Run the frozen methods once on the test problems, as pre-registered.

Tasks:
1. Open the Phase 5 test set.
2. Run the meta-learner, the LLM, the combined method, the SBS and random
   choice at the same budget, and compare with the VBS.
3. RQ1 and RQ2: the pre-registered tests of rule 14, over the four folds.
4. RQ3: results by family, by dimension and by surrogate uncertainty. These
   are described, not tested.
5. Report every result, whatever it shows.

Outputs: `results/phase10/`, a full report.

Done when: every pre-registered analysis is reported.

## Phase 11 (optional): Real-world check and tool

Skipped unless time is left after Phase 10, since the work is to be finished
in under 3 months (decided 2026-12-04).

Tasks:
1. Apply the frozen methods to real-world problems, for example the robotics
   and UAV path-planning sets of [cenikj2026realworld].
2. Rebuild `experiment_runner.py` so that one command takes a problem and runs
   the full pipeline: features, both recommendations, the combined choice,
   the final run, with the SBS result shown alongside.

Done when: both are reported, or skipped with a note on why.

## Phase 12: Write-up

Turn the context documents and reports into thesis chapters and a paper
drawn from them:
introduction and related work from the literature review, method from Phases
1, 2 and 7 to 9, results from Phase 10, and limitations. Every number comes
from a file in `results/`.

## Decisions needed before Phase 1

Open since [../research/research_gap.md](../research/research_gap.md) §11.
Where they stand after Phase 1 (2026-12-04):

1. LLM provider and model: Qwen3.8-27B on an H100 (rule 15, 2026-12-29).
2. Budget per run: 2,000 × d (rule 3).
3. Dimensions: 5, 10 and 20 (rule 5).
4. What to do with the material from before the restart: `history/`,
   `planning/phase0/` and `archive/`. Still open (R3 in `CURRENT_STATE.md`).
