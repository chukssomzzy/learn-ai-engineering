"""Detect a cut-off reply and a refusal"""

from _checks import (
    CUT_OFF, REFUSALS, TASK4, attempt, error_classes, expect_fields, expect_raised, explain_crash,
    get_function, is_validation_error, model_server, nothing_sent, sent_since, solution,
)

from course.testing import fail

REFUSAL = "I'm sorry, but I can't help with that request."


def reply(content, finish_reason="stop", refusal=None, with_refusal_key=True):
    """A chat completion, shaped like the real thing."""
    message = {"role": "assistant", "content": content}
    if with_refusal_key:
        message["refusal"] = refusal
    return {"id": "chatcmpl-check", "object": "chat.completion", "model": "course-model",
            "choices": [{"index": 0, "message": message, "finish_reason": finish_reason}]}


def test_the_error_classes():
    """ExtractionError, and CutOffError and RefusalError, two kinds of it"""
    error_classes(solution())


def test_content_of_reads_each_kind_of_reply():
    """content_of gives back the text, and raises for a cut-off reply or a refusal"""
    module = solution()
    _, cut, refused = error_classes(module)
    content_of = get_function(module, "content_of")
    text = '{"order_id": "A-1042"}'

    what = "content_of(a normal reply)"
    value, error, printed = attempt(what, content_of, reply(text))
    if isinstance(error, refused):
        fail(f"{what} raised RefusalError, but the model didn't refuse: its \"refusal\" is null "
             "(None). The key is there in every reply, so test its value: "
             "if message.get(\"refusal\"):", see=REFUSALS)
    if error is not None:
        explain_crash(what, error, see=TASK4)
    if value != text:
        fail(f"{what} gave back {value!r}. It should give back the message's content, "
             f"{text!r}: reply[\"choices\"][0][\"message\"][\"content\"].", see=TASK4)

    what = "content_of(a reply with no \"refusal\" key, as some providers send)"
    value, error, printed = attempt(what, content_of, reply(text, with_refusal_key=False))
    if isinstance(error, KeyError):
        fail(f"{what} crashed with KeyError: {error}. Some providers leave \"refusal\" out when "
             "there's none. Read it with message.get(\"refusal\"), which gives None instead of "
             "crashing.", see=REFUSALS)
    if error is not None:
        explain_crash(what, error, see=TASK4)
    if value != text:
        fail(f"{what} gave back {value!r} instead of the content, {text!r}.", see=TASK4)

    what = "content_of(a reply with finish_reason \"length\")"
    value, error, printed = attempt(what, content_of, reply('{"order_id": "A-10', "length"))
    error = expect_raised(what, value, error, printed, "raise CutOffError: the reply is cut off",
                          CUT_OFF)
    if not isinstance(error, cut):
        explain_crash(what, error, see=CUT_OFF)

    what = "content_of(a refused reply)"
    value, error, printed = attempt(what, content_of, reply(None, refusal=REFUSAL))
    error = expect_raised(what, value, error, printed,
                          "raise RefusalError, with the model's refusal in the message", REFUSALS)
    if not isinstance(error, refused):
        explain_crash(what, error, see=REFUSALS)
    if REFUSAL not in str(error):
        fail(f"{what} raised RefusalError({str(error)!r}), without the model's words. Put them in "
             "the message, so a person can see why: f\"the model refused: {message['refusal']}\".",
             see=REFUSALS)


def raises_from_extract_fields(module, name, want, words, see):
    extract_fields = get_function(module, "extract_fields")
    what = f"extract_fields(client, {name})"
    with model_server() as (llm, client):
        value, error, printed = attempt(what, extract_fields, client, getattr(module, name))
        sent = sent_since(llm, 0)
    if not sent:
        if error is not None:
            explain_crash(what, error, see=TASK4)
        nothing_sent(what)
    error = expect_raised(what, value, error, printed, f"raise {want.__name__}", see)
    if is_validation_error(error):
        fail(f"{what} crashed with ValidationError: {str(error).splitlines()[0]}\nThe model {words}, "
             "and Pydantic only saw broken JSON. Read the reply with content_of(reply) BEFORE you "
             f"parse it, so the {want.__name__} comes first: "
             "EmailFields.model_validate_json(content_of(reply)).", see=see)
    if not isinstance(error, want):
        explain_crash(what, error, see=see)
    return error


def test_a_cut_off_reply_raises_cut_off_error():
    """extract_fields(client, MARGARET): the reply stops at the token limit, so CutOffError"""
    module = solution()
    _, cut, _ = error_classes(module)
    raises_from_extract_fields(module, "MARGARET", cut,
                               "stopped at the token limit (finish_reason \"length\")", CUT_OFF)


def test_a_refusal_raises_refusal_error():
    """extract_fields(client, MALLORY): the model refuses, so RefusalError with its words"""
    module = solution()
    _, _, refused = error_classes(module)
    error = raises_from_extract_fields(module, "MALLORY", refused,
                                       "refused (its content is null)", REFUSALS)
    if REFUSAL not in str(error):
        fail(f"extract_fields(client, MALLORY) raised RefusalError({str(error)!r}), without the "
             "model's words. Put them in the message: f\"the model refused: "
             "{message['refusal']}\".", see=REFUSALS)


def test_good_replies_still_work():
    """extract_fields still gives back the fields for a good reply"""
    module = solution()
    extract_fields = get_function(module, "extract_fields")
    with model_server() as (llm, client):
        what = "extract_fields(client, GRACE)"
        value, error, printed = attempt(what, extract_fields, client, module.GRACE)
    if error is not None:
        explain_crash(what, error, see=TASK4)
    expect_fields(module, what, value, printed, "GRACE", see=TASK4)
