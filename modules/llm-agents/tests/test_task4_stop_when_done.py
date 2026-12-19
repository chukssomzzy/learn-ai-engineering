"""Stop when done"""

from _checks import (REPEATS, STOPPING, TASK4, agent, expect_requests_answered, expect_state, fake,
                     loop_requests, recorded_answer, run, short, task)

from course.testing import expect, fail


def test_final_answer_tool():
    """FINAL_ANSWER_TOOL describes final_answer, with one string argument, "answer\""""
    a = agent()
    tool = getattr(a, "FINAL_ANSWER_TOOL", None)
    if tool is None:
        fail("FINAL_ANSWER_TOOL is still None. Task 4 asks you to replace None with the tool's "
             "definition, in the same shape as TOOLS' two.", see=STOPPING)
    expect(isinstance(tool, dict) and tool.get("type") == "function"
           and isinstance(tool.get("function"), dict),
           "FINAL_ANSWER_TOOL should look like the tools in TOOLS: {\"type\": \"function\", "
           "\"function\": {\"name\": ..., \"description\": ..., \"parameters\": ...}}.", see=STOPPING)
    fn = tool["function"]
    expect(fn.get("name") == "final_answer",
           f"FINAL_ANSWER_TOOL's name is {fn.get('name')!r}: it should be \"final_answer\".",
           see=STOPPING)
    expect(isinstance(fn.get("description"), str) and len(fn["description"]) > 10,
           "Give final_answer a description: the model reads it to know when to call the tool.",
           see=STOPPING)
    params = fn.get("parameters") or {}
    props = params.get("properties") or {}
    expect(params.get("type") == "object" and props.get("answer", {}).get("type") == "string"
           and params.get("required") == ["answer"],
           "final_answer's \"parameters\" should be an object with one string property, "
           "\"answer\", listed in \"required\": [\"answer\"].", see=STOPPING)


def test_is_repeat():
    """is_repeat() spots a tool call the state already has"""
    a = agent()
    state = run(a, "new_state", "T", ["Search."], task="Task 3", see=TASK4)
    run(a, "record_step", state, "search_lessons", {"query": "git stash", "k": 3}, [], task="Task 3",
        see=TASK4)
    checks = [
        (("search_lessons", {"query": "git stash", "k": 3}), True, "the same tool and arguments"),
        (("search_lessons", {"k": 3, "query": "git stash"}), True,
         "the same arguments in another order (compare the dictionaries, not their text)"),
        (("search_lessons", {"query": "git stash pop"}), False, "other arguments"),
        (("read_lesson", {"query": "git stash", "k": 3}), False, "another tool"),
    ]
    for (name, arguments), want, what in checks:
        got = run(a, "is_repeat", state, name, arguments, task="Task 4", see=TASK4)
        expect(got is want,
               f"is_repeat(state, {name!r}, {arguments}) gave {got!r} for {what}, but it should be "
               f"{want}. Look through state[\"steps\"] for a step whose \"tool\" is name AND whose "
               "\"arguments\" equal arguments.", see=REPEATS)
    run(a, "record_step", state, "read_lesson", {"lesson": "git-undo"}, "# Undo anything...",
        task="Task 3", see=TASK4)
    got = run(a, "is_repeat", state, "search_lessons", {"query": "git stash", "k": 3}, task="Task 4",
              see=TASK4)
    expect(got is True,
           f"is_repeat() gave {got!r} for a call that matches the FIRST step, after another call "
           "came in between. A repeat is the same call as any earlier step, not just the last "
           "one: look through every step in state[\"steps\"].", see=REPEATS)
    got = run(a, "is_repeat", state, "read_lesson", {"lesson": "git-undo"}, task="Task 4", see=TASK4)
    expect(got is True,
           f"is_repeat() gave {got!r} for a call that matches the last step, but it should be True.",
           see=REPEATS)
    empty = run(a, "new_state", "T", ["Search."], task="Task 3", see=TASK4)
    expect(run(a, "is_repeat", empty, "search_lessons", {"query": "x"}, task="Task 4", see=TASK4) is False,
           "is_repeat() on a state with no steps should be False.", see=REPEATS)


def test_final_answer_ends_the_run():
    """run_agent() sends final_answer with the tools, and stops when the model calls it (t01)"""
    a = agent()
    with fake() as llm:
        state = run(a, "run_agent", task("t01")["task"], task="Task 4", see=TASK4)
        expect_requests_answered(llm, STOPPING)
        loop = loop_requests(llm)
    names = [t["function"]["name"] for t in loop[0]["body"]["tools"]]
    expect(names == ["search_lessons", "read_lesson", "final_answer"],
           f"run_agent() sent the tools {names}. Send TOOLS + [FINAL_ANSWER_TOOL].", see=STOPPING)
    expect_state(state, "for t01", TASK4)
    expect(state["answer"] == recorded_answer("t01", 1),
           f"The model called final_answer, but the state's answer is {short(state['answer'])}. "
           "Take it from the call's arguments: arguments_of(call)[\"answer\"].", see=STOPPING)
    expect(state["status"] == "done",
           f"After final_answer, \"status\" should be \"done\", but it's {state['status']!r}.",
           see=STOPPING)
    expect(len(loop) == 2 and state["model_calls"] == 3,
           f"run_agent() went on after final_answer ({len(loop)} tool-loop calls). Stop as soon as "
           "the model calls final_answer: return the state.", see=STOPPING)
    tools_run = [step["tool"] for step in state["steps"]]
    expect(tools_run == ["search_lessons"],
           f"The state's steps are {tools_run}. final_answer isn't a tool to run: it ends the "
           "run, so it isn't a step.", see=STOPPING)


def test_text_answer_ends_the_run_too():
    """run_agent() also stops when the model answers with text and no tool call"""
    a = agent()
    script = {"rules": [{"when": {"has_response_format": True},
                         "reply": {"json": {"steps": ["Answer."]}}}],
              "default": {"text": "Use git stash."}}
    with fake(script):
        state = run(a, "run_agent", "How do I stash?", task="Task 4", see=TASK4)
    expect_state(state, "when the model answered with text", TASK4)
    expect(state["answer"] == "Use git stash." and state["status"] == "done",
           f"When the model answers with text and calls no tool, that's the answer too: \"answer\" "
           f"should be 'Use git stash.' and \"status\" \"done\", but they're {short(state['answer'])} "
           f"and {state['status']!r}.", see=STOPPING)
    expect(state["model_calls"] == 2,
           f"The state says {state['model_calls']} model calls, but there were 2: the plan and the "
           "text answer. Add 1 to \"model_calls\" right after every chat() in the loop, before you "
           "look at the message, so the call that answers counts too.", see=STOPPING)


def test_gives_up_at_the_step_limit_and_spots_repeats():
    """run_agent() gives up at the step limit, and never runs a repeated call again (t11, run 3)"""
    a = agent()
    searches = []
    real = a.FUNCTIONS["search_lessons"]

    def counting(*args, **kwargs):
        searches.append(kwargs or args)
        return real(*args, **kwargs)

    a.FUNCTIONS["search_lessons"] = counting
    try:
        with fake() as llm:
            states = []
            for _ in range(3):
                before = len(searches)
                states.append(run(a, "run_agent", task("t11")["task"], task="Task 4", see=TASK4))
            third_run = searches[before:]
            expect_requests_answered(llm, STOPPING)
            third = [r for r in loop_requests(llm) if r["run"] == 3]
    finally:
        a.FUNCTIONS["search_lessons"] = real
    state = states[2]
    expect_state(state, "for t11's third run", TASK4)
    expect(len(third) == a.MAX_STEPS,
           f"In t11's third run the model never answers. run_agent() made {len(third)} tool-loop "
           f"calls: it should stop after max_steps ({a.MAX_STEPS}).", see=STOPPING)
    expect(state["status"] == "gave_up" and state["answer"] is None,
           f"When the steps run out, the result should say so clearly: \"status\" \"gave_up\" and "
           f"\"answer\" None. Yours: {state['status']!r} and {short(state['answer'])}. Set the "
           "status after the loop: the loop only ends there when no answer came.", see=STOPPING)
    expect(states[0]["status"] == "done" and states[1]["status"] == "done",
           "t11's first two runs answer, so their status should be \"done\".", see=STOPPING)
    repeated = len(third_run)
    if repeated > 1:
        fail(f"In t11's third run the model asks for the same search {a.MAX_STEPS} times, and "
             f"run_agent() ran it {repeated} times. Before running a call, check "
             "is_repeat(state, name, arguments): if it's a repeat, don't run it, and send back "
             "{\"error\": REPEATED} as its result.", see=REPEATS)
    last = third[-1]["body"]["messages"][-1]
    expect(last["role"] == "tool" and a.REPEATED in last["content"],
           "The answer to a repeated call should be a tool message holding {\"error\": REPEATED}, "
           "so the model learns it's going round in circles.", see=REPEATS)
    expect(len(state["steps"]) == a.MAX_STEPS,
           f"The state has {len(state['steps'])} steps for 6 tool calls. A repeated call is still a "
           "step: record_step() it, with its error result.", see=REPEATS)


def test_spots_a_repeat_that_isnt_the_last_call():
    """run_agent() never runs a call it made before, even with another call in between (A, B, A)"""
    a = agent()
    first = {"name": "search_lessons", "arguments": {"query": "git stash"}}
    other = {"name": "search_lessons", "arguments": {"query": "git stash pop"}}
    script = {"rules": [
        {"when": {"has_response_format": True}, "reply": {"json": {"steps": ["Search.", "Answer."]}}},
        {"when": {"has_tools": True, "message_count": 3}, "reply": {"tool_calls": [first]}},
        {"when": {"has_tools": True, "message_count": 5}, "reply": {"tool_calls": [other]}},
        {"when": {"has_tools": True, "message_count": 7}, "reply": {"tool_calls": [first]}},
        {"when": {"has_tools": True, "message_count": 9},
         "reply": {"tool_calls": [{"name": "final_answer", "arguments": {"answer": "Use git stash."}}]}},
    ], "default": {"text": "Use git stash."}}
    searches = []
    real = a.FUNCTIONS["search_lessons"]

    def counting(*args, **kwargs):
        searches.append(kwargs or args)
        return real(*args, **kwargs)

    a.FUNCTIONS["search_lessons"] = counting
    try:
        with fake(script):
            state = run(a, "run_agent", "How do I stash?", task="Task 4", see=TASK4)
    finally:
        a.FUNCTIONS["search_lessons"] = real
    expect_state(state, "for a run that searches A, then B, then A again", TASK4)
    if len(searches) > 2:
        fail("The model searched for \"git stash\", then \"git stash pop\", then \"git stash\" "
             f"again, and run_agent() ran {len(searches)} searches. The third repeats the first, "
             "even with another call in between. Before running a call, run_agent() should check "
             "is_repeat(state, name, arguments), and is_repeat() should look through every step, "
             "not just the last one.", see=REPEATS)
    expect(len(state["steps"]) == 3 and state["steps"][2]["result"] == {"error": a.REPEATED},
           f"The state's steps are {short([s['tool'] for s in state['steps']])}. The third call "
           "repeats the first: record it as a step, with {\"error\": REPEATED} as its result.",
           see=REPEATS)
    expect(state["status"] == "done" and state["answer"] == "Use git stash.",
           f"After final_answer, \"status\" should be \"done\" and \"answer\" 'Use git stash.', but "
           f"they're {state['status']!r} and {short(state['answer'])}.", see=STOPPING)
