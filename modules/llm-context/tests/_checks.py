"""Shared helpers for this module's task checks (not a test file itself).

Every check that needs a model runs the course's fake model server (src/course/fake_llm.py, with
this module's fake_llm.json) on a free port, and calls the learner's functions with a client
that points at it. Nothing goes on the internet, and no real model is ever called. The server
records every request, so the checks judge what the learner's code actually SENT.

The checks replace the learner's now() with one that gives a new, planted time at each call, so
they can see exactly where the time goes in each request.
"""

from __future__ import annotations

import contextlib
import io
import json
import re
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from course.testing import FriendlyFailure, fail, fake_llm, load_solution, module_dir

try:
    import httpx
except ImportError:  # explained by solution(), so every check says the same useful thing
    httpx = None

try:
    from course.tokenizer import count_tokens
except ImportError:  # pragma: no cover - the llm group is a default group
    count_tokens = None

FILE = "chat.py"
SLUG = "llm-context"
KEY = "course-test-key"
MODEL = "course-model"
REQUEST_LIMIT = 30  # more model requests than any check needs: something is running away

# Lesson anchors
WHAT = "lesson.md#what-context-engineering-is"
FAKE = "lesson.md#start-the-fake-model"
ENV = "lesson.md#your-env-file"
COUNTING = "lesson.md#counting-a-requests-tokens"
TRIMMING = "lesson.md#dropping-the-oldest-turns"
SUMMARIES = "lesson.md#summarising-instead-of-forgetting"
WHEN = "lesson.md#when-to-compact"
MEMORY = "lesson.md#remembering-across-sessions"
EXTRACT = "lesson.md#extracting-facts-with-structured-output"
CACHING = "lesson.md#prompt-caching"
FRIENDLY = "lesson.md#cache-friendly-requests"
READ_CACHED = "lesson.md#reading-cached-tokens"
SAVES = "lesson.md#what-caching-saves"
FUNCTIONS_SECTION = "lesson.md#functions"
TRY = "lesson.md#try-your-function"
READING = "lesson.md#reading-an-error"
PROJECT = "lesson.md#your-project"

TASK1 = "lesson.md#task-1-keep-a-conversation-inside-a-token-budget"
TASK2 = "lesson.md#task-2-summarise-old-turns"
TASK3 = "lesson.md#task-3-remember-facts-across-sessions"
TASK4 = "lesson.md#task-4-use-prompt-caching"
TASK5 = "lesson.md#task-5-run-it-on-a-real-model"
TASK6 = "lesson.md#task-6-measure-what-it-saves"

# What the fake model answers (modules/llm-context/fake_llm.json).
HELLO_ANSWER = "Nice to meet you, Ada! An hour every evening adds up fast."
APP_ANSWER = ("Start small: keep each run's minutes in a dictionary, with the day as the key. Then "
              "find the fastest one.")
CRASH_ANSWER = ("fastest holds a day's name, so runs[day] < fastest compares minutes with text. "
                "Compare with runs[fastest] instead.")
KNOWS_NAME = "You're Ada, and you're building an app that tracks your running times."
FORGOT_NAME = ("Sorry, I don't know: you haven't told me your name, or that part of our chat is "
               "gone.")
REMEMBERS = ("You're Ada! You learn Python for about an hour each evening, and you're building an "
             "app that tracks your running times.")
SUMMARY_ADA = ("Ada is learning Python for about an hour each evening, after work. She wants to "
               "build a small app that tracks her running times, and Sam suggested keeping each "
               "run in a dictionary.")
SUMMARY_AGAIN = ("Ada is learning Python in the evenings and is building an app that tracks her "
                 "running times. She fixed her first TypeError with Sam's help, and then chatted "
                 "about what to do next.")
ADA_FACTS = ["The user's name is Ada.", "Ada learns Python for about an hour each evening, after work.",
             "Ada is building a small app that tracks her running times."]
SUMMARISER = "You summarise chats for Sam"
NOTE_TAKER = "You keep Sam's notes"

# The planted times the checks' now() gives, one per call.
STAMPS = [f"Mon 04 Jan 2027 09:{minute:02d}" for minute in range(10, 60)]

# Which task each piece of the learner's file belongs to, for "not written yet" messages.
OWNER = {
    "count": ("Task 1", TASK1), "trim": ("Task 1", TASK1), "send": ("Task 1", TASK1),
    "summarise": ("Task 2", TASK2), "remember": ("Task 3", TASK3),
    "load_memory": ("Task 3", TASK3), "cached_tokens": ("Task 4", TASK4),
    "saving": ("Task 6", TASK6),
}
GIVEN = ("ChatError", "connect", "chat", "now", "new_session", "transcript", "facts_question",
         "SYSTEM", "MEMORY_HEADING", "SUMMARY_HEADING", "SUMMARY_PROMPT", "FACTS_PROMPT",
         "BUDGET", "build_messages", "DEMO_FIRST", "DEMO_SECOND")


# ---------------------------------------------------------------------------------------------
# Loading the learner's file


def solution():
    """Load chat.py fresh, explaining a missing package clearly."""
    if httpx is None or count_tokens is None:
        fail("A package the course needs isn't installed. In the terminal, in the course folder, "
             "run `uv sync`, then check again.", see=FAKE)
    try:
        module = load_solution(FILE)
    except FriendlyFailure as failure:
        m = re.search(r"No module named '([\w.]+)'", failure.friendly)
        if m:
            fail(f"Your file crashed while loading: No module named '{m.group(1)}'. In the course "
                 "folder run `uv sync`, and run your code with `uv run python ...`.", see=FAKE)
        raise
    for name in GIVEN:
        if not hasattr(module, name):
            fail(f"Your chat.py has no {name}. It came with the starter file. Open "
                 f"modules/llm-context/starter/chat.py, find `{name}`, and copy just that part "
                 "back. Don't copy the whole file: it would erase your code.", see=PROJECT)
    return module


def source_of(module) -> str:
    path = getattr(module, "__file__", None)
    try:
        return open(path).read() if path else ""
    except OSError:
        return ""


def get_function(module, name):
    func = getattr(module, name, None)
    if func is None:
        if re.search(rf"^[ \t]+def {name}\(", source_of(module), re.MULTILINE):
            fail(f"Your file has `def {name}(` but it's indented, so Python treats it as part of the "
                 f"code above it. Move `def {name}(` to the very left edge of the line.",
                 see=FUNCTIONS_SECTION)
        fail(f"I can't find a function called {name} in your file. Keep the `def {name}(...)` line "
             "from the starter file, spelled exactly like that.", see=FUNCTIONS_SECTION)
    return func


def raised_in(exc):
    """The name of the function an error actually came from (the innermost one)."""
    tb, name = exc.__traceback__, None
    while tb is not None:
        name = tb.tb_frame.f_code.co_name
        tb = tb.tb_next
    return name


def call_learner(what, func, *args, **kwargs):
    """func(*args, **kwargs) -> (value, error). A NotImplementedError is explained at once."""
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            return func(*args, **kwargs), None
    except NotImplementedError as exc:
        where = raised_in(exc) or ""
        task, see = OWNER.get(where, ("", PROJECT))
        fail(f"{what} uses {where}(), which isn't written yet. Replace its `raise "
             f"NotImplementedError` line with your code{' (' + task + ')' if task else ''}.", see=see)
    except FriendlyFailure:
        raise
    except Exception as exc:  # noqa: BLE001 - the learner's error, explained by the caller
        return None, exc


# ---------------------------------------------------------------------------------------------
# Messages


def system(content):
    return {"role": "system", "content": content}


def user(content):
    return {"role": "user", "content": content}


def assistant(content):
    return {"role": "assistant", "content": content}


def tokens(messages):
    return sum(count_tokens(m.get("content") or "") for m in messages if isinstance(m, dict))


def roles(messages):
    return [m.get("role") if isinstance(m, dict) else type(m).__name__ for m in messages]


def show(messages, width=40):
    """Messages, short: [system, user 'Hi! I'm Ada...', ...]."""
    out = []
    for m in messages:
        if not isinstance(m, dict):
            out.append(repr(m)[:width])
            continue
        text = str(m.get("content"))
        out.append(f"{m.get('role')} {text[:width]!r}" + ("..." if len(text) > width else ""))
    return "[" + ", ".join(out) + "]"


# ---------------------------------------------------------------------------------------------
# Running the learner's code against the fake model


class Runaway(Exception):
    """Raised by the checks' own client when the learner's code won't stop sending."""


def client_for(llm, sent):
    def counter(request):
        sent.append(request)
        if len(sent) > REQUEST_LIMIT:
            raise Runaway()

    return httpx.Client(base_url=llm.base_url, timeout=10, event_hooks={"request": [counter]},
                        headers={"Authorization": f"Bearer {KEY}"})


def plant_stamps(module):
    """Give the learner's file a now() that says a new time at each call."""
    stamps = iter(STAMPS)
    module.now = lambda: next(stamps)


@dataclass
class Run:
    what: str
    answers: list = field(default_factory=list)
    error: BaseException | None = None
    requests: list = field(default_factory=list)
    session: dict | None = None
    turns: list = field(default_factory=list)  # (text, index of its first request) per send

    @property
    def bodies(self):
        return [r["body"] or {} for r in self.requests]

    def kind(self, i):
        return kind_of(self.bodies[i])

    def chats(self):
        """The indexes of the chat requests (not summaries, not facts)."""
        return [i for i in range(len(self.requests)) if self.kind(i) == "chat"]

    def summaries(self):
        return [i for i in range(len(self.requests)) if self.kind(i) == "summary"]


def system_text(body):
    messages = body.get("messages") or []
    if messages and isinstance(messages[0], dict) and messages[0].get("role") == "system":
        return str(messages[0].get("content") or "")
    return ""


def kind_of(body):
    text = system_text(body)
    last = user_text(body)
    if SUMMARISER in text or last.startswith(("user: ", "Summary so far")) or "\nassistant: " in last:
        return "summary"  # the summariser's prompt, or a transcript to summarise
    if NOTE_TAKER in text or body.get("response_format"):
        return "facts"
    return "chat"


def run_chat(module, texts, budget, session=None, what=None) -> Run:
    """send() each text in turn, in one session, against a fresh fake model. Stops at an error."""
    send = get_function(module, "send")
    session = module.new_session() if session is None else session
    plant_stamps(module)
    run = Run(what=what or f"send(client, model, session, ..., budget={budget})", session=session)
    sent = []
    with fake_llm(api_key=KEY) as llm, client_for(llm, sent) as client:
        for text in texts:
            run.turns.append((text, len(llm.model_requests)))
            first = text.splitlines()[0]
            run.what = f"send(client, model, session, {first[:50]!r}{'...' if len(text) > 50 else ''}, budget={budget})"
            answer, run.error = call_learner(run.what, send, client, MODEL, session, text, budget)
            run.answers.append(answer)
            if run.error is not None:
                break
        run.requests = list(llm.model_requests)
    return run


def api_said(exc):
    """The model API's status and message, when chat() raised a ChatError for an error status."""
    m = re.match(r"the model API answered (\d+): (.*)", str(exc), re.DOTALL)
    if not m:
        return None, None
    try:
        message = json.loads(m.group(2))["error"]["message"]
    except (ValueError, KeyError, TypeError):
        message = m.group(2)
    return int(m.group(1)), message


def explain_crash(module, what, exc):
    """Fail with the best explanation of an error the learner's code raised by accident."""
    message = str(exc)
    head = f"{what} crashed with {type(exc).__name__}: {message[:500]}\n"
    if isinstance(exc, Runaway):
        fail(f"{what} sent more than {REQUEST_LIMIT} requests to the model, so the check stopped "
             "it. Each send() should make one chat request, plus one summary request when the "
             "conversation goes over the budget.", see=WHEN)
    if isinstance(exc, getattr(module, "ChatError", ())):
        status, said = api_said(exc)
        if status == 400 and "content" in str(said):
            fail(head + "A message you sent has no content the API accepts. Every message is "
                 "{\"role\": ..., \"content\": \"some text\"}: append the answer's text, "
                 "response[\"choices\"][0][\"message\"][\"content\"].", see=TASK1)
        if status == 400:
            fail(head + "The model API refused the request. Its message above says why.",
                 see=READING)
        if status is not None:
            fail(head + "The model API said no. Read its message above.", see=READING)
    if type(exc).__name__ == "ValidationError":
        fail(head + "The model's reply didn't fit your Facts model. Did you send the schema as "
             "response_format? Without it, the model answers in plain words, not JSON: "
             "chat(client, model, messages, FACTS_FORMAT).", see=EXTRACT)
    if isinstance(exc, KeyError):
        key = exc.args[0] if exc.args else None
        if key in ("choices", "message", "content"):
            fail(head + "chat() gives back the whole reply. The text is "
                 "response[\"choices\"][0][\"message\"][\"content\"].", see=TASK1)
        if key in ("history", "summary", "memory", "usage"):
            fail(head + f"Your session has no {key!r}. Make sessions with new_session(), which "
                 "gives {\"memory\": [...], \"summary\": \"\", \"history\": [], \"usage\": []}.",
                 see=PROJECT)
        if key == "role" or key == 0:
            fail(head + "Messages are dictionaries like {\"role\": \"user\", \"content\": ...}, "
                 "and trim() takes the whole list, system prompt first.", see=TRIMMING)
    if isinstance(exc, TypeError):
        if "cannot unpack" in message or "not enough values to unpack" in message:
            fail(head + "trim() should give back TWO lists, the kept messages and the dropped "
                 "ones: return system + rest, dropped. Then kept, dropped = trim(...).",
                 see=TRIMMING)
        if "argument 'text'" in message or "expected str" in message or "'NoneType'" in message:
            fail(head + "A message's content isn't text. If the model's content is None (real "
                 "models do that sometimes), use or \"\": "
                 "response[\"choices\"][0][\"message\"][\"content\"] or \"\".", see=TASK1)
        if "not subscriptable" in message and "method" in message:
            fail(head + "Call the function with brackets: build_messages(session), not "
                 "build_messages[...] or build_messages.", see=FUNCTIONS_SECTION)
        if "unexpected keyword argument" in message or "positional argument" in message:
            fail(head + "Keep the def lines as the starter has them: "
                 "send(client, model, session, text, budget=BUDGET).", see=FUNCTIONS_SECTION)
        if "is not JSON serializable" in message:
            fail(head + "Something you put in a request or a file can't be turned into JSON. "
                 "Save the facts as a list of strings: json.dumps(facts), where facts is "
                 "Facts...(...).facts.", see=EXTRACT)
    if isinstance(exc, NameError):
        m = re.search(r"name '(\w+)' is not defined", message)
        name = m.group(1) if m else ""
        if name in ("Facts", "FACTS_FORMAT"):
            fail(head + f"There's no {name} in your file yet: Task 3 asks you to write it, at the "
                 "left edge, under the # Task 3 comment.", see=EXTRACT)
        if name in ("json", "httpx", "BaseModel", "ConfigDict", "Path", "count_tokens"):
            fail(head + f"Keep the import lines at the top of the file, as the starter has them: "
                 f"{name} comes from there.", see=PROJECT)
    if isinstance(exc, AttributeError):
        m = re.search(r"'(\w+)' object has no attribute '(\w+)'", message)
        if m and m.group(1) == "dict":
            fail(head + f"Messages, sessions and replies are dictionaries: use square brackets, "
                 f"[\"{m.group(2)}\"], not a dot.", see=FUNCTIONS_SECTION)
    if isinstance(exc, (FileNotFoundError, PermissionError)):
        fail(head + "Write the memory file at the path you're given, the path parameter, and "
             "read it from there too.", see=MEMORY)
    if httpx is not None and isinstance(exc, httpx.HTTPError):
        fail(head + "Send every request through chat(client, model, messages), with the client "
             "you were given.", see=TASK1)
    fail(head + "Try the same thing yourself: start the fake model (uv run course fake-llm "
         "llm-context), then `uv run python -i work/llm-context/chat.py`, and read the error from "
         "the bottom up.", see=READING)


def expect_ran(module, run):
    if run.error is not None:
        explain_crash(module, run.what, run.error)


def call_pure(module, name, *args, shown=None):
    """A function that needs no model: (value). Crashes are explained."""
    func = get_function(module, name)
    what = f"{name}({shown})" if shown else f"{name}(...)"
    value, error = call_learner(what, func, *args)
    if error is not None:
        explain_crash(module, what, error)
    return value


def call_with_model(module, name, *args, what=None):
    """name(client, MODEL, *args) on a fresh fake: (value, requests). Crashes are explained."""
    func = get_function(module, name)
    what = what or f"{name}(client, model, ...)"
    sent = []
    with fake_llm(api_key=KEY) as llm, client_for(llm, sent) as client:
        value, error = call_learner(what, func, client, MODEL, *args)
        requests = list(llm.model_requests)
    if error is not None:
        explain_crash(module, what, error)
    return value, requests


def temp_path():
    """A fresh path for a memory file, in a folder of its own (never the learner's)."""
    return Path(tempfile.mkdtemp(prefix="llm-context-check-")) / "memory.json"


# ---------------------------------------------------------------------------------------------
# A conversation for trim(): every message's tokens are known


CONVERSATION = [
    system("You are Sam, a friendly study buddy."),
    user("Hi! I'm Ada, and I'm learning Python."),
    assistant("Nice to meet you, Ada!"),
    user("What is a dictionary?"),
    assistant("A dictionary maps keys to values, like a phone book maps names to numbers."),
    user("How do I add a key?"),
    assistant("Assign to it: ages[\"Ada\"] = 36."),
    user("And how do I remove one?"),
]


def check_trim_result(module, messages, budget, got, see=TASK1):
    """got is what trim(messages, budget) gave back: check it fully."""
    what = f"trim(messages, {budget})"
    if isinstance(got, list):
        fail(f"{what} gave back one list. Give back two, the kept messages and the dropped ones: "
             "return system + rest, dropped.", see=TRIMMING)
    if not isinstance(got, tuple) or len(got) != 2:
        fail(f"{what} gave back {got!r:.150}. Give back two lists, the kept messages and the "
             "dropped ones: return system + rest, dropped.", see=TRIMMING)
    kept, dropped = got
    if not isinstance(kept, list) or not isinstance(dropped, list):
        fail(f"{what} gave back a {type(kept).__name__} and a {type(dropped).__name__}. Give back "
             "two lists: return system + rest, dropped.", see=TRIMMING)
    if not kept or kept[0] != messages[0]:
        fail(f"{what} kept {show(kept)}. The system prompt holds Sam's instructions: always keep "
             "it, first.", see=TRIMMING)
    if kept[-1] != messages[-1]:
        fail(f"{what} kept {show(kept)}. Always keep the newest message: it's the question the "
             "model must answer now.", see=TRIMMING)
    if sorted(map(json.dumps, kept + dropped)) != sorted(map(json.dumps, messages)):
        fail(f"{what} gave back {show(kept)} and {show(dropped)}. Between them, they should hold "
             "every message you were given, each once: what you kept, and what you dropped.",
             see=TRIMMING)
    rest = messages[1:]
    n = len(dropped)
    if dropped != rest[:n]:
        fail(f"{what} dropped {show(dropped)}. Drop the OLDEST turns, in order: the first user "
             "message after the system prompt, then its answer, and so on.", see=TRIMMING)
    if len(kept) > 1 and kept[1].get("role") != "user":
        fail(f"{what} kept {show(kept)}: after the system prompt comes an answer whose question "
             "you dropped. Drop whole turns, a user message AND the answer after it: "
             "dropped += rest[:2], then rest = rest[2:].", see=TRIMMING)
    if tokens(kept) > budget and len(kept) > 2:
        fail(f"{what} kept {show(kept)}, which is {tokens(kept)} tokens: more than the budget of "
             f"{budget}. Keep dropping the oldest turn while it's over the budget.", see=TRIMMING)
    if dropped and tokens(kept) + tokens(dropped[-2:]) <= budget:
        fail(f"{what} dropped one turn too many: with {show(dropped[-2:])} back in, it's "
             f"{tokens(kept) + tokens(dropped[-2:])} tokens, which still fits in {budget}. Stop as "
             "soon as it fits: while ... count(system + rest) > budget. (A request that is exactly "
             "the budget fits.)", see=TRIMMING)
    return kept, dropped


# ---------------------------------------------------------------------------------------------
# send(): what each chat request held


def strip_stamp(content):
    """A user message's text without the time Task 4 puts in front: '[...] text' -> 'text'."""
    return re.sub(r"^\[[^\]]*\]\s*", "", content) if isinstance(content, str) else content


STAMP_FIRST = ("Fix the time stamp in the user message first (Task 4 step 2): put it in the "
               "message you append to session[\"history\"], "
               "session[\"history\"].append({\"role\": \"user\", \"content\": "
               "f\"[{now()}] {text}\"}), not only in the request you send. Then each request "
               "sends the same text as the one before.")


def only_stamps_differ(a, b):
    """Two lists of messages that differ, but only in the time stamp at the front of a message."""
    if not isinstance(a, list) or not isinstance(b, list) or a == b or len(a) != len(b):
        return False
    pairs = [(x, y) for x, y in zip(a, b) if x != y]
    return all(isinstance(x, dict) and isinstance(y, dict) and x.get("role") == y.get("role")
               and strip_stamp(x.get("content")) == strip_stamp(y.get("content")) for x, y in pairs)


def expect_answers(module, run, want, see):
    """send() worked, and gave back the model's answers (want: one per text, None = any)."""
    expect_ran(module, run)
    if not run.requests:
        fail(f"{run.what} didn't send anything to the model the checks gave it. Call "
             "chat(client, model, messages) with the client you were given.", see=TASK1)
    for (text, _), got, wanted in zip(run.turns, run.answers, want):
        if got is None:
            fail(f"{run.what} gave back None. Give back Sam's answer, as text: return answer.",
                 see=FUNCTIONS_SECTION)
        if isinstance(got, dict):
            fail(f"{run.what} gave back the whole reply, {json.dumps(got)[:150]}. Give back only "
                 "its text: response[\"choices\"][0][\"message\"][\"content\"].", see=TASK1)
        if wanted is not None and got != wanted:
            fail(f"send(client, model, session, {text.splitlines()[0][:60]!r}, ...) gave back "
                 f"{str(got)[:150]!r}, but the model answered {wanted!r}. Give back the text of "
                 "the reply to THIS request.", see=TASK1)


def expect_chat_requests_well_formed(run, budget, texts):
    """Each chat request: the system prompt first, then whole turns, ending with this turn's text,
    inside the budget. The conversation so far is sent each time."""
    chats = run.chats()
    if len(chats) != len(texts):
        fail(f"{run.what}: {len(texts)} call(s) of send() made {len(chats)} chat request(s). Each "
             "send() asks the model once: chat(client, model, messages).", see=TASK1)
    for n, (i, text) in enumerate(zip(chats, texts)):
        messages = run.bodies[i].get("messages") or []
        shown = text.splitlines()[0][:50]
        if not messages or not isinstance(messages[0], dict) or messages[0].get("role") != "system":
            fail(f"{run.what}: the request for {shown!r} was {show(messages)}. It must start with "
                 "the system prompt: messages = build_messages(session).", see=TRIMMING)
        if not str(messages[0].get("content")).startswith(SYSTEM_START):
            fail(f"{run.what}: the request for {shown!r} starts with the system message "
                 f"{str(messages[0].get('content'))[:80]!r}, but it should start with SYSTEM, Sam's "
                 "instructions, as build_messages() builds it.", see=TRIMMING)
        last = messages[-1] if messages else {}
        if last.get("role") != "user" or strip_stamp(last.get("content")) != text:
            fail(f"{run.what}: the request for {shown!r} ended with {show(messages[-1:], 60)}. "
                 "Append the user's message to session[\"history\"] first, then build the "
                 "messages: they end with it.", see=TASK1)
        summary = (run.session or {}).get("summary")
        if (len(messages) > 2 and messages[1].get("role") != "user" and summary
                and summary in str(messages[1].get("content"))):
            fail(f"{run.what}: the summary went into the conversation as a message: "
                 f"{show(messages)}. Put it in the system message, after SYSTEM, in "
                 "build_messages(): it's background for the model, not something anyone said.",
                 see=SUMMARIES)
        if len(messages) > 2 and messages[1].get("role") != "user":
            fail(f"{run.what}: the request for {shown!r} was {show(messages)}. After the system "
                 "prompt comes a user message: trim() drops whole turns.", see=TRIMMING)
        compacted = "Summary of the conversation so far:" in str(messages[0].get("content"))
        unstamped = [dict(m, content=strip_stamp(m.get("content"))) for m in messages
                     if isinstance(m, dict)]
        # Evidence the stamps were added after counting: an earlier user message has none while
        # the newest has one, or the earlier messages were stamped again for this request.
        users = [m for m in messages[1:] if isinstance(m, dict) and m.get("role") == "user"]
        stamped = [strip_stamp(m.get("content")) != m.get("content") for m in users]
        previous = run.bodies[chats[n - 1]].get("messages") or [] if n else []
        restamped = only_stamps_differ(previous, messages[:len(previous)])
        if (tokens(messages) > budget >= tokens(unstamped) and len(messages) > 2 and not compacted
                and ((stamped and stamped[-1] and not all(stamped)) or restamped)):
            fail(f"{run.what}: the request for {shown!r} held {tokens(messages)} tokens, more than "
                 f"the budget of {budget}, only because of the time stamps: your code counted the "
                 f"messages before the time was in them. {STAMP_FIRST}", see=TASK4)
        if tokens(messages) > budget and len(messages) > 2 and not compacted:
            fail(f"{run.what}: the request for {shown!r} held {tokens(messages)} tokens, more than "
                 f"the budget of {budget}: {show(messages)}. When count(messages) > budget, trim "
                 "the messages, and send the trimmed ones.", see=TRIMMING)
        if n == 1 and len(messages) < 4 and not run.summaries():
            fail(f"{run.what}: the second request was {show(messages)}, without the first turn. "
                 "The model remembers nothing between requests: keep every turn in "
                 "session[\"history\"], the user's message AND the answer, and send them all.",
                 see=TASK1)


def expect_history_matches(run):
    """session["history"] is the turns the last request sent, plus the answer."""
    chats = run.chats()
    if not chats or run.session is None:
        return
    sent = (run.bodies[chats[-1]].get("messages") or [])[1:]
    history = run.session.get("history")
    want = sent + [{"role": "assistant", "content": run.answers[-1]}]
    if not isinstance(history, list):
        fail(f"{run.what}: session[\"history\"] is {history!r:.100}. It's the list of turns.",
             see=TASK1)
    if history == sent:
        fail(f"{run.what}: session[\"history\"] doesn't have Sam's last answer. After the reply, "
             "append it: session[\"history\"].append({\"role\": \"assistant\", \"content\": "
             "answer}).", see=TASK1)
    if only_stamps_differ(history, want):
        fail(f"{run.what}: after the last turn, session[\"history\"] holds the user's messages "
             f"without the time the request sent with them. {STAMP_FIRST}", see=TASK4)
    if history != want:
        fail(f"{run.what}: after the last turn, session[\"history\"] is {show(history)}, but the "
             f"last request sent {show(sent)}, then the answer came back. When you trim, keep the "
             "trimmed turns in the session: session[\"history\"] = kept[1:] (everything but the "
             "system prompt). Otherwise the next request starts from the untrimmed history.",
             see=TASK1)


SYSTEM_START = "You are Sam, a friendly study buddy"


def reply_text(rule):
    """The text the fake model's rule `rule` answers with (from this module's fake_llm.json)."""
    script = json.loads((module_dir() / "fake_llm.json").read_text())
    for r in script["rules"]:
        if r["name"] == rule:
            return r["reply"].get("text")
    return script["default"].get("text") if rule == "default" else None


def user_text(body):
    """The last user message of a request, as text."""
    for m in reversed(body.get("messages") or []):
        if isinstance(m, dict) and m.get("role") == "user":
            return str(m.get("content"))
    return ""


def expect_summarised_when_over(module, run, budget):
    """Each summary request came when the conversation went over the budget, held the turns that
    were dropped, and its text went into the next chat request's system prompt."""
    expect_ran(module, run)
    chats = run.chats()
    if not run.summaries():
        fail(f"{run.what}: the conversation went over the budget of {budget} tokens, but your code "
             "never asked the model for a summary. When count(messages) > budget: "
             "kept, dropped = trim(messages, budget // 2), then session[\"summary\"] = "
             "summarise(client, model, session[\"summary\"], dropped).", see=SUMMARIES)
    for i in run.summaries():
        before = [c for c in chats if c < i]
        after = [c for c in chats if c > i]
        if not after:
            fail(f"{run.what}: after asking for a summary, your code sent no chat request. Ask the "
                 "model for the answer after you compact.", see=SUMMARIES)
        old = run.bodies[before[-1]].get("messages") or [] if before else []
        new = run.bodies[after[0]].get("messages") or []
        # The request this turn would have sent without a summary: the last one, its answer, and
        # the new message. A summary is only due when that is over the budget.
        due = old + [assistant(run.answers[len(before) - 1])] + new[-1:] if before else []
        if not before or tokens(due) <= budget:
            fail(f"{run.what}: your code asked for a summary at turn {len(before) + 1}, while the "
                 f"conversation was still inside the budget of {budget} tokens. Summarise only "
                 "when count(messages) > budget.", see=WHEN)
        gone = [m for m in old[1:] if m not in new]
        asked = user_text(run.bodies[i])
        missing = [m for m in gone if str(m.get("content")) not in asked]
        if missing and all(strip_stamp(str(m.get("content"))) != str(m.get("content"))
                           and strip_stamp(str(m.get("content"))) in asked for m in missing):
            fail(f"{run.what}: the summary request held the dropped turns without the time that "
                 f"was sent with them: {show(missing)}. {STAMP_FIRST}", see=TASK4)
        if missing:
            fail(f"{run.what}: the summary request didn't hold the turns that were dropped: "
                 f"{show(missing)} isn't in it. Send the dropped messages, as text, in its user "
                 "message: transcript(dropped).", see=SUMMARIES)
        summary = reply_text(run.requests[i]["rule"])
        sys_text = system_text(run.bodies[after[0]])
        if summary and summary not in sys_text:
            if any(summary in str(m.get("content")) for m in new[1:]):
                fail(f"{run.what}: the summary went into the conversation as a message. Put it in "
                     "the system message, after SYSTEM, in build_messages(): it's background for "
                     "the model, not something anyone said.", see=SUMMARIES)
            fail(f"{run.what}: after the summary request, the next request's system message was "
                 f"{sys_text[:120]!r}..., without the summary the model wrote. Keep it, "
                 "session[\"summary\"] = summarise(...), and add it in build_messages(): "
                 "SUMMARY_HEADING, then the summary.", see=SUMMARIES)
        if any(m in new for m in gone):
            fail(f"{run.what}: after the summary, the next request still held turns that the "
                 "summary replaced. Keep only the turns you kept: session[\"history\"] = "
                 "kept[1:], then build the messages again.", see=SUMMARIES)
        kept = count_tokens(system_text(run.bodies[before[-1]])) + tokens(new[1:])
        if len(new) > 2 and kept > budget // 2:
            fail(f"{run.what}: after the summary, the turns you kept are "
                 f"{tokens(new[1:])} tokens. Trim to HALF the budget when you compact, "
                 "trim(messages, budget // 2), so the next turns have room before the next summary. "
                 "Otherwise you summarise again on almost every turn.", see=WHEN)

