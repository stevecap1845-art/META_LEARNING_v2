# Current state of the work

Update this file at the end of every working session.
Last updated: 2026-12-31.

## Summary

The project restarted on 2026-11-20 from the code in this repository; earlier
rounds of work are not used. The environment can be rebuilt exactly (a
project-local Python 3.11.9 and two virtual environments matching their pinned
requirement files, 54 tests passing). The research direction follows the
owner's working plan: pflacco features, a search for the best algorithm and
settings, a surrogate and meta-learner trained across problems, and a
comparison with an LLM given the same features
([research/research_gap.md](research/research_gap.md)). The project is split
into 13 phases in [planning/project_plan.md](planning/project_plan.md). Phase 0
ran on 2026-11-20 and was closed on 2026-11-23: the health check and a
follow-up audit found 18 defects, and each will be fixed when the work first
needs that part of the code. Phase 1's rules were written on 2026-12-05
([planning/phase1/rules.md](planning/phase1/rules.md)): 10 decided and 7
deferred to the phase that needs them, each decided before the data it
affects exists. They were committed and pushed on 2026-12-05, which closed
Phase 1. Phase 2 was closed the same day: one call now runs any of the 92
candidates with an exact budget and seed (`aad/runner.py`). Phase 3's
screening pilot ran the same day: every candidate beats random search on at
least 9 of the 72 BBOB problems, and the screening rule you set keeps all 92;
the phase was closed on 2026-12-07. Phase 4 was closed the same day: the
training and the test problems are made, in separate files, with their
features, and 32 of the 55 features are kept. Phase 5's runner, reports and
trial are done: the trial's 5,520 runs all check out, and the training runs,
split over four computers, are done and checked (2026-12-18). The power
check set 10 test problems per family, and the test runs are done and
checked too, their results sealed until Phase 10; Phase 5 was closed on
2026-12-21. Phase 6 was closed on 2026-12-22: CMAES is the single best
solver of every fold, its own runs at the full budget are done and checked
(the test results sealed), and on the training problems the gap between it
and the best choice per problem is 0.513. In Phase 7 the meta-learner was
tried on the training problems, always on families it had never seen
(2026-12-24): the rule set beforehand chooses the Gaussian process, keeping
CMAES unless it predicts a gain of 0.25 or more, and it ends level with
always taking CMAES (−3% of the gap closed). You kept that result, and
Phase 7 was closed on 2026-12-26. Phase 8's plan was decided and its code
written and tested on 2026-12-29: the LLM is Qwen3.8-27B, run on an H100 that
you reach by SSH. It passed its first session that evening, with made-up
values. In the trial on 144 training problems, done by 2026-12-31, it did
better when it thinks before it answers. It then picks CMAES on every one of
them, so it scores like always taking CMAES. The full run on 720 problems is
next. The work is a thesis with a paper drawn from it, to be finished in under
3 months.

## Done

| Date | What | Evidence |
|---|---|---|
| 2026-11-20 | Git repository created and pushed to `github.com/stevecap1845-art/META_LEARNING_v2` (public) | commit `606e64d` |
| 2026-11-20 | Security fix: a Google Gemini API key was hard-coded in `aad/llm_designer.py` and briefly public on GitHub. The key was removed, the commit rewritten and force-pushed, and no reachable commit contains it. `api_key` now defaults to `None` (offline rule-based mode) | [phase0_context.md §3](context/phase0_context.md#3-security-incident-hard-coded-api-key) |
| 2026-11-20 | Python 3.11.9 placed in `python-3.11.9/` (project-local, git-ignored) | `results/phase0/environment/python_version.txt` |
| 2026-11-20 | `.venv` (main) and `.venv-pflacco` (pflacco features) built from the pinned files; `pip freeze` equals the pins in both | `results/phase0/environment/` |
| 2026-11-20 | Baseline test run: 54 passed. A GP `ConvergenceWarning` appears on some runs only, because `test_gp_fit_predict` uses unseeded random data | `results/phase0/pytest_baseline.txt` |
| 2026-11-20 | Literature review (36 references, BibTeX) | [research/](research/) |
| 2026-11-20 | Research gap rewritten around the owner's plan: meta-learner vs LLM, both choosing an algorithm and its settings from pflacco features, on unseen problems at an equal budget | [research/research_gap.md](research/research_gap.md) |
| 2026-11-20 | Project plan in 13 phases (0 to 12), each with tasks, outputs and a "done when" check; the plan from before the restart moved to `archive/` | [planning/project_plan.md](planning/project_plan.md) |
| 2026-11-20 | Phase 0 health check (C1 to C6), its plan rewritten from this repository's code: 70 checks pass, 72 flagged, 0 fail; tests pass 3 times out of 3; 15 defects confirmed and each given the phase that fixes it | [phase0_context.md §5 to §7](context/phase0_context.md#5-health-check-part-b-2026-11-20), `results/phase0/health_report.txt` |
| 2026-11-20 | Follow-up audit of the 24 BBOB classes, the algorithms' settings and what `experiment_runner.py` runs: 6 BBOB classes correct, 2 off by a constant, 16 wrong; no algorithm tuned; 3 new defects (D16 to D18) | [phase0_context.md §8](context/phase0_context.md#8-follow-up-audit-2026-11-20), `results/phase0/audit_report.txt` |
| 2026-11-23 | Phase 0 closed: plans brought up to date, the follow-up audit and its results committed and pushed | [phase0_context.md §10](context/phase0_context.md#10-closing-2026-11-23) |
| 2026-11-23 | Phase 1 plan drafted and committed on `main` (not pushed) | commit `339303e` |
| 2026-11-25 | Dimensions 5, 10 and 20 decided, never cutting d = 20 | [phase1_context.md §1](context/phase1_context.md#1-timeline) |
| 2026-11-26 to 2026-12-01 | Practice runs on the `practice-runner` branch to test the budget rules: 2,000 × population lets the biggest population win by spending more; 2,000 × d is fair; mealpy's CMA_ES crashes; mealpy's SHADE needs the global generators reset. Plain BBOB only, not study data | [phase1_context.md §3](context/phase1_context.md#3-practice-runs-26-november-to-1-december) |
| 2026-12-04 | Every Phase 1 decision answered or deferred: 92 candidates, 2,000 × d, four folds, 50 × d features, mean log10 score, Wilcoxon with Holm; 7 rules deferred to Phases 2 to 8 | [phase1_context.md §2](context/phase1_context.md#2-decisions-2026-12-04) |
| 2026-12-05 | `rules.md` written, committed and pushed, closing Phase 1; the project plan updated to match (deferred rules at the start of Phases 2, 3, 4, 5 and 8; the problem generator moved to Phase 4; Phase 11 only if time is left) | [planning/phase1/rules.md](planning/phase1/rules.md) |
| 2026-12-05 | Phase 2 plan drafted; rules 4 (how the budget is counted) and 12 (failed runs and invalid answers) decided, all as proposed, and added to `rules.md` as dated entries | [planning/phase2/phase2_plan.md](planning/phase2/phase2_plan.md) |
| 2026-12-05 | `practice/budget_test.py` kept in git (R6), committed on the Phase 2 branch | commit `b635836` |
| 2026-12-05 | Phase 2 code on the branch `phase2-code-foundations`: `cma` 4.6.0 installed and pinned; 7 new modules (seeds, evaluation counter, 92 candidates, pycma, runner, scoring, pflacco bridge); D1, D2, D3, D5, D6, D10, D12, D13, D15, D16 and D17 fixed; 118 tests pass three times; every candidate uses exactly its budget and repeats exactly (368 of 368) | [context/phase2_context.md](context/phase2_context.md), `results/phase2/` |
| 2026-12-05 | Phase 2 closed: SA's points outside the box left as mealpy makes them (your decision, a dated rule 4 entry); committed, merged into `main` and pushed | [context/phase2_context.md §8](context/phase2_context.md#8-closing-2026-12-05) |
| 2026-12-05 | Phase 3 plan drafted and decided: rule 6, MA-BBOB problems plus a sealed BBOB test set (instance 2); no time limit for Phase 5, so no cuts; the screening pilot's protocol fixed, with the drop rule set after its results (a reported deviation); rule 17 moved to before Phase 5 | [planning/phase3/phase3_plan.md](planning/phase3/phase3_plan.md), `rules.md` dated entries |
| 2026-12-05 | Phase 3 pilot: 92 candidates and random search on the 24 BBOB functions (instance 1) in d = 5, 10 and 20, 5 runs each, 33,480 runs in 83 minutes, no failures. Every candidate beats random search on at least 9 of 72 problems; pycma's CMA-ES is the best on 49. You set the screening rule (the Phase 1 rule): no candidate dropped, all 92 kept. Phase 5 estimated at 6.6 days | [context/phase3_context.md](context/phase3_context.md), `results/phase3/` |
| 2026-12-07 | Phase 3 closed: committed, merged into `main` and pushed | [context/phase3_context.md §5](context/phase3_context.md#5-closing-2026-12-07) |
| 2026-12-07 | Phase 4 plan drafted and decided: the training and the test problems are made in Phase 4 as separate files, training first, and run in Phase 5 in that order; the generator's details (weights drawn all at random, instances 3 to 100), seeds and indices fixed for both sets; rule 10's stability test per dimension on the training problems only; rule 17 decided right after the training runs, with 10 test problems per family generated | [planning/phase4/phase4_plan.md](planning/phase4/phase4_plan.md), `rules.md` dated entries |
| 2026-12-07 | Phase 4 work on the branch `phase4-features`: the generator (`aad/problem_generator.py`), three scripts and 14 tests; the folds; the 1,440 training problems and their features from 10 samples each (68 minutes; one problem, F5 alone in d = 5, loses its 9 level-set features); the stability test keeps 32 of 55 features; then the test files: 720 MA-BBOB and 72 BBOB problems, with features from one sample each, none failed. Reports of the problems: every training problem written out, the test sets in summary only. 142 tests pass | [context/phase4_context.md](context/phase4_context.md), `results/phase4/` |
| 2026-12-07 | Phase 4 closed: committed, merged into `main` and pushed | [context/phase4_context.md §6](context/phase4_context.md#6-closing-2026-12-07) |
| 2026-12-07 | Phase 5 plan drafted and decided: rule 8, 30 runs on each training and each test problem; a trial first, whose results you check; the power check (rule 17) decided with you after the training runs; the raw runs kept on this computer, outside git, with your backup. About 10.7 days of training runs with 15 workers (8 to 9 with 23), then 3 to 5.7 days of test runs | [planning/phase5/phase5_plan.md](planning/phase5/phase5_plan.md), `rules.md` dated entry |
| 2026-12-07 | Phase 5 code on the branch `phase5-performance`, for you to run: the runs (trial, training, test), able to carry on after any stop or power cut; the reports, including each training problem with its features and then its results; 14 tests and a hard-kill check. Nothing run in `results/phase5/` | [context/phase5_context.md](context/phase5_context.md) |
| 2026-12-08 | Phase 5 trial, run by you: 92 candidates × 6 training problems × 10 runs, 5,520 runs, all present once, none failed; its report gives every run's f and names the best algorithm on each problem. A 30-minute test found that Windows ran the runs at half speed as background work, on the slow cores; the runner now asks for full speed, and the trial's run 0 run again with it comes out identical. Training about 14.5 days on 15 workers. 17 Phase 5 tests, 159 in all, pass | [context/phase5_context.md](context/phase5_context.md), `results/phase5/` |
| 2026-12-08 | At your request, the training runs split over four computers by problem, with the problems, the 30 runs and the seeds as planned: `train --part K`, part 1 on this computer. A `check` command shows that a computer gives the trial's results exactly (on this one: all 184 runs identical, a part about 3.2 days); every job uses all logical processors but one at full speed and warns if its runs slow down; the report puts the four parts together. About 3.5 days of training. 24 Phase 5 tests, 166 in all, pass | [context/phase5_context.md §4](context/phase5_context.md#4-how-to-run-phase-5) |
| 2026-12-12 to 2026-12-18 | Phase 5 training runs, run by you on four computers other than this one, about 3.3 days each with no slowdown: all 3,974,400 runs present once, none failed, and the trial's 5,520 runs identical in part 1's. The score table (`performance_train.csv`) and the problem-by-problem report are written | [context/phase5_context.md §3](context/phase5_context.md#3-checks-2026-12-07), `results/phase5/` |
| 2026-12-18 | Rule 17, the power check, decided and applied with the method you approved: the median power with 5 MA-BBOB test problems per family is 0.009, below 80%, so all 10 are run (720 problems, with the 72 BBOB ones). Two fixed candidates differ so much between families that rule 14's test may miss a difference of 0.25 that varies that much, whatever the test size; the write-up reports this. 171 tests pass | `results/phase5/power_check.txt`, `rules.md` dated entry |
| 2026-12-18 | You kept 10 test problems per family after weighing 15, and asked for the test runs to be split over the four computers like the training: `test --part K`, every fourth problem of each test file (180 MA-BBOB and 18 BBOB problems a part, about 2 days); the test report puts the parts together and still shows counts and failures only. The training report, rebuilt, came out byte for byte the same | [context/phase5_context.md §4](context/phase5_context.md#4-how-to-run-phase-5) |
| 2026-12-18 to 2026-12-21 | Phase 5 test runs, run by you on the same four computers, about 1.75 days each with no slowdown: all 2,185,920 test runs present once (720 MA-BBOB and 72 BBOB problems), none failed; only counted, with the sealed score tables written. Every item of the plan's "Done when" holds; 173 tests pass | [context/phase5_context.md §5](context/phase5_context.md#5-closing-2026-12-21) |
| 2026-12-21 | At your request, the training results to read in the trial report's form, `results/phase5/training_results.txt`: the results at a glance (CMAES has the best average place, 8.4 of 92; the best place is held by one algorithm on 1,089 of the 1,440 problems), then every problem with every algorithm's f. 177 tests pass | `results/phase5/training_results.txt` |
| 2026-12-21 | Phase 5 closed: committed, merged into `main` and pushed | [context/phase5_context.md §5](context/phase5_context.md#5-closing-2026-12-21) |
| 2026-12-21 | Phase 6 plan drafted and decided, on the branch `phase6-baselines`: the SBS's runs at the full budget on the training and, kept sealed, the test problems now (about 5.5 hours on one computer); irace left out; a missing feature filled with the median of that feature over the training problems of the same dimension (rule 10, for problem 163) | [planning/phase6/phase6_plan.md](planning/phase6/phase6_plan.md), `rules.md` dated entry |
| 2026-12-21 | Phase 6 code on the branch `phase6-baselines`, for you to run: the SBS's runs at the full budget (CMAES, the SBS of every fold) and the baselines' report; a sample at the full budget continues Phase 5's runs exactly (26 of 30 the same, 4 better, none worse); 10 tests, 187 in all, pass | [context/phase6_context.md](context/phase6_context.md) |
| 2026-12-22 | Phase 6's SBS runs done by you on this computer (2026-12-21, 5.4 hours in one go) and checked: all 66,960 runs present once, no failure, the test runs counted only; each run at B carries on Phase 5's run (7,170 better, none worse). The report: with the SBS at B the gap is 0.513 (0.531 at B − S). The log's 12 slowdown warnings were false alarms | [context/phase6_context.md §5, §6](context/phase6_context.md#5-the-sbss-runs-2026-12-21-and-their-checks-2026-12-22) |
| 2026-12-22 | Phase 6 closed: committed, merged into `main` and pushed | [context/phase6_context.md §7](context/phase6_context.md#7-closing-2026-12-22) |
| 2026-12-24 | Phase 7 plan drafted (2026-12-22) and decided, on the branch `phase7-surrogate`: one surrogate model per candidate, as a random forest and as a Gaussian process, learning from the first of each training problem's 10 feature samples; three ways of picking compared on the held-out folds (the top pick, CMAES unless the predicted gain is 0.25 or more, a race of the top 3); a new small selector instead of `EA_Designer`, so D8 is closed without a fix | [planning/phase7/phase7_plan.md](planning/phase7/phase7_plan.md) |
| 2026-12-24 | Phase 7 code on the branch `phase7-surrogate`, for you to run: D9 fixed in the surrogate, the selector (`aad/selector.py`), the cross-validation and its report (`scripts/phase7_cv.py`). Tried on made-up data only: a stopped job ends with the same file, byte for byte, and the report's SBS, VBS and random choice equal Phase 6's. 35 tests, 222 in all, pass | [context/phase7_context.md](context/phase7_context.md) |
| 2026-12-24 | Phase 7's cross-validation run by you on this computer (34 minutes, 736 models) and checked. The rule chooses the Gaussian process with SBS unless: a mean score of −5.774 against CMAES's −5.790. It gains on F3 and F4 and loses about as much on F24, F8 and F17. The surrogate's uncertainty does not show which picks are wrong, which Phase 9 has to deal with (RQ2b) | [context/phase7_context.md §5, §6](context/phase7_context.md#5-the-cross-validation-and-its-checks-2026-12-24), `results/phase7/` |
| 2026-12-26 | Phase 7 closed with the result kept as it is: committed, merged into `main` and pushed. The chosen surrogate and variant are frozen for Phase 10 | [context/phase7_context.md §8](context/phase7_context.md#8-closing-2026-12-26) |
| 2026-12-29 | Phase 8 plan drafted (2026-12-26) and decided, on the branch `phase8-llm`, and with it rule 15: Qwen3.8-27B on a shared H100, free of cost; asked for a ranked top 3 five times per problem, with the features' meanings and the budget in the question; a trial on 144 training problems decides whether it thinks before it answers; then all 1,440. You decide on a second LLM once the work with the first is done. A new module instead of `LLMDesigner`, so D4 is closed without a fix | [planning/phase8/phase8_plan.md](planning/phase8/phase8_plan.md), `rules.md` dated entry |
| 2026-12-29 | Phase 8 code on the branch `phase8-llm`: the question and the pick (`aad/llm_selector.py`), the scripts for the H100s' computer (`scripts/phase8_ask.py`, `phase8_job.pbs`, `phase8_setup.sh` and `phase8_tries.sh`), and the questions file and the report (`scripts/phase8_llm.py`). Tried from end to end with a stand-in for the LLM: a killed run goes on where it was, and the report's figures equal those worked out separately. 105 tests, 327 in all, pass | [context/phase8_context.md](context/phase8_context.md), `results/phase8/prompt.txt` |
| 2026-12-29 to 2026-12-31 | The LLM's first session (43 calls with made-up values) and the trial (1,440 calls about 144 training problems), run by you on a part of an H100 and checked here: every answer is valid. The mean score is −5.769 with thinking and −5.385 without. With thinking, the LLM picks CMAES on all 144 problems, so it scores like always taking CMAES (−5.769), and it is level with the meta-learner (−5.746). By rule 15, the full run is with thinking, on 720 problems | [context/phase8_context.md §3](context/phase8_context.md#the-trial-2026-12-30-to-2026-12-31), `results/phase8/` |

## Waiting on you

| # | Decision | Where |
|---|---|---|
| R1 | Review the project plan and its phases | [planning/project_plan.md](planning/project_plan.md) |
| R3 | Delete, archive or keep the material from before the restart: `history/` and `archive/` | this folder |
| R4 | Revoke the leaked Gemini key in Google AI Studio | only you can do this |
| P8 | The full run on the H100: with thinking, 576 more problems, about 34 hours in two jobs (step 6). Also say when your access ends, because Phase 10's questions will need the card for about 46 hours more | [context/phase8_context.md §4](context/phase8_context.md#4-how-to-run-phase-8) |
| P8 | A second LLM, for description only: decided once the work with the first is done, before Phase 9's pre-registration | [planning/phase8/phase8_plan.md](planning/phase8/phase8_plan.md#decisions-2026-12-29) |

R2 (budget, dimensions, LLM) was closed on 2026-12-04: the budget and the
dimensions are rules 3 and 5, and the LLM was deferred to the start of Phase 8
(rule 15, decided on 2026-12-29).

## Next steps

1. Phase 8, the LLM (RQ1,
   [planning/phase8/phase8_plan.md](planning/phase8/phase8_plan.md)): rule 15,
   the plan and the code were committed before any LLM call. The first session
   and the trial are done, and the trial chose the version with thinking. The
   full run on the H100 comes now, and then the report
   ([context/phase8_context.md §4](context/phase8_context.md#4-how-to-run-phase-8)).
2. Keep the backup of the run files, which are not in git: Phase 5's (4
   training, 4 MA-BBOB test and 4 BBOB test files, and their logs) and
   Phase 6's three (`runs_sbs_train.csv`, `runs_sbs_test.csv` and
   `runs_sbs_test_bbob.csv`, about 28 MB) and its log. Add Phase 8's
   `llm_calls_train.jsonl`, the LLM's whole answers.

## Known problems in this code

Confirmed by the Phase 0 health check and its follow-up audit on 2026-11-20.
By the owner's decision, each defect is fixed when the work first uses that
part of the code. Details and evidence are in
[phase0_context.md §6](context/phase0_context.md#6-defects-and-decisions) and
§8. The Phase 2 row was fixed on 2026-12-05 on the branch
`phase2-code-foundations` ([phase2_context.md §4](context/phase2_context.md#4-code-written-2026-12-05)).

| Fix in | Defects |
|---|---|
| Phase 1 | D16 decide each candidate's fixed settings: settled by rule 2 (mealpy's defaults, DE's F = 0.5) |
| Phase 2 (fixed 2026-12-05) | D1 a configuration without `algorithm` runs PSO; D2 `EA_Designer` always runs the EA; D3 defaults to the space without `algorithm`; D5 no seeds (mealpy never repeats), and mealpy's SHADE draws from numpy's global generator, so the global generators are reset before every run (rule 9); D6 no evaluation budget (30 to 420 evaluations for the same settings); D10 failed runs not recorded, best-of-runs reported; D12 16 of 24 home-made BBOB functions wrong and 2 off by a constant (use ioh instead); D13 missing and unseeded tests; D15 an algorithm can report a worse best than it evaluated; D16 pass the settings chosen in Phase 1; D17 set each algorithm's generation count from the budget, since evaluations per generation differ and several algorithms plan on the generation count |
| Phase 3 (settled 2026-12-05) | D18 AO, AOA and mealpy's CMA_ES worse than random search at 5,000 evaluations; BBO, HHO and SA on one function each. mealpy's CMA_ES is no longer a candidate (rule 1). The pilot measured the rest on all 72 problems: each beats random search on at least 9 (AOA the fewest), so the screening rule keeps them ([phase3_context.md §4](context/phase3_context.md#4-the-screening-decision-2026-12-05)) |
| Phase 4 (closed 2026-12-07) | D7 home-made features: double evaluation, misleading names (only if they are used). Closed without a fix: the study's features come from pflacco only (rule 10), so `aad/landscape_features.py` is not used |
| Phase 7 | D8 surrogate predictions treated as measured results. Closed without a fix (2026-12-24): the study uses a new selector, so `EA_Designer` is not used. D9 uncertainty in the wrong units, RF not exactly repeatable: fixed 2026-12-24 |
| Phase 8 | D4 the Gemini client is not installed, so every LLM call silently becomes a rule-based pick; the problem's name is in the prompt. Closed without a fix (2026-12-29): the study uses a new module, so `LLMDesigner` is not used |
| Phase 11 | D11 ZDT summed and random Pareto plot; D14 `experiment_runner.py` |
