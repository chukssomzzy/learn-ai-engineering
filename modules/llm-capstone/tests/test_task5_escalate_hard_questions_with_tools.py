"""Escalate hard questions with tools"""

from _checks import (
    ABORT, BUDGET, DEEP, DEEP_CHUNKS, ESCALATING, TASK5, UNDO, ask, chats, expect_never_both,
    function, ids, pipeline, predict_always, run, session, structured, tools, with_tools,
)

from course.testing import fail


def loop(module, bits, question, **kwargs):
    llm, client, idx, settings = bits
    calls = loop.calls = []  # the tool functions the loop really called, in order

    def recorded(name, func):
        def call(*args, **kwargs):
            calls.append(name)
            return func(*args, **kwargs)
        return call

    functions = {name: recorded(name, func)
                 for name, func in tools().make_tools(client, idx, settings).items()}
    shown = f"tool_loop(client, settings, {question!r}, functions" + "".join(
        f", {k}={v!r}" for k, v in kwargs.items()) + ")"
    got = run(shown, function(module, "tool_loop"), client, settings, question, functions, **kwargs)
    if not isinstance(got, tuple) or len(got) != 2 or not all(isinstance(x, list) for x in got):
        fail(f"{shown} should give back two lists: return found, steps.", see=TASK5)
    found, steps = got
    for step in steps:
        if not isinstance(step, dict) or not {"tool", "arguments", "result"} <= set(step):
            fail(f"Each step should be a dictionary {{\"tool\": ..., \"arguments\": ..., "
                 f"\"result\": ...}}, one per tool call, but one is {step!r:.150}.", see=TASK5)
        if not isinstance(step["result"], str):
            fail(f"A step's \"result\" should be the text the model got back (json.dumps() of a "
                 f"list), but it's {type(step['result']).__name__}.", see=TASK5)
    return found, steps


def test_chat_tools():
    """chat_tools() offers the tools, and asks for no response_format"""
    module = pipeline()
    with session() as (llm, client, idx, settings):
        messages = [{"role": "system", "content": module.TOOLS_SYSTEM},
                    {"role": "user", "content": DEEP}]
        got = run("chat_tools(client, model, messages, tools.TOOLS)",
                  function(module, "chat_tools"), client, settings["model"], messages, tools().TOOLS)
        sent = chats(llm)
    if len(sent) != 1 or sent[0].get("tools") != tools().TOOLS:
        fail("chat_tools() should send one request with tools=tool_list, the list it's given "
             "(through send()).", see=TASK5)
    if sent[0].get("response_format"):
        fail("chat_tools() sent a response_format too. The tool loop's requests offer tools "
             "only; the structured answer comes after, in its own request.", see=ESCALATING)
    if not isinstance(got, dict) or not got.get("tool_calls"):
        fail(f"chat_tools() gave back {got!r:.200}, but it should give back the reply's message, "
             "reply[\"choices\"][0][\"message\"], whose \"tool_calls\" the loop reads.", see=TASK5)


def test_tool_loop():
    """tool_loop() runs each tool call, sends every result back, and turns errors into results"""
    module = pipeline()
    with session() as bits:
        llm = bits[0]
        found, steps = loop(module, bits, DEEP)
        sent = with_tools(llm)
        first = sent[0] if sent else {}
        if (first.get("messages", [{}])[0] != {"role": "system", "content": module.TOOLS_SYSTEM}
                or first["messages"][1:] != [{"role": "user", "content": DEEP}]):
            fail("tool_loop()'s first request should hold two messages: the system prompt "
                 "TOOLS_SYSTEM, then the question as the user's message.", see=TASK5)
        if [s["tool"] for s in steps] != ["search_lessons"] or len(sent) != 2:
            fail(f"On the first run the model calls search_lessons once, then answers in words. "
                 f"tool_loop() made the steps {[s['tool'] for s in steps]} in {len(sent)} "
                 "request(s): it should run the call, send its result back, and stop when the "
                 "reply has no tool calls (2 requests).", see=TASK5)
        want = ids(tools().make_tools(bits[1], bits[2], bits[3])["search_lessons"]("git revert vs git reset"))
        if ids(found) != want:
            fail(f"tool_loop()'s found is {ids(found)}, but search_lessons found {want}. Add the "
                 "chunks each search_lessons call gives back to found.", see=TASK5)
        found, steps = loop(module, bits, DEEP)  # run 2: two tool calls in one reply (no clear():
        # it would start the runs again)
        if [s["tool"] for s in steps] != ["search_lessons", "read_lesson"]:
            fail(f"On the second run the model asks for search_lessons and read_lesson in one "
                 f"reply. tool_loop() made the steps {[s['tool'] for s in steps]}: run every call "
                 "in message[\"tool_calls\"], each with its own tool message.", see=TASK5)
        before = len(with_tools(llm))
        found, steps = loop(module, bits, DEEP)  # run 3: a made-up tool, a typo, bad JSON
        sent = with_tools(llm)[before:]
        names = [s["tool"] for s in steps]
        if len(sent) != 2 or names != ["web_search", "read_lesson", "search_lessons", "search_lessons"]:
            fail(f"On the third run the model calls a tool that doesn't exist, a lesson that "
                 f"doesn't exist and search_lessons with broken JSON, then (on its last allowed "
                 f"call) search_lessons again. tool_loop() made the steps {names} in {len(sent)} "
                 "request(s). Every call becomes a step, an error included, and the calls of the "
                 "last allowed reply still run.", see=TASK5)
        unknown, typo, broken = steps[0]["result"], steps[1]["result"], steps[2]["result"]
        if not unknown.startswith("Error") or "web_search" not in unknown:
            fail(f"For a tool that doesn't exist, the result was {unknown[:100]!r}. Send the "
                 "error back as the result, like \"Error: there's no tool called web_search.\", "
                 "so the model can try another way.", see=ESCALATING)
        if not typo.startswith("No lesson called 'gti-undo'"):
            fail(f"read_lesson(\"gti-undo\") gave {typo[:100]!r}. Send back exactly what the tool "
                 "gives: its message names the lessons there are.", see=TASK5)
        if not broken.startswith("Error"):
            fail(f"For arguments that aren't valid JSON, the result was {broken[:100]!r}. Catch "
                 "the error from json.loads() and send it back as \"Error: ...\".", see=ESCALATING)
        if steps[2]["arguments"] != '{"query": "git revert':
            fail(f"For arguments that aren't valid JSON, the step's \"arguments\" is "
                 f"{steps[2]['arguments']!r}: keep the raw text the model sent, "
                 "'{\"query\": \"git revert', so you can see what it got wrong.", see=TASK5)
        if loop.calls != ["read_lesson", "search_lessons"]:
            fail(f"On the third run your loop called the tools {loop.calls}, but only two calls "
                 "could run: read_lesson(\"gti-undo\") and the last search_lessons. A call whose "
                 "arguments aren't valid JSON, or whose tool doesn't exist, must not call any "
                 "function: its result is the error.", see=TASK5)


def test_tool_loop_stops_at_max_steps():
    """tool_loop() never makes more than max_steps model calls"""
    module = pipeline()
    with session() as bits:
        llm = bits[0]
        _, steps = loop(module, bits, BUDGET)
        if len(with_tools(llm)) != module.MAX_STEPS:
            fail(f"The model asks for a tool on every call for {BUDGET!r}. tool_loop() made "
                 f"{len(with_tools(llm))} calls, but it should stop after MAX_STEPS "
                 f"({module.MAX_STEPS}): for _ in range(max_steps).", see=ESCALATING)
        llm.clear()
        loop(module, bits, BUDGET, max_steps=1)
        if len(with_tools(llm)) != 1:
            fail(f"tool_loop(..., max_steps=1) made {len(with_tools(llm))} calls. Use the "
                 "parameter max_steps, not the constant.", see=ESCALATING)


def test_answer_escalates():
    """answer() uses the tools for a deep question or an unsure route, then answers in the schema"""
    module = pipeline()
    with session() as bits:
        llm = bits[0]
        result = ask(module, bits, DEEP, ("structured", "tools"), deep=True)
        if not with_tools(llm):
            fail("answer(..., (\"structured\", \"tools\"), deep=True) never offered the tools. "
                 "A deep question goes through tool_loop() first.", see=ESCALATING)
        last = chats(llm)[-1]
        if last.get("tools") or not last.get("response_format"):
            fail("After the tool loop, answer() should make one more request: the structured "
                 "answer, with response_format and no tools.", see=ESCALATING)
        if ids(result["chunks"])[:4] != DEEP_CHUNKS or len(result["steps"]) != 1:
            fail(f"After the tool loop, result[\"chunks\"] is {ids(result['chunks'])} and "
                 f"result[\"steps\"] has {len(result['steps'])} step(s). Keep the retrieved chunks "
                 "first, add each found chunk that isn't there yet, and keep the loop's steps.",
                 see=ESCALATING)
        expect_never_both(llm, TASK5)
        result = ask(module, bits, DEEP, ("structured", "tools"), deep=True)  # run 2
        if "git-undo#11" not in ids(result["chunks"]) or "git-undo#11" not in result["citations"]:
            fail("On the second run, search_lessons finds git-undo#11, which retrieve() didn't, "
                 f"and the answer cites it. answer() gave chunks {ids(result['chunks'])} and "
                 f"citations {result['citations']}: add the found chunks to the ones the answer "
                 "is written from, so scope() keeps that citation.", see=ESCALATING)
        llm.clear()
        ask(module, bits, UNDO, ("structured", "route", "tools"), predict_always("git-undo", 0.9))
        ask(module, bits, DEEP, ("structured",), deep=True)
        if with_tools(llm):
            fail("answer() offered the tools for a question the router is sure of (0.9), or "
                 "with deep=True but no \"tools\" feature. Escalate only when \"tools\" is on "
                 "and the question is deep or the route's confidence is under ROUTE_CONFIDENCE.",
                 see=ESCALATING)
        ask(module, bits, ABORT, ("structured", "route", "tools"), predict_always("git-conflicts", 0.3))
        if not with_tools(llm) or not structured(llm):
            fail(f"The router is unsure about {ABORT!r} (0.3, under ROUTE_CONFIDENCE "
                 f"{module.ROUTE_CONFIDENCE}), and \"tools\" is on: answer() should escalate to "
                 "the tool loop, then answer.", see=ESCALATING)
