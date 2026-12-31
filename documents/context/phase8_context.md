# Phase 8 context: the LLM

Plan: [../planning/phase8/phase8_plan.md](../planning/phase8/phase8_plan.md).
Rules: [../planning/phase1/rules.md](../planning/phase1/rules.md), rule 15's
entry of 2026-12-29.
Results: `results/phase8/`, so far the question (`prompt.txt`), the first
session (`llm_first_session.jsonl`) and the trial (`llm_report.txt`).
Status: the code is written and tested on the branch `phase8-llm` (cut from
`main` at `3350d32`). The first session on the H100, with made-up values, was
passed on 2026-12-29, and the trial on 144 training problems was done by
2026-12-31 (§3). It chose the version with thinking. The full run is next (§4,
step 6).

## 1. Timeline

| Date | What |
|---|---|
| 2026-12-26 | Phase 8 plan drafted, starting from the owner's own report on free LLMs of 2026-12-24 |
| 2026-12-29 | Phase 7's decision 3, the race of the top 3, looked at once more and kept |
| 2026-12-29 | Six of the seven decisions taken, all as recommended: Qwen3.8-27B on the H100; a question with the features' meanings and the budget; a ranked top 3, asked five times; a trial with and without thinking; all 1,440 training problems; new code, with `LLMDesigner` unused. The second LLM waits until the work with the first is done |
| 2026-12-29 | Rule 15's entry, the code and its tests written (§2, §3) |
| 2026-12-29 | The plan, rule 15's entry and the code committed on the branch, before any LLM call |
| 2026-12-29 | The user manual of the H100's computer read. By its rules, the LLM and the questions now run in one job of the computer's scheduler, on one part of a card (§4). Before, the LLM was to run by itself in the background |
| 2026-12-29 | First look at that computer (§4). The model fits on eight of its parts, and all eight were in use. So the job now finds a free part itself, and asks for 32 GB of memory, since it would get 1 GB otherwise. A script installs everything. Rule 15 gets a dated note, because the LLM runs on a part of a card and not on a whole one |
| 2026-12-29 | The setup script run on that computer: vLLM 0.36.0 in an environment of 20 GB, and the model, 29 GB, at rule 15's commit |
| 2026-12-29 | The first session passed on a part of an H100, with and without thinking (§3) |
| 2026-12-30 | The trial submitted. Its first job found no free part between 14:50 and 15:50 and ended, so nothing was asked. Now a job looks for ten minutes only, and a new script submits it every half hour (§4). Its 24 tries were submitted the same afternoon |
| 2026-12-30 | The trial, from 23:02 to 07:41 the next morning, on a part with 40 GB: all 1,440 calls answered |
| 2026-12-31 | The trial's report (§3). With thinking, the LLM picks CMAES on all 144 problems, so it scores like always taking CMAES, and clearly better than without thinking. By rule 15, the full run is with thinking, on 720 problems. Rule 15's dated note of 2026-12-29 and the scripts for the H100s' computer, all written before the trial began, were not in git yet when this report was made. They were committed and pushed the same day, before any answer of the full run was here |
| 2026-12-31 | Checked that the full run can be stopped and started again, because a job ends after 24 hours. One gap found and closed: an answer that vLLM breaks off when it is told to stop is now asked for again (§3) |

## 2. Code written, 2026-12-29

| File | What it does |
|---|---|
| `aad/llm_selector.py` | The question, with a one-line meaning for each of the 32 features and a one-line description of each of the 92 candidates, in an order drawn from the call's seed; and the pick from five answers |
| `aad/seeds.py` | The seeds of the LLM calls, 5,000,000 + 10 × the problem's index + the repeat. The runs' range now has an end, 4,999,999, so the check that no two ranges overlap covers it too |
| `scripts/phase8_llm.py` | On this computer. `prompts` writes every question of the phase to `questions.jsonl` (7,212: 12 with made-up values and 1,440 × 5) and one of them to `prompt.txt`. `report` scores the answers, applies rule 15's choice between thinking and not thinking, gives the command for the full run, and compares the LLM with the SBS, the VBS and the meta-learner. It makes every question again and stops if a stored call asked anything else, or used other settings or another model |
| `scripts/phase8_ask.py` | On the H100's computer, by itself, with vLLM and `questions.jsonl` next to it. `check` is the first session, `trial` and `full` ask the questions, eight at a time. Each finds a free part of a card, starts the LLM there with the study's settings, and stops it at the end. Every call is stored whole as soon as it ends, so the same command goes on after a stop |
| `scripts/phase8_setup.sh` | Gets that computer ready: installs vLLM in an environment of its own and fetches the model, all in one folder on a `/Data` disk. Goes on where it was if it is interrupted |
| `scripts/phase8_job.pbs` | The job that runs one of these commands under that computer's scheduler |
| `scripts/phase8_tries.sh` | Submits that job 24 times, one try every half hour and never two at a time, until a part of a card is free |
| `.gitattributes` | Keeps the Linux line endings of the three shell scripts, without which that computer cannot read them |
| `tests/test_phase8.py` | 105 tests: the question (what it holds, and that it names no problem and no result), the pick and its ties, reading good and bad answers, asking a stand-in server that answers, fails or stops, a command started twice, the first session, finding a free part of a card, starting and stopping the LLM and its settings, and the report on made-up answers against figures worked out by hand. With the earlier ones, 327 pass |
| `.gitignore` | `questions.jsonl`, the whole calls and the logs stay out of git |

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
- The setup script and the job were run here too, under bash. Small programs
  stood in for conda, pip and vLLM, and `nvidia-smi` gave the answer it had
  given on that computer. The setup stopped where a file was missing or the
  disk was the wrong one, and went on after a broken connection. The job gave
  up where every part was in use, took one that became free, and kept to the
  part it was given. No LLM was left running after any of them.
- On 2026-12-30, the script for the tries ran with stand-ins for `qsub`,
  `qselect` and `qstat`. It submitted 24 jobs half an hour apart, each waiting
  for the one before. It submitted none while older jobs were still there, and
  stopped where the queue took no more.

### The first session, 2026-12-29

`results/phase8/llm_first_session.jsonl`: 43 calls with made-up feature
values, on a part with 40 GB (H100 PCIe, MIG 3g.40gb). Checked here on
2026-12-30 with the study's own code:

- Every question is word for word the one written on this computer, with rule
  15's settings, model and vLLM.
- All 43 answers are valid, each with three different names.
- The same question ten times, five of them with others under way and five
  alone, gave the same answer every time, with and without thinking.
- Without thinking, an answer takes 37 tokens, and the trial's 720 calls about
  10 minutes. With thinking it takes 8,243, and the 720 calls 9.6 hours. All
  1,440 problems would then need 87 hours, more than rule 15's 48. So with
  thinking, the full run covers 720 problems, in 38.5 hours.
- With thinking, the LLM used all of its 8,192 tokens in every answer and was
  then made to answer. The texts discuss the features and do not run in
  circles: at most 2% of their runs of 12 words come up twice. All 12 name
  CMA-ES among the likely best within the first 16% of the text, and all end
  on it. So the limit does not seem to change the first choice, the one that
  counts. The made-up values contradict each other, which one text remarks
  on, so real problems may need less thinking.
- CMAES came first for all 12 made-up problems with thinking, and for 9 of
  them without. These values belong to no problem, so nothing is scored. The
  trial will show whether the choice changes with the features of real
  problems.
- All 12 texts bring up BBOB or COCO, though the question names no benchmark.
  The write-up has to say that the LLM may know these functions.

### The trial, 2026-12-30 to 2026-12-31

`results/phase8/llm_report.txt`: the first two training problems of each
family and dimension (144), five calls each way. The 1,440 calls took 8.6
hours, and every answer is valid. A separate script that uses none of the
report's code gives the same scores, picks and agreement.

| | Mean score | Share of the gap closed | Problems 0.25 or more better than CMAES at B | 0.25 or more worse |
|---|---|---|---|---|
| LLM without thinking | −5.385 | −0.97 | 0 | 21 |
| LLM with thinking | −5.769 | −0.03 | 0 | 0 |
| Meta-learner (Phase 7) | −5.746 | −0.08 | 9 | 18 |
| CMAES at B (the SBS) | −5.780 | 0 | | |
| Always CMAES, at B − S | −5.769 | −0.03 | 0 | 0 |
| The best candidate per problem (VBS) | −6.188 | 1 | 28 | 0 |

- Rule 15 chooses the version with thinking: its mean score is 0.383 lower,
  and 0.1 was enough. All 1,440 problems would need 76 hours of the card, more
  than 48, so the full run covers 720.
- With thinking, the LLM picks CMAES on all 144 problems, so it scores exactly
  like always taking CMAES. CMAES is the first choice in 714 of 720 calls, in
  every dimension and wherever it stands in the list. The features do not
  change the pick, not even on the 28 problems where another candidate is 0.25
  or more better.
- The second and third names are mostly JADE and SHADE, with a population of
  50 in d = 5 and of 100 above. They follow the dimension and hardly the
  problem: two calls give the same second name in 23% of the pairs on the same
  problem, and in 22% on different problems of the same dimension.
- Without thinking, it picks SHADE on 25 problems and CMAES on the others. On
  21 of the 25 it ends 0.25 or more behind CMAES, and on none ahead.
- The LLM and the meta-learner are level here: 0.023 apart, where 0.25 is the
  smallest difference worth finding.
- 719 of the 720 calls with thinking used up the 8,192 tokens. The one that
  ended by itself chose CMAES too. 97% of the texts name BBOB. The write-up
  has to report both.
- The question holds no solved example (rule 15), so this is what the LLM
  knows by itself.
- For Phase 9: a problem's five top threes hold 5.8 names on average. The best
  of them, known only afterwards, would score −6.113. The same five names for
  every problem, CMAES with JADE and SHADE at 50 and 100, would reach −6.080
  in that way. So the LLM's short list holds more than its first choice shows,
  but it is nearly the same list for every problem.

The names are in `llm_answers_train.csv`. The texts are in
`llm_calls_train.jsonl`, which is not in git.

### Stopping and going on, 2026-12-31

The full run needs about 34 hours, and a job ends after 24. So its command was
stopped and started again on this computer, with the study's questions, the
trial's answers and the stand-in for the LLM:

- Killed after 2,020 of the 2,880 calls, about what 24 hours give, and started
  again: every question has one answer. Only the eight under way at that
  moment were asked twice.
- Killed 13 times at random moments, every other time with the last line only
  half written: the same.
- vLLM told to stop while the script goes on. Version 0.36.0 then sends what
  it has of the answers under way, marked `abort`, as if all were well
  (`vllm/v1/engine/core.py` in its code). The script stored those eight as
  invalid answers and never asked them again. Now it stores them as failed and
  asks them again, as rule 15 says for a server that is down.

The trial's 1,440 answers stayed the same, byte for byte, and none of them was
broken off. The report reads the files made in this way: 3,600 valid answers
for the 720 problems.

## 4. How to run Phase 8

The LLM runs on the H100s' computer (Linux), which many people share. The
questions and the report are made on this one. Below, `USER@SERVER` stands for
your login there. The computer's name and address stay out of this file,
because the repository is public.

Its user manual (read on 2026-12-29) has rules, and the steps below keep them:

- Every run is a job of its scheduler, PBS, in the queue `workq`, which is for
  work on a GPU only. So one job starts the LLM, asks the questions and stops
  the LLM. Do not start any of it directly.
- Each person has one GPU part at a time. So a job may start only when your
  last one has ended.
- A program that keeps more than four cores busy without a GPU is stopped
  within a minute. Installing and downloading (step 2) should stay below that.
- Big files go to a `/Data` disk. Nobody backs them up, so copy the answers
  here after every job.
- Software goes into a conda environment of your own.
- The login is yours alone. Access lasts 15 days at most, and then you apply
  again.
- The thesis and the paper must carry the facility's acknowledgement. Its text
  is in the manual.

### What the first look showed

On 2026-12-29 at 18:20, with `nvidia-smi`, `qstat -Qf`, `pbsnodes` and `df`:

- Of the eight H100s, five are divided into parts (MIG instances): four parts
  with 47 GB, four with 40 GB and four with 24 GB. The LLM needs one of the
  eight with 40 GB or more.
- The scheduler does not hand out the parts, so every job has to pick a free
  one. All eight were in use, several of them by more than one program. So the
  job looks for a part that stays empty for five minutes, for up to ten
  minutes. It does not wait longer, because it holds cores that others wait
  for.
- All 128 cores were given out, and 12 jobs waited in the queue. Ours asks for
  four, the queue's default. vLLM needs at least three.
- The queue gives a job 1 GB of memory if it does not ask for more, and 32 GB
  at most. The job asks for 32. The model comes in 66 files of up to 6 GB,
  and vLLM loads one after the other, so that should do.
- The driver (580.126.09, CUDA 13.0) is new enough for vLLM 0.36.0, and so is
  the system. The computer has internet.
- Your home folder is on a `/Data` disk, with 265 GB free. The other three
  disks are almost full.

### Step 1: a folder with the five files

There:

    mkdir -p ~/phase8

On this computer, in the project folder (100 MB):

    scp results\phase8\questions.jsonl scripts\phase8_ask.py scripts\phase8_job.pbs scripts\phase8_setup.sh scripts\phase8_tries.sh USER@SERVER:phase8/

### Step 2: install vLLM and fetch the model, about 50 GB

There:

    cd ~/phase8
    bash phase8_setup.sh

It ends with "Everything is in place". If it stops before that, or the
connection breaks, the same two lines go on from there.

### Step 3: the first session

    qsub -l walltime=03:00:00 -v ASK=check phase8_job.pbs

`qsub` answers with the job's number. In `qstat -u $USER`, Q means that it
waits and R that it runs. Once it runs:

    tail -f phase8_job.log

Ctrl+C ends only the display. The job goes on, even when you log out. It ends
with "Ready for the trial", or says what is wrong. We look at its output
together before the trial. The log keeps the lines of every job, so look at its
end before you submit one again.

### Step 4: the trial, about 9 hours

When `qstat -u $USER` lists no job of yours any more:

    bash phase8_tries.sh ASK=trial

This submits 24 jobs: one that starts now, and one for every half hour after
it. A job that finds no free part ends after ten minutes. The others wait
until the one before has ended (H in `qstat`), so two never run at a time.
Once the trial is done, the rest find nothing to ask and end at once.

The trial ends with "every question has its answer". The log shows the progress
every minute. The time left that it gives is too short all the way, because the
720 quick calls, without thinking, go first. After them, count on about 85
calls an hour (§3).

To remove the jobs that wait, but not one that runs:

    qselect -u $USER -s HQW | xargs -r qdel

### Step 5: copy the answers here and make the report

On this computer, in the project folder (or drag the two files over with
WinSCP, protocol SFTP):

    scp USER@SERVER:phase8/llm_calls_train.jsonl results\phase8
    scp USER@SERVER:phase8/llm_first_session.jsonl results\phase8
    .venv\Scripts\python.exe scripts\phase8_llm.py report

Copy the first file, do not move it: the full run adds its answers to it.
`results\phase8\llm_report.txt` then names the better version and gives the
line that submits the full run.

### Step 6: the full run, about 34 hours

The trial's report chose thinking and the first 720 problems. 576 of them are
left, which makes 2,880 calls. Copy `scripts\phase8_ask.py` there again first,
over the old one, because it changed after the trial (§3). Then, there:

    bash phase8_tries.sh ASK=full,THINKING=on,PROBLEMS=720

The report shows the same run as a single `qsub` line. The script submits it
again every half hour, until a part is free.

A job ends after 24 hours at the latest, so the run takes two. The next one
goes on where it was. If no job is left before the run is done, type the line
again. The log then says how many of the 2,880 calls are already made.

The run goes on from the answers in `llm_calls_train.jsonl` on that computer,
so never move or delete that file there. If it is lost, put your copy back.

After that, step 5 again, and keep a backup copy of `llm_calls_train.jsonl`: it
is the only copy of the answers. The folder there can go when Phase 10 has
asked its questions too.

### If something goes wrong

| What you see | What to do |
|---|---|
| The job stays at Q | It waits for free cores. `qstat -s NUMBER` gives the reason |
| "no part of a card with 40 GB or more was free within 10 minutes" | Every part is in use. The next try starts by itself (step 4). If a whole night of tries finds nothing, ask the computer's administrator which part you can use, and name it: `qsub -v GPU=MIG-...,ASK=trial phase8_job.pbs` |
| The connection broke | Nothing is lost, the job goes on. Log in again and look at `tail -f phase8_job.log` |
| The job has ended before its work was done | Submit the same line again: it asks only what has no answer yet. `phase8_pbs.log` and `tracejob NUMBER` say why the job ended, for example that its 24 hours were over |
| "calls that failed and got no answer" at the end | The same line once more |
| "eight calls in a row failed" | The LLM broke or was stopped. Every answer is kept, and the next try goes on. `llm_server.log` may say why |
| The computer's administrators stop your job | Remove the jobs that wait before anything else (step 4), or the next one starts by itself. Then ask them what to change |
| "Free memory on device ... is less than the desired" | Somebody started on the same part in the same minute. Submit the line again |
| "another command of this script is still running" | Your last job has not ended yet. `qstat -u $USER` lists it |
| The LLM does not start, with any other error | Tell me. For an error about batch invariance, `VLLM_BATCH_INVARIANT=0` in the `-v` list turns that mode off. For "NVMLError_InvalidArgument", [a known bug](https://github.com/vllm-project/vllm/pull/75283), a part listed as "Device 0" helps |
| You want to stop a job | `qdel NUMBER` |
