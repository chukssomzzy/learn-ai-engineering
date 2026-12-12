"""Retry on invalid JSON as the fallback"""

from _checks import (
    RETRY, TASK5, attempt, catch_all_not_allowed, error_classes, expect_fields, expect_raised,
    explain_crash, get_function, is_validation_error, model_server, nothing_sent, solution,
)

from course.testing import fail


def run(module, llm, client, name, **kwargs):
    """extract_with_retries(client, <name>, ...): returns what, value, error, printed, sent."""
    extract_with_retries = get_function(module, "extract_with_retries")
    shown = "".join(f", {k}={v!r}" for k, v in kwargs.items())
    what = f"extract_with_retries(client, {name}{shown})"
    llm.clear()
    value, error, printed = attempt(what, extract_with_retries, client, getattr(module, name),
                                    **kwargs)
    sent = llm.model_requests
    if not sent:
        if error is not None:
            explain_crash(what, error, see=TASK5)
        nothing_sent(what)
    first = sent[0]["body"] or {}
    if "response_format" in first:
        fail(f"{what} sent a response_format. This function is the fallback for models without "
             "schema support, like course-basic: it answers 400 to response_format. Send only "
             "\"model\" and \"messages\".", see=RETRY)
    want = kwargs.get("model", module.BASIC_MODEL)
    if first.get("model") != want:
        fail(f"{what} sent \"model\": {first.get('model')!r}. Send the model you were given: "
             "\"model\": model (the parameter, which is course-basic unless the caller says "
             "otherwise). Task 6 passes your real model's name in it.", see=TASK5)
    messages = first.get("messages") or []
    email = getattr(module, name)
    if not (len(messages) >= 2 and isinstance(messages[0], dict)
            and messages[0].get("content") == module.FIELDS_PROMPT
            and messages[-1] == {"role": "user", "content": email}):
        fail(f"{what} first sent {str(messages)[:200]}. Start with the same two messages as "
             "extract_fields: FIELDS_PROMPT as the system message, then the email as the user "
             "message.", see=TASK5)
    return what, value, error, printed, sent


def expect_a_good_retry(what, sent, bad, words):
    """The second request repeats the first, then adds the bad reply and what was wrong."""
    if len(sent) < 2:
        fail(f"{what} sent only one request. The model's first reply wasn't valid, so ask again: "
             "catch the ValidationError inside your loop, and go round again.", see=RETRY)
    first = sent[0]["body"]["messages"]
    second = sent[1]["body"]["messages"]
    if second == first:
        fail(f"{what} sent the same messages again. The model then gives the same wrong answer "
             "every time. Before you ask again, add the bad reply as an assistant message and a "
             "user message that says what was wrong.", see=RETRY)
    if second[:len(first)] != first:
        fail(f"{what} changed the first messages when it asked again. Keep them, and add the "
             "two new ones at the end with messages.append(...).", see=RETRY)
    added = second[len(first):]
    if not added or added[0] != {"role": "assistant", "content": bad}:
        fail(f"{what} asked again without the model's bad reply. Add it first, as it was: "
             "{\"role\": \"assistant\", \"content\": content}, so the model sees what it said.",
             see=RETRY)
    if len(added) < 2 or not isinstance(added[-1], dict) or added[-1].get("role") != "user":
        fail(f"{what} added the bad reply but no user message after it. Add one that says what "
             "was wrong: {\"role\": \"user\", \"content\": f\"That reply wasn't valid: {err}...\"}.",
             see=RETRY)
    feedback = str(added[-1].get("content"))
    if words.lower() not in feedback.lower():
        fail(f"{what} told the model {feedback[:200]!r}, which doesn't say what was wrong. Put "
             f"the ValidationError in the message (f\"... {{err}}\"): here it mentions {words!r}, "
             "and the model needs that to fix its answer.", see=RETRY)


def test_a_good_first_reply_needs_no_retry():
    """extract_with_retries(client, LINUS): one request, to the model the caller names"""
    module = solution()
    with model_server() as (llm, client):
        for kwargs in ({}, {"model": "course-model"}):
            what, value, error, printed, sent = run(module, llm, client, "LINUS", **kwargs)
            if error is not None:
                explain_crash(what, error, see=TASK5)
            expect_fields(module, what, value, printed, "LINUS", see=TASK5)
            if len(sent) != 1:
                fail(f"{what} sent {len(sent)} requests, but the first reply was valid. Return as "
                     "soon as a reply is valid: return EmailFields.model_validate_json(content), "
                     "inside the try.", see=RETRY)


def test_a_code_fenced_reply_is_retried():
    """ADA: course-basic wraps its JSON in a ``` code fence, so ask again, saying why"""
    module = solution()
    with model_server() as (llm, client):
        what, value, error, printed, sent = run(module, llm, client, "ADA")
    bad = ("```json\n{\"sender_name\": \"Ada Lovelace\", \"order_id\": \"A-1042\", "
           "\"category\": \"refund\", \"urgent\": false}\n```")
    if error is not None and len(sent) < 2:
        if is_validation_error(error):
            fail(f"{what} crashed with the first reply's ValidationError. That's the moment to "
                 "ask again: put the parsing in a try, inside a for loop, and catch "
                 "ValidationError.", see=RETRY)
        explain_crash(what, error, see=TASK5)
    expect_a_good_retry(what, sent, bad, "Invalid JSON")
    if error is not None:
        explain_crash(what, error, see=TASK5)
    expect_fields(module, what, value, printed, "ADA", see=TASK5)
    if len(sent) != 2:
        fail(f"{what} sent {len(sent)} requests, but the second reply was valid. Return as soon "
             "as a reply is valid.", see=RETRY)


def test_a_wrong_value_is_retried():
    """GRACE: course-basic sends "urgent": "very", so ask again, saying it's urgent that's wrong"""
    module = solution()
    with model_server() as (llm, client):
        what, value, error, printed, sent = run(module, llm, client, "GRACE")
    bad = ('{"sender_name": "Grace Hopper", "order_id": "B-2001", "category": "delivery", '
           '"urgent": "very"}')
    if error is not None and len(sent) < 2:
        if is_validation_error(error):
            fail(f"{what} crashed with the first reply's ValidationError. That's the moment to "
                 "ask again: put the parsing in a try, inside a for loop, and catch "
                 "ValidationError.", see=RETRY)
        explain_crash(what, error, see=TASK5)
    expect_a_good_retry(what, sent, bad, "urgent")
    if error is not None:
        explain_crash(what, error, see=TASK5)
    expect_fields(module, what, value, printed, "GRACE", see=TASK5)


def test_it_gives_up_after_tries():
    """AWAY: course-basic never sends JSON, so after `tries` requests, ExtractionError"""
    module = solution()
    base, _, _ = error_classes(module)
    with model_server() as (llm, client):
        for kwargs in ({}, {"tries": 2}):
            what, value, error, printed, sent = run(module, llm, client, "AWAY", **kwargs)
            tries = kwargs.get("tries", 3)
            if len(sent) != tries:
                hint = ("Use the parameter: for attempt in range(tries):" if len(sent) in (2, 3)
                        else "Ask at most `tries` times: for attempt in range(tries):")
                fail(f"{what} sent {len(sent)} requests. It should ask exactly {tries} times, then "
                     f"give up. {hint}", see=RETRY)
            error = expect_raised(what, value, error, printed,
                                  f"raise ExtractionError after {tries} tries", RETRY)
            if is_validation_error(error):
                fail(f"{what} raised the last ValidationError. After the loop, raise your own "
                     "error, which says what happened: raise ExtractionError(f\"no valid answer "
                     "after {tries} tries\").", see=RETRY)
            if not isinstance(error, base):
                explain_crash(what, error, see=TASK5)
    catch_all_not_allowed(module, "extract_with_retries", "ValidationError", RETRY)


def test_cut_off_and_refused_replies_are_not_retried():
    """MARGARET and MALLORY: a cut-off reply or a refusal isn't bad JSON, so no retry"""
    module = solution()
    _, cut, refused = error_classes(module)
    with model_server() as (llm, client):
        for name, want in (("MARGARET", cut), ("MALLORY", refused)):
            what, value, error, printed, sent = run(module, llm, client, name)
            error = expect_raised(what, value, error, printed, f"raise {want.__name__}", TASK5)
            if not isinstance(error, want) or len(sent) != 1:
                fail(f"{what} sent {len(sent)} request(s) and raised {type(error).__name__}. A "
                     f"{'cut-off reply' if want is cut else 'refusal'} isn't a JSON mistake, and "
                     "asking again won't fix it: read each reply with content_of(reply), outside "
                     f"the try, so its {want.__name__} goes straight to the caller.", see=RETRY)
