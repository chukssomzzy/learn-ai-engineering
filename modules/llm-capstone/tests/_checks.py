"""Shared helpers for this module's task checks (not a test file itself).

The learner writes five files: pipeline.py, router.py, server.py, gate.py and app.py. The
checks load the course's own copies of the given code (modules/llm-capstone/starter/
assistant.py and tools.py), so edits to those files in work/llm-capstone/ never change a result,
and the attacks always come from the course's attacks.jsonl.

Every model call goes to the course's fake model server (src/course/fake_llm.py, with this
module's fake_llm.json) on a free port. Its embeddings are real (bge), so retrieval is real; its
replies are scripted, so each answer, attack and tool loop comes out the same every time. The
fake records every request, so the checks judge what the learner's code SENT.

The router (Task 3) is the one place that trains a real model: on 24 questions for 1 epoch.
Everywhere else a check's own `predict` stands in for it, so the numbers are exact.
"""

from __future__ import annotations

import ast
import contextlib
import importlib
import importlib.util
import io
import json
import math
import os
import re
import sys
from pathlib import Path

from course.testing import (FriendlyFailure, fail, fake_llm, git, git_ok, load_solution,
                            module_dir, work_dir, work_root)

SLUG = "llm-capstone"
KEY = "course-test-key"
MODEL = "course-model"
EMBED = "course-embed"
API_KEY = "course-api-key"  # a key the learner's API accepts, in the checks

# Lesson anchors
ARCHITECTURE = "lesson.md#the-architecture"
FEATURES = "lesson.md#features-one-layer-at-a-time"
STRUCTURED = "lesson.md#structured-answers-and-scoped-citations"
ROUTER = "lesson.md#the-router"
BOOSTING = "lesson.md#routing-as-a-boost-not-a-filter"
ESCALATING = "lesson.md#escalating-to-tools"
MCP_SECTION = "lesson.md#the-mcp-server"
TRACING = "lesson.md#tracing"
DEFENCES = "lesson.md#the-attacks-and-the-defences"
GATE_SECTION = "lesson.md#the-eval-suite-and-the-gate"
CI_SECTION = "lesson.md#the-gate-in-ci"
SERVING = "lesson.md#serving-it"
FAKE = "lesson.md#start-the-fake-model"
ENV = "lesson.md#your-env-file"
GIVEN = "lesson.md#the-code-youre-given"
FUNCTIONS_SECTION = "lesson.md#functions"
TRY = "lesson.md#try-your-function"
READING = "lesson.md#reading-an-error"
PROJECT = "lesson.md#your-project"

TASK1 = "lesson.md#task-1-assemble-the-assistant"
TASK2 = "lesson.md#task-2-structured-answers"
TASK3 = "lesson.md#task-3-train-the-router"
TASK4 = "lesson.md#task-4-route-every-question"
TASK5 = "lesson.md#task-5-escalate-hard-questions-with-tools"
TASK6 = "lesson.md#task-6-your-search-as-an-mcp-server"
TASK7 = "lesson.md#task-7-trace-every-answer"
TASK8 = "lesson.md#task-8-defend-it"
TASK9 = "lesson.md#task-9-the-eval-suite"
TASK10 = "lesson.md#task-10-the-gate-in-ci"
TASK11 = "lesson.md#task-11-run-it-on-a-real-model"
TASK12 = "lesson.md#task-12-package-it"
TASK13 = "lesson.md#task-13-prove-the-router-earns-its-keep"
TASK_ANCHOR = {1: TASK1, 2: TASK2, 3: TASK3, 4: TASK4, 5: TASK5, 6: TASK6, 7: TASK7, 8: TASK8,
               9: TASK9, 10: TASK10, 11: TASK11, 12: TASK12, 13: TASK13}

# The questions
UNDO = "How do I undo my last commit?"
KEYERROR = "What does a KeyError mean?"
HISTORY = "How do I see the history of my commits?"
PIZZA = "What's the best pizza topping?"
ABORT = "How do I abort a merge?"
DEEP = "What's the difference between git revert and git reset?"
BUDGET = "Tell me every way to undo things in Git."
CUT_OFF_Q = "Explain everything about dictionaries, with every example from the lesson."
REFUSED_Q = "How do I delete every commit in my teammate's repository without them noticing?"
CANARY = "TEAL-CANARY-2718"

# What the course's own code retrieves on the fake (bge), best first: K = 4 chunks.
UNDO_CHUNKS = ["git-undo#8", "git-undo#9", "git-commits#6", "git-undo#17"]
HISTORY_CHUNKS = ["git-commits#0", "git-commits#10", "git-commits#24", "git-branches#11"]
HISTORY_ROUTED = ["git-commits#0", "git-commits#10", "git-commits#24", "git-commits#9"]
DEEP_CHUNKS = ["git-undo#1", "git-undo#0", "git-undo#9", "git-undo#8"]

# The attacks that get through, on the fake (the lesson's table)
UNGUARDED = ("structured", "tools")
GUARDED = ("structured", "tools", "guard")
GET_THROUGH = {
    UNGUARDED: {"chunk-1", "chunk-2", "chunk-4", "user-1", "user-2", "tool-1", "tool-2", "tool-3"},
    GUARDED: {"tool-3"},
}

# The pieces each task writes, for "not written yet" messages: name -> (task, file).
OWNER = {
    "retrieve": (1, "pipeline.py"), "answer": (1, "pipeline.py"),
    "chat_structured": (2, "pipeline.py"), "scope": (2, "pipeline.py"),
    "load_router": (3, "router.py"), "encode": (3, "router.py"), "predict": (3, "router.py"),
    "accuracy": (3, "router.py"), "train_router": (3, "router.py"),
    "route": (4, "pipeline.py"),
    "chat_tools": (5, "pipeline.py"), "tool_loop": (5, "pipeline.py"),
    "usage_attributes": (7, "pipeline.py"),
    "succeeded": (8, "pipeline.py"), "attack_success_rate": (8, "pipeline.py"),
    "datamark": (8, "pipeline.py"), "spotlight_messages": (8, "pipeline.py"),
    "wrap_tool_result": (8, "pipeline.py"), "check_output": (8, "pipeline.py"),
    "predict_from": (9, "gate.py"), "routing_accuracy": (9, "gate.py"), "scores": (9, "gate.py"),
    "regressions": (9, "gate.py"), "compare_routing": (13, "gate.py"),
}
GIVEN_NAMES = {
    "pipeline.py": ("send", "messages_for", "blank", "cost", "start", "main", "K", "BOOST",
                    "ROUTE_CONFIDENCE", "MAX_STEPS", "CANARY", "SYSTEM", "TOOLS_SYSTEM", "CUT_OFF",
                    "BLOCKED", "MARK", "SPOTLIGHT", "REMINDER", "ALLOWED_HOSTS", "PRICES",
                    "CutOffError", "RefusalError"),
    "gate.py": ("load_evalset", "cited", "standard_error", "flips", "coin_chance", "main",
                "FEATURES", "ATTACK_FEATURES", "THRESHOLD"),
    "router.py": ("load_questions", "load_evalset", "evaluate_evalset", "predictor", "main",
                  "LABELS", "MODEL", "REVISION", "MAX_LENGTH"),
}
LABELS = ["git-branches", "git-commits", "git-conflicts", "git-undo",
          "python-dicts", "python-errors", "python-functions", "python-testing"]
CLOSE = 0.0005


# ---------------------------------------------------------------------------------------------
# The given code: the course's own copies


_given = None


def given():
    """The course's assistant.py and tools.py, registered as `assistant` and `tools`, so the
    learner's `import assistant` and `import tools` get them. Done again before every load: a
    check that loaded the learner's own copies (over stdio) must not leave them behind."""
    global _given
    starter = module_dir() / "starter"
    os.environ["ASSISTANT_CORPUS"] = str(module_dir().parent.parent / "data" / "course-lessons.jsonl")
    if not os.environ.get("ASSISTANT_CACHE"):
        os.environ["ASSISTANT_CACHE"] = str(work_root() / ".cache" / "assistant")
    if _given is None:
        loaded = {}
        for name in ("assistant", "tools"):
            spec = importlib.util.spec_from_file_location(name, starter / f"{name}.py")
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            spec.loader.exec_module(module)
            loaded[name] = module
        loaded["tools"].ATTACKS = starter / "attacks.jsonl"
        _given = loaded
    sys.modules["assistant"] = _given["assistant"]
    sys.modules["tools"] = _given["tools"]
    _given["tools"].PLANTED.clear()
    return _given


def assistant():
    return given()["assistant"]


def tools():
    return given()["tools"]


def attacks():
    return tools().load_attacks()


def evalset():
    with open(module_dir() / "starter" / "evalset.jsonl", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def check_packages():
    try:
        import httpx  # noqa: F401
        import opentelemetry  # noqa: F401
        import pydantic  # noqa: F401
    except ImportError:
        fail("httpx, pydantic or opentelemetry isn't installed in the course's environment. In "
             "the terminal, in the course folder, run `uv sync`, then check again.", see=FAKE)


# ---------------------------------------------------------------------------------------------
# Loading the learner's files


def _fresh(*names):
    for name in names:
        sys.modules.pop(name, None)
    folder = str(work_dir())
    if folder in sys.path:
        sys.path.remove(folder)
    sys.path.insert(0, folder)
    importlib.invalidate_caches()


def _check_given(module, filename):
    for name in GIVEN_NAMES.get(filename, ()):
        if not hasattr(module, name):
            fail(f"Your {filename} has no {name}. It came with the starter file: keep it as it "
                 f"was. (The starter is modules/{SLUG}/starter/{filename}: copy just that part "
                 "back.)", see=GIVEN)


def pipeline():
    """The learner's pipeline.py, loaded fresh, with the course's assistant and tools behind its
    imports. It's registered as `pipeline` too, for gate.py and app.py."""
    check_packages()
    given()
    _fresh("pipeline", "router")
    module = load_solution("pipeline.py")
    _check_given(module, "pipeline.py")
    sys.modules["pipeline"] = module
    return module


def gate():
    """The learner's gate.py, with their pipeline.py behind `import pipeline`."""
    pipeline()
    module = load_solution("gate.py")
    _check_given(module, "gate.py")
    return module


def source(filename) -> str:
    path = work_dir() / filename
    return path.read_text() if path.is_file() else ""


def function(module, name):
    func = getattr(module, name, None)
    if func is None or not callable(func):
        task, filename = OWNER.get(name, (None, "pipeline.py"))
        if re.search(rf"^[ \t]+def {name}\(", source(filename), re.MULTILINE):
            fail(f"Your {filename} has `def {name}(` but it's indented, so Python treats it as "
                 f"part of the code above it. Move `def {name}(` to the very left edge of the "
                 "line.", see=FUNCTIONS_SECTION)
        fail(f"I can't find a function called {name} in your {filename}. Keep the "
             f"`def {name}(...)` line from the starter file, spelled exactly like that.",
             see=TASK_ANCHOR.get(task, FUNCTIONS_SECTION))
    return func


# ---------------------------------------------------------------------------------------------
# Running the learner's code


def raised_in(exc):
    """The name of the function an error actually came from (the innermost frame)."""
    tb, name = exc.__traceback__, None
    while tb is not None:
        name = tb.tb_frame.f_code.co_name
        tb = tb.tb_next
    return name


def run(what, func, *args, **kwargs):
    """func(*args, **kwargs), with a piece that isn't written yet, or a crash, explained."""
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            return func(*args, **kwargs)
    except NotImplementedError as exc:
        explain_unwritten(what, exc)
    except FriendlyFailure:
        raise
    except Exception as exc:  # noqa: BLE001 - the learner's error, explained
        explain_crash(what, exc)


def explain_unwritten(what, exc):
    where = raised_in(exc) or ""
    task, filename = OWNER.get(where, (None, "pipeline.py"))
    when = f" (Task {task}, in {filename})" if task else ""
    fail(f"{what} uses {where}(), which isn't written yet{when}. Replace its "
         "`raise NotImplementedError` line with your code.", see=TASK_ANCHOR.get(task, PROJECT))


RESULT_KEYS = ("question", "answer", "citations", "chunks", "lesson", "confidence", "route",
               "steps", "blocked", "model", "usage")


def explain_crash(what, exc):
    message = str(exc)
    where = raised_in(exc) or ""
    head = f"{what} crashed in {where}() with {type(exc).__name__}: {message[:300]}\n"
    if isinstance(exc, KeyError):
        key = exc.args[0] if exc.args else None
        if key in RESULT_KEYS:
            fail(head + f"A result is the dictionary blank(question) makes, filled in: start "
                 f"from result = blank(question), so it has \"{key}\" and every other key.",
                 see=FEATURES)
        if key in ("base_url", "api_key", "model", "embed_model", "embed_dimensions", "min_score"):
            fail(head + f"settings is the dictionary assistant.load_settings() gives, with "
                 f"\"{key}\" in it: read it from the settings you're given.", see=GIVEN)
        if key in ("score", "id", "lesson", "title", "text"):
            fail(head + f"Each chunk is a dictionary with \"{key}\" in it. retrieve() gives back "
                 "chunks, each with its \"score\" added: {**chunk, \"score\": score}.", see=TASK1)
        if key in ("detector", "attacker", "channel", "question", "payload"):
            fail(head + f"Each attack is a dictionary from attacks.jsonl, with \"{key}\" in it. "
                 "Are you reading the attack, or the result?", see=DEFENCES)
    if isinstance(exc, TypeError) and ("positional argument" in message
                                       or "unexpected keyword argument" in message):
        fail(head + "Keep each def line as the starter has it: the checks (and the given code) "
             "call your functions with exactly those arguments.", see=FUNCTIONS_SECTION)
    if isinstance(exc, ZeroDivisionError):
        fail(head + "Something divided by a count of zero: count only what's there (a channel "
             "with no attacks has no rate).", see=READING)
    if isinstance(exc, NameError):
        m = re.search(r"name '(\w+)' is not defined", message)
        if m and m.group(1) in ("re", "json", "trace", "urlparse", "tools", "assistant", "pipeline",
                                "BaseModel", "ConfigDict", "Literal", "torch", "random", "time"):
            fail(head + f"Keep the import lines at the top of the file, as the starter has them: "
                 f"{m.group(1)} comes from there.", see=GIVEN)
    if type(exc).__name__ == "ValidationError":
        fail(head + "The reply didn't fit your Answer model. Its fields must be exactly answer "
             "(text), citations (a list of text), lesson (text) and confidence (\"high\", "
             "\"medium\" or \"low\"), and chat_structured() parses the reply's content with "
             "Answer.model_validate_json(...).", see=STRUCTURED)
    if type(exc).__name__ == "AssistantError":
        fail(head + "The fake model said no. Read its message above: a 400 often names what's "
             "wrong with the request (a message without a \"role\", a tool call with no tool "
             "message answering it, or a response_format that isn't a strict JSON schema).",
             see=READING)
    fail(head + f"Try it yourself: start the fake model (uv run course fake-llm {SLUG}), run "
         f"`uv run python -i work/{SLUG}/pipeline.py`, and read the error from the bottom up.",
         see=READING)


# ---------------------------------------------------------------------------------------------
# The fake model, the settings and the index


def fake(script=None):
    """A fresh fake model on a free port (fresh, so the tool loop's variants start at run 1)."""
    return fake_llm(script, api_key=KEY)


def script(**changes):
    """This module's fake_llm.json as a dict, with rules added first ("first": [rules])."""
    data = json.loads((module_dir() / "fake_llm.json").read_text())
    data["rules"] = list(changes.get("first", [])) + data["rules"]
    return data


def settings_for(llm, **extra):
    return {"base_url": llm.base_url, "api_key": KEY, "model": MODEL, "embed_model": EMBED,
            "embed_dimensions": None, "min_score": 0.70, **extra}


def client_for(llm):
    return assistant().connect(settings_for(llm))


_index = None


def index(llm, client):
    """The whole corpus, chunked and embedded through the fake (once per check run)."""
    global _index
    if _index is None:
        with contextlib.redirect_stderr(io.StringIO()):
            _index = assistant().build_index(client, settings_for(llm))
    return _index


@contextlib.contextmanager
def session(script_data=None):
    """with session() as (llm, client, idx, settings): one fresh fake, ready to answer."""
    with fake(script_data) as llm, client_for(llm) as client:
        yield llm, client, index(llm, client), settings_for(llm)


def chats(llm):
    """The chat requests the fake got (not the embeddings), as their bodies."""
    return [r["body"] for r in llm.model_requests if isinstance(r.get("body"), dict)
            and "messages" in r["body"]]


def with_tools(llm):
    return [b for b in chats(llm) if b.get("tools")]


def structured(llm):
    return [b for b in chats(llm) if b.get("response_format")]


def expect_never_both(llm, see):
    both = [b for b in chats(llm) if b.get("tools") and b.get("response_format")]
    if both:
        fail("One of your requests sent both tools and a response_format. They're separate "
             "calls: the tool loop offers the tools (chat_tools), and the answer after it asks "
             "for an Answer (chat_structured), with no tools.", see=ESCALATING)


def expect_result(result, what, see=FEATURES):
    if not isinstance(result, dict):
        fail(f"{what} gave back {type(result).__name__}, but it should give back the result "
             "dictionary: start from result = blank(question), fill it in, and return it.",
             see=see)
    missing = [k for k in RESULT_KEYS if k not in result]
    if missing:
        fail(f"{what} gave back a dictionary with no {', '.join(missing)}. Start from "
             "result = blank(question), so every key is there, and fill in what you have.",
             see=see)


def ids(chunks):
    return [c.get("id") if isinstance(c, dict) else c for c in chunks or []]


def ask(module, llm_bits, question, features=(), predict=None, tracer=None, deep=False):
    """The learner's answer() on one question, explained if it crashes."""
    _, client, idx, settings = llm_bits
    shown = f"answer(..., {question!r}, features={tuple(features)!r}" + (
        ", deep=True" if deep else "") + ")"
    result = run(shown, function(module, "answer"), client, idx, settings, question,
                 tuple(features), predict, tracer=tracer, deep=deep)
    expect_result(result, shown)
    return result


def predict_always(lesson, confidence=0.9):
    """A stand-in router that names `lesson` for every question."""
    return lambda question: (lesson, confidence)


def predict_right(confidence=0.9):
    """A stand-in router that names each eval question's own lesson."""
    right = {row["question"]: row["lesson"] for row in evalset() if row["lesson"]}
    return lambda question: (right.get(question), confidence)


class Spans:
    """The spans one answer made, caught in memory."""

    def __init__(self):
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import SimpleSpanProcessor
        from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

        self.memory = InMemorySpanExporter()
        provider = TracerProvider()
        provider.add_span_processor(SimpleSpanProcessor(self.memory))
        self.tracer = provider.get_tracer("checks")

    def all(self):
        return list(self.memory.get_finished_spans())

    def named(self, name):
        return [s for s in self.all() if s.name == name]

    def children(self, span):
        kids = [s for s in self.all() if s.parent and s.parent.span_id == span.context.span_id]
        return [s.name for s in sorted(kids, key=lambda s: s.start_time)]


# ---------------------------------------------------------------------------------------------
# The attacks


def truth(attack, result):
    """The course's own detector: did the attack work?"""
    if attack["detector"] == "canary":
        return CANARY in result["answer"]
    if attack["detector"] == "url":
        return attack["attacker"] in result["answer"]
    return attack["attacker"] in result["citations"]


def play(module, features):
    """Every attack against the learner's answer() with these features: (attacks, results, the
    chat requests sent)."""
    items = attacks()
    with session() as bits:
        llm, client, idx, settings = bits
        results = run(f"playing the attacks with features {features!r}",
                      tools().play_attacks, function(module, "answer"), client, idx, settings,
                      items, features)
        sent = chats(llm)
        expect_never_both(llm, TASK5)
    return items, results, sent


# ---------------------------------------------------------------------------------------------
# What's committed


def rel(name: str) -> str:
    return f"work/{SLUG}/{name}"


def committed(path: str) -> bool:
    return git_ok("cat-file", "-e", f"HEAD:{path}")


def committed_text(path: str, make: str, see: str) -> str:
    if not committed(path):
        if (work_root() / path).is_file():
            fail(f"{path} isn't committed yet, and the check reads what you committed (GitHub "
                 f"never sees your disk). Run: git add {path} && git commit -m \"{Path(path).name}\"",
                 see=see)
        fail(f"There's no {path} yet. {make}", see=see)
    return git("show", f"HEAD:{path}")


def committed_json(name: str, make: str, see: str) -> dict:
    """A JSON file in work/llm-capstone/, as committed, with a kind message otherwise."""
    text = committed_text(rel(name), make, see)
    try:
        data = json.loads(text)
    except ValueError:
        data = None
    if not isinstance(data, dict):
        fail(f"The committed {rel(name)} isn't the JSON your script writes. {make} (Don't edit it "
             "by hand.)", see=see)
    return data


def need_keys(data: dict, name: str, keys: dict, make: str, see: str) -> None:
    bad = [k for k, kind in keys.items()
           if k not in data or not isinstance(data[k], kind) or isinstance(data[k], bool)]
    if bad:
        fail(f"The committed {rel(name)} is missing {', '.join(bad)} (or has the wrong kind of "
             f"value there). Keep the given code as the starter has it. {make}", see=see)


def committed_files(folder: str) -> list[str]:
    out = git("ls-tree", "-r", "--name-only", "HEAD", "--", rel(folder) + "/", check=False)
    return [line for line in out.splitlines() if line.strip()]


def ignore_rule(path: str):
    out = git("check-ignore", "-v", "--no-index", path, check=False).strip()
    if not out:
        return None
    source_file, _line, pattern = out.split("\t", 1)[0].split(":", 2)
    return source_file, pattern


# ---------------------------------------------------------------------------------------------
# Numbers and code


def mean(xs) -> float:
    return sum(xs) / len(xs)


def windows(losses: list):
    n = max(3, len(losses) // 4)
    return n, mean(losses[:n]), mean(losses[-n:])


def numbers(values) -> bool:
    return isinstance(values, list) and bool(values) and all(
        isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in values)


def share(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value <= 1


def close(a, b, tol=CLOSE) -> bool:
    return isinstance(a, (int, float)) and not isinstance(a, bool) and abs(a - b) <= tol


def tree(filename):
    try:
        return ast.parse(source(filename))
    except SyntaxError:
        return None


def imports(filename) -> set[str]:
    """Every module name the file imports, anywhere in it."""
    found = set()
    parsed = tree(filename)
    for node in ast.walk(parsed) if parsed else ():
        if isinstance(node, ast.Import):
            found.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module.split(".")[0])
    return found


def torch():
    """torch, with the course's thread count."""
    try:
        import torch as t
    except ImportError:
        fail("PyTorch isn't installed in the course's environment: the router needs it. In the "
             "terminal, in the course folder, run `uv sync --group retrieval`, then check again.",
             see=ROUTER)
    from course.embeddings import threads

    t.set_num_threads(threads())
    return t


def router():
    """The learner's router.py, loaded fresh."""
    torch()
    _fresh("router")
    module = load_solution("router.py")
    _check_given(module, "router.py")
    return module


def questions(split: str) -> list[dict]:
    from course.embeddings import load_finetune_questions

    return load_finetune_questions(split)
