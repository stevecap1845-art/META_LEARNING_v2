# Project documents

This folder holds the plans, lab notes and history of the Autonomous Algorithm
Design (AAD) meta-learning project in
`github.com/stevecap1845-art/META_LEARNING_v2`. The root `README.md`
describes the framework as first written. It stays unchanged, and the
differences between it and the code are recorded here.

[CURRENT_STATE.md](CURRENT_STATE.md) says where the work stands and what comes
next. The project restarted on 2026-11-20. The research direction is in
[research/research_gap.md](research/research_gap.md) and the phases in
[planning/project_plan.md](planning/project_plan.md). `history/` and
`archive/` predate the restart and wait on decision R3 in CURRENT_STATE.md.

## Layout

```
documents/
├── README.md              this index
├── CURRENT_STATE.md       living status: what is done, what is open, next step
├── research/              literature review, research gap, references.bib
├── planning/              written BEFORE a phase runs
│   ├── project_plan.md    the whole project, every phase
│   └── phase<N>/          plans, decisions, pre-registrations for phase N
├── context/               written WHILE and AFTER a phase runs
│   └── phase<N>_context.md   what was done, found and decided
├── history/               the work done before this repository existed
│   ├── README.md          how the earlier rounds relate to this one
│   ├── round1_v1/         one context document per round-one phase
│   └── round2_v2/         the round-two (v2) work done in the main project
└── archive/               documents replaced at the restart (not used)

results/                   (at the repository root, not in documents/)
├── README.md              manifest: every result file, whether it is current, cost to rebuild
├── phase<N>/              one folder per phase
├── inherited/             outputs that arrived with the code; not evidence
└── experiment_runner/     scratch output of experiment_runner.py (git-ignored)
```

## Rules

1. A phase gets `planning/phase<N>/` before anything runs. Pre-registrations
   are never edited once committed; later changes are appended as dated
   entries.
2. `context/phase<N>_context.md` is the phase's lab notebook: what was done
   (with dates and commits), what was found (with the result file each number
   comes from), and what was decided and why.
3. Every figure in a context document points to a file under
   `results/phase<N>/`. Recalled or hand-computed numbers are not used.
4. A phase writes only into `results/phase<N>/`, and every file it writes is
   listed in `results/README.md`.
5. Runs are seeded and record their seeds. A failed run is reported, never
   silently replaced.
6. API keys never go in source code. Pass a key to
   `LLMDesigner(api_key=...)` at run time; a local `.env` file is git-ignored.

## Phases of this repository

The full plan, with tasks and "done when" checks for each phase, is in
[planning/project_plan.md](planning/project_plan.md).

| Phase | Name | Planning | Context | Results | Status |
|---|---|---|---|---|---|
| 0 | Environment and code health | [phase0_plan.md](planning/phase0/phase0_plan.md) | [phase0_context.md](context/phase0_context.md) | [results/phase0/](../results/phase0/) | closed 2026-11-23: health check and follow-up audit run 2026-11-20, 18 defects each assigned to a phase |
| 1 | Experimental rules | [phase1_plan.md](planning/phase1/phase1_plan.md), [rules.md](planning/phase1/rules.md) | [phase1_context.md](context/phase1_context.md) | none (no study code) | closed 2026-12-05: rules committed and pushed; 7 rules deferred to Phases 2 to 8 |
| 2 | Code foundations | [phase2_plan.md](planning/phase2/phase2_plan.md) | [phase2_context.md](context/phase2_context.md) | [results/phase2/](../results/phase2/) | closed 2026-12-05: 7 new modules, 11 defects fixed, 118 tests pass three times, all 92 candidates exact and repeatable |
| 3 | Screening and timing pilot | [phase3_plan.md](planning/phase3/phase3_plan.md) | [phase3_context.md](context/phase3_context.md) | [results/phase3/](../results/phase3/) | closed 2026-12-07: 33,480 pilot runs, none failed; all 92 candidates kept |
| 4 | Landscape features | [phase4_plan.md](planning/phase4/phase4_plan.md) | [phase4_context.md](context/phase4_context.md) | [results/phase4/](../results/phase4/) | closed 2026-12-07: 1,440 training, 720 MA-BBOB test and 72 BBOB test problems with their features; 32 of 55 features kept |
| 5 | Performance dataset | [phase5_plan.md](planning/phase5/phase5_plan.md) | [phase5_context.md](context/phase5_context.md) | [results/phase5/](../results/phase5/) | closed 2026-12-21: 3,974,400 training and 2,185,920 test runs, none failed; the test results are sealed until Phase 10 |
| 6 | Baselines | [phase6_plan.md](planning/phase6/phase6_plan.md) | [phase6_context.md](context/phase6_context.md) | [results/phase6/](../results/phase6/) | closed 2026-12-22: CMAES is the single best solver of every fold; the gap to the best choice per problem is 0.513 on the training problems |
| 7 | Surrogate and meta-learner (RQ1) | [phase7_plan.md](planning/phase7/phase7_plan.md) | [phase7_context.md](context/phase7_context.md) | [results/phase7/](../results/phase7/) | closed 2026-12-26: on training problems of families it had not seen, the chosen meta-learner ends level with CMAES (−3% of the gap closed) |
| 8 | LLM recommender (RQ1) | in project plan | none yet | none yet | not started |
| 9 | Combining the two (RQ2) | in project plan | none yet | none yet | not started |
| 10 | Main experiment (RQ1 to RQ3) | in project plan | none yet | none yet | not started |
| 11 | Real-world check and tool (optional) | in project plan | none yet | none yet | not started |
| 12 | Write-up | in project plan | none yet | none yet | not started |

## Earlier work

| Round | Where it ran | Context documents | Headline |
|---|---|---|---|
| Round 1 (v1) | main project, tag `v1-final` | [history/round1_v1/](history/round1_v1/) | Neither a feature-based selector (+2.1%, p=0.526) nor `EA_Designer` (−46.0%, p=0.252) beat always running the single best solver |
| Round 2 (v2), Phase 0 | main project, branch `v2` | [history/round2_v2/](history/round2_v2/) | Health check run 2026-11-20: 11 known defects confirmed, 2 checks need attention; findings not yet reviewed |

[history/README.md](history/README.md) explains how that work relates to the
code in this repository.
