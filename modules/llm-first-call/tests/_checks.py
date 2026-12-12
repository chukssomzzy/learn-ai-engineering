"""Shared helpers for this module's task checks (not a test file itself).

Every check runs a fresh copy of the learner's solution.py, in a temporary folder laid out like
the course's (<tmp>/work/llm-first-call/solution.py), next to a module .env that the check writes
(<tmp>/work/llm-first-call/.env) and, for some checks, a course-folder .env (<tmp>/.env). The
learner's code loads the module .env first, then the course folder's, as the lesson teaches.
Before it loads the copy, a check takes LLM_BASE_URL, LLM_API_KEY and LLM_MODEL out of the
environment, and afterwards it puts the environment back as it was. So the learner's own .env
files (or a real key exported in their terminal) never reach a check, nothing is ever sent to a
real provider, and the checks work on GitHub too, where no .env exists. (Writing .env files of
their own, rather than only setting the variables, lets the checks prove that the learner's code
loads both, in the right order.)

Task 6 is the exception: it checks only the record `uv run course live` wrote, live_run.json.

Requests go to the course's fake model server (course.testing.fake_llm), started for each check
on a free port. The checks judge what the learner's code SENT, from the server's request log.
"""

from __future__ import annotations

import contextlib
import io
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from course.testing import FriendlyFailure, fail, fake_llm, load_solution, work_dir, work_root

try:
    import httpx
except ImportError:  # explained by learner(), so every check says the same useful thing
    httpx = None

SLUG = "llm-first-call"
SETTINGS = ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")
CHECK_KEY = "checks-key-from-dotenv"  # the key the checks put in their .env (never a real one)
WRONG_KEY = "wrong-key-for-the-checks"
COURSE_KEY = "course-test-key"
DEAD_URL = "http://127.0.0.1:9/v1"  # nothing listens there
ERROR = "NameError: name 'prnt' is not defined. Did you mean: 'print'?"
KEY_ERROR = "KeyError: 'email'"
FOLLOW_UP = "How do I fix it?"

# What the fake model (modules/llm-first-call/fake_llm.json) answers.
DRY = ("NameError is raised when a local or global name is not found during name resolution "
       "(LEGB: local, enclosing, global, built-in). The unresolved identifier is 'prnt'; the "
       "interpreter suggests the built-in 'print' by edit distance.")
KEY_DRY = ("KeyError is raised by dict.__getitem__ when the key is not in the mapping. Use "
           "dict.get or the in operator to test membership first.")
EXPLAINED = ("A NameError means Python found a name it doesn't know. Here it's prnt: Python has "
             "no prnt, but it does have print, so it's most likely a typo. Change prnt to print "
             "and run your program again.")
FIXED = ("Change prnt to print. Python only knows the names it has been given, and prnt is a "
         "typo for the built-in print function. Run your program again and the NameError is gone.")
NO_HISTORY = ("Fix what? I can't see an error in this conversation. I only know the messages you "
              "send me, so send the error again with your question.")

# Lesson anchors
FAKE = "lesson.md#start-the-fake-model"
FIRST_CALL = "lesson.md#your-first-call-from-python"
READ_REPLY = "lesson.md#reading-the-reply"
KEYS = "lesson.md#keeping-the-key-out-of-your-code-env"
GITIGNORE = "lesson.md#keeping-env-out-of-git-gitignore"
ROLES = "lesson.md#roles-and-the-system-prompt"
PARAMS = "lesson.md#parameters-max_tokens-and-temperature"
MEMORY = "lesson.md#the-model-remembers-nothing-conversations"
PROVIDERS = "lesson.md#one-client-for-many-providers"
ERRORS = "lesson.md#when-the-api-says-no"
ANTHROPIC = "lesson.md#a-different-shape-anthropics-messages-api"
STREAMING = "lesson.md#streaming-server-sent-events"
FUNCTIONS = "lesson.md#functions"
TRY = "lesson.md#try-your-function"
READING = "lesson.md#reading-an-error"

TASK1 = "lesson.md#task-1-send-one-message"
TASK2 = "lesson.md#task-2-add-a-system-prompt"
TASK3 = "lesson.md#task-3-have-a-multi-turn-chat"
TASK4 = "lesson.md#task-4-one-client-for-any-openai-compatible-provider"
TASK5 = "lesson.md#task-5-an-adapter-for-anthropics-messages-api"
TASK6 = "lesson.md#task-6-run-it-on-a-real-model"
TASK7 = "lesson.md#task-7-stream-the-reply"
LIVE = "lesson.md#using-a-real-model"

TASK_OF = {"send": ("Task 1", TASK1), "explain": ("Task 2", TASK2), "new_chat": ("Task 3", TASK3),
           "chat_turn": ("Task 3", TASK3), "settings": ("Task 4", TASK4),
           "send_anthropic": ("Task 5", TASK5), "stream": ("Task 7", TASK7)}


def mask(key: str) -> str:
    """How the fake server shows a key in its log (course.fake_llm.mask_key)."""
    return "…" + key[-4:] if len(key) > 8 else "*" * len(key)


def env_for(llm, **changes) -> dict:
    """The .env a check writes: the fake model's address, the checks' key, the course's model."""
    env = {"LLM_BASE_URL": llm.base_url, "LLM_API_KEY": CHECK_KEY, "LLM_MODEL": "course-model"}
    env.update(changes)
    return {k: v for k, v in env.items() if v is not None}


# ---------------------------------------------------------------------------------------------
# Loading the learner's file, next to the checks' own .env


def source() -> str:
    path = work_dir() / "solution.py"
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""


def _load(folder: Path):
    if httpx is None:
        fail("httpx isn't installed in the course's environment. In the terminal, in the course "
             "folder, run `uv sync`, then check again.", see=FIRST_CALL)
    real = os.environ["COURSE_WORK_DIR"]
    os.environ["COURSE_WORK_DIR"] = str(folder)
    try:
        return load_solution("solution.py")
    except FriendlyFailure as failure:
        message = failure.friendly
        if "No module named 'dotenv'" in message or "No module named 'httpx'" in message:
            fail("Your file crashed while loading: a package is missing. In the course folder run "
                 "`uv sync`, and run your code with `uv run python ...`.", see=KEYS)
        m = re.search(r"KeyError: '(LLM_\w+)'", message)
        if m:
            fail(f"Your file crashed while loading: KeyError: '{m.group(1)}'. It reads "
                 f"os.environ[\"{m.group(1)}\"] at the top of the file, before load_dotenv() has "
                 "put .env's values there (or the .env files aren't loaded at all). Read the "
                 "settings inside your functions, and load the .env files under the imports.",
                 see=KEYS)
        raise
    finally:
        os.environ["COURSE_WORK_DIR"] = real


@contextlib.contextmanager
def learner(env: dict | None, base_url: str | None = None, model: str = "course-model",
            environ: dict | None = None, root_env: dict | None = None):
    """A fresh copy of the learner's solution.py, next to a module .env holding `env`, under a
    course-folder .env holding `root_env`.

    None means no such file. While the block runs, os.environ has no LLM_* settings except
    `environ` (set before loading, as `uv run course live` sets its own three) and what the
    learner's load_dotenv() calls read from the checks' .env files. `base_url` and `model` replace
    the starter's BASE_URL and MODEL (Tasks 1-3 use them; Task 4 must not).
    """
    path = work_dir() / "solution.py"
    if not path.is_file():
        fail(f"I can't find work/{SLUG}/solution.py. Did you run `uv run course start {SLUG}`?")
    saved = dict(os.environ)
    tmp = Path(tempfile.mkdtemp(prefix="llm-first-call-check-"))
    folder = tmp / "work" / SLUG
    folder.mkdir(parents=True)
    shutil.copy(path, folder / "solution.py")
    for where, values in ((folder, env), (tmp, root_env)):
        if values is not None:
            (where / ".env").write_text("".join(f"{k}={v}\n" for k, v in values.items()))
    for name in SETTINGS:
        os.environ.pop(name, None)
    os.environ.update(environ or {})
    try:
        module = _load(folder)
        module.BASE_URL = base_url or DEAD_URL
        module.MODEL = model
        yield module
    finally:
        os.environ.clear()
        os.environ.update(saved)
        shutil.rmtree(tmp, ignore_errors=True)


def get_function(module, name):
    func = getattr(module, name, None)
    task, see = TASK_OF.get(name, ("", FUNCTIONS))
    if func is None:
        if re.search(rf"^[ \t]+def {name}\(", source(), re.MULTILINE):
            fail(f"Your file has `def {name}(` but it's indented, so Python treats it as part of "
                 f"the code above it. Move `def {name}(` to the very left edge of the line.",
                 see=FUNCTIONS)
        fail(f"I can't find a function called {name} in your file. Keep the `def {name}(...)` line "
             f"from the starter file, spelled exactly like that ({task}).", see=see)
    return func


def error_class(module):
    """The learner's LLMError (Task 4)."""
    cls = getattr(module, "LLMError", None)
    if cls is None:
        if re.search(r"^[ \t]+class LLMError\b", source(), re.MULTILINE):
            fail("Your file has `class LLMError` but it's indented. Move it to the very left edge.",
                 see=TASK4)
        fail("I can't find a class called LLMError in your file. Task 4 asks you to write it, "
             "under the `# Task 4` comment: class LLMError(Exception):", see=TASK4)
    if not (isinstance(cls, type) and issubclass(cls, Exception)):
        fail("LLMError must be an error class: class LLMError(Exception):", see=ERRORS)
    return cls


# ---------------------------------------------------------------------------------------------
# Calling the learner's code


def raised_in(exc):
    tb, name = exc.__traceback__, None
    while tb is not None:
        name = tb.tb_frame.f_code.co_name
        tb = tb.tb_next
    return name


@contextlib.contextmanager
def read_timeouts():
    """The read timeout (in seconds, or None for none) of every request httpx sends in the block."""
    seen = []
    if httpx is None:
        yield seen
        return
    original = httpx.Client._send_single_request

    def send_single_request(client, request):
        seen.append((request.extensions.get("timeout") or {}).get("read"))
        return original(client, request)

    httpx.Client._send_single_request = send_single_request
    try:
        yield seen
    finally:
        httpx.Client._send_single_request = original


DEFAULT_TIMEOUT = 5.0  # httpx's own: too short for many real models


def expect_timeout(what, seen, see=FIRST_CALL):
    """The learner's request waited longer than httpx's default 5 seconds for the answer."""
    if DEFAULT_TIMEOUT in seen:
        fail(f"{what} waited at most 5 seconds for the answer: httpx's default, because the "
             "request has no timeout=. The fake model answers at once, but a real model can take "
             "longer to write its answer, and then your code stops with httpx.ReadTimeout. Add "
             "timeout=TIMEOUT to the request.", see=see)


def attempt(what, func, *args):
    """Call func(*args). Returns (value, error, printed): at most one of value/error is set."""
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            value = func(*args)
    except NotImplementedError as exc:
        where = raised_in(exc) or what
        task, see = TASK_OF.get(where, ("", FUNCTIONS))
        if not what.startswith(where):
            fail(f"{what} uses {where}(), which isn't written yet. Write {where}() first ({task}): "
                 "replace its `raise NotImplementedError` line with your code.", see=see)
        fail(f"{where}() isn't written yet. Replace its `raise NotImplementedError` line with your "
             f"code ({task}).", see=see)
    except FriendlyFailure:
        raise
    except Exception as exc:  # noqa: BLE001 - the learner's error, judged by the caller
        return None, exc, out.getvalue().strip()
    return value, None, out.getvalue().strip()


def api_message(exc) -> str:
    """The reason the fake model gave, from an httpx.HTTPStatusError's body."""
    try:
        body = exc.response.json()
        return body["error"]["message"]
    except Exception:  # noqa: BLE001
        return exc.response.text[:300]


def explain_crash(what, exc, see=READING):
    """Fail with the best explanation of an error the learner's code raised."""
    message = str(exc)
    head = f"{what} crashed with {type(exc).__name__}: {message[:400]}\n"
    if httpx is not None and isinstance(exc, httpx.HTTPStatusError):
        fail(head + f"The model's API answered {exc.response.status_code}, and said why: "
             f"{api_message(exc)!r}", see=see)
    if httpx is not None and isinstance(exc, httpx.ConnectError):
        fail(head + "Nothing answered at the address your code sent the request to, so it went "
             "somewhere other than the model the checks gave it. Build the URL from the settings "
             "(BASE_URL in Tasks 1-3, settings() from Task 4), not from an address written out "
             "in full.", see=see)
    if httpx is not None and isinstance(exc, httpx.UnsupportedProtocol):
        fail(head + "The URL has no http:// in front. Build it from the base URL: "
             "f\"{base_url}/chat/completions\".", see=FIRST_CALL)
    if isinstance(exc, KeyError):
        key = exc.args[0] if exc.args else ""
        if isinstance(key, str) and key.startswith("LLM_"):
            fail(head + f"{key} isn't in the environment. Does your file load both .env files, "
                 "at the top, under the imports? load_dotenv(HERE / \".env\") for this module's, "
                 "then load_dotenv(HERE.parent.parent / \".env\") for the course folder's. (A "
                 "path like \".env\" on its own only works when you run from the course folder; "
                 "the checks run from somewhere else.)", see=KEYS)
        if key in ("choices", "message", "content", "delta", "text"):
            fail(head + "The reply isn't where your code looks for it. Print response.json() at the "
                 "prompt and follow the keys (see Reading the reply).", see=READ_REPLY)
        if key in ("role",):
            fail(head + "Every message is a dictionary with \"role\" and \"content\".", see=ROLES)
    if isinstance(exc, TypeError):
        if "'Response' object is not subscriptable" in message:
            fail(head + "That's the whole response, not its data. Read the JSON body first: "
                 "data = response.json().", see=READ_REPLY)
        if "'method' object is not subscriptable" in message:
            fail(head + "json is a method: response.json(), with brackets.", see=READ_REPLY)
        if "string indices must be integers" in message:
            fail(head + "That's text, not a dictionary. Use response.json() (not response.text), "
                 "and check each key on the way down: [\"choices\"][0][\"message\"][\"content\"].",
                 see=READ_REPLY)
        if "list indices must be integers" in message:
            fail(head + "\"choices\" is a LIST of choices: take the first with [0] before "
                 "[\"message\"].", see=READ_REPLY)
        if "unexpected keyword argument" in message:
            fail(head + "Check the spelling of the names before each =: httpx.post(url, "
                 "headers=..., json=..., timeout=...).", see=FIRST_CALL)
    if isinstance(exc, AttributeError) and "'dict' object has no attribute" in message:
        fail(head + "The JSON is dictionaries and lists: reach values with square brackets, like "
             "data[\"choices\"][0][\"message\"][\"content\"], not with dots.", see=READ_REPLY)
    if isinstance(exc, NameError):
        m = re.search(r"name '(\w+)' is not defined", message)
        name = m.group(1) if m else ""
        hints = {"load_dotenv": "Keep `from dotenv import load_dotenv` at the top, as the starter has it.",
                 "httpx": "Keep `import httpx` at the top of the file, as the starter has it.",
                 "os": "Keep `import os` at the top of the file, as the starter has it.",
                 "json": "Keep `import json` at the top of the file, as the starter has it.",
                 "LLMError": "There's no LLMError class in your file yet: Task 4 asks you to write it.",
                 "SYSTEM_PROMPT": "Keep the SYSTEM_PROMPT line, at the left edge (Task 2).",
                 "settings": "Keep the settings() function from the starter (Task 4)."}
        if name in hints:
            fail(head + hints[name], see=see)
    fail(head + f"Try the same call yourself: start the fake model (uv run course fake-llm {SLUG}), "
         f"then run `uv run python -i work/{SLUG}/solution.py` and make the same call. Read the "
         "error from the bottom up.", see=READING)


def show_none(what, printed, should, see=FUNCTIONS):
    if printed:
        fail(f"{what} printed {printed[:120]!r} and gave back None. It should RETURN {should}: "
             "print() only shows text on the screen, and the code that called it gets nothing.",
             see=see)
    fail(f"{what} gave back None, which means no `return` line ran. It should return {should}.",
         see=see)


def expect_text(what, value, printed, want, see):
    """The learner's function gave back `want`, the reply's text."""
    if value is None:
        show_none(what, printed, "the text of the model's reply", see)
    if httpx is not None and isinstance(value, httpx.Response):
        fail(f"{what} gave back the response itself, {value!r}. Read its JSON, and give back "
             "only the reply's text: response.json()[\"choices\"][0][\"message\"][\"content\"].",
             see=READ_REPLY)
    if isinstance(value, dict):
        fail(f"{what} gave back a dictionary ({str(value)[:120]}...). Give back only the text of "
             "the reply, a string: [\"choices\"][0][\"message\"][\"content\"].", see=READ_REPLY)
    if isinstance(value, list):
        fail(f"{what} gave back a list ({str(value)[:120]}...). Give back only the text of the "
             "reply, a string.", see=READ_REPLY)
    if not isinstance(value, str):
        fail(f"{what} gave back {value!r}. It should give back the reply's text, a string.",
             see=READ_REPLY)
    if value != want:
        fail(f"{what} gave back {value[:160]!r}, but the model answered {want[:160]!r}. Give back "
             "the reply's text as it is.", see=see)


# ---------------------------------------------------------------------------------------------
# What was sent


def model_requests(llm, before=0):
    return llm.model_requests[before:]


def last_sent(llm, what, before, see, path="/v1/chat/completions"):
    """The one request the learner's code sent for `what` (the last one), or a clear failure."""
    sent = model_requests(llm, before)
    if not sent:
        others = [r for r in llm.requests if r["path"] not in ("/v1/chat/completions", "/v1/messages")]
        if others:
            bad = others[-1]
            fail(f"{what} sent {bad['method']} {bad['path']}, which isn't the model's address. "
                 f"It should be POST {path}: the base URL (which ends in /v1) and then "
                 f"{path.removeprefix('/v1')}.", see=see)
        return None
    req = sent[-1]
    if req["path"] != path:
        fail(f"{what} sent its request to {req['path']}, but it should go to {path}.", see=see)
    if req["method"] != "POST":
        fail(f"{what} sent a {req['method']} request. Messages are sent with POST: httpx.post(...).",
             see=FIRST_CALL)
    return req


def check_key(what, req, see=KEYS):
    """The Authorization header holds `Bearer <the key from .env>`."""
    auth = req["headers"].get("authorization")
    if auth is None:
        fail(f"{what} sent no key: the request had no Authorization header, so the model's API "
             "answered 401. Send it in the headers: headers={\"Authorization\": f\"Bearer {key}\"}.",
             see=FIRST_CALL)
    if not auth.startswith("Bearer "):
        fail(f"{what} sent the header Authorization: {auth}. It must be the word Bearer, one "
             "space, then the key: f\"Bearer {key}\".", see=FIRST_CALL)
    if req["key"] == mask(COURSE_KEY):
        fail(f"{what} sent the key course-test-key, but the .env the checks wrote holds a "
             "different one. Your key is written in your code. Read it from the environment "
             "instead: key = os.environ[\"LLM_API_KEY\"], after load_dotenv() at the top.", see=see)
    if req["key"] != mask(CHECK_KEY):
        fail(f"{what} sent a key that isn't the one in .env (it ends in {req['key']!r}). Read the "
             "key with os.environ[\"LLM_API_KEY\"], after load_dotenv() at the top of the file, and "
             "send it as it is.", see=see)


def check_body(what, req, see=FIRST_CALL):
    """The body is JSON with a model and a messages list."""
    body = req["body"]
    if body is None:
        if req["raw_body"]:
            fail(f"{what} sent its data as {req['headers'].get('content-type')!r}, not as JSON "
                 f"({req['raw_body'][:80]!r}). Pass the dictionary with json=..., not data=...: "
                 "httpx turns it into JSON for you.", see=see)
        fail(f"{what} sent no body. The model and the messages go in json={{...}}.", see=see)
    if not isinstance(body, dict):
        fail(f"{what} sent the body {str(body)[:120]}. It must be one JSON object: "
             "json={\"model\": ..., \"messages\": messages}.", see=see)
    if "messages" not in body:
        fail(f"{what} sent no \"messages\" in its body: json={{\"model\": ..., \"messages\": "
             "messages}}.", see=see)
    if "model" not in body:
        fail(f"{what} sent no \"model\" in its body, so the API doesn't know which model to run: "
             "json={\"model\": MODEL, \"messages\": messages}.", see=see)
    return body


def check_openai_request(llm, what, before, model="course-model", see=TASK1):
    """The usual checks on a /v1/chat/completions request. Returns its body, or None if none."""
    req = last_sent(llm, what, before, see)
    if req is None:
        return None
    check_key(what, req)
    body = check_body(what, req)
    if body["model"] != model:
        fail(f"{what} asked for the model {body['model']!r}, but it should be {model!r}"
             + (" (MODEL, from the starter)." if model == "course-model" else ", from LLM_MODEL in "
                ".env."), see=see)
    return body


def nothing_sent(what, error):
    """The learner's code sent no model request at all."""
    if error is not None:
        explain_crash(what, error)
    fail(f"{what} didn't send anything to the model the checks started. Send the request with "
         "httpx.post(BASE_URL + \"/chat/completions\", ...) (from Task 4: the base URL from "
         "settings()).", see=FIRST_CALL)


def call_and_check(module, llm, func_name, args, what, see, model="course-model"):
    """Call one of the learner's functions; check the request it sent. Returns (value, body)."""
    func = get_function(module, func_name)
    before = len(llm.model_requests)
    with read_timeouts() as timeouts:
        value, error, printed = attempt(what, func, *args)
    body = check_openai_request(llm, what, before, model, see)
    if body is None:
        nothing_sent(what, error)
    if error is not None:
        explain_crash(what, error, see)
    expect_timeout(what, timeouts)
    return value, printed, body


# ---------------------------------------------------------------------------------------------
# Git and .env


def git_here(*args: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(["git", *args], cwd=work_root(), capture_output=True, text=True,
                              stdin=subprocess.DEVNULL, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as exc:
        fail(f"I couldn't run git to check your .gitignore ({exc}).", see=GITIGNORE)


def env_file_values(path: Path) -> dict:
    """NAME=value lines of a .env file (no quotes handling beyond stripping them)."""
    values = {}
    if not path.is_file():
        return values
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, _, value = line.removeprefix("export ").partition("=")
        values[name.strip()] = value.strip().strip("'\"")
    return values
