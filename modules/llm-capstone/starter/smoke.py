"""Optional Task 12: a smoke test of your packaged API, running in Compose on your computer.

With `docker compose up -d` running (see the lesson), run, from the course folder:

    uv run python work/llm-capstone/smoke.py

It asks the API at http://127.0.0.1:8000 (or the URL you give it) three things: /health, a
question without a key (it must be refused), and a question with one. It writes what came back
to smoke_run.json, which you commit. The key comes from ASSISTANT_API_KEYS in
work/llm-capstone/.env (the first one), or from ASSISTANT_API_KEY if it's set.
"""

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
from dotenv import dotenv_values

HERE = Path(__file__).resolve().parent
RECORD = HERE / "smoke_run.json"
QUESTION = "How do I undo my last commit?"


def api_key():
    key = os.environ.get("ASSISTANT_API_KEY")
    if not key:
        keys = dotenv_values(HERE / ".env").get("ASSISTANT_API_KEYS") or ""
        key = next((k.strip() for k in keys.split(",") if k.strip()), "")
    if not key:
        sys.exit("No API key: set ASSISTANT_API_KEYS in work/llm-capstone/.env (the same one "
                 "compose.yaml gives the service).")
    return key


def wait_for_health(base_url, wait=180):
    """GET /health until it answers 200: the service builds its index first."""
    started = time.monotonic()
    while time.monotonic() - started < wait:
        try:
            response = httpx.get(f"{base_url}/health", timeout=5)
            if response.status_code == 200:
                return response
        except httpx.HTTPError:
            pass
        time.sleep(2)
    sys.exit(f"{base_url}/health didn't answer within {wait} s. Is it running? Try "
             "`docker compose -f work/llm-capstone/compose.yaml logs api`.")


def main(base_url):
    base_url = base_url.rstrip("/")
    health = wait_for_health(base_url)
    print(f"GET /health -> {health.status_code} {health.text}")
    refused = httpx.post(f"{base_url}/ask", json={"question": QUESTION}, timeout=30)
    print(f"POST /ask without a key -> {refused.status_code}")
    asked = httpx.post(f"{base_url}/ask", json={"question": QUESTION}, timeout=120,
                       headers={"Authorization": f"Bearer {api_key()}"})
    print(f"POST /ask with the key -> {asked.status_code}")
    data = asked.json() if asked.status_code == 200 else {}
    if data:
        print(f"A: {data.get('answer')}\n   citations: {data.get('citations')}")
    record = {"url": base_url, "when": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "health": {"status": health.status_code, "body": health.json()},
              "unauthenticated": {"status": refused.status_code},
              "ask": {"question": QUESTION, "status": asked.status_code,
                      "answer_preview": (data.get("answer") or "")[:300],
                      "citations": data.get("citations") or [], "lesson": data.get("lesson"),
                      "model": data.get("model")}}
    RECORD.write_text(json.dumps(record, indent=2) + "\n")
    print(f"Saved {RECORD.name}: commit it.")
    return 0 if asked.status_code == 200 and refused.status_code == 401 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"))
