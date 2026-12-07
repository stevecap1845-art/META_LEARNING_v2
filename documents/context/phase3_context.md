# Phase 3 context: screening and timing pilot

Plan: [../planning/phase3/phase3_plan.md](../planning/phase3/phase3_plan.md).
Rules: [../planning/phase1/rules.md](../planning/phase1/rules.md).
Results: [`results/phase3/`](../../results/phase3/).
Status: closed on 2026-12-07, when the branch `phase3-screening-pilot` (cut
from `main` at `477906a`) was merged into `main` and pushed with the owner's
approval (§5).

## 1. Timeline

| Date | What |
|---|---|
| 2026-12-05 | Phase 3 plan drafted; decisions: rule 6 (MA-BBOB problems, plus a sealed BBOB test set on instance 2), no time limit for Phase 5, the screening pilot's protocol fixed with the drop rule set after its results, rule 17 moved to before Phase 5; committed and pushed on `main` (`477906a`) |
| 2026-12-05 | Branch `phase3-screening-pilot` created; random search, the pilot script and the report script written and tried (§2); the full pilot started |
| 2026-12-05 | The pilot finished in 83 minutes; report, timing table and cost estimate written (§3); 124 tests pass |
| 2026-12-05 | The owner set the screening rule from the report: the Phase 1 rule, which drops none; all 92 candidates kept (§4); 126 tests pass |
| 2026-12-07 | Committed on the branch, merged into `main` and pushed with the owner's approval, which closed Phase 3 (§5) |

## 2. Code written, 2026-12-05

| File | What it does |
|---|---|
| `aad/random_search.py` | random search, the pilot's reference: uniform points in the box from a generator seeded with the run's seed, until the counter ends the run; not one of the 92 candidates |
| `aad/candidates.py` | `RANDOM_SEARCH`, the reference, beside the 92 candidates; random search, like pycma, has no generation count |
| `aad/evolutionary_algorithm.py` | `build_algorithm` builds random search under the name `"random"` |
| `scripts/phase3_pilot.py` | the pilot of rule 13: 93 × 24 functions × 3 dimensions × 5 runs = 33,480 runs on 15 workers; each finished run is written at once to `results/phase3/pilot_runs.csv`, with its 20 checkpoints, and a restart skips the runs already written; problem indices 0 to 71 and run seeds 1,000,000 + 1,000 × p + r (rule 9) |
| `scripts/phase3_report.py` | the pilot report for the screening decision, the timing table and the Phase 5 cost estimate |
| `tests/test_phase3.py` | random search (exact budget, inside the box, repeatable), the pilot's problem indices and budgets, the report's scoring of failed runs, and the screening rule |
| `aad/screening.py` | the screening rule the owner set after the pilot (§4) |

A trial on 3 candidates and random search (1,440 runs, 3.5 minutes) used
exactly every budget, had no failure and no point outside the box, produced
the seeds 1,000,000 to 1,071,004 as rule 9 says, and, run a second time,
skipped all 1,440 runs already written.

## 3. The pilot, 2026-12-05

The full pilot ran 33,480 runs in 83.3 minutes on 15 workers
(`results/phase3/pilot_runs.csv`). Every run used exactly its budget, none
failed, and the seeds are those of rule 9. SA evaluated points outside the
box in 213 runs, as rule 4's dated entry allows. `scripts/phase3_report.py`
wrote the report for the screening decision (`results/phase3/pilot_report.txt`),
the timing table (`timing.csv`) and the cost estimate (`cost_estimate.txt`).

What it shows (scores as rule 11; "best on" counts the problems where a
candidate's median is the lowest of all, ties counting for each):

- Every candidate beats random search on at least 9 of the 72 problems, so
  the rule proposed in Phase 1 (drop a candidate that beats random search on
  none) would drop none.
- The weakest: the three AOA candidates beat random search on only 9 to 11
  of 72, AO with population 20 on 23 and with population 50 on 33. Twelve
  candidates are best on no problem: AOA, BBO, GA and SCA, each at all three
  populations.
- The strongest: pycma's CMA-ES is best on 49 of the 72 problems, with mean
  scores of −5.16, −4.25 and −3.99 in d = 5, 10 and 20; L_SHADE with
  population 20 is best on 29 and SHADE with population 20 on 27. 80 of the
  92 candidates are best on at least one problem.
- No two candidates are near-duplicates (medians within 0.1 on every
  problem).
- Spread between the 5 seeds, as the standard deviation of one candidate's
  run scores on one problem: median 0.33, 0.21 and 0.16 in d = 5, 10 and 20;
  90th percentile 1.21, 0.70 and 0.54.
- Time per evaluation, mean over candidates: 76, 88 and 110 microseconds in
  d = 5, 10 and 20; the slowest is SMA with population 100, 523 microseconds
  in d = 20.
- Phase 5 with all 92 candidates, the problems of rule 6 and rule 8's
  proposal (10 and 30 runs): about 2,370 CPU hours, 6.6 days on 15 workers.

## 4. The screening decision, 2026-12-05

The owner was offered four rules with their results: the Phase 1 rule
(drops none, 92 kept, Phase 5 about 6.6 days); dropping the 12 candidates
that are best on no problem (80 kept, 5.5 days); dropping the 5 that beat
random search on fewer than half of the problems (87 kept, 6.3 days); or
both (78 kept, 5.4 days). The owner chose the Phase 1 rule: a candidate is
dropped if any of its runs fails, or if its median beats random search's on
none of the 72 problems; of two candidates within 0.1 of each other on every
problem, the first listed is kept.

No candidate meets it, so all 92 go to Phase 5. The rule is the one written
in the Phase 1 plan before any data; only its confirmation came after the
results, and `rules.md` records this as a deviation for the write-up.
`aad/screening.py` applies it, and `scripts/phase3_report.py` writes the
result to `results/phase3/screening.json`, with each candidate's number of
problems on which it beats random search (the fewest is 9 of 72, AOA with
population 20).

## 5. Closing, 2026-12-07

With the owner's approval the work was committed on the branch, merged into
`main` and pushed, which closed Phase 3. Every item under the plan's "Done
when" holds: the candidate list is final (92 kept, none dropped), every
candidate has a measured time per run in each dimension, Phase 5 is
estimated at 2,373 CPU hours (6.6 days on 15 workers, with no time limit
set), the spread between seeds is reported for rule 8, and 126 tests pass.
Still open, by earlier decisions: rule 17 (power check) and rule 8 (runs),
both decided before Phase 5 starts. Phase 4 starts with the MA-BBOB problem
generator of rule 6.
