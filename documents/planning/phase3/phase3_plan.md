# Phase 3 plan: screening and timing pilot

Drafted 2026-12-05 and revised the same day with your decisions. Phase 3 runs
every candidate on the 24 plain BBOB functions, shows you the results so you
can set the screening rule, and measures the time per run and the spread
between seeds, which give the Phase 5 cost and feed rule 8 (runs). Its runs
check candidates; they are not the study's data.

## Goal

At the end of Phase 3:

- the pilot's results per candidate, which you use to set the screening rule;
- the final candidate list, with every candidate dropped and its numbers;
- the measured time per run of every kept candidate in d = 5, 10 and 20;
- the Phase 5 cost in CPU hours and days on this computer;
- the spread of scores between seeds, which feeds rule 8.

## Decisions, 2026-12-05

| Decision | Answer | In `rules.md` |
|---|---|---|
| Rule 13, screening | The pilot's protocol is fixed now: all 92 candidates and random search on the 24 BBOB functions from ioh, instance 1, in d = 5, 10 and 20, 5 runs each, budget 1,950 × d. You set the rule that drops candidates after seeing the results; the write-up reports this as a deviation from rule 16 | dated entry, 2026-12-05 |
| Rule 17, power check | Deferred again: decided before Phase 5 starts, before any test problem is generated | dated entry, 2026-12-05 |
| Rule 6, problems | MA-BBOB mixtures, 20 development and 5 test problems per family and dimension, plus a second, sealed test set: the 24 BBOB functions, instance 2, in d = 5, 10 and 20, reported separately. Instance 2, because the pilot uses instance 1 | dated entry, 2026-12-05 |
| Time available for Phase 5 | No limit; the cuts in rule 3 are not used | dated entry, 2026-12-05 |

With rule 6 decided, Phase 4 can start beside Phase 3: its first task is the
problem generator.

## Where Phase 3 starts

- The Phase 2 code: `run_candidate` runs any candidate with an exact budget
  and seed, and `aad/scoring.py` scores the runs.
- Defect D18: in Phase 0, AO and AOA were worse than random search on three
  functions, and BBO, HHO and SA on one each. The pilot shows how they do on
  all 24.
- Speed differs about 20-fold between candidates. In the Phase 2 check, one
  evaluation in d = 20 took 25 microseconds for the fastest `ea` variant and
  557 for SMA with population 100. Cost estimates are therefore made per
  candidate. With those speeds, Phase 5 comes to about a week on 15 workers
  with the problems of rule 6; the pilot replaces that estimate.

## Design

New code:

| File | What it does | Rule |
|---|---|---|
| `aad/random_search.py` | random search, the pilot's reference: uniform points in the box until the budget ends the run, seeded, built by `build_algorithm` under the name `"random"`; not one of the 92 candidates | 13 |
| `scripts/phase3_pilot.py` | runs the pilot on 15 workers, writes each finished run at once to `results/phase3/pilot_runs.csv`, and skips runs already written when restarted | 13 |
| `scripts/phase3_report.py` | turns the runs into the pilot report for your decision, then, with your rule, the candidate list, the timing table, the cost estimate and the spread between seeds | 13, 8 |
| `aad/screening.py` | the screening rule you set, as one function from run records to kept and dropped candidates, with the reason and numbers for each drop; written once the rule is set | 13 |

Seeds follow rule 9: each pilot problem gets its own index, recorded in the
run file. The 72 pilot problems (24 functions × 3 dimensions) take indices
0 to 71; later problems continue from the next free index.

What the pilot report shows you, per candidate and dimension: its median
score on each function against random search's, the number of functions on
which it beats random search, its failures, near-duplicates among the
candidates (median scores within 0.1 on every function), its time per run,
and the spread between its seeds.

## Tasks

1. Add the decisions to `rules.md` (done, uncommitted) and commit them.
2. Work on a branch, `phase3-screening-pilot`, cut from `main`.
3. `aad/random_search.py`, with tests.
4. `scripts/phase3_pilot.py`, tried on a few candidates, then the full pilot:
   92 candidates and random search × 24 functions × 3 dimensions × 5 seeds,
   about 22 CPU hours, about 1.5 hours on 15 workers.
5. The pilot report, shown to you.
6. You set the screening rule; it goes into `rules.md` as a dated entry, and
   `aad/screening.py` applies it, with tests.
7. The final candidate list, the timing table per kept candidate and
   dimension, the Phase 5 cost for the problems of rule 6 and rule 8's
   proposal (10 and 30 runs), and the spread between seeds by dimension.
8. `phase3_context.md`, `CURRENT_STATE.md`, `results/README.md` and the
   project plan brought up to date.

## Outputs

| File | What it is |
|---|---|
| `aad/random_search.py`, `aad/screening.py` | the new modules |
| `scripts/phase3_pilot.py`, `scripts/phase3_report.py` | the pilot and its report |
| `tests/` | a test for every change |
| `results/phase3/pilot_runs.csv` | every pilot run: candidate, function, dimension, seed, budget, evaluations, f − f_opt, time, failure |
| `results/phase3/pilot_report.txt` | what you decide the screening rule from |
| `results/phase3/screening.json` | the kept and the dropped candidates, with the reason and numbers for each drop |
| `results/phase3/timing.csv` | time per run and per evaluation for every candidate and dimension |
| `results/phase3/cost_estimate.txt` | the Phase 5 cost |
| `documents/planning/phase1/rules.md` | dated entries: this phase's decisions, and the screening rule once set |
| `documents/context/phase3_context.md` | what was done, found and decided |

## Done when

- The pilot has run, and you have seen its report.
- You have set the screening rule, it is in `rules.md`, and the candidate
  list is final, with every dropped candidate listed with its numbers.
- Every kept candidate has a measured time per run in each dimension, and the
  Phase 5 cost is estimated.
- The spread between seeds is reported for rule 8.
- All tests pass.

## Not in Phase 3

- The power check (rule 17): decided before Phase 5 starts.
- The problem generator and the features: Phase 4, which can start now.
- The number of runs (rule 8): decided before Phase 5, from what Phase 3
  measures.
- Your files in `practice/` stay as they are.

## Time

The project plan gives Phase 3 three to five days. The pilot takes about 1.5
hours on 15 workers. The aim is about three days, including the time you
need for the screening decision.

## Stop points

| Step | Ask before going on? |
|---|---|
| Your decisions on rules 13, 17 and 6 and the time available | done 2026-12-05 |
| Commit and push the `rules.md` entries and this plan | done 2026-12-05 (`477906a`) |
| Write the code and tests, and run the pilot, on the branch | done 2026-12-05 |
| Show you the pilot report; you set the screening rule | done 2026-12-05: the Phase 1 rule; no candidate dropped |
| Merge the branch into `main` and push | done 2026-12-07, with your approval |
