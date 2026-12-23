"""Exact response caching"""

import re
import sqlite3
import tempfile
from pathlib import Path

from _checks import (
    ENV, EXACT, FRESH, MODEL, SLUG, TASK2, UNDO, get_function, ignored_by, index, model, run_local,
    run_with, settings, solution, tracked,
)

from course.testing import expect_env_not_tracked, fail

MESSAGES = [{"role": "system", "content": "Answer briefly."},
            {"role": "user", "content": "What is a commit?"}]


def reply(text="A snapshot of your files.", finish="stop", refusal=None):
    return {"model": MODEL, "choices": [{"index": 0, "finish_reason": finish,
                                         "message": {"role": "assistant", "content": text,
                                                     "refusal": refusal}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 6, "total_tokens": 16}}


class Clock:
    """A clock the check moves by hand."""

    def __init__(self, now=1_000_000.0):
        self.now = now

    def __call__(self):
        return self.now


def test_env_stays_out_of_git():
    """no .env file is tracked by Git"""
    expect_env_not_tracked(see=ENV)


def test_cache_file_is_ignored():
    """Git ignores work/llm-reliability/cache.db, and it isn't committed"""
    rel = f"work/{SLUG}/cache.db"
    if tracked(rel):
        fail(f"Git is tracking {rel}. It holds cached answers, which belong on your computer "
             f"only. Run: git rm --cached {rel}, then ignore it (see Task 2) and commit.",
             see=TASK2)
    if ignored_by(rel) is None:
        fail(f"Git doesn't ignore {rel}. Make the file work/{SLUG}/.gitignore with the line "
             "cache.db in it, then commit the .gitignore.", see=TASK2)


def test_cache_key():
    """cache_key() is one SHA-256 for the model, the messages and the parameters"""
    s = solution()
    func = get_function(s, "cache_key")
    key = run_local("cache_key(\"course-model\", messages)", func, MODEL, MESSAGES).value
    if not isinstance(key, str) or not re.fullmatch(r"[0-9a-f]{64}", key):
        fail(f"cache_key() gave back {key!r}, but it should give back a SHA-256 as 64 hex "
             "characters: hashlib.sha256(text.encode()).hexdigest().", see=EXACT)
    again = run_local("cache_key() a second time", func, MODEL, [dict(m) for m in MESSAGES]).value
    if again != key:
        fail("cache_key() gave two different keys for the same call. Build the text with "
             "json.dumps(..., sort_keys=True), never with something that changes from run to run "
             "(like id() or the time).", see=EXACT)
    one = run_local("cache_key(..., {\"temperature\": 0, \"max_tokens\": 50})", func, MODEL,
                    MESSAGES, {"temperature": 0, "max_tokens": 50}).value
    other = run_local("cache_key(..., {\"max_tokens\": 50, \"temperature\": 0})", func, MODEL,
                      MESSAGES, {"max_tokens": 50, "temperature": 0}).value
    if one != other:
        fail("cache_key() gave different keys for the same parameters written in another order. "
             "Use json.dumps(..., sort_keys=True).", see=EXACT)
    changes = {
        "the model": (BACKUP_MODEL, MESSAGES, None),
        "the question": (MODEL, MESSAGES[:1] + [{"role": "user", "content": "What is a branch?"}], None),
        "the system prompt": (MODEL, [{"role": "system", "content": "Answer at length."}] + MESSAGES[1:], None),
        "the temperature": (MODEL, MESSAGES, {"temperature": 1}),
    }
    base = run_local("cache_key(..., {\"temperature\": 0})", func, MODEL, MESSAGES,
                     {"temperature": 0}).value
    for what, args in changes.items():
        changed = run_local(f"cache_key() with another {what}", func, *args).value
        compare = base if what == "the temperature" else key
        if changed == compare:
            fail(f"cache_key() gave the same key when only {what} changed, so the cache would "
                 f"give back an answer to a different call. Put {what} in the text you hash: "
                 "[CACHE_VERSION, model, messages, params or {}].", see=EXACT)
    none_key = run_local("cache_key(model, messages, None)", func, MODEL, MESSAGES, None).value
    empty_key = run_local("cache_key(model, messages, {})", func, MODEL, MESSAGES, {}).value
    if none_key != empty_key:
        fail("cache_key() gives different keys for params=None and params={}, but both mean no "
             "parameters: use params or {}.", see=EXACT)
    saved = s.CACHE_VERSION
    try:
        s.CACHE_VERSION = saved + 1
        bumped = run_local("cache_key() after CACHE_VERSION changed", func, MODEL, MESSAGES).value
    finally:
        s.CACHE_VERSION = saved
    if bumped == key:
        fail("cache_key() gave the same key after CACHE_VERSION changed. Put CACHE_VERSION in the "
             "text you hash: adding 1 to it is how you throw every cached answer away.",
             see=FRESH)


BACKUP_MODEL = "course-backup"


def test_cacheable():
    """cacheable() keeps whole answers, and never a cut-off reply, a refusal or an empty one"""
    s = solution()
    func = get_function(s, "cacheable")
    cases = [
        ("a whole answer", reply(), True),
        ("a model's \"I don't know\"", reply("I don't know: the chunks don't say."), True),
        ("a reply cut off by the token limit (finish_reason \"length\")",
         reply("Run git reset --so", finish="length"), False),
        ("a reply the provider's filter stopped (finish_reason \"content_filter\")",
         reply("Here is how to", finish="content_filter"), False),
        ("a refusal (content None)", reply(None, refusal="I can't help with that."), False),
        ("an empty answer", reply(""), False),
    ]
    for what, value, want in cases:
        got = run_local(f"cacheable(<{what}>)", func, value).value
        if bool(got) != want:
            why = {
                True: "It finished normally and has text, so it may be kept. (The key holds the "
                      "chunks, so if the lessons change, the key changes too.)",
                False: "Keep only replies with finish_reason \"stop\" and some text: "
                       "choice[\"finish_reason\"] == \"stop\" and bool(choice[\"message\"].get(\"content\")).",
            }[want]
            fail(f"cacheable(<{what}>) gave back {got!r}, but it should be {want}. {why}",
                 see=EXACT)


def test_response_cache():
    """ResponseCache keeps a reply in SQLite for ttl seconds, and counts hits and misses"""
    s = solution()
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "cache.db"
        clock = Clock()
        cache = s.ResponseCache(path, ttl=60, clock=clock)
        run = run_local("cache.get(<a key never saved>)", cache.get, "a" * 64)
        if run.value is not None:
            fail(f"cache.get() of a key never saved gave back {run.value!r}: give back None.",
                 see=EXACT)
        if (cache.hits, cache.misses) != (0, 1):
            fail(f"After one lookup that found nothing, hits is {cache.hits} and misses "
                 f"{cache.misses}: it should be 0 and 1. Add 1 to self.misses.", see=EXACT)
        saved = reply()
        run_local("cache.put(key, reply)", cache.put, "b" * 64, saved)
        got = run_local("cache.get(key)", cache.get, "b" * 64).value
        if got is None:
            fail("cache.get() found nothing just after cache.put() saved a reply. Save the time "
                 "with self.clock(), and compare with self.clock() in get(), not time.time(): the "
                 "checks pass their own clock. And save in the table the starter makes, "
                 "responses.", see=EXACT)
        if got != saved:
            fail(f"cache.get() just after cache.put() gave back {str(got)[:150]!r}, not the reply "
                 "that was saved. Save json.dumps(reply), and give back json.loads(...) of it.",
                 see=EXACT)
        if (cache.hits, cache.misses) != (1, 1):
            fail(f"After a miss and a hit, hits is {cache.hits} and misses {cache.misses}: count "
                 "each lookup once.", see=EXACT)
        rows = sqlite3.connect(path).execute("SELECT count(*) FROM responses").fetchone()[0]
        if rows != 1:
            fail(f"The cache file has {rows} rows after one put(): save in the table the starter "
                 "makes, responses, and call self.db.commit() so it's really written.", see=EXACT)
        clock.now += 59
        if run_local("cache.get(key) 59 s later", cache.get, "b" * 64).value != saved:
            fail("cache.get() gave back nothing 59 seconds after put(), with ttl=60: an answer is "
                 "fresh for ttl seconds.", see=FRESH)
        clock.now += 2
        late = run_local("cache.get(key) 61 s later", cache.get, "b" * 64).value
        if late is not None:
            fail("cache.get() still gave back the reply 61 seconds after put(), with ttl=60. Save "
                 "the time with each reply (self.clock()), and treat one older than self.ttl as a "
                 "miss. Use self.clock(), not time.time(): the checks move their own clock.",
                 see=FRESH)
        newer = reply("A newer answer.")
        run_local("cache.put(key, <a newer reply>)", cache.put, "b" * 64, newer)
        other = s.ResponseCache(path, ttl=60, clock=clock)
        got = run_local("a second ResponseCache on the same file: get(key)", other.get, "b" * 64).value
        if got != newer:
            fail(f"A second ResponseCache on the same file got {str(got)[:120]!r}, not the newer "
                 "reply. put() should replace an older reply (INSERT OR REPLACE) and commit, so "
                 "the next run finds it.", see=EXACT)


def test_ask_uses_the_cache():
    """with the cache, asking the same question again makes no model call"""
    s = solution()
    idx = index()
    cache = s.ResponseCache(":memory:")
    with model() as (llm, client):
        first = run_with(llm, f"ask(..., \"{UNDO}\", cache=cache)", s.ask, client, idx,
                         settings(llm), UNDO, cache=cache)
        second = run_with(llm, f"ask(..., \"{UNDO}\", cache=cache) again", s.ask, client, idx,
                          settings(llm), UNDO, cache=cache)
    if len(first.chats) != 1:
        fail(f"The first ask() with an empty cache made {len(first.chats)} model call(s): it "
             "should make 1. Does cache.get() give back None for a key it never saw?", see=EXACT)
    if second.chats:
        fail("Asking the same question a second time still called the model: the cache missed. "
             "Is cacheable() True for a whole answer, and does put() save it where get() looks?",
             see=EXACT)
    if second.value["answer"] != first.value["answer"] or second.value["cache"] != "exact":
        fail("The second ask() should give back the same answer, from the exact cache.", see=EXACT)
