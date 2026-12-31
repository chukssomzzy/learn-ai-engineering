"""Task 6: run it on a real model. The last required task.

Don't run this file yourself: run

    uv run course live interview-coding

That command reads the .env in the course folder and runs this file against your real model
(or the fake, while you're still trying it out), through a small recorder that writes
live_run.json (no key, no prompt text). It asks a real model 3 questions, streamed, one of them
with a tool it can call -- through YOUR retry(), YOUR TokenBucket, and YOUR parse_sse() and
assemble(). If any of those still raises NotImplementedError, this fails with that error: finish
Tasks 2-4 first. You don't need to change this file.

It writes work/interview-coding/streams.jsonl: one line per request attempt, in the same order
as live_run.json's calls -- so a question retried once (a 429, say) gets two lines, not one.
Each line has the attempt's status and the reply exactly as it came back: the assembled text and
any tool call on success, or "error: <the message>" on a failure (the same preview course.live's
own recorder would give it). The file is rewritten after every attempt, so a run that fails
partway never leaves a stale copy from an earlier run sitting next to a newer live_run.json.
Commit it alongside live_run.json.
"""

import json
import os
import random
import sys
import time
from email.utils import parsedate_to_datetime
from pathlib import Path

import httpx
from dotenv import load_dotenv

from retry import HTTPError, retry
from ratelimiter import TokenBucket
from stream import assemble, parse_sse

HERE = Path(__file__).resolve().parent  # work/interview-coding/
OUT = HERE / "streams.jsonl"
TOOLS = [{"type": "function", "function": {
    "name": "get_time", "description": "The current time in a city.",
    "parameters": {"type": "object", "properties": {"city": {"type": "string"}},
                   "required": ["city"]}}}]
QUESTIONS = [
    ("What's the difference between exponential backoff and a fixed retry delay?", None),
    ("Use the get_time tool to check the time in Lisbon before you answer: is it polite to call "
     "someone in Lisbon right now?", TOOLS),
    ("In one sentence, why does a token bucket allow a burst but a plain requests-per-second cap "
     "doesn't?", None),
]


def _retry_after(response: httpx.Response) -> float | None:
    value = response.headers.get("retry-after")
    if not value:
        return None
    try:
        return max(0.0, float(value))
    except ValueError:
        pass
    try:
        when = parsedate_to_datetime(value)
    except (TypeError, ValueError, IndexError):
        return None
    from datetime import datetime, timezone
    now = datetime.now(when.tzinfo or timezone.utc)
    return max(0.0, (when - now).total_seconds())


def _error_preview(body: str) -> str:
    """The "error: <message>" preview course.live's own recorder would give this reply body
    (its summarise_json, on the error branch), or the raw body if it isn't JSON at all."""
    try:
        data = json.loads(body)
    except ValueError:
        return body
    error = data.get("error") if isinstance(data, dict) else None
    if isinstance(error, dict):
        return f"error: {error.get('message', '')}"
    if isinstance(error, str):
        return f"error: {error}"
    return body


def ask_streamed(client: httpx.Client, model: str, question: str, tools: list | None,
                 record) -> dict:
    """One question, streamed, through parse_sse() and assemble(), retried by retry() on a
    failed status or a dropped connection. Every attempt -- successful or not -- is handed to
    `record(line)` as it happens, so a retried call gets its own streams.jsonl line too."""
    body = {"model": model, "messages": [{"role": "user", "content": question}], "stream": True,
            "stream_options": {"include_usage": True}}
    if tools:
        body["tools"] = tools

    def attempt() -> dict:
        started = time.perf_counter()
        try:
            with client.stream("POST", "/chat/completions", json=body) as response:
                if response.is_error:
                    response.read()
                    seconds = round(time.perf_counter() - started, 3)
                    record({"question": question, "model": model, "status": response.status_code,
                            "text": _error_preview(response.text), "tool_calls": [],
                            "finish_reason": None, "ttft": None, "seconds": seconds})
                    raise HTTPError(response.status_code, response.text[:300],
                                    retry_after=_retry_after(response))
                events, ttft = [], None
                for event in parse_sse(response.iter_bytes()):
                    if ttft is None:
                        ttft = time.perf_counter() - started
                    events.append(event)
        except httpx.TransportError as err:
            record({"question": question, "model": model, "status": None,
                    "text": f"error: {type(err).__name__}: {err}", "tool_calls": [],
                    "finish_reason": None, "ttft": None,
                    "seconds": round(time.perf_counter() - started, 3)})
            raise HTTPError(None, f"{type(err).__name__}: {err}") from err
        result = assemble(events)
        result["ttft"], result["seconds"] = ttft, round(time.perf_counter() - started, 3)
        record({"question": question, "model": model, "status": 200, **result})
        return result

    return retry(attempt, attempts=4, base=1.0, cap=8.0, sleep=time.sleep, rand=random)


def main() -> None:
    load_dotenv(HERE / ".env")
    load_dotenv(Path.cwd() / ".env")  # the course folder's, when `course live` set it first
    base_url = os.environ.get("LLM_BASE_URL")
    api_key = os.environ.get("LLM_API_KEY")
    model = os.environ.get("LLM_MODEL")
    if not (base_url and api_key and model):
        sys.exit("LLM_BASE_URL, LLM_API_KEY and LLM_MODEL must all be set (see the lesson).")
    bucket = TokenBucket(rate=0.5, capacity=1)  # one call every 2 seconds, gentle on a free tier
    lines: list[dict] = []
    OUT.unlink(missing_ok=True)  # never leave a stale run's file beside a newer live_run.json

    def record(attempt_line: dict) -> None:
        lines.append({"index": len(lines) + 1, **attempt_line})
        OUT.write_text("\n".join(json.dumps(line) for line in lines) + "\n")

    with httpx.Client(base_url=base_url.rstrip("/"), timeout=60.0,
                      headers={"Authorization": f"Bearer {api_key}"}) as client:
        for n, (question, tools) in enumerate(QUESTIONS, start=1):
            while not bucket.allow("chat"):
                time.sleep(bucket.wait_time("chat"))
            print(f"[{n}/3] {question}")
            try:
                result = ask_streamed(client, model, question, tools, record)
            except HTTPError as err:
                sys.exit(f"Question {n} failed ({err.status}): {err}. A 429 is the free tier's "
                         "rate limit: wait a minute and run it again.")
            print(f"    -> {result['text'][:200]!r} (ttft {result['ttft']:.2f}s, tool calls: "
                  f"{[t['name'] for t in result['tool_calls']]})")
    print(f"\nWrote {OUT.name}. Commit it with live_run.json:\n"
          f"  git add work/interview-coding/streams.jsonl work/interview-coding/live_run.json")


if __name__ == "__main__":
    main()
