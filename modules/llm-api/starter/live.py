"""Task 5: run your API on a real model.

Don't run this file yourself: run

    uv run course live llm-api

That command reads the .env in the course folder and runs this file with your real model's
settings, through a small recorder that writes live_run.json (no key, no prompt text). This file
starts your API with uvicorn, in the background, on a free port, exactly as a server would run
it. Then it's a client: it asks three questions with an API key, one of them streamed, and stops
the server. That's 3 model calls (at most 4: a refused call is tried once more), plus the
embeddings. You don't need to change this file.
"""

import json
import os
import secrets
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx

HERE = Path(__file__).resolve().parent
QUESTIONS = ["How do I undo my last commit?", "What does a KeyError mean?"]
STREAMED = "How do I run one test file with pytest?"
RETRY_WAIT = 20  # seconds before trying a refused call again (most often a free tier's 429)


def waits():
    """(how long to wait for your API to start, how long to wait for one answer), in seconds.
    Both follow LLM_TIMEOUT, how long the assistant waits for one model request (60 s if it isn't
    set): a local model on a CPU may need more. Starting, the first run embeds every chunk of the
    lessons (3 requests); an answer is 2 requests (the question's embedding, then the answer)."""
    value = os.environ.get("LLM_TIMEOUT") or "60"
    try:
        timeout = float(value)
    except ValueError:
        sys.exit(f"LLM_TIMEOUT is {value!r}, but it should be a number of seconds, like 600: "
                 "check the .env at the top of the course folder.")
    return max(300, 4 * timeout), 2 * timeout + 30


def free_port():
    """A port nothing is using: the operating system picks one."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_server(port, key):
    """uvicorn, in the background, with this process's settings (the real model's, from
    `course live`) and one API key made up for this run."""
    env = {**os.environ, "ASSISTANT_API_KEYS": key,
           # Every question here is answered in the lessons. The "I don't know" threshold is tuned
           # for each embedding model (0.70 is right for the fake's), so it's off for this run.
           "ASSISTANT_MIN_SCORE": "0"}
    command = [sys.executable, "-m", "uvicorn", "app:app", "--port", str(port), "--no-access-log"]
    return subprocess.Popen(command, cwd=HERE, env=env)


def wait_until_ready(server, base_url, wait):
    """Ask /health until it answers: the server builds its index first."""
    started = told = time.monotonic()
    while time.monotonic() - started < wait:
        if server.poll() is not None:
            sys.exit("Your API stopped before it was ready: read its error above.")
        try:
            if httpx.get(f"{base_url}/health", timeout=5).status_code == 200:
                print(f"Your API is ready after {time.monotonic() - started:.1f} s.\n")
                return
        except httpx.HTTPError:
            pass
        if time.monotonic() - told >= 60:
            told = time.monotonic()
            print(f"(still starting after {told - started:.0f} s: the first run embeds every chunk "
                  "of the lessons, which takes minutes on a CPU)", flush=True)
        time.sleep(1)
    sys.exit(f"Your API wasn't ready after {wait:.0f} seconds.")


def ask(client, question):
    response = client.post("/ask", json={"question": question})
    print(f"POST /ask -> {response.status_code}\nQ: {question}")
    if response.status_code != 200:
        print(f"   {response.text[:300]}\n")
        return False
    data = response.json()
    print(f"A: {data['answer']}\n   citations: {data['citations']}\n   usage: {data['usage']}\n")
    return True


def ask_streamed(client, question):
    print(f"POST /ask/stream\nQ: {question}\nA: ", end="", flush=True)
    event, ok = None, False
    with client.stream("POST", "/ask/stream", json={"question": question}) as response:
        if response.status_code != 200:
            print(f"-> {response.status_code}: {response.read().decode()[:300]}\n")
            return False
        for line in response.iter_lines():
            if line.startswith("event:"):
                event = line.removeprefix("event:").strip()
            elif line.startswith("data:"):
                data = json.loads(line.removeprefix("data:"))
                if event == "token":
                    print(data["text"], end="", flush=True)
                elif event == "done":
                    print(f"\n   citations: {data['citations']}\n   usage: {data['usage']}\n")
                    ok = True
                elif event == "error":
                    print(f"\n   error event: {data}\n")
    return ok


def main():
    wait_for_start, wait_for_answer = waits()
    port, key = free_port(), secrets.token_urlsafe(16)
    base_url = f"http://127.0.0.1:{port}"
    server = start_server(port, key)
    try:
        wait_until_ready(server, base_url, wait_for_start)
        refused = httpx.post(f"{base_url}/ask", json={"question": QUESTIONS[0]})
        print(f"Without a key: POST /ask -> {refused.status_code} {refused.text}\n")
        retries = 1  # in all, so a run makes at most 4 model calls
        with httpx.Client(base_url=base_url, timeout=wait_for_answer,
                          headers={"Authorization": f"Bearer {key}"}) as client:
            for n, run in enumerate([*[(ask, q) for q in QUESTIONS], (ask_streamed, STREAMED)]):
                if n:
                    time.sleep(2)  # gentle on a free tier's requests-per-minute limit
                worked = run[0](client, run[1])
                if not worked and retries:
                    retries -= 1
                    print(f"(trying that again in {RETRY_WAIT} s: the server's log above says why "
                          "the model API refused it)\n")
                    time.sleep(RETRY_WAIT)
                    worked = run[0](client, run[1])
                if not worked:
                    sys.exit("A question failed. Read your API's log above: a 429 is the free "
                             "tier's rate limit (wait a minute and run it again), a 401 or 403 "
                             "your key, a 404 the model's name.")
    finally:
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()


if __name__ == "__main__":
    main()
