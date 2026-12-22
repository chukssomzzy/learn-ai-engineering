"""A per-key rate limit and token quota"""

OPTIONAL = True

from _checks import (  # noqa: E402 - OPTIONAL comes first, as in every module
    API_KEY,
    LIMITS,
    OTHER_KEY,
    TASK6,
    UNDO,
    ask,
    json_of,
    send,
    server,
    stream,
)

from course.testing import fail  # noqa: E402

UNDO_USAGE = {"prompt_tokens": 1180, "completion_tokens": 62, "total_tokens": 1242}


def ready(s):
    for name in ("limit", "spend"):
        if not callable(getattr(s.loaded.module, name, None)):
            fail(f"I can't find a function called {name} in your app.py. Task 6 asks you to write "
                 f"`def {name}(...)`, spelled exactly like that.", see=TASK6)
    for name in ("per_minute", "daily_tokens"):
        if not hasattr(s.app.state, name):
            fail(f"After your lifespan ran, app.state has no {name}. Task 6 adds lines to the "
                 "lifespan that read ASSISTANT_RATE_PER_MINUTE and ASSISTANT_DAILY_TOKENS.",
                 see=TASK6)


def expect_429(response, what, most):
    if response.status_code != 429:
        fail(f"{what} answered {response.status_code}, but it should answer 429 Too Many "
             "Requests.", see=LIMITS)
    data = json_of(response, what, LIMITS)
    if not isinstance(data, dict) or not isinstance(data.get("detail"), str):
        fail(f"{what} answered 429 with {data!r}, but it should be {{\"detail\": \"...\"}}: raise "
             "HTTPException(status_code=429, detail=..., headers=...).", see=LIMITS)
    wait = response.headers.get("retry-after")
    if wait is None:
        fail(f"{what} answered 429 without a Retry-After header, so the client can't know when "
             "to try again: headers={\"Retry-After\": str(seconds)}.", see=LIMITS)
    if not wait.isdigit() or not 1 <= int(wait) <= most:
        fail(f"{what} answered 429 with Retry-After: {wait}, but it should be a whole number of "
             f"seconds between 1 and {most}: math.ceil() of the wait, as text.", see=LIMITS)


def test_requests_per_minute_per_key():
    """a key that sends too many requests in a minute gets 429 with Retry-After"""
    with server(ASSISTANT_RATE_PER_MINUTE="2") as s:
        ready(s)
        statuses = [ask(s, UNDO).status_code for _ in range(2)]
        third = ask(s, UNDO)
        other = ask(s, UNDO, key=OTHER_KEY)
        health = send(s, "GET /health", "GET", "/health", TASK6)
    if statuses != [200, 200]:
        fail(f"With ASSISTANT_RATE_PER_MINUTE=2, the first two requests to POST /ask answered "
             f"{statuses}, but both should answer 200: a new key starts with a full bucket.",
             see=LIMITS)
    expect_429(third, "With ASSISTANT_RATE_PER_MINUTE=2, a third POST /ask in the same second", 60)
    if other.status_code != 200:
        fail(f"After one key used up its requests, a request with another key answered "
             f"{other.status_code}, but it should answer 200: each key has its own bucket.",
             see=LIMITS)
    if health.status_code != 200:
        fail(f"GET /health answered {health.status_code} after the limit was reached, but it "
             "should never be limited.", see=LIMITS)


def test_daily_token_quota_per_key():
    """a key that used its tokens for today gets 429, streams included"""
    with server(ASSISTANT_DAILY_TOKENS="1000") as s:
        ready(s)
        first = ask(s, UNDO)
        second = ask(s, UNDO)
        response, events = stream(s, UNDO, key=OTHER_KEY)
        after_stream = ask(s, UNDO, key=OTHER_KEY)
    if first.status_code != 200:
        fail(f"With ASSISTANT_DAILY_TOKENS=1000, a key's first POST /ask answered "
             f"{first.status_code}, but it should answer 200: it hasn't used any tokens yet.",
             see=LIMITS)
    expect_429(second, "After an answer that used 1242 tokens, with ASSISTANT_DAILY_TOKENS=1000, "
               "the next POST /ask", 86400)
    if response.status_code != 200 or not events:
        fail(f"A key's first POST /ask/stream answered {response.status_code}, but it should "
             "answer 200: that key hasn't used any tokens yet.", see=LIMITS)
    if after_stream.status_code != 429:
        fail("After a streamed answer that used 1242 tokens, with ASSISTANT_DAILY_TOKENS=1000, the "
             f"same key's next POST /ask answered {after_stream.status_code}, but it should "
             "answer 429: count a stream's tokens too, from its done event's usage.", see=LIMITS)
    expect_429(after_stream, "After a streamed answer that used up the quota, the next POST /ask",
               86400)


def test_limits_come_after_the_key():
    """a request without a valid key gets 401, not 429, and doesn't use up anyone's requests"""
    with server(ASSISTANT_RATE_PER_MINUTE="1") as s:
        ready(s)
        refused = [ask(s, UNDO, key="wrong").status_code for _ in range(3)]
        mine = ask(s, UNDO, key=API_KEY)
    if refused != [401, 401, 401]:
        fail(f"Three requests with a wrong key answered {refused}, but each should answer 401: "
             "check the key first (limit depends on require_key).", see=LIMITS)
    if mine.status_code != 200:
        fail(f"After three refused requests with a wrong key, a request with a good key answered "
             f"{mine.status_code}, but it should answer 200.", see=LIMITS)


def refused(limit, key):
    """limit(key) called directly: its 429, or None if it let the key through."""
    from fastapi import HTTPException
    try:
        limit(key)
    except HTTPException as exc:
        if exc.status_code == 429:
            return exc
        raise
    return None


def test_the_bucket_refills():
    """a key that used up its requests can send again a moment later"""
    import time
    with server(ASSISTANT_RATE_PER_MINUTE="600") as s:
        ready(s)
        limit = s.loaded.module.limit
        if not any(refused(limit, API_KEY) for _ in range(2000)):
            fail("With ASSISTANT_RATE_PER_MINUTE=600, limit() let 2000 requests through at once, "
                 "but it should refuse the 601st or so with a 429.", see=LIMITS)
        time.sleep(0.5)  # at 600 a minute, room for 5 more requests
        later = refused(limit, API_KEY)
    if later is not None:
        fail("With ASSISTANT_RATE_PER_MINUTE=600, a key that used up its requests was still "
             "refused half a second later, when it had earned 5 more. The bucket should refill "
             "with time: tokens + (now - last) * state.per_minute / 60, up to per_minute.",
             see=LIMITS)


def test_the_quota_starts_again_each_day():
    """a key that used its tokens for today can ask again tomorrow (UTC)"""
    from datetime import datetime, timedelta
    with server(ASSISTANT_DAILY_TOKENS="1000") as s:
        ready(s)
        module = s.loaded.module
        module.spend(API_KEY, dict(UNDO_USAGE))
        if refused(module.limit, API_KEY) is None:
            fail("After spend() counted 1242 tokens, with ASSISTANT_DAILY_TOKENS=1000, limit() still "
                 "let the key through, but it should refuse it with a 429.", see=LIMITS)

        class Tomorrow(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime.now(tz) + timedelta(days=1)

        given = getattr(module, "datetime", None)
        module.datetime = Tomorrow
        try:
            tomorrow = refused(module.limit, API_KEY)
        finally:
            module.datetime = given
    if tomorrow is not None:
        fail("A key that used its tokens today was still refused tomorrow. Count each key's "
             "tokens per day: in limit() and spend(), the counter's key is "
             "(key, datetime.now(timezone.utc).date()), so a new day starts at 0.", see=LIMITS)
