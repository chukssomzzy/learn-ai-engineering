"""Your approvals API: where a person sees what the agent waits for, and decides.

The agent runs in one process and pauses; this API runs in another (a server), maybe hours later.
It never keeps pauses in memory: it reads them from the checkpointer, the same SQLite file the
agent wrote, and resumes the paused run in its own process.

Run it (with the fake model running, see the lesson), from work/agents-durable/:

    APPROVAL_KEYS=lee:lead:lee-key uv run uvicorn approvals_api:app --port 8000 --no-access-log

then open http://127.0.0.1:8000/docs in your browser. Ctrl+C stops it.
"""

import os
import secrets
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

import durable
from agent import connect, outcome
from desk import open_desk, record

# Which tools' calls each role may decide (Task 5).
ROLES = {"support": {"send_reply"}, "lead": {"send_reply", "issue_refund"}}
TTL = 24 * 60 * 60  # seconds a pause may wait for a decision, unless APPROVAL_TTL says otherwise


def load_reviewers(text):
    """Given code: APPROVAL_KEYS, "name:role:key,name:role:key", as {key: {"name", "role"}}."""
    reviewers = {}
    for entry in text.split(","):
        if entry.strip():
            name, role, key = (part.strip() for part in entry.split(":", 2))
            if role not in ROLES:
                raise ValueError(f"APPROVAL_KEYS: {name}'s role is {role!r}, but the roles are "
                                 f"{', '.join(ROLES)}.")
            reviewers[key] = {"name": name, "role": role}
    return reviewers


@asynccontextmanager
async def lifespan(app):
    """Given code: runs once when the server starts (the code before `yield`), and once when it
    stops (the code after it)."""
    app.state.db = open_desk(durable.DESK)
    app.state.checkpointer = durable.open_checkpointer()
    app.state.client, model = connect()
    app.state.graph = durable.build_graph(app.state.db, app.state.client, model,
                                          checkpointer=app.state.checkpointer)
    app.state.reviewers = load_reviewers(os.environ.get("APPROVAL_KEYS", ""))
    app.state.ttl = timedelta(seconds=int(os.environ.get("APPROVAL_TTL") or TTL))
    app.state.clock = lambda: datetime.now(timezone.utc)  # checks put a clock of their own here
    yield
    app.state.client.close()


app = FastAPI(title="Support desk approvals", lifespan=lifespan)


class Decision(BaseModel):
    """Given code: the body of POST /approvals/{thread_id}."""
    interrupt_id: str  # which pause this decides: the id GET /approvals showed
    action: Literal["approve", "edit", "reject"]
    arguments: dict | None = None  # for "edit": the call's new arguments, all of them
    note: str = ""  # for "reject": why, in words the agent can pass on


def waiting_on(thread_id):
    """Two things, (snapshot, pause): the thread's latest checkpoint, and its pause as
    {"thread_id", "interrupt_id", "asked_at", ...the request}, or None when nothing waits."""
    raise NotImplementedError  # Task 4


def summary(thread_id, state):
    """Given code: what a decision led to: the next pause, or the end of the run."""
    _, pause = waiting_on(thread_id)
    if pause:
        return {"thread_id": thread_id, "status": "waiting", "waiting": pause}
    return {"thread_id": thread_id, "status": "done", "answer": outcome(state)["answer"]}


# Task 5: bearer, require_reviewer and Reviewer go here.


@app.get("/approvals")
def list_approvals():
    """Every call that waits for a person, read from the checkpointer."""
    raise NotImplementedError  # Task 4


@app.post("/approvals/{thread_id}")
def decide(thread_id: str, decision: Decision):
    """Apply a person's decision to the call waiting on the thread, and carry the run on."""
    raise NotImplementedError  # Task 4
