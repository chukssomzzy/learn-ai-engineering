"""Run it on a real model"""

import re

from _checks import ENV, SLUG, TASK4

from course.testing import expect_env_not_tracked, expect_live_run, expect_no_keys_committed, fail

MIN_CALLS = 4  # the supervisor, a search, the researcher's notes, the writer: at the very least
DECISION = re.compile(r'"next"\s*:\s*"(researcher|writer|done)"')


def test_env_stays_out_of_git():
    """no .env file, and no API key, is tracked by Git"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(see=ENV, paths=[f"work/{SLUG}"])


def test_live_run_is_committed():
    """live_run.json, committed, records your team's run on a real model"""
    expect_live_run(SLUG, min_calls=MIN_CALLS, see=TASK4)


def test_live_run_went_through_the_team():
    """the real model routed as the supervisor, and searched as the researcher"""
    record = expect_live_run(SLUG, min_calls=MIN_CALLS, see=TASK4)
    ok = [call for call in record["calls"] if call.get("status") == 200]
    other = [call.get("path") for call in ok
             if not str(call.get("path")).endswith("/chat/completions")]
    if other:
        fail(f"Your live run called {other[0]}, but the team only calls the model at "
             f"/chat/completions. Keep live.py as the starter has it, run `uv run course live "
             f"{SLUG}` again, and commit the new live_run.json.", see=TASK4)
    previews = [str(call.get("reply_preview") or "") for call in ok]
    if not any(DECISION.search(preview) for preview in previews):
        fail("No reply in your live run is a supervisor's decision, like "
             "{\"next\": \"researcher\", ...}. Does the supervisor node ask with chat_json(..., "
             f"ROUTE)? Fix it, run `uv run course live {SLUG}` again, and commit the new "
             "live_run.json.", see=TASK4)
    if not any(preview.startswith("search_lessons(") or "search_lessons(" in preview
               for preview in previews):
        fail("In your live run, the real model never called search_lessons: the researcher "
             "didn't search. Run it again (a real model doesn't do the same every time), and if "
             "the supervisor never sends the researcher, read its reasons in the output. Then "
             "commit the new live_run.json.", see=TASK4)
