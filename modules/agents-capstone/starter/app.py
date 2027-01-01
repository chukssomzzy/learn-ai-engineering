"""Your support desk, served over HTTP with FastAPI.

The desk's staff use it with their own key (Bearer): DESK_KEYS holds "name:role:key" entries,
separated by commas, and the role is "support" or "lead" (ROLES in pipeline.py says what each may
approve). Run it with the fake model running, from work/agents-capstone/:

    DESK_KEYS=sam:support:sam-key,kim:lead:kim-key uv run uvicorn app:app --port 8000 --no-access-log

then open http://127.0.0.1:8000/docs in your browser. Ctrl+C stops it. It keeps the desk in
desk.db and the threads in checkpoints.db (DESK_DB and CHECKPOINTS_DB change where), so a ticket
waiting for approval is still waiting after a restart.
"""

import json
import os
import secrets
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

import pipeline
from agent import AgentError, connect
from desk import open_desk, record

TTL = timedelta(hours=24)  # how long a refund may wait for a decision before it expires


def load_staff(text):
    """The staff from DESK_KEYS: {key: {"name", "role"}}. Raises ValueError for an entry that
    isn't "name:role:key" with a role in ROLES."""
    staff = {}
    for entry in filter(None, (part.strip() for part in (text or "").split(","))):
        name, role, key = (entry.split(":", 2) + ["", ""])[:3]
        if not name or role not in pipeline.ROLES or not key:
            raise ValueError(f"DESK_KEYS: {entry.split(':')[0]!r} isn't name:role:key with a role "
                             f"in {sorted(pipeline.ROLES)}.")
        staff[key] = {"name": name, "role": role}
    return staff


# ---------------------------------------------------------------------------------------------
# Task 1, then Tasks 5 and 7


@asynccontextmanager
async def lifespan(app):
    """Task 1, then Task 5: once, when the server starts: the staff, the clock
    (app.state.clock, a function giving the time now, in UTC), the desk, the checkpointer, the
    client and the Desk (pipeline.FEATURES on). From Task 5: recover() every thread a crash left
    half-way, and keep their ids in app.state.recovered."""
    raise NotImplementedError
    yield  # keep this line: the server runs while lifespan waits here


def tracer():
    """The tracer for the desk's spans, or None. Given: app.py traces only when TRACES names a
    file, and checks give the desk a tracer of their own."""
    path = os.environ.get("TRACES")
    if not path:
        return None
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult

    class Jsonl(SpanExporter):
        def export(self, spans):
            with open(path, "a", encoding="utf-8") as f:
                for span in spans:
                    f.write(span.to_json(indent=None) + "\n")
            return SpanExportResult.SUCCESS

    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(Jsonl()))
    return provider.get_tracer("support-desk")


app = FastAPI(title="Brightside support desk", lifespan=lifespan)
bearer = HTTPBearer(auto_error=False)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """One JSON line per request, to stdout: never a key, never a ticket's text."""
    started = time.perf_counter()
    response = await call_next(request)
    print(json.dumps({"method": request.method, "path": request.url.path,
                      "status": response.status_code,
                      "ms": round((time.perf_counter() - started) * 1000, 1),
                      "request_id": uuid.uuid4().hex[:12]}), flush=True)
    return response


def require_staff(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    """Task 1: the member of staff whose key this is, {"name", "role"}: compare every key with
    secrets.compare_digest. Otherwise a 401, with the header WWW-Authenticate: Bearer."""
    raise NotImplementedError


Staff = Annotated[dict, Depends(require_staff)]


@app.get("/health")
def health():
    return {"status": "ok"}


def handle(work):
    """Given: run some of the desk's work, turning its errors into HTTP answers: 503 while the
    kill switch is on, 502 when the model API fails (never its own message)."""
    try:
        return work()
    except pipeline.DeskPaused as err:
        raise HTTPException(503, f"The desk is paused: {err}") from None
    except AgentError:
        raise HTTPException(502, "The model API failed. Try again in a minute.") from None


@app.post("/tickets/{ticket_id}/run")
def run_ticket(ticket_id: str, person: Staff):
    """Task 1: handle the ticket on its thread (pipeline.run(), requested by this person) and
    give back its status. A ticket the desk doesn't have is a 404."""
    raise NotImplementedError


@app.get("/tickets/{ticket_id}")
def ticket_status(ticket_id: str, person: Staff):
    """Task 1: the ticket's status, read from its thread (no model call); 404 with no thread."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Task 4: approvals


class Decision(BaseModel):
    interrupt_id: str
    action: Literal["approve", "reject"]
    reason: str = ""


def pending():
    """Every pause waiting for a person, as pipeline.waiting_on() gives them, with
    "expires_at" added."""
    waiting = []
    for thread_id in pipeline.threads(app.state.desk):
        pause = pipeline.waiting_on(app.state.desk, thread_id)
        if pause:
            expires = datetime.fromisoformat(pause["asked_at"]) + TTL
            waiting.append({**pause, "expires_at": expires.isoformat()})
    return waiting


@app.get("/approvals")
def list_approvals(person: Staff):
    """Task 4: every pause waiting for a person."""
    raise NotImplementedError


@app.post("/approvals/{thread_id}")
def decide(thread_id: str, decision: Decision, person: Staff):
    """Task 4: a person's decision on the pause their thread waits on. 404 for no such
    pause on the thread, 409 for the wrong interrupt id, 403 for a role that may not decide this
    tool or for the person who ran the ticket, 410 (after rejecting it, with an "expire" audit
    row) once it has waited longer than TTL (now is app.state.clock(), so a check can move it),
    422 for a decision check_decision() refuses.
    Otherwise pipeline.decide(), and the ticket's new status."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Task 6: the kill switch


class Switch(BaseModel):
    paused: bool
    reason: str = ""


@app.put("/controls/{name}")
def set_control(name: str, switch: Switch, person: Staff):
    """Task 6: turn the kill switch for one tool (or "*", everything) on or off. Only a lead
    may; a pause needs a reason (422 without one). Gives back {"name", "paused", "reason"}."""
    raise NotImplementedError
