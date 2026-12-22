"""Fall back to a second model"""

import json

from _checks import (
    BACKUP, CLIENT_ERRORS, DOWN, FALLBACKS, KEY, KEYERROR, MODEL, TASK4, Rng, Run, Sleeps,
    call_learner, client_for, explain_crash, get_function, messages_for, model, run_with,
    solution, status_of,
)

from course.testing import fail, fake_llm


def options():
    return {"sleep": Sleeps(), "rng": Rng(0.5), "attempts": 2}


def test_falls_back_when_the_model_is_down():
    """chat_with_fallback() asks the fallback model when the main one still fails"""
    s = solution()
    func = get_function(s, "chat_with_fallback")
    with model() as (llm, client):
        messages = messages_for(client, llm, KEYERROR)
        run = run_with(llm, f"chat_with_fallback(client, \"{DOWN}\", \"{BACKUP}\", messages)", func,
                       client, DOWN, BACKUP, messages, explain=False, **options())
    asked = [r["body"].get("model") for r in run.chats]
    if run.error is not None and BACKUP not in asked:
        fail(f"chat_with_fallback() raised {type(run.error).__name__}: {str(run.error)[:120]} "
             f"without asking {BACKUP}. When the main model still fails with a status worth "
             "retrying (here 503), catch the AssistantError and call chat_with_retries() with "
             "the fallback model.", see=TASK4)
    if run.error is not None:
        explain_crash(run)
    if asked.count(DOWN) < 2:
        fail(f"chat_with_fallback() asked {DOWN} {asked.count(DOWN)} time(s) before the fallback. "
             "Give the main model its retries first: chat_with_retries(client, model, messages, "
             "**options), with the options passed on.", see=FALLBACKS)
    if asked.count(DOWN) > 2:
        fail(f"chat_with_fallback() asked {DOWN} {asked.count(DOWN)} times with attempts=2. Pass "
             "the options on to chat_with_retries(): **options.", see=TASK4)
    if asked[-1] != BACKUP or asked.count(BACKUP) != 1:
        fail(f"chat_with_fallback() asked these models, in order: {asked}. After the main model "
             f"fails, ask {BACKUP} once (with its own retries if it fails too).", see=TASK4)
    got = run.value
    if not (isinstance(got, tuple) and len(got) == 2):
        fail(f"chat_with_fallback() gave back {str(got)[:120]!r}: give back two things, the reply "
             "and the model that answered: `return reply, fallback`.", see=TASK4)
    reply, used = got
    if used != BACKUP:
        fail(f"chat_with_fallback() said {used!r} answered, but it was {BACKUP}: give back the "
             "model that really answered, so you can record it.", see=FALLBACKS)
    if not isinstance(reply, dict) or "choices" not in reply:
        fail("chat_with_fallback() should give back the fallback's whole reply first.", see=TASK4)


def test_no_fallback_when_the_main_model_answers():
    """chat_with_fallback() uses only the main model when it answers"""
    s = solution()
    func = get_function(s, "chat_with_fallback")
    with model() as (llm, client):
        messages = messages_for(client, llm, KEYERROR)
        run = run_with(llm, f"chat_with_fallback(client, \"{MODEL}\", \"{BACKUP}\", messages)", func,
                       client, MODEL, BACKUP, messages, **options())
    asked = [r["body"].get("model") for r in run.chats]
    if asked != [MODEL]:
        fail(f"chat_with_fallback() asked {asked} when the main model answered at once: ask only "
             "the main model.", see=TASK4)
    if not (isinstance(run.value, tuple) and len(run.value) == 2) or run.value[1] != MODEL:
        fail(f"chat_with_fallback() gave back {str(run.value)[:120]!r}: give back "
             f"(reply, \"{MODEL}\") when the main model answered.", see=TASK4)


def test_never_falls_back_on_a_client_error():
    """chat_with_fallback() never asks the fallback after a client error, like 400, 401 or 404"""
    s = solution()
    func = get_function(s, "chat_with_fallback")
    for what, key, messages, status, script in (
            ("an empty list of messages", KEY, [], 400, None),
            ("a wrong key", "wrong-key", [{"role": "user", "content": "Hi"}], 401, None),
            ("a model name that doesn't exist", KEY, [{"role": "user", "content": "Not found"}], 404,
             CLIENT_ERRORS)):
        with fake_llm(script, api_key=KEY) as llm, client_for(llm, key=key) as client:
            run = run_with(llm, f"chat_with_fallback() with {what}", func, client, MODEL, BACKUP,
                           messages, explain=False, **options())
        asked = [r["body"].get("model") if r["body"] else None for r in run.chats]
        if BACKUP in asked:
            fail(f"chat_with_fallback() asked {BACKUP} after a {status} ({what}). A {status} means "
                 "the request is wrong (your bug): the second model gets the same request and "
                 "fails the same way. Raise the error when it has a status (not None) that isn't "
                 "in RETRY_STATUSES.",
                 see=FALLBACKS)
        if run.error is None or status_of(run.error) != status:
            fail(f"chat_with_fallback() with {what} should raise the AssistantError({status}, ...) "
                 f"that chat_with_retries() raised; it gave {run.error or run.value!r}.",
                 see=TASK4)


def _no_answer_from(main):
    """A client whose model API never answers for `main` (a refused connection), and answers
    for any other model. It writes down the models asked, in order."""
    import httpx

    asked = []

    def handler(request):
        name = json.loads(request.content).get("model")
        asked.append(name)
        if name == main:
            raise httpx.ConnectError("connection refused", request=request)
        return httpx.Response(200, json={
            "id": "chatcmpl-fallback", "object": "chat.completion", "model": name,
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": "The fallback answered."}}],
            "usage": {"prompt_tokens": 9, "completion_tokens": 4, "total_tokens": 13}})
    client = httpx.Client(base_url="http://model.test/v1", transport=httpx.MockTransport(handler))
    return client, asked


def test_falls_back_when_no_answer_comes():
    """chat_with_fallback() asks the fallback model when the main one gives no answer at all"""
    s = solution()
    func = get_function(s, "chat_with_fallback")
    client, asked = _no_answer_from(MODEL)
    with client:
        run = call_learner(Run(what=f"chat_with_fallback(client, \"{MODEL}\", \"{BACKUP}\", ...) "
                                    f"when {MODEL} never answers"),
                           func, client, MODEL, BACKUP, [{"role": "user", "content": "Hi"}],
                           **options())
    if BACKUP not in asked:
        fail(f"chat_with_fallback() never asked {BACKUP} when the main model gave no answer at all "
             "(a refused connection, so chat_with_retries() raised AssistantError with status "
             "None). No answer is worth a fallback too: re-raise only when err.status is not None "
             "and isn't in RETRY_STATUSES.", see=FALLBACKS)
    if run.error is not None:
        explain_crash(run)
    if not (isinstance(run.value, tuple) and len(run.value) == 2) or run.value[1] != BACKUP:
        fail(f"chat_with_fallback() gave back {str(run.value)[:120]!r} when {BACKUP} answered: "
             f"give back (reply, \"{BACKUP}\").", see=TASK4)


def test_no_fallback_model_means_the_error_goes_on():
    """chat_with_fallback() with no fallback model raises the main model's error"""
    s = solution()
    func = get_function(s, "chat_with_fallback")
    with model() as (llm, client):
        run = run_with(llm, f"chat_with_fallback(client, \"{DOWN}\", None, ...)", func, client, DOWN,
                       None, [{"role": "user", "content": "Hi"}], explain=False, **options())
    if run.error is None or status_of(run.error) != 503:
        fail(f"chat_with_fallback() with fallback=None should raise the main model's "
             f"AssistantError(503, ...); it gave {run.error or run.value!r}.", see=TASK4)
    if any(r["body"].get("model") is None for r in run.chats):
        fail("chat_with_fallback() sent a request with no model when fallback was None: only "
             "fall back when there is a fallback model.", see=TASK4)
