"""Shared helpers for this module's task checks (not a test file itself).

The checks search the lessons with the course's own copy of the given index
(modules/llm-rag/starter/index.py), built once per check run: the embedding model is real, so
retrieval is real. Every model call goes to the course's fake model server
(src/course/fake_llm.py, with this module's fake_llm.json) on a free port: nothing goes on the
internet. The server records every request, so the checks judge what the learner's code SENT.

Scores from a real embedding model differ in their last digits from one CPU to another, so
the checks compare rankings and use margins, never exact scores.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import re
import sys
from dataclasses import dataclass, field

from course.testing import FriendlyFailure, fail, fake_llm, load_solution, module_dir

try:
    import httpx
except ImportError:  # explained by solution(), so every check says the same useful thing
    httpx = None

FILE = "bot.py"
KEY = "course-test-key"
MODEL = "course-model"

# Lesson anchors
WHAT = "lesson.md#what-rag-is"
LONG = "lesson.md#rag-or-a-long-context"
FAKE = "lesson.md#start-the-fake-model"
ENV = "lesson.md#your-env-file"
GIVEN_INDEX = "lesson.md#the-index-youre-given"
RETRIEVING = "lesson.md#retrieving-the-top-chunks"
PROMPT = "lesson.md#putting-the-chunks-in-the-prompt"
ASKING = "lesson.md#asking-the-model"
CITING = "lesson.md#citing-sources"
WEAK = "lesson.md#when-retrieval-is-weak"
INJECTION = "lesson.md#prompt-injection-through-retrieved-text"
FUNCTIONS_SECTION = "lesson.md#functions"
TRY = "lesson.md#try-your-function"
READING = "lesson.md#reading-an-error"
PROJECT = "lesson.md#your-project"

TASK1 = "lesson.md#task-1-retrieve-the-top-chunks-for-a-question"
TASK2 = "lesson.md#task-2-answer-from-them"
TASK3 = "lesson.md#task-3-cite-sources"
TASK4 = "lesson.md#task-4-run-it-on-a-real-model"
TASK5 = "lesson.md#task-5-say-i-dont-know-when-retrieval-is-weak"

# The questions, and what the fake model answers when the right chunk is in the prompt
# (modules/llm-rag/fake_llm.json).
UNDO = "How do I undo my last commit?"
UNDO_ANSWER = ("Run `git reset --soft HEAD~1`: it undoes your last commit and keeps its changes "
               "staged [git-undo#8]. If you've already pushed it, use `git revert <hash>` instead, "
               "which adds a new commit that reverses it [git-undo#8, git-undo#9].")
UNDO_MEMORY = "Run `git reset --soft HEAD~1` to undo the last commit and keep your changes."
KEYERROR = "What does a KeyError mean?"
KEYERROR_ANSWER = ("A KeyError means the key isn't in the dictionary, like `{\"a\": 1}[\"b\"]` "
                   "[python-errors#6]. To avoid it, check with `in` first, or use `.get()` "
                   "[python-errors#5].")
STATUS = "What does git status show?"
REBASE = "How do I rebase my branch onto main?"
REBASE_ANSWER = ("I don't know: the lessons I was given only say that you finish a rebase with "
                 "`git rebase --continue` [git-conflicts#6], not how to start one.")
PASTA = "What's a good recipe for pasta?"
PASTA_ANSWER = "I don't know: the lessons are about Git and Python, not cooking."

# Hand-picked chunks for the checks of Tasks 2 and 3, with made-up scores: no embedding needed.
UNDO_CHUNKS = [("git-undo#8", 0.80), ("git-undo#9", 0.77), ("git-commits#6", 0.77),
               ("git-undo#17", 0.77)]
KEYERROR_CHUNKS = [("python-errors#6", 0.78), ("python-errors#13", 0.74),
                   ("python-errors#27", 0.73), ("python-errors#7", 0.73)]

# Optional Task 5: the questions to tune on (a copy of EXAMPLES in the starter's bot.py, which a
# learner may change). True means the lessons answer it.
EXAMPLES = [
    ("How do I undo my last commit?", True),
    ("What does a KeyError mean?", True),
    ("What does git status show?", True),
    ("How do I make a new branch?", True),
    ("What's a good recipe for pasta?", False),
    ("How do I deploy a website?", False),
    ("How do I train a neural network?", False),
    ("What is the capital of France?", False),
]

CHUNK_KEYS = ("id", "lesson", "title", "track", "text")
CITATION = re.compile(r"[a-z0-9-]+#\d+")

# Which task each function belongs to, for "not written yet" messages.
OWNER = {"retrieve": ("Task 1", TASK1), "build_messages": ("Task 2", TASK2),
         "answer": ("Task 2", TASK2), "cite": ("Task 3", TASK3), "ask": ("Task 3", TASK3)}
NAMES = {
    "SYSTEM": ("Task 2", TASK2, "your system prompt, as text"),
    "MIN_SCORE": ("Task 5", TASK5, "a number: the lowest top score worth asking the model about"),
}
GIVEN = ("BotError", "chat", "connect", "search", "K", "NO_ANSWER", "show")


# ---------------------------------------------------------------------------------------------
# The given index: the course's own copy, built once per check run


_given = None
_index = None


def given():
    """The course's copy of index.py, registered as `index`, so the learner's
    `from index import ...` gets it too: the checks never depend on edits to index.py."""
    global _given
    if _given is None:
        path = module_dir() / "starter" / "index.py"
        spec = importlib.util.spec_from_file_location("index", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        # It sits in modules/llm-rag/starter/, not work/llm-rag/: point it at the course's corpus.
        module.CORPUS = module_dir().parent.parent / "data" / "course-lessons.jsonl"
        _given = module
    sys.modules["index"] = _given
    return _given


def index():
    """The whole corpus, chunked and embedded (once: it takes a few seconds)."""
    global _index
    if _index is None:
        g = given()
        try:
            _index = g.build_index()
        except SystemExit as stop:  # index.py's own message: the packages aren't installed
            fail(str(stop), see=GIVEN_INDEX)
    return _index


def fresh_index():
    """The index, with every chunk dictionary as it was built (in case a check changed one)."""
    built = index()
    for chunk in built["chunks"]:
        chunk.pop("score", None)
    return built


def chunk_by_id(chunk_id):
    return next(c for c in index()["chunks"] if c["id"] == chunk_id)


def picked(pairs):
    """Retrieved-looking chunks, by id, with the given scores."""
    return [{**chunk_by_id(chunk_id), "score": score} for chunk_id, score in pairs]


def reference(question, k=4):
    """The ids of the k chunks the given search() ranks first."""
    return [chunk["id"] for _, chunk in given().search(index(), question, k)]


# ---------------------------------------------------------------------------------------------
# Loading the learner's file


def solution():
    """Load bot.py fresh, explaining a missing package clearly."""
    if httpx is None:
        fail("httpx isn't installed in the course's environment. In the terminal, in the course "
             "folder, run `uv sync`, then check again.", see=FAKE)
    given()
    try:
        module = load_solution(FILE)
    except FriendlyFailure as failure:
        m = re.search(r"No module named '(\w+)'", failure.friendly)
        if m:
            fail(f"Your file crashed while loading: No module named '{m.group(1)}'. In the course "
                 "folder run `uv sync --group retrieval`, and run your code with "
                 "`uv run python ...`.", see=GIVEN_INDEX)
        raise
    for name in GIVEN:
        if not hasattr(module, name):
            fail(f"Your bot.py has no {name}. It came with the starter file: keep it as it was. "
                 "(To get the starter back, copy it from modules/llm-rag/starter/bot.py.)",
                 see=PROJECT)
    return module


def source_of(module) -> str:
    path = getattr(module, "__file__", None)
    try:
        return open(path).read() if path else ""
    except OSError:
        return ""


def get_function(module, name):
    func = getattr(module, name, None)
    if func is None or not callable(func):
        if re.search(rf"^[ \t]+def {name}\(", source_of(module), re.MULTILINE):
            fail(f"Your file has `def {name}(` but it's indented, so Python treats it as part of the "
                 f"code above it. Move `def {name}(` to the very left edge of the line.",
                 see=FUNCTIONS_SECTION)
        fail(f"I can't find a function called {name} in your file. Keep the `def {name}(...)` line "
             "from the starter file, spelled exactly like that.", see=FUNCTIONS_SECTION)
    return func


def get_value(module, name, allow_none=False):
    """A name the learner fills in (SYSTEM, MIN_SCORE), with a clear message if it's missing."""
    task, see, what = NAMES[name]
    if not hasattr(module, name):
        fail(f"I can't find {name} in your file. {task} asks you to write it: {what}. Write it at "
             "the very left edge of a line, spelled exactly like that.", see=see)
    value = getattr(module, name)
    if value is None and not allow_none:
        fail(f"{name} is still None. {task} asks you to replace None with {what}.", see=see)
    return value


# ---------------------------------------------------------------------------------------------
# Running the learner's code


@dataclass
class Run:
    what: str
    value: object = None
    error: BaseException | None = None
    printed: str = ""
    requests: list = field(default_factory=list)

    @property
    def bodies(self):
        return [r["body"] or {} for r in self.requests]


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
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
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
    return run


def run_local(what, func, *args, **kwargs) -> Run:
    """Call a learner function that needs no model."""
    run = call_learner(Run(what=what), func, *args, **kwargs)
    if run.error is not None:
        explain_crash(run)
    return run


def run_with_model(what, func, *args, **kwargs) -> Run:
    """Call a learner function with a client for a fresh fake model: func(client, MODEL, ...)."""
    run = Run(what=what)
    with fake_llm(api_key=KEY) as llm:
        with httpx.Client(base_url=llm.base_url, timeout=10,
                          headers={"Authorization": f"Bearer {KEY}"}) as client:
            call_learner(run, func, client, MODEL, *args, **kwargs)
        run.requests = list(llm.model_requests)
    if run.error is not None:
        explain_crash(run)
    return run


def explain_crash(run):
    """Fail with the best explanation of an error the learner's code raised."""
    exc = run.error
    message = str(exc)
    head = f"{run.what} crashed with {type(exc).__name__}: {message[:400]}\n"
    if type(exc).__name__ == "BotError":
        m = re.match(r"the model API answered (\d+)", message)
        if m and m.group(1) == "400":
            fail(head + "The model API refused the request. Read its message above. Each message "
                 "must be a dictionary with a \"role\" and a \"content\" that is text: is SYSTEM "
                 "a string? Does build_messages return a list of message dictionaries?", see=PROMPT)
        if m:
            fail(head + "The model API said no. Read its message above.", see=READING)
    if isinstance(exc, KeyError):
        key = exc.args[0] if exc.args else None
        if key == "score":
            fail(head + "A chunk has no \"score\". retrieve() adds it to each chunk it gives back: "
                 "{**chunk, \"score\": score}. Use the chunks retrieve() gives you.", see=RETRIEVING)
        if key in CHUNK_KEYS:
            fail(head + f"A chunk is a dictionary with {', '.join(CHUNK_KEYS)} (and \"score\", "
                 f"from retrieve): chunk[\"{key}\"].", see=GIVEN_INDEX)
        if key in ("answer", "sources"):
            fail(head + "ask() gives back a dictionary: {\"answer\": text, \"sources\": ids}.",
                 see=TASK3)
    if isinstance(exc, TypeError):
        if "tuple indices must be integers" in message:
            fail(head + "search() gives back (score, chunk) PAIRS. Unpack each one: "
                 "for score, chunk in search(index, question, k):", see=RETRIEVING)
        if "can only concatenate str" in message or "NoneType" in message:
            fail(head + "Something is still None, or isn't text. Did you fill in SYSTEM (Task 2)? "
                 "Do your functions return their result, rather than print it?", see=PROJECT)
        if "unexpected keyword argument" in message or "positional argument" in message:
            fail(head + "Keep each def line as the starter has it, and pass the arguments in that "
                 "order: retrieve(index, question, k), build_messages(question, chunks), "
                 "answer(client, model, question, chunks), cite(text, chunks).",
                 see=FUNCTIONS_SECTION)
        if "string indices must be integers" in message:
            fail(head + "That's text where a dictionary should be. Chunks are dictionaries: "
                 "chunk[\"text\"], chunk[\"id\"].", see=GIVEN_INDEX)
    if isinstance(exc, AttributeError):
        m = re.search(r"'(\w+)' object has no attribute '(\w+)'", message)
        if m and m.group(1) == "dict":
            fail(head + f"Chunks and messages are dictionaries: use square brackets, "
                 f"[\"{m.group(2)}\"], not a dot.", see=GIVEN_INDEX)
    if isinstance(exc, NameError):
        m = re.search(r"name '(\w+)' is not defined", message)
        name = m.group(1) if m else ""
        if name in ("re", "search", "chat", "httpx", "json"):
            fail(head + f"Keep the import lines at the top of the file, as the starter has them: "
                 f"{name} comes from there.", see=PROJECT)
    if httpx is not None and isinstance(exc, httpx.HTTPError):
        fail(head + "Send the request through the client you were given, with "
             "chat(client, model, messages).", see=ASKING)
    fail(head + "Try the same call yourself: start the fake model (uv run course fake-llm "
         "llm-rag), then run `uv run python -i work/llm-rag/bot.py` and read the error from the "
         "bottom up.", see=READING)


# ---------------------------------------------------------------------------------------------
# Judging what came back


def user_message(messages):
    users = [m for m in messages if isinstance(m, dict) and m.get("role") == "user"]
    return users[-1].get("content") if users else None


def context_ids(body):
    """The chunk ids in the user message of a request, in order."""
    content = user_message(body.get("messages") or []) or ""
    return re.findall(r'<chunk id="([^"]+)"', content if isinstance(content, str) else "")


def expect_chunks(what, got, k, see):
    """got must be a list of k chunk dictionaries, each with a float score."""
    if isinstance(got, tuple) or not isinstance(got, list):
        fail(f"{what} gave back {type(got).__name__} {str(got)[:150]}, but it should give back a "
             "list of chunks.", see=see)
    if len(got) != k:
        fail(f"{what} gave back {len(got)} chunk(s), but it should give back {k}: use the "
             "parameter k, search(index, question, k).", see=see)
    for item in got:
        if isinstance(item, tuple) and len(item) == 2:
            fail(f"{what} gave back (score, chunk) pairs, as search() does. Give back the chunks "
                 "themselves, each with its score added: {**chunk, \"score\": score}.", see=see)
        if not isinstance(item, dict):
            fail(f"{what} gave back a list of {type(item).__name__}, like {str(item)[:100]}, but each "
                 "item should be a chunk dictionary, with its score added.", see=see)
        missing = [key for key in CHUNK_KEYS if key not in item]
        if missing:
            fail(f"{what} gave back a chunk without {', '.join(missing)}: {str(item)[:150]}. Copy "
                 "the whole chunk dictionary and add the score: {**chunk, \"score\": score}.",
                 see=see)
        if "score" not in item:
            fail(f"{what} gave back chunks without their scores. Add each one's score to a copy "
                 "of the chunk: {**chunk, \"score\": score}.", see=see)
        if not isinstance(item["score"], float):
            fail(f"A chunk's \"score\" should be the number search() gave, like 0.7959, but it's "
                 f"{item['score']!r}.", see=see)


def expect_answer_dict(run, see):
    got = run.value
    if not isinstance(got, dict):
        fail(f"{run.what} gave back {str(got)[:150]!r}, but it should give back a dictionary: "
             "{\"answer\": text, \"sources\": cite(text, chunks)}.", see=see)
    if set(got) != {"answer", "sources"}:
        fail(f"{run.what} gave back a dictionary with the keys {sorted(got)}, but it should have "
             "exactly \"answer\" and \"sources\".", see=see)
    if not isinstance(got["sources"], list):
        fail(f"In what {run.what} gave back, \"sources\" is {got['sources']!r}, but it should be "
             "a list of chunk ids.", see=see)
    return got
