"""Shared helpers for this module's task checks (not a test file itself).

The checks load the course's own copy of the given assistant (modules/llm-reliability/starter/
assistant.py), registered as `assistant`, so the learner's `import assistant` gets it and the
checks never depend on edits to it. Every model call goes to the course's fake model server
(src/course/fake_llm.py, with this module's fake_llm.json) on a free port: nothing goes on the
internet. Its embeddings are real bge vectors, so retrieval and the semantic cache's scores are
real; the checks compare them with margins, never exact floats. The server records every
request, so the checks judge what the learner's code SENT.

Waits never really happen: the checks pass chat_with_retries() a `sleep` that only writes the
seconds down, and an `rng` whose "random" number they choose.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import math
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from course.testing import FriendlyFailure, fail, fake_llm, load_solution, module_dir, work_dir, work_root

try:
    import httpx
except ImportError:  # explained by solution(), so every check says the same useful thing
    httpx = None

FILE = "reliable.py"
SLUG = "llm-reliability"
KEY = "course-test-key"
MODEL = "course-model"
DOWN = "course-down"  # the fake's always-overloaded model
BACKUP = "course-backup"
EMBED = "course-embed"
FLAKY = "Test my retries"
SLOW = "Take your time"
UNDO = "How do I undo my last commit?"
KEYERROR = "What does a KeyError mean?"
ONE_TEST = "How do I run one test file with pytest?"
PASTA = "What's a good recipe for pasta?"
RETRY = {408, 429, 500, 502, 503, 504}
# A fake whose answers are the other client errors, one question each (any model gets them).
CLIENT_ERRORS = {"model": MODEL, "rules": [
    {"name": "not-found", "when": {"last_user": "Not found"},
     "reply": {"error": {"status": 404, "message": "The model course-modle doesn't exist."}}},
    {"name": "forbidden", "when": {"last_user": "Forbidden"},
     "reply": {"error": {"status": 403, "message": "This key may not use this model."}}},
    {"name": "unprocessable", "when": {"last_user": "Unprocessable"},
     "reply": {"error": {"status": 422, "message": "temperature must be at most 2."}}}]}
THRESHOLDS = (0.80, 0.82, 0.84, 0.86, 0.88, 0.90, 0.92, 0.94, 0.96, 0.98)

# Lesson anchors
FAIL_WAYS = "lesson.md#how-model-apis-fail"
BACKOFF = "lesson.md#retries-backoff-and-jitter"
RETRY_AFTER = "lesson.md#retry-after"
TIMEOUTS = "lesson.md#timeouts"
IDEMPOTENCY = "lesson.md#idempotency-is-it-safe-to-try-again"
CACHES = "lesson.md#three-kinds-of-cache"
EXACT = "lesson.md#exact-caching"
FRESH = "lesson.md#keeping-a-cache-fresh"
SEMANTIC = "lesson.md#semantic-caching"
TUNING = "lesson.md#tuning-the-threshold"
WRONG = "lesson.md#when-a-semantic-cache-is-wrong"
FALLBACKS = "lesson.md#fallbacks"
STREAMING = "lesson.md#streaming-and-time-to-first-token"
BUDGETS = "lesson.md#budgets"
FAKE = "lesson.md#start-the-fake-model"
ENV = "lesson.md#your-env-file"
GIVEN = "lesson.md#the-code-youre-given"
FUNCTIONS_SECTION = "lesson.md#functions"
READING = "lesson.md#reading-an-error"
PROJECT = "lesson.md#your-project"

TASK1 = "lesson.md#task-1-retries-with-backoff"
TASK2 = "lesson.md#task-2-exact-response-caching"
TASK3 = "lesson.md#task-3-semantic-caching"
TASK4 = "lesson.md#task-4-fall-back-to-a-second-model"
TASK5 = "lesson.md#task-5-stream-for-perceived-speed"
TASK6 = "lesson.md#task-6-run-it-on-a-real-model"
TASK7 = "lesson.md#task-7-a-latency-and-cost-budget-test"

# Which task each function belongs to, for "not written yet" messages.
OWNER = {"retry_after_seconds": ("Task 1", TASK1), "backoff_delay": ("Task 1", TASK1),
         "chat_with_retries": ("Task 1", TASK1), "cache_key": ("Task 2", TASK2),
         "cacheable": ("Task 2", TASK2), "get": ("Task 2", TASK2), "put": ("Task 2", TASK2),
         "lookup": ("Task 3", TASK3), "add": ("Task 3", TASK3), "pair_scores": ("Task 3", TASK3),
         "threshold_table": ("Task 3", TASK3), "pick_threshold": ("Task 3", TASK3),
         "chat_with_fallback": ("Task 4", TASK4), "stream_chat": ("Task 5", TASK5),
         "percentile_95": ("Task 7", TASK7), "cost_of": ("Task 7", TASK7)}
GIVEN_NAMES = ("ask", "open_client", "say", "show", "tune", "live", "stream_question",
               "load_pairs", "ResponseCache", "SemanticCache", "MAX_ATTEMPTS", "BASE_DELAY",
               "MAX_DELAY", "MAX_RETRY_AFTER", "CACHE_VERSION", "TTL", "PRICES", "main")


# ---------------------------------------------------------------------------------------------
# The given assistant: the course's own copy


_given = {}


def course_root() -> Path:
    return module_dir().parent.parent


def given():
    """The course's copy of assistant.py, registered as `assistant`."""
    if "assistant" not in _given:
        path = module_dir() / "starter" / "assistant.py"
        spec = importlib.util.spec_from_file_location("assistant", path)
        module = importlib.util.module_from_spec(spec)
        sys.modules["assistant"] = module
        spec.loader.exec_module(module)
        module.ROOT = course_root()  # for data/course-lessons.jsonl and .cache/assistant/
        _given["assistant"] = module
    sys.modules["assistant"] = _given["assistant"]
    return _given["assistant"]


def settings(llm, **changes):
    """The assistant's settings for a fake model (never read from a .env)."""
    return {"base_url": llm.base_url, "api_key": KEY, "model": MODEL, "embed_model": EMBED,
            "embed_dimensions": None, "min_score": 0.70, **changes}


def client_for(llm, timeout=10, key=KEY):
    return httpx.Client(base_url=llm.base_url, timeout=timeout,
                        headers={"Authorization": f"Bearer {key}"})


@contextlib.contextmanager
def model(script=None, timeout=10, key=KEY):
    """A fresh fake model and a client for it: `with model() as (llm, client):`."""
    with fake_llm(script, api_key=KEY) as llm, client_for(llm, timeout, key) as client:
        yield llm, client


_index = {}
# Embedding all 256 chunks with the fake's local model takes seconds on a laptop but can take
# over a minute on a busy CI runner: the index gets far longer than a check's 10 s.
INDEX_TIMEOUT = 600


def index():
    """The lessons, chunked and embedded through a fake model (once per check run: the vectors
    are bge's, the same from every fresh fake)."""
    if "index" not in _index:
        assistant = given()
        with model(timeout=INDEX_TIMEOUT) as (llm, client), contextlib.redirect_stderr(io.StringIO()):
            _index["index"] = assistant.build_index(client, settings(llm))
    return _index["index"]


def messages_for(client, llm, question):
    """The messages the assistant sends for a question (system prompt, chunks, question)."""
    assistant = given()
    vector = assistant.embed(client, EMBED, [question])[0]
    chunks = [chunk for _, chunk in assistant.search(index(), vector)]
    return assistant.build_messages(question, chunks)


def script():
    return json.loads((module_dir() / "fake_llm.json").read_text())


def rule_text(name):
    rule = next(r for r in script()["rules"] if r["name"] == name)
    return rule["reply"]["text"]


def pairs():
    """The course's copy of pairs.jsonl (never the learner's, which they could change)."""
    with open(module_dir() / "starter" / "pairs.jsonl", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def cosines(client, texts_a, texts_b):
    assistant = given()
    vectors = [assistant.normalise(v) for v in assistant.embed(client, EMBED, texts_a + texts_b)]
    n = len(texts_a)
    return [sum(x * y for x, y in zip(vectors[i], vectors[n + i])) for i in range(n)]


def expected_tuning(client):
    """The pick on the dev pairs, and the held-out row at it: worked out here, the same way the
    lesson does, from the course's pairs."""
    data = pairs()
    dev = [p for p in data if p["split"] == "dev"]
    held = [p for p in data if p["split"] != "dev"]
    dev_scores = cosines(client, [p["a"] for p in dev], [p["b"] for p in dev])
    pick = None
    for t in THRESHOLDS:
        if not any(s >= t for s, p in zip(dev_scores, dev) if not p["same"]):
            pick = t
            break
    held_scores = cosines(client, [p["a"] for p in held], [p["b"] for p in held])
    same = [s for s, p in zip(held_scores, held) if p["same"]]
    row = {"threshold": pick, "hit_rate": sum(s >= pick for s in same) / len(same),
           "wrong_hits": sum(s >= pick for s, p in zip(held_scores, held) if not p["same"])}
    return pick, row


# ---------------------------------------------------------------------------------------------
# Waiting and "random" numbers the checks control


class Sleeps(list):
    """A sleep() that only writes the seconds down: `sleeps = Sleeps()`, pass `sleep=sleeps`."""

    def __call__(self, seconds):
        self.append(seconds)


class Rng:
    """A stand-in for the random module whose "random" number is always `fraction` (0 to 1)."""

    def __init__(self, fraction):
        self.fraction = fraction
        self.calls = 0

    def random(self):
        self.calls += 1
        return self.fraction

    def uniform(self, a, b):
        self.calls += 1
        return a + (b - a) * self.fraction


# ---------------------------------------------------------------------------------------------
# Loading the learner's file


def solution():
    """Load reliable.py fresh, with the course's assistant.py."""
    if httpx is None:
        fail("httpx isn't installed in the course's environment. In the terminal, in the course "
             "folder, run `uv sync`, then check again.", see=FAKE)
    given()
    module = load_solution(FILE)
    for name in GIVEN_NAMES:
        if not hasattr(module, name):
            fail(f"Your reliable.py has no {name}. It came with the starter file: keep it as it "
                 "was. (To see the starter, open modules/llm-reliability/starter/reliable.py.)",
                 see=GIVEN)
    return module


def source_of(module) -> str:
    path = getattr(module, "__file__", None)
    try:
        return open(path).read() if path else ""
    except OSError:
        return ""


def function_source(module, name) -> str:
    """The text of one top-level function in the learner's file, or "" if it isn't there."""
    m = re.search(rf"^def {name}\(.*?(?=^\S)", source_of(module) + "\n#", re.MULTILINE | re.DOTALL)
    return m.group(0) if m else ""


def get_function(module, name):
    func = getattr(module, name, None)
    if func is None or not callable(func):
        if re.search(rf"^[ \t]+def {name}\(", source_of(module), re.MULTILINE):
            fail(f"Your file has `def {name}(` but it's indented, so Python treats it as part of "
                 f"the code above it. Move `def {name}(` to the very left edge of the line.",
                 see=FUNCTIONS_SECTION)
        fail(f"I can't find a function called {name} in your file. Keep the `def {name}(...)` "
             "line from the starter file, spelled exactly like that.", see=FUNCTIONS_SECTION)
    return func


def constant(module, name, task, see):
    value = getattr(module, name, None)
    if value is None:
        fail(f"{name} is still None in your reliable.py: replace None with your value ({task}).",
             see=see)
    return value


# ---------------------------------------------------------------------------------------------
# Running the learner's code


@dataclass
class Run:
    what: str
    value: object = None
    error: BaseException | None = None
    printed: str = ""
    noted: str = ""
    requests: list = field(default_factory=list)

    @property
    def bodies(self):
        return [r["body"] or {} for r in self.requests]

    @property
    def chats(self):
        return [r for r in self.requests if r["path"].endswith("/chat/completions")]

    @property
    def embeddings(self):
        return [r for r in self.requests if r["path"].endswith("/embeddings")]


def raised_in(exc):
    """The name of the function an error actually came from (the innermost one)."""
    tb, name = exc.__traceback__, None
    while tb is not None:
        name = tb.tb_frame.f_code.co_name
        tb = tb.tb_next
    return name


def call_learner(run, func, *args, **kwargs):
    """func(*args, **kwargs) into run.value / run.error / run.printed. A function that isn't
    written yet is explained, naming its task."""
    out, err = io.StringIO(), io.StringIO()
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            run.value = func(*args, **kwargs)
    except NotImplementedError as exc:
        where = raised_in(exc) or ""
        task, see = OWNER.get(where, ("", PROJECT))
        fail(f"{run.what} uses {where}(), which isn't written yet. Replace its "
             f"`raise NotImplementedError` line with your code{' (' + task + ')' if task else ''}.",
             see=see)
    except FriendlyFailure:
        raise
    except Exception as exc:  # noqa: BLE001 - the learner's error, explained by the caller
        run.error = exc
    run.printed = out.getvalue().strip()
    run.noted = err.getvalue().strip()
    return run


def run_local(what, func, *args, **kwargs) -> Run:
    """Call a learner function that needs no model."""
    run = call_learner(Run(what=what), func, *args, **kwargs)
    if run.error is not None:
        explain_crash(run)
    return run


def run_with(llm, what, func, *args, explain=True, **kwargs) -> Run:
    """func(*args) on a fake model that's already running; run.requests are the requests this
    call sent."""
    before = len(llm.requests)
    run = call_learner(Run(what=what), func, *args, **kwargs)
    run.requests = list(llm.requests[before:])
    if explain and run.error is not None:
        explain_crash(run)
    expect_no_seed(run)
    return run


def expect_no_seed(run):
    for body in run.bodies:
        if isinstance(body, dict) and "seed" in body and "messages" in body:
            fail(f"{run.what} sent \"seed\" in a chat request. Gemini's OpenAI-compatible API "
                 "rejects it with a 400, so the same code would fail on a real model: leave it "
                 "out.", see=FAIL_WAYS)


def status_of(exc):
    return getattr(exc, "status", None)


def explain_crash(run):
    """Fail with the best explanation of an error the learner's code raised."""
    exc = run.error
    name = type(exc).__name__
    message = str(exc)
    head = f"{run.what} crashed with {name}: {message[:400]}\n"
    if name == "AssistantError":
        status = status_of(exc)
        if status == 401:
            fail(head + "The model API wants the key: use the client you were given, which "
                 "sends it, rather than making your own.", see=READING)
        if status == 404:
            fail(head + "The model API found no such page: send the request to "
                 "\"/chat/completions\" on the client you were given (it adds the base URL).",
                 see=READING)
        if status == 400:
            fail(head + "The model API refused the request: read its message above. Send "
                 "{\"model\": model, \"messages\": messages, ...} as JSON (json=..., not data=...).",
                 see=READING)
        fail(head + "The model API said no. Read its message above.", see=READING)
    if httpx is not None and isinstance(exc, httpx.HTTPStatusError):
        fail(head + "That's raise_for_status() at work. Here, look at response.status_code "
             "yourself: retry the statuses in RETRY_STATUSES, and raise AssistantError(status, "
             "message) for the others.", see=TASK1)
    if httpx is not None and isinstance(exc, httpx.TimeoutException):
        fail(head + "No answer came in time, and the error reached the caller. A timeout is "
             "worth another try: catch httpx.TransportError (timeouts and connection errors are "
             "both kinds of it) around client.post(...).", see=TIMEOUTS)
    if httpx is not None and isinstance(exc, httpx.TransportError):
        fail(head + "Nothing answered, and the error reached the caller. Catch "
             "httpx.TransportError around client.post(...), try again, and when the tries run "
             "out raise AssistantError(None, \"...\").", see=TASK1)
    if isinstance(exc, KeyError):
        key = exc.args[0] if exc.args else None
        if key in ("choices", "message", "content", "finish_reason"):
            fail(head + "A chat reply is a dictionary: reply[\"choices\"][0] holds "
                 "\"finish_reason\" and \"message\", and the text is "
                 "reply[\"choices\"][0][\"message\"][\"content\"].", see=EXACT)
        if key in ("a", "b", "same", "split"):
            fail(head + "Each pair is a dictionary with \"a\", \"b\", \"same\" and \"split\".",
                 see=TUNING)
        if key in ("vector", "question", "result"):
            fail(head + "Keep each entry as {\"vector\": ..., \"question\": ..., \"result\": ...}: "
                 "ask() reads entry[\"result\"] and entry[\"question\"].", see=TASK3)
        if key in ("prompt_tokens", "completion_tokens"):
            fail(head + "usage has \"prompt_tokens\" and \"completion_tokens\".", see=BUDGETS)
    if isinstance(exc, TypeError):
        if "unexpected keyword argument" in message or "positional argument" in message:
            fail(head + "Keep each def line as the starter has it: retry_after_seconds(value, "
                 "now=None), backoff_delay(attempt, rng=random), chat_with_retries(client, model, "
                 "messages, attempts=..., sleep=..., rng=..., **params), cache_key(model, "
                 "messages, params=None), chat_with_fallback(client, model, fallback, messages, "
                 "**options), stream_chat(client, model, messages, on_text=None, clock=...).",
                 see=FUNCTIONS_SECTION)
        if "NoneType" in message:
            fail(head + "Something is still None. Do your functions `return` their result, rather "
                 "than print it?", see=FUNCTIONS_SECTION)
        if "not JSON serializable" in message:
            fail(head + "json.dumps can only write dictionaries, lists, strings, numbers, True, "
                 "False and None.", see=EXACT)
        if "offset-naive and offset-aware" in message:
            fail(head + "One date has a timezone and the other hasn't. "
                 "email.utils.parsedate_to_datetime() gives an aware datetime for a GMT date; "
                 "use datetime.now(timezone.utc) for now.", see=RETRY_AFTER)
    if name == "OperationalError":
        fail(head + "SQLite didn't understand that. Use the table the starter makes: responses, "
             "with the columns key, reply and saved.", see=EXACT)
    if name == "InterfaceError" or "Error binding parameter" in message or "type 'dict' is not supported" in message:
        fail(head + "SQLite can store text but not a dictionary: save json.dumps(reply), and give "
             "back json.loads(...) of what you read.", see=EXACT)
    if isinstance(exc, ZeroDivisionError):
        fail(head + "Something divided by zero. Is a list empty?", see=PROJECT)
    if isinstance(exc, NameError):
        m = re.search(r"name '(\w+)' is not defined", message)
        missing = m.group(1) if m else ""
        fail(head + f"{missing} isn't defined. Keep the import lines at the top of the file as "
             "the starter has them, and write every function at the left edge.", see=PROJECT)
    fail(head + "Try the same call yourself: start the fake model (uv run course fake-llm "
         f"{SLUG}), then run `uv run python -i work/{SLUG}/reliable.py` and read the error from "
         "the bottom up.", see=READING)


# ---------------------------------------------------------------------------------------------
# Git: what's committed, and what's ignored


def tracked(path: str) -> bool:
    r = subprocess.run(["git", "ls-files", "--error-unmatch", path], cwd=work_root(),
                       capture_output=True, text=True)
    return r.returncode == 0


def ignored_by(path: str) -> str | None:
    """The .gitignore file whose rule ignores `path` (relative to the course folder), or None."""
    r = subprocess.run(["git", "check-ignore", "-v", "--no-index", path], cwd=work_root(),
                       capture_output=True, text=True)
    if r.returncode != 0 or not r.stdout.strip():
        return None
    source = r.stdout.split(":", 1)[0]
    rule = r.stdout.split("\t", 1)[0].split(":", 2)[-1]
    return source if not rule.startswith("!") else None


def committed_json(rel: str):
    r = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=work_root(), capture_output=True,
                       text=True)
    if r.returncode != 0:
        return None
    try:
        return json.loads(r.stdout)
    except ValueError:
        return ValueError


def work_path() -> Path:
    return work_dir()


def close(a, b, margin=1e-6):
    return isinstance(a, (int, float)) and not isinstance(a, bool) and math.isclose(a, b, abs_tol=margin)
