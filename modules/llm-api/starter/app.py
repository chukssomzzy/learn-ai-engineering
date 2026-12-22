"""Your API: the course assistant, served over HTTP with FastAPI.

assistant.py is given code (the same in every production module): it reads your .env, indexes
the lessons and answers questions with citations. This file puts it behind HTTP endpoints, so
any program, on any computer, can ask it questions.

Run it (with the fake model running, see the lesson), from work/llm-api/:

    uv run uvicorn app:app --port 8000 --no-access-log

then open http://127.0.0.1:8000/docs in your browser. Ctrl+C stops it.
"""

import asyncio
import json
import math
import os
import secrets
import sys
import threading
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Annotated

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel, Field

import assistant

# What a client sees when the model API fails. Never the provider's own message: it's about your
# account, not theirs.
SAFE_ERROR = "The model API failed. Try again in a minute."


# Task 2: the models Question and Answer go here.


@asynccontextmanager
async def lifespan(app):
    """Runs once when the server starts (the code before `yield`), and once when it stops (the
    code after it). Anything slow that every request needs is made here, once."""
    # Task 2: load the settings, connect, and build the index here.
    yield
    # Task 2: close the client here.


app = FastAPI(title="Course assistant API", lifespan=lifespan)


# Task 2: the middleware log_requests goes here.


# Task 4: bearer and require_key go here.


# Optional Task 6: limit and spend go here.


@app.get("/health")
def health():
    """Is the server up, and which version of the code is it running?"""
    raise NotImplementedError  # Task 1


# Task 2: the endpoint ask goes here.


def retrieve(question):
    """Given code: the chunks closest in meaning to the question, best first, each with its
    "score". It's the first half of assistant.answer(): one embeddings request, then the search.
    It's a blocking call (it waits for the model API), so async code runs it in a thread."""
    settings = app.state.settings
    vector = assistant.embed(app.state.client, settings["embed_model"], [question],
                             settings["embed_dimensions"])[0]
    return [{**chunk, "score": score} for score, chunk in assistant.search(app.state.index, vector)]


# Task 3: stream_answer and the endpoint ask_stream go here.
