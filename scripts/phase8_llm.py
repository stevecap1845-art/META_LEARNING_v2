"""Phase 8: the LLM on the training problems (rules.md, rules 4, 7, 10, 11, 12,
14 and 15; the Phase 8 plan, decided 2026-12-29). From the repository root:

    .venv\\Scripts\\python.exe scripts\\phase8_llm.py prompts
    .venv\\Scripts\\python.exe scripts\\phase8_llm.py report

prompts: every question of Phase 8, for scripts/phase8_ask.py on the computer
with the H100. Writes results/phase8/questions.jsonl: 12 questions with
made-up feature values for the first session, and each training problem's
question five times, every time with its own order of the candidates. Also
writes prompt.txt, one of the questions to read.
report: scores the LLM's picks as rule 11 says, from the calls stored in
results/phase8/llm_calls_train.jsonl. After the trial it applies rule 15's
choice between thinking and not thinking and gives the next command; after the
full run it compares the LLM with the SBS and the VBS (Phase 6) and with the
meta-learner (Phase 7). It makes every question again and stops if a stored
call asked anything else. Writes llm_answers_train.csv, one row per call,
llm_results.json and llm_report.txt.

Nothing here calls an LLM or reads a test file.
"""

import argparse
import csv
import json
import os
import sys
from collections import Counter
from itertools import combinations

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import phase5_runs as p5  # noqa: E402
import phase6_baselines as p6  # noqa: E402
import phase7_cv as p7  # noqa: E402
import phase8_ask as asking  # noqa: E402
from aad.candidates import CANDIDATES  # noqa: E402
from aad.llm_selector import PROMPT_VERSION, REPEATS, pick, question  # noqa: E402
from aad.scoring import random_choice_score, scaled_rank  # noqa: E402
from aad.seeds import llm_seed  # noqa: E402
from aad.selector import fill_missing  # noqa: E402

OUT_DIR = os.path.join(ROOT, "results", "phase8")
NAMES = [c.id for c in CANDIDATES]
MADE_UP = range(3_900, 3_912)  # the problem indices of the first session's questions; no study problem has them
JOB = "qsub -v ASK={} phase8_job.pbs"  # runs a command of phase8_ask.py on the H100's computer

# Rule 15
CLOSE = 0.1           # mean scores less than this apart: without thinking
MOST_INVALID = 0.05   # a larger share of invalid calls sends the wording back
MOST_HOURS = 48       # of the card, for the full run
VERSION = {False: "without thinking", True: "with thinking"}


# ---------------------------------------------------------------- the questions

def questions(problems, X, kept):
    """Every question of Phase 8 on the training problems, in the order it is
    asked: the first session's, the trial's, those up to 10 problems of each
    family and dimension, and the rest. The features are what the meta-learner
    saw when the problem's fold was held out: a missing one is filled from the
    other folds (rule 10)."""
    dimension, fold, index = (np.array([int(p[name]) for p in problems]) for name in ("dimension", "fold", "index"))
    seen = np.empty_like(X)
    for f in set(fold.tolist()):
        seen[fold == f] = fill_missing(X, dimension, fold != f)[fold == f]
    replicate = {int(r["index"]): int(r["replicate"])
                 for r in p5.read_rows(os.path.join(p5.P4_DIR, "problems_train.csv"))}

    def ask(part, d, values, p, j):
        seed = llm_seed(p, j)
        return {"part": part, "prompt_version": PROMPT_VERSION, "problem": p, "repeat": j, "seed": seed,
                "prompt": question(d, dict(zip(kept, values)), seed)}

    out, rng = [], np.random.default_rng(llm_seed(MADE_UP[0], 9))
    for k, p in enumerate(MADE_UP):  # each value comes from another problem, so together they belong to none
        d = (5, 10, 20)[k % 3]
        alike = seen[dimension == d]
        out.append(ask("check", d, alike[rng.integers(len(alike), size=len(kept)), np.arange(len(kept))], p, 0))
    for k in sorted(range(len(problems)), key=lambda k: replicate[int(index[k])]):
        r = replicate[int(index[k])]
        part = "trial" if r < 2 else "720" if r < 10 else "1440"
        out += [ask(part, int(dimension[k]), seen[k], int(index[k]), j) for j in range(REPEATS)]
    return out


def prompts(out_dir=OUT_DIR):
    """The prompts command; see the module's description."""
    problems, _, X, kept = p7.load()
    every = questions(problems, X, kept)
    path = os.path.join(out_dir, asking.QUESTIONS)
    with open(path + ".part", "w", encoding="utf-8", newline="\n") as fh:
        for line in ({"prompt_version": PROMPT_VERSION, "candidates": NAMES, "questions": len(every)}, *every):
            fh.write(json.dumps(line) + "\n")
    os.replace(path + ".part", path)  # only a whole file ever gets the name
    example = next(q for q in every if q["part"] == "trial")
    with open(os.path.join(out_dir, "prompt.txt"), "w", encoding="utf-8") as fh:
        fh.write(f"The question to the LLM, version {PROMPT_VERSION} of its wording, here about training problem "
                 f"{example['problem']}. It is asked five times\nabout each problem, each time with the algorithms in "
                 f"another order; this is the first.\n{'-' * 100}\n{example['prompt']}\n")
    print(f"written: {asking.QUESTIONS} ({len(every):,} questions), prompt.txt")


# ---------------------------------------------------------------- the calls

def read_calls(path, every):
    """The calls in the file *path* as {(thinking, problem, repeat): row}: the
    first answer to a question or, if it has none, its failed call. *every*
    holds the study's questions. Stops at a call that is not one of them, word
    for word, or was not made as rule 15 says. Calls with an earlier wording
    are left out."""
    of = {(q["problem"], q["repeat"]): q for q in every}
    rows = {}
    with open(path, encoding="utf-8") as fh:
        for n, line in enumerate(fh, 1):
            if not line.endswith("\n"):
                raise SystemExit(f"{path} is not whole, its last line is cut off: copy it again when no command writes "
                                 "to it")
            record = json.loads(line)
            if record["prompt_version"] != PROMPT_VERSION:
                continue
            asked, failed = of.get((record["problem"], record["repeat"])), "error" in record
            if (asked is None or any(record[name] != value for name, value in asked.items())
                    or record["settings"] != asking.settings(record["thinking"])
                    or record["server"]["vllm"] != asking.VLLM
                    or not failed and record["response"]["model"] != asking.SERVED_AS):
                raise SystemExit(f"{path}, line {n}: this call's question, settings or model are not the study's")
            key = record["thinking"], record["problem"], record["repeat"]
            if key in rows and rows[key]["finish"] != "failed":
                continue
            usage = {} if failed else record["response"]["usage"]
            rows[key] = {"names": asking.read_answer(record, NAMES),
                         "finish": "failed" if failed else record["response"]["choices"][0]["finish_reason"],
                         "prompt_tokens": usage.get("prompt_tokens"),
                         "completion_tokens": usage.get("completion_tokens"),
                         "seconds": record["seconds"], "time": record["time"], "card": record["server"]["card"]}
    return rows


def write_answers(path, rows, problems):
    """llm_answers_train.csv: every call without its long texts."""
    about = {int(p["index"]): p for p in problems}
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["problem", "dimension", "family", "fold", "thinking", "repeat", "seed", "valid", "first",
                         "second", "third", "finish", "prompt_tokens", "completion_tokens", "seconds", "time"])
        for (thinking, p, j), r in sorted(rows.items()):
            writer.writerow([p, *(about[p][name] for name in ("dimension", "family", "fold")),
                             "on" if thinking else "off", j, llm_seed(p, j), "yes" if r["names"] else "no",
                             *(r["names"] + [""] * 3)[:3], r["finish"], r["prompt_tokens"], r["completion_tokens"],
                             r["seconds"], r["time"]])


# ---------------------------------------------------------------- scoring

def play(rows, thinking, indices, scores):
    """The LLM's pick on each of the problems *indices*, its score and its
    scaled rank (rules 11 and 15). A problem without a valid call has the pick
    None and scores as random choice (rule 12); one that was not asked five
    times has NaN. *scores* is candidates x problems."""
    picks, score, rank = [], np.full(len(indices), np.nan), np.full(len(indices), np.nan)
    for k, p in enumerate(indices):
        five = [rows.get((thinking, p, j)) for j in range(REPEATS)]
        name = None
        if None not in five:
            name = pick([r["names"][0] if r["names"] else None for r in five])
            chosen = None if name is None else NAMES.index(name)
            score[k] = random_choice_score(scores[:, k]) if name is None else scores[chosen, k]
            rank[k] = 0.5 if name is None else scaled_rank(scores[:, k], chosen)
        picks.append(name)
    return picks, score, rank


def habits(rows, thinking, indices, scores, sbs):
    """What the LLM does on the problems *indices*, all of them asked: which
    candidates it picks, how it does when that is not the SBS (*sbs* holds
    each problem's), how far its five calls agree, how many are invalid, and
    what they cost."""
    picks, score, _ = play(rows, thinking, indices, scores)
    five = [[rows[thinking, p, j] for j in range(REPEATS)] for p in indices]
    calls = [r for group in five for r in group]
    answered = [r for r in calls if r["finish"] != "failed"]
    sbs_score = scores[sbs, np.arange(len(indices))]
    other = np.array([name is not None and name != NAMES[c] for name, c in zip(picks, sbs)])
    gain = sbs_score[other] - score[other]
    votes = [sum(r["names"][:1] == [name] for r in group) for name, group in zip(picks, five) if name is not None]
    shared = [np.mean([len(set(a["names"]) & set(b["names"])) / 3 for a, b in pairs]) for pairs in
              (list(combinations([r for r in group if r["names"]], 2)) for group in five) if pairs]
    mean = lambda values: float(np.mean(values)) if len(values) else None  # noqa: E731
    return {"picks": dict(Counter(name for name in picks if name is not None).most_common()),
            "sbs_picked": mean([name == NAMES[c] for name, c in zip(picks, sbs)]),
            "other_picks": {"problems": int(other.sum()), "mean_score": mean(score[other]),
                            "sbs_mean_score": mean(sbs_score[other]), "better": mean(gain >= p7.FAR),
                            "worse": mean(-gain >= p7.FAR)},
            "all_five_agree": sum(v == REPEATS for v in votes) / len(indices), "votes_for_the_pick": mean(votes),
            "shared_top_3": mean(shared), "calls": len(calls), "invalid_calls": sum(not r["names"] for r in calls),
            "cut_off": sum(r["finish"] == "length" for r in calls), "failed": len(calls) - len(answered),
            "invalid_problems": picks.count(None), "names_left_out": sum(0 < len(r["names"]) < 3 for r in calls),
            "question_tokens": mean([r["prompt_tokens"] for r in answered]),
            "tokens": mean([r["completion_tokens"] for r in answered]),
            "hours": sum(r["seconds"] for r in calls) / asking.AT_ONCE / 3600}


def choose(off, on):
    """Rule 15's choice, from the trial's mean scores without and with
    thinking: is it with thinking?"""
    return round(off - on, 6) >= CLOSE  # the scores have six decimals


def full_run(trial_hours):
    """How many problems the full run covers (rule 15), and its hours: it makes
    nine times the trial's calls for all 1,440 problems, four times for 720."""
    return (1_440, 9 * trial_hours) if 9 * trial_hours <= MOST_HOURS else (720, 4 * trial_hours)


# ---------------------------------------------------------------- the report

def references(problems, scores):
    """What the LLM is compared with, on every training problem: Phase 7's
    meta-learner, the SBS at both budgets, random choice and the VBS, each as
    {"score", "rank"}; each problem's SBS; and what ``p7.summary`` needs."""
    with open(os.path.join(p6.OUT_DIR, "baselines.json"), encoding="utf-8") as fh:
        phase6 = json.load(fh)
    with open(os.path.join(p7.OUT_DIR, "cv_results.json"), encoding="utf-8") as fh:
        phase7 = json.load(fh)
    if any([p["index"] for p in phase["problems"]] != [p["index"] for p in problems] for phase in (phase6, phase7)):
        raise SystemExit("the results of Phases 6 and 7 are not on the training problems of Phase 5's score table")
    frozen = "{backend}, {variant}".format(**phase7["choice"])
    learned = [NAMES.index(p["methods"][frozen]["pick"]) for p in phase7["problems"]]
    sbs = [NAMES.index(phase6["sbs"]["by_fold"][p["fold"]]) for p in problems]
    base = {"sbs": np.array([p["sbs_b"] for p in phase6["problems"]]), "vbs": scores.min(axis=0),
            "family": np.array([int(p["family"]) for p in problems])}
    every = np.arange(len(problems))
    picked = lambda picks: {"score": scores[picks, every],  # noqa: E731
                            "rank": np.array([scaled_rank(scores[:, k], picks[k]) for k in every])}
    return {"meta-learner": picked(learned),
            "SBS at B": {"score": base["sbs"],
                         "rank": np.array([p7.entry_rank(scores[:, k], base["sbs"][k]) for k in every])},
            "SBS at B - S": picked(sbs), "random choice": {"score": scores.mean(axis=0), "rank": np.full(len(every), .5)},
            "VBS": picked(scores.argmin(axis=0))}, sbs, base


def report(out_dir=OUT_DIR):
    """The report command; see the module's description."""
    path = os.path.join(out_dir, asking.CALLS)
    if not os.path.exists(path):
        raise SystemExit(f"there is no {path} yet: copy it there from the H100's computer")
    problems, scores, X, kept = p7.load()
    every = questions(problems, X, kept)
    rows = read_calls(path, every)
    part = {(q["problem"], q["repeat"]): q["part"] for q in every}
    there = Counter((thinking, part[p, j]) for thinking, p, j in rows)
    size = Counter(part.values())
    missing = 2 * size["trial"] - there[False, "trial"] - there[True, "trial"]
    if missing:
        raise SystemExit(f"{missing:,} of the trial's {2 * size['trial']:,} calls are not in {asking.CALLS} yet: run "
                         "the trial command to its end and copy the file again")

    indices = [int(p["index"]) for p in problems]
    others, sbs, base = references(problems, scores)
    at = lambda *parts: np.array([part[p, 0] in parts for p in indices])  # noqa: E731
    summed = lambda methods, mask: {name: p7.summary(m["score"], m["rank"], base, mask)  # noqa: E731
                                    for name, m in methods.items()}
    habits_on = lambda thinking, mask: habits(  # noqa: E731
        rows, thinking, [p for p, ours in zip(indices, mask) if ours], scores[:, mask],
        [c for c, ours in zip(sbs, mask) if ours])
    llm = {}
    for thinking in (False, True):
        picks, score, rank = play(rows, thinking, indices, scores)
        llm[thinking] = {"picks": picks, "score": score, "rank": rank}

    trial = {"problems": int(at("trial").sum()),
             "methods": summed({**{f"LLM {VERSION[t]}": llm[t] for t in (False, True)}, **others}, at("trial")),
             "habits": {VERSION[t]: habits_on(t, at("trial")) for t in (False, True)}}
    chosen = choose(*(trial["methods"][f"LLM {VERSION[t]}"]["mean_score"] for t in (False, True)))
    cost = trial["habits"][VERSION[chosen]]
    planned, hours = full_run(cost["hours"])
    choice = {"thinking": chosen, "problems": planned, "hours": hours,
              "invalid_calls": cost["invalid_calls"] / cost["calls"],
              "rule": "the lower mean score on the trial's 144 problems; if the two are less than 0.1 apart, without "
                      "thinking. All 1,440 problems, or the first 720 if they need more than 48 hours of the card"}

    full, made = None, there[chosen, "720"] + there[chosen, "1440"]
    if there[chosen, "720"] == size["720"] and there[chosen, "1440"] in (0, size["1440"]):
        parts = ("trial", "720") + (("1440",) if there[chosen, "1440"] else ())
        methods = {"LLM": llm[chosen], **others}
        by_group = {group: summed(methods, mask & at(*parts)) for group, mask in p6.groups(problems)}
        full = {"problems": int(at(*parts).sum()),
                "methods": {name: {group: s[name] for group, s in by_group.items()} for name in methods},
                "without_the_trial": summed(methods, at(*parts[1:])), "habits": habits_on(chosen, at(*parts))}

    asked = at("trial") if full is None else at(*parts)
    result = {
        "llm": {"model": asking.MODEL, "revision": asking.REVISION, "vllm": asking.VLLM,
                "cards": sorted({r["card"] for r in rows.values()}), "prompt_version": PROMPT_VERSION,
                "repeats": REPEATS, "seeds": "5,000,000 + 10 x the problem's index + the repeat",
                "settings": {VERSION[t]: asking.settings(t) for t in (False, True)}},
        "trial": trial, "choice": choice, "full": full,
        "problems": [{**{name: p[name] for name in p7.PROBLEM_FIELDS}, "pick": llm[chosen]["picks"][k],
                      "score": float(llm[chosen]["score"][k])} for k, p in enumerate(problems) if asked[k]]}
    write_answers(os.path.join(out_dir, "llm_answers_train.csv"), rows, problems)
    with open(os.path.join(out_dir, "llm_results.json"), "w", encoding="utf-8") as fh:
        json.dump(cleaned(result), fh, indent=1)
        fh.write("\n")
    lines = report_lines(result, made)
    with open(os.path.join(out_dir, "llm_report.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"The choice: {VERSION[chosen]}\nwritten: llm_answers_train.csv, llm_results.json, llm_report.txt")


def cleaned(value):
    """*value* for JSON, however nested: its numbers rounded, NaN as None."""
    if isinstance(value, dict):
        return {k: cleaned(v) for k, v in value.items()}
    if isinstance(value, list):
        return [cleaned(v) for v in value]
    return p6.clean(value)


def table(methods):
    """A table of methods and their summaries, line by line."""
    lines = [f"  {'':20s} {'mean':>7} {'gap':>7} {'':>6} {'behind':>7} {'better':>9} {'worse':>9} {'families':>9} "
             f"{'families':>9}",
             f"  {'':20s} {'score':>7} {'closed':>7} {'rank':>6} {'VBS':>7} {'than SBS':>9} {'than SBS':>9} "
             f"{'better':>9} {'worse':>9}"]
    for name, s in methods.items():
        lines.append(f"  {name:20s} {s['mean_score']:7.3f} {p6.fmt(s['gap_closed'], 7, 2)} {s['scaled_rank']:6.3f} "
                     f"{s['behind_vbs']:7.0%} {s['better_than_sbs']:9.0%} {s['worse_than_sbs']:9.0%} "
                     f"{s['families_better']:9d} {s['families_worse']:9d}")
    return lines


def unanswered(calls, command):
    """What to do about *calls* without an answer: the lines of the report on it."""
    if not calls:
        return []
    return [f"  {calls:,} of these calls got no answer, because the server failed. They count as invalid until the same",
            "  job, submitted again on the H100's computer, asks them again:",
            f"  {JOB.format(command)}"]


def report_lines(result, made):
    """llm_report.txt, line by line. *made* is how many of the full run's calls are there."""
    llm, trial, choice, full = (result[name] for name in ("llm", "trial", "choice", "full"))
    version, command = VERSION[choice["thinking"]], f"full,THINKING={'on' if choice['thinking'] else 'off'}"
    if choice["problems"] == 720:
        command += ",PROBLEMS=720"
    means = {t: trial["methods"][f"LLM {VERSION[t]}"]["mean_score"] for t in (False, True)}
    lines = ["Phase 8: the LLM on the training problems (rules.md, rules 4, 7, 10, 11, 12, 14 and 15)", "",
             f"The LLM is {llm['model']} (commit {llm['revision'][:12]}), run with vLLM {llm['vllm']} on",
             f"{'; '.join(llm['cards'])}. Version {llm['prompt_version']} of the wording.", "",
             "Scores are rule 11's: log10 of f - f_opt, floored at 1e-8, the mean over 30 runs; lower is better, and",
             "-8 is the optimum. 0.25 is the smallest difference worth finding (rule 14), a factor of about 1.8 in",
             "the distance to the optimum.",
             "- LLM: it is asked five times about each problem, and the pick is its most frequent first choice; a tie",
             "  goes to the name that came first. A problem without a valid answer scores as random choice (rule 12).",
             "- meta-learner: Phase 7's choice, on families it never saw. The LLM and the meta-learner see the same",
             "  features, which cost S = 50 x d evaluations, so what they pick runs with B - S = 1,950 x d (rule 4).",
             "- The SBS uses no features, so its runs get all of B = 2,000 x d. SBS at B - S is what always taking",
             "  the SBS would score after paying for the features.",
             "- VBS is the best candidate on each problem, at B - S. The share of the gap that a method closes is 1",
             "  for the VBS, 0 for the SBS at B, below 0 for worse.", "",
             f"The trial: {trial['problems']} problems, the first two of each family and dimension, five calls each way",
             *table(trial["methods"]),
             "rank: the mean scaled rank among the 92 candidates, 0 the best and 1 the worst (rule 11); the SBS at B is",
             "ranked as one more entry. behind VBS: the share of problems where the method is 0.25 or more behind the",
             "VBS. better, worse than SBS: 0.25 or more better or worse than the SBS at B. The families: those whose",
             "mean score is better or worse than the SBS's at B, by however little.", "",
             f"  {'':20s} {'invalid':>8} {'cut':>5} {'names':>9} {'all five':>9} {'votes for':>10} {'tokens':>10} "
             f"{'hours of':>9}",
             f"  {'':20s} {'calls':>8} {'off':>5} {'left out':>9} {'agree':>9} {'the pick':>10} {'an answer':>10} "
             f"{'the card':>9}"]
    for name, h in trial["habits"].items():
        lines.append(f"  {name:20s} {h['invalid_calls'] / h['calls']:8.1%} {h['cut_off']:5d} {h['names_left_out']:9d} "
                     f"{h['all_five_agree']:9.0%} {p6.fmt(h['votes_for_the_pick'] or float('nan'), 10, 1)} "
                     f"{h['tokens'] or 0:10,.0f} {h['hours']:9.1f}")
    lines += unanswered(sum(h["failed"] for h in trial["habits"].values()), "trial")
    lines += ["", f"The choice: {version}",
              f"  Mean scores of {means[False]:.3f} without thinking and {means[True]:.3f} with it. The rule, set before "
              "any call: the lower",
              "  one; if the two are less than 0.1 apart, without thinking."]
    if choice["invalid_calls"] > MOST_INVALID:
        lines += [f"  But {choice['invalid_calls']:.1%} of its calls are invalid, and rule 15 allows 5%: the wording has "
                  "to be corrected and",
                  "  the trial run again."]
    else:
        lines += [f"  At the trial's speed, the full run in this version takes "
                  f"{asking.duration(3600 * choice['hours'])} of the card for {choice['problems']:,} problems",
                  f"  ({MOST_HOURS} hours is the most; over it, only the first 720 are asked)."]
        if full is None or full["problems"] < choice["problems"]:
            lines += [f"  {made:,} of the full run's {(choice['problems'] - trial['problems']) * REPEATS:,} calls are "
                      "there. Next, on the H100's computer:",
                      f"  {JOB.format(command)}"]
    if full is None:
        return lines

    h, other = full["habits"], full["habits"]["other_picks"]
    lines += ["", f"The full run: {full['problems']:,} problems, {version}",
              *table({name: s["all"] for name, s in full["methods"].items()}),
              *unanswered(h["failed"], command), "",
              f"Without the trial's {trial['problems']} problems, on which the version was chosen",
              *table(full["without_the_trial"])]
    width = max(map(len, full["methods"]["VBS"]))
    lines += ["", "By fold, dimension and family",
              f"  {'':{width}s} {'':>8} {'':>7} {'mean score':^35s} {'share of the gap closed':>26}",
              f"  {'group':{width}s} {'problems':>8} {'gap':>7} {'SBS at B':>8} {'VBS':>8} {'LLM':>8} {'learner':>8} "
              f"{'LLM':>17} {'learner':>8}"]
    for group in full["methods"]["VBS"]:
        s = {name: by_group[group] for name, by_group in full["methods"].items()}
        at_b, vbs = s["SBS at B"]["mean_score"], s["VBS"]["mean_score"]
        lines.append(f"  {group:{width}s} {s['VBS']['problems']:8,d} {at_b - vbs:7.3f} {at_b:8.3f} {vbs:8.3f} "
                     f"{s['LLM']['mean_score']:8.3f} {s['meta-learner']['mean_score']:8.3f} "
                     + p6.fmt(s["LLM"]["gap_closed"], 17, 2) + " " + p6.fmt(s["meta-learner"]["gap_closed"], 8, 2))
        if group in ("all", "fold 4", "d = 20"):
            lines.append("")
    lines += ["learner: the meta-learner. Where the gap is close to 0, the share closed means little.", "",
              "What the LLM picks",
              f"  {len(h['picks'])} different candidates; "
              + ", ".join(f"{name} {n / full['problems']:.0%}" for name, n in list(h["picks"].items())[:5]),
              f"  It picks the SBS on {h['sbs_picked']:.0%} of the problems."]
    if other["problems"]:
        lines += [f"  On the {other['problems']:,} problems where it picks another candidate, its mean score is "
                  f"{other['mean_score']:.3f}, and the SBS's there",
                  f"  {other['sbs_mean_score']:.3f} at B - S: 0.25 or more better on {other['better']:.0%} of them, worse "
                  f"on {other['worse']:.0%}."]
    lines += ["", "How far its five calls agree"]
    if h["picks"]:
        lines += [f"  All five name the same first choice on {h['all_five_agree']:.0%} of the problems. On average "
                  f"{h['votes_for_the_pick']:.1f} of the five name the",
                  f"  pick first, and two calls share {3 * h['shared_top_3']:.1f} of their three names."]
    lines += [f"  {h['invalid_calls']:,} of {h['calls']:,} calls are invalid: {h['cut_off']:,} were cut off and "
              f"{h['failed']:,} got no answer. {h['invalid_problems']:,} problems have no",
              f"  valid call. {h['names_left_out']:,} answers repeat a name, which was taken off their top 3.", "",
              "What the calls cost",
              f"  A question is {h['question_tokens'] or 0:,.0f} tokens long and an answer {h['tokens'] or 0:,.0f}, the "
              f"thinking included. The calls took",
              f"  {asking.duration(3600 * h['hours'])} of the card, with eight at once."]
    return lines


# ---------------------------------------------------------------- the command

def main(argv=None):
    parser = argparse.ArgumentParser(description="Phase 8: the LLM's questions, and the report on its answers")
    parser.add_argument("which", choices=("prompts", "report"))
    args = parser.parse_args(argv)
    os.makedirs(OUT_DIR, exist_ok=True)
    prompts() if args.which == "prompts" else report()


if __name__ == "__main__":
    main()
