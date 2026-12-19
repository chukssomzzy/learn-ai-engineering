"""Judge your Q&A bot's answers with a model, check the judge against human labels, and A/B test two
prompts.

Start the fake model in a second terminal before you try anything (see the lesson):

    uv run course fake-llm llm-judges

Then, in your first terminal:

    uv run python work/llm-judges/judges.py
"""

import json
import math
import sys
from pathlib import Path

import bot  # the Q&A bot, ready-made: bot.answer(), bot.chat(), bot.chunks_by_id()

HERE = Path(__file__).parent  # work/llm-judges/
ANSWERS = HERE / "answers.jsonl"  # 30 of the bot's answers, each labelled by a person
LIVE_SAMPLE = 10  # Task 5: how many answers the real model judges (the first 10)
# Task 5: tune your rubric on a01 to a20 (the live run's 10 are among them); a21 to a30 are
# held out, to judge once, at the end (see the lesson's "Cohen's kappa").

# Task 1: the shape of the judge's reply, sent as response_format. Ready-made.
VERDICT = {
    "type": "json_schema",
    "json_schema": {
        "name": "verdict",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "verdict": {"type": "string", "enum": ["good", "bad"]},
                "reason": {"type": "string"},
            },
            "required": ["verdict", "reason"],
            "additionalProperties": False,
        },
    },
}

# Task 1: sent back to the judge, once, when its reply isn't a verdict you can read. Ready-made.
RETRY = ('That reply wasn\'t the JSON I asked for. Reply with only the JSON object: '
         '{"verdict": "good" or "bad", "reason": "one sentence"}.')

# Task 1: your judge's instructions, its rubric. Replace this text with your own.
RUBRIC = "Task 1: write your rubric here."

# Task 3: a second system prompt for the bot, to compare with its own (bot.SYSTEM). Ready-made.
PROMPT_B = (
    "You are a friendly tutor for a programming course. Answer the learner's question in "
    "detail, with an example where it helps, using the lesson extracts in <chunk> tags in the "
    "user's message. Cite the chunks you used by their id in square brackets, like "
    "[git-undo#8].")

# Task 3: the dev set from "Evals 1" (seed 42), with the 5 chunks the bot's search found for
# each question, saved once, so answering needs no embedding model. Ready-made.
DEV = [
    {"id": "q20", "question": "How do I cancel a merge that went wrong?", "lesson": "git-conflicts",
     "chunks": ["git-conflicts#12", "git-conflicts#25", "git-conflicts#6", "git-conflicts#13", "git-branches#16"]},
    {"id": "q15", "question": "How do I make my own exception type?", "lesson": "python-errors",
     "chunks": ["python-errors#13", "python-errors#19", "python-errors#39", "python-errors#6", "python-errors#2"]},
    {"id": "q11", "question": "Where can I put my unfinished changes before switching branches?", "lesson": "git-branches",
     "chunks": ["git-branches#4", "git-branches#14", "git-branches#1", "git-branches#3", "git-branches#5"]},
    {"id": "q27", "question": "How do I give a test a temporary folder?", "lesson": "python-testing",
     "chunks": ["python-testing#19", "git-commits#11", "python-errors#47", "python-testing#30", "git-commits#16"]},
    {"id": "q23", "question": "What's the best way to install Python on Windows?", "lesson": None,
     "chunks": ["python-functions#0", "python-errors#31", "python-testing#0", "python-testing#30", "python-errors#32"]},
    {"id": "q07", "question": "How do I catch an error so my program doesn't crash?", "lesson": "python-errors",
     "chunks": ["python-errors#13", "python-errors#2", "python-errors#14", "python-errors#26", "python-errors#31"]},
    {"id": "q06", "question": "I ran git reset --hard and lost a commit. How do I get it back?", "lesson": "git-undo",
     "chunks": ["git-undo#17", "git-undo#1", "git-undo#15", "git-undo#8", "git-undo#3"]},
    {"id": "q13", "question": "How do I squash my last three commits into one?", "lesson": None,
     "chunks": ["git-conflicts#29", "git-commits#20", "git-undo#17", "git-conflicts#14", "git-conflicts#7"]},
    {"id": "q12", "question": "How do I sort a dictionary by value?", "lesson": "python-dicts",
     "chunks": ["python-dicts#15", "python-dicts#5", "python-dicts#12", "python-dicts#28", "python-dicts#21"]},
    {"id": "q16", "question": "What's the difference between a fast-forward and a merge commit?", "lesson": "git-branches",
     "chunks": ["git-branches#22", "git-branches#10", "git-branches#8", "git-branches#26", "git-branches#14"]},
    {"id": "q10", "question": "How do I run the same test with many inputs?", "lesson": "python-testing",
     "chunks": ["python-testing#17", "python-testing#7", "python-testing#21", "python-testing#30", "python-errors#51"]},
    {"id": "q26", "question": "How do I keep a password file out of Git?", "lesson": "git-commits",
     "chunks": ["git-commits#15", "git-commits#11", "git-commits#14", "git-undo#10", "git-commits#13"]},
    {"id": "q30", "question": "What does finally do?", "lesson": "python-errors",
     "chunks": ["python-errors#14", "python-errors#35", "python-functions#17", "python-functions#19", "python-errors#49"]},
    {"id": "q22", "question": "How can I check if a variable is an integer?", "lesson": "python-errors",
     "chunks": ["python-errors#29", "python-errors#28", "python-errors#44", "python-errors#27", "python-errors#8"]},
    {"id": "q17", "question": "When should I use a set instead of a list?", "lesson": "python-dicts",
     "chunks": ["python-dicts#20", "python-dicts#19", "python-dicts#15", "python-dicts#21", "python-dicts#17"]},
]


def load_answers(path=ANSWERS):
    """The labelled answers in answers.jsonl, in file order: dicts with id, question, chunks
    (the ids of the chunks the bot was given), answer, human ("good" or "bad") and reason."""
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def chunks_of(ids):
    """The chunk dicts for a list of chunk ids, in the same order."""
    every = bot.chunks_by_id()
    return [every[chunk_id] for chunk_id in ids]


# ---------------------------------------------------------------------------------------------
# Your code. Replace each `raise NotImplementedError` with your own.


def judge_messages(question, chunks, answer):
    """Task 1: the messages for the judge: a system message with RUBRIC, then one user message
    with the question, each chunk (its id and text) and the answer to grade."""
    raise NotImplementedError


def parse_verdict(text):
    """Task 1: the judge's reply as {"verdict": "good" or "bad", "reason": text}, or None if
    it isn't one."""
    raise NotImplementedError


def judge(question, chunks, answer):
    """Task 1: ask the model to grade one answer. Give back {"verdict", "reason"}. If the reply
    isn't a verdict, ask once more (RETRY); if that fails too, the verdict is None."""
    raise NotImplementedError


def judge_all(entries):
    """Task 2: judge every labelled answer. Give back {entry id: what judge() gave back}."""
    raise NotImplementedError


def confusion(judged, human):
    """Task 2: count the answers by the judge's verdict and the human label, for the ids in
    judged. Give back {"good": {"good": n, "bad": n}, "bad": {"good": n, "bad": n}}, with the
    judge's verdict first: table["good"]["bad"] is "the judge said good, the human said bad"."""
    raise NotImplementedError


def agreement(table):
    """Task 2: the share of answers where the judge and the human label agree."""
    raise NotImplementedError


def kappa(table):
    """Task 2: Cohen's kappa: how far the agreement beats the agreement expected by chance."""
    raise NotImplementedError


def disagreements(judged, human):
    """Task 2: the sorted ids where the judge's verdict isn't the human label."""
    raise NotImplementedError


def ab_test(cases):
    """Task 3: answer each case with the bot's own prompt (A, bot.SYSTEM) and with PROMPT_B (B),
    from the case's chunks, and judge both answers. Give back (good_a, good_b): two
    {case id: True if the judge said "good"} dictionaries."""
    raise NotImplementedError


def sign_test(wins, losses):
    """Task 3: the chance of a split at least this lopsided, either way, if both prompts were
    equally good (ties left out)."""
    raise NotImplementedError


# Task 6 (optional): the shape of a proposed test case, as in "Evals 1". Ready-made.
CASE = {
    "type": "json_schema",
    "json_schema": {
        "name": "test_case",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "lesson": {"type": ["string", "null"]},
                "phrase": {"type": ["string", "null"]},
                "must_say": {"type": ["string", "null"]},
            },
            "required": ["lesson", "phrase", "must_say"],
            "additionalProperties": False,
        },
    },
}


def propose_case(entry):
    """Task 6 (optional): ask the model to label a logged question: the lesson, a phrase copied
    from the chunk that answers it and a must_say, or null for all three. Give back the dict."""
    raise NotImplementedError


def grounded(case):
    """Task 6 (optional): True if the case's phrase is in a chunk of its lesson, and that chunk
    contains its must_say too; for a case with no lesson, True if all three are None."""
    raise NotImplementedError


def new_cases(entries, known):
    """Task 6 (optional): a test case for each answer a person labelled bad whose question isn't
    in known (a set of questions): id "log-<entry id>", question, lesson, phrase, must_say.
    Keep only the grounded ones."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Ready-made: from "Evals 1", and the report


def standard_error(p, n):
    """The standard error of a share p measured on n cases."""
    return math.sqrt(p * (1 - p) / n)


def flips(before, after):
    """Two {case id: True or False} results of the same cases: (fixed, broken), the sorted ids
    that went from False to True, and from True to False."""
    fixed = sorted(case_id for case_id in before if not before[case_id] and after[case_id])
    broken = sorted(case_id for case_id in before if before[case_id] and not after[case_id])
    return fixed, broken


def report_judge(entries):
    results = judge_all(entries)
    judged = {i: r["verdict"] for i, r in results.items() if r["verdict"] is not None}
    human = {entry["id"]: entry["human"] for entry in entries}
    by_id = {entry["id"]: entry for entry in entries}
    print(f"The judge against the human labels: {len(entries)} answers")
    missing = [i for i in results if i not in judged]
    if missing:
        print(f"  not judged (no verdict it could read): {', '.join(missing)}")
    if not judged:
        print("  No verdict could be read for any answer, so there's nothing to count.")
        first = next(iter(results.values()), None)
        if isinstance(first, dict):
            print(f"  The first answer's reason: {first.get('reason')}")
        print("  Is the fake model running, and is it this module's? With a real model, does it")
        print("  take response_format? (See the lesson's \"Reading an error\".)")
        return
    table = confusion(judged, human)
    agree = table["good"]["good"] + table["bad"]["bad"]
    print(f"  {'agreement':<22}{agreement(table):.2f}  ({agree} of {len(judged)})")
    try:
        print(f"  {'kappa':<22}{kappa(table):.2f}")
    except ZeroDivisionError:
        print(f"  {'kappa':<22}can't be computed: both always gave the same label")
    print()
    print(f"  {'':<14}{'human good':>12}{'human bad':>12}")
    for verdict in ("good", "bad"):
        row = table[verdict]
        print(f"  {'judge ' + verdict:<14}{row['good']:>12}{row['bad']:>12}")
    differ = disagreements(judged, human)
    print()
    print(f"  disagreements: {', '.join(differ) or 'none'}")
    for i in differ:
        print(f"    {i}  {by_id[i]['question']}")
        print(f"         human {human[i]}: {by_id[i]['reason']}")
        print(f"         judge {judged[i]}: {results[i]['reason']}")


def report_ab(cases):
    good_a, good_b = ab_test(cases)
    better, worse = flips(good_a, good_b)
    same = len(cases) - len(better) - len(worse)
    n = len(cases)
    print(f"Prompt B against prompt A, on the {n} dev questions")
    for name, good in (("A", good_a), ("B", good_b)):
        share = sum(good.values()) / n
        print(f"  {'judged good, ' + name:<22}{share:.2f} ± {standard_error(share, n):.2f}  "
              f"({sum(good.values())} of {n})")
    print(f"  {'B better':<22}{len(better)}  ({', '.join(better) or 'none'})")
    print(f"  {'B worse':<22}{len(worse)}  ({', '.join(worse) or 'none'})")
    print(f"  {'the same':<22}{same}")
    p = sign_test(len(better), len(worse))
    verdict = "beats the noise" if p < 0.05 else "no real difference you can see"
    print(f"  {'sign test':<22}p = {p:.2f}: {verdict}")


def report_new_cases(entries):
    known = {case["question"] for case in DEV}
    kept = new_cases(entries, known)
    bad = [entry for entry in entries if entry["human"] == "bad"]
    print(f"New test cases from the {len(bad)} answers labelled bad: {len(kept)} kept")
    for case in kept:
        print(f"  {json.dumps(case, ensure_ascii=False)}")


def main(args):
    entries = load_answers()
    if "--live" in args:  # Task 5: a real model judges the first LIVE_SAMPLE answers
        entries = entries[:LIVE_SAMPLE]
        print(f"Judging the first {len(entries)} answers with {bot.settings()[2]}")
        print()
        report_judge(entries)
        return 0
    steps = [(2, report_judge, entries), (3, report_ab, DEV), (6, report_new_cases, entries)]
    for number, (task, report, data) in enumerate(steps):
        if number:
            print()
        try:
            report(data)
        except NotImplementedError:
            print(f"Task {task} isn't written yet." if task != 6 else
                  "Task 6 (optional) isn't written yet.")
            if task == 2:
                print("(Task 1 first: judge() grades one answer. See the lesson.)")
    return 0


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    sys.exit(main(sys.argv[1:]))
