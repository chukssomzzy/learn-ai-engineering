"""Shared helpers for this module's task checks (not a test file itself).

The checks load the course's own copy of the given code (modules/llm-open-models/starter/
shared.py), so they never depend on edits to it. Every model call goes to the course's fake model
server (src/course/fake_llm.py, with this module's fake_llm.json) on a free port: nothing goes
on the internet, and no check starts Docker or Ollama. The fake also serves Ollama's own
GET /api/tags and POST /api/show, with the real facts of the three SmolLM2 files, and answers
the lesson finder with SmolLM2's real replies, recorded from a real Ollama. It records every
request, so the checks judge what the learner's code SENT.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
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

FILE = "golocal.py"
SLUG = "llm-open-models"
KEY = "course-test-key"
IMAGE = "ollama/ollama:0.40.24"
Q4, Q8, F16 = ("smollm2:360m-instruct-q4_K_M", "smollm2:360m-instruct-q8_0",
               "smollm2:360m-instruct-fp16")
MODELS = [Q4, Q8, F16]
HOSTED = "course-hosted"  # the fake's stand-in for a hosted model (Task 6)

# Lesson anchors
OPEN = "lesson.md#open-weights-and-closed-models"
LICENCES = "lesson.md#licences-that-matter"
HUB = "lesson.md#the-hugging-face-hub"
LOCAL = "lesson.md#why-run-a-model-yourself"
QUANT = "lesson.md#quantisation-from-scratch"
SIZING = "lesson.md#sizing-the-hardware"
OLLAMA = "lesson.md#ollama"
COMPOSE = "lesson.md#ollama-in-a-container"
GITIGNORE = "lesson.md#keeping-model-files-out-of-git"
OLLAMA_API = "lesson.md#ollamas-own-api"
FIRST_CALL = "lesson.md#the-first-call-is-slow"
SPEED = "lesson.md#measuring-speed"
FINDER = "lesson.md#measuring-quality-the-lesson-finder"
FAKE = "lesson.md#start-the-fake-model"
ENV = "lesson.md#your-env-file"
GIVEN = "lesson.md#the-code-youre-given"
FUNCTIONS_SECTION = "lesson.md#functions"
READING = "lesson.md#reading-an-error"
PROJECT = "lesson.md#your-project"

TASK1 = "lesson.md#task-1-pick-a-model-from-the-hub"
TASK2 = "lesson.md#task-2-run-it-with-ollama"
TASK3 = "lesson.md#task-3-switch-your-assistant-to-it"
TASK4 = "lesson.md#task-4-compare-quantised-sizes"
TASK5 = "lesson.md#task-5-run-it-on-a-real-model"
TASK6 = "lesson.md#task-6-compare-quality-and-speed-with-a-hosted-model"

# Which task each function belongs to, for "not written yet" messages.
OWNER = {"memory_gb": ("Task 1", TASK1), "reasons_against": ("Task 1", TASK1),
         "pick_model": ("Task 1", TASK1), "hello": ("Task 2", TASK2),
         "connect": ("Task 3", TASK3), "chat": ("Task 3", TASK3), "ask": ("Task 3", TASK3),
         "ollama_root": ("Task 4", TASK4), "model_facts": ("Task 4", TASK4),
         "tokens_per_second": ("Task 4", TASK4), "score_reply": ("Task 4", TASK4),
         "quality": ("Task 4", TASK4), "compare": ("Task 4", TASK4),
         "compare_hosted": ("Task 6", TASK6)}
GIVEN_NAMES = ("MEMORY_GB", "Q4_BITS", "OVERHEAD_GB", "OPEN_LICENCES", "TIMEOUT", "HELLO",
               "ASSISTANT_SYSTEM", "show_table", "main")


# ---------------------------------------------------------------------------------------------
# The fake's script, and the given code: the course's own copy


def script():
    return json.loads((module_dir() / "fake_llm.json").read_text())


def ollama_models():
    return {m["name"]: m for m in script()["ollama_models"]}


_given = {}


def given():
    """The course's copy of shared.py, registered as `shared`, so the learner's
    `from shared import ...` gets it: the checks never depend on edits to given code."""
    if "shared" not in _given:
        path = module_dir() / "starter" / "shared.py"
        spec = importlib.util.spec_from_file_location("shared", path)
        module = importlib.util.module_from_spec(spec)
        sys.modules["shared"] = module
        spec.loader.exec_module(module)
        module.QUESTIONS = module_dir().parent.parent / "data" / "finetune-questions.jsonl"
        module.HUB_MODELS = module_dir() / "starter" / "hub_models.json"
        _given["shared"] = module
    sys.modules["shared"] = _given["shared"]
    return _given["shared"]


def hub_models():
    return given().load_hub_models()


def questions():
    shared = given()
    return shared.load_questions(shared.QUESTION_IDS), shared.load_questions(shared.EXAMPLE_IDS)


# ---------------------------------------------------------------------------------------------
# Loading the learner's file


def solution():
    """Load golocal.py fresh."""
    if httpx is None:
        fail("httpx isn't installed in the course's environment. In the terminal, in the course "
             "folder, run `uv sync`, then check again.", see=FAKE)
    given()
    module = load_solution(FILE)
    for name in GIVEN_NAMES:
        if not hasattr(module, name):
            fail(f"Your golocal.py has no {name}. It came with the starter file: keep it as it "
                 "was. (To see the starter, open modules/llm-open-models/starter/golocal.py.)",
                 see=PROJECT)
    return module


def source_of(module) -> str:
    path = getattr(module, "__file__", None)
    try:
        return open(path).read() if path else ""
    except OSError:
        return ""


def function_source(module, name) -> str:
    """The text of one function in the learner's file (from its def line to the next top-level
    line), or "" if it isn't there."""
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
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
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


def client_for(llm, timeout=10):
    return httpx.Client(base_url=llm.base_url, timeout=timeout,
                        headers={"Authorization": f"Bearer {KEY}"})


@contextlib.contextmanager
def model(timeout=10, api_key=KEY):
    """A fresh fake model and a client for it: `with model() as (llm, client):`. With
    api_key=None it takes any key that isn't empty, as Ollama does."""
    with fake_llm(api_key=api_key) as llm, client_for(llm, timeout) as client:
        yield llm, client


def run_with(llm, what, func, *args, explain=True, **kwargs) -> Run:
    """func(*args) on a fake model that's already running; run.requests are the requests (model
    and Ollama's own) this call sent."""
    before = len(llm.requests)
    run = call_learner(Run(what=what), func, *args, **kwargs)
    run.requests = list(llm.requests[before:])
    if explain and run.error is not None:
        explain_crash(run)
    expect_no_extra_fields(run)
    return run


def expect_no_extra_fields(run):
    for body in run.bodies:
        if not isinstance(body, dict):
            continue
        for name in ("seed", "keep_alive"):
            if name in body and "messages" in body:
                fail(f"{run.what} sent \"{name}\" in a chat request. Gemini's OpenAI-compatible "
                     "API rejects fields it doesn't know with a 400, so the same code would fail "
                     "on a hosted model: leave it out. (Ollama keeps a model loaded for 5 minutes "
                     "anyway; see The first call is slow.)", see=FIRST_CALL)


def explain_crash(run):
    """Fail with the best explanation of an error the learner's code raised."""
    exc = run.error
    name = type(exc).__name__
    message = str(exc)
    head = f"{run.what} crashed with {name}: {message[:400]}\n"
    if "/v1/api/" in message or "api/tags" in message and "404" in message and "/v1" in message:
        fail(head + "Ollama's own API is at the root, http://localhost:11434/api/..., not under "
             "/v1. Use ollama_root(base_url) to get the root, and add /api/tags to it.",
             see=OLLAMA_API)
    if name == "LocalError":
        m = re.match(r"the model API answered (\d+)", message)
        if m and m.group(1) == "401":
            fail(head + "The model API wants a key. Ollama ignores it, but OpenAI-compatible "
                 "clients (and the fake) need one that isn't empty: send the header "
                 "Authorization: Bearer <key>.", see=OLLAMA)
        if m and m.group(1) == "404":
            fail(head + "The model API found no such page or model. Is the URL the base URL plus "
                 "/chat/completions, and is the model name the full tag?", see=OLLAMA)
        if m:
            fail(head + "The model API said no. Read its message above.", see=READING)
    if httpx is not None and isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        url = str(exc.request.url)
        if status == 401:
            fail(head + "The model API wants a key. Ollama ignores it, but OpenAI-compatible "
                 "clients (and the fake) need one that isn't empty: send the header "
                 "Authorization: Bearer ollama.", see=OLLAMA)
        if status == 404 and "/v1/api/" in url:
            fail(head + "Ollama's own API is at the root, http://localhost:11434/api/..., not "
                 "under /v1. Use ollama_root(base_url), and add /api/tags to that.",
                 see=OLLAMA_API)
        if status == 404 and "//" in url.split("://", 1)[-1]:
            fail(head + f"The URL {url} has a double slash. Join the base URL and the path "
                 "cleanly: base_url.rstrip(\"/\") + \"/chat/completions\".", see=OLLAMA)
        if status == 405:
            fail(head + "That endpoint takes another method: GET /api/tags, but POST /api/show "
                 "and POST /chat/completions.", see=OLLAMA_API)
        fail(head + "Read the error's message above: it says what the server didn't like.",
             see=READING)
    if httpx is not None and isinstance(exc, httpx.TimeoutException):
        fail(head + "No answer came in time, even after one more try. On the fake, that's a "
             "check's planned delay; does chat() try once more after a timeout?", see=FIRST_CALL)
    if httpx is not None and isinstance(exc, httpx.ConnectError):
        fail(head + "Nothing answered at that address. Send the request to the base URL you were "
             "given (or the client's), not a URL written into your code.", see=OLLAMA)
    if isinstance(exc, KeyError):
        key = exc.args[0] if exc.args else None
        if key in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL"):
            fail(head + f"{key} isn't set. Copy .env.example to .env in work/{SLUG}/.", see=ENV)
        if key in ("choices", "message", "content", "usage", "completion_tokens"):
            fail(head + "A chat reply is a dictionary: the text is "
                 "reply[\"choices\"][0][\"message\"][\"content\"], and the tokens it wrote "
                 "reply[\"usage\"][\"completion_tokens\"]. Does chat() give back the whole reply "
                 "(response.json()), not only its text?", see=FIRST_CALL)
        if key in ("model_info", "details", "general.parameter_count", "quantization_level",
                   "models", "size"):
            fail(head + "Read the facts where Ollama puts them: GET /api/tags gives "
                 "{\"models\": [{\"name\", \"size\", ...}]}; POST /api/show gives "
                 "info[\"details\"][\"quantization_level\"] and "
                 "info[\"model_info\"][\"general.parameter_count\"].", see=OLLAMA_API)
        if key in ("gated", "licence", "parameters", "downloads", "ollama", "id"):
            fail(head + f"Each model in hub_models.json has {key!r}, spelled like that: id, "
                 "licence, gated, parameters, downloads, gguf_builds, ollama, revision. Read them "
                 "with model[\"...\"].", see=HUB)
        if key == "license":
            fail(head + "The key in hub_models.json is spelled \"licence\" (British spelling), not "
                 "\"license\".", see=HUB)
        if key in ("question", "lesson"):
            fail(head + "Each question is a dictionary with \"id\", \"question\" and \"lesson\": "
                 "pass question[\"question\"] (the text) to finder_messages().", see=FINDER)
    if isinstance(exc, TypeError):
        if "unexpected keyword argument" in message or "positional argument" in message:
            fail(head + "Keep each def line as the starter has them: memory_gb(parameters, "
                 "bits=Q4_BITS), reasons_against(model, budget_gb=..., licences=...), "
                 "pick_model(models, budget_gb=..., licences=...), hello(base_url, model), "
                 "connect(prefix=\"LLM_\", timeout=TIMEOUT), chat(client, model, messages, "
                 "**options), ask(client, model, question), model_facts(root, name), "
                 "tokens_per_second(client, model, prompts=...), score_reply(text, lesson), "
                 "quality(client, model, questions, examples), compare(client, root, ...).",
                 see=FUNCTIONS_SECTION)
        if "NoneType" in message:
            fail(head + "Something is still None. Do your functions `return` their result, rather "
                 "than print it?", see=FUNCTIONS_SECTION)
        if "not JSON serializable" in message:
            fail(head + "json.dump can only write dictionaries, lists, strings, numbers, True, "
                 "False and None: write the rows as plain dictionaries.", see=PROJECT)
    if isinstance(exc, ZeroDivisionError):
        fail(head + "Something divided by zero. Is the list of questions (or the time measured) "
             "empty?", see=PROJECT)
    if isinstance(exc, NameError):
        m = re.search(r"name '(\w+)' is not defined", message)
        missing = m.group(1) if m else ""
        fail(head + f"{missing} isn't defined. Keep the import lines at the top of the file as "
             "the starter has them, and write every function at the left edge.", see=PROJECT)
    fail(head + "Try the same call yourself: start the fake model (uv run course fake-llm "
         f"{SLUG}), then run `uv run python -i work/{SLUG}/golocal.py` and read the error from "
         "the bottom up.", see=READING)


# ---------------------------------------------------------------------------------------------
# Git: what's committed, and what's ignored


def tracked(path: str) -> bool:
    r = subprocess.run(["git", "ls-files", "--error-unmatch", path], cwd=work_root(),
                       capture_output=True, text=True)
    return r.returncode == 0


def ignored_by(path: str) -> str | None:
    """The .gitignore file whose rule ignores `path` (relative to the course folder), or None
    when nothing ignores it. Asks Git itself: `git check-ignore -v --no-index`."""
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
