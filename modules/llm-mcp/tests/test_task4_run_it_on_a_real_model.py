"""Run it on a real model"""

from _checks import ENV, TASK4

from course.testing import expect_env_not_tracked, expect_live_run, expect_no_keys_committed, fail

SLUG = "llm-mcp"
TOOLS = ("search_lessons", "read_lesson")
RUN_IT = f"uv run course live {SLUG}"


FIRST = 2  # run_agent's first request for a task: the system message and the task


def sent_a_result(call):
    """True if this request carried a tool's result back to the model. run_agent starts a task
    with 2 messages, and only adds more after a reply that asked for a tool: that reply, then
    each tool's result. So 4 or more messages means the model asked, and your client answered,
    whatever the reply's text or finish_reason said (a chatty model may write a long text
    before its tool call, and some providers say "stop" even then)."""
    return (call.get("message_count") or 0) >= FIRST + 2


def looks_like_a_tool_call(call):
    """A reply whose preview shows a tool call: name(arguments), or finish_reason "tool_calls".
    Only used to choose the message when no result went back."""
    preview = call.get("reply_preview") or ""
    return call.get("finish_reason") == "tool_calls" or any(f"{name}(" in preview for name in TOOLS)


def test_env_stays_out_of_git():
    """no .env file, and no API key, is tracked by Git"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(see=ENV, paths=[f"work/{SLUG}"])


def test_live_run_is_committed():
    """live_run.json is committed: your agent ran on a real model"""
    expect_live_run(SLUG, min_calls=2, see=TASK4)


def test_live_run_used_the_mcp_tools():
    """the real model asked for a tool, and got its result back through your MCP client"""
    record = expect_live_run(SLUG, min_calls=2, see=TASK4)
    ok = [call for call in record["calls"] if call.get("status") == 200]
    other = [call.get("path") for call in ok if not str(call.get("path")).endswith("/chat/completions")]
    if other:
        fail(f"Your live run called {other[0]}, but live.py only talks to the model at "
             f"/chat/completions. Keep live.py as the starter has it, run `{RUN_IT}` again, and "
             "commit the new live_run.json.", see=TASK4)
    chats = [call for call in record["calls"] if str(call.get("path")).endswith("/chat/completions")]
    if any(sent_a_result(call) for call in ok):
        return
    sent = [call for call in chats if sent_a_result(call)]
    if sent:
        why = (f" The provider answered {sent[0].get('status')}: "
               f"{(sent[0].get('reply_preview') or '')[:120]!r}.")
        fail("In your live run, the model asked for a tool, but the tool's result never got back "
             f"to it: the request that carried it wasn't answered.{why} Read what `{RUN_IT}` "
             "printed, fix that, run it again, and commit the new live_run.json.", see=TASK4)
    if any(looks_like_a_tool_call(call) for call in ok):
        fail("In your live run, the model asked for a tool, but the tool's result never got back "
             "to it: no request after that one carried a tool result. Did the run stop with an "
             f"error there? Read what `{RUN_IT}` printed, fix that, run it again, and commit the "
             "new live_run.json.", see=TASK4)
    answers = "; ".join(repr((call.get("reply_preview") or "")[:80]) for call in ok[:3])
    fail(f"In your live run, the model never asked for a tool: no request carried a tool's result "
         f"back to it (that takes {FIRST + 2} messages or more, and every request had fewer), and "
         f"it answered with text ({answers}). Both tasks need search_lessons. Does answer_all pass "
         "the tools from list_openai_tools(session) to run_agent? If it does, the model chose "
         "not to: some small models never use tools. Pick one that supports tools (see Real "
         f"models), run `{RUN_IT}` again, and commit the new live_run.json.", see=TASK4)
