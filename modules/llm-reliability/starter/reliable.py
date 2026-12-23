"""Your layer: the course assistant, made reliable, fast and cheap.

assistant.py (given, unchanged) answers questions about the lessons with one model call and no
safety net. This file wraps it: retries, two caches, a fallback model and streaming. ask(), near
the bottom, is given: it runs the assistant's steps and calls your functions where they fit.

Start the fake model in a second terminal before you try anything (see the lesson):

    uv run course fake-llm llm-reliability

Then, in your first terminal:

    uv run python work/llm-reliability/reliable.py retry                 # Task 1
    uv run python work/llm-reliability/reliable.py ask "How do I undo my last commit?"   # Task 2 on
    uv run python work/llm-reliability/reliable.py tune                  # Task 3
    uv run python work/llm-reliability/reliable.py stream "How do I undo my last commit?"  # Task 5
    uv run python work/llm-reliability/reliable.py live                  # Task 6, on a real model
"""

import email.utils
import hashlib
import json
import math
import os
import random
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

import assistant
from assistant import (NO_ANSWER, AssistantError, build_index, build_messages, cite, embed,
                       load_settings, normalise, search)

HERE = Path(__file__).resolve().parent  # work/llm-reliability/
MAX_ATTEMPTS = 4  # the first try, and up to 3 more
BASE_DELAY = 0.5  # seconds: the longest wait after the first failure
MAX_DELAY = 8.0  # seconds: no wait is ever longer (the cap)
MAX_RETRY_AFTER = 60  # seconds: a server that asks for a longer wait gets no retry from us
TIMEOUT = httpx.Timeout(60.0, connect=5.0)  # 5 s to connect, 60 s for everything else
CACHE_PATH = HERE / "cache.db"  # the exact cache's SQLite file (Task 2: Git must ignore it)
TTL = 24 * 60 * 60  # seconds a cached answer stays fresh: one day
CACHE_VERSION = 1  # add 1 to throw every cached answer away (it's part of every key)
PAIRS = HERE / "pairs.jsonl"  # question pairs labelled same or different meaning (Task 3)
THRESHOLDS = (0.80, 0.82, 0.84, 0.86, 0.88, 0.90, 0.92, 0.94, 0.96, 0.98)
PRICES = {"input": 0.30, "output": 2.50}  # dollars per million tokens (see "Budgets")
FLAKY = "Test my retries"  # the fake fails this twice, then answers (Task 1)
LIVE_QUESTIONS = ["How do I undo my last commit?", "What does a KeyError mean?",
                  "How do I run one test file with pytest?", "What does git status show?"]
RESULTS = HERE / "live_results.json"  # what the live run measured (Task 6)

# ---------------------------------------------------------------------------------------------
# Task 1: retries with backoff

RETRY_STATUSES = None  # replace None with the set of statuses worth trying again


def retry_after_seconds(value, now=None):
    """How many seconds a Retry-After header asks you to wait, as a float, or None when there's
    no header (value is None or "") or it can't be read. The header is either a number of seconds,
    like "2", or an HTTP date, like "Mon, 21 Dec 2026 10:00:05 GMT": then it's the seconds from
    `now` (a timezone-aware datetime; the current time if None) to that date. Never below 0."""
    raise NotImplementedError


def backoff_delay(attempt, rng=random):
    """How long to wait after failed try number `attempt` (0 for the first): exponential
    backoff with full jitter. A random number between 0 and BASE_DELAY * 2 ** attempt, but never
    more than MAX_DELAY. Use rng.uniform(...) or rng.random(), never the random module directly:
    the checks pass their own rng."""
    raise NotImplementedError


def chat_with_retries(client, model, messages, attempts=MAX_ATTEMPTS, sleep=time.sleep,
                      rng=random, **params):
    """POST /chat/completions, trying again after a status in RETRY_STATUSES, a timeout or a
    connection error, up to `attempts` tries in all. Wait as Retry-After says when the server
    sends one (no retry if it asks for more than MAX_RETRY_AFTER), else backoff_delay(). Wait
    with sleep(seconds), never time.sleep: the checks pass their own. Give back the reply, as
    parsed JSON. When it gives up, raise AssistantError(status, message): status None when no
    answer came at all."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Task 2: exact response caching


def cache_key(model, messages, params=None):
    """The cache key for one model call: the SHA-256 (as 64 hex characters) of CACHE_VERSION,
    the model, the messages and the parameters that change the answer (params, a dictionary, or
    None for none). The same call always gets the same key, whatever order params is in."""
    raise NotImplementedError


def cacheable(reply):
    """True if a chat reply may be cached: it finished normally ("finish_reason" "stop") and has
    text. A reply cut off by the token limit, a refusal or an empty answer is never cached."""
    raise NotImplementedError


class ResponseCache:
    """Model replies kept in SQLite, by cache key, for `ttl` seconds. `hits` and `misses` count
    the lookups. path=":memory:" keeps them in memory only, for one run."""

    def __init__(self, path=CACHE_PATH, ttl=TTL, clock=time.time):
        self.db = sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS responses "
                        "(key TEXT PRIMARY KEY, reply TEXT NOT NULL, saved REAL NOT NULL)")
        self.ttl = ttl
        self.clock = clock  # the time now, in seconds: time.time, unless a check passes its own
        self.hits = 0
        self.misses = 0

    def get(self, key):
        """The reply saved under key, if it was saved less than ttl seconds ago (a hit), else
        None (a miss). Counts the hit or the miss."""
        raise NotImplementedError

    def put(self, key, reply):
        """Save reply (a dictionary) under key, with the time now, replacing an older one."""
        raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Task 3: semantic caching


class SemanticCache:
    """Answers kept with the vector of their question. A new question whose vector is close
    enough (cosine at least `threshold`) to a kept one gets its answer."""

    def __init__(self, threshold):
        self.threshold = threshold
        self.entries = []  # {"vector", "question", "result"} dictionaries
        self.hits = 0
        self.misses = 0

    def lookup(self, vector):
        """(score, entry) for the kept question closest to `vector` by cosine, if its score is
        at least the threshold (a hit); else None (a miss). Counts the hit or the miss."""
        raise NotImplementedError

    def add(self, vector, question, result):
        """Keep a question's result, with its vector normalised to length 1."""
        raise NotImplementedError


def pair_scores(client, settings, pairs):
    """The cosine similarity of each pair's two questions ("a" and "b"), in order, with vectors
    from the assistant's embed(). Embed all the questions in one call."""
    raise NotImplementedError


def threshold_table(scores, labels, thresholds=THRESHOLDS):
    """One row per threshold: {"threshold", "hit_rate", "wrong_hits"}. A pair scoring at least
    the threshold would be a cache hit. hit_rate: the fraction of same-meaning pairs (label True)
    that would hit. wrong_hits: how many different-meaning pairs (label False) would hit."""
    raise NotImplementedError


THRESHOLD = None  # replace None with the threshold tune picks


def pick_threshold(rows):
    """The lowest threshold in the table with no wrong hits, or None if every row has some."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Task 4: fall back to a second model


def chat_with_fallback(client, model, fallback, messages, **options):
    """chat_with_retries() on `model`; if it still fails with a status worth retrying (or no
    answer at all), the same on `fallback`. A client error (any other status, like 400 or 401)
    is raised at once: a second model won't fix it. Give back (reply, the model that answered).
    options (like sleep=) go on to chat_with_retries()."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Task 5: stream for perceived speed


def stream_chat(client, model, messages, on_text=None, clock=time.perf_counter):
    """POST /chat/completions with "stream": true and "stream_options": {"include_usage": true},
    read with client.stream(). Call on_text(piece) for each piece of text as it arrives (if
    on_text isn't None). Give back {"text", "ttft", "seconds", "usage"}: the whole text, the
    seconds to the first piece of text, the seconds to the end, and the usage chunk's "usage".
    Raise AssistantError for an error status, and AssistantError(None, ...) if the connection
    fails or drops (httpx.TransportError) or the stream ends without data: [DONE]."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Task 7 (optional): a latency and cost budget


def percentile_95(values):
    """The 95th percentile of a list of numbers, by nearest rank: sort them, and take the one at
    position ceil(0.95 * n) (counting from 1)."""
    raise NotImplementedError


def cost_of(usage, prices=PRICES):
    """The dollars one call cost: prompt_tokens at prices["input"] and completion_tokens at
    prices["output"], both per million tokens. No usage (None) costs 0."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Given: the assistant, with your layers


def say(message):
    """A note for you, on stderr, so it never mixes with the answer."""
    print(message, file=sys.stderr)


def open_client(settings):
    """The assistant's connect(), with separate timeouts: see "Timeouts"."""
    return httpx.Client(base_url=settings["base_url"], timeout=TIMEOUT,
                        headers={"Authorization": f"Bearer {settings['api_key']}"})


def fallback_model():
    """LLM_FALLBACK_MODEL, or None when it isn't set."""
    return os.environ.get("LLM_FALLBACK_MODEL") or None


def ask(client, index, settings, question, cache=None, semantic=None, fallback=None, k=4):
    """The assistant's answer(), with your layers: the semantic cache, then retrieval, then the
    exact cache, then the model (with retries, and the fallback model if there is one). Leave a
    layer out by passing None. The result has the assistant's keys, plus "cache" (None, "exact"
    or "semantic"), "fallback" (True if the fallback model answered) and "top_score"."""
    vector = embed(client, settings["embed_model"], [question], settings["embed_dimensions"])[0]
    if semantic is not None:
        found = semantic.lookup(vector)
        if found is not None:
            score, entry = found
            return {**entry["result"], "question": question, "usage": None, "cache": "semantic",
                    "fallback": False, "similar_question": entry["question"], "similarity": score}
    chunks = [{**chunk, "score": score} for score, chunk in search(index, vector, k)]
    result = {"question": question, "answer": NO_ANSWER, "citations": [], "chunks": chunks,
              "model": None, "usage": None, "cache": None, "fallback": False,
              "top_score": chunks[0]["score"] if chunks else None}
    if not chunks or chunks[0]["score"] < settings["min_score"]:
        return result  # "I don't know", with no model call (and nothing to cache)
    messages = build_messages(question, chunks)
    key = cache_key(settings["model"], messages) if cache is not None else None
    reply = cache.get(key) if cache is not None else None
    if reply is not None:
        result.update(cache="exact", model=reply.get("model"))
    else:
        if fallback:
            reply, used = chat_with_fallback(client, settings["model"], fallback, messages)
        else:
            reply, used = chat_with_retries(client, settings["model"], messages), settings["model"]
        result.update(model=reply.get("model") or used, usage=reply.get("usage"),
                      fallback=used != settings["model"])
        # A fallback's answer isn't kept: next time, the main model should answer.
        if not result["fallback"] and cacheable(reply):
            if cache is not None:
                cache.put(key, reply)
    text = reply["choices"][0]["message"].get("content") or ""
    result.update(answer=text, citations=cite(text, chunks))
    if semantic is not None and result["cache"] is None and not result["fallback"] \
            and cacheable(reply):
        semantic.add(vector, question, result)
    return result


def show(result):
    """Print an answer, its sources, and where it came from."""
    print(result["answer"])
    if result["citations"]:
        print("Sources: " + ", ".join(result["citations"]))
    if result["cache"] == "semantic":
        print(f"(from the semantic cache: {result['similarity']:.2f} similar to "
              f"\"{result['similar_question']}\")")
    elif result["cache"] == "exact":
        print("(from the exact cache: no model call)")
    elif result["model"] is None:
        print(f"(no model call: the best chunk scored {result['top_score']:.2f})")
    else:
        print(f"(answered by {result['model']}{', the fallback' if result['fallback'] else ''})")


def load_pairs(path=PAIRS):
    """pairs.jsonl: {"a", "b", "same", "split"} dictionaries."""
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def show_table(rows):
    print("threshold  hit rate  wrong hits")
    for row in rows:
        print(f"     {row['threshold']:.2f}     {row['hit_rate']:4.0%}  {row['wrong_hits']:10d}")


def tune(client, settings, pairs=None):
    """Task 3: the threshold table on the dev pairs, the pick, then the pick on the held-out
    pairs. Gives back (the pick, the held-out row)."""
    pairs = load_pairs() if pairs is None else pairs
    dev = [p for p in pairs if p["split"] == "dev"]
    held_out = [p for p in pairs if p["split"] != "dev"]
    dev_scores = pair_scores(client, settings, dev)
    rows = threshold_table(dev_scores, [p["same"] for p in dev])
    print(f"Dev set ({len(dev)} pairs):")
    show_table(rows)
    pick = pick_threshold(rows)
    if pick is None:
        print("Every threshold has wrong hits on the dev set.")
        return None, None
    print(f"Pick: {pick:.2f}, the lowest threshold with no wrong hits on the dev set.")
    scores = pair_scores(client, settings, held_out)
    row = threshold_table(scores, [p["same"] for p in held_out], thresholds=(pick,))[0]
    print(f"Held-out set ({len(held_out)} pairs), at {pick:.2f}: hit rate {row['hit_rate']:.0%}, "
          f"wrong hits {row['wrong_hits']}")
    for pair, score in zip(held_out, scores):
        if not pair["same"] and score >= pick:
            print(f"  wrong hit: {score:.2f}  {pair['a']} | {pair['b']}")
    return pick, row


def live():
    """Task 6, through `uv run course live llm-reliability`: the questions twice (the second
    time from the cache), then one answer streamed. About 5 chat calls."""
    settings = load_settings()
    fallback = fallback_model()
    if fallback and fallback.startswith("course-"):
        fallback = None  # the fake's backup model, from work/llm-reliability/.env: not real
    with open_client(settings) as client:
        index = build_index(client, settings)
        cache = ResponseCache(":memory:")  # empty every run, so the first pass asks the model
        passes = []
        for number in (1, 2):
            if number == 2:  # the stream goes between the passes, so the record ends with pass 2
                print(f"\nStreamed: {LIVE_QUESTIONS[0]}")
                stream = stream_question(client, index, settings, LIVE_QUESTIONS[0])
            print(f"\nPass {number}:")
            hits, calls, scores = cache.hits, 0, []
            for question in LIVE_QUESTIONS:
                result = ask(client, index, settings, question, cache=cache, fallback=fallback)
                calls += result["cache"] is None and result["model"] is not None
                scores.append(round(result["top_score"], 2))
                print(f"Q: {question}")
                show(result)
                if result["model"] is None and result["cache"] is None:
                    say(f"(the best chunk scored {result['top_score']:.2f}, under "
                        f"ASSISTANT_MIN_SCORE {settings['min_score']}: see the lesson, Task 6)")
            passes.append({"model_calls": calls, "cache_hits": cache.hits - hits,
                           "top_scores": scores})
            print(f"Pass {number}: {calls} model call(s), {cache.hits - hits} cache hit(s)")
    record = {"model": settings["model"], "questions": LIVE_QUESTIONS, "first_pass": passes[0],
              "second_pass": passes[1], "stream": stream}
    with open(RESULTS, "w") as f:
        json.dump(record, f, indent=2)
    print(f"\nWrote {RESULTS.name}")


def stream_question(client, index, settings, question):
    """Retrieve, then stream the answer to the screen; print its time to first token."""
    vector = embed(client, settings["embed_model"], [question], settings["embed_dimensions"])[0]
    chunks = [chunk for _, chunk in search(index, vector)]
    got = stream_chat(client, settings["model"], build_messages(question, chunks),
                      on_text=lambda piece: print(piece, end="", flush=True))
    print(f"\n(first token after {got['ttft']:.2f} s, all of it after {got['seconds']:.2f} s)")
    return {"ttft": round(got["ttft"], 3), "seconds": round(got["seconds"], 3),
            "characters": len(got["text"]), "usage": got["usage"]}


def main(args):
    command = args[0] if args else ""
    if command not in ("retry", "ask", "tune", "stream", "live"):
        sys.exit("Say what to do: retry, ask \"<question>\", tune, stream \"<question>\" or live "
                 "(see the lesson).")
    if command == "live":
        return live()
    settings = load_settings()
    with open_client(settings) as client:
        if command == "retry":
            reply = chat_with_retries(client, settings["model"], [{"role": "user", "content": FLAKY}])
            print(reply["choices"][0]["message"]["content"])
        elif command == "tune":
            tune(client, settings)
        else:
            question = " ".join(args[1:]) or LIVE_QUESTIONS[0]
            index = build_index(client, settings)
            if command == "stream":
                stream_question(client, index, settings, question)
            else:
                semantic = SemanticCache(THRESHOLD) if THRESHOLD is not None else None
                cache = ResponseCache()
                show(ask(client, index, settings, question, cache=cache, semantic=semantic,
                         fallback=fallback_model()))


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    try:
        main(sys.argv[1:])
    except AssistantError as err:
        sys.exit(str(err))
