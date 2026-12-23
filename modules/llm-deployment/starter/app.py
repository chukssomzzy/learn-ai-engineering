"""Given code: the course assistant's API, ready to deploy. You change one line of it, in Task 3.

The same API as in the FastAPI module, kept short: no streaming, no rate limits. It answers from
the lesson chunks in Postgres (your store.py), not from vectors kept in memory or on disk: a free
server has no disk to keep them on, and embedding every chunk at each start would make a slow
start slower.

- GET /health says the service is up, and which version of the code it runs. No key needed.
- POST /ask {"question": "..."} answers from the lessons, with citations. It needs a key:
  "Authorization: Bearer <one of ASSISTANT_API_KEYS>".

Run it on your computer (the fake model and your database running, see the lesson), from the
course folder:

    uv run uvicorn --app-dir work/llm-deployment app:app --port 8000
"""

import json
import os
import secrets
import time
import uuid
from contextlib import asynccontextmanager

import httpx
import psycopg
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

import assistant
import store


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=500)


class Answer(BaseModel):
    answer: str
    citations: list[str]
    model: str | None
    usage: dict | None


def version():
    """Which version of the code this is. Task 3: on Render, the commit it deployed."""
    return os.environ.get("APP_VERSION", "dev")


@asynccontextmanager
async def lifespan(app):
    """Once, when the server starts: the settings, one HTTP client for the model, and the keys.
    A setting that's missing stops the server here, with a message, before it takes requests."""
    app.state.settings = assistant.load_settings()
    app.state.database_url = store.database_url()
    app.state.keys = [key.strip() for key in os.environ.get("ASSISTANT_API_KEYS", "").split(",")
                      if key.strip()]
    with assistant.connect(app.state.settings) as client:
        app.state.client = client
        yield


app = FastAPI(title="Course assistant", lifespan=lifespan)
bearer = HTTPBearer(auto_error=False)  # no key: we answer 401 ourselves, with our own message


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """One JSON line per request, on stdout: Render keeps it in the service's logs. Never the key."""
    started = time.perf_counter()
    request_id = uuid.uuid4().hex[:12]
    response = await call_next(request)
    print(json.dumps({"method": request.method, "path": request.url.path,
                      "status": response.status_code,
                      "ms": round((time.perf_counter() - started) * 1000, 1),
                      "request_id": request_id}), flush=True)
    response.headers["x-request-id"] = request_id
    return response


def require_key(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    """401 unless the request carries one of the keys. compare_digest takes as long for a wrong
    key as for a right one, so timing gives nothing away."""
    sent = credentials.credentials.encode() if credentials else b""
    if not sent or not any(secrets.compare_digest(sent, key.encode())
                           for key in request.app.state.keys):
        raise HTTPException(401, "Missing or invalid API key.",
                            headers={"WWW-Authenticate": "Bearer"})


@app.get("/health")
def health():
    """Up, and which version. It never touches the database: Render calls it every few seconds,
    and a database woken that often would never get to sleep (see the lesson)."""
    return {"status": "ok", "version": version()}


def answer_from_store(client, settings, database_url, question, k=4):
    """The assistant's answer(), with the search done in Postgres: embed the question, find the
    k closest chunks with store.search(), and ask the model only when the best one is close
    enough."""
    vector = assistant.embed(client, settings["embed_model"], [question],
                             settings["embed_dimensions"])[0]
    with store.connect(database_url) as conn:  # one connection per request, closed after it
        chunks = store.search(conn, vector, k)
    if not chunks or chunks[0]["score"] < settings["min_score"]:
        return {"answer": assistant.NO_ANSWER, "citations": [], "model": None, "usage": None}
    reply = assistant.chat(client, settings["model"], assistant.build_messages(question, chunks))
    text = reply["choices"][0]["message"].get("content") or ""
    return {"answer": text, "citations": assistant.cite(text, chunks),
            "model": reply.get("model"), "usage": reply.get("usage")}


@app.post("/ask", response_model=Answer, dependencies=[Depends(require_key)])
def ask(body: Question, request: Request):
    """A plain `def`: the model client waits for answers, so FastAPI runs this in a thread."""
    state = request.app.state
    try:
        return answer_from_store(state.client, state.settings, state.database_url, body.question)
    except (assistant.AssistantError, httpx.HTTPError) as err:  # the model API said no, or
        # didn't answer: log why (never the key), and answer safely
        print(json.dumps({"error": "model", "status": getattr(err, "status", None),
                          "kind": type(err).__name__}), flush=True)
        raise HTTPException(502, "The model API didn't answer. Try again in a minute.") from None
    except psycopg.Error as err:  # the database is down, or the table isn't there
        print(json.dumps({"error": "database", "kind": type(err).__name__}), flush=True)
        raise HTTPException(503, "The database didn't answer. Try again in a minute.") from None
