"""Run it on a real model"""

from _checks import ENV, TASK6

from course.testing import expect, expect_env_not_tracked, expect_live_run, expect_no_keys_committed

MIN_CALLS = 4  # two tasks: each a plan and at least one tool-loop call


def chats(record):
    return [c for c in record["calls"] if c.get("status") == 200
            and str(c.get("path", "")).endswith("/chat/completions")]


def test_no_key_is_committed():
    """no .env file and no key is committed"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(paths=["work/llm-agents"], see=ENV)


def test_live_run_is_committed():
    """live_run.json is committed, from a run on a real model"""
    expect_live_run("llm-agents", min_calls=MIN_CALLS, see=TASK6)


def test_live_run_planned_and_used_tools():
    """the live run planned each task, then searched the lessons with a tool"""
    record = expect_live_run("llm-agents", min_calls=MIN_CALLS, see=TASK6)
    ok = chats(record)
    plans = [c for c in ok if c.get("message_count") == 2]
    loop = [c for c in ok if (c.get("message_count") or 0) >= 3]
    expect(len(plans) >= 2,
           f"Your live run has {len(plans)} plan call(s) (a system prompt and the task: 2 "
           "messages), but it runs two tasks, and each starts with a plan. Finish Tasks 1 to 4, "
           "then run `uv run course live llm-agents` again and commit the new live_run.json.",
           see=TASK6)
    expect(len(loop) >= 2,
           f"Your live run has {len(loop)} tool-loop call(s) (3 messages or more). Each task should "
           "go on from its plan into the loop: run `uv run course live llm-agents` again (finish "
           "Task 4 first) and commit the new live_run.json.", see=TASK6)
    previews = [str(c.get("reply_preview") or "") for c in loop]
    # A preview is the first 300 characters (a long thought can push the call off the end), so a
    # request with 5 messages or more counts too: it carries a tool call and its result.
    answered = [c for c in loop if (c.get("message_count") or 0) >= 5]
    expect(any("search_lessons(" in p for p in previews) or answered,
           "In your live run the model never called search_lessons: none of its replies is a "
           "tool call like search_lessons({...}). Some small models ignore tools. Read Real models, "
           "try another model, run `uv run course live llm-agents` again, and commit the new "
           "live_run.json.", see=TASK6)
