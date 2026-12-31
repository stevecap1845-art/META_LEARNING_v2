"""
tests/test_phase8.py
--------------------
Tests for the Phase 8 code: the question put to the LLM and the pick made
from its answers, the script that asks it, and the files and the report on
this side. No LLM is called: a small stand-in server on this computer
answers instead. Everything is written to scratch folders, never to
results/phase8.
Run with:  python -m pytest tests/ -v
"""

import csv
import itertools
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

import cma
import numpy as np
import pytest

import phase5_runs
import phase7_cv
import phase8_ask as asking
import phase8_llm as p8
from aad.candidates import CANDIDATES
from aad.llm_selector import ALGORITHMS, MEANINGS, PROMPT_VERSION, REPEATS, pick, question
from aad.seeds import RANGES, check_ranges, llm_seed, run_seed

NAMES = [c.id for c in CANDIDATES]


def listed(text):
    """The names in a question's list of algorithms, in its order."""
    return re.findall(r"^([\w-]+): ", text, flags=re.M)


def kept_features():
    with open(os.path.join(phase5_runs.P4_DIR, "features_kept.json"), encoding="utf-8") as fh:
        return json.load(fh)["kept"]


def made_up_values():
    return {name: 0.123456 + k for k, name in enumerate(kept_features())}


class TestSeeds:
    def test_the_seed_of_a_call(self):
        """Rule 15: 5,000,000 + 10 x p + j."""
        assert llm_seed(0, 0) == 5_000_000
        assert llm_seed(72, 4) == 5_000_724
        assert llm_seed(3_071, 4) == 5_030_714  # the last test problem's last call

    @pytest.mark.parametrize("index, repeat", [(-1, 0), (4_000, 0), (0, -1), (0, 10)])
    def test_bad_input_is_rejected(self, index, repeat):
        with pytest.raises(ValueError):
            llm_seed(index, repeat)

    def test_clear_of_every_other_range(self):
        check_ranges()
        first, last = RANGES["LLM calls"]
        assert first == llm_seed(0, 0) and last == llm_seed(3_999, 9)
        assert run_seed(3_999, 999) < first  # the runs' seeds end before the calls' begin
        with pytest.raises(ValueError):
            run_seed(4_000, 0)


class TestQuestion:
    def test_every_kept_feature_and_every_algorithm_is_explained(self):
        assert sorted(MEANINGS) == sorted(kept_features())
        assert set(ALGORITHMS) == {c.algorithm for c in CANDIDATES} - {"ea"}  # the ea is described by its operators

    def test_it_holds_the_values_the_dimension_the_budget_and_the_measure(self):
        text = question(10, made_up_values(), seed=5_000_720)
        assert "10 continuous variables" in text and "500 points" in text and "19,500 function evaluations" in text
        assert "log10" in text and "1e-8" in text and "30 runs" in text
        for k, name in enumerate(kept_features()):
            assert f"\n{name} = {0.123456 + k:.4g} ({MEANINGS[name]})\n" in text
        assert [f"{n:,} function evaluations" in question(d, made_up_values(), seed=1)
                for d, n in ((5, 9_750), (20, 39_000))] == [True, True]

    def test_it_lists_every_candidate_once(self):
        assert sorted(listed(question(5, made_up_values(), seed=5_000_720))) == sorted(NAMES)

    def test_how_candidates_are_described(self):
        text = question(20, made_up_values(), seed=5_000_720)
        assert ("\nea-tournament-sbx-gaussian-p20: evolutionary algorithm with tournament selection, SBX crossover "
                "and Gaussian mutation, population 20\n") in text
        assert "\nDE-p50: differential evolution (DE/rand/1, F = 0.5, CR = 0.9), population 50\n" in text
        assert "\nSA-p2: simulated annealing, population 2\n" in text
        assert next(line for line in text.splitlines() if line.startswith("L_SHADE-p50: ")).endswith(
            "population 50, which does not shrink here")

    @pytest.mark.parametrize("d", [5, 10, 20])
    def test_cma_es_has_pycmas_own_population_and_restarts(self, d):
        line = next(x for x in question(d, made_up_values(), seed=1).splitlines() if x.startswith("CMAES: "))
        population = cma.CMAEvolutionStrategy(np.zeros(d), 2, {"verbose": -9}).popsize
        assert f"population of {population};" in line and "restarts with twice the population" in line

    def test_it_never_says_which_problem_it_is_or_how_anything_did(self):
        text = question(10, made_up_values(), seed=5_000_720)
        for word in ("BBOB", "COCO", "benchmark", "family", "fold", "Sphere", "Rastrigin", "SBS", "best on average",
                     "5000720", "5,000,720", "mealpy", "pycma"):
            assert word.lower() not in text.lower(), word
        assert not re.search(r"\bF\d+\b", text)

    def test_each_seed_has_its_own_order_and_the_same_seed_the_same_question(self):
        order = lambda seed: listed(question(5, made_up_values(), seed))  # noqa: E731
        assert order(5_000_720) == order(5_000_720) != order(5_000_721)
        first = {order(llm_seed(p, 0))[0] for p in range(60)}
        assert len(first) > 30  # any candidate may come first


class TestPick:
    def test_the_most_frequent_first_choice(self):
        assert pick(["CMAES", "DE-p50", "DE-p50", "CMAES", "DE-p50"]) == "DE-p50"

    def test_a_tie_goes_to_the_earliest(self):
        assert pick(["PSO-p20", "CMAES", "DE-p50", "DE-p50", "CMAES"]) == "CMAES"
        assert pick(["PSO-p20", "CMAES", "DE-p50", "SMA-p20", "GA-p20"]) == "PSO-p20"

    def test_invalid_calls_do_not_vote(self):
        assert pick([None, None, None, "DE-p50", None]) == "DE-p50"
        assert pick([None] * REPEATS) is None


# ---------------------------------------------------------------- the script for the H100

def keeps_to_the_list(body):
    """An LLM that does as it is told: three names that depend on the call's seed, after some thinking if asked to."""
    names = body["response_format"]["json_schema"]["schema"]["properties"]["first"]["enum"]
    three = np.random.default_rng(body["seed"]).choice(names, 3, replace=False).tolist()
    answer = {"content": json.dumps(dict(zip(("first", "second", "third"), three))), "tokens": 60}
    if body["chat_template_kwargs"]["enable_thinking"]:
        answer.update(reasoning=f"Thinking about {three[0]}.", tokens=60 + min(4_000, body["thinking_token_budget"]))
    return answer


class StandIn(ThreadingHTTPServer):
    """A small server that plays vLLM. It answers a question with what *play*
    makes of the request, or with an error if that is a number, and remembers
    what it was asked and how many questions were under way at once."""

    def __init__(self, play=keeps_to_the_list, version="0.36.0", port=0):
        super().__init__(("127.0.0.1", port), Handler)
        self.play, self.version = play, version
        self.asked, self.under_way, self.most_at_once, self.lock = [], 0, 0, threading.Lock()

    @property
    def port(self):
        return str(self.server_address[1])

    def __enter__(self):
        threading.Thread(target=self.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *_):
        self.shutdown()
        self.server_close()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"  # keeps a connection open for the next question, as vLLM does

    def log_message(self, *_):
        pass

    def reply(self, status, content):
        data = json.dumps(content).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        assert self.path == "/version"
        self.reply(200, {"version": self.server.version})

    def do_POST(self):
        assert self.path == "/v1/chat/completions"
        body, server = json.loads(self.rfile.read(int(self.headers["Content-Length"]))), self.server
        with server.lock:
            server.asked.append(body)
            server.under_way += 1
            server.most_at_once = max(server.most_at_once, server.under_way)
        answer = server.play(body)
        with server.lock:
            server.under_way -= 1
        if isinstance(answer, int):
            self.reply(answer, {"error": {"message": "the engine broke", "type": "error", "code": answer}})
            return
        message = {"role": "assistant", "content": answer["content"], "reasoning": answer.get("reasoning"),
                   "tool_calls": []}
        self.reply(200, {  # laid out like vLLM's own, with fields that the openai package does not know
            "id": "chatcmpl-1", "object": "chat.completion", "created": 1, "model": body["model"],
            "choices": [{"index": 0, "message": message, "logprobs": None, "stop_reason": None,
                         "finish_reason": answer.get("finish_reason", "stop")}],
            "usage": {"prompt_tokens": 4_000, "completion_tokens": answer["tokens"],
                      "total_tokens": 4_000 + answer["tokens"]}, "kv_transfer_params": None})


@pytest.fixture()
def folder(tmp_path, monkeypatch):
    """A folder like the one on the H100's computer, with a small file of
    questions: 12 made-up ones, and 2 problems in each of the other parts."""
    problems = {"check": range(3_900, 3_912), "trial": (72, 73), "720": (74, 75), "1440": (82, 83)}
    questions = [{"part": part, "prompt_version": 1, "problem": p, "repeat": j, "seed": llm_seed(p, j),
                  "prompt": f"Question {p}, repeat {j}"}
                 for part, indices in problems.items() for p in indices for j in range(1 if part == "check" else 5)]
    header = {"prompt_version": 1, "candidates": NAMES, "questions": len(questions)}
    write_lines(tmp_path / "questions.jsonl", [header, *questions])
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.fixture()
def vllm(folder, monkeypatch):
    """Where the script starts vLLM, a small program of the test's starts instead. Returns the function that sets
    the program and gives the list of (command, process) of what was started."""
    for name in ("VLLM_BATCH_INVARIANT", "VLLM_NO_USAGE_STATS"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "MIG-given")
    monkeypatch.setattr(asking, "PAUSE", 0.1)
    popen, started = subprocess.Popen, []

    def play(program):
        (folder / "vllm.py").write_text(program, encoding="utf-8")

        def start(command, **how):
            if os.path.basename(command[0]) != "vllm":
                return popen(command, **how)
            started.append((command, popen([sys.executable, "vllm.py", *command[1:]], **how)))
            return started[-1][1]
        monkeypatch.setattr(subprocess, "Popen", start)
        return started
    yield play
    for _, process in started:
        process.kill()


LOADS_AND_ANSWERS = f"""
import os, sys, time
sys.path.insert(0, {os.path.dirname(os.path.abspath(__file__))!r})
from test_phase8 import StandIn, keeps_to_the_list
print("INFO loading the model on", os.environ["CUDA_VISIBLE_DEVICES"], flush=True)
time.sleep(0.5)
play = (lambda body: 500) if "--breaks" in sys.argv else keeps_to_the_list
with StandIn(play, port=int(sys.argv[sys.argv.index("--port") + 1])):
    time.sleep(600)
"""
GIVES_UP = """
print("INFO loading the model")
print("(EngineCore pid=7) ERROR ValueError: Free memory on device cuda:0 (3.1/39.5 GiB) on startup is less than "
      "the desired GPU memory utilization")
raise SystemExit(3)
"""


def write_lines(path, records):
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")


def calls(folder, name="llm_calls_train.jsonl"):
    with open(folder / name, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh]


def which(record):
    return record["thinking"], record["problem"], record["repeat"]


class TestReadingAnAnswer:
    @pytest.mark.parametrize("content, read", [
        ('{"first": "CMAES", "second": "DE-p50", "third": "SHADE-p20"}', ["CMAES", "DE-p50", "SHADE-p20"]),
        ('{"first": "CMAES", "second": "CMAES", "third": "SHADE-p20"}', ["CMAES", "SHADE-p20"]),  # a name twice
        ('{"first": "CMAES", "second": "Adam", "third": "SHADE-p20"}', ["CMAES", "SHADE-p20"]),
        ('{"first": "CMAES"}', ["CMAES"]),
        ('{"first": "Adam", "second": "DE-p50", "third": "SHADE-p20"}', []),  # the first name decides
        ('{"first": ["CMAES"], "second": "DE-p50", "third": "SHADE-p20"}', []),
        ('{"second": "DE-p50", "third": "SHADE-p20"}', []), ('["CMAES", "DE-p50", "SHADE-p20"]', []),
        ('{"first": "CMAES", "sec', []), ("CMAES", []), ("", []), (None, [])])
    def test_the_names_in_an_answer(self, content, read):
        response = {"choices": [{"finish_reason": "stop", "message": {"content": content}}]}
        assert asking.read_answer({"response": response}, NAMES) == read

    def test_an_answer_cut_off_and_a_failed_call_are_invalid(self):
        content = '{"first": "CMAES", "second": "DE-p50", "third": "SHADE-p20"}'
        cut_off = {"choices": [{"finish_reason": "length", "message": {"content": content}}]}
        assert asking.read_answer({"response": cut_off}, NAMES) == []
        assert asking.read_answer({"error": "InternalServerError: the engine broke"}, NAMES) == []


class TestAsking:
    def test_what_is_sent(self, folder):
        """Rule 15: the question alone, the call's own seed, the card's sampling without its presence penalty."""
        with StandIn() as llm:
            asking.main(["trial", "--port", llm.port])
        assert len(llm.asked) == 20 and [r["thinking_token_budget"] if "thinking_token_budget" in r else None
                                         for r in llm.asked].count(8_192) == 10
        sent = {(r["chat_template_kwargs"]["enable_thinking"], r["seed"]): r for r in llm.asked}
        off, on = sent[False, llm_seed(73, 4)], sent[True, llm_seed(73, 4)]
        for body in (off, on):
            assert body["model"] == "Qwen3.8-27B-FP8@c3a462cc3d38cf351f3b26cbd763469eeb74ef81"
            assert body["messages"] == [{"role": "user", "content": "Question 73, repeat 4"}]
            assert (body["top_k"], body["min_p"], body["repetition_penalty"], body["presence_penalty"]) == (20, 0, 1, 0)
            schema = body["response_format"]["json_schema"]["schema"]
            assert body["response_format"]["type"] == "json_schema" and not schema["additionalProperties"]
            assert list(schema["properties"]) == schema["required"] == ["first", "second", "third"]
            assert all(place == {"type": "string", "enum": NAMES} for place in schema["properties"].values())
        assert (off["temperature"], off["top_p"], off["max_tokens"]) == (0.7, 0.8, 512)
        assert (on["temperature"], on["top_p"], on["max_tokens"]) == (1.0, 0.95, 8_192 + 512)
        assert "thinking_token_budget" not in off
        known = {"model", "messages", "seed", "temperature", "top_p", "top_k", "min_p", "repetition_penalty",
                 "presence_penalty", "max_tokens", "response_format", "chat_template_kwargs", "thinking_token_budget"}
        assert set(on) == known and set(off) == known - {"thinking_token_budget"}

    def test_every_call_is_stored_whole(self, folder):
        with StandIn() as llm:
            asking.main(["trial", "--port", llm.port])
        stored = {which(r): r for r in calls(folder)}
        assert sorted(stored) == [(t, p, j) for t in (False, True) for p in (72, 73) for j in range(5)]
        record = stored[True, 73, 2]
        assert (record["prompt"], record["seed"], record["prompt_version"]) == ("Question 73, repeat 2", 5_000_732, 1)
        assert record["settings"] == asking.settings(True)
        assert record["server"]["vllm"] == "0.36.0" and record["seconds"] > 0
        assert re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d", record["time"])
        choice = record["response"]["choices"][0]
        assert choice["message"]["reasoning"].startswith("Thinking about") and choice["finish_reason"] == "stop"
        assert record["response"]["usage"]["completion_tokens"] == 4_060
        assert record["response"]["model"].endswith(asking.REVISION)
        assert len(asking.read_answer(record, NAMES)) == 3

    def test_without_thinking_comes_first_and_eight_are_asked_at_once(self, folder):
        def slowly(body):
            time.sleep(0.1)
            return keeps_to_the_list(body)
        with StandIn(slowly) as llm:
            asking.main(["trial", "--port", llm.port])
        thinking = [r["chat_template_kwargs"]["enable_thinking"] for r in llm.asked]
        assert not any(thinking[:3]) and all(thinking[-3:])  # where the two meet, calls overtake each other
        assert llm.most_at_once == 8

    def test_a_stopped_command_goes_on_where_it_stopped(self, folder):
        path = folder / "llm_calls_train.jsonl"
        with StandIn() as llm:
            asking.main(["trial", "--port", llm.port])
        whole = path.read_text(encoding="utf-8").splitlines(keepends=True)
        path.write_text("".join(whole[:7]) + whole[7][:100], encoding="utf-8")  # the power went during the 8th line
        with StandIn() as llm:
            asking.main(["trial", "--port", llm.port])
        assert len(llm.asked) == 13
        assert len(calls(folder)) == 20 == len({which(r) for r in calls(folder)})

    def test_an_answer_is_never_asked_for_again(self, folder, capsys):
        """Not even an invalid one."""
        with StandIn(lambda body: {"content": "I would take CMA-ES.", "tokens": 9}) as llm:
            asking.main(["trial", "--port", llm.port])
            assert "20 of 20 calls made, 20 of them invalid" in capsys.readouterr().out
            asking.main(["trial", "--port", llm.port])
        assert len(llm.asked) == 20 == len(calls(folder))

    def test_a_failed_call_is_stored_and_asked_again(self, folder, capsys):
        with StandIn(lambda body: 500 if body["seed"] == 5_000_723 else keeps_to_the_list(body)) as llm:
            asking.main(["trial", "--port", llm.port])
        failed = [r for r in calls(folder) if "error" in r]
        assert sorted(map(which, failed)) == [(False, 72, 3), (True, 72, 3)]
        assert "the engine broke" in failed[0]["error"] and "response" not in failed[0]
        assert "got no answer: 2. The same command" in capsys.readouterr().out
        with StandIn() as llm:
            asking.main(["trial", "--port", llm.port])
        assert [body["seed"] for body in llm.asked] == [5_000_723, 5_000_723]

    def test_an_answer_broken_off_by_a_stop_is_asked_for_again(self, folder):
        """vLLM 0.36.0, when it is told to stop, sends what it has of the answers under way, as if all were well."""
        broken_off = {"content": None, "reasoning": "Thinking ab", "tokens": 3, "finish_reason": "abort"}
        with StandIn(lambda body: broken_off if body["seed"] == 5_000_723 else keeps_to_the_list(body)) as llm:
            asking.main(["trial", "--port", llm.port])
        assert sorted(which(r) for r in calls(folder) if "error" in r) == [(False, 72, 3), (True, 72, 3)]
        with StandIn() as llm:
            asking.main(["trial", "--port", llm.port])
        assert [body["seed"] for body in llm.asked] == [5_000_723, 5_000_723]

    def test_it_stops_when_the_server_is_down(self, folder):
        """Else a dead server would fail every remaining question within minutes."""
        lines = (folder / "questions.jsonl").read_text(encoding="utf-8").splitlines()
        many = [{**json.loads(lines[-1]), "part": "trial", "problem": 100 + p, "repeat": j}
                for p in range(20) for j in range(5)]
        write_lines(folder / "questions.jsonl", [{**json.loads(lines[0]), "questions": len(many)}, *many])
        with StandIn(lambda body: 500 if len(llm.asked) > 20 else keeps_to_the_list(body)) as llm:
            with pytest.raises(SystemExit, match="the engine broke"):
                asking.main(["trial", "--port", llm.port])
        assert len(llm.asked) < 50
        assert sum("error" not in r for r in calls(folder)) == 20

    @pytest.mark.parametrize("trouble, asked", [(None, 20), (BlockingIOError(), 0), (OSError("no locks here"), 20)])
    def test_two_commands_never_ask_at_the_same_time(self, folder, monkeypatch, trouble, asked):
        """Started again while it still runs, a command would ask everything twice, and the calls that rule 15
        times would take longer. A file system without locks is no reason to stop."""
        class Lock:  # Linux's fcntl, which Windows does not have
            LOCK_EX, LOCK_NB, held = 2, 4, []

            def flock(self, fh, how):
                assert fh.name == "questions.jsonl" and fh.writable() and how == self.LOCK_EX | self.LOCK_NB
                if trouble:
                    raise trouble
                self.held.append(fh)

        lock = Lock()
        monkeypatch.setattr(asking, "fcntl", lock)
        still_held = []
        with StandIn(lambda body: still_held.append(all(not fh.closed for fh in lock.held))
                     or keeps_to_the_list(body)) as llm:
            if asked:
                asking.main(["trial", "--port", llm.port])
            else:
                with pytest.raises(SystemExit, match="still running"):
                    asking.main(["trial", "--port", llm.port])
        assert len(llm.asked) == asked and all(still_held) and len(lock.held) == (trouble is None)

    def test_full_asks_the_other_problems_in_the_chosen_version(self, folder):
        with StandIn() as llm:
            asking.main(["full", "--thinking", "on", "--problems", "720", "--port", llm.port])
            assert {which(r) for r in calls(folder)} == {(True, p, j) for p in (74, 75) for j in range(5)}
            asking.main(["full", "--thinking", "on", "--port", llm.port])
        assert len(llm.asked) == 20  # the first ten were not asked again
        assert {which(r) for r in calls(folder)} == {(True, p, j) for p in (74, 75, 82, 83) for j in range(5)}

    @pytest.mark.parametrize("arguments", [["full"], ["trial", "--thinking", "on"], ["check", "--problems", "720"],
                                           ["trial", "--port", "1", "--max-num-seqs", "4"]])
    def test_options_go_with_their_command_only(self, folder, arguments, capsys):
        with pytest.raises(SystemExit) as stop:
            asking.main(arguments)
        assert stop.value.code == 2 and "error" in capsys.readouterr().err

    def test_it_stops_without_a_server(self, folder):
        with StandIn() as llm:
            port = llm.port
        with pytest.raises(SystemExit, match=f"no LLM answers on port {port}"):
            asking.main(["trial", "--port", port])
        assert not (folder / "llm_calls_train.jsonl").exists()

    def test_it_stops_at_another_version_of_vllm(self, folder):
        with StandIn(version="0.37.0") as llm, pytest.raises(SystemExit, match="0.37.0"):
            asking.main(["trial", "--port", llm.port])
        assert not llm.asked

    def test_it_stops_at_a_broken_copy_of_the_questions(self, folder):
        path = folder / "questions.jsonl"
        path.write_text("".join(path.read_text(encoding="utf-8").splitlines(keepends=True)[:-1]), encoding="utf-8")
        with StandIn() as llm, pytest.raises(SystemExit, match="copy it again"):
            asking.main(["trial", "--port", llm.port])
        assert not llm.asked

    def test_it_works_by_itself_behind_a_web_proxy(self, folder):
        """On the H100's computer there is no repository, and a cluster often sends web requests to a proxy."""
        shutil.copy(asking.__file__, folder)
        with StandIn() as llm:
            done = subprocess.run([sys.executable, "phase8_ask.py", "trial", "--port", llm.port], capture_output=True,
                                  text=True, env={**os.environ, "http_proxy": "http://127.0.0.1:9",
                                                  "HTTP_PROXY": "http://127.0.0.1:9", "PYTHONPATH": ""})
        assert done.returncode == 0, done.stderr
        assert len(calls(folder)) == 20 and "20 of 20 calls made" in done.stdout


class TestFirstSession:
    def test_all_is_well(self, folder, capsys):
        with StandIn() as llm:
            asking.main(["check", "--port", llm.port])
        out = capsys.readouterr().out
        assert out.count("21 of 21 answers are valid") == 2
        assert out.count("the same question ten times: the same answer every time") == 2
        assert "the limit on the thinking works" in out and out.strip().endswith("Ready for the trial.")
        stored = calls(folder, "llm_first_session.jsonl")
        assert len(stored) == len(llm.asked) == 43 and {r["problem"] for r in stored} == set(range(3_900, 3_912))
        for thinking in (False, True):
            mine = [r["problem"] for r in stored if r["thinking"] is thinking and r["settings"] ==
                    asking.settings(thinking)]
            assert mine.count(3_900) == 10 and mine[-5:] == [3_900] * 5  # five among others, then five alone
        assert stored[-1]["settings"]["extra_body"]["thinking_token_budget"] == 256
        assert not (folder / "llm_calls_train.jsonl").exists()

    def test_answers_that_do_not_repeat_are_reported_and_do_not_stop_the_work(self, folder, capsys):
        numbers = itertools.count()
        with StandIn(lambda body: keeps_to_the_list({**body, "seed": next(numbers)})) as llm:
            asking.main(["check", "--port", llm.port])
        out = capsys.readouterr().out
        assert "10 different answers" in out and out.strip().endswith("Ready for the trial.")

    @pytest.mark.parametrize("play, words", [
        (lambda body: {"content": "CMA-ES", "tokens": 5}, "0 of 21 answers are valid"),
        (lambda body: {**keeps_to_the_list(body), "finish_reason": "length" if body["max_tokens"] == 768 else "stop"},
         "the limit on the thinking does not work")])
    def test_what_must_be_solved_first(self, folder, capsys, play, words):
        with StandIn(play) as llm, pytest.raises(SystemExit, match="Not ready for the trial"):
            asking.main(["check", "--port", llm.port])
        assert words in capsys.readouterr().out

    def test_an_error_stops_it_at_once(self, folder):
        with StandIn(lambda body: 400) as llm, pytest.raises(SystemExit, match="the engine broke"):
            asking.main(["check", "--port", llm.port])
        assert len(llm.asked) <= 16


class TestTheServer:
    """Without --port a command starts vLLM itself and stops it at the end, so that all of it is one job."""

    def test_a_command_starts_the_llm_asks_and_stops_it(self, folder, vllm, capsys):
        started = vllm(LOADS_AND_ANSWERS)
        asking.main(["trial"])
        (command, process), = started
        assert len(calls(folder)) == 20 and "20 of 20 calls made" in capsys.readouterr().out
        assert process.poll() is not None and asking.version(command[command.index("--port") + 1]) is None
        assert "loading the model on MIG-given" in (folder / "llm_server.log").read_text(encoding="utf-8")
        said = {r["server"]["command"] for r in calls(folder)}
        assert said == {"VLLM_BATCH_INVARIANT=1 " + shlex.join(["vllm", *command[1:]])}

    def test_the_llm_is_stopped_after_an_error_too(self, folder, vllm):
        started = vllm(LOADS_AND_ANSWERS)
        with pytest.raises(SystemExit, match="the engine broke"):
            asking.main(["check", "--breaks"])
        assert started[0][1].poll() is not None

    def test_an_llm_that_does_not_start_says_why(self, folder, vllm):
        started = vllm(GIVES_UP)
        with pytest.raises(SystemExit) as stop:
            asking.main(["trial"])
        assert "code 3" in str(stop.value) and "3.1/39.5 GiB" in str(stop.value)
        assert "loading the model" not in str(stop.value)
        assert len(started) == 1 and not (folder / "llm_calls_train.jsonl").exists()

    def test_the_servers_settings(self, folder, vllm, monkeypatch, capsys):
        started = vllm(GIVES_UP)
        with pytest.raises(SystemExit):
            asking.main(["check", "--gpu-memory-utilization", "0.9"])
        command = started[0][0]
        assert command[1:3] == ["serve", "Qwen/Qwen3.8-27B-FP8"]
        assert os.path.dirname(command[0]) == os.path.dirname(sys.executable)  # the environment's own vLLM
        after = lambda option: command[command.index(option) + 1]  # noqa: E731
        assert after("--revision") == after("--tokenizer-revision") == "c3a462cc3d38cf351f3b26cbd763469eeb74ef81"
        assert after("--served-model-name") == asking.SERVED_AS and after("--host") == "127.0.0.1"
        assert after("--max-num-seqs") == "8" and int(after("--max-model-len")) >= 4_500 + 8_192 + 512
        assert after("--gpu-memory-utilization") == "0.95"  # the job takes a part that nobody uses
        assert after("--reasoning-parser") == "qwen3"
        assert json.loads(after("--reasoning-config"))["reasoning_end_str"].endswith("</think>")
        assert command[-2:] == ["--gpu-memory-utilization", "0.9"]  # an added option comes last, so it wins
        assert os.environ["VLLM_BATCH_INVARIANT"] == "1" and os.environ["VLLM_NO_USAGE_STATS"] == "1"
        monkeypatch.setenv("VLLM_BATCH_INVARIANT", "0")  # should vLLM not start with this model in that mode
        with pytest.raises(SystemExit):
            asking.main(["check"])
        assert os.environ["VLLM_BATCH_INVARIANT"] == "0"
        assert "VLLM_BATCH_INVARIANT=0 vllm serve Qwen/Qwen3.8-27B-FP8" in capsys.readouterr().out

    def test_the_llm_does_not_start_for_nothing(self, folder, vllm, monkeypatch):
        """Neither when another command still runs, which would take a second part of the card, nor when every
        question has its answer."""
        started = vllm(GIVES_UP)

        class Taken:
            LOCK_EX, LOCK_NB = 2, 4

            def flock(self, *_):
                raise BlockingIOError
        with monkeypatch.context() as patch:
            patch.setattr(asking, "fcntl", Taken())
            for command in (["check"], ["trial"]):
                with pytest.raises(SystemExit, match="still running"):
                    asking.main(command)
        with StandIn() as llm:
            asking.main(["trial", "--port", llm.port])
        asking.main(["trial"])
        assert not started

    @pytest.mark.parametrize("mine, said", [
        ("MIG-bbbb", "NVIDIA H100 NVL, 580.126.09, MIG 3g.47gb"),
        ("MIG-cccc", "NVIDIA H100 PCIe, 580.126.09, MIG 3g.40gb"),
        ("GPU-3333", "NVIDIA H100 NVL, 580.126.09, NVIDIA H100 PCIe, 580.126.09"),
        (None, "NVIDIA H100 NVL, 580.126.09, NVIDIA H100 PCIe, 580.126.09")])
    def test_the_card_and_our_part_of_it(self, monkeypatch, mine, said):
        def smi(command, **_):
            answer = TestAFreePart.LISTED + "\n" if command == ["nvidia-smi", "-L"] else (
                "NVIDIA H100 NVL, 580.126.09\n" * 3 + "NVIDIA H100 PCIe, 580.126.09\n")
            return subprocess.CompletedProcess(command, 0, answer, "")
        monkeypatch.setattr(subprocess, "run", smi)
        monkeypatch.delenv("CUDA_VISIBLE_DEVICES", raising=False)
        if mine:
            monkeypatch.setenv("CUDA_VISIBLE_DEVICES", mine)
        assert asking.card() == said

    @pytest.mark.parametrize("name", ["phase8_job.pbs", "phase8_setup.sh", "phase8_tries.sh"])
    def test_the_shell_scripts_have_linux_line_endings(self, name):
        """With Windows' own, the scheduler would look for a queue called "workq\\r"."""
        script = shell_script(name).encode()
        assert script.startswith(b"#!/bin/bash\n") and b"\r" not in script

    def test_the_setup_installs_what_the_questions_are_asked_with(self):
        setup = shell_script("phase8_setup.sh")
        assert f"vllm=={asking.VLLM} " in setup
        assert f"hf download {asking.MODEL} --revision {asking.REVISION}\n" in setup


def shell_script(name):
    with open(os.path.join(os.path.dirname(asking.__file__), name), encoding="utf-8", newline="") as fh:
        return fh.read()


class TestAFreePart:
    """The H100s are divided into parts, and the scheduler does not say which of them a job may use."""

    LISTED = """\
GPU 0: NVIDIA H100 NVL (UUID: GPU-1111)
  MIG 3g.47gb     Device  0: (UUID: MIG-aaaa)
  MIG 3g.47gb     Device  1: (UUID: MIG-bbbb)
GPU 1: NVIDIA H100 NVL (UUID: GPU-2222)
  MIG 1g.24gb     Device  0: (UUID: MIG-small)
GPU 2: NVIDIA H100 NVL (UUID: GPU-3333)
GPU 3: NVIDIA H100 PCIe (UUID: GPU-4444)
  MIG 3g.40gb     Device  0: (UUID: MIG-cccc)
"""
    TABLE = """\
Tue Dec 29 18:20:10 2026
| NVIDIA-SMI 580.126.09             Driver Version: 580.126.09     CUDA Version: 13.0     |
|=========================================+========================+======================|
|   2  NVIDIA H100 NVL                On  |   00000000:C1:00.0 Off |                    0 |
| N/A   63C    P0            353W /  400W |      11MiB /  95830MiB |      0%      Default |
|                                         |                        |             Disabled |
+-----------------------------------------+------------------------+----------------------+
| MIG devices:                                                                            |
| GPU  GI  CI  MIG |              Shared Memory-Usage |        Vol|        Shared         |
|      ID  ID  Dev |                Shared BAR1-Usage | SM     Unc| CE ENC  DEC  OFA  JPG |
|==================+==================================+===========+=======================|
|  0    1   0   0  |{:>16}MiB / 47488MiB    | 60      0 |  3   0    3    0    3 |
|                  |               0MiB / 17620MiB    |           |                       |
+------------------+----------------------------------+-----------+-----------------------+
|  0    2   0   1  |{:>16}MiB / 47488MiB    | 60      0 |  3   0    3    0    3 |
|                  |               0MiB / 17620MiB    |           |                       |
+------------------+----------------------------------+-----------+-----------------------+
|  1    3   0   0  |              17MiB / 22144MiB    | 26      0 |  1   0    1    0    1 |
|                  |               0MiB /  8810MiB    |           |                       |
+------------------+----------------------------------+-----------+-----------------------+
|  3    1   0   0  |{:>16}MiB / 40448MiB    | 46      0 |  3   0    3    0    3 |
|                  |               0MiB / 24740MiB    |           |                       |
+------------------+----------------------------------+-----------+-----------------------+
| Processes:                                                                              |
|    0    1    0          1866728      C   ...envs/other/bin/python              16520MiB |
"""

    @pytest.fixture()
    def computer(self, monkeypatch):
        """Plays nvidia-smi and the clock. Returns the function that sets what is in use, in MiB, on the three big
        parts at each minute, and gives the clock."""
        class Clock:
            now, strftime = 0, staticmethod(time.strftime)

            def time(self):
                return self.now

            def sleep(self, seconds):
                self.now += seconds

        def play(in_use):
            clock = Clock()
            monkeypatch.setattr(asking, "time", clock)
            monkeypatch.setattr(asking, "smi", lambda *what: self.LISTED if what == ("-L",) else
                                self.TABLE.format(*in_use(clock.now / 60)))
            return clock
        return play

    def test_the_first_big_part_that_nobody_uses(self, computer):
        clock = computer(lambda minute: (17576, 37, 37))
        assert asking.free_part() == "MIG-bbbb" and clock.now == 5 * 60

    def test_a_part_that_is_empty_for_a_moment_belongs_to_somebody(self, computer):
        """A job that runs one program after another leaves its part empty in between."""
        clock = computer(lambda minute: (17576, 37 if minute % 6 < 4 else 9488, 18708 if minute < 10 else 37))
        assert asking.free_part() == "MIG-cccc" and clock.now == 15 * 60

    def test_it_gives_up_after_ten_minutes(self, computer):
        """While it looks, the job holds cores that others wait for. phase8_tries.sh submits it again."""
        clock = computer(lambda minute: (17576, 496, 39402))
        with pytest.raises(SystemExit, match="free within 10 minutes.*Submit the same job again later"):
            asking.free_part()
        assert clock.now == 10 * 60

    def test_a_part_that_empties_at_the_end_is_awaited(self, computer):
        clock = computer(lambda minute: (37 if minute >= 8 else 17576, 496, 39402))
        assert asking.free_part() == "MIG-aaaa" and clock.now == 13 * 60

    def test_it_stops_at_once_where_no_part_is_big_enough(self, computer, monkeypatch):
        clock = computer(lambda minute: (17576, 496, 39402))
        monkeypatch.setattr(asking, "smi", lambda *what: "")
        with pytest.raises(SystemExit, match="lists no part"):
            asking.free_part()
        assert clock.now == 0

    def test_the_llm_runs_on_the_part_that_was_found(self, folder, vllm, monkeypatch):
        """As in a job that was given no part: its script then sets an empty CUDA_VISIBLE_DEVICES."""
        vllm(LOADS_AND_ANSWERS)
        monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "")
        monkeypatch.setattr(asking, "free_part", lambda: "MIG-found")
        asking.main(["trial"])
        assert "loading the model on MIG-found" in (folder / "llm_server.log").read_text(encoding="utf-8")


# ---------------------------------------------------------------- the questions' file and the report

@pytest.fixture(scope="module")
def study():
    """The training problems, their scores, features and questions, as the scripts load them."""
    problems, scores, X, kept = phase7_cv.load()
    return problems, scores, X, kept, p8.questions(problems, X, kept)


def replicates():
    path = os.path.join(phase5_runs.P4_DIR, "problems_train.csv")
    return {int(r["index"]): int(r["replicate"]) for r in phase5_runs.read_rows(path)}


def features_block(prompt):
    return prompt[prompt.index("Features:"):prompt.index("Algorithms, each")]


class TestQuestionsFile:
    def test_every_training_problem_five_times_in_the_plans_parts(self, study):
        problems, *_, questions = study
        asked = {(q["problem"], q["repeat"]): q for q in questions}
        assert len(asked) == len(questions) == 12 + 1_440 * 5
        assert all(q["seed"] == llm_seed(*of) and q["prompt_version"] == PROMPT_VERSION for of, q in asked.items())
        replicate = replicates()
        part = lambda r: "trial" if r < 2 else "720" if r < 10 else "1440"  # noqa: E731
        assert {(int(p["index"]), j): part(replicate[int(p["index"])]) for p in problems for j in range(5)} == {
            of: q["part"] for of, q in asked.items() if q["part"] != "check"}

    def test_a_run_broken_off_holds_whole_sets_of_problems(self, study):
        """The first problem of every family and dimension comes first, then the second, and so on."""
        replicate = replicates()
        order = [replicate[q["problem"]] for q in study[-1] if q["part"] != "check"]
        assert order == sorted(order) and order.count(7) == 72 * 5

    def test_a_question_holds_the_problems_own_features(self, study):
        problems, _, X, kept, questions = study
        k = 700
        mine = [q["prompt"] for q in questions if q["problem"] == int(problems[k]["index"])]
        assert mine == [question(10, dict(zip(kept, X[k])), llm_seed(772, j)) for j in range(5)]
        assert len(set(mine)) == 5 and len(set(map(features_block, mine))) == 1  # only the list's order changes

    def test_a_missing_feature_is_what_the_meta_learner_saw(self, study):
        """Problem 163 lacks six features; its fold's models saw the median of the other folds' d = 5 problems."""
        problems, scores, X, kept, questions = study
        k = next(k for k, p in enumerate(problems) if p["index"] == "163")
        fold = [p["fold"] for p in problems]
        job = next(j for j in phase7_cv.jobs(problems, X, scores[:1]) if j["fold"] == fold[k])
        seen = job["X_new"][fold[:k].count(fold[k])]
        assert np.isnan(X[k]).sum() == 6 and not np.isnan(seen).any()
        prompt = next(q["prompt"] for q in questions if q["problem"] == 163)
        assert features_block(prompt) == features_block(question(5, dict(zip(kept, seen)), 1))
        assert not any("nan" in features_block(q["prompt"]) for q in questions)

    def test_the_first_sessions_questions_are_no_study_problem(self, study):
        made_up = [q for q in study[-1] if q["part"] == "check"]
        assert [q["problem"] for q in made_up] == list(range(3_900, 3_912))
        real = {features_block(q["prompt"]) for q in study[-1] if q["part"] != "check"}
        assert len({features_block(q["prompt"]) for q in made_up} - real) == 12
        assert {re.search(r"has (\d+) continuous", q["prompt"])[1] for q in made_up} == {"5", "10", "20"}

    def test_the_files(self, study, tmp_path, capsys):
        p8.prompts(str(tmp_path))
        with open(tmp_path / "questions.jsonl", encoding="utf-8") as fh:
            head, *questions = map(json.loads, fh)
        assert questions == study[-1]
        assert head == {"prompt_version": PROMPT_VERSION, "candidates": NAMES, "questions": len(questions)}
        example = (tmp_path / "prompt.txt").read_text(encoding="utf-8")
        assert next(q["prompt"] for q in questions if q["part"] == "trial") in example
        assert sorted(f.name for f in tmp_path.iterdir()) == ["prompt.txt", "questions.jsonl"]


def call(question, thinking, first, second="DE-p50", third="SHADE-p20", **changes):
    """The stored record of a call that was answered with these names."""
    content = json.dumps({"first": first, "second": second, "third": third})
    response = {"model": asking.SERVED_AS, "choices": [{"finish_reason": "stop", "message": {"content": content}}],
                "usage": {"prompt_tokens": 4_000, "completion_tokens": 3_000 if thinking else 60}}
    return {**question, "thinking": thinking, "settings": asking.settings(thinking), "response": response,
            "server": {"vllm": asking.VLLM, "card": "made up"}, "time": "2026-12-30 10:00:00", "seconds": 40.0,
            **changes}


def failed(question, thinking):
    record = call(question, thinking, "CMAES", error="InternalServerError: the engine broke")
    del record["response"]
    return record


class TestReadingTheCalls:
    def read(self, study, tmp_path, records):
        write_lines(tmp_path / "calls.jsonl", records)
        return p8.read_calls(str(tmp_path / "calls.jsonl"), study[-1])

    def test_what_is_kept_of_a_call(self, study, tmp_path):
        q = study[-1][12]
        row, = self.read(study, tmp_path, [call(q, True, "CMAES", "CMAES")]).values()
        assert row["names"] == ["CMAES", "SHADE-p20"] and row["finish"] == "stop"
        assert (row["prompt_tokens"], row["completion_tokens"], row["seconds"]) == (4_000, 3_000, 40.0)

    def test_the_first_answer_counts_and_a_failed_call_only_if_there_is_none(self, study, tmp_path):
        a, b, c = study[-1][12:15]
        rows = self.read(study, tmp_path, [failed(a, False), call(b, False, "CMAES"), call(a, False, "PSO-p20"),
                                           failed(b, False), call(b, False, "GA-p20"), failed(c, False)])
        names = {of: row["names"] for of, row in rows.items()}
        assert names == {(False, a["problem"], a["repeat"]): ["PSO-p20", "DE-p50", "SHADE-p20"],
                         (False, b["problem"], b["repeat"]): ["CMAES", "DE-p50", "SHADE-p20"],
                         (False, c["problem"], c["repeat"]): []}
        assert [row["finish"] for row in rows.values()].count("failed") == 1

    @pytest.mark.parametrize("changes", [
        {"prompt": "Which one?"}, {"seed": 1}, {"settings": asking.settings(False, 100) | {"temperature": 0.0}},
        {"server": {"vllm": "0.37.0", "card": ""}}, {"problem": 5_000},
        {"response": {"model": "gpt-oss-20b", "choices": [{"finish_reason": "stop", "message": {"content": ""}}]}}])
    def test_it_stops_at_a_call_that_is_not_the_studys(self, study, tmp_path, changes):
        with pytest.raises(SystemExit, match="line 2"):
            self.read(study, tmp_path, [call(study[-1][12], False, "CMAES"),
                                        call(study[-1][13], False, "CMAES", **changes)])

    def test_it_stops_at_a_file_copied_while_it_was_written(self, study, tmp_path):
        path = tmp_path / "calls.jsonl"
        write_lines(path, [call(q, False, "CMAES") for q in study[-1][12:14]])
        path.write_text(path.read_text(encoding="utf-8")[:-300], encoding="utf-8")
        with pytest.raises(SystemExit, match="not whole"):
            p8.read_calls(str(path), study[-1])

    def test_the_calls_of_an_earlier_wording_are_left_out(self, study, tmp_path):
        q = study[-1][12]
        old = call(q, False, "PSO-p20", prompt="An earlier wording", prompt_version=0)
        rows = self.read(study, tmp_path, [old, call(q, False, "CMAES")])
        assert [row["names"][0] for row in rows.values()] == ["CMAES"]


class TestScoringTheLLM:
    def rows(self, answers):
        """{problem: the names read from each of its five calls} as ``read_calls`` returns them, without thinking."""
        return {(False, p, j): {"names": names, "finish": "stop", "prompt_tokens": 4_000, "completion_tokens": 60,
                                "seconds": 7.2} for p, five in answers.items() for j, names in enumerate(five)}

    def test_a_pick_gets_the_candidates_score_and_an_invalid_problem_random_choice(self):
        scores = np.tile(np.arange(92.0)[:, None], (1, 3))  # candidate c scores c on each of three problems
        rows = self.rows({72: [["CMAES"]] * 5, 73: [[]] * 5, 74: [[], ["DE-p20"], ["GA-p20"], ["GA-p20"], []]})
        picks, score, rank = p8.play(rows, False, [72, 73, 74], scores)
        assert picks == ["CMAES", None, "GA-p20"]
        assert list(score) == [NAMES.index("CMAES"), 45.5, NAMES.index("GA-p20")]
        assert list(rank) == [NAMES.index("CMAES") / 91, 0.5, NAMES.index("GA-p20") / 91]

    def test_a_problem_that_was_not_asked_has_no_score(self):
        picks, score, rank = p8.play(self.rows({72: [["CMAES"]] * 5}), False, [72, 73], np.zeros((92, 2)))
        assert picks == ["CMAES", None] and np.isnan(score[1]) and np.isnan(rank[1])

    def test_its_habits_by_hand(self):
        a, b, c = "CMAES", "DE-p20", "GA-p20"
        rows = self.rows({72: [[a, b, c]] * 5, 73: [[b, a, c], [b, a, c], [a, b, c], [a, b], [b, c, a]],
                          74: [[c, a, b], [c, a, b], [c, a, b], [c, a, b], []]})
        rows[False, 74, 4]["finish"] = "length"
        scores = np.zeros((92, 3))
        scores[NAMES.index(a)], scores[NAMES.index(b), 1], scores[NAMES.index(c), 2] = -5.0, -5.5, -4.9
        habits = p8.habits(rows, False, [72, 73, 74], scores, sbs=[NAMES.index(a)] * 3)
        assert habits["picks"] == {a: 1, b: 1, c: 1} and habits["sbs_picked"] == pytest.approx(1 / 3)
        other = habits["other_picks"]
        assert (other["problems"], other["better"], other["worse"]) == (2, 0.5, 0.0)  # 0.5 better; 0.1 worse
        assert (other["mean_score"], other["sbs_mean_score"]) == (pytest.approx(-5.2), -5.0)
        assert habits["all_five_agree"] == pytest.approx(1 / 3)  # problem 72; 74 has only four valid calls
        assert habits["votes_for_the_pick"] == pytest.approx((5 + 3 + 4) / 3)
        assert habits["calls"] == 15 and habits["invalid_calls"] == 1 and habits["cut_off"] == 1
        assert habits["failed"] == 0 and habits["invalid_problems"] == 0 and habits["names_left_out"] == 1
        pairs = [1.0] * 10 + [1.0] * 6 + [2 / 3] * 4 + [1.0] * 6  # shared names of each pair of valid calls, of 3
        assert habits["shared_top_3"] == pytest.approx(np.mean([np.mean(pairs[:10]), np.mean(pairs[10:20]),
                                                                np.mean(pairs[20:])]))
        assert habits["hours"] == pytest.approx(15 * 7.2 / 8 / 3600) and habits["tokens"] == 60


class TestTheTrialsRule:
    """Rule 15: the lower mean score wins; less than 0.1 apart, the version without thinking."""

    @pytest.mark.parametrize("off, on, thinking", [(-5.0, -5.2, True), (-5.0, -5.09, False), (-5.0, -4.0, False),
                                                   (-5.0, -5.1, True), (-5.0, -5.0, False)])
    def test_the_choice(self, off, on, thinking):
        assert p8.choose(off, on) is thinking

    def test_the_size_of_the_full_run(self):
        """Nine times the trial's calls; over 48 hours, the first 720 problems only, four times the trial's."""
        assert p8.full_run(5.0) == (1_440, 45.0)
        assert p8.full_run(48 / 9) == (1_440, 48.0)
        assert p8.full_run(6.0) == (720, 24.0)


class TestTheReport:
    def answers(self, study, parts, thinking, first):
        """Made-up calls to every question of *parts*; *first* names a problem's first choices."""
        return [call(q, thinking, first(q)) for q in study[-1] if q["part"] in parts]

    def report(self, folder, capsys):
        p8.report(str(folder))
        with open(folder / "llm_results.json", encoding="utf-8") as fh:
            return json.load(fh), (folder / "llm_report.txt").read_text(encoding="utf-8"), capsys.readouterr().out

    def test_the_trial_and_then_the_full_run(self, study, tmp_path, capsys):
        problems, scores, *_ = study
        replicate = replicates()
        best = {int(p["index"]): NAMES[scores[:, k].argmin()] for k, p in enumerate(problems)}
        with pytest.raises(SystemExit, match="llm_calls_train.jsonl"):
            p8.report(str(tmp_path))

        # the trial: without thinking always the SBS, with it the best candidate on every problem but the first
        smart = lambda q: "PSO-p20" if q["problem"] == 72 else best[q["problem"]]  # noqa: E731
        trial = (self.answers(study, ["trial"], False, lambda q: "CMAES")
                 + self.answers(study, ["trial"], True, smart))
        write_lines(tmp_path / "llm_calls_train.jsonl", trial[:-1])
        with pytest.raises(SystemExit, match="1 of the trial's 1,440 calls"):
            p8.report(str(tmp_path))
        write_lines(tmp_path / "llm_calls_train.jsonl", trial)
        result, text, out = self.report(tmp_path, capsys)
        first_two = [replicate[int(p["index"])] < 2 for p in problems]
        versions = result["trial"]["methods"]
        assert versions["LLM without thinking"] == versions["SBS at B - S"]
        assert versions["LLM without thinking"]["mean_score"] == pytest.approx(
            scores[NAMES.index("CMAES"), first_two].mean(), abs=1e-6)
        assert versions["LLM with thinking"]["mean_score"] == pytest.approx(
            (scores.min(axis=0)[first_two].sum() + scores[NAMES.index("PSO-p20"), 0] - scores[:, 0].min()) / 144,
            abs=1e-6)
        assert versions["random choice"]["mean_score"] == pytest.approx(scores[:, first_two].mean(), abs=1e-6)
        assert result["choice"]["thinking"] is True and result["choice"]["problems"] == 1_440
        assert "qsub -v ASK=full,THINKING=on phase8_job.pbs" in text and "PROBLEMS" not in text
        assert result["full"] is None and "with thinking" in out

        # half of the full run is not reported yet; the first 720 problems are
        half = self.answers(study, ["720"], True, smart)
        write_lines(tmp_path / "llm_calls_train.jsonl", trial + half[:-3])
        result, text, _ = self.report(tmp_path, capsys)
        assert result["full"] is None and "2,877 of the full run's 6,480 calls" in text
        write_lines(tmp_path / "llm_calls_train.jsonl", trial + half)
        result, text, _ = self.report(tmp_path, capsys)
        full = result["full"]
        ten = [replicate[int(p["index"])] < 10 for p in problems]
        assert full["problems"] == 720 and full["methods"]["LLM"]["all"]["problems"] == 720
        assert full["methods"]["LLM"]["F1 Sphere"]["problems"] == 30
        assert full["methods"]["LLM"]["d = 20"]["mean_score"] == pytest.approx(
            scores.min(axis=0)[ten & np.array([p["dimension"] == "20" for p in problems])].mean(), abs=1e-6)
        assert full["without_the_trial"]["LLM"]["problems"] == 576
        assert full["without_the_trial"]["LLM"]["gap_closed"] == full["without_the_trial"]["VBS"]["gap_closed"] == 1.0

        # one row per call for git, and the picks for Phase 9
        with open(tmp_path / "llm_answers_train.csv", encoding="utf-8", newline="") as fh:
            rows = list(csv.DictReader(fh))
        assert len(rows) == 1_440 + 576 * 5
        assert rows[0]["first"] == "CMAES" and rows[0]["thinking"] == "off" and rows[0]["valid"] == "yes"
        picked = {p["index"]: p["pick"] for p in result["problems"]}
        assert len(picked) == 720 and picked["72"] == "PSO-p20" and picked["73"] == best[73]

    def test_a_slow_card_leaves_the_smaller_full_run(self, study, tmp_path, capsys):
        write_lines(tmp_path / "llm_calls_train.jsonl", [
            call(q, thinking, "CMAES", seconds=300.0) for thinking in (False, True) for q in study[-1]
            if q["part"] == "trial"])
        result, text, _ = self.report(tmp_path, capsys)
        assert result["choice"]["problems"] == 720 and result["choice"]["hours"] == pytest.approx(30.0)
        assert "qsub -v ASK=full,THINKING=off,PROBLEMS=720 phase8_job.pbs" in text

    def test_the_references_are_those_of_phases_6_and_7(self, study, tmp_path, capsys):
        """On all 1,440 problems, the SBS, VBS, random choice and the meta-learner come out as there."""
        everything = ["trial", "720", "1440"]
        write_lines(tmp_path / "llm_calls_train.jsonl", self.answers(study, ["trial"], True, lambda q: "SHADE-p50")
                    + self.answers(study, everything, False, lambda q: "CMAES"))
        result, text, _ = self.report(tmp_path, capsys)
        with open(os.path.join(phase7_cv.OUT_DIR, "cv_results.json"), encoding="utf-8") as fh:
            phase7 = json.load(fh)["methods"]
        methods = result["full"]["methods"]
        assert result["choice"]["thinking"] is False and result["full"]["problems"] == 1_440
        for name in ("SBS at B", "SBS at B - S", "random choice", "VBS"):
            assert methods[name] == phase7[name]
        assert methods["meta-learner"] == phase7["gp, SBS unless"]
        assert methods["LLM"] == phase7["SBS at B - S"]
        assert result["full"]["habits"]["sbs_picked"] == 1.0

    def test_calls_without_an_answer_are_pointed_out(self, study, tmp_path, capsys):
        trial = [q for q in study[-1] if q["part"] == "trial"]
        records = [call(q, thinking, "CMAES") for thinking in (False, True) for q in trial]
        write_lines(tmp_path / "llm_calls_train.jsonl", records)
        assert "got no answer" not in self.report(tmp_path, capsys)[1]
        records[3], records[-1] = failed(trial[3], False), failed(trial[-1], True)
        write_lines(tmp_path / "llm_calls_train.jsonl", records)
        result, text, _ = self.report(tmp_path, capsys)
        assert "2 of these calls got no answer" in text and "qsub -v ASK=trial phase8_job.pbs" in text
        assert [h["failed"] for h in result["trial"]["habits"].values()] == [1, 1]

        rest = [q for q in study[-1] if q["part"] in ("720", "1440")]
        write_lines(tmp_path / "llm_calls_train.jsonl", [call(q, thinking, "CMAES") for thinking in (False, True)
                                                         for q in trial]
                    + [call(q, False, "CMAES") for q in rest[1:]] + [failed(rest[0], False)])
        result, text, _ = self.report(tmp_path, capsys)
        assert "1 of these calls got no answer" in text and "qsub -v ASK=full,THINKING=off phase8_job.pbs" in text
        assert result["full"]["habits"]["failed"] == 1

    def test_too_many_invalid_calls_send_the_wording_back(self, study, tmp_path, capsys):
        bad = lambda q: "Adam" if q["repeat"] == 0 and q["problem"] % 2 else "CMAES"  # noqa: E731  one call in ten
        write_lines(tmp_path / "llm_calls_train.jsonl",
                    self.answers(study, ["trial"], False, bad) + self.answers(study, ["trial"], True, bad))
        result, text, _ = self.report(tmp_path, capsys)
        assert result["choice"]["invalid_calls"] == pytest.approx(0.1)
        assert "the wording has to be corrected" in text and "ASK=" not in text
