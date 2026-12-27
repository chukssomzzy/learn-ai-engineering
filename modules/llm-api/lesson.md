# Serving with FastAPI

So far the course assistant has been a script: you run it, it answers one
question, it stops. A real product needs it to be a **service**: a program that
keeps running, waits for questions from other programs (a web page, a phone
app, a colleague's script), and answers each one over HTTP. In this module you
put the assistant behind an **API** with [FastAPI](https://fastapi.tiangolo.com/),
the most used Python framework for building one:

```
$ curl -s -H "Authorization: Bearer course-api-key" -H "Content-Type: application/json" \
    -d '{"question": "How do I undo my last commit?"}' http://127.0.0.1:8000/ask
{"answer":"Run `git reset --soft HEAD~1`: it undoes your last commit and keeps its changes staged [git-undo#8]. If you've already pushed it, use `git revert <hash>` instead, which adds a new commit that reverses it [git-undo#8, git-undo#9].","citations":["git-undo#8","git-undo#9"],"model":"course-model","usage":{"prompt_tokens":1180,"completion_tokens":62,"total_tokens":1242,"prompt_tokens_details":{"cached_tokens":0,"audio_tokens":0},"completion_tokens_details":{"reasoning_tokens":0,"audio_tokens":0,"accepted_prediction_tokens":0,"rejected_prediction_tokens":0}}}
```

By the end, your API answers questions, streams the answer word by word as the
model writes it, stops the model when the client hangs up, refuses callers
without a key, and logs one line per request. It's the same API the
*Deployment* module puts on the internet.

![The striped lighthouse at dusk with a small harbour office at its foot, its one serving window open and lit: small lantern-lit balloons drift in over the sea from far islands with lit cottages, each carrying a rolled slip, a couple carry glowing scrolls back out, and the keeper at the window lifts a slip from one that has just arrived, the way a service keeps running and answers the questions other programs send it over the network.](images/the-window-stays-open.webp)

Everything runs on your own computer, with the course's **fake model**: a small
server that answers like a real model API, from replies recorded in advance. In
the last required task you run your API on a real model: you'll need a free key
of your own, or Ollama (see Task 5).

This module builds on *HTTP and JSON APIs* (requests, status codes, JSON),
*Type hints and Pydantic* (models that check data), *Files and paths* (generators
and `yield`), *Async Python* (`async def`, `await`, `asyncio.to_thread`,
`httpx.AsyncClient`) and *Your first model call* (streaming a model's answer).
Start the module now, so your files are ready while you read:

```bash
uv run course start llm-api
```

It installs PyTorch and sentence-transformers first if they aren't there yet
(about 300 MB, once): the fake model uses them to make real embeddings. Then
fetch the embedding model once, while you're online:

```bash
uv run course models
```

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt. The lines under it
  are what Python shows back.
- Commands like `uv ...` or `curl ...` with no `>>>` in front: type them in a
  **terminal**. If you see `>>>`, type `exit()` first.
- Other code blocks: Python code for a file.

## HTTP, again

A quick reminder of *HTTP and JSON APIs*, from the other side this time: there,
your code was the **client**, sending requests; here it's the **server**,
answering them.

- A request has a **method** (`GET` to read, `POST` to send something), a
  **path** (`/ask`), **headers** (like `Authorization: Bearer ...` and
  `Content-Type: application/json`) and, for `POST`, a **body** (here JSON).
- A response has a **status code**, headers and a body. `200` means OK. The
  `4xx` codes mean the **client** did something wrong (a bad body, no key); the
  `5xx` codes mean the **server** did (or something behind it).
- Your API has three **endpoints** (a method and a path):

  | Endpoint | What it does |
  |---|---|
  | `GET /health` | Says the server is up, and which version of the code it runs. No key. |
  | `POST /ask` | Takes `{"question": "..."}` and gives back the answer, its citations, the model and the tokens used. |
  | `POST /ask/stream` | The same question; the answer comes back piece by piece, as the model writes it. |

`curl` is a command-line HTTP client: `-H` adds a header, `-d` sends a body
(and makes it a `POST`), `-i` shows the response's status and headers too, and
`-s` hides the progress bar.

## Start the fake model

The fake model needs a terminal of its own, because it keeps running, waiting
for requests, until you stop it.

1. Open a **second terminal**: click the `+` in the terminal panel.
2. In it, in the course folder, run:

   ```bash
   uv run course fake-llm llm-api
   ```

   You'll see:

   ```
   Fake model server for llm-api, with course-model, course-embed
     Loading the embedding model...
     OpenAI-compatible base URL: http://127.0.0.1:8100/v1
     Anthropic-style messages:   http://127.0.0.1:8100/v1/messages
     Embeddings:                 http://127.0.0.1:8100/v1/embeddings, with course-embed
     Any key that isn't empty works, for example course-test-key. It never calls a real model.
   Ready: http://127.0.0.1:8100/v1  (press Ctrl+C to stop it)
   ```

   You may see a warning about **unauthenticated requests** to the HF Hub,
   saying to set a `HF_TOKEN`. Ignore it: this model is public, so no token is
   needed.
3. Leave it running, and go back to your **first** terminal.

It answers chat requests from a script, and embeddings with a real embedding
model (`course-embed`). For each request it prints a line, like
`POST /v1/chat/completions -> 200  (rule 'undo-grounded')`.

It knows a few questions. Three are answered from the lessons: "How do I undo
my last commit?", "What does a KeyError mean?" and "How do I run one test file
with pytest?". Two more are there to test your API:

- "How do I resolve a merge conflict?" is **slow**: the whole answer takes 2
  seconds, and streamed it comes a word every 0.1 seconds.
- "How do I catch an exception?" always **fails**, with a 503 ("overloaded"),
  like a busy provider.

To stop it, click in its terminal and press **Ctrl+C**.

If it says `Port 8100 is already in use`, a fake model is already running in
another terminal, maybe one you started for an earlier module. The message says
which module it serves, and so does the first line in that terminal:

- **`llm-api`**: it's this module's. Use that one.
- **Another module**: its recorded replies are for that module. Click in its
  terminal, press **Ctrl+C**, and run the command above again.
- If you can't find it, run this one on another port:
  `uv run course fake-llm llm-api --port 8101`. Then use `8101` in place of
  `8100` in `LLM_BASE_URL` in `work/llm-api/.env`. If 8101 is taken too, any
  free port works: try 8102, then 8103.

## Your .env file

Your API reads its settings from a `.env` file, not from your code. Copy the
example, in the course folder:

```bash
cp work/llm-api/.env.example work/llm-api/.env
```

```
LLM_BASE_URL=http://127.0.0.1:8100/v1
LLM_API_KEY=course-test-key
LLM_MODEL=course-model
LLM_EMBED_MODEL=course-embed
ASSISTANT_API_KEYS=course-api-key
```

The first four point the assistant at the fake model. The last one is new: the
keys **your** API accepts from its own clients (Task 4). Two different kinds of
key, then: `LLM_API_KEY` is your key **at the model provider**, which your
server sends; `ASSISTANT_API_KEYS` are the keys **your clients** send to you.

`course-test-key` and `course-api-key` only work here, so they're no secret. A
real key is, and it goes in a `.env` file too. So a `.env` file must **never**
be committed. The `.gitignore` at the top of the course folder has a line
`.env`, which covers a `.env` in any folder. Check that Git ignores yours:

```bash
git check-ignore -v work/llm-api/.env
```

```
.gitignore:21:.env	work/llm-api/.env
```

If the command prints nothing, put a line `.env` back in the `.gitignore` at the
top of the course folder. The checks fail if Git tracks a `.env` file, and if a
file in `work/llm-api/` looks like it holds a real key.

In Task 5 you'll put a real model's settings in a second `.env`, at the top of
the course folder. The assistant reads the one in `work/llm-api/` first, and a
setting it already has is never replaced, so trying your API keeps using the
fake model.

## FastAPI in one file

Your starter has two files of code:

- **`assistant.py`**, given code, the same in every production module: the
  course's Q&A bot from *Retrieval-augmented generation (RAG)*, grown into one file.
  `load_settings()` reads `.env`, `connect()` makes one HTTP client,
  `build_index()` embeds the lessons' 256 chunks (and keeps the vectors on disk,
  so the next start is quick), and `answer(client, index, settings, question)`
  retrieves, asks and cites. It talks to the model over HTTP only. You don't
  change it.
- **`app.py`**, your file: the API around it.

Here is the smallest FastAPI app there is (read, don't type):

```python
from fastapi import FastAPI

app = FastAPI()


@app.get("/hello")
def hello():
    return {"message": "Hi!"}
```

`app = FastAPI()` makes the application. `@app.get("/hello")` is a
**decorator**: the line above a `def` that hands the function to something
else. Here it tells FastAPI "when a `GET /hello` arrives, call this function".
FastAPI calls such a function a **path operation**. Whatever it returns (a
dictionary, a list, a Pydantic model) becomes the JSON body of the response,
with status 200.

Your first endpoint, `/health`, is one of these. Platforms that run your
service (like Render, in *Deployment*) call it every few seconds to see that
your server is alive, and the version tells you which commit is running:

```python
@app.get("/health")
def health():
    """Is the server up, and which version of the code is it running?"""
    return {"status": "ok", "version": os.environ.get("APP_VERSION", "dev")}
```

`os.environ.get("APP_VERSION", "dev")` reads the setting `APP_VERSION`, or gives
`"dev"` when it isn't set (see *Configuration from the environment*).

**Trying it without a server.** FastAPI's `TestClient` sends requests straight
to your app, in the same program: no port, no network. It's what the checks
use. Once Task 1 is done, at the Python prompt, in the course folder:

```python
>>> import sys; sys.path.insert(0, "work/llm-api")
>>> from fastapi.testclient import TestClient
>>> from app import app
>>> client = TestClient(app)
>>> client.get("/health").json()
{'status': 'ok', 'version': 'dev'}
```

(The first line lets Python find `app.py` and `assistant.py` in `work/llm-api/`.)

## Running it with uvicorn

A FastAPI app is a Python object; something has to listen on a port, read the
HTTP requests that arrive, and hand them to it. That's an **ASGI server** (ASGI
is the standard way a Python web server hands requests to an async app), and
the one everybody uses with FastAPI is **uvicorn**. You'll run it in Task 1;
this is what it looks like. In your first terminal, with the fake model running
in the second:

```bash
cd work/llm-api
uv run uvicorn app:app --port 8000 --no-access-log
```

```
INFO:     Started server process [64531]
INFO:     Waiting for application startup.
Indexed 256 chunks: 0 embedded, 256 from the cache.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
```

`app:app` means "in the file `app.py`, the variable `app`". `--port 8000` picks
the port. `--no-access-log` turns off uvicorn's own line per request, because
your app prints a better one (see *Logging to stdout*). (The "Indexed" line
comes from Task 2, once the app builds its index at startup.) The server keeps
running until you press **Ctrl+C**, so you need a **third terminal** to send it
requests: click the `+` again. In it:

```bash
curl -s http://127.0.0.1:8000/health
```

```
{"status":"ok","version":"dev"}
```

Now open <http://127.0.0.1:8000/docs> in your browser. (In a GitHub Codespace,
the **Ports** tab shows port 8000: click its globe icon.) FastAPI writes this
page for you: every endpoint, the body it expects, the answers it gives, and a
**Try it out** button. It's built from an **OpenAPI** description of your API,
at `/openapi.json`, which other tools read to make clients in any language.

A few more uvicorn options you'll meet:

- `--reload` restarts the server whenever you save a file. Handy while you
  write code; never in production.
- `--host 0.0.0.0` listens on every network interface, not only this computer
  (`127.0.0.1`, the default). A server in a container needs it; *Deployment*
  uses it.
- `--workers 4` starts four **processes**, each with its own copy of your app.
  More processes use more CPU cores, but each one also has its **own memory**:
  its own copy of the index and its own counters (see *Rate limits and
  quotas*). A small free server, like Render's (0.1 CPU, 512 MB), runs one.

To stop the server, click in its terminal and press **Ctrl+C**. After you change
`app.py`, stop it and start it again (or use `--reload`).

## Request and response models

`/ask` takes a JSON body. You describe its shape with a **Pydantic model**, as
in *Type hints and Pydantic*, and FastAPI does the rest:

```python
class Question(BaseModel):
    question: str = Field(min_length=1, max_length=500)


class Answer(BaseModel):
    answer: str
    citations: list[str]
    model: str | None
    usage: dict | None
```

When an endpoint has a parameter whose type is a model, like
`def ask(body: Question)`, FastAPI reads the request's body as JSON, checks it
against `Question`, and gives you a `Question`: `body.question` is the text.
If the body doesn't fit (no `question`, not text, empty, or over 500
characters), FastAPI answers **422 Unprocessable Content** by itself, and your
function never runs. (curl and older tools call it *Unprocessable Entity*: the
same code, under its old name.)

```
$ curl -s -H "Authorization: Bearer course-api-key" -H "Content-Type: application/json" \
    -d '{"question": ""}' http://127.0.0.1:8000/ask
{"detail":[{"type":"string_too_short","loc":["body","question"],"msg":"String should have at least 1 character","input":"","ctx":{"min_length":1}}]}
```

The limit of 500 characters isn't only tidiness: every character you accept is
sent to the model, and you pay for it.

`Answer` is the other way round: the shape of what you send back. Write it after
the `def` line, `def ask(body: Question) -> Answer:`, and FastAPI checks what
the function returns against it, and sends **only** `Answer`'s fields.
`assistant.answer()` gives back more (`question`, and the retrieved `chunks`,
thousands of characters): with `-> Answer`, they stay on your server.
`model` and `usage` may be `None`: when retrieval is weak, the assistant says
"I don't know" without asking any model.

## Doing slow work once: lifespan

Building the index takes time: the first time, 256 chunks are embedded (three
requests to the model API, though Gemini counts them as 256: see *Real
models*); after that, they're read from the cache on disk. Either way you
don't want to do it for **every** request. Nor do you want a new HTTP client
for each one: a client keeps its connections open and reuses them, which saves
the time of opening a new one each time.

FastAPI's **lifespan** runs code once when the server starts, and once when it
stops:

```python
@asynccontextmanager
async def lifespan(app):
    settings = assistant.load_settings()
    app.state.settings = settings
    app.state.client = assistant.connect(settings)
    app.state.index = assistant.build_index(app.state.client, settings)
    yield
    app.state.client.close()


app = FastAPI(title="Course assistant API", lifespan=lifespan)
```

Everything before `yield` runs at startup, before the first request is
answered; everything after it runs when the server stops (Ctrl+C). It's a
generator, like the ones in *Files and paths*, used as a "before and after"
pair: that's what `@asynccontextmanager` makes of it.

`app.state` is a place to keep things for the whole app. Every endpoint can
read `app.state.index`; the given `retrieve()` in your starter does too.

## def or async def

FastAPI lets you write an endpoint as a plain `def` or as an `async def`. They
run very differently, and the wrong one can freeze your whole server.

- An **`async def`** endpoint runs on the **event loop**, the one thread that
  takes every request in turn (as in *Async Python*). That's fast, as long as
  the function only waits with `await`: while it waits, the loop serves other
  requests.
- A plain **`def`** endpoint runs in a **thread pool** (40 threads by default):
  FastAPI hands it to a spare thread, and the event loop goes straight back to
  other requests.

`assistant.answer()` is **blocking**: it uses `httpx.Client`, the synchronous
client, and while it waits for the model, the thread it runs on can do nothing
else. In a `def` endpoint that's fine: one pool thread waits, and the others
serve everyone else. In an `async def` endpoint, the thread that waits is the
event loop itself, and **every** request waits with it.

Measured on an Apple M1 laptop, with the fake model's slow question (2
seconds), and a `GET /health` sent 0.3 seconds after it started:

| `ask` is... | `/health` took | 5 slow questions at once took |
|---|---|---|
| `def` | 0.015 to 0.027 s | 2.09 s |
| `async def` | 1.73 to 1.77 s | 10.11 s |

With `async def`, a health check waited for somebody else's question, and five
questions were answered one after another. A platform that sees `/health` time
out decides your server is dead.

The rule: **inside `async def`, never call something that blocks** (a
synchronous HTTP client, `time.sleep`, a slow computation). If you must, run it
in a thread: `await asyncio.to_thread(function, argument)`, from *Async
Python*. Or make the endpoint a plain `def`. `/ask` is a `def`. The stream, in
Task 3, has to be `async def`, so it runs `retrieve()` in a thread and talks to
the model with `httpx.AsyncClient`.

## Status codes for errors

Your API can fail in several ways, and each has its own status code, so a client
can tell what happened without reading the text:

| Code | Name | Means | Here |
|---|---|---|---|
| 401 | Unauthorized | Who are you? No key, or a wrong one. | Task 4 |
| 403 | Forbidden | I know who you are, and you may not. | (not used here) |
| 422 | Unprocessable Content | The body doesn't fit the request model. | FastAPI, by itself |
| 429 | Too Many Requests | Slow down; `Retry-After` says for how long. | Task 6 |
| 500 | Internal Server Error | Your code crashed. | a bug |
| 502 | Bad Gateway | The server behind mine (the model API) failed. | Task 2 |
| 503 | Service Unavailable | I'm overloaded or starting; try again later. | |
| 504 | Gateway Timeout | The server behind mine didn't answer in time. | |

When the model API says no, `assistant.answer()` raises `AssistantError`, with
the provider's status and message. When it doesn't answer at all (it's down, or
slower than the client's timeout), httpx raises its own error, an
`httpx.HTTPError` such as `httpx.ReadTimeout`. Left alone, either would crash
your endpoint: the client gets a **500**, which says "a bug in my code". It
isn't one, so catch both and answer **502**, with an `HTTPException`:

```python
    except (assistant.AssistantError, httpx.HTTPError) as err:
        print(f"The model API failed: {err}", file=sys.stderr)
        raise HTTPException(status_code=502, detail=SAFE_ERROR) from None
```

**Never pass the provider's message on.** It's about **your** account at the
provider, and can hold request ids, project names and, with some providers, the
start of your key. Your clients get `SAFE_ERROR`, a fixed sentence from the
starter; the real reason goes to your server's own log (`sys.stderr`), where
only you see it:

```
$ curl -s -i -H "Authorization: Bearer course-api-key" -H "Content-Type: application/json" \
    -d '{"question": "How do I catch an exception?"}' http://127.0.0.1:8000/ask
HTTP/1.1 502 Bad Gateway
...
{"detail":"The model API failed. Try again in a minute."}
```

and in the server's terminal:

```
The model API failed: the model API answered 503: The model is overloaded. Please try again later. (request req_7f3a9c, project course-demo-project)
```

(`from None` hides the original error from the traceback. A timeout fits
**504** better: you may catch `httpx.TimeoutException` first, in an `except` of
its own, and answer 504.)

## Logging to stdout

When something goes wrong at 3 in the morning, the log is all you have. A good
practice from the **Twelve-Factor App** guidelines: your app writes its log to
**stdout** (plain `print`), one event per line, and never manages log files
itself. Whatever runs it (your terminal, Docker, Render) collects stdout, keeps
it and lets you search it.

Each line is **JSON**, so a program can search it (`status` 502, `ms` over
1000). FastAPI's **middleware** runs around every request:

```python
@app.middleware("http")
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
```

`call_next(request)` passes the request on to the endpoint and gives back its
response; the code around it runs before and after. That's how it sees every
request, even a 401 or a 422 that never reaches your function:

```
{"method": "POST", "path": "/ask", "status": 200, "ms": 166.6, "request_id": "d85bc93657a8436aacaf40d0267ddc08"}
{"method": "POST", "path": "/ask", "status": 422, "ms": 1.6, "request_id": "79bc505cb2ad42c5952a6979c1d1c03e"}
```

- The **request id** is a random, unique name for this request. It goes back to
  the client as the `X-Request-ID` header, so when a user reports a problem,
  they can give you the id, and you find the line.
- **A crash is logged too.** When your endpoint raises an error that nothing
  catches, `call_next` raises it again here, and there's no response to read.
  `finally` (from *Errors and exceptions*) runs anyway, so the line is printed
  with `"status": 500`, and the error goes on to uvicorn, which prints its
  traceback. That 500 has no `X-Request-ID` header: the response for it is
  made after your middleware has given up.
- `flush=True` writes the line now, instead of keeping it in a buffer.
- **What never goes in a log:** keys, passwords, and the headers that carry
  them, and whole URLs (some clients put keys in them): only
  `request.url.path`. Logs are kept for a long time and read by many people.
- For a stream, `ms` is the time until the response **started**, not until the
  last word: `call_next` returns as soon as the headers are ready.

## Configuration from the environment

Your code never holds a URL, a key or a limit. It reads them from **environment
variables**, so the same code runs on your laptop (the fake model), in the
checks (their own fake), and in production (a real provider), with nothing
changed but the settings:

- `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` and `LLM_EMBED_MODEL`, read by
  `assistant.load_settings()`;
- `APP_VERSION`, the version `/health` reports (in *Deployment*, the commit);
- `ASSISTANT_API_KEYS`, the keys your API accepts (Task 4).

On your computer they come from `.env` (`load_settings()` loads it: the one in
`work/llm-api/` first, then the course folder's). On a server, the platform
sets them, and no `.env` file exists. A setting that's already in the
environment always wins over the file.

## Streaming with server-sent events

A model writes its answer a few words at a time. A real one can take 5 or 10
seconds for a long answer: a user staring at nothing for that long thinks it's
broken. **Streaming** sends each piece as soon as the model writes it.

You streamed **from** a model in *Your first model call*: the answer came as
**server-sent events** (SSE). Now your API streams **to** its own clients, the
same way. SSE is plain HTTP: the response's `Content-Type` is
`text/event-stream`, and its body is a series of **events**, each a few lines
and then a blank line:

```
event: token
data: {"text": "Run"}

event: token
data: {"text": " `git"}

event: token
data: {"text": " reset"}
```

`event:` names the kind of event; `data:` carries its content, here JSON. Your
stream sends three kinds:

| Event | `data` |
|---|---|
| `token` | `{"text": "..."}`: the next piece of the answer |
| `done` | `{"citations": [...], "usage": {...}}`: once, at the end |
| `error` | `{"detail": "..."}`: the model failed halfway |

`error` is an event, not a status code, because by then it's too late for one:
the status (200) and the headers went out with the first event.

**Why SSE, not WebSockets?** A **WebSocket** is a two-way connection: both
sides can send at any time, for as long as it stays open. It's the right tool
for a chat room or a game. Here only the server talks, once per question, and
SSE does that with a normal HTTP request: your auth, your logs, proxies (servers
in between that pass requests on) and load balancers (which share requests out
among several copies of a server) all work as for any other request.
(Browsers' built-in `EventSource` only sends `GET`s, with no `Authorization`
header, so a web page reads this stream with `fetch()` instead. A Python
client uses `httpx.stream`.)

FastAPI has SSE built in (since version 0.135): give the endpoint
`response_class=EventSourceResponse`, and have it **yield** events:

```python
@app.post("/ask/stream", response_class=EventSourceResponse)
async def ask_stream(body: Question, request: Request):
    """The same answer, streamed as server-sent events."""
    async for event in stream_answer(request, body.question):
        yield event
```

Each `ServerSentEvent(event="token", data={"text": piece})` you yield becomes
one event; FastAPI writes `data` as JSON. It also sets `Cache-Control: no-cache`
and sends a keep-alive comment (`: ping`) every 15 seconds when nothing else
was sent, so a proxy doesn't close a quiet connection.

## Async generators

`stream_answer` is an **async generator**: an `async def` with `yield` in it.
It's a generator, as in *Files and paths* (each `yield` hands one item to
whoever is looping over it, then waits there for the next request), and it's
async, as in *Async Python* (it can `await` while it waits). You loop over one
with **`async for`**, as the endpoint above does.

It reads the model's stream with `httpx.AsyncClient`, the async client from
*Async Python*. Its `stream()` method, in an `async with`, gives the response
as soon as the headers arrive, and `response.aiter_lines()` gives each line as
it comes:

```python
async with state.stream_client.stream("POST", "/chat/completions", json=body) as response:
    async for line in response.aiter_lines():
        ...
```

That client is made once, in the lifespan, next to the other one:

```python
    app.state.stream_client = httpx.AsyncClient(
        base_url=settings["base_url"], timeout=app.state.client.timeout,
        headers={"Authorization": f"Bearer {settings['api_key']}"})
```

with the same timeout as the other one, and closed when the server stops:
`await app.state.stream_client.aclose()`.

Each line from the model is a chunk, as in *Your first model call*:
`data: {...}` with the new text in `["choices"][0]["delta"]["content"]`, then
`data: [DONE]`. Two more things:

- **Usage.** A streamed answer only says how many tokens it used when the
  request asks, with `"stream_options": {"include_usage": True}`. Then one more
  chunk comes at the end, with `"choices": []` and the `usage`. Keep the last
  `usage` you see: providers differ in which chunks carry it.
- **Citations** come at the end, once the whole text is there:
  `assistant.cite(text, chunks)`.

Here is all of `stream_answer`:

```python
async def stream_answer(request, question):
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
```

Line by line:

- `await asyncio.to_thread(retrieve, question)`: `retrieve()` (given) embeds
  the question with the **blocking** client, so it runs in a thread (see *def
  or async def*).
- Under the threshold, "I don't know", with no model call, as
  `assistant.answer()` does.
- `return` in a generator just ends it.
- `response.is_error` is true for a 4xx or 5xx from the model: then there's no
  stream to read, only an error.
- The `try` around it all catches an `AssistantError` (the embeddings failed)
  and an `httpx.HTTPError` (the connection to the model broke halfway), and
  ends the stream with an `error` event instead of a crash, so the client isn't
  left waiting.

## When the client goes away

A user closes the tab, or a script hits Ctrl+C, halfway through an answer. If
your server doesn't notice, it keeps reading the model's stream to the end,
for nobody, and the provider bills every token. Multiply by many users, or by
an attacker who starts long answers and hangs up on purpose, and that's
**Unbounded Consumption (LLM06 in OWASP's 2026 Top 10 for LLM Applications)**:
an app that lets requests use resources (tokens, money, CPU) without limit.

![The lighthouse office just after dusk: one far island's cottage has gone dark, yet a procession of small lit balloons, each carrying one glowing page, still floats out toward it and on past it over the empty sea, where some already float dark on the water, while the great lamp burns on and the keeper, head down, lets another go: a server that hasn't noticed its client is gone keeps the model writing, and the bill running, for nobody.](images/pages-for-nobody.webp)

Two things stop it:

1. **`async with` around the model's stream.** However the block is left
   (the loop ends, `return`, an error, or the generator being stopped), it
   closes the connection to the model, and the model stops writing. Without it,
   nothing closes that connection.
2. **Asking.** `await request.is_disconnected()` is `True` once the client has
   gone. The loop asks before each line, and returns.

What really happens, measured with uvicorn: when the client hung up after 10
of the slow question's words, FastAPI noticed by itself, and **cancelled** the
generator within a millisecond (an `asyncio.CancelledError` at its next
`await`). The `async with` then closed the model's stream. So with FastAPI's
SSE, the cancel usually comes first, and the `is_disconnected()` question is a
second guard: it works for any code that reads a stream for a client, whoever
calls it, and the checks drive your `stream_answer` with a stand-in request to
test it. The `async with` is the part that must never be missing.

In Task 3, once your stream works, try it: with your server running, start the
slow question streaming, and press **Ctrl+C** after a few words:

```bash
curl -N -H "Authorization: Bearer course-api-key" -H "Content-Type: application/json" \
    -d '{"question": "How do I resolve a merge conflict?"}' http://127.0.0.1:8000/ask/stream
```

(`-N` shows each event as it arrives.) When you stop curl, your server stops
reading the model's stream and closes it, so the model can stop writing. Many
hosted providers then stop counting tokens, but not all do: a rate limit per
key (see *Rate limits and quotas*) bounds the cost either way.

## API keys

Your API spends your money at the provider on every question. Open to anyone,
it would be found (bots scan the internet for open ports all day) and used. So
`/ask` and `/ask/stream` need a **key**: a long secret string that each client
sends in a header,

```
Authorization: Bearer course-api-key
```

"Bearer" means "whoever holds this key may use it", like a ticket, so it must
only travel over **HTTPS**: over plain `http://`, anyone on the network between
the client and your server can read it. `http://127.0.0.1` is fine, because
the request never leaves your computer; an API on the internet is always
`https://`.

FastAPI's `HTTPBearer` reads that header for you, and a **dependency**
(`Depends`) runs it before your endpoint:

```python
bearer = HTTPBearer(auto_error=False)


def require_key(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    """The caller's API key, if it's one of ASSISTANT_API_KEYS; otherwise a 401."""
    given = credentials.credentials if credentials else ""
    for key in app.state.api_keys:
        if secrets.compare_digest(given.encode(), key.encode()):
            return key
    raise HTTPException(status_code=401, detail="Missing or invalid API key.",
                        headers={"WWW-Authenticate": "Bearer"})
```

An endpoint that needs it takes a parameter
`key: Annotated[str, Depends(require_key)]`. Before calling the endpoint,
FastAPI calls `require_key`, which calls `bearer`: dependencies can have
dependencies. If `require_key` raises, the endpoint never runs; if it returns,
`key` is what it returned. `/health` doesn't take it, so it stays open: the
platform that checks it has no key.

- **`auto_error=False`**: `HTTPBearer` gives `None` for a missing or malformed
  header instead of refusing by itself, so **your** code gives one answer, with
  one message, for every bad key.
- **401 with `WWW-Authenticate: Bearer`**: "who are you?", and what kind of key
  to send. Not 403, which means "I know who you are, and you may not".
- **`secrets.compare_digest`**, never `==`. `==` stops at the first letter that
  differs, so a wrong key that starts right takes a tiny bit longer to refuse.
  Over thousands of tries, an attacker can measure that, and guess the key a
  letter at a time (a **timing attack**). `compare_digest` takes the same time
  however much matches. It compares bytes (`.encode()`): given text with a
  letter outside ASCII (like `é`), it raises a `TypeError`, and any client can
  send one.

The keys come from `ASSISTANT_API_KEYS`, separated by commas, read in the
lifespan:

```python
    keys = os.environ.get("ASSISTANT_API_KEYS", "")
    app.state.api_keys = [key.strip() for key in keys.split(",") if key.strip()]
```

Several keys, so each client gets its own, and you can take one away without
disturbing the others. `if key.strip()` matters: `"".split(",")` is `[""]`, a
list with one empty key in it, which an empty `Bearer` header would match. With
no keys set, nobody gets in: it fails **closed**.

```
$ curl -s -i -H "Content-Type: application/json" \
    -d '{"question": "How do I undo my last commit?"}' http://127.0.0.1:8000/ask
HTTP/1.1 401 Unauthorized
...
www-authenticate: Bearer
...
{"detail":"Missing or invalid API key."}
```

**Storing keys properly.** Here the keys sit in a setting, as they are. A real
service with many clients stores only a **hash** of each key (SHA-256, from
`hashlib`), like passwords: it hashes the key a client sends and looks the
hash up. A stolen database then holds no usable keys. The service shows a new
key once, when it's made, and never again.

**OAuth, in one paragraph.** API keys suit programs calling your API. When
**people** sign in ("Sign in with Google"), the standard is **OAuth 2.0** with
**OpenID Connect**: the user logs in at an identity provider, which gives your
app a short-lived **token** (often a JWT) saying who they are; your API checks
the token's signature on each request. FastAPI has helpers for it
(`OAuth2PasswordBearer` and others), and services like Auth0 or your cloud's
own do the hard parts. It's more than this module needs.

**CORS, in one paragraph.** A web page on another site (say
`https://my-app.example`) can't call your API from the browser unless your API
allows it: browsers enforce a rule called the **same-origin policy**, and
**CORS** (Cross-Origin Resource Sharing) headers are how a server relaxes it.
FastAPI's `CORSMiddleware` adds them, for the sites you list
(`allow_origins=["https://my-app.example"]`). Never `["*"]` on an API with keys
or cookies. Programs like `curl` and `httpx` ignore CORS entirely: it only
protects users in a browser. Your API has no web page, so it doesn't need it.

## Rate limits and quotas

A key stops strangers. It doesn't stop one of your own clients (or someone who
stole their key) from sending a thousand questions a minute. That's
Unbounded Consumption again. Two limits, per key:

- **A rate limit**: at most N requests a minute. The classic way is a **token
  bucket**. Each key has a bucket that holds up to N tokens (here, permission
  slips, not the model's tokens), and it refills at N per minute, a little at a
  time. Each request takes one. An empty bucket means **429 Too Many
  Requests**. A key that was quiet can send a short burst of N at once; after
  that, one every 60/N seconds.
- **A quota**: at most T **model** tokens a day, counted from each answer's
  `usage.total_tokens`. That's what limits your bill.

Both answer 429 with a **`Retry-After`** header: a whole number of seconds to
wait (for the rate limit, until the bucket has a token again; for the quota,
until midnight, UTC). A good client, like the ones you wrote for model APIs,
waits that long.

Your counters live in the app's memory (`app.state`). That's enough for one
server process. With `--workers 4`, or two servers behind a load balancer,
each process has its own counters, so a key could send four times its limit,
and every restart forgets them all. Several instances need a **shared store**
that all of them read and update, like **Redis** (its `INCR` and key expiry
are made for this) or a database table. Optional Task 6 builds the in-memory
version.

Task 6's quota has two gaps, which are fine here. Tokens are counted after the
answer, so the request that goes over the quota is still answered in full. And
a stream whose client hangs up before the `done` event is never counted. A real
service **reserves** an estimate of the tokens before it calls the model, and
counts what was really used in a `finally:`, whatever happened to the request.

## Real models

The checks only ever use the fake model, but your API works with any provider
that has an OpenAI-compatible API, for chat and for embeddings. Only the
settings change, never your code:

| Provider | `LLM_BASE_URL` | `LLM_MODEL` | `LLM_EMBED_MODEL` |
|---|---|---|---|
| Google Gemini (free key) | `https://generativelanguage.googleapis.com/v1beta/openai/` | `gemini-3.5-flash-lite` | `gemini-embedding-001` |
| Ollama, on the machine your code runs on | `http://localhost:11434/v1` | `llama3.2:3b` | `nomic-embed-text` |

`LLM_MODEL` is the model's name, exactly as the provider's model list writes it.
If you get a 404, ask the provider for its list, `GET` on `/models` under your
`LLM_BASE_URL` with your key, and copy a name from it.

The embeddings now come from the provider too, so the first run embeds all 256
chunks there: three requests (100, 100 and 56 chunks). Gemini's free tier counts
each text as one request, though, so that's 256 of its 100 a minute and 1,000 a
day. The first index takes two or three minutes, with 429s that the assistant
waits out by itself (`(embeddings: 429, trying again in 30 s)`). The vectors are
kept in `.cache/assistant/` in the course folder, shared by every module, so you
pay the 256 once: later runs, in this module and others, embed only the
questions (one text each). A new embedding model, or a new
`LLM_EMBED_DIMENSIONS`, is a new cache, and pays them again.

A real key is a secret: it stays in `.env`, which Git ignores. Never paste it
into `app.py`, a commit, or a chat. If a key ever gets committed, delete it from
the file and commit, and treat the key as leaked even if you never pushed: the
old commit still holds it, in your Git history. Delete it on the provider's
website, and make a new one.

## Functions

The rules from *Your first Python functions* still hold. Three things to know
for this module:

- **Keep the names and the `def` lines the lesson gives.** The checks look for
  `app`, `health`, `ask`, `stream_answer(request, question)`, `require_key`
  and, in `app.state`, `settings`, `client`, `index`, `stream_client` and
  `api_keys`. The given `retrieve()` reads `app.state` too.
- **Decorators go on the line right above their `def`**, at the left edge:
  `@app.get("/health")`, then `def health():`.
- **`return` gives a value back**; `print()` only shows it. An endpoint returns
  what the client gets.

## Try your function

Before you ask the course to check your work, try your API yourself. You need
three terminals:

1. the fake model (see *Start the fake model*);
2. your server: `cd work/llm-api`, then
   `uv run uvicorn app:app --port 8000 --no-access-log`;
3. a client: `curl` commands like the ones in this lesson, from any folder.

After you change `app.py`, go to the server's terminal, press **Ctrl+C**, and
start it again (the Up arrow key brings the command back). An error while it
starts (in your lifespan) shows up there, as a traceback; so does an error in an
endpoint, while curl gets `Internal Server Error`.

Or, without a server, at the Python prompt in the course folder (the fake model
must be running for anything after Task 1):

```python
>>> import sys; sys.path.insert(0, "work/llm-api")
>>> from fastapi.testclient import TestClient
>>> from app import app
>>> client = TestClient(app).__enter__()
>>> client.post("/ask", json={"question": "What does a KeyError mean?"}, headers={"Authorization": "Bearer course-api-key"}).json()["citations"]
['python-errors#6']
```

`__enter__()` runs the lifespan, as a server does when it starts. After you
edit `app.py`, type `exit()` and paste the lines again: Python loads a file once.

Don't leave test lines like `print(health())` at the bottom of `app.py`: the
checks load your whole file, and a stray line runs as soon as it loads.

## Reading an error

Read a traceback from the bottom up: the last line says **what** went wrong,
the `File` lines above it say **where**. These are the ones you'll meet:

| What you see | What it usually means |
|---|---|
| `curl: (7) Failed to connect to 127.0.0.1 port 8000` | Your server isn't running: start it in its own terminal (see *Try your function*). |
| `httpx.ConnectError: [Errno 61] Connection refused`, then `Application startup failed`, when your server starts (111 on Linux) | The fake model isn't running: start it in your second terminal. |
| `AssistantError: the model API answered 502: course live couldn't reach localhost:11434: [Errno 111] Connection refused` | In Task 5, with Ollama: Ollama isn't running on the machine your code runs on. Start it (`ollama serve` in another terminal), and in a Codespace, install it there (see Task 5). |
| `ERROR: Error loading ASGI app. Could not import module "app".` | uvicorn runs from the folder you're in: `cd work/llm-api` first. |
| `ERROR: [Errno 48] error while attempting to bind on address ('127.0.0.1', 8000): [errno 48] address already in use` (98 on Linux) | Something already listens on port 8000, maybe your server in another terminal. Stop it, or use `--port 8001`. This comes only after `Application startup complete`, once the index is built: until then, curl reaches whatever else is on that port. |
| `httpx.ReadTimeout: timed out`, then `Application startup failed`, when your server starts (in Task 5, then `Your API stopped before it was ready`) | The model took longer than the assistant waits for one request: `LLM_TIMEOUT` seconds, 60 if it isn't set. Ollama on a CPU can take minutes to embed the lessons' chunks. Add `LLM_TIMEOUT=600` to the `.env` at the top of the course folder, and run it again: the chunks already embedded are kept, so it carries on where it stopped. |
| `The model API failed: timed out`, in your server's terminal | The same, for one question: your 502. Set `LLM_TIMEOUT` as in the row above. |
| `fatal: pathspec 'work/llm-api' did not match any files` | You're in `work/llm-api/`: Git and `course` commands run in the course folder. `cd ../..` first. |
| `AssistantError: LLM_BASE_URL, ... isn't set` | There's no `.env` in `work/llm-api/`: copy `.env.example` to `.env`. |
| `AttributeError: 'State' object has no attribute 'index'` | The lifespan didn't put it in `app.state` (Task 2). |
| `{"detail":"Not Found"}` | No endpoint has that method and path: check both, and that the decorator is right above its `def`. |
| `{"detail":"Method Not Allowed"}` | The path exists with another method: `/ask` is a `POST` (`curl -d ...`). |
| `{"detail":[{"type":"missing","loc":["body","question"],...` | The body has no `question`, or isn't JSON: send `-H "Content-Type: application/json"`. |
| `{"detail":"Missing or invalid API key."}` | No `Authorization: Bearer ...` header, or a key not in `ASSISTANT_API_KEYS`. |
| `{"detail":"The model API failed. Try again in a minute."}` | Your 502: the server's terminal says why. On the fake, only the exception question does this. |
| `The model API failed: the model API answered 429: ...` | A real model's free tier allows only so many requests a minute, and a day. If the message says "per day", run it again tomorrow: the vectors made so far are cached. Otherwise, wait a minute, then try again. |
| `The model API failed: the model API answered 402: ...` | The key's project has billing turned on, with no credit. Make a new key in a new project on the free tier. |
| `TypeError: comparing strings with non-ASCII characters is not supported` | Compare bytes: `secrets.compare_digest(given.encode(), key.encode())`. |

## Your project

You'll build the **assistant API** in `work/llm-api/app.py`. The starter
already has:

- every import you'll need, and `SAFE_ERROR`;
- `lifespan`, empty for now, and `app = FastAPI(title="Course assistant API",
  lifespan=lifespan)`;
- `retrieve(question)`, given: the chunks for a question, best first;
- a comment where each of your parts goes, like
  `# Task 2: the models Question and Answer go here.`

`work/llm-api/assistant.py` (the assistant) and `work/llm-api/live.py` (what
Task 5 runs) are given too.

**Before you start: the last required task needs a real model.** Tasks 1 to 4
run on the fake model, but Task 5 runs your API on a real one, and the module
isn't complete without it. For that you need either a free API key (Google
Gemini: a sign-up in the browser, no card) or Ollama, which runs a small model
on the machine your code runs on, with no key (a download of about 2.3 GB, with
its embedding model). Task 5 walks you through both.

You started the module at the top of this lesson. (If not, run
`uv run course start llm-api` now.)

**First, the quiz.** Answer the questions in `work/llm-api/quiz.yaml`, then
check it:

```bash
uv run course check llm-api
```

The project is only graded once the quiz passes. Wrong answers come with a link
to the section to re-read.

**How every task works.** Write the task's parts in `work/llm-api/app.py`,
**save**, **try** them (see *Try your function*), then **commit** and
**check**. Run the Git and `course` commands in the course folder, not in
`work/llm-api/`, where your server's terminal is: in a terminal that's there,
run `cd ../..` first.

```bash
uv run course check llm-api
```

The checks don't use your fake model, your `.env` or your server: they start
their own fake model, set their own settings, and send requests to your app
with `TestClient`. A check of every task takes a few minutes, mostly starting
the fake model. Each task gets a ✓ when its checks pass.

### Task 1: A health endpoint

`GET /health` says the server is up, and which version it runs, with no key:

```
$ curl -s http://127.0.0.1:8000/health
{"status":"ok","version":"dev"}
```

1. Make your `.env` and check Git ignores it (see *Your .env file*).
2. In `app.py`, replace `raise NotImplementedError  # Task 1` in `health()` with
   one line:

   ```python
   return {"status": "ok", "version": os.environ.get("APP_VERSION", "dev")}
   ```

3. Start the server (see *Running it with uvicorn*; it needs no fake model yet)
   and try it with curl, and at <http://127.0.0.1:8000/docs>. Then stop the
   server, start it again with a version, and look:
   `APP_VERSION=3f9a2c1 uv run uvicorn app:app --port 8000 --no-access-log`.

Commit, check and push. `git status -uall` should list `app.py`, `assistant.py`,
`live.py`, `quiz.yaml` and `.env.example`, but **not** `.env`:

```bash
git status -uall
git add work/llm-api
git commit -m "llm-api: a health endpoint"
uv run course check llm-api
git push
```

### Task 2: An ask endpoint

`POST /ask` answers a question with its citations (see *Request and response
models* to *Configuration from the environment*). Every request prints a line
of JSON. Once Task 4 is done, it needs a key; send one from now on, so your
commands keep working:

```
$ curl -s -H "Authorization: Bearer course-api-key" -H "Content-Type: application/json" \
    -d '{"question": "What does a KeyError mean?"}' http://127.0.0.1:8000/ask
```

1. **The models.** Replace `# Task 2: the models Question and Answer go here.`
   with `Question` and `Answer`, from *Request and response models*.
2. **The lifespan.** Replace `# Task 2: load the settings, connect, and build the
   index here.` with the four lines before `yield` in *Doing slow work once:
   lifespan*, and `# Task 2: close the client here.` with
   `app.state.client.close()`. Keep them indented 4 spaces, inside the function.
3. **The middleware.** Replace `# Task 2: the middleware log_requests goes
   here.` with `log_requests`, from *Logging to stdout*.
4. **The endpoint.** Replace `# Task 2: the endpoint ask goes here.` with:

   ```python
   @app.post("/ask")
   def ask(body: Question) -> Answer:
       """Answer a question about the lessons, with citations."""
       state = app.state
       try:
           result = assistant.answer(state.client, state.index, state.settings, body.question)
       except (assistant.AssistantError, httpx.HTTPError) as err:
           print(f"The model API failed: {err}", file=sys.stderr)
           raise HTTPException(status_code=502, detail=SAFE_ERROR) from None
       return result
   ```

   A plain `def` (see *def or async def*); `-> Answer` keeps the chunks on the
   server; the `except` turns the model's failure into a safe 502 (see *Status
   codes for errors*).
5. Start the fake model and your server. The server's terminal should say
   `Indexed 256 chunks` before `Application startup complete`. Ask the three
   questions the fake knows, the pasta question ("What's a good recipe for
   pasta?": "I don't know", with no model call), an empty question (422), and
   the exception question (502, and the real reason in the server's terminal).
   Read the JSON lines your server prints.
6. See the freeze for yourself: change `def ask` to `async def ask`, restart the
   server, and in two more terminals, send the slow question ("How do I resolve
   a merge conflict?") and, straight after, `curl -s
   http://127.0.0.1:8000/health`. Then put `def` back.

Commit, check and push:

```bash
git add work/llm-api
git commit -m "llm-api: an ask endpoint"
uv run course check llm-api
git push
```

### Task 3: Stream answers

`POST /ask/stream` sends the answer as it's written (see *Streaming with
server-sent events* to *When the client goes away*):

```
$ curl -s -N -H "Authorization: Bearer course-api-key" -H "Content-Type: application/json" \
    -d '{"question": "How do I undo my last commit?"}' http://127.0.0.1:8000/ask/stream
event: token
data: {"text": "Run"}

event: token
data: {"text": " `git"}

event: token
data: {"text": " reset"}

...

event: done
data: {"citations": ["git-undo#8", "git-undo#9"], "usage": {"prompt_tokens": 1180, "completion_tokens": 62, "total_tokens": 1242, "prompt_tokens_details": {"cached_tokens": 0, "audio_tokens": 0}, "completion_tokens_details": {"reasoning_tokens": 0, "audio_tokens": 0, "accepted_prediction_tokens": 0, "rejected_prediction_tokens": 0}}}
```

On the M1 laptop, the first word arrived after 0.07 seconds, and the last after
1.37: the fake sends a word every 0.03 seconds.

1. **The async client.** In the lifespan, after the `app.state.index = ...`
   line, add the three lines that make `app.state.stream_client` (see *Async
   generators*). After `app.state.client.close()`, add
   `await app.state.stream_client.aclose()`.
2. **The stream.** Replace `# Task 3: stream_answer and the endpoint ask_stream
   go here.` with `stream_answer`, from *Async generators*, then two blank
   lines, then the endpoint `ask_stream`, from *Streaming with server-sent
   events*.
3. Restart your server and try the example above, then the pasta question, the
   exception question (an `error` event), and the slow one, stopped halfway
   with Ctrl+C (see *When the client goes away*). In your server's terminal,
   each stream's log line comes as soon as the stream starts, with an `ms` of a
   few milliseconds, even for the slow one.

Commit, check and push:

```bash
git add work/llm-api
git commit -m "llm-api: stream answers"
uv run course check llm-api
git push
```

### Task 4: Require an API key

`/ask` and `/ask/stream` refuse a caller without a valid key, with 401;
`/health` stays open (see *API keys*):

```
$ curl -s -i -H "Content-Type: application/json" \
    -d '{"question": "How do I undo my last commit?"}' http://127.0.0.1:8000/ask
HTTP/1.1 401 Unauthorized
...
www-authenticate: Bearer
...
{"detail":"Missing or invalid API key."}
```

1. **The keys.** In the lifespan, after the `stream_client` lines, add the two
   lines that read `ASSISTANT_API_KEYS` into `app.state.api_keys` (see *API
   keys*).
2. **The dependency.** Replace `# Task 4: bearer and require_key go here.` with
   `bearer` and `require_key`, from *API keys*.
3. **The endpoints.** Give both a key parameter, after the others:
   `def ask(body: Question, key: Annotated[str, Depends(require_key)]) -> Answer:`
   and
   `async def ask_stream(body: Question, request: Request, key: Annotated[str, Depends(require_key)]):`.
4. Restart your server. Try `/ask` with no key, a wrong key, and
   `course-api-key`; try `/health` with no key. Then stop the server, start it
   with two keys, `ASSISTANT_API_KEYS="course-api-key, second-key" uv run
   uvicorn app:app --port 8000 --no-access-log`, and try both. Look at the log
   lines: no key in them.

Commit, check and push:

```bash
git add work/llm-api
git commit -m "llm-api: require an API key"
uv run course check llm-api
git push
```

### Task 5: Run it on a real model

The last required task. So far your API has only met the fake model. Now run it
on a real one. Your code doesn't change: only the settings do.

The checks can't call a real model, so this task is checked through a
**record**. `uv run course live llm-api` runs `work/llm-api/live.py`, which
starts **your** API with uvicorn, in the background, on a free port, exactly as
a server would run it, with your real model's settings and a key made up for
the run. Then it's a client: it sends one question without a key (refused, no
model call), asks two questions with `/ask` and streams a third with
`/ask/stream`, and stops your server. That's **three** model calls (four at
most: a refused one is tried once more after 20 seconds), plus the embeddings.
Everything goes through a small recorder on your computer, which writes
`work/llm-api/live_run.json`: for each request, the status, the model, the
tokens used and the first 300 characters of the reply. It never records your
key, or the prompts you sent.

1. **Get a free key**: go to
   [aistudio.google.com/apikey](https://aistudio.google.com/apikey), sign in
   with a Google account, and click **Create API key**. The free tier needs no
   card. If a call fails with 402, the key's project has billing turned on with
   no credit: make a key in a new project, on the free tier.

   No key, or don't want one? Use Ollama: see the end of this task.
2. **Fill in `.env` at the top of the course folder**, next to
   `curriculum.toml` (not the one in `work/llm-api/`: that one stays on the
   fake model). If there's one already, from an earlier module, don't copy over
   it: open it and change its `LLM_` lines. If not, make it, and check that Git
   ignores it **before** your key goes in. In the course folder:

   ```bash
   cp work/llm-api/.env.example .env
   git check-ignore -v .env
   ```

   ```
   .gitignore:21:.env	.env
   ```

   If it prints nothing, put the line `.env` back in the `.gitignore` at the
   top of the course folder, and run it again. Now open the new `.env` in the
   editor and replace its `LLM_` lines with your provider's, your own key in
   place of `paste-your-key-here` (delete the `ASSISTANT_API_KEYS` line: the
   run makes its own key). For Gemini:

   ```
   LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
   LLM_API_KEY=paste-your-key-here
   LLM_MODEL=gemini-3.5-flash-lite
   LLM_EMBED_MODEL=gemini-embedding-001
   LLM_EMBED_DIMENSIONS=768
   ASSISTANT_MIN_SCORE=0.65
   ```

   `LLM_EMBED_DIMENSIONS=768` asks Gemini for shorter vectors (768 numbers, not 3072), the
   size the deployment module needs too. `ASSISTANT_MIN_SCORE=0.65` is Gemini's "I don't
   know" threshold at that size, measured on this course's lessons: questions they answer
   scored 0.654 to 0.762, others mostly under 0.65. Check it against your own questions.

3. **Run it**, in the course folder:

   ```bash
   uv run course live llm-api
   ```

   You'll see your server start, its JSON log lines, the refused request, the answers
   with their citations, and the streamed one appearing word by word. Then a
   summary: how many requests, which models, how many tokens. The first run
   on Gemini also embeds the 256 chunks, which takes two or three minutes:
   Gemini counts each chunk against its 100 requests a minute, and the
   assistant waits out the 429s by itself (see *Real models*). Your later runs,
   in any module, read them from the cache.
4. **Commit the record**, check, and push:

   ```bash
   git add work/llm-api/live_run.json
   git commit -m "llm-api: run on a real model"
   uv run course check llm-api
   git push
   ```

   The check wants the three questions answered (`"status": 200` on three
   requests to `/chat/completions`), embeddings from your provider, and
   prompts big enough to hold the chunks.

If the run stops with 429 even after the retry, the free tier's limit was hit.
Read the message: if it says **per day**, the day's limit is used up, so run it
again tomorrow (the vectors made so far are saved, and the run carries on from
them). Otherwise, wait a minute and run it again. 401 or 403 means the key is
wrong. Your server's log, in the run's output, says what the provider answered.

**What to notice**

- **The refused request never reached the model**: no call for it in
  `live_run.json`. Your key check runs before any work.
- **The streamed answer's usage.** Look at the third call's `usage`: if your
  provider sent one, it came at the end of the stream, because your request
  asked for it (`include_usage`). Without it, a stream's tokens can't be
  counted against a quota (Task 6).
- **`live.py` turns the "I don't know" threshold off** for this run
  (`ASSISTANT_MIN_SCORE=0`), whatever your `.env` says. Gemini's 0.65 sits just
  under the lowest score it was measured on (0.654), so it leaves little room,
  and each embedding model scores differently (none is measured for Ollama's).
  An "I don't know" asks no model, and the check needs the three answers from
  your model. Your own server, started with uvicorn, keeps your threshold.

**No key? Run a model with Ollama.** Ollama runs small open models, with an
OpenAI-compatible API (chat and embeddings) and no account. It needs a few GB
of disk, and runs slower than a hosted model. `localhost` in `LLM_BASE_URL`
means the machine your code runs on, so Ollama must run **there**:

1. Install it and start it.
   - **In a GitHub Codespace**, install it inside the Codespace. In a
     terminal: `curl -fsSL https://ollama.com/install.sh | sh`. Then open
     another terminal (the `+`), run `ollama serve` in it, and leave it
     running, like the fake model.
   - **On your own computer** (Mac, Windows or Linux), use the normal
     installer from [ollama.com/download](https://ollama.com/download). It
     starts Ollama for you.
2. Pull a small model and an embedding model: `ollama pull llama3.2:3b` (about
   2.0 GB) and `ollama pull nomic-embed-text` (about 270 MB).
3. In the `.env` at the top of the course folder (make it and check Git
   ignores it as in step 2, if you haven't yet):

   ```
   LLM_BASE_URL=http://localhost:11434/v1
   LLM_API_KEY=ollama
   LLM_MODEL=llama3.2:3b
   LLM_EMBED_MODEL=nomic-embed-text
   LLM_TIMEOUT=600
   ```

   Ollama ignores the key, but it can't be empty. `LLM_TIMEOUT` is how many
   seconds the assistant waits for one request to the model (60 if it isn't
   set). A model on a CPU is slow: one batch of 100 chunks to embed took about
   3 minutes on a test machine.
4. Run `uv run course live llm-api`, and carry on from step 4 above. The first
   run embeds the 256 chunks, in 3 requests, before your server is ready: on a
   CPU that takes minutes, and `live.py` waits (up to 4 times `LLM_TIMEOUT`),
   saying so every minute. If your server stops at startup with
   `course live couldn't reach localhost:11434` (`Connection refused`),
   Ollama isn't running on this machine: go back to step 1. With
   `httpx.ReadTimeout`, see *Reading an error*.

### Task 6: A per-key rate limit and token quota

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

Each key may send `ASSISTANT_RATE_PER_MINUTE` requests a minute (default 10)
and use `ASSISTANT_DAILY_TOKENS` model tokens a day (default 50,000). Past
either, 429 with `Retry-After` (see *Rate limits and quotas*):

```
$ curl -s -i -H "Authorization: Bearer course-api-key" -H "Content-Type: application/json" \
    -d '{"question": "How do I undo my last commit?"}' http://127.0.0.1:8000/ask
HTTP/1.1 429 Too Many Requests
...
retry-after: 6
...
{"detail":"Too many requests: slow down."}
```

1. **The settings.** In the lifespan, after the `api_keys` lines, add:

   ```python
       app.state.per_minute = int(os.environ.get("ASSISTANT_RATE_PER_MINUTE", "10"))
       app.state.daily_tokens = int(os.environ.get("ASSISTANT_DAILY_TOKENS", "50000"))
       app.state.buckets = {}
       app.state.used = {}
       app.state.lock = threading.Lock()
   ```

   `buckets` maps a key to `(tokens left, when last counted)`; `used` maps
   `(key, day)` to the tokens used that day. The **lock** is there because
   `def` endpoints run in several threads at once: `with app.state.lock:` lets
   one thread at a time read and change the counters.
2. **The functions.** Replace `# Optional Task 6: limit and spend go here.`
   with:

   ```python
   def seconds_to_midnight():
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
   ```

   `limit` depends on `require_key`, so a bad key is refused (401) before it
   can use anyone's requests. The bucket refills by `per_minute / 60` tokens a
   second since it was last counted, up to `per_minute`. `time.monotonic()`
   only ever goes forward (the clock on the wall can jump). `math.ceil` rounds
   the wait **up** to whole seconds, so a client that waits that long finds a
   token.
3. **The endpoints.** In both, change `Depends(require_key)` to
   `Depends(limit)`. In `ask`, before `return result`, add
   `spend(key, result["usage"])`. In `ask_stream`, count the tokens when the
   `done` event goes past:

   ```python
       async for event in stream_answer(request, body.question):
           if event.event == "done":
               spend(key, event.data["usage"])
           yield event
   ```

4. Restart your server with a low limit,
   `ASSISTANT_RATE_PER_MINUTE=2 uv run uvicorn app:app --port 8000 --no-access-log`,
   and send three questions quickly. Then try `ASSISTANT_DAILY_TOKENS=1000`: one
   answer of 1,242 tokens uses the day up.

Commit, check and push:

```bash
git add work/llm-api
git commit -m "llm-api: a per-key rate limit and token quota"
uv run course check llm-api
git push
```

## What you built

![The same lighthouse at night with its harbour office window open under a lit teal lantern: one large balloon carries a whole scroll toward an island, a procession of small balloons carries an answer page by page from the window to another, where a small figure reaches up for the first, no balloons fly toward a third island whose cottage is almost dark, unlit balloons wait in a crate, and the keeper holds a brass key up to a ring of keys: a service that answers whole or piece by piece, stops when nobody is listening, and knows who is asking.](images/what-you-built.webp)

A web service around the course assistant, in `app.py`; `assistant.py` didn't
change. The window is your FastAPI app, kept open by uvicorn, and only a small
scroll ever leaves by it: `-> Answer` keeps the chunks inside, like the books
on their shelves. The teal lantern is `/health`: anyone may look, with no key,
and it says the window is open and which version of your code stands behind
it. The large balloon with one whole scroll is `/ask`. The procession of small
ones is `/ask/stream`: each page a `token` event, let go while the model is
still writing, with `done` sent last. The third island, almost dark under an
empty sky, is a client who hung up halfway: the model's stream was closed
behind them, and the unlit balloons in the crate are the pages that never had
to be written. The ring of keys is `ASSISTANT_API_KEYS`, and `require_key`
turns away a balloon with no match before any work is done. The rooms were
made ready once, in your lifespan, and every balloon, welcome or not, left one
line of JSON on stdout. Task 5 ran it all on a real model. And if you did
Task 6, each key has a bucket of requests and a daily quota of tokens too.

**Something to think about:** the teal lantern says the window is open, not
that the lamp upstairs is burning. While the model API is failing (the fake
model has a question that always fails: see *Start the fake model*),
`/health` goes on saying `ok`. Soon a platform will ask `/health` every few
seconds, and restart any server that stops answering it. Should `/health` ask
the model too? What would each of those checks cost you, and what would the
platform do to your server on a morning when only the provider is down?
