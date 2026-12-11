"""Run it on a real model"""

from _checks import TASK6

from course.testing import expect_live_run, fail

SLUG = "llm-tool-calling"
TOOLS = ("get_exam_date", "add_session")
RUN_IT = f"uv run course live {SLUG}"


def asked_for_a_tool(call):
    """True if this reply asked for a tool. The record's preview writes a tool call as
    name(arguments); some providers say finish_reason "stop" even then."""
    preview = call.get("reply_preview") or ""
    return call.get("finish_reason") == "tool_calls" or any(f"{name}(" in preview for name in TOOLS)


def test_live_run_is_committed():
    """live_run.json is committed: your planner ran on a real model"""
    expect_live_run(SLUG, min_calls=2, see=TASK6)


def test_live_run_used_the_tools():
    """the real model asked your code to run a tool, and got an answer back"""
    record = expect_live_run(SLUG, min_calls=2, see=TASK6)
    ok = [call for call in record["calls"] if call.get("status") == 200]
    if not any(asked_for_a_tool(call) for call in ok):
        answers = "; ".join(repr((call.get("reply_preview") or "")[:80]) for call in ok[:3])
        fail(f"In your live run, the model never asked for a tool: it answered with text straight "
             f"away ({answers}). The question needs get_exam_date, so the model should have asked "
             "for it. Is EXAM_DATE_TOOL in the tools ask() sends? If it is, the model chose not "
             "to: some small models never use tools. Pick one that supports tools (see the "
             f"task), run `{RUN_IT}` again, and commit the new live_run.json.", see=TASK6)
    first = record["calls"].index(next(c for c in ok if asked_for_a_tool(c)))
    after = record["calls"][first + 1:]
    if not any(call.get("status") == 200 for call in after):
        why = (f" The provider answered {after[0].get('status')}: "
               f"{(after[0].get('reply_preview') or '')[:120]!r}." if after else "")
        fail("In your live run, the model asked for a tool, but the tool's result never got back "
             f"to it: no request after that one was answered.{why} Read what `{RUN_IT}` "
             "printed, fix that, run it again, and commit the new live_run.json.", see=TASK6)
