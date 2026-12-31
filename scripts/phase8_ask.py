"""Phase 8: put the questions to the LLM (rules.md, rule 15; the Phase 8 plan,
decided 2026-12-29). This script works by itself on the computer with the
H100. It needs vLLM 0.36.0, which brings the openai package, and the file
questions.jsonl, which scripts/phase8_llm.py writes, in the folder it is
started from:

    python phase8_ask.py check                 the first session
    python phase8_ask.py trial                 the 144 problems of the trial
    python phase8_ask.py full --thinking on    the other problems (or off)

Each command looks for a free part of a card (a MIG instance), unless
CUDA_VISIBLE_DEVICES names one, starts the LLM there, asks, and stops the LLM
again. So it makes one job of a scheduler (scripts/phase8_job.pbs). Options
added at the end go to vLLM and win over the study's. vLLM's own messages go to
llm_server.log. It runs in its repeatable mode, a beta feature; should it not
start in it with this model, VLLM_BATCH_INVARIANT=0 in the environment turns
the mode off.

check: questions with made-up feature values. Do the answers keep to the list,
does the same call give the same answer again, does the limit on the thinking
work, and how fast is it all? Writes llm_first_session.jsonl.
trial: every question without thinking, then every question with it.
full: the other problems in the version that the trial's report chose;
--problems 720 stops after the first 10 problems of each family and dimension.
trial and full write llm_calls_train.jsonl.

Every call goes into the file as soon as it ends, whole. A command that was
stopped goes on where it was when it is started again: it asks only what has
no answer yet.
"""

import argparse
import json
import os
import re
import shlex
import socket
import subprocess
import sys
import time
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager, nullcontext

import openai

try:
    import fcntl
except ImportError:  # Windows, where only the tests run
    fcntl = None

# Rule 15
MODEL, REVISION = "Qwen/Qwen3.8-27B-FP8", "c3a462cc3d38cf351f3b26cbd763469eeb74ef81"
SERVED_AS = f"Qwen3.8-27B-FP8@{REVISION}"  # the model's name in every response, so each says which version gave it
VLLM = "0.36.0"
THINKING_LIMIT = 8192  # tokens
END_OF_THINKING = "I have to give the solution based on the reasoning directly now.</think>"  # vLLM's own example
PLACES = ("first", "second", "third")

AT_ONCE = 8         # questions under way at a time
ANSWER_LIMIT = 512  # tokens for the answer itself; three names take about 70
PAUSE = 5           # seconds between two looks at whether the LLM is ready
QUESTIONS, FIRST_SESSION, CALLS = "questions.jsonl", "llm_first_session.jsonl", "llm_calls_train.jsonl"
SERVER_LOG = "llm_server.log"
PARTS = {"trial": ("trial",), 720: ("720",), 1440: ("720", "1440")}  # what each command asks

# The H100s are divided into parts, and the scheduler leaves it to each job to find a free one
BIG_ENOUGH = 40_000  # MiB: the LLM fits on a part of 40 or 47 GB, not on one of 24
EMPTY = 200          # MiB: with more in use, somebody's program is on the part
EMPTY_FOR = 300      # seconds: a job that runs several programs leaves its part empty in between
LOOK_FOR = 600       # seconds: a job that looks for a part holds cores that others wait for


def log(line):
    print(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {line}", flush=True)


def duration(seconds):
    return f"{seconds / 60:.0f} minutes" if seconds < 5400 else f"{seconds / 3600:.1f} hours"


# ---------------------------------------------------------------- the card

def smi(*what):
    """What nvidia-smi answers."""
    return subprocess.run(["nvidia-smi", *what], capture_output=True, text=True).stdout


def all_parts():
    """Every part of a card: its name for CUDA_VISIBLE_DEVICES, the card's number, its own on the card, its kind."""
    card, parts = None, {}
    for number, kind, device, name in re.findall(r"^GPU (\d+):|^ +MIG (\S+) +Device +(\d+): \(UUID: (\S+)\)", smi("-L"),
                                                 flags=re.M):
        card = number or card
        if name:
            parts[name] = card, device, kind
    return parts


def free_part():
    """The name of a part of a card on which the LLM fits and which nobody uses. Looks every minute, and takes the
    first that stays empty for five minutes. Stops after ten minutes without one."""
    log("looking for a part of a card with 40 GB or more that stays empty for 5 minutes, for up to 10 minutes")
    start, empty_since, told = time.time(), {}, None
    while True:
        now, parts = time.time(), all_parts()
        memory = re.findall(r"^\| +(\d+) +\d+ +\d+ +(\d+) +\| +(\d+)MiB / +(\d+)MiB", smi(), flags=re.M)
        in_use = {(card, device): int(used) for card, device, used, size in memory if int(size) >= BIG_ENOUGH}
        if not in_use:
            raise SystemExit("nvidia-smi lists no part of a card with 40 GB or more")
        empty_since = {name: empty_since.get(name, now) for name, (card, device, _) in parts.items()
                       if in_use.get((card, device), EMPTY) < EMPTY}
        if len(empty_since) != told:
            told = len(empty_since)
            log(f"{told} of these {len(in_use)} parts are empty")
        for name, since in empty_since.items():
            if now - since >= EMPTY_FOR:
                return name
        if now - start >= LOOK_FOR and not empty_since:
            raise SystemExit("no part of a card with 40 GB or more was free within 10 minutes, so nothing was asked. "
                             "Submit the same job again later")
        time.sleep(60)


def card():
    """The card with its driver and, if CUDA_VISIBLE_DEVICES names a part of it, the kind of part, all as nvidia-smi
    calls them."""
    try:
        cards = smi("--query-gpu=name,driver_version", "--format=csv,noheader").splitlines()
        mine = all_parts().get(os.environ.get("CUDA_VISIBLE_DEVICES"))
    except FileNotFoundError:
        return "unknown"
    return f"{cards[int(mine[0])]}, MIG {mine[2]}" if mine else ", ".join(sorted(set(cards)))


# ---------------------------------------------------------------- the server

def version(port):
    """Which vLLM answers on *port*, None if none does."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/version", timeout=30) as reply:
            return json.load(reply)["version"]
    except OSError:
        return None


@contextmanager
def running_llm(more):
    """vLLM with the study's settings, for as long as the block lasts; *more*
    are options for it. Waits until it answers and gives its port and its
    command. Stops if vLLM gives up, or is not ready within an hour."""
    if not os.environ.get("CUDA_VISIBLE_DEVICES"):
        os.environ["CUDA_VISIBLE_DEVICES"] = free_part()
    with socket.socket() as free:  # a port that nobody uses: others may run an LLM on this computer too
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    options = ["serve", MODEL, "--revision", REVISION, "--tokenizer-revision", REVISION,
               "--served-model-name", SERVED_AS, "--host", "127.0.0.1", "--port", str(port),
               "--max-model-len", "16384", "--max-num-seqs", str(AT_ONCE), "--gpu-memory-utilization", "0.95",
               "--language-model-only", "--reasoning-parser", "qwen3", "--reasoning-config",
               json.dumps({"reasoning_start_str": "<think>", "reasoning_end_str": END_OF_THINKING}), *more]
    os.environ.setdefault("VLLM_BATCH_INVARIANT", "1")  # an answer does not depend on the other questions under way
    os.environ["VLLM_NO_USAGE_STATS"] = "1"
    command = f"VLLM_BATCH_INVARIANT={os.environ['VLLM_BATCH_INVARIANT']} {shlex.join(['vllm', *options])}"
    log(command)
    log(f"the LLM starts on {card()}, which takes some minutes. Its own messages go to {SERVER_LOG}")
    start = time.time()
    with open(SERVER_LOG, "w", encoding="utf-8") as fh:  # the vllm of the environment whose Python runs this script
        server = subprocess.Popen([os.path.join(os.path.dirname(sys.executable), "vllm"), *options], stdout=fh,
                                  stderr=subprocess.STDOUT)
    try:
        while version(port) is None:
            if server.poll() is not None or time.time() - start > 3600:
                with open(SERVER_LOG, encoding="utf-8", errors="replace") as fh:
                    errors = [line for line in fh if "error" in line.lower()]
                raise SystemExit(f"the LLM did not start (code {server.poll()}). The errors in {SERVER_LOG}:\n"
                                 + "".join(errors[-20:]))
            time.sleep(PAUSE)
        log(f"the LLM is ready after {duration(time.time() - start)}")
        yield port, command
    finally:
        server.terminate()
        try:
            server.wait(60)
        except subprocess.TimeoutExpired:
            server.kill()


def connect(port, command=None):
    """The LLM that answers on *port*: a client for it, and what every call's
    record says about it. Stops if none does, or another version of vLLM."""
    found = version(port)
    if found is None:
        raise SystemExit(f"no LLM answers on port {port}")
    if found != VLLM:
        raise SystemExit(f"this is vLLM {found}, and rule 15 says {VLLM}: pip install vllm=={VLLM}")
    client = openai.OpenAI(base_url=f"http://127.0.0.1:{port}/v1", api_key="none", timeout=3600, max_retries=0)
    return client, {"vllm": found, "card": card(), "command": command}


# ---------------------------------------------------------------- one call

def settings(thinking, limit=THINKING_LIMIT):
    """How a call samples: as the model's card advises, without its presence
    penalty (rule 15)."""
    more = {"top_k": 20, "min_p": 0.0, "repetition_penalty": 1.0, "chat_template_kwargs": {"enable_thinking": thinking}}
    if thinking:
        return {"temperature": 1.0, "top_p": 0.95, "presence_penalty": 0.0, "max_tokens": limit + ANSWER_LIMIT,
                "extra_body": {**more, "thinking_token_budget": limit}}
    return {"temperature": 0.7, "top_p": 0.8, "presence_penalty": 0.0, "max_tokens": ANSWER_LIMIT, "extra_body": more}


def answer_format(names):
    """The only answer that vLLM lets the LLM give: three of the *names*, as JSON."""
    schema = {"type": "object", "properties": {place: {"type": "string", "enum": names} for place in PLACES},
              "required": list(PLACES), "additionalProperties": False}
    return {"type": "json_schema", "json_schema": {"name": "top_3", "schema": schema}}


def read_answer(record, names):
    """The names an answer gives, the first choice first. A second or third
    name that comes twice or is not on the list is left out. Empty if the call
    is invalid: it failed, its answer was cut off or cannot be read, or its
    first name is not on the list (rules 12 and 15)."""
    if "error" in record or record["response"]["choices"][0]["finish_reason"] != "stop":
        return []
    try:
        answer = json.loads(record["response"]["choices"][0]["message"].get("content") or "")
    except ValueError:
        return []
    given = [answer.get(place) for place in PLACES] if isinstance(answer, dict) else [None]
    if given[0] not in names:
        return []
    return [name for k, name in enumerate(given) if name in names and name not in given[:k]]


def ask(client, server, names, question, thinking, limit=THINKING_LIMIT):
    """Put *question* to the LLM. Returns the call's record, whatever comes of it."""
    how = settings(thinking, limit)
    record = {**question, "thinking": thinking, "settings": how, "server": server,
              "time": time.strftime("%Y-%m-%d %H:%M:%S")}
    start = time.perf_counter()
    try:
        response = client.chat.completions.create(
            model=SERVED_AS, messages=[{"role": "user", "content": question["prompt"]}], seed=question["seed"],
            response_format=answer_format(names), **how)
        record["response"] = response.to_dict(exclude_none=True)
        if response.choices[0].finish_reason == "abort":
            record["error"] = "the LLM was stopped during this call, and its answer broken off"
    except openai.OpenAIError as error:
        record["error"] = f"{type(error).__name__}: {error}"
    record["seconds"] = round(time.perf_counter() - start, 3)
    return record


# ---------------------------------------------------------------- the first session

def check(ask_one, names, questions, path):
    """The first session: 43 calls with made-up feature values. In each
    version, 16 calls eight at a time, five of them the same question with the
    same seed, and then this question five times alone. At the end one call
    whose thinking is limited to 256 tokens."""
    first, others = questions[0], iter(questions[1:])
    mixed = [first if k in (0, 3, 6, 9, 12) else next(others) for k in range(16)]
    ready = True
    with open(path, "a", encoding="utf-8") as fh, ThreadPoolExecutor(AT_ONCE) as pool:
        def keep(record):
            fh.write(json.dumps(record) + "\n")
            fh.flush()
            if "error" in record:
                raise SystemExit(f"the LLM's server returned an error: {record['error']}")
            return record

        tokens = lambda records: sum(r["response"]["usage"]["completion_tokens"] for r in records)  # noqa: E731
        for thinking in (False, True):
            start = time.time()
            together = [keep(r) for r in pool.map(lambda q: ask_one(q, thinking), mixed)]
            seconds = time.time() - start
            alone = [keep(ask_one(first, thinking)) for _ in range(5)]
            valid = sum(bool(read_answer(r, names)) for r in together + alone)
            ready &= valid >= 20  # rule 15 lets 5% of the calls be invalid
            same = [r for r in together + alone if r["problem"] == first["problem"]]
            answers = Counter(json.dumps(r["response"]["choices"][0]["message"], sort_keys=True) for r in same)
            choices = Counter((read_answer(r, names) or [None])[0] for r in same)
            log("With thinking" if thinking else "Without thinking")
            log(f"  {valid} of 21 answers are valid")
            log("  the same question ten times: " + (
                "the same answer every time" if len(answers) == 1 else
                f"{len(answers)} different answers; {max(choices.values())} of the first choices are the same"))
            log(f"  {tokens(together) / 16:,.0f} tokens an answer; {tokens(together) / seconds:,.0f} tokens a second "
                f"with eight at once, {tokens(alone) / sum(r['seconds'] for r in alone):,.0f} with one alone")
            log(f"  so the trial takes about {duration(720 * seconds / 16)} in this version, and the full run "
                f"{duration(6480 * seconds / 16)}")
        limited = keep(ask_one(first, True, 256))
        works = bool(read_answer(limited, names))
        log("the limit on the thinking " + ("works" if works else "does not work: an answer limited to 256 tokens of "
                                            "thinking was cut off or cannot be read"))
        log(f"a question is about {together[0]['response']['usage']['prompt_tokens']:,} tokens long")
    if not (ready and works):
        raise SystemExit("Not ready for the trial: the lines above say why")
    log("Ready for the trial.")


# ---------------------------------------------------------------- the trial and the full run

def key(record):
    """What tells one call of the study from another."""
    return record["prompt_version"], record["thinking"], record["problem"], record["repeat"]


def lock(fh):
    """Hold the open file *fh* until this command ends, however it ends. Stops if another command holds it: two at
    a time would take two parts of the card, ask everything twice, and slow down the calls whose time counts (rule
    15)."""
    try:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise SystemExit("another command of this script is still running in this folder. qstat -u $USER lists your "
                         "jobs") from None
    except OSError:
        pass  # this file system has no locks


def answered(path):
    """The calls in the file *path* that got an answer, valid or not."""
    if not os.path.exists(path):
        return set()
    with open(path, "rb+") as fh:  # cut off a last line that was only half written
        whole = fh.read().rfind(b"\n") + 1
        fh.truncate(whole)
    with open(path, encoding="utf-8") as fh:
        return {key(r) for r in map(json.loads, fh) if "error" not in r}


def run(ask_one, names, todo, path):
    """Make every call of *todo*, pairs of a question and whether to think,
    eight at a time, and add each to the file *path* as soon as it ends. Stops
    when eight in a row fail."""
    start = last = time.time()
    invalid = failed = in_a_row = 0
    pool = ThreadPoolExecutor(AT_ONCE)
    try:
        with open(path, "a", encoding="utf-8") as fh:
            for n, call in enumerate(as_completed([pool.submit(ask_one, *job) for job in todo]), 1):
                record = call.result()
                fh.write(json.dumps(record) + "\n")
                fh.flush()
                if "error" in record:
                    failed, in_a_row = failed + 1, in_a_row + 1
                    if in_a_row == AT_ONCE:
                        raise SystemExit(f"eight calls in a row failed, the last with: {record['error']}\n"
                                         f"Every answer is kept. {SERVER_LOG} may say why. The same command goes on "
                                         "from here")
                else:
                    in_a_row = 0
                    invalid += not read_answer(record, names)
                if n == len(todo) or time.time() - last >= 60:
                    last = time.time()
                    log(f"{n} of {len(todo)} calls made, {invalid} of them invalid; about "
                        f"{duration((last - start) / n * (len(todo) - n))} left")
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    if failed:
        log(f"calls that failed and got no answer: {failed}. The same command asks them again")
    else:
        log(f"every question has its answer. Copy {path} to results/phase8 on the study's computer and run the report "
            "there")


# ---------------------------------------------------------------- the command

def main(argv=None):
    parser = argparse.ArgumentParser(description="Phase 8: put the questions to the LLM on the H100")
    parser.add_argument("which", choices=("check", "trial", "full"))
    parser.add_argument("--thinking", choices=("on", "off"), help="full: the version that the trial's report chose")
    parser.add_argument("--problems", type=int, choices=(720, 1440), help="full: 1440 if not given")
    parser.add_argument("--port", help="ask the LLM that already answers on this port, instead of starting one")
    args, more = parser.parse_known_args(argv)
    if (args.which == "full") != (args.thinking is not None):
        parser.error("--thinking goes with full, and full needs it")
    if args.problems and args.which != "full":
        parser.error("--problems goes with full only")
    if more and args.port:
        parser.error(f"unknown options: {' '.join(more)}")
    os.environ["no_proxy"] = "127.0.0.1"  # the calls must not go to a cluster's web proxy

    with open(QUESTIONS, "r+", encoding="utf-8") as fh:  # r+: over a network, a lock needs a file open for writing
        if fcntl:
            lock(fh)
        head, *questions = map(json.loads, fh)
        if len(questions) != head["questions"]:
            raise SystemExit(f"{QUESTIONS} is not whole: copy it again")
        names = head["candidates"]
        if args.which != "check":
            parts = PARTS["trial" if args.which == "trial" else args.problems or 1440]
            versions = (False, True) if args.which == "trial" else (args.thinking == "on",)
            done = answered(CALLS)
            every = [(q, thinking) for thinking in versions for q in questions if q["part"] in parts]
            todo = [(q, thinking) for q, thinking in every if key({**q, "thinking": thinking}) not in done]
            log(f"{len(every) - len(todo)} of {len(every)} calls already made, {len(todo)} to make")
            if not todo:
                return
        try:
            with nullcontext((args.port, None)) if args.port else running_llm(more) as (port, command):
                client, server = connect(port, command)
                ask_one = lambda *what: ask(client, server, names, *what)  # noqa: E731
                if args.which == "check":
                    check(ask_one, names, [q for q in questions if q["part"] == "check"], FIRST_SESSION)
                else:
                    run(ask_one, names, todo, CALLS)
        except KeyboardInterrupt:
            log("stopped by Ctrl+C. Every answer so far is kept: the same command goes on from here")
            os._exit(1)  # at once, without waiting for the calls under way


if __name__ == "__main__":
    main()
