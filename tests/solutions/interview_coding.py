"""Reference solution for interview-coding: five katas, a verified fix, and (once Tasks 6 and 8
are added) a live run and eval metrics.

Every task is its own standalone file in work/interview-coding/, so this file writes each one's
full, correct text directly (no shared starter to patch, unlike a module whose tasks build one
file together). Each `write_*` function takes an optional `text` to substitute instead, so a
module test can plant one wrong file and leave every other task's file correct.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

SLUG = "interview-coding"


def _write(learner: Path, name: str, default: str, text: str | None) -> None:
    (learner / "work" / SLUG / name).write_text(default if text is None else text)


def _commit(learner: Path, paths: list[str], message: str) -> None:
    for args in (["add", *paths], ["commit", "-q", "-m", message]):
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", *args],
                       cwd=learner, check=True, capture_output=True)


# ---------------------------------------------------------------------------------------------
# Task 1: top-k cosine search

TOP_K_PY = '''"""Task 1: top-k cosine search."""

import math


def cosine(a: list[float], b: list[float]) -> float:
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    if na == 0 or nb == 0:
        return 0.0
    return sum(x * y for x, y in zip(a, b)) / (na * nb)


def top_k(query: list[float], vectors: list[list[float]], k: int) -> list[int]:
    if any(len(v) != len(query) for v in vectors):
        raise ValueError("every vector must be the same length as the query")
    scored = sorted(range(len(vectors)), key=lambda i: (-cosine(query, vectors[i]), i))
    return scored[:max(k, 0)]
'''


def write_top_k(learner: Path, text: str | None = None) -> None:
    _write(learner, "top_k.py", TOP_K_PY, text)


# ---------------------------------------------------------------------------------------------
# Task 7 (optional): a chunker

CHUNKER_PY = '''"""Task 7 (optional): a chunker."""

import re

from course.tokenizer import count_tokens

_END = re.compile(r"[.!?]+(?:\\s+|$)")


def split_sentences(text: str) -> list[str]:
    pieces, start = [], 0
    for m in _END.finditer(text):
        pieces.append(text[start:m.end()])
        start = m.end()
    if start < len(text):
        pieces.append(text[start:])
    return pieces or [text]


def _longest_fitting_prefix(text: str, budget: int) -> int:
    for length in range(len(text), 0, -1):
        if count_tokens(text[:length]) <= budget:
            return length
    return 1


def _hard_split(text: str, budget: int) -> list[str]:
    pieces = []
    while text:
        if count_tokens(text) <= budget:
            pieces.append(text)
            break
        length = _longest_fitting_prefix(text, budget)
        pieces.append(text[:length])
        text = text[length:]
    return pieces


def _take_overlap(text: str, overlap: int) -> str:
    if overlap <= 0 or not text:
        return ""
    for length in range(len(text), 0, -1):
        if count_tokens(text[-length:]) <= overlap:
            return text[-length:]
    return ""


def chunk(text: str, max_tokens: int, overlap: int) -> list[dict]:
    if max_tokens < 1:
        raise ValueError("max_tokens must be at least 1")
    if overlap < 0 or overlap >= max_tokens:
        raise ValueError("overlap must be smaller than max_tokens")
    if not text:
        return []
    budget = max_tokens - overlap
    pieces = []
    for sentence in split_sentences(text):
        if count_tokens(sentence) <= budget:
            pieces.append(sentence)
        else:
            pieces.extend(_hard_split(sentence, budget))
    segments, current = [], ""
    for piece in pieces:
        candidate = current + piece
        if current and count_tokens(candidate) > budget:
            segments.append(current)
            current = piece
        else:
            current = candidate
    if current:
        segments.append(current)
    out = []
    for i, segment in enumerate(segments):
        if i == 0:
            out.append({"text": segment, "overlap": 0})
        else:
            tail = _take_overlap(segments[i - 1], overlap)
            out.append({"text": tail + segment, "overlap": len(tail)})
    return out
'''


def write_chunker(learner: Path, text: str | None = None) -> None:
    _write(learner, "chunker.py", CHUNKER_PY, text)


# ---------------------------------------------------------------------------------------------
# Task 2: retry with backoff

RETRY_PY = '''"""Task 2: retry with backoff."""


class HTTPError(Exception):
    def __init__(self, status, message="", retry_after=None):
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after


def is_retryable(status) -> bool:
    return status is None or status == 429 or 500 <= status < 600


def backoff_delay(attempt, base, cap, rand) -> float:
    return rand.uniform(0, min(cap, base * 2 ** attempt))


def retry(fn, *, attempts, base, cap, sleep, rand):
    last = None
    for attempt in range(attempts):
        try:
            return fn()
        except HTTPError as err:
            if not is_retryable(err.status):
                raise
            last = err
            if attempt == attempts - 1:
                raise
            delay = err.retry_after if err.retry_after is not None else backoff_delay(
                attempt, base, cap, rand)
            sleep(delay)
    raise last
'''


def write_retry(learner: Path, text: str | None = None) -> None:
    _write(learner, "retry.py", RETRY_PY, text)


# ---------------------------------------------------------------------------------------------
# Task 3: a rate limiter

RATELIMITER_PY = '''"""Task 3: a rate limiter."""

import time


class TokenBucket:
    def __init__(self, rate, capacity, clock=time.monotonic):
        self.rate = rate
        self.capacity = capacity
        self.clock = clock
        self._buckets = {}

    def _refill(self, key):
        now = self.clock()
        tokens, last = self._buckets.get(key, (self.capacity, now))
        tokens = min(self.capacity, tokens + (now - last) * self.rate)
        self._buckets[key] = (tokens, now)
        return tokens

    def allow(self, key, cost=1) -> bool:
        tokens = self._refill(key)
        if tokens >= cost:
            current, last = self._buckets[key]
            self._buckets[key] = (current - cost, last)
            return True
        return False

    def wait_time(self, key, cost=1) -> float:
        tokens = self._refill(key)
        if tokens >= cost:
            return 0.0
        return (cost - tokens) / self.rate
'''


def write_ratelimiter(learner: Path, text: str | None = None) -> None:
    _write(learner, "ratelimiter.py", RATELIMITER_PY, text)


# ---------------------------------------------------------------------------------------------
# Task 4: a streamed-response parser

STREAM_PY = '''"""Task 4: a streamed-response parser."""

import json


def parse_sse(byte_chunks) -> list:
    buffer = b""
    data_lines = []
    for piece in byte_chunks:
        buffer += piece
        while b"\\n" in buffer:
            raw_line, buffer = buffer.split(b"\\n", 1)
            line = raw_line.rstrip(b"\\r").decode("utf-8")
            if line == "":
                if data_lines:
                    yield _event("\\n".join(data_lines))
                    data_lines = []
                continue
            if line.startswith(":"):
                continue
            if line.startswith("data:"):
                rest = line[5:]
                data_lines.append(rest[1:] if rest.startswith(" ") else rest)
    if data_lines:
        yield _event("\\n".join(data_lines))


def _event(payload: str):
    if payload == "[DONE]":
        return "[DONE]"
    return json.loads(payload)


def assemble(events: list) -> dict:
    text_parts = []
    tools: dict[int, dict] = {}
    finish_reason = None
    for event in events:
        if event == "[DONE]" or not isinstance(event, dict):
            continue
        for choice in event.get("choices", []):
            delta = choice.get("delta") or {}
            if delta.get("content"):
                text_parts.append(delta["content"])
            for call in delta.get("tool_calls") or []:
                idx = call.get("index", 0)
                slot = tools.setdefault(idx, {"id": None, "name": None, "arguments": ""})
                if call.get("id"):
                    slot["id"] = call["id"]
                fn = call.get("function") or {}
                if fn.get("name"):
                    slot["name"] = fn["name"]
                slot["arguments"] += fn.get("arguments") or ""
            if choice.get("finish_reason"):
                finish_reason = choice["finish_reason"]
    return {"text": "".join(text_parts), "finish_reason": finish_reason,
            "tool_calls": [tools[i] for i in sorted(tools)]}
'''


def write_stream(learner: Path, text: str | None = None) -> None:
    _write(learner, "stream.py", STREAM_PY, text)


# ---------------------------------------------------------------------------------------------
# Task 5: the AI-assisted round

KVSTORE_FIXED_PY = '''"""kvstore.py, fixed: the assistant's three bugs are gone."""


class KVStore:
    _DELETED = object()

    def __init__(self):
        self._base = {}
        self._stack = []

    def begin(self) -> None:
        self._stack.append({})

    def commit(self) -> None:
        if not self._stack:
            raise RuntimeError("commit() with no open transaction")
        closing = self._stack.pop()
        if self._stack:
            self._stack[-1].update(closing)
            return
        for key, value in closing.items():
            if value is self._DELETED:
                self._base.pop(key, None)
            else:
                self._base[key] = value

    def abort(self) -> None:
        if not self._stack:
            raise RuntimeError("abort() with no open transaction")
        self._stack.pop()

    def in_transaction(self) -> bool:
        return bool(self._stack)

    def get(self, key, default=None):
        for layer in reversed(self._stack):
            if key in layer:
                value = layer[key]
                return default if value is self._DELETED else value
        return self._base.get(key, default)

    def set(self, key, value) -> None:
        if self._stack:
            self._stack[-1][key] = value
        else:
            self._base[key] = value

    def delete(self, key) -> None:
        if self._stack:
            self._stack[-1][key] = self._DELETED
        else:
            self._base.pop(key, None)
'''

TEST_KVSTORE_PY = '''"""A learner's own tests for KVStore's nested transactions."""

import kvstore


def test_nested_get_sees_the_inner_write():
    kv = kvstore.KVStore()
    kv.begin()
    kv.set("x", 1)
    kv.begin()
    kv.set("x", 2)
    assert kv.get("x") == 2


def test_abort_fully_closes_its_transaction():
    kv = kvstore.KVStore()
    kv.set("a", 1)
    kv.begin()
    kv.abort()
    kv.begin()
    kv.set("a", 2)
    kv.commit()
    assert kv.get("a") == 2
    assert kv.in_transaction() is False


def test_inner_abort_leaves_the_outer_value_untouched():
    kv = kvstore.KVStore()
    kv.begin()
    kv.set("x", "outer")
    kv.begin()
    kv.set("x", "inner")
    kv.abort()
    assert kv.get("x") == "outer"
    kv.commit()
    assert kv.get("x") == "outer"
'''

VERIFY_MD = """## What I asked

I asked an assistant for a transactional key-value store with nested begin/commit/abort, the
same shape OpenAI and xAI are reported to ask for in a coding round.

## What I checked

I wrote tests for nested transactions specifically: a set() inside a set() on the same key, an
abort() right after a begin() with nothing else open, and an inner abort() next to an outer
value that should survive it. All three were where the real bugs turned out to be.

## What I rejected

The first version looked right and passed a shallow smoke test (set, commit, read back), but I
rejected it once my nested-transaction tests failed: get() checked the wrong end of the stack,
abort() didn't actually close its transaction, and a nested set() wrote to the wrong frame.
"""


def write_kvstore(learner: Path, text: str | None = None) -> None:
    _write(learner, "kvstore.py", KVSTORE_FIXED_PY, text)


def write_test_kvstore(learner: Path, text: str | None = None) -> None:
    _write(learner, "test_kvstore.py", TEST_KVSTORE_PY, text)


def write_verify(learner: Path, text: str | None = None) -> None:
    _write(learner, "VERIFY.md", VERIFY_MD, text)


# ---------------------------------------------------------------------------------------------
# Task 6: run it on a real model (the last required task)

MODEL = "gemini-3.5-flash-lite"  # a real-looking model name: course-model reads as fake
WHEN = "2026-12-31T10:00:00Z"
QUESTIONS = [
    "What's the difference between exponential backoff and a fixed retry delay?",
    "Use the get_time tool to check the time in Lisbon before you answer: is it polite to call "
    "someone in Lisbon right now?",
    "In one sentence, why does a token bucket allow a burst but a plain requests-per-second cap "
    "doesn't?",
]
# One of these three (live.py's second question) always gets a tool call back, never text.
# Every line is one request attempt, status included, the way live.py itself now writes them.
STREAM_RESULTS = [
    {"index": 1, "question": QUESTIONS[0], "model": MODEL, "status": 200,
     "text": "Exponential backoff waits longer after each failure; a fixed delay doesn't.",
     "finish_reason": "stop", "tool_calls": [], "ttft": 0.08, "seconds": 0.31},
    {"index": 2, "question": QUESTIONS[1], "model": MODEL, "status": 200, "text": "",
     "finish_reason": "tool_calls",
     "tool_calls": [{"id": "call_1", "name": "get_time", "arguments": '{"city": "Lisbon"}'}],
     "ttft": 0.05, "seconds": 0.12},
    {"index": 3, "question": QUESTIONS[2], "model": MODEL, "status": 200,
     "text": "A token bucket lets you spend tokens you saved up earlier; a plain cap doesn't.",
     "finish_reason": "stop", "tool_calls": [], "ttft": 0.07, "seconds": 0.28},
]


def _expected_preview(result: dict) -> str:
    """What course.live's own recording proxy writes as reply_preview for one of these results:
    the assembled text, then each tool call rendered as name(arguments) (course.live._tool_text),
    joined with a space, empty parts dropped -- the same rule _checks.py's test reads back."""
    tool_texts = [f"{tc['name']}({tc['arguments']})" for tc in result["tool_calls"]]
    return " ".join(p for p in [result["text"], *tool_texts] if p)


def _live_calls(results: list[dict], record_model: str | None = None,
               corrupt_preview: bool = False) -> list[dict]:
    calls = []
    for n, result in enumerate(results):
        preview = _expected_preview(result)
        if corrupt_preview and n == 0:
            preview = "This is a completely different reply, from a different run entirely."
        calls.append({"path": "/v1/chat/completions", "status": 200,
                      "model": record_model or result["model"], "response_id": f"resp-{n}",
                      "finish_reason": result["finish_reason"], "usage": {"total_tokens": 50},
                      "reply_preview": preview, "seconds": result["seconds"], "message_count": 1})
    return calls


def record_live_run(learner: Path, commit: bool = True, record_model: str | None = None,
                    corrupt_preview: bool = False) -> tuple[Path, Path]:
    """Write work/interview-coding/streams.jsonl and live_run.json, a matching pair, and commit
    both (Task 6's last step)."""
    work = learner / "work" / SLUG
    work.mkdir(parents=True, exist_ok=True)
    streams = work / "streams.jsonl"
    streams.write_text("\n".join(json.dumps(r) for r in STREAM_RESULTS) + "\n")
    record = {"slug": SLUG, "when": WHEN, "upstream_host": "api.openai.com",
             "calls": _live_calls(STREAM_RESULTS, record_model, corrupt_preview)}
    live_run = work / "live_run.json"
    live_run.write_text(json.dumps(record, indent=2) + "\n")
    if commit:
        _commit(learner, [f"work/{SLUG}/streams.jsonl", f"work/{SLUG}/live_run.json"],
               "interview-coding: live run")
    return streams, live_run


# ---------------------------------------------------------------------------------------------
# Task 8 (optional): eval metrics, from scratch

EVAL_METRICS_PY = '''"""Task 8 (optional): eval metrics, from scratch."""

import math
from collections import defaultdict


def recall_at_k(relevant: set, retrieved: list, k: int) -> float:
    if not relevant:
        return 1.0
    if k <= 0:
        return 0.0
    found = set(retrieved[:k]) & relevant
    return len(found) / len(relevant)


def reciprocal_rank(relevant: set, retrieved: list) -> float:
    for i, item in enumerate(retrieved, start=1):
        if item in relevant:
            return 1.0 / i
    return 0.0


def mrr(cases: list[tuple[set, list]]) -> float:
    return sum(reciprocal_rank(relevant, retrieved) for relevant, retrieved in cases) / len(cases)


def ndcg_at_k(relevance: dict, retrieved: list, k: int) -> float:
    dcg = sum(relevance.get(item, 0) / math.log2(i + 1)
              for i, item in enumerate(retrieved[:k], start=1))
    ideal = sorted((item for item in relevance if relevance[item] > 0),
                  key=lambda item: -relevance[item])
    idcg = sum(relevance[item] / math.log2(i + 1) for i, item in enumerate(ideal[:k], start=1))
    return dcg / idcg if idcg else 0.0


def pass_hat_k(records: list[dict], k: int) -> float:
    by_task = defaultdict(list)
    for r in records:
        by_task[r["id"]].append(r["passed"])
    total = 0.0
    for task_id, passes in by_task.items():
        n = len(passes)
        if n < k:
            raise ValueError(f"task {task_id!r} has only {n} run(s), fewer than k={k}")
        c = sum(1 for p in passes if p)
        total += math.comb(c, k) / math.comb(n, k)
    return total / len(by_task)
'''


def write_eval_metrics(learner: Path, text: str | None = None) -> None:
    _write(learner, "eval_metrics.py", EVAL_METRICS_PY, text)


# ---------------------------------------------------------------------------------------------
# solve()


def solve_required(learner: Path) -> None:
    """Tasks 1-6: every required kata, correctly, the fixed kvstore and its tests, VERIFY.md,
    and a (synthetic, for checks) live run. Tasks 7 (the chunker) and 8 are optional and left
    for solve()."""
    write_top_k(learner)
    write_retry(learner)
    write_ratelimiter(learner)
    write_stream(learner)
    write_kvstore(learner)
    write_test_kvstore(learner)
    write_verify(learner)
    record_live_run(learner)


def solve(learner: Path) -> None:
    solve_required(learner)
    write_chunker(learner)
    write_eval_metrics(learner)
