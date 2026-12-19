"""Run it on a real model"""

from _checks import ENV, TASK4

from course.testing import expect, expect_env_not_tracked, expect_live_run, expect_no_keys_committed

MIN_CALLS = 2  # the screenshot's description, then the answer


def chats(record):
    return [c for c in record["calls"] if c.get("status") == 200
            and str(c.get("path", "")).endswith("/chat/completions")]


def test_no_key_is_committed():
    """no .env file and no key is committed"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(paths=["work/llm-multimodal"], see=ENV)


def test_live_run_is_committed():
    """live_run.json is committed, from a run on a real model"""
    expect_live_run("llm-multimodal", min_calls=MIN_CALLS, see=TASK4)


def test_live_run_described_the_screenshot_and_answered():
    """the live run described the screenshot, then answered the question with the description"""
    record = expect_live_run("llm-multimodal", min_calls=MIN_CALLS, see=TASK4)
    ok = chats(record)
    described = [c for c in ok if c.get("message_count") == 2 and (c.get("reply_preview") or "").strip()]
    answered = [c for c in ok if c.get("message_count") == 3 and (c.get("reply_preview") or "").strip()]
    expect(described,
           "Your live run has no answered call with 2 messages (DESCRIBE_SYSTEM, then the question "
           "and the screenshot) and a reply: the screenshot was never described. If the call "
           "failed, the run printed why: a model that can't read images answers with an error "
           "(see Real models for one that can). Run `uv run course live llm-multimodal` again and "
           "commit the new live_run.json.", see=TASK4)
    expect(answered,
           "Your live run has no answered call with 3 messages (ANSWER_SYSTEM, the screenshot's "
           "description, then the question): the question wasn't answered with the description. "
           "Finish Task 3, run `uv run course live llm-multimodal` again, and commit the new "
           "live_run.json.", see=TASK4)
