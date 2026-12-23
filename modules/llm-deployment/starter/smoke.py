"""Your smoke test: a few quick requests that prove a deployed service really works.

    uv run python work/llm-deployment/smoke.py https://<your service>.onrender.com
    uv run python work/llm-deployment/smoke.py http://127.0.0.1:8000      (on your computer)
    uv run python work/llm-deployment/smoke.py <url> --evals              (Task 6: the evals too)

It waits for the service to wake up, checks GET /health, checks that POST /ask without a key is
refused, and asks one question with the key. The key comes from ASSISTANT_API_KEY (in the
environment, or in this folder's .env). When every check passes, it writes deploy_run.json
beside this file: the record of the run, which you commit. It never writes the key anywhere.
"""

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
from dotenv import load_dotenv

HERE = Path(__file__).resolve().parent
RECORD = HERE / "deploy_run.json"
QUESTION = "How do I undo my last commit?"
WAIT = 180  # seconds: a free Render service takes about a minute to wake, so wait up to 3
FIRST_PAUSE = 2  # seconds between the first two tries of /health...
LONGEST_PAUSE = 15  # ...then twice as long each time, but never longer than this
KEEP_HEADERS = ("content-type", "www-authenticate", "retry-after", "rndr-id",
                "x-render-origin-server", "x-request-id")

# Task 6: questions whose answer is in one lesson. A good answer cites a chunk of that lesson.
EVALS = [
    ("How do I undo my last commit?", "git-undo"),
    ("What does a KeyError mean?", "python-errors"),
    ("How do I run one test file with pytest?", "python-testing"),
    ("How do I finish a merge after fixing a conflict?", "git-conflicts"),
    ("How do I loop over a dictionary's keys and values?", "python-dicts"),
]
EVAL_THRESHOLD = 0.8  # the share of EVALS that must pass


class SmokeError(Exception):
    """A check failed. The message says which, and what came back."""


class Service:
    """The service under test, and the list of every request made to it, for deploy_run.json."""

    def __init__(self, url, key, timeout=30):
        self.url = url.rstrip("/")
        self.key = key
        self.requests = []
        self.client = httpx.Client(base_url=self.url, timeout=timeout)

    def call(self, method, path, *, auth=False, body=None):
        """One request, with the key when `auth` is true. Gives back the response, or None when
        nothing answered in time (a service that's asleep, or not there). Each request is
        recorded: method, path, status (0 for no answer), seconds, auth, and a few headers."""
        headers = {"Authorization": f"Bearer {self.key}"} if auth else {}
        started = time.monotonic()
        try:
            response = self.client.request(method, path, json=body, headers=headers)
        except httpx.TransportError:
            response = None
        self.requests.append({
            "method": method, "path": path,
            "status": response.status_code if response is not None else 0,
            "seconds": round(time.monotonic() - started, 2), "auth": auth,
            "headers": {} if response is None else
            {name: value for name, value in response.headers.items() if name in KEEP_HEADERS},
        })
        return response


# ---------------------------------------------------------------------------------------------
# Task 5: your code


def wait_until_up(service, wait=WAIT):
    """GET /health until it answers 200 with {"status": "ok"}. Pause FIRST_PAUSE seconds after
    the first try, then twice as long after each try, never longer than LONGEST_PAUSE. Gives
    back (seconds, health): how long it took, every try and pause counted, and the JSON /health
    sent. Raises SmokeError when `wait` seconds go by without one."""
    raise NotImplementedError


def check_refused(service):
    """POST /ask without the key. It must be refused with 401. Gives back {"status": 401,
    "detail": <the reply's detail>}. Raises SmokeError otherwise."""
    raise NotImplementedError


def check_answer(service, question=QUESTION):
    """POST /ask with the key. It must answer 200, with at least one citation. Gives back
    {"question", "status", "answer_preview" (the answer's first 200 characters), "citations",
    "model", "usage"}. Raises SmokeError otherwise."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Task 6 (optional): your code


def run_evals(service, cases=EVALS, threshold=EVAL_THRESHOLD):
    """Ask each question in `cases` with the key. A case passes when one of the answer's
    citations is a chunk of its lesson ("git-undo#8" is a chunk of git-undo). Print one line per
    case, and give back the share that passed. Raises SmokeError below `threshold`."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Running it


def main(argv):
    urls = [arg for arg in argv if not arg.startswith("--")]
    if len(urls) != 1:
        print("Give the service's address: uv run python work/llm-deployment/smoke.py "
              "https://<your service>.onrender.com")
        return 2
    load_dotenv(HERE / ".env")
    load_dotenv(HERE.parent.parent / ".env")
    key = os.environ.get("ASSISTANT_API_KEY")
    if not key:
        print("ASSISTANT_API_KEY isn't set: put one of the service's keys in "
              "work/llm-deployment/.env (see the lesson).")
        return 2
    service = Service(urls[0], key)
    when = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    try:
        seconds, health = wait_until_up(service)
        print(f"GET /health: up after {seconds:.1f} s, version {health.get('version')}")
        refused = check_refused(service)
        print(f"POST /ask without a key: refused with {refused['status']}")
        ask = check_answer(service)
        print(f"POST /ask with the key: {ask['status']}, citing {', '.join(ask['citations'])}")
        score = run_evals(service) if "--evals" in argv else None
    except SmokeError as err:
        print(f"FAILED: {err}")
        return 1
    record = {"url": service.url, "when": when, "cold_start_seconds": round(seconds, 1),
              "version": health.get("version"), "health": health, "unauthenticated": refused,
              "ask": ask, "requests": service.requests}
    if score is not None:
        record["evals"] = {"score": score, "threshold": EVAL_THRESHOLD, "cases": len(EVALS)}
    RECORD.write_text(json.dumps(record, indent=2) + "\n")
    print(f"Every check passed. Saved work/llm-deployment/{RECORD.name}.")
    return 0


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    sys.exit(main(sys.argv[1:]))
