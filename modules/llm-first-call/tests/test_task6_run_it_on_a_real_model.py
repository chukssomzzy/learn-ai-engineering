"""Run it on a real model"""

from _checks import SLUG, TASK6

from course.testing import expect_live_run, fail


def test_the_helper_ran_on_a_real_model():
    """`uv run course live` ran your helper on a real model, and live_run.json is committed"""
    record = expect_live_run(SLUG, min_calls=2, see=TASK6)
    chats = [c for c in record["calls"]
             if str(c.get("path", "")).endswith("/chat/completions") and c.get("status") == 200]
    if len(chats) < 2:
        fail(f"live_run.json holds {len(chats)} answered call(s) to /chat/completions, but the "
             "helper makes two: the error, then the follow-up question. Run `uv run course live "
             f"{SLUG}` again once Tasks 1-4 pass, and commit the new live_run.json.", see=TASK6)
