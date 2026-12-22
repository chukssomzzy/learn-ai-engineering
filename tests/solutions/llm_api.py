"""Reference solution for llm-api: the course assistant behind a FastAPI app, built in 6 tasks
(Tasks 1-5 required, 6 optional). Task 5 runs it on a real model: its record is live_run.json.

The learner writes one file, app.py: the starter with its parts filled in. `build(**parts)` swaps
a part for other code, so a module test can plant one mistake and keep everything else right.
Each task's version of the parts is here too, as the lesson builds them up.
"""

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STARTER = (ROOT / "modules/llm-api/starter/app.py").read_text()
APP_FILE = "work/llm-api/app.py"


def _between(text: str, start: str, end: str) -> str:
    return text[text.index(start):text.index(end)]


# What the starter has in place of each part, word for word.
STUBS = {
    "models": "# Task 2: the models Question and Answer go here.\n",
    "lifespan": _between(STARTER, "@asynccontextmanager\n", "app = FastAPI("),
    "middleware": "# Task 2: the middleware log_requests goes here.\n",
    "auth": "# Task 4: bearer and require_key go here.\n",
    "limits": "# Optional Task 6: limit and spend go here.\n",
    "health": _between(STARTER, '@app.get("/health")\n', "# Task 2: the endpoint ask"),
    "ask": "# Task 2: the endpoint ask goes here.\n",
    "stream": "# Task 3: stream_answer and the endpoint ask_stream go here.\n",
}

HEALTH = '''@app.get("/health")
def health():
    """Is the server up, and which version of the code is it running?"""
    return {"status": "ok", "version": os.environ.get("APP_VERSION", "dev")}


'''

MODELS = '''class Question(BaseModel):
    question: str = Field(min_length=1, max_length=500)


class Answer(BaseModel):
    answer: str
    citations: list[str]
    model: str | None
    usage: dict | None
'''

LIFESPAN_TASK2 = '''@asynccontextmanager
async def lifespan(app):
    """Runs once when the server starts (the code before `yield`), and once when it stops (the
    code after it). Anything slow that every request needs is made here, once."""
    settings = assistant.load_settings()
    app.state.settings = settings
    app.state.client = assistant.connect(settings)
    app.state.index = assistant.build_index(app.state.client, settings)
    yield
    app.state.client.close()


'''

STREAM_CLIENT = '''    app.state.stream_client = httpx.AsyncClient(
        base_url=settings["base_url"], timeout=app.state.client.timeout,
        headers={"Authorization": f"Bearer {settings['api_key']}"})
'''

API_KEYS = '''    keys = os.environ.get("ASSISTANT_API_KEYS", "")
    app.state.api_keys = [key.strip() for key in keys.split(",") if key.strip()]
'''

LIMIT_SETTINGS = '''    app.state.per_minute = int(os.environ.get("ASSISTANT_RATE_PER_MINUTE", "10"))
    app.state.daily_tokens = int(os.environ.get("ASSISTANT_DAILY_TOKENS", "50000"))
    app.state.buckets = {}
    app.state.used = {}
    app.state.lock = threading.Lock()
'''

INDEX_LINE = "    app.state.index = assistant.build_index(app.state.client, settings)\n"
LIFESPAN_TASK3 = (LIFESPAN_TASK2.replace(INDEX_LINE, INDEX_LINE + STREAM_CLIENT)
                  .replace("    app.state.client.close()\n",
                           "    app.state.client.close()\n    await app.state.stream_client.aclose()\n"))
LIFESPAN_TASK4 = LIFESPAN_TASK3.replace(STREAM_CLIENT, STREAM_CLIENT + API_KEYS)
LIFESPAN = LIFESPAN_TASK4.replace(API_KEYS, API_KEYS + LIMIT_SETTINGS)

MIDDLEWARE = '''@app.middleware("http")
async def log_requests(request: Request, call_next):
    """One line of JSON on stdout for every request, whatever happened to it."""
    request_id = uuid.uuid4().hex
    started = time.perf_counter()
    status = 500  # if the endpoint crashes, call_next raises, and the client gets a 500
    try:
        response = await call_next(request)
        status = response.status_code
        response.headers["X-Request-ID"] = request_id
        return response
    finally:
        ms = round((time.perf_counter() - started) * 1000, 1)
        print(json.dumps({"method": request.method, "path": request.url.path,
                          "status": status, "ms": ms, "request_id": request_id}),
              flush=True)
'''

AUTH = '''bearer = HTTPBearer(auto_error=False)


def require_key(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    """The caller's API key, if it's one of ASSISTANT_API_KEYS; otherwise a 401."""
    given = credentials.credentials if credentials else ""
    for key in app.state.api_keys:
        if secrets.compare_digest(given.encode(), key.encode()):
            return key
    raise HTTPException(status_code=401, detail="Missing or invalid API key.",
                        headers={"WWW-Authenticate": "Bearer"})
'''

LIMITS = '''def seconds_to_midnight():
    """Whole seconds until the next midnight, UTC: when the daily quotas start again."""
    now = datetime.now(timezone.utc)
    midnight = datetime.combine(now.date() + timedelta(days=1), datetime.min.time(), timezone.utc)
    return max(1, math.ceil((midnight - now).total_seconds()))


def limit(key: Annotated[str, Depends(require_key)]):
    """The caller's key, if it has requests left this minute and tokens left today; else a 429."""
    state = app.state
    day = (key, datetime.now(timezone.utc).date())
    now = time.monotonic()
    with state.lock:
        if state.used.get(day, 0) >= state.daily_tokens:
            raise HTTPException(status_code=429, detail="This key has used its tokens for today.",
                                headers={"Retry-After": str(seconds_to_midnight())})
        tokens, last = state.buckets.get(key, (state.per_minute, now))
        tokens = min(state.per_minute, tokens + (now - last) * state.per_minute / 60)
        if tokens < 1:
            state.buckets[key] = (tokens, now)
            wait = math.ceil((1 - tokens) * 60 / state.per_minute)
            raise HTTPException(status_code=429, detail="Too many requests: slow down.",
                                headers={"Retry-After": str(wait)})
        state.buckets[key] = (tokens - 1, now)
    return key


def spend(key, usage):
    """Count an answer's tokens against the key's quota for today."""
    if not usage:
        return
    day = (key, datetime.now(timezone.utc).date())
    with app.state.lock:
        app.state.used[day] = app.state.used.get(day, 0) + usage.get("total_tokens", 0)
'''

ASK_TASK2 = '''@app.post("/ask")
def ask(body: Question) -> Answer:
    """Answer a question about the lessons, with citations."""
    state = app.state
    try:
        result = assistant.answer(state.client, state.index, state.settings, body.question)
    except (assistant.AssistantError, httpx.HTTPError) as err:
        print(f"The model API failed: {err}", file=sys.stderr)
        raise HTTPException(status_code=502, detail=SAFE_ERROR) from None
    return result
'''

ASK_TASK4 = ASK_TASK2.replace("def ask(body: Question) -> Answer:",
                              "def ask(body: Question, key: Annotated[str, Depends(require_key)]) -> Answer:")
ASK = (ASK_TASK4.replace("Depends(require_key)", "Depends(limit)")
       .replace("    return result\n", '    spend(key, result["usage"])\n    return result\n'))

STREAM_ANSWER = '''async def stream_answer(request, question):
    """The answer as server-sent events: "token" events with each piece of text, then one
    "done" event with the citations and the usage, or an "error" event if the model fails."""
    state = request.app.state
    try:
        chunks = await asyncio.to_thread(retrieve, question)
        if not chunks or chunks[0]["score"] < state.settings["min_score"]:
            yield ServerSentEvent(event="token", data={"text": assistant.NO_ANSWER})
            yield ServerSentEvent(event="done", data={"citations": [], "usage": None})
            return
        body = {"model": state.settings["model"], "stream": True,
                "messages": assistant.build_messages(question, chunks),
                "stream_options": {"include_usage": True}}
        text, usage = "", None
        async with state.stream_client.stream("POST", "/chat/completions", json=body) as response:
            if response.is_error:
                print(f"The model API failed: {response.status_code}", file=sys.stderr)
                yield ServerSentEvent(event="error", data={"detail": SAFE_ERROR})
                return
            async for line in response.aiter_lines():
                if await request.is_disconnected():
                    return  # leaving `async with` closes the model's stream too
                if not line.startswith("data:") or line == "data: [DONE]":
                    continue
                data = json.loads(line.removeprefix("data:"))
                usage = data.get("usage") or usage
                for choice in data.get("choices") or []:
                    piece = (choice.get("delta") or {}).get("content")
                    if piece:
                        text += piece
                        yield ServerSentEvent(event="token", data={"text": piece})
        yield ServerSentEvent(event="done", data={"citations": assistant.cite(text, chunks),
                                                  "usage": usage})
    except (assistant.AssistantError, httpx.HTTPError) as err:
        print(f"The model API failed: {err}", file=sys.stderr)
        yield ServerSentEvent(event="error", data={"detail": SAFE_ERROR})
'''

ENDPOINT_TASK3 = '''@app.post("/ask/stream", response_class=EventSourceResponse)
async def ask_stream(body: Question, request: Request):
    """The same answer, streamed as server-sent events."""
    async for event in stream_answer(request, body.question):
        yield event
'''

ENDPOINT_TASK4 = ENDPOINT_TASK3.replace(
    "async def ask_stream(body: Question, request: Request):",
    "async def ask_stream(body: Question, request: Request,\n"
    "                     key: Annotated[str, Depends(require_key)]):")
ENDPOINT = (ENDPOINT_TASK4.replace("Depends(require_key)", "Depends(limit)")
            .replace("    async for event in stream_answer(request, body.question):\n        yield event\n",
                     "    async for event in stream_answer(request, body.question):\n"
                     '        if event.event == "done":\n'
                     '            spend(key, event.data["usage"])\n'
                     "        yield event\n"))

STREAM_TASK3 = STREAM_ANSWER + "\n\n" + ENDPOINT_TASK3
STREAM_TASK4 = STREAM_ANSWER + "\n\n" + ENDPOINT_TASK4
STREAM = STREAM_ANSWER + "\n\n" + ENDPOINT


def build(**parts: str | None) -> str:
    """app.py with each named part filled in; a part left out (or None) stays the starter's stub."""
    text = STARTER
    for name, code in parts.items():
        if code is not None:
            assert text.count(STUBS[name]) == 1, name
            text = text.replace(STUBS[name], code)
    return text


# The parts as each task leaves them.
TASKS = {
    1: {"health": HEALTH},
    2: {"health": HEALTH, "models": MODELS, "lifespan": LIFESPAN_TASK2, "middleware": MIDDLEWARE,
        "ask": ASK_TASK2},
    3: {"health": HEALTH, "models": MODELS, "lifespan": LIFESPAN_TASK3, "middleware": MIDDLEWARE,
        "ask": ASK_TASK2, "stream": STREAM_TASK3},
    4: {"health": HEALTH, "models": MODELS, "lifespan": LIFESPAN_TASK4, "middleware": MIDDLEWARE,
        "auth": AUTH, "ask": ASK_TASK4, "stream": STREAM_TASK4},
    6: {"health": HEALTH, "models": MODELS, "lifespan": LIFESPAN, "middleware": MIDDLEWARE,
        "auth": AUTH, "limits": LIMITS, "ask": ASK, "stream": STREAM},
}
TASKS[5] = TASKS[4]  # Task 5 changes no code: it runs it on a real model
PARTS = TASKS[6]
APP = build(**PARTS)


def write(learner: Path, **parts: str | None) -> None:
    """Write app.py: the full solution, with some parts replaced."""
    (learner / APP_FILE).write_text(build(**{**PARTS, **parts}))


def write_task(learner: Path, n: int) -> None:
    """Write app.py as Task n leaves it."""
    (learner / APP_FILE).write_text(build(**TASKS[n]))


LIVE = "work/llm-api/live_run.json"


def live_call(preview: str, *, status: int = 200, finish: str | None = "stop",
              model: str = "gemini-3.5-flash-lite", path: str = "/v1beta/openai/chat/completions",
              messages: int | None = 2, usage: dict | None = None) -> dict:
    """One call, as `uv run course live` records it."""
    embeddings = path.endswith("/embeddings")
    if usage is None and not embeddings:
        usage = {"prompt_tokens": 1150, "completion_tokens": 60, "total_tokens": 1210}
    return {"path": path, "status": status, "model": model, "response_id": None if embeddings else "resp-1",
            "finish_reason": None if embeddings or status != 200 else finish,
            "usage": usage, "reply_preview": preview, "seconds": 1.2,
            "message_count": None if embeddings else messages}


def embed_call(preview: str = "1 vector of 3072 numbers", **kwargs) -> dict:
    kwargs.setdefault("model", "gemini-embedding-001")
    return live_call(preview, path="/v1beta/openai/embeddings", **kwargs)


# A good live run, the index already cached: each question embedded, then answered. The streamed
# answer's usage came in its last chunk.
LIVE_CALLS = [
    embed_call(),
    live_call("Run `git reset --soft HEAD~1` to undo your last commit and keep its changes staged "
              "[git-undo#8]."),
    embed_call(),
    live_call("A KeyError means you looked up a key the dictionary doesn't have [python-errors#6]."),
    embed_call(),
    live_call("Name the file after pytest, like `uv run pytest work/python-testing/test_grades.py` "
              "[python-testing#7]."),
]


def write_live_run(learner: Path, calls: list | None = None, commit: bool = True, **top) -> None:
    """Write work/llm-api/live_run.json as `uv run course live` would, and commit it."""
    record = {"slug": "llm-api", "when": "2026-12-20T10:00:00+00:00",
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
    write_task(learner, 5)
    write_live_run(learner)
