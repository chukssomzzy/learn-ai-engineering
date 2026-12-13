"""Reference solution for llm-context: a long-chat assistant built in 6 tasks (Tasks 1-5
required, 6 optional). Task 5 runs it on a real model: its record is live_run.json.

The learner's file is the starter with its parts filled in. `build(**parts)` swaps a part for
other code, so a module test can plant one mistake and keep everything else right. Each task's
version of `build_messages` and `send` is here too, as the lesson builds them up.
"""

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STARTER = (ROOT / "modules/llm-context/starter/chat.py").read_text()
FILE = "work/llm-context/chat.py"


def _between(start: str, end: str) -> str:
    i = STARTER.index(start)
    return STARTER[i:STARTER.index(end, i)]


# What the starter has in place of each part, word for word.
STUBS = {
    "count": _between("def count(", "def trim("),
    "trim": _between("def trim(", "def build_messages("),
    "build": _between("def build_messages(", "def send("),
    "send": _between("def send(", "# Task 2\n"),
    "summarise": _between("def summarise(", "# Task 3: write"),
    "facts": "# Task 3: write the Facts model here.\n",
    "remember": _between("def remember(", "def load_memory("),
    "load_memory": _between("def load_memory(", "# Task 4\n"),
    "cached": _between("def cached_tokens(", "# Task 6 (optional)\n"),
    "saving": _between("def saving(", "# ------------"),
}

COUNT = '''def count(messages):
    return sum(count_tokens(message["content"]) for message in messages)


'''

TRIM = '''def trim(messages, budget):
    system, rest = messages[:1], messages[1:]
    dropped = []
    while len(rest) > 1 and count(system + rest) > budget:
        dropped += rest[:2]
        rest = rest[2:]
    return system + rest, dropped


'''

BUILD_TASK1 = STUBS["build"]

BUILD_TASK2 = '''def build_messages(session):
    system = SYSTEM
    if session["summary"]:
        system += f"\\n\\n{SUMMARY_HEADING}\\n{session['summary']}"
    return [{"role": "system", "content": system}] + session["history"]


'''

# Task 3 as the lesson writes it: the memory goes at the end (Task 4 moves it up).
BUILD_TASK3 = '''def build_messages(session):
    system = SYSTEM
    if session["summary"]:
        system += f"\\n\\n{SUMMARY_HEADING}\\n{session['summary']}"
    if session["memory"]:
        facts = "\\n".join(f"- {fact}" for fact in session["memory"])
        system += f"\\n\\n{MEMORY_HEADING}\\n{facts}"
    return [{"role": "system", "content": system}] + session["history"]


'''

BUILD = '''def build_messages(session):
    system = SYSTEM
    if session["memory"]:
        facts = "\\n".join(f"- {fact}" for fact in session["memory"])
        system += f"\\n\\n{MEMORY_HEADING}\\n{facts}"
    if session["summary"]:
        system += f"\\n\\n{SUMMARY_HEADING}\\n{session['summary']}"
    return [{"role": "system", "content": system}] + session["history"]


'''

SEND_TASK1 = '''def send(client, model, session, text, budget=BUDGET):
    session["history"].append({"role": "user", "content": text})
    messages = build_messages(session)
    if count(messages) > budget:
        messages, dropped = trim(messages, budget)
        session["history"] = messages[1:]
    response = chat(client, model, messages)
    answer = response["choices"][0]["message"]["content"] or ""
    session["history"].append({"role": "assistant", "content": answer})
    return answer


'''

SEND_TASK2 = '''def send(client, model, session, text, budget=BUDGET):
    session["history"].append({"role": "user", "content": text})
    messages = build_messages(session)
    if count(messages) > budget:
        kept, dropped = trim(messages, budget // 2)
        if dropped:
            session["summary"] = summarise(client, model, session["summary"], dropped)
        session["history"] = kept[1:]
        messages = build_messages(session)
    response = chat(client, model, messages)
    answer = response["choices"][0]["message"]["content"] or ""
    session["history"].append({"role": "assistant", "content": answer})
    return answer


'''

SEND = '''def send(client, model, session, text, budget=BUDGET):
    session["history"].append({"role": "user", "content": f"[{now()}] {text}"})
    messages = build_messages(session)
    if count(messages) > budget:
        kept, dropped = trim(messages, budget // 2)
        if dropped:
            session["summary"] = summarise(client, model, session["summary"], dropped)
        session["history"] = kept[1:]
        messages = build_messages(session)
    response = chat(client, model, messages)
    answer = response["choices"][0]["message"]["content"] or ""
    session["history"].append({"role": "assistant", "content": answer})
    session["usage"].append(response.get("usage") or {})
    return answer


'''

SUMMARISE = '''def summarise(client, model, summary, dropped):
    text = transcript(dropped)
    if summary:
        text = f"Summary so far: {summary}\\n\\n{text}"
    messages = [
        {"role": "system", "content": SUMMARY_PROMPT},
        {"role": "user", "content": text},
    ]
    response = chat(client, model, messages)
    return (response["choices"][0]["message"]["content"] or "").strip()


'''

FACTS = '''class Facts(BaseModel):
    model_config = ConfigDict(extra="forbid")
    facts: list[str]


FACTS_FORMAT = {
    "type": "json_schema",
    "json_schema": {"name": "Facts", "strict": True, "schema": Facts.model_json_schema()},
}
'''

REMEMBER = '''def remember(client, model, session, path=MEMORY_FILE):
    messages = [
        {"role": "system", "content": FACTS_PROMPT},
        {"role": "user", "content": facts_question(session)},
    ]
    response = chat(client, model, messages, FACTS_FORMAT)
    facts = Facts.model_validate_json(response["choices"][0]["message"]["content"]).facts
    Path(path).write_text(json.dumps(facts, indent=2))
    return facts


'''

LOAD_MEMORY = '''def load_memory(path=MEMORY_FILE):
    if not Path(path).exists():
        return []
    return json.loads(Path(path).read_text())


'''

CACHED = '''def cached_tokens(usage):
    details = usage.get("prompt_tokens_details") or {}
    return details.get("cached_tokens")


'''

SAVING = '''def saving(usages, price, cached_price):
    cached = sum(cached_tokens(usage) or 0 for usage in usages)
    return cached * (price - cached_price) / 1_000_000


'''

PARTS = {"count": COUNT, "trim": TRIM, "build": BUILD, "send": SEND, "summarise": SUMMARISE,
         "facts": FACTS, "remember": REMEMBER, "load_memory": LOAD_MEMORY, "cached": CACHED,
         "saving": SAVING}

# The file as each required task leaves it (Task 4 is everything required but the live run).
TASK1 = dict(count=COUNT, trim=TRIM, send=SEND_TASK1)
TASK2 = dict(TASK1, build=BUILD_TASK2, send=SEND_TASK2, summarise=SUMMARISE)
TASK3 = dict(TASK2, build=BUILD_TASK3, facts=FACTS, remember=REMEMBER, load_memory=LOAD_MEMORY)
TASK4 = dict(TASK3, build=BUILD, send=SEND, cached=CACHED)


def build(**parts: str) -> str:
    """The learner's file: the starter, with these parts filled in (stubs for the rest)."""
    unknown = set(parts) - set(STUBS) - {"extra"}
    assert not unknown, unknown
    text = STARTER
    for name, stub in STUBS.items():
        if name in parts:
            assert stub in text, name
            text = text.replace(stub, parts[name], 1)
    return text + parts.get("extra", "")


SOLUTION = build(**PARTS)


def write(learner: Path, **parts: str) -> None:
    """Write chat.py: the full solution, with some parts replaced."""
    (learner / FILE).write_text(build(**{**PARTS, **parts}))


def write_only(learner: Path, **parts: str) -> None:
    """Write chat.py with only these parts filled in: the rest stay the starter's stubs."""
    (learner / FILE).write_text(build(**parts))


LIVE = "work/llm-context/live_run.json"


def live_call(preview: str, message_count: int, *, status: int = 200,
              model: str = "gemini-3.5-flash-lite", cached: int | None = 0) -> dict:
    """One call, as `uv run course live` records it."""
    usage = {"prompt_tokens": 120 * message_count, "completion_tokens": 30,
             "total_tokens": 120 * message_count + 30}
    if cached is not None:
        usage["prompt_tokens_details"] = {"cached_tokens": cached}
    return {"path": "/v1beta/openai/chat/completions", "status": status, "model": model,
            "response_id": "resp-1", "finish_reason": "stop" if status == 200 else None,
            "usage": usage, "reply_preview": preview, "seconds": 1.1,
            "message_count": message_count}


# A good live run of the demo: 4 turns with one summary, the facts, then 2 more turns.
LIVE_CALLS = [
    live_call("Nice to meet you, Ada!", 2),
    live_call("Start by storing each run in a dictionary.", 4),
    live_call("Ada is learning Python and is building a running-times app.", 2),
    live_call("fastest holds a day name, not a number.", 2),
    live_call("You're Ada, and you're building an app for your running times.", 4),
    live_call('{"facts": ["The user\'s name is Ada."]}', 2),
    live_call("You're Ada! You learn Python in the evenings.", 2),
    live_call("Practise dictionaries, then files.", 4),
]


def write_live_run(learner: Path, calls: list | None = None, commit: bool = True, **top) -> None:
    """Write work/llm-context/live_run.json as `uv run course live` would, and commit it."""
    record = {"slug": "llm-context", "when": "2026-12-12T10:00:00+00:00",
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
    """Tasks 1-5, as the lesson leaves them: Task 6 isn't done."""
    write_only(learner, **TASK4)
    write_live_run(learner)
