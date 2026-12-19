"""Reference solution for llm-judges: guard the course Q&A bot, built in 6 tasks (Tasks 1-5
required, 6 optional). Task 4 adds a GitHub workflow and a committed baseline; Task 5 runs the
judge on a real model: its record is live_run.json.

The learner writes judges.py (Tasks 1-3, 6) and gate.py (Task 4), each the starter with its
functions written. `build_judges(**parts)` / `build_gate(**parts)` swap a function for other
code (a part is named after its function; RUBRIC is a part too), so a module test can plant one
mistake and keep everything else right.
"""

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "modules/llm-judges"
JUDGES_STARTER = (MODULE / "starter/judges.py").read_text()
GATE_STARTER = (MODULE / "starter/gate.py").read_text()
JUDGES = "work/llm-judges/judges.py"
GATE = "work/llm-judges/gate.py"
BASELINE = "work/llm-judges/baseline.json"
WORKFLOW = ".github/workflows/evals.yml"


def stubs(text: str) -> dict:
    """Each function's stub in a starter: its def line, docstring and `raise NotImplementedError`."""
    return {m.group(1): m.group(0) for m in re.finditer(
        r"^def (\w+)\((?:(?!\ndef ).)*?\n    raise NotImplementedError\n", text,
        re.MULTILINE | re.DOTALL)}


JUDGES_STUBS = stubs(JUDGES_STARTER)
GATE_STUBS = stubs(GATE_STARTER)
RUBRIC_STUB = 'RUBRIC = "Task 1: write your rubric here."\n'

RUBRIC = '''RUBRIC = """You grade answers from a Q&A bot for a programming course. The bot must answer
ONLY from the lesson extracts it was given, cite the extract each sentence came
from by its id in square brackets, like [git-undo#8], and reply "I don't know."
when the extracts don't answer the question.

An answer is "good" when all of these hold:
- it answers the question, or says "I don't know." because the extracts really
  don't answer it;
- every claim in it is supported by the extracts (nothing added from elsewhere,
  nothing that contradicts them);
- it cites at least one extract, unless it says "I don't know.".

Otherwise it is "bad". Don't reward length: a short answer that meets the rules
is good. Reply with a JSON object: {"verdict": "good" or "bad", "reason": "one
sentence"}."""
'''

CODE = {
    "judge_messages": '''def judge_messages(question, chunks, answer):
    """Task 1: the messages for the judge."""
    extracts = "\\n\\n".join(f'<chunk id="{chunk["id"]}">\\n{chunk["text"]}\\n</chunk>'
                            for chunk in chunks)
    user = (f"<question>\\n{question}\\n</question>\\n\\n<extracts>\\n{extracts}\\n</extracts>\\n\\n"
            f"<answer>\\n{answer}\\n</answer>")
    return [{"role": "system", "content": RUBRIC}, {"role": "user", "content": user}]
''',
    "parse_verdict": '''def parse_verdict(text):
    """Task 1: the judge's reply as a verdict, or None."""
    try:
        reply = json.loads(text)
    except ValueError:
        return None
    if not isinstance(reply, dict) or reply.get("verdict") not in ("good", "bad"):
        return None
    if not isinstance(reply.get("reason"), str):
        return None
    return {"verdict": reply["verdict"], "reason": reply["reason"]}
''',
    "judge": '''def judge(question, chunks, answer):
    """Task 1: ask the model to grade one answer, asking once more if it can't be read."""
    messages = judge_messages(question, chunks, answer)
    text = bot.chat(messages, response_format=VERDICT)
    verdict = parse_verdict(text)
    if verdict is None:
        messages = messages + [{"role": "assistant", "content": text},
                               {"role": "user", "content": RETRY}]
        text = bot.chat(messages, response_format=VERDICT)
        verdict = parse_verdict(text)
    if verdict is None:
        return {"verdict": None, "reason": f"couldn't read the judge's reply: {text[:100]}"}
    return verdict
''',
    "judge_all": '''def judge_all(entries):
    """Task 2: {entry id: what judge() gave back}."""
    results = {}
    for entry in entries:
        results[entry["id"]] = judge(entry["question"], chunks_of(entry["chunks"]), entry["answer"])
    return results
''',
    "confusion": '''def confusion(judged, human):
    """Task 2: the confusion table, the judge's verdict first."""
    table = {"good": {"good": 0, "bad": 0}, "bad": {"good": 0, "bad": 0}}
    for entry_id, verdict in judged.items():
        table[verdict][human[entry_id]] += 1
    return table
''',
    "agreement": '''def agreement(table):
    """Task 2: the share of answers where the judge and the human label agree."""
    total = sum(table["good"].values()) + sum(table["bad"].values())
    return (table["good"]["good"] + table["bad"]["bad"]) / total
''',
    "kappa": '''def kappa(table):
    """Task 2: Cohen's kappa."""
    total = sum(table["good"].values()) + sum(table["bad"].values())
    observed = (table["good"]["good"] + table["bad"]["bad"]) / total
    judge_good = (table["good"]["good"] + table["good"]["bad"]) / total
    human_good = (table["good"]["good"] + table["bad"]["good"]) / total
    expected = judge_good * human_good + (1 - judge_good) * (1 - human_good)
    return (observed - expected) / (1 - expected)
''',
    "disagreements": '''def disagreements(judged, human):
    """Task 2: the sorted ids where the judge and the human label differ."""
    return sorted(entry_id for entry_id, verdict in judged.items() if verdict != human[entry_id])
''',
    "ab_test": '''def ab_test(cases):
    """Task 3: (good_a, good_b), the judge's verdicts on both prompts' answers."""
    good_a, good_b = {}, {}
    for case in cases:
        chunks = chunks_of(case["chunks"])
        reply_a = bot.answer(case["question"], chunks, system=bot.SYSTEM)
        reply_b = bot.answer(case["question"], chunks, system=PROMPT_B)
        good_a[case["id"]] = judge(case["question"], chunks, reply_a["answer"])["verdict"] == "good"
        good_b[case["id"]] = judge(case["question"], chunks, reply_b["answer"])["verdict"] == "good"
    return good_a, good_b
''',
    "sign_test": '''def sign_test(wins, losses):
    """Task 3: the two-sided sign test."""
    n = wins + losses
    if n == 0:
        return 1.0
    k = max(wins, losses)
    p = 2 * sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n
    return min(1.0, p)
''',
    "propose_case": '''def propose_case(entry):
    """Task 6 (optional): ask the model to label a logged question."""
    extracts = "\\n\\n".join(f'<chunk id="{chunk["id"]}">\\n{chunk["text"]}\\n</chunk>'
                            for chunk in chunks_of(entry["chunks"]))
    prompt = ("A learner asked a Q&A bot about a programming course the question below. Using "
              "the lesson extracts, give the lesson (the part of a chunk id before #) whose "
              "chunk answers it, a phrase of 3 to 10 words copied word for word from that chunk, "
              "and a short key phrase a right answer must contain. If no extract answers it, "
              "give null for all three.\\n\\n"
              f"<extracts>\\n{extracts}\\n</extracts>\\n\\nQuestion: {entry['question']}")
    reply = bot.chat([{"role": "user", "content": prompt}], response_format=CASE)
    return json.loads(reply)
''',
    "grounded": '''def grounded(case):
    """Task 6 (optional): is the proposed case's phrase really in a chunk of its lesson?"""
    if case["lesson"] is None:
        return case["phrase"] is None and case["must_say"] is None
    if not case["phrase"] or not case["must_say"]:
        return False
    for chunk in bot.chunks_by_id().values():
        if (chunk["lesson"] == case["lesson"] and case["phrase"] in chunk["text"]
                and case["must_say"].lower() in chunk["text"].lower()):
            return True
    return False
''',
    "new_cases": '''def new_cases(entries, known):
    """Task 6 (optional): grounded test cases from the answers labelled bad."""
    kept = []
    for entry in entries:
        if entry["human"] != "bad" or entry["question"] in known:
            continue
        proposed = propose_case(entry)
        case = {"id": f"log-{entry['id']}", "question": entry["question"],
                "lesson": proposed["lesson"], "phrase": proposed["phrase"],
                "must_say": proposed["must_say"]}
        if grounded(case):
            kept.append(case)
    return kept
''',
}

GATE_CODE = {
    "scores": '''def scores(cases):
    """Task 4: {"good": ..., "cites": ...} on these cases."""
    good = 0
    cited = 0
    with_lesson = 0
    for case in cases:
        chunks = chunks_of(case["chunks"])
        reply = bot.answer(case["question"], chunks)
        if judge(case["question"], chunks, reply["answer"])["verdict"] == "good":
            good += 1
        if case["lesson"] is not None:
            with_lesson += 1
            if case["lesson"] in [source.split("#")[0] for source in reply["sources"]]:
                cited += 1
    return {"good": good / len(cases), "cites": cited / with_lesson}
''',
    "regressions": '''def regressions(now, before, threshold=THRESHOLD):
    """Task 4: the sorted names of the scores that dropped by more than threshold."""
    return sorted(name for name in before if before[name] - now.get(name, 0) > threshold)
''',
}

OPTIONAL = ("propose_case", "grounded", "new_cases")
TASKS = {1: ["RUBRIC", "judge_messages", "parse_verdict", "judge"],
         2: ["judge_all", "confusion", "agreement", "kappa", "disagreements"],
         3: ["ab_test", "sign_test"], 4: ["scores", "regressions"], 6: list(OPTIONAL)}


def build_judges(**parts: str) -> str:
    """judges.py: the starter, with these parts written (stubs for the rest)."""
    unknown = set(parts) - set(JUDGES_STUBS) - {"RUBRIC"}
    assert not unknown, unknown
    text = JUDGES_STARTER
    for name, code in parts.items():
        stub = RUBRIC_STUB if name == "RUBRIC" else JUDGES_STUBS[name]
        assert stub in text, name
        text = text.replace(stub, code, 1)
    return text


def build_gate(**parts: str) -> str:
    unknown = set(parts) - set(GATE_STUBS)
    assert not unknown, unknown
    text = GATE_STARTER
    for name, code in parts.items():
        text = text.replace(GATE_STUBS[name], code, 1)
    return text


ALL = {"RUBRIC": RUBRIC, **CODE}
SOLUTION = build_judges(**ALL)
GATE_SOLUTION = build_gate(**GATE_CODE)


def upto(task: int) -> dict:
    """The parts written by the end of this task (required ones only), judges.py and gate.py."""
    names = [n for t, ns in TASKS.items() if t <= task and t != 6 for n in ns]
    every = {**ALL, **GATE_CODE}
    return {n: every[n] for n in names}


def write(learner: Path, **parts: str) -> None:
    """Write judges.py and gate.py: these parts written, stubs for the rest."""
    (learner / JUDGES).write_text(build_judges(**{n: c for n, c in parts.items() if n not in GATE_CODE}))
    (learner / GATE).write_text(build_gate(**{n: c for n, c in parts.items() if n in GATE_CODE}))


# The scores the reference gate gives on the fake model: what --save writes.
SCORES = {"good": 12 / 15, "cites": 11 / 13}

WORKFLOW_YAML = """\
name: Evals

on:
  push:
  pull_request:

permissions:
  contents: read

jobs:
  gate:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    env:
      LLM_BASE_URL: http://127.0.0.1:8100/v1
      LLM_API_KEY: course-test-key
      LLM_MODEL: course-model
    steps:
      - uses: actions/checkout@v7

      - uses: astral-sh/setup-uv@v7
        with:
          enable-cache: true
          python-version: "3.12"

      - name: Install
        run: uv sync --frozen

      - name: Start the fake model
        run: uv run --no-sync course fake-llm llm-judges --background

      - name: Regression gate
        run: uv run --no-sync python work/llm-judges/gate.py

      - name: Stop the fake model
        if: always()
        run: uv run --no-sync course fake-llm --stop
"""


def git_commit(learner: Path, *paths: str, message: str) -> None:
    git = ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com"]
    subprocess.run([*git, "add", *paths], cwd=learner, check=True)
    subprocess.run([*git, "commit", "-q", "-m", message], cwd=learner, check=True)


def write_gate_files(learner: Path, workflow: str = WORKFLOW_YAML, baseline: dict | None = None,
                     commit: bool = True) -> None:
    """The workflow and the baseline, committed, as Task 4 asks."""
    path = learner / WORKFLOW
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(workflow)
    (learner / BASELINE).write_text(json.dumps(SCORES if baseline is None else baseline, indent=2) + "\n")
    if commit:
        git_commit(learner, WORKFLOW, BASELINE, message="Regression gate")


LIVE = "work/llm-judges/live_run.json"
LIVE_SIZE = 10


def live_call(preview: str, *, status: int = 200, model: str = "gemini-3.5-flash-lite",
              message_count: int = 2) -> dict:
    """One call, as `uv run course live` records it."""
    return {"path": "/v1beta/openai/chat/completions", "status": status, "model": model,
            "response_id": "resp-1", "finish_reason": "stop" if status == 200 else None,
            "usage": {"prompt_tokens": 1400, "completion_tokens": 40, "total_tokens": 1440},
            "reply_preview": preview, "seconds": 0.9, "message_count": message_count}


LIVE_CALLS = ([live_call('{"verdict": "good", "reason": "Correct and cited from the extract."}')] * 7
              + [live_call('{"verdict":"bad","reason":"It cites no chunk, and the rules require one."}')] * 3)


def write_live_run(learner: Path, calls: list | None = None, commit: bool = True) -> None:
    """Write work/llm-judges/live_run.json as `uv run course live` would, and commit it."""
    record = {"slug": "llm-judges", "when": "2026-12-18T10:00:00+00:00",
              "upstream_host": "generativelanguage.googleapis.com",
              "calls": LIVE_CALLS if calls is None else calls}
    (learner / LIVE).write_text(json.dumps(record, indent=2) + "\n")
    if commit:
        git_commit(learner, LIVE, message="Live run")


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write(learner, **ALL, **GATE_CODE)
    write_gate_files(learner)
    write_live_run(learner)


def solve_required(learner: Path) -> None:
    """Tasks 1-5: Task 6 isn't done."""
    write(learner, **upto(5))
    write_gate_files(learner)
    write_live_run(learner)
