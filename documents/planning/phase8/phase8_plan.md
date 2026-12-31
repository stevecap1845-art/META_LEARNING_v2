# Phase 8 plan: the LLM recommender

Drafted 2026-12-26 and decided on 2026-12-29, all but the second LLM, which
you decide once the work with the first one is done. Phase 8 builds the LLM
side of RQ1. An LLM reads a problem's 32 landscape features and the list of 92
candidates, and names the candidates it expects to do best. The phase settles
one model and one prompt on a small part of the training problems, measures
them on all 1,440, and freezes both for Phase 10. No LLM is called before your
decisions are committed in `rules.md` as rule 15. As before, I write and test
the code, and you run the longer jobs.

The plan uses your report on free LLMs of 2026-12-24 (in `practice/`, not in
git) and the pages listed at the end, read on 2026-12-26 and 2026-12-29.

## Goal

At the end of Phase 8:

- rule 15 is decided: one LLM for RQ1, its exact version, its settings, the
  seeds of the calls and the spending cap;
- one prompt is frozen, with nothing in it that says which problem it is;
- the LLM has answered the training problems, and every call is stored;
- we know how good its picks are (rule 11), how often repeated calls agree,
  how many answers are invalid, and what the calls cost in time and tokens;
- defect D4 is dealt with.

## Decisions, 2026-12-29

| # | Decision | Answer | Where |
|---|---|---|---|
| 1 | Which LLM stands for "the LLM" in RQ1, and where it runs | Qwen3.8-27B, in its maker's FP8 version, on the H100. It is free, its exact version can be pinned, and others can run it again | rule 15 |
| 2 | Whether a second LLM is run, for description only | Open. You decide it once the work with Qwen3.8-27B is done, by a dated entry before the second LLM is asked anything and before Phase 9's pre-registration | rule 15, later |
| 3 | What the prompt holds besides the feature values and the candidate list | Each feature's name with a one-line meaning, the dimension, the budget, and how the result is judged | rule 15 |
| 4 | What is asked, and how the pick is made | A ranked top 3, asked five times per problem. The pick is the most frequent first choice, and a tie goes to the earliest. The top 3 also gives Phase 9 a shortlist for the surrogate to judge | rule 15 |
| 5 | Whether the LLM thinks before it answers | Both are tried on 144 training problems, and the rule in Design 6 takes the better one | rule 15 |
| 6 | Which training problems get the frozen prompt, and which of their 10 feature samples | All 1,440, with the first sample, which is what the meta-learner saw. If that needs more than 48 hours of the card, the first 10 problems of each family and dimension (720) | rule 15 |
| 7 | Defect D4, the old `LLMDesigner` | A new small module. `LLMDesigner` stays as it is, unused by the study, and D4 is closed without a fix, as D7 and D8 were | this plan; the project plan |

The options weighed: for 1, Qwen3.6-27B, your report's choice, or a paid API
(costs below); for 3, the values and the list only; for 4, one name only, or
three or ten repeats; for 5, thinking always on or always off, without a
trial; for 6, 720 problems from the start, or the mean of the 10 samples; for
7, rewriting `LLMDesigner`.

For 2, my recommendation stands until you decide: one LLM from another lab, to
see whether the finding hangs on the model. That is gpt-oss-120b if about
70 GB of the card can be counted on, otherwise gpt-oss-20b. It would answer
only the 144 problems of decision 5 and, in Phase 10, the test problems. The
other options are none, gpt-oss with Gemma 4 31B as in your report, or a paid
model.

On the same day you looked again at Phase 7's decision 3, the race of the top
3, and kept it. Phase 7 stays as it was frozen.

### Why Qwen3.8-27B, when your report chose Qwen3.6-27B

Qwen3.8-27B came out in August 2026, and your report does not cover it. It
has the same size (30.9 GB in FP8), the same licence (Apache 2.0) and the same
kind of layers, and it scores higher on the tests its maker lists for both:
89.2 against 87.8 on GPQA Diamond, and 79.5 against 69.1 on IFBench, which
measures how well a model follows instructions.

Your report's reasons for Qwen3.6-27B were its official FP8 version, its
strong scores, a family that the literature uses, and vLLM's check of it for
repeatable answers. The first three hold for Qwen3.8-27B too. On the fourth,
vLLM's list names three relatives (Qwen3.5-0.8B, Qwen3.5-4B and
Qwen3.6-35B-A3B) but neither 27B model, so we have to check whichever we take.
Qwen3.6-27B is the stand-in if Qwen3.8-27B fails the first session's checks.

### The H100

You reach it by SSH. Its user manual and a first look, both on 2026-12-29,
settle most of what was open here
([phase8_context.md](../../context/phase8_context.md#what-the-first-look-showed)):

- You may install software in a conda environment of your own, and your folder
  has 265 GB of room, so vLLM and the model's 31 GB have a place.
- Every run is a job of the computer's scheduler, PBS, for 24 hours in the
  manual's examples. So one job starts the LLM, asks the questions and stops
  the LLM (`scripts/phase8_job.pbs`). A job that runs out of time is submitted
  again and goes on where it was.
- The H100s are divided into parts (MIG instances), and each person has one at
  a time. The model takes 31 GB itself, and eight questions at once need
  another 5 to 7. So it fits on the eight parts with 40 or 47 GB, and not on
  the four with 24.
- The driver is new enough for vLLM 0.36.0, which is built for CUDA 13.
- Access lasts 15 days at most, and then you apply again. Phase 10 needs the
  card too.

A dated entry in `rules.md` says that the LLM runs on such a part, and that
rule 15's 48 hours are hours on it.

Still open:

- How soon a part is free. The scheduler does not hand them out, and all eight
  were in use at the first look. A job looks for a free one for up to ten
  minutes, and a script submits it every half hour (`scripts/phase8_tries.sh`).
- When your access ends.

If the H100 cannot be used by 2027-01-04, a paid API is the way on, with a new
key and a cap that you set first.

### Already settled, so not asked

- The prompt never names the problem, its family, its number or BBOB. It holds
  no training result, such as CMAES being best on average, and no solved
  examples, since the LLM has no training step (rule 7).
- The LLM and the meta-learner see the same 32 features from the same sample,
  and the same filled-in values for problem 163 (rule 10).
- A pick runs with B − S, and an invalid answer scores as random choice (rules
  4 and 12).
- Only decision 1's model enters RQ1's test (rule 14).
- The seed of a call is 5,000,000 + 10 × p + j, where p is the problem's index
  and j the repeat, 0 to 4. That range is clear of all the others in rule 9.
- Sampling follows the model card: temperature 1.0, top-p 0.95 and top-k 20
  with thinking, at the card's default effort; 0.7, 0.80 and 20 without. One
  change: the card's presence penalty of 1.5 without thinking is set to 0,
  because it would push the second and third names away from names that share
  words with the first. Phase 1 had proposed temperature 0. The model's maker
  advises sampling, and since every call has its own seed, a sampled answer
  can be repeated too.
- The spending cap is 0 as long as the H100 is used.

Decision 3 goes a little further than the research gap, which says "only
feature values and the candidate list" (condition 4). What it adds says
nothing about which problem it is, except the dimension, and the features
alone already give that away for 99.7 to 100% of held-out problems (Phase 7).
Rule 15's entry will say so.

## What an answer is worth

Mean scores over the 1,440 training problems; lower is better.

| Answer | Mean score |
|---|---|
| The best candidate on every problem (VBS) | −6.303 |
| CMAES at the full budget (SBS) | −5.790 |
| Phase 7's meta-learner | −5.774 |
| Always CMAES, at B − S | −5.772 |
| Always SHADE-p50, the second best | −5.039 |
| A random or an invalid answer | −2.017 |

So an LLM that always says CMAES would tie with the meta-learner, which itself
keeps CMAES on 67% of the problems. An LLM may well know from its reading that
CMA-ES is strong on such problems. The report therefore shows how often it
names CMAES and how it does when it names something else, so that a tie can be
read correctly.

## Time and cost

Hours on the H100, with eight questions at once:

| Step | Calls | Without thinking | With thinking |
|---|---|---|---|
| The first session | 43 | together about half an hour | |
| The trial, each version | 720 | under 15 minutes | 3 to 5 hours |
| The full run | 6,480 | 1 to 2 hours | 23 to 48 hours |
| Phase 10's test problems, later | 3,960 | about 1 hour | 14 to 29 hours |

These are estimates. They use a published test of Qwen3.8-27B on one H100: 48
tokens a second for one question at a time, 307 for eight at once. I assume 70
tokens for a bare answer, and 4,000 with thinking, up to the limit of 8,192.
Our questions are longer than that test's (about 4,000 tokens against 564),
which takes most of the time without thinking, and the repeatable mode is
slower, so the times with thinking may be up to twice as long. The first
session measures them.

The table is for a whole H100. On a part of one I expect two to three times
these hours. So with thinking, the trial may take 6 to 15 hours. All 1,440
problems would need 46 to 144, so rule 15's limit of 48 most likely leaves the
first 720, which need 20 to 64.

Setting up the H100 takes about half a day. Phase 8 then fits the project
plan's 1 to 2 weeks.

The H100 costs nothing. For comparison, all 11,880 calls (the trial, the full
run and Phase 10) with thinking on would cost, at today's batch prices, about
$14 with a small model (gpt-6-luna, Claude Haiku 5.5), $140 to $270 with a
mid-size one (gpt-6.1-terra, Gemini 3.8 Flash, Claude Sonnet 5.6) and $550 to
$1,100 with the strongest (Gemini 4 Carbon, Claude Opus 5.6, gpt-6.3-astra).

## Where Phase 8 starts

- `results/phase4/features_train.csv` and `features_kept.json`: the features.
- `results/phase5/performance_train.csv`: every candidate's score on every
  training problem, so scoring a pick needs no new run.
- `results/phase6/` and `results/phase7/`: the SBS, the VBS, random choice and
  the meta-learner on the same problems.
- `aad/llm_designer.py`, with defect D4: it imports a package that is not
  installed, so every call silently becomes a rule-based pick; its prompt
  holds the problem's name; and it checks an answer's keys but not its values.
- This computer has no graphics card that can run a 27B model. It has the
  `openai` package (3.6.0), which is also how one talks to a vLLM server, so
  the code is tried here with a small stand-in server that plays the LLM.

## Design

1. The question. It gives the task, the dimension with the bounds of the
   variables, the budget and how the result is judged; then the 32 features,
   each with its value to four significant digits and its meaning; then the
   92 candidates, each with its algorithm, population and operators.
   Shortened:

   ```text
   Choose an optimisation algorithm for a minimisation problem.

   You are not told which problem it is. You see 32 features computed from a
   sample of the problem, and a list of 92 algorithms to choose from.

   The problem has 10 continuous variables, each between -5 and 5. The sample
   has 500 points spread evenly over this box. [...]

   The algorithm you choose runs 30 times on the problem, each time with
   19,500 function evaluations and without the points of the sample. [...]

   Features:
   ela_meta.lin_simple.adj_r2 = 0.4255 (how well a linear model fits the
     sample: adjusted R2, 1 is a perfect fit and 0 is no fit)
   ... 31 more

   Algorithms, each with fixed settings that were not tuned for any problem:
   SHADE-p50: SHADE, an adaptive differential evolution with a success
     history, population 50
   ... 91 more

   Which three of these algorithms do you expect to get the lowest result on
   this problem? Give their names exactly as in the list, the best one
   first, as JSON and nothing else:
   {"first": "...", "second": "...", "third": "..."}
   ```

   The list says how a candidate runs in this study where its name alone
   would mislead: CMA-ES starts with pycma's default population and restarts
   with twice as many (rule 4), and mealpy's L-SHADE keeps its population
   constant, although the published algorithm shrinks it.
2. The order of the candidates. Each repeat lists the 92 in a new random
   order, drawn from the call's seed. An LLM's answer can change when only the
   order of the options changes (Pezeshkpour and Hruschka, 2024), and in a
   fixed list CMAES would always come last.
3. The answer. vLLM accepts only JSON with three names from the list, so a
   made-up name should not occur; the code checks every answer all the same. A
   call is valid if its answer is complete and its first choice is one of the
   92. A second or third name that repeats an earlier one is taken off the
   shortlist and counted. An answer, valid or not, is never asked for again.
   A call that gets no answer, because the server is down or returns an error,
   is stored as failed and asked again; if it never gets one, it counts as
   invalid.
4. The pick (decision 4). The most frequent first choice among a problem's
   valid calls; a tie goes to the name that came in the earliest repeat. If
   none of the five calls is valid, the problem counts as invalid.
5. The first session on the H100, with made-up feature values, so no study
   problem is asked. It records the versions of vLLM, the model and the card,
   and checks that the answers keep to the list. In each version, with and
   without thinking, one question is asked ten times with the same seed, five
   times among eight at once and five times alone, to see whether the answer
   repeats. A last call has a thinking limit of 256 tokens, to see that the
   limit works. The session also measures the speed. If Qwen3.8-27B cannot be
   run or does not keep to the list, Qwen3.6-27B takes its place before any
   training problem is asked. The server runs in vLLM's repeatable mode. That
   is a beta feature whose page does not name this model, so if the server
   does not start in it, it runs without it. If the answers do not repeat
   exactly, the work goes on: the stored answers are the data, and the
   write-up says that a new run may differ.

   Your report advises one question at a time, the safest way to get exact
   repeats. With thinking on, the full run would then take about 150 hours of
   the card, against 23 with eight at once, so eight are sent at once.
6. The trial (decision 5). 144 training problems, the first two of each family
   and dimension, are asked five times without thinking and five times with
   it. With thinking on, the model has to answer after 8,192 tokens of
   thought. The version with the lower mean score is taken; if the two differ
   by less than 0.1, the one without thinking, which is much quicker. On 144
   problems the difference between two methods moves by about 0.1 with the
   problems that happen to be drawn (worked out from Phase 7's results), so a
   smaller gap says nothing. If more than 5% of the chosen version's calls are
   invalid, the wording is corrected and the trial run again, at most twice,
   and every version stays on record.
7. The full run (decision 6). The chosen version answers the other 1,296
   training problems, five times each. The 144 keep their answers from the
   trial. These are nine times as many calls as the trial made in that
   version, so the trial's own time tells whether the full run stays under 48
   hours. If not, it stops after the first 10 problems of each family and
   dimension.
8. Scoring, as in Phase 7: the mean score, the share of the SBS-to-VBS gap
   closed, the mean scaled rank, the share of problems 0.25 or more behind the
   VBS, and the families on which it beats the SBS; overall, by dimension and
   by family, and also without the 144 problems the version was chosen on. For
   description: how often each candidate is named; how the picks other than
   CMAES do; how often the five first choices agree and how much the top
   threes overlap; the invalid rate; tokens and time; and Phase 7's
   meta-learner on the same problems.
9. The records. Every call is stored as it is made: its whole prompt, its
   settings and seed, the server's whole response with the thinking, the exact
   versions of the model and of vLLM, the seconds and the time. With thinking
   on that is about 200 MB, too big for GitHub, so the file stays on this
   computer and you back it up like the run files. Git gets one row per call,
   without the long texts, with the names read from it and whether it was
   valid.
10. The code. `aad/llm_selector.py` writes the question and makes the pick.
    `scripts/phase8_llm.py` has two commands: `prompts` writes the questions
    to a file, and `report` scores the answers. `scripts/phase8_ask.py` works
    by itself on the H100's computer: it needs only the file of questions and
    vLLM, which brings the `openai` package. It starts the server with the
    study's settings, asks the questions and stops the server again. It skips
    the questions already answered, so a broken session goes on where it
    stopped. No run result and no test problem goes to that computer. The
    report makes every question again and stops if a stored one differs.
11. Freezing. The prompt, the model's version and the settings are frozen at
    Phase 8's closing commit. Phase 10 asks the 792 test problems in the same
    way, after Phase 9's pre-registration.

## Tasks

1. Your decisions 1 and 3 to 7: done 2026-12-29.
2. Rule 15's entry in `rules.md`, the code, and `tests/test_phase8.py`: done
   2026-12-29. With your approval they are committed, with this plan, before
   any LLM call.
3. The first session: you install vLLM and fetch the model with
   `scripts/phase8_setup.sh`, and submit the check as a job. Done 2026-12-29.
4. You run the trial and copy its answers back; the report picks the version
   by the rule in Design 6. Done 2026-12-31: with thinking, on 720 problems.
5. You run the full run and copy the answers back to this computer.
6. You run the report, and we look at it together.
7. Decision 2, and with it the second LLM, if there is to be one.
8. Close: commit, merge into `main` and push, with your approval.

## Outputs

| File | What it is | In git? |
|---|---|---|
| `results/phase8/questions.jsonl` | the questions, as they go to the H100's computer; the code writes them again exactly | no, too big |
| `results/phase8/llm_calls_train.jsonl` | every call in full; backed up, since it is the only copy | no, too big |
| `results/phase8/llm_answers_train.csv` | one row per call: problem, repeat, seed, version, the three names, valid or not, tokens, seconds | yes |
| `results/phase8/llm_first_session.jsonl` | the calls of the first session, with made-up values | yes |
| `results/phase8/llm_results.json` | the scores, the agreement, the invalid rate, the costs, and the frozen model, settings and seeds | yes |
| `results/phase8/llm_report.txt` | the same in words and tables, to read | yes |
| `results/phase8/prompt.txt` | the frozen prompt, with one example | yes |
| `documents/context/phase8_context.md` | what was done, found and decided | yes |

## Done when

- Rule 15's entry was committed before the first LLM call.
- The prompt and the model are frozen, chosen by the rule in Design 6.
- The training results, the agreement between repeats, the invalid rate and
  the costs are in the report, and every call is stored and backed up.
- D4 is dealt with as decision 7 says.
- All tests pass.

## Not in Phase 8

- The test problems: their questions and answers wait for Phase 10.
- Training or fine-tuning an LLM, or showing it solved examples.
- The combination of the LLM and the meta-learner (Phase 9).
- New optimisation runs.

## Stop points

| Step | Ask before going on? |
|---|---|
| Your decisions 1 and 3 to 7 | done 2026-12-29 |
| Write rule 15's entry, the code and the tests, on the branch `phase8-llm` | no; done 2026-12-29 |
| Commit the plan, rule 15's entry and the code, before any LLM call | yes |
| Install vLLM and download the model on the H100 | you do it |
| The first session, then the trial | you run them; we look at each result |
| The full run | you run it |
| We look at the report together | yes |
| Decision 2, the second LLM | yes |
| Commit, merge into `main` and push | yes |

## Sources

- Model cards: [Qwen3.8-27B](https://huggingface.co/Qwen/Qwen3.8-27B),
  [Qwen3.8-27B-FP8](https://huggingface.co/Qwen/Qwen3.8-27B-FP8) and
  [Qwen3.6-27B-FP8](https://huggingface.co/Qwen/Qwen3.6-27B-FP8).
- vLLM: [its recipe for Qwen3.8-27B](https://recipes.vllm.ai/Qwen/Qwen3.8-27B),
  [batch invariance](https://docs.vllm.ai/en/latest/features/batch_invariance/),
  [reproducibility](https://docs.vllm.ai/en/latest/usage/reproducibility/),
  [structured outputs](https://docs.vllm.ai/en/latest/features/structured_outputs/)
  and [thinking limits](https://docs.vllm.ai/en/latest/features/reasoning_outputs/).
- Speed on one H100:
  [vLLM throughput test, 2026-09-08](https://www.g-ftech.com/blog/vllm-throughput-deep-dive),
  with the full-precision version of Qwen3.8-27B.
- The order of the options:
  [Pezeshkpour and Hruschka, Findings of NAACL 2024](https://aclanthology.org/2024.findings-naacl.130).
- Prices: [OpenAI](https://developers.openai.com/api/docs/pricing),
  [Google](https://ai.google.dev/gemini-api/docs/pricing) (the price from
  January 2027) and
  [Anthropic](https://platform.claude.com/docs/en/about-claude/pricing).
