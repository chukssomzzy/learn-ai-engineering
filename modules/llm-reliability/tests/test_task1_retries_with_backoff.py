"""Retries with backoff"""

from datetime import datetime, timezone

from _checks import (
    BACKOFF, CLIENT_ERRORS, DOWN, FAIL_WAYS, FLAKY, MODEL, RETRY, RETRY_AFTER, SLOW, TASK1,
    TIMEOUTS, Rng, Run, Sleeps, call_learner, client_for, constant, explain_crash, get_function,
    model, run_local, run_with, solution, status_of,
)

from course.testing import fail, fake_llm

NOW = datetime(2026, 12, 21, 10, 0, 0, tzinfo=timezone.utc)
TOO_LONG = {"model": MODEL, "rules": [
    {"name": "come-back-later", "reply": {"error": {"status": 429, "retry_after": 120,
                                                     "message": "Rate limit reached."}}}]}


def test_retry_statuses():
    """RETRY_STATUSES holds the statuses worth trying again, and no others"""
    s = solution()
    got = constant(s, "RETRY_STATUSES", "Task 1", TASK1)
    try:
        got = set(got)
    except TypeError:
        fail(f"RETRY_STATUSES is {got!r}, but it should be a set of numbers, like {{408, 429}}.",
             see=TASK1)
    if any(isinstance(x, str) for x in got):
        fail("RETRY_STATUSES holds strings, but response.status_code is a number: write 429, "
             "not \"429\".", see=TASK1)
    never = sorted(got & {400, 401, 403, 404, 422})
    if never:
        fail(f"RETRY_STATUSES has {', '.join(map(str, never))}. Those are client errors: the "
             "request itself is wrong (a bad body, a bad key, a wrong model name), and sending it "
             "again gets the same answer. Never retry them.", see=FAIL_WAYS)
    missing = sorted(RETRY - got)
    if missing:
        fail(f"RETRY_STATUSES is missing {', '.join(map(str, missing))}. Retry 408 (the request "
             "took too long), 429 (rate limited) and 500, 502, 503 and 504 (the server's own "
             "trouble).", see=FAIL_WAYS)
    extra = sorted(got - RETRY)
    if extra:
        fail(f"RETRY_STATUSES also has {', '.join(map(str, extra))}. Keep to 408, 429, 500, 502, "
             "503 and 504.", see=FAIL_WAYS)


def test_retry_after_seconds():
    """retry_after_seconds() reads a number of seconds or an HTTP date"""
    s = solution()
    func = get_function(s, "retry_after_seconds")
    for value in (None, ""):
        got = run_local(f"retry_after_seconds({value!r})", func, value).value
        if got is not None:
            fail(f"retry_after_seconds({value!r}) gave back {got!r}: with no header, give back "
                 "None, so the caller uses backoff instead.", see=RETRY_AFTER)
    for value, want in (("2", 2.0), ("0", 0.0), ("120", 120.0)):
        got = run_local(f"retry_after_seconds({value!r})", func, value).value
        if isinstance(got, str) or got is None or got != want:
            fail(f"retry_after_seconds({value!r}) gave back {got!r}, but it should give back "
                 f"{want}: the header is text, so turn it into a number with float(value).",
                 see=RETRY_AFTER)
    date = "Mon, 21 Dec 2026 10:00:05 GMT"
    run = call_learner(Run(what=f"retry_after_seconds({date!r}, now=...)"), func, date, now=NOW)
    if run.error is not None and isinstance(run.error, ValueError):
        fail(f"retry_after_seconds({date!r}, now=...) crashed with ValueError: {run.error}. The "
             "header can be a date too: when float() fails, read it with "
             "email.utils.parsedate_to_datetime(value).", see=RETRY_AFTER)
    if run.error is not None:
        explain_crash(run)
    got = run.value
    if got is None:
        fail(f"retry_after_seconds({date!r}, now=...) gave back None. The header can be a date: "
             "read it with email.utils.parsedate_to_datetime(value), and give back the seconds "
             "from now to then.", see=RETRY_AFTER)
    if isinstance(got, (int, float)) and abs(got - 5) > 0.01:
        fail(f"retry_after_seconds({date!r}, now=<10:00:00 that day>) gave back {got!r}, but "
             "that date is 5 seconds after now: (date - now).total_seconds(). Use the `now` "
             "argument when it's given.", see=RETRY_AFTER)
    past = "Mon, 21 Dec 2026 09:59:00 GMT"
    got = run_local(f"retry_after_seconds({past!r}, now=...)", func, past, now=NOW).value
    if got != 0:
        fail(f"retry_after_seconds() of a date already past gave back {got!r}: never wait less "
             "than 0 seconds. Give back max(0.0, seconds).", see=RETRY_AFTER)
    got = run_local("retry_after_seconds(\"soon\")", func, "soon").value
    if got is not None:
        fail(f"retry_after_seconds(\"soon\") gave back {got!r}: a header you can't read is no "
             "header, so give back None.", see=RETRY_AFTER)


def test_backoff_delay():
    """backoff_delay() doubles, is capped, and is jittered"""
    s = solution()
    func = get_function(s, "backoff_delay")
    rng = Rng(1.0)
    got = [run_local(f"backoff_delay({n}, rng)", func, n, rng).value for n in range(6)]
    if rng.calls == 0:
        fail("backoff_delay() didn't use the rng it was given. Draw the random number from it, "
             "rng.uniform(0, ...), not from the random module: the checks pass their own.",
             see=BACKOFF)
    want = [0.5, 1.0, 2.0, 4.0, 8.0, 8.0]
    if got[5] == 16.0:
        fail(f"backoff_delay(5) can be 16 seconds, but no wait should be longer than MAX_DELAY "
             "(8): min(MAX_DELAY, BASE_DELAY * 2 ** attempt).", see=BACKOFF)
    if not all(isinstance(g, (int, float)) for g in got) or any(abs(g - w) > 1e-9 for g, w in zip(got, want)):
        fail(f"With the random number at its top, backoff_delay(0) to backoff_delay(5) gave {got}, "
             f"but they should be {want}: BASE_DELAY doubled each try (BASE_DELAY * 2 ** attempt), "
             "never more than MAX_DELAY.", see=BACKOFF)
    half = [run_local(f"backoff_delay({n}, rng)", func, n, Rng(0.5)).value for n in range(4)]
    if all(abs(h - w) < 1e-9 for h, w in zip(half, want)):
        fail("backoff_delay() gives the same wait whatever the random number: that's no jitter. "
             "Full jitter waits a random time between 0 and the backoff: "
             "rng.uniform(0, min(MAX_DELAY, BASE_DELAY * 2 ** attempt)).", see=BACKOFF)
    zero = [run_local(f"backoff_delay({n}, rng)", func, n, Rng(0.0)).value for n in range(4)]
    if any(z > 1e-9 for z in zero):
        fail(f"With the random number at 0, backoff_delay() gave {zero}, but full jitter can wait "
             "anything from 0 up: rng.uniform(0, backoff). (Waiting half the backoff plus a "
             "random half is \"equal jitter\", another kind: use full jitter here.)",
             see=BACKOFF)


def test_retries_until_it_works():
    """chat_with_retries() waits and tries again after a 503 and a 429, then gives back the reply"""
    s = solution()
    func = get_function(s, "chat_with_retries")
    messages = [{"role": "user", "content": FLAKY}]
    sleeps = Sleeps()
    with model() as (llm, client):
        run = run_with(llm, "chat_with_retries(client, \"course-model\", ...)", func, client, MODEL,
                       messages, sleep=sleeps, rng=Rng(0.5), explain=False)
    tries = len(run.chats)
    if run.error is not None and tries == 1:
        fail(f"chat_with_retries() gave up after the first answer, a 503 (\"{str(run.error)[:80]}\"). "
             "503 is in RETRY_STATUSES: wait, then send the same request again.", see=TASK1)
    if run.error is not None:
        explain_crash(run)
    if tries != 3:
        fail(f"chat_with_retries() sent {tries} request(s). The fake answers 503, then 429, then "
             "the reply: it should send 3.", see=TASK1)
    if run.chats[0]["body"] != run.chats[2]["body"]:
        fail("chat_with_retries() sent a different request on a later try: send the same body "
             "every time.", see=TASK1)
    reply = run.value
    if not isinstance(reply, dict) or "choices" not in reply:
        fail(f"chat_with_retries() gave back {str(reply)[:150]!r}, but it should give back the "
             "whole reply, response.json().", see=TASK1)
    if len(sleeps) < 2:
        fail(f"chat_with_retries() waited {len(sleeps)} time(s) between its 3 tries (with the "
             "sleep it was given). Wait with sleep(seconds) before each new try, not "
             "time.sleep: the checks pass their own sleep, so they never really wait.", see=TASK1)
    if len(sleeps) > 2:
        fail(f"chat_with_retries() waited {len(sleeps)} times for 3 tries: wait only between "
             "tries.", see=TASK1)
    first, second = sleeps
    if abs(second - 1.0) > 1e-6:
        fail(f"After the 429, which came with the header Retry-After: 1, chat_with_retries() "
             f"waited {second!r} seconds. When the server says how long to wait, wait that long: "
             "retry_after_seconds(response.headers.get(\"retry-after\")).", see=RETRY_AFTER)
    if abs(first - 0.25) > 1e-6:
        fail(f"After the first 503 (no Retry-After), chat_with_retries() waited {first!r} seconds, "
             "but with the checks' random number at a half it should wait "
             "backoff_delay(0, rng) = 0.25. Pass the rng on: backoff_delay(attempt, rng), with "
             "attempt counting from 0.", see=BACKOFF)


def test_never_retries_a_client_error():
    """chat_with_retries() never retries a client error (400, 401, 403, 404, 422): it raises at once"""
    s = solution()
    func = get_function(s, "chat_with_retries")
    cases = [("an empty list of messages", "course-test-key", [], 400, None),
             ("a wrong key", "wrong-key", [{"role": "user", "content": "Hi"}], 401, None)]
    cases += [(f"a {status}", "course-test-key", [{"role": "user", "content": rule["when"]["last_user"]}],
               status, CLIENT_ERRORS)
              for rule in CLIENT_ERRORS["rules"] for status in [rule["reply"]["error"]["status"]]]
    for what, key, messages, status, script in cases:
        sleeps = Sleeps()
        with fake_llm(script, api_key="course-test-key") as llm, client_for(llm, key=key) as client:
            run = run_with(llm, f"chat_with_retries() with {what}", func, client, MODEL, messages,
                           sleep=sleeps, rng=Rng(0.5), explain=False)
        if run.error is None:
            fail(f"chat_with_retries() with {what} gave back {str(run.value)[:100]!r}, but the "
                 f"model API answered {status}. Raise AssistantError(status, message) for an error "
                 "status.", see=TASK1)
        if len(run.chats) > 1:
            fail(f"chat_with_retries() sent {len(run.chats)} requests when the first got {status}. "
                 f"{status} is a client error: the same request gets the same answer, so raise "
                 "AssistantError at once.", see=FAIL_WAYS)
        if type(run.error).__name__ != "AssistantError" or status_of(run.error) != status:
            fail(f"chat_with_retries() raised {type(run.error).__name__}: {str(run.error)[:150]} "
                 f"for a {status}. Raise AssistantError(response.status_code, message), so the "
                 "caller can see the status.", see=TASK1)


def test_gives_up_after_its_attempts():
    """chat_with_retries() stops after `attempts` tries, and raises AssistantError with the status"""
    s = solution()
    func = get_function(s, "chat_with_retries")
    messages = [{"role": "user", "content": "Are you there?"}]
    for attempts in (2, s.MAX_ATTEMPTS):
        sleeps = Sleeps()
        with model() as (llm, client):
            run = run_with(llm, f"chat_with_retries(client, \"{DOWN}\", ..., attempts={attempts})",
                           func, client, DOWN, messages, attempts=attempts, sleep=sleeps,
                           rng=Rng(0.5), explain=False)
        if run.error is None:
            fail(f"chat_with_retries() on a model that always answers 503 gave back "
                 f"{str(run.value)[:100]!r}. When the tries run out, raise the last error: "
                 "AssistantError(503, message).", see=TASK1)
        if len(run.chats) != attempts:
            fail(f"chat_with_retries(..., attempts={attempts}) on a model that's always down sent "
                 f"{len(run.chats)} request(s): send `attempts` in all (the first try counts), "
                 "and use the attempts argument, not MAX_ATTEMPTS.", see=TASK1)
        if len(sleeps) != attempts - 1:
            fail(f"chat_with_retries() waited {len(sleeps)} times for {attempts} tries. Wait only "
                 "between tries: after the last one, raise at once.", see=TASK1)
        if type(run.error).__name__ != "AssistantError" or status_of(run.error) != 503:
            fail(f"chat_with_retries() raised {type(run.error).__name__}: {str(run.error)[:150]} "
                 "when its tries ran out. Raise AssistantError(503, message), with the last "
                 "status, so a fallback can tell it's worth trying another model.", see=TASK1)


def test_retries_a_timeout():
    """chat_with_retries() tries again when no answer comes in time"""
    s = solution()
    func = get_function(s, "chat_with_retries")
    sleeps = Sleeps()
    with fake_llm(api_key="course-test-key") as llm, client_for(llm, timeout=1) as client:
        run = run_with(llm, "chat_with_retries(<a client that waits 1 second>, ...)", func, client,
                       MODEL, [{"role": "user", "content": SLOW}], sleep=sleeps, rng=Rng(0.5),
                       explain=False)
    if run.error is not None and len(run.chats) == 1:
        fail(f"chat_with_retries() crashed with {type(run.error).__name__} when the first answer "
             "took longer than the client's timeout. A timeout is worth another try: catch "
             "httpx.TransportError around client.post(...), then wait and try again.",
             see=TIMEOUTS)
    if run.error is not None:
        explain_crash(run)
    if len(run.chats) != 2 or len(sleeps) != 1:
        fail(f"chat_with_retries() sent {len(run.chats)} request(s) and waited {len(sleeps)} "
             "time(s) when the first try timed out and the second answered: it should send 2 and "
             "wait once in between.", see=TIMEOUTS)


def test_no_answer_at_all():
    """chat_with_retries() retries a refused connection, then raises AssistantError with no status"""
    import httpx
    s = solution()
    func = get_function(s, "chat_with_retries")
    sleeps = Sleeps()
    with httpx.Client(base_url="http://127.0.0.1:9/v1", timeout=2) as client:  # nothing listens
        run = call_learner(Run(what="chat_with_retries(<nothing listening>, ..., attempts=3)"), func,
                           client, MODEL, [{"role": "user", "content": "Hi"}], attempts=3,
                           sleep=sleeps, rng=Rng(0.5))
    if run.error is None:
        fail(f"chat_with_retries() gave back {run.value!r} when nothing answered.", see=TASK1)
    if len(sleeps) == 0:
        fail(f"chat_with_retries() crashed with {type(run.error).__name__} at once when the "
             "connection was refused. A connection error is worth another try (the server may "
             "be restarting): catch httpx.TransportError, which covers it and timeouts.",
             see=TIMEOUTS)
    if len(sleeps) != 2:
        fail(f"chat_with_retries(..., attempts=3) waited {len(sleeps)} times when nothing "
             "answered: it should try 3 times and wait twice.", see=TASK1)
    if type(run.error).__name__ != "AssistantError" or status_of(run.error) is not None:
        fail(f"When nothing answered, chat_with_retries() raised {type(run.error).__name__}: "
             f"{str(run.error)[:150]}. Raise AssistantError(None, \"...\"): status None says no "
             "answer came at all.", see=TASK1)


def test_too_long_a_wait_is_not_waited():
    """chat_with_retries() doesn't wait when Retry-After asks for more than MAX_RETRY_AFTER"""
    s = solution()
    func = get_function(s, "chat_with_retries")
    sleeps = Sleeps()
    with fake_llm(TOO_LONG, api_key="course-test-key") as llm, client_for(llm) as client:
        run = run_with(llm, "chat_with_retries() with Retry-After: 120", func, client, MODEL,
                       [{"role": "user", "content": "Hi"}], sleep=sleeps, rng=Rng(0.5),
                       explain=False)
    if sleeps and max(sleeps) >= 120:
        fail(f"chat_with_retries() waited {max(sleeps)} seconds because Retry-After said 120. "
             "That's longer than MAX_RETRY_AFTER (60): a user won't wait two minutes. Raise the "
             "error at once instead.", see=RETRY_AFTER)
    if len(run.chats) != 1 or run.error is None:
        fail(f"chat_with_retries() sent {len(run.chats)} request(s) when the first said "
             "Retry-After: 120. Over MAX_RETRY_AFTER, don't wait and don't retry: raise "
             "AssistantError(429, message).", see=RETRY_AFTER)
    if status_of(run.error) != 429:
        fail(f"chat_with_retries() raised {type(run.error).__name__}: {str(run.error)[:150]}. "
             "Raise AssistantError(429, message).", see=TASK1)
