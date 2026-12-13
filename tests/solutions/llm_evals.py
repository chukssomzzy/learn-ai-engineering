"""Reference solution for llm-evals: grade the course Q&A bot, built in 7 tasks (Tasks 1-6
required, 7 optional). Task 6 runs it on a real model: its record is live_run.json.

The learner's evals.py is the starter with each function written. `build(**parts)` swaps a
function for other code (a part is named after its function), so a module test can plant one
mistake and keep everything else right. The four labels the learner writes in test_set.jsonl
are LABELS.
"""

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "modules/llm-evals"
STARTER = (MODULE / "starter/evals.py").read_text()
STARTER_TEST_SET = (MODULE / "starter/test_set.jsonl").read_text()
FILE = "work/llm-evals/evals.py"
TEST_SET = "work/llm-evals/test_set.jsonl"

# Each function's stub in the starter: its def line, docstring and `raise NotImplementedError`.
STUBS = {m.group(1): m.group(0) for m in re.finditer(
    r"^def (\w+)\(.*?\n    raise NotImplementedError\n", STARTER, re.MULTILINE | re.DOTALL)}

CODE = {
    "load_test_set": '''def load_test_set(path=TEST_SET):
    """Task 1: the test cases in test_set.jsonl, as a list of dictionaries, in file order."""
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]
''',
    "is_relevant": '''def is_relevant(chunk, case):
    """Task 1: True if the chunk answers the case's question."""
    return chunk["lesson"] == case["lesson"] and case["phrase"] in chunk["text"]
''',
    "split": '''def split(cases, seed=SEED, dev_share=DEV_SHARE):
    """Task 2: (dev, held_out), from a copy of cases shuffled with the seed."""
    shuffled = list(cases)
    random.Random(seed).shuffle(shuffled)
    cut = round(len(shuffled) * dev_share)
    return shuffled[:cut], shuffled[cut:]
''',
    "first_relevant_rank": '''def first_relevant_rank(chunks, case):
    """Task 3: the rank (1 for the first) of the first relevant chunk, or None."""
    for rank, chunk in enumerate(chunks, start=1):
        if is_relevant(chunk, case):
            return rank
    return None
''',
    "retrieval_ranks": '''def retrieval_ranks(cases, k=SEARCH_K, prefix=""):
    """Task 3: {case id: the rank of the first relevant chunk, or None}."""
    ranks = {}
    for case in cases:
        chunks = bot.search(prefix + case["question"], k)
        ranks[case["id"]] = first_relevant_rank(chunks, case)
    return ranks
''',
    "recall_at_k": '''def recall_at_k(ranks, k):
    """Task 3: the share of the cases whose relevant chunk is in the top k."""
    found = [rank for rank in ranks.values() if rank is not None and rank <= k]
    return len(found) / len(ranks)
''',
    "mean_reciprocal_rank": '''def mean_reciprocal_rank(ranks):
    """Task 3: the average of 1 / rank, counting None as 0."""
    total = 0
    for rank in ranks.values():
        if rank is not None:
            total += 1 / rank
    return total / len(ranks)
''',
    "standard_error": '''def standard_error(p, n):
    """Task 4: the standard error of a share p measured on n cases."""
    return math.sqrt(p * (1 - p) / n)
''',
    "flips": '''def flips(before, after):
    """Task 4: (fixed, broken), the sorted ids that changed."""
    fixed = sorted(case_id for case_id in before if not before[case_id] and after[case_id])
    broken = sorted(case_id for case_id in before if before[case_id] and not after[case_id])
    return fixed, broken
''',
    "says_dont_know": '''def says_dont_know(answer):
    """Task 5: True if the answer says "I don't know"."""
    text = answer.replace("\\u2019", "'").lower()
    return "i don't know" in text or "i do not know" in text
''',
    "grade_answer": '''def grade_answer(case, reply):
    """Task 5: grade one reply from bot.ask()."""
    dont_know = says_dont_know(reply["answer"])
    if case["lesson"] is None:
        return {"dont_know": dont_know}
    lessons = [source.split("#")[0] for source in reply["sources"]]
    return {
        "key_phrase": case["must_say"].lower() in reply["answer"].lower(),
        "cites_lesson": case["lesson"] in lessons,
        "dont_know": not dont_know,
    }
''',
    "grade_answers": '''def grade_answers(cases):
    """Task 5: ask the bot every question, and grade each reply."""
    results = {"key_phrase": {}, "cites_lesson": {}, "dont_know": {}}
    for case in cases:
        reply = bot.ask(case["question"])
        for metric, ok in grade_answer(case, reply).items():
            results[metric][case["id"]] = ok
    return results
''',
    "keep_grounded": '''def keep_grounded(candidates, chunk):
    """Task 7 (optional): the candidates whose phrase is really in the chunk, as test cases."""
    kept = []
    for candidate in candidates:
        if candidate["phrase"] and candidate["phrase"] in chunk["text"]:
            kept.append({"id": f"{chunk['id']}-gen{len(kept) + 1}",
                         "question": candidate["question"], "lesson": chunk["lesson"],
                         "phrase": candidate["phrase"], "must_say": candidate["must_say"]})
    return kept
''',
    "generate_cases": '''def generate_cases(chunk, n=3):
    """Task 7 (optional): ask the model for n test cases, and keep the grounded ones."""
    prompt = (f"Write {n} questions that a learner might ask, which this extract from a "
              "lesson answers. For each one, copy a phrase of 3 to 10 words, word for word, "
              "from the sentence in the extract that answers it, and give a short key phrase "
              "that a right answer must contain.\\n\\n"
              f"<extract>\\n{chunk['text']}\\n</extract>")
    messages = [{"role": "user", "content": prompt}]
    reply = bot.chat(messages, response_format=GENERATED)
    return keep_grounded(json.loads(reply)["cases"], chunk)
''',
}

REQUIRED = [name for name in CODE if name not in ("keep_grounded", "generate_cases")]

# The four labels the learner writes in test_set.jsonl (Task 1).
LABELS = {
    "q27": {"lesson": "python-testing", "phrase": "is a fresh, empty folder", "must_say": "tmp_path"},
    "q28": {"lesson": "git-undo", "phrase": "adds a new commit that reverses it", "must_say": "git revert"},
    "q29": {"lesson": None, "phrase": None, "must_say": None},
    "q30": {"lesson": "python-errors", "phrase": "runs **always**: error or not", "must_say": "always"},
}


def test_set(labels=None) -> str:
    """test_set.jsonl with the four labels filled in (LABELS, or these)."""
    labels = LABELS if labels is None else labels
    lines = []
    for line in STARTER_TEST_SET.splitlines():
        case = json.loads(line)
        case.update(labels.get(case["id"], {}))
        lines.append(json.dumps(case, ensure_ascii=False))
    return "\n".join(lines) + "\n"


def cases(labels=None) -> list[dict]:
    return [json.loads(line) for line in test_set(labels).splitlines()]


def build(**parts: str) -> str:
    """The learner's evals.py: the starter, with these functions written (stubs for the rest)."""
    unknown = set(parts) - set(STUBS)
    assert not unknown, unknown
    text = STARTER
    for name, code in parts.items():
        assert STUBS[name] in text, name
        text = text.replace(STUBS[name], code, 1)
    return text


SOLUTION = build(**CODE)
TASKS = {1: ["load_test_set", "is_relevant"], 2: ["split"],
         3: ["first_relevant_rank", "retrieval_ranks", "recall_at_k", "mean_reciprocal_rank"],
         4: ["standard_error", "flips"], 5: ["says_dont_know", "grade_answer", "grade_answers"],
         7: ["keep_grounded", "generate_cases"]}


def upto(task: int) -> dict:
    """The functions written by the end of this task (required ones only)."""
    return {name: CODE[name] for n, names in TASKS.items() if n <= task and n != 7
            for name in names}


def write(learner: Path, labels=None, **parts: str) -> None:
    """Write evals.py (the full solution, with some functions replaced) and the labels."""
    (learner / FILE).write_text(build(**{**CODE, **parts}))
    (learner / TEST_SET).write_text(test_set(labels))


def write_only(learner: Path, labels=None, **parts: str) -> None:
    """Write evals.py with only these functions written, and the labels."""
    (learner / FILE).write_text(build(**parts))
    (learner / TEST_SET).write_text(test_set(labels))


LIVE = "work/llm-evals/live_run.json"
DEV_SIZE = 15


def live_call(preview: str, *, status: int = 200, model: str = "gemini-3.5-flash-lite",
              message_count: int = 2) -> dict:
    """One call, as `uv run course live` records it."""
    return {"path": "/v1beta/openai/chat/completions", "status": status, "model": model,
            "response_id": "resp-1", "finish_reason": "stop" if status == 200 else None,
            "usage": {"prompt_tokens": 1150, "completion_tokens": 60, "total_tokens": 1210},
            "reply_preview": preview, "seconds": 1.1, "message_count": message_count}


# A good live run: 15 answers, most of them citing chunks, two "I don't know".
LIVE_CALLS = ([live_call(f"Use the command shown in the lesson [git-undo#{n}].") for n in range(13)]
              + [live_call("I don't know."), live_call("I don’t know.")])


def write_live_run(learner: Path, calls: list | None = None, commit: bool = True, **top) -> None:
    """Write work/llm-evals/live_run.json as `uv run course live` would, and commit it."""
    record = {"slug": "llm-evals", "when": "2026-12-12T10:00:00+00:00",
              "upstream_host": "generativelanguage.googleapis.com",
              "calls": LIVE_CALLS if calls is None else calls, **top}
    (learner / LIVE).write_text(json.dumps(record, indent=2) + "\n")
    if commit:
        git = ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com"]
        subprocess.run([*git, "add", LIVE], cwd=learner, check=True)
        subprocess.run([*git, "commit", "-q", "-m", "Live run"], cwd=learner, check=True)


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write(learner)
    write_live_run(learner)


def solve_required(learner: Path) -> None:
    """Tasks 1-6: Task 7 isn't done."""
    write_only(learner, **upto(5))
    write_live_run(learner)
