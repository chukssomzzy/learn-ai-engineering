"""Act with tools"""

import json

from _checks import (FAILURES, LOOP, TASK2, TOOLS, agent, expect_requests_answered, fake,
                     loop_requests, recorded_answer, recorded_plan, run, short, task)

from course.testing import expect, fail

PLAN = ["Search the lessons.", "Answer."]


def test_first_messages():
    """first_messages() starts the loop with the system prompt, the task, then the plan"""
    a = agent()
    got = run(a, "first_messages", "How do I stash?", PLAN, task="Task 2", see=TASK2)
    want = [{"role": "system", "content": a.AGENT_SYSTEM},
            {"role": "user", "content": "How do I stash?"},
            {"role": "user", "content": "Your plan:\n1. Search the lessons.\n2. Answer."}]
    if not isinstance(got, list):
        fail(f"first_messages() should give back a list of three messages, but gave back "
             f"{short(got)}.", see=LOOP)
    if len(got) == 2 and got[0].get("role") == "system" and "Search the lessons." in got[0].get("content", ""):
        fail("first_messages() put the plan in the system prompt. Keep AGENT_SYSTEM as it is, and "
             "send the plan as a user message of its own, after the task: the fake model (and the "
             "eval's run counting) find a task by its first user message.", see=LOOP)
    if len(got) == 2:
        fail("first_messages() gave back two messages. It's three: the system prompt "
             "(AGENT_SYSTEM), the task (a user message, word for word), then the plan (another "
             "user message, \"Your plan:\\n\" + numbered(plan)). Keep the task in a message of its "
             "own.", see=LOOP)
    expect(got[:2] == want[:2],
           f"first_messages() starts with {short(got[:2])}. Start with "
           "{\"role\": \"system\", \"content\": AGENT_SYSTEM}, then {\"role\": \"user\", "
           "\"content\": task}.", see=LOOP)
    expect(got == want,
           f"first_messages()'s third message is {short(got[2:])}, but it should be "
           "{\"role\": \"user\", \"content\": f\"Your plan:\\n{numbered(plan)}\"}.", see=LOOP)


def test_run_tool_runs_the_tools():
    """run_tool() runs search_lessons and read_lesson with their arguments"""
    a = agent()
    got = run(a, "run_tool", "search_lessons", {"query": "How do I undo my last commit?", "k": 2},
              task="Task 2", see=TASK2)
    want = a.search_lessons("How do I undo my last commit?", 2)
    if isinstance(got, str):
        fail("run_tool() gave back a text for search_lessons. Give back what the tool gave back, "
             "the list itself: tool_message() turns it into text for the model.", see=LOOP)
    expect(got == want,
           f"run_tool(\"search_lessons\", {{\"query\": ..., \"k\": 2}}) gave back {short(got)}, but "
           "search_lessons gives the 2 closest chunks. Call the function with the arguments as "
           "keyword arguments: FUNCTIONS[name](**arguments).", see=LOOP)
    text = run(a, "run_tool", "read_lesson", {"lesson": "git-undo"}, task="Task 2", see=TASK2)
    expect(text == a.read_lesson("git-undo"),
           f"run_tool(\"read_lesson\", {{\"lesson\": \"git-undo\"}}) gave back {short(text)}, but "
           "it should give back the lesson's whole text, what read_lesson(\"git-undo\") gives.",
           see=TOOLS)


def test_run_tool_sends_failures_back():
    """run_tool() gives back {"error": ...} for a tool that doesn't exist or bad arguments"""
    a = agent()
    cases = {
        "a tool that doesn't exist, web_search": ("web_search", {"query": "git"}),
        "arguments that weren't a JSON object (None from arguments_of)": ("search_lessons", None),
        "a wrong argument name, {\"q\": ...}": ("search_lessons", {"q": "git stash"}),
        "a k that isn't a number, {\"k\": \"three\"}": ("search_lessons", {"query": "git", "k": "three"}),
        "a k of null, {\"k\": None}": ("search_lessons", {"query": "git", "k": None}),
        "a k that's out of range, {\"k\": 1000}": ("search_lessons", {"query": "git", "k": 1000}),
    }
    for what, (name, arguments) in cases.items():
        try:
            got = a.run_tool(name, arguments)
        except NotImplementedError:
            fail("run_tool() isn't written yet. Task 2 asks you to write it.", see=TASK2)
        except Exception as err:  # noqa: BLE001 - explained to the learner
            fail(f"run_tool() crashed with {type(err).__name__}: {err}, for {what}. A failed tool "
                 "call goes back to the model as a result, so it can fix its request: check the "
                 "name is in FUNCTIONS, check arguments isn't None, and catch "
                 "`except (TypeError, ValueError) as err:` around the call, giving back "
                 "{\"error\": ...}.", see=FAILURES)
        if isinstance(got, list) and "k" in (arguments or {}):
            fail(f"run_tool() gave back a list of chunks for {what}. The given search_lessons "
                 "raises ValueError for a k that isn't a whole number from 1 to 10: copy "
                 "search_lessons from modules/llm-agents/starter/agent.py over yours.", see=TOOLS)
        expect(isinstance(got, dict) and isinstance(got.get("error"), str) and got["error"],
               f"run_tool() gave back {short(got)} for {what}, but it should be a dictionary like "
               "{\"error\": \"...\"} that says what went wrong.", see=FAILURES)
    missing = run(a, "run_tool", "read_lesson", {"lesson": "gti-undo"}, task="Task 2", see=TASK2)
    expect(isinstance(missing, str) and missing.startswith("No lesson called"),
           f"run_tool(\"read_lesson\", {{\"lesson\": \"gti-undo\"}}) gave back {short(missing)}. "
           "read_lesson gives back a message naming the real lessons for a slug it doesn't know: "
           "give back what the tool gave back.", see=TOOLS)


def test_run_agent_loops_until_it_answers():
    """run_agent() plans, then calls tools until the model answers (t01)"""
    a = agent()
    case = task("t01")
    with fake() as llm:
        got = run(a, "run_agent", case["task"], task="Task 2", see=TASK2)
        expect_requests_answered(llm, LOOP)
        sent = list(llm.model_requests)
        loop = loop_requests(llm)
    if len(sent) == 2 and not sent[1]["body"].get("tools"):
        fail("run_agent() made two plan calls. Call make_plan(task) once, then loop with "
             "chat(messages, TOOLS).", see=LOOP)
    expect(not sent[0]["body"].get("tools"),
           "run_agent()'s first request should be the plan: call make_plan(task) first.", see=LOOP)
    expect(len(loop) == 2,
           f"run_agent() made {len(loop)} tool-loop request(s) for t01, where the model searches "
           "once and then answers: 2. Each time round: chat(messages, TOOLS); if the message has "
           "no tool_calls, that's the answer.", see=LOOP)
    first = loop[0]["body"]
    want = a.first_messages(case["task"], recorded_plan("t01", 1))
    expect(first["messages"] == want,
           "run_agent()'s first tool-loop request didn't start from "
           "first_messages(task, plan), with the plan make_plan gave.", see=LOOP)
    names = [t["function"]["name"] for t in first["tools"]]
    expect(names[:2] == ["search_lessons", "read_lesson"],
           f"run_agent() sent the tools {names}. Send TOOLS (both tools).", see=LOOP)
    second = loop[1]["body"]["messages"]
    expect(len(second) == 5 and second[3]["role"] == "assistant" and second[4]["role"] == "tool",
           "run_agent()'s second request should be the first one's messages, then the model's "
           "message (with its tool_calls), then one tool message: append the model's message as "
           "it came, then tool_message(call, result).", see=LOOP)
    call = second[3]["tool_calls"][0]
    result = a.search_lessons(**json.loads(call["function"]["arguments"]))
    expect(second[4]["content"] == json.dumps(result),
           "The tool message after the search should hold the search's result as JSON: "
           "tool_message(call, run_tool(name, arguments_of(call))).", see=LOOP)
    expect(isinstance(got, dict) and got.get("answer") == recorded_answer("t01", 1),
           f"run_agent() gave back {short(got)}. It should give back a dictionary whose "
           "\"answer\" is the model's answer: the text of the message without tool_calls (or, from "
           "Task 4, final_answer's \"answer\").", see=LOOP)


def test_run_agent_answers_every_call_in_a_turn():
    """run_agent() runs every tool call in a turn, in order (t10)"""
    a = agent()
    case = task("t10")
    with fake() as llm:
        got = run(a, "run_agent", case["task"], task="Task 2", see=TASK2)
        expect_requests_answered(llm, LOOP)
        last = loop_requests(llm)[-1]["body"]["messages"]
    roles = [m["role"] for m in last]
    expect(roles == ["system", "user", "user", "assistant", "tool", "tool"],
           f"For t10 the model asks for two searches in one turn. Your last request had the roles "
           f"{roles}, but it should end with the model's message and then BOTH tool messages, in "
           "the order of the calls: loop over message[\"tool_calls\"].", see=LOOP)
    ids = [c["id"] for c in last[3]["tool_calls"]]
    expect([m["tool_call_id"] for m in last[4:]] == ids,
           "The two tool messages should answer the calls in the order they came.", see=LOOP)
    expect(got.get("answer") == recorded_answer("t10", 1),
           f"run_agent() for t10 gave back {short(got)}, without the model's answer.", see=LOOP)


def test_run_agent_stops_at_max_steps():
    """run_agent() makes at most max_steps model calls in the loop (t11, run 3 loops)"""
    a = agent()
    case = task("t11")
    with fake() as llm:
        for n in range(3):
            got = run(a, "run_agent", case["task"], task="Task 2", see=TASK2)
        expect_requests_answered(llm, LOOP)
        third = [r for r in loop_requests(llm) if r["run"] == 3]
    expect(len(third) == a.MAX_STEPS,
           f"In its third run of t11 the model never answers: it keeps searching. run_agent() made "
           f"{len(third)} tool-loop call(s), but it should stop after max_steps ({a.MAX_STEPS}): "
           "`for step in range(max_steps):`.", see=LOOP)
    expect(got.get("answer") is None,
           f"When the steps run out, there's no answer: \"answer\" should be None, but it's "
           f"{short(got.get('answer'))}.", see=LOOP)
    with fake() as llm:
        for n in range(3):
            run(a, "run_agent", case["task"], max_steps=2, task="Task 2", see=TASK2)
        third = [r for r in loop_requests(llm) if r["run"] == 3]
    expect(len(third) == 2,
           f"run_agent(task, max_steps=2) made {len(third)} tool-loop calls in a run that never "
           "answers. Use the parameter max_steps, not MAX_STEPS.", see=LOOP)
