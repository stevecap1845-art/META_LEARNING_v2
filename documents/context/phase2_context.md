# Phase 2 context: code foundations

Plan: [../planning/phase2/phase2_plan.md](../planning/phase2/phase2_plan.md).
Rules: [../planning/phase1/rules.md](../planning/phase1/rules.md).
Results: `results/phase2/` (none yet).
Status: in progress on the branch `phase2-code-foundations`, cut from `main`
at `06430e3`.

## 1. Timeline

| Date | What |
|---|---|
| 2026-12-05 | Phase 2 plan drafted; rules 4 and 12 decided, all as proposed, and added to `rules.md` as dated entries; committed and pushed on `main` (`06430e3`) |
| 2026-12-05 | Branch `phase2-code-foundations` created; pycma installed and tried (§2, §3) |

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
