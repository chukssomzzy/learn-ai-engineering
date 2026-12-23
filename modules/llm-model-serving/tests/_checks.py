"""Shared helpers for this module's task checks (not a test file itself).

Every model call goes to the course's fake model server (src/course/fake_llm.py, with this
module's fake_llm.json) on a free port, in llama.cpp mode: GET /health answers 503 "Loading
model" twice, then ok; GET /props describes 4 slots; chat replies carry llama.cpp's timings; and at
most 4 requests generate at once, the rest queue. Nothing goes on the internet, and no check
starts Docker or a model server. The checks judge what the learner's code SENT (the fake records
every request) and how many requests were in flight at once (a counting transport on the client
the checks hand over).
"""

from __future__ import annotations

import contextlib
import io
import json
import re
import shlex
import socket
import subprocess
import threading
import time
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from course.testing import FriendlyFailure, fail, fake_llm, load_solution, module_dir, work_dir, work_root

try:
    import httpx
except ImportError:  # explained by solution(), so every check says the same useful thing
    httpx = None

FILE = "serve.py"
SLUG = "llm-model-serving"
KEY = "course-test-key"
MODEL = "smollm2-360m-instruct"  # what the learner sends; the fake answers as course-llama
FAKE_MODEL = "course-llama"
IMAGE = "ghcr.io/ggml-org/llama.cpp:server-v1.2.0"
REPO = "bartowski/SmolLM2-360M-Instruct-GGUF"
REVISION = "7be6f65f1db715fe5dc5a4634c0d459b4eed42ec"
GGUF = "SmolLM2-360M-Instruct-Q4_K_M.gguf"
MODEL_URL = f"https://huggingface.co/{REPO}/resolve/{REVISION}/{GGUF}"
SLOTS = 4

# Lesson anchors
SERVER = "lesson.md#what-an-inference-server-adds"
GGUF_SECTION = "lesson.md#llamacpp-and-gguf"
COMPOSE = "lesson.md#llamacpp-in-a-container"
SLOTS_SECTION = "lesson.md#slots-and-continuous-batching"
PREFILL = "lesson.md#prefill-and-decode"
THROUGHPUT = "lesson.md#throughput-and-latency"
FAIR = "lesson.md#a-fair-benchmark"
KNEE = "lesson.md#finding-the-knee"
VLLM = "lesson.md#vllm-pagedattention-on-a-gpu"
FAKE = "lesson.md#start-the-fake-model"
ENV = "lesson.md#your-env-file"
GIVEN = "lesson.md#the-code-youre-given"
FUNCTIONS_SECTION = "lesson.md#functions"
TRY = "lesson.md#try-your-function"
READING = "lesson.md#reading-an-error"
PROJECT = "lesson.md#your-project"
TASK1 = "lesson.md#task-1-serve-a-quantised-model-with-llamacpp-on-the-cpu"
TASK2 = "lesson.md#task-2-call-it-as-an-openai-compatible-endpoint"
TASK3 = "lesson.md#task-3-measure-tokens-per-second-and-batching"
TASK4 = "lesson.md#task-4-run-it-on-a-real-model"
TASK5 = "lesson.md#task-5-vllm-on-a-free-gpu-notebook"

# Which task each function belongs to, for "not written yet" messages.
OWNER = {"server_root": ("Task 2", TASK2), "wait_until_ready": ("Task 2", TASK2),
         "server_info": ("Task 2", TASK2), "complete": ("Task 2", TASK2),
         "run_batch": ("Task 3", TASK3), "benchmark": ("Task 3", TASK3),
         "find_knee": ("Task 3", TASK3), "measure": ("Task 3", TASK3)}
GIVEN_NAMES = ("TIMEOUT", "READY_TIMEOUT", "POLL_SECONDS", "MAX_TOKENS", "LEVELS", "KNEE_GAIN",
               "BENCH_OPTIONS", "BENCH_PROMPT", "ServeError", "connect", "show_table", "main")


def script():
    return json.loads((module_dir() / "fake_llm.json").read_text())


# ---------------------------------------------------------------------------------------------
# Loading the learner's file


def solution():
    """Load serve.py fresh, and check the given code is still there."""
    if httpx is None:
        fail("httpx isn't installed in the course's environment. In the terminal, in the course "
             "folder, run `uv sync`, then check again.", see=FAKE)
    module = load_solution(FILE)
    for name in GIVEN_NAMES:
        if not hasattr(module, name):
            fail(f"Your serve.py has no {name}. It came with the starter file: keep it as it was. "
                 f"(To see the starter, open modules/{SLUG}/starter/serve.py.)", see=GIVEN)
    if module.BENCH_OPTIONS != {"ignore_eos": True, "cache_prompt": False}:
        fail("BENCH_OPTIONS in your serve.py isn't the starter's {\"ignore_eos\": True, "
             "\"cache_prompt\": False}. Put it back: the benchmark is only fair with both.",
             see=FAIR)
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
    seconds: float = 0.0
    requests: list = field(default_factory=list)

    @property
    def chats(self):
        return [r for r in self.requests if r["path"].endswith("/chat/completions")]

    def paths(self):
        return [r["path"] for r in self.requests]


def raised_in(exc):
    """The name of the function an error actually came from (the innermost one)."""
    tb, name = exc.__traceback__, None
    while tb is not None:
        name = tb.tb_frame.f_code.co_name
        tb = tb.tb_next
    return name


def not_written(run, exc):
    where = raised_in(exc) or ""
    task, see = OWNER.get(where, ("", PROJECT))
    fail(f"{run.what} uses {where}(), which isn't written yet. Replace its "
         f"`raise NotImplementedError` line with your code{' (' + task + ')' if task else ''}.",
         see=see)


def call_learner(run, func, *args, limit=60, **kwargs):
    """func(*args, **kwargs) into run.value / run.error / run.printed / run.seconds, in a thread,
    so a loop that never ends fails after `limit` seconds instead of hanging the check."""
    out, box = io.StringIO(), {}

    def target():
        try:
            box["value"] = func(*args, **kwargs)
        except BaseException as exc:  # noqa: BLE001 - the learner's error, explained by the caller
            box["error"] = exc

    started = time.perf_counter()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        thread = threading.Thread(target=target, daemon=True)
        thread.start()
        thread.join(limit)
    run.seconds = time.perf_counter() - started
    run.printed = out.getvalue().strip()
    if thread.is_alive():
        fail(f"{run.what} was still running after {limit} seconds. Does a loop in it ever stop? "
             "wait_until_ready() must give up after `timeout` seconds, and every request needs "
             "the client's timeout.", see=TASK2 if "wait" in run.what else PROJECT)
    error = box.get("error")
    if isinstance(error, NotImplementedError):
        not_written(run, error)
    if isinstance(error, FriendlyFailure):
        raise error
    run.error = error
    run.value = box.get("value")
    return run


class CountingTransport(httpx.BaseTransport if httpx else object):
    """An httpx transport that counts how many requests are in flight at once, and keeps each
    chat reply's JSON, so a check can compare what the learner's code read with what came back."""

    def __init__(self):
        # At most 4 connections: the fake (a ThreadingHTTPServer) keeps a short queue of
        # connections it hasn't accepted yet, and on a busy Mac 8 new ones at once can be reset.
        # Requests over 4 wait here instead, still counted as in flight.
        self.inner = httpx.HTTPTransport(limits=httpx.Limits(max_connections=4))
        self.lock = threading.Lock()
        self.now = self.peak = self.sent = 0
        self.replies = []

    def handle_request(self, request):
        with self.lock:
            self.now += 1
            self.sent += 1
            self.peak = max(self.peak, self.now)
        try:
            response = self.inner.handle_request(request)
            body = response.read()
            if request.url.path.endswith("/chat/completions") and response.status_code == 200:
                with contextlib.suppress(ValueError):
                    with self.lock:
                        self.replies.append(json.loads(body))
            return response
        finally:
            with self.lock:
                self.now -= 1

    def close(self):
        self.inner.close()


def client_for(llm, timeout=30):
    """A client for the fake, as connect() makes one, with a CountingTransport."""
    transport = CountingTransport()
    client = httpx.Client(base_url=llm.base_url, timeout=timeout, transport=transport,
                          headers={"Authorization": f"Bearer {KEY}"})
    return client, transport


@contextlib.contextmanager
def model(api_key=None, script_=None):
    """A fresh fake (llama.cpp mode) and a counting client: `with model() as (llm, client, t):`."""
    with fake_llm(script_, api_key=api_key) as llm:
        client, transport = client_for(llm)
        try:
            yield llm, client, transport
        finally:
            client.close()


def run_with(llm, what, func, *args, explain=True, limit=60, **kwargs) -> Run:
    """func(*args) on a fake that's already running; run.requests are the requests it got."""
    before = len(llm.requests)
    run = call_learner(Run(what=what), func, *args, limit=limit, **kwargs)
    run.requests = list(llm.requests[before:])
    if explain and run.error is not None:
        explain_crash(run)
    return run


def run_local(what, func, *args, **kwargs) -> Run:
    """Call a learner function that needs no server."""
    run = call_learner(Run(what=what), func, *args, **kwargs)
    if run.error is not None:
        explain_crash(run)
    return run


def explain_crash(run):
    """Fail with the best explanation of an error the learner's code raised."""
    exc = run.error
    name = type(exc).__name__
    message = str(exc)
    head = f"{run.what} crashed with {name}: {message[:400]}\n"
    if httpx is not None and isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        url = str(exc.request.url)
        if status == 404 and "/v1/" in url and url.rstrip("/").endswith(("/health", "/props")):
            fail(head + "llama.cpp's /health and /props are at the server's root, not under /v1: "
                 "use server_root(base_url), then add /health or /props.", see=TASK2)
        if status == 404 and "//" in url.split("://", 1)[-1]:
            fail(head + f"The URL {url} has a double slash. Join the root and the path cleanly: "
                 "server_root() takes any trailing / off.", see=TASK2)
        fail(head + "Read the error's message above: it says what the server didn't like.",
             see=READING)
    if httpx is not None and isinstance(exc, httpx.TimeoutException):
        fail(head + "No answer came in time. Send each request with the client you're given (it "
             "has the TIMEOUT) and don't wait on anything else.", see=TRY)
    if httpx is not None and isinstance(exc, httpx.ConnectError):
        fail(head + "Nothing answered at that address. Send the request to the address you were "
             "given (the root, or the client's base URL), not one written into your code.",
             see=TASK2)
    if isinstance(exc, KeyError):
        key = exc.args[0] if exc.args else None
        if key in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL"):
            fail(head + f"{key} isn't set. Copy .env.example to .env in work/{SLUG}/.", see=ENV)
        if key in ("model_alias", "model_path", "total_slots", "default_generation_settings",
                   "n_ctx"):
            fail(head + "Read the facts where /props puts them: props[\"model_alias\"], "
                 "props[\"model_path\"], props[\"total_slots\"] and "
                 "props[\"default_generation_settings\"][\"n_ctx\"].", see=TASK2)
        if key in ("timings", "prompt_per_second", "predicted_per_second"):
            fail(head + "llama.cpp's speeds are in the reply's \"timings\": "
                 "reply[\"timings\"][\"prompt_per_second\"] (prefill) and "
                 "reply[\"timings\"][\"predicted_per_second\"] (decode).", see=PREFILL)
        if key in ("choices", "message", "content", "usage", "completion_tokens",
                   "prompt_tokens"):
            fail(head + "A chat reply is a dictionary: the text is "
                 "reply[\"choices\"][0][\"message\"][\"content\"], the tokens are in "
                 "reply[\"usage\"]. Read them from response.json().", see=TASK2)
        if key in ("requests", "tokens_per_second", "mean_latency", "seconds",
                   "completion_tokens", "prefill_per_second", "decode_per_second", "text"):
            fail(head + f"A dictionary has no {key!r}. complete() gives back \"text\", "
                 "\"prompt_tokens\", \"completion_tokens\", \"seconds\", \"prefill_per_second\" "
                 "and \"decode_per_second\"; each row of run_batch() has \"requests\", "
                 "\"seconds\", \"completion_tokens\", \"tokens_per_second\", \"mean_latency\", "
                 "\"prefill_per_second\" and \"decode_per_second\".", see=TASK3)
    if isinstance(exc, TypeError):
        if "unexpected keyword argument" in message or "positional argument" in message:
            fail(head + "Keep each def line as the starter has them: server_root(base_url), "
                 "wait_until_ready(root, timeout=..., interval=...), server_info(root), "
                 "complete(client, model, prompt, max_tokens=MAX_TOKENS, **options), "
                 "run_batch(client, model, n, prompt=BENCH_PROMPT), benchmark(client, model, "
                 "levels=LEVELS, prompt=BENCH_PROMPT), find_knee(rows, gain=KNEE_GAIN), "
                 "measure(client, base_url, model, path=RESULTS).", see=FUNCTIONS_SECTION)
        if "NoneType" in message:
            fail(head + "Something is still None. Do your functions `return` their result, rather "
                 "than print it?", see=FUNCTIONS_SECTION)
        if "not JSON serializable" in message:
            fail(head + "json.dump can only write dictionaries, lists, strings, numbers, True, "
                 "False and None: write the rows as plain dictionaries.", see=TASK3)
    if isinstance(exc, ZeroDivisionError):
        fail(head + "Something divided by zero. Is a list empty, or a time measured as 0?",
             see=TASK3)
    if isinstance(exc, NameError):
        m = re.search(r"name '(\w+)' is not defined", message)
        missing = m.group(1) if m else ""
        fail(head + f"{missing} isn't defined. Keep the import lines at the top of the file as "
             "the starter has them, and write every function at the left edge.", see=GIVEN)
    fail(head + "Try the same call yourself: start the fake model (uv run course fake-llm "
         f"{SLUG}), then run `uv run python -i work/{SLUG}/serve.py` and read the error from "
         "the bottom up.", see=READING)


def number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def close(a, b, rel=0.03, abs_=0.15) -> bool:
    """a and b agree, allowing rounding (to 1 or 2 decimals) and a little timing noise."""
    return number(a) and number(b) and abs(a - b) <= max(abs_, rel * abs(b))


# ---------------------------------------------------------------------------------------------
# Stand-in servers: something else on the port (an admin page that answers 200), and nothing


class _PageHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"<!DOCTYPE html><html><body><h1>Login - Adminer</h1></body></html>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        pass


@contextlib.contextmanager
def other_program():
    """A web page on a free port that answers 200 with HTML to everything, as another program
    holding port 8080 does. Yields its root."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), _PageHandler)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05},
                              daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()


def closed_root() -> str:
    """The root of a port where nothing listens."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    return f"http://127.0.0.1:{port}"


# ---------------------------------------------------------------------------------------------
# compose.yaml


FLAGS = {"model_url": ("--model-url", "-mu"), "model": ("--model", "-m"),
         "parallel": ("--parallel", "-np"), "ctx": ("--ctx-size", "-c"),
         "hf": ("-hf", "-hfr", "--hf-repo"), "alias": ("--alias", "-a")}


def command_args(command) -> list[str]:
    if isinstance(command, str):
        return shlex.split(command)
    if isinstance(command, list):
        return [str(a) for a in command]
    return []


def flag_value(args: list[str], names) -> str | None:
    """The value after (or after `=` in) the last of these flags, None if absent, "" if it has
    no value."""
    found = None
    for i, a in enumerate(args):
        head, eq, rest = a.partition("=")
        if head in names:
            found = rest if eq else (args[i + 1] if i + 1 < len(args) else "")
    return found


# ---------------------------------------------------------------------------------------------
# Git: what's committed


def tracked(path: str) -> bool:
    r = subprocess.run(["git", "ls-files", "--error-unmatch", path], cwd=work_root(),
                       capture_output=True, text=True)
    return r.returncode == 0


def committed_text(rel: str) -> str | None:
    r = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=work_root(), capture_output=True,
                       text=True)
    return r.stdout if r.returncode == 0 else None


def changed_since_commit(rel: str) -> bool:
    """True when rel isn't committed, or differs from what's committed (as Git sees it, so line
    endings converted by core.autocrlf don't count)."""
    if committed_text(rel) is None:
        return True
    r = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", rel], cwd=work_root(),
                       capture_output=True, text=True)
    return r.returncode != 0


def committed_json(rel: str):
    text = committed_text(rel)
    if text is None:
        return None
    try:
        return json.loads(text)
    except ValueError:
        return ValueError


def work_path() -> Path:
    return work_dir()
