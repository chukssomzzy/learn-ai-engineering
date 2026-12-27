"""Task 11: your pipeline, served over HTTP with FastAPI.

The same contract as the Serving with FastAPI module: GET /health, and POST /ask with an API key.
The lifespan, the key check and the request log are given (that module taught them); you write
the request model and the two endpoints. Run it (with the fake model running), from
work/llm-capstone/:

    uv run uvicorn app:app --port 8000 --no-access-log

then open http://127.0.0.1:8000/docs in your browser. Ctrl+C stops it.

It routes only when the setting ROUTE is 1: then, and only then, it loads your router (and
PyTorch). A server with ROUTE unset needs neither, so its image stays small (Optional Task 12).
"""

import json
import os
import secrets
import sys
import time
import uuid
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

import assistant
import pipeline

# What a client sees when the model API fails. Never the provider's own message.
SAFE_ERROR = "The model API failed. Try again in a minute."


@asynccontextmanager
async def lifespan(app):
    """Once, when the server starts: the settings, the client, the index and the features. With
    ROUTE=1, the router too (a lazy import: PyTorch loads only then)."""
    settings = assistant.load_settings()
    app.state.settings = settings
    app.state.client = assistant.connect(settings)
    app.state.index = assistant.build_index(app.state.client, settings)
    app.state.features = ("structured", "guard")
    app.state.predict = None
    if os.environ.get("ROUTE") == "1":
        from router import predictor
        app.state.predict = predictor()
        app.state.features += ("route",)
    yield
    app.state.client.close()


app = FastAPI(title="Course assistant", lifespan=lifespan)
bearer = HTTPBearer(auto_error=False)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """One JSON line per request, to stdout: never the key, never the question."""
    started = time.perf_counter()
    response = await call_next(request)
    print(json.dumps({"method": request.method, "path": request.url.path,
                      "status": response.status_code,
                      "ms": round((time.perf_counter() - started) * 1000, 1),
                      "request_id": uuid.uuid4().hex[:12]}), flush=True)
    return response


def require_key(credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]):
    """The request's API key, if it's one of ASSISTANT_API_KEYS. Otherwise a 401."""
    keys = [k.strip() for k in os.environ.get("ASSISTANT_API_KEYS", "").split(",") if k.strip()]
    given = credentials.credentials if credentials else ""
    if not given or not any(secrets.compare_digest(given, key) for key in keys):
        raise HTTPException(401, "Missing or invalid API key.",
                            headers={"WWW-Authenticate": "Bearer"})
    return given


# ---------------------------------------------------------------------------------------------
# Your code

# Task 11: the request model Question, then the endpoints health (GET /health) and ask
# (POST /ask).


if __name__ == "__main__":
    sys.exit("Run it with uvicorn, from work/llm-capstone/: uv run uvicorn app:app --port 8000")
