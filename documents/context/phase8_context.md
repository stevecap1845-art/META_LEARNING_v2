# Phase 8 context: the LLM

Plan: [../planning/phase8/phase8_plan.md](../planning/phase8/phase8_plan.md).
Rules: [../planning/phase1/rules.md](../planning/phase1/rules.md), rule 15's
entry of 2026-12-29.
Results: `results/phase8/`, so far only the question (`prompt.txt`).
Status: the code is written and tested on the branch `phase8-llm` (cut from
`main` at `3350d32`). No LLM has been asked anything. The owner sets up the
H100 next (§4).

## 1. Timeline

| Date | What |
|---|---|
| 2026-12-26 | Phase 8 plan drafted, starting from the owner's own report on free LLMs of 2026-12-24 |
| 2026-12-29 | Phase 7's decision 3, the race of the top 3, looked at once more and kept |
| 2026-12-29 | Six of the seven decisions taken, all as recommended: Qwen3.8-27B on the H100; a question with the features' meanings and the budget; a ranked top 3, asked five times; a trial with and without thinking; all 1,440 training problems; new code, with `LLMDesigner` unused. The second LLM waits until the work with the first is done |
| 2026-12-29 | Rule 15's entry, the code and its tests written (§2, §3) |
| 2026-12-29 | The plan, rule 15's entry and the code committed on the branch, before any LLM call |

## 2. Code written, 2026-12-29

| File | What it does |
|---|---|
| `aad/llm_selector.py` | The question, with a one-line meaning for each of the 32 features and a one-line description of each of the 92 candidates, in an order drawn from the call's seed; and the pick from five answers |
| `aad/seeds.py` | The seeds of the LLM calls, 5,000,000 + 10 × the problem's index + the repeat. The runs' range now has an end, 4,999,999, so the check that no two ranges overlap covers it too |
| `scripts/phase8_llm.py` | On this computer. `prompts` writes every question of the phase to `questions.jsonl` (7,212: 12 with made-up values and 1,440 × 5) and one of them to `prompt.txt`. `report` scores the answers, applies rule 15's choice between thinking and not thinking, gives the command for the full run, and compares the LLM with the SBS, the VBS and the meta-learner. It makes every question again and stops if a stored call asked anything else, or used other settings or another model |
| `scripts/phase8_ask.py` | On the H100's computer, by itself, with vLLM and `questions.jsonl` next to it. `serve` starts the LLM with the study's settings, `check` is the first session, `trial` and `full` ask the questions, eight at a time. Every call is stored whole as soon as it ends, so the same command goes on after a stop |
| `tests/test_phase8.py` | 85 tests: the question (what it holds, and that it names no problem and no result), the pick and its ties, reading good and bad answers, asking a stand-in server that answers, fails or stops, a command started twice, the first session, the server's settings, and the report on made-up answers against figures worked out by hand. With the earlier ones, 307 pass |
| `.gitignore` | `questions.jsonl` and the whole calls stay out of git |

Defect D4 is closed without a fix: the study does not use `LLMDesigner`.

## 3. Checks, 2026-12-29

No LLM was asked. A small server that answers by a simple rule stood in for
it, in a scratch folder.

- The one-line meanings were written from the code of pflacco 1.2.2, and some
  were checked on the study's own features. For example, the share of the
  first principal component follows (1 + |r|)/(d + 1), where r is the
  correlation of the objective value with a linear model, so it is higher
  when the objective follows the variables linearly.
- Where a candidate's name would mislead, the list says how it runs here.
  pycma's CMA-ES starts with 8, 10 or 12 points in d = 5, 10 and 20. mealpy's
  L-SHADE keeps its population constant, while the published algorithm
  shrinks it.
- Every command was run as the owner will run it: `prompts`, `check`,
  `trial`, `report`, `full`, `report`. The full run was killed after a few
  seconds, and later its server was killed. Each time the same command asked
  only what had no answer yet, and at the end every question had one answer.
  One thing could not be tried here: the file lock that keeps a command from
  being started twice exists on Linux only, so the tests play its part.
- The report's figures were worked out again by a separate script, from the
  table of answers and the scores of Phases 5 and 6: both versions in the
  trial, the full run overall, on F3 and without the trial's problems, the
  share of the gap closed, the mean rank and the agreement of the five calls.
  They are the same to six decimals. On all 1,440 problems the SBS, the VBS,
  random choice and the meta-learner equal `results/phase7/cv_results.json`
  in every group.
- One of 6,480 calls failed in a second rehearsal. The cause was the stand-in,
  which opened a new connection for every call. Since it keeps them open, as
  vLLM does, 14,400 calls went through without a failure.

## 4. How to run Phase 8

The LLM runs on the H100's computer (Linux). The questions and the report are
made on this one. Below, `NAME@COMPUTER` stands for your login there.

### Step 1: look at the card

On the H100's computer:

    nvidia-smi

- "CUDA Version", at the top right, has to be 13.0 or higher, because vLLM
  0.36.0 is built for CUDA 13. If it is lower, stop here: the driver has to
  be updated, or rule 15 needs a new entry with another version of vLLM.
- "Memory-Usage" shows what others are using. The LLM takes 48 of the 80 GB.

If the card is given out by a job system such as SLURM, the commands of steps
4 to 6 and 8 go into a job script. Tell me, and I write it.

### Step 2: install vLLM and fetch the model

The model takes 31 GB, and vLLM some 10 GB more (a rough guess). If your home
folder there is too small for the model, first point `HF_HOME` to a folder
with enough space, and do it again in every new session:
`export HF_HOME=/a/folder/with/space`.

    mkdir phase8
    cd phase8
    python3 --version
    python3 -m venv venv
    source venv/bin/activate
    pip install vllm==0.36.0 --extra-index-url https://download.pytorch.org/whl/cu130
    vllm download-kernels
    hf download Qwen/Qwen3.8-27B-FP8 --revision c3a462cc3d38cf351f3b26cbd763469eeb74ef81

Python has to be 3.11 to 3.14.

### Step 3: copy the two files

On this computer, in PowerShell in the project folder (100 MB):

    scp results\phase8\questions.jsonl scripts\phase8_ask.py NAME@COMPUTER:phase8/

If you only have a terminal in the browser, upload the two files there into
the folder `phase8`, and in step 7 download the answers in the same way.

### Step 4: start the LLM

On the H100's computer, in the folder `phase8`:

    source venv/bin/activate
    nohup python phase8_ask.py serve > server.log 2>&1 &
    tail -f server.log

Wait for "Application startup complete", which takes some minutes, then press
Ctrl+C. That ends only the display: the LLM keeps running, even if the
connection breaks.

### Step 5: the first session, up to half an hour

    python phase8_ask.py check

It ends with "Ready for the trial", or says what is wrong. We look at its
output together before the trial.

### Step 6: the trial, 3 to 5 hours

    nohup python phase8_ask.py trial > trial.log 2>&1 &
    tail -f trial.log

It ends with "every question has its answer". Progress shows every minute.

### Step 7: copy the answers back and make the report

On this computer:

    scp NAME@COMPUTER:phase8/llm_calls_train.jsonl results\phase8\
    scp NAME@COMPUTER:phase8/llm_first_session.jsonl results\phase8\
    .venv\Scripts\python.exe scripts\phase8_llm.py report

`results\phase8\llm_report.txt` then names the better version and gives the
command for the full run.

### Step 8: the full run

1 to 2 hours without thinking, 23 to 48 with it. For example, if the report
chooses thinking:

    nohup python phase8_ask.py full --thinking on > full.log 2>&1 &
    tail -f full.log

Then step 7 again, and keep a backup copy of `llm_calls_train.jsonl`: it is
the only copy of the answers. To stop the LLM at the end:
`pkill -f "vllm serve"`.

### If something goes wrong

| What you see | What to do |
|---|---|
| The connection broke | Nothing is lost: the LLM and the trial keep running. Log in again and look at `tail -f trial.log` |
| The LLM or a command stopped | Start step 4 again if the LLM is gone, then the same command. It goes on where it was. If it still runs in the background, it says so and stops, so nothing is asked twice |
| "calls that failed and got no answer" at the end | The same command once more |
| The LLM does not start: out of memory | Others are using the card. Add `--gpu-memory-utilization 0.5` after `serve`, or wait |
| The LLM does not start: an error about batch invariance | Put `VLLM_BATCH_INVARIANT=0` in front of `nohup`, and tell me |
| Port 8000 is taken | Add `--port 8001` to every command |
| The computer has several cards | Put `CUDA_VISIBLE_DEVICES=1` in front of `nohup` in step 4 to use the second one |
| The card's computer has no internet | Do step 2 on the login computer, and put `HF_HUB_OFFLINE=1` in front of `nohup` in step 4 |
