"""Run it on a real model"""

from _checks import TASK5

from course.testing import expect_live_run, fail

SLUG = "llm-context"
RUN_IT = f"uv run course live {SLUG}"


def test_live_run_is_committed():
    """live_run.json is committed: the demo ran on a real model"""
    expect_live_run(SLUG, min_calls=6, see=TASK5)


def test_live_run_was_a_conversation():
    """the real model got the conversation so far, not just one message at a time"""
    record = expect_live_run(SLUG, min_calls=6, see=TASK5)
    counts = [call.get("message_count") or 0 for call in record["calls"]
              if call.get("status") == 200]
    if max(counts, default=0) < 4:
        fail(f"In your live run, no request held more than {max(counts, default=0)} messages, so "
             "the model never saw an earlier turn. send() should send the session's history, then "
             f"the new message. Run `{RUN_IT}` again after fixing it, and commit the new "
             "live_run.json.", see=TASK5)
