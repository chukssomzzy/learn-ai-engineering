"""Keep state"""

import contextlib
import io

from _checks import (STATE, STATE_KEYS, TASK3, agent, expect_requests_answered, expect_state, fake,
                     recorded_plan, ref_lessons, run, short, task)

from course.testing import expect, fail

CHUNKS = [{"id": "git-undo#8", "lesson": "git-undo", "title": "T", "score": 0.8, "text": "..."},
          {"id": "git-commits#3", "lesson": "git-commits", "title": "T", "score": 0.7, "text": "..."},
          {"id": "git-undo#9", "lesson": "git-undo", "title": "T", "score": 0.7, "text": "..."}]


def test_new_state():
    """new_state() makes the state at the start of a task"""
    a = agent()
    got = run(a, "new_state", "How do I stash?", ["Search.", "Answer."], task="Task 3", see=TASK3)
    want = {"task": "How do I stash?", "plan": ["Search.", "Answer."], "steps": [], "notes": [],
            "tools_used": [], "lessons": [], "answer": None, "status": "running", "model_calls": 1}
    if not isinstance(got, dict):
        fail(f"new_state() should give back a dictionary, but gave back {short(got)}.", see=STATE)
    missing = [key for key in STATE_KEYS if key not in got]
    expect(not missing,
           f"new_state()'s dictionary has no {', '.join(repr(k) for k in missing)}. It needs "
           f"exactly these keys: {', '.join(STATE_KEYS)}.", see=STATE)
    if got.get("model_calls") == 0:
        fail("new_state() starts \"model_calls\" at 0, but the plan was already one model call: "
             "start at 1.", see=STATE)
    expect(got == want,
           f"new_state(\"How do I stash?\", [\"Search.\", \"Answer.\"]) gave {short(got)}. It should "
           f"be {want}: the task and plan, empty lists, no answer yet, status \"running\", and 1 "
           "model call (the plan).", see=STATE)
    other = run(a, "new_state", "Another task", ["Search."], task="Task 3", see=TASK3)
    expect(other["steps"] == [] and other["steps"] is not got["steps"],
           "Two states share one \"steps\" list. Make new empty lists inside new_state() each time, "
           "never a list kept outside it.", see=STATE)


def test_record_step():
    """record_step() adds the step, the tool, and the lessons a search found"""
    a = agent()
    state = run(a, "new_state", "T", ["Search."], task="Task 3", see=TASK3)
    run(a, "record_step", state, "search_lessons", {"query": "undo"}, CHUNKS, task="Task 3", see=TASK3)
    expect(state["steps"] == [{"tool": "search_lessons", "arguments": {"query": "undo"},
                               "result": CHUNKS}],
           f"After record_step(state, \"search_lessons\", {{\"query\": \"undo\"}}, chunks), "
           f"state[\"steps\"] is {short(state['steps'])}. Append one dictionary: "
           "{\"tool\": name, \"arguments\": arguments, \"result\": result}.", see=STATE)
    expect(state["tools_used"] == ["search_lessons"],
           f"state[\"tools_used\"] is {state['tools_used']}, but it should be [\"search_lessons\"]: "
           "add the tool's name if it isn't there yet.", see=STATE)
    if state["lessons"] == ["git-undo", "git-commits", "git-undo"]:
        fail("state[\"lessons\"] lists git-undo twice. Add a lesson only if it isn't there yet: "
             "`if chunk[\"lesson\"] not in state[\"lessons\"]:`.", see=STATE)
    expect(state["lessons"] == ["git-undo", "git-commits"],
           f"state[\"lessons\"] is {state['lessons']}, but the search found chunks of git-undo and "
           "git-commits: [\"git-undo\", \"git-commits\"], in the order they came, each once.",
           see=STATE)
    run(a, "record_step", state, "search_lessons", {"query": "again"}, CHUNKS[:1], task="Task 3", see=TASK3)
    expect(state["tools_used"] == ["search_lessons"] and len(state["steps"]) == 2,
           f"After a second search, state[\"tools_used\"] is {state['tools_used']}: each tool once.",
           see=STATE)
    run(a, "record_step", state, "read_lesson", {"lesson": "python-dicts"}, "# Dictionaries...",
        task="Task 3", see=TASK3)
    if "python-dicts" in state["lessons"]:
        fail("record_step() added python-dicts to state[\"lessons\"] after read_lesson. "
             "\"lessons\" holds only the lessons that SEARCHES found: add lessons only when the "
             "tool is search_lessons and its result is a list.", see=STATE)
    expect(state["tools_used"] == ["search_lessons", "read_lesson"] and len(state["steps"]) == 3,
           f"After read_lesson, state[\"tools_used\"] is {state['tools_used']}, and there are "
           f"{len(state['steps'])} steps. Every tool call is a step.", see=STATE)
    try:
        a.record_step(state, "search_lessons", {"query": 1}, {"error": "bad arguments"})
    except Exception as err:  # noqa: BLE001 - explained to the learner
        fail(f"record_step() crashed with {type(err).__name__}: {err} for a search whose result "
             "was {\"error\": ...}. Look for lessons only when the result is a list: "
             "isinstance(result, list).", see=STATE)
    expect(len(state["steps"]) == 4 and state["lessons"] == ["git-undo", "git-commits"],
           "A failed search is still a step, but it found no lessons.", see=STATE)


def test_run_agent_keeps_state():
    """run_agent() gives back the state: steps, notes, tools, lessons and model calls (t10, t09)"""
    a = agent()
    with fake() as llm:
        state = run(a, "run_agent", task("t10")["task"], task="Task 3", see=TASK3)
        expect_requests_answered(llm, STATE)
    expect_state(state, "for t10", TASK3)
    expect(state["plan"] == recorded_plan("t10", 1),
           f"The state's \"plan\" is {short(state['plan'])}: it should be the plan make_plan gave.",
           see=STATE)
    expect(len(state["steps"]) == 2 and [s["tool"] for s in state["steps"]] == ["search_lessons"] * 2,
           f"For t10 the model makes two searches in one turn, so the state should have 2 steps, "
           f"but it has {len(state['steps'])}. Call record_step() for every tool call.", see=STATE)
    expect(state["lessons"] == ref_lessons(state["steps"]),
           f"The state's \"lessons\" is {state['lessons']}, but the searches found "
           f"{ref_lessons(state['steps'])}.", see=STATE)
    if state["model_calls"] == 2:
        fail("The state says 2 model calls for t10, but there were 3: the plan, the searches and "
             "the answer. new_state() starts at 1 for the plan; add 1 for every chat() in the loop.",
             see=STATE)
    expect(state["model_calls"] == 3,
           f"The state says {state['model_calls']} model calls for t10, but there were 3: the plan, "
           "the turn with the two searches, and the answer. Add 1 each time round the loop.",
           see=STATE)
    expect(state["notes"] == ["Two things to find: the error for a missing key, and how to catch it."],
           f"The state's \"notes\" is {short(state['notes'])}. When a message with tool_calls also "
           "has text (message[\"content\"]), that's the model thinking out loud: append it to "
           "state[\"notes\"]. The final answer isn't a note.", see=STATE)
    expect(state["status"] == "done" and state["answer"],
           f"After the model answers, \"status\" should be \"done\" and \"answer\" its answer, but "
           f"they're {state['status']!r} and {short(state['answer'])}.", see=STATE)
    with fake():
        state = run(a, "run_agent", task("t09")["task"], task="Task 3", see=TASK3)
    expect([s["tool"] for s in state["steps"]] == ["search_lessons", "read_lesson"],
           f"For t09 the model searches, then reads a lesson, but the state's steps are "
           f"{[s['tool'] for s in state['steps']]}.", see=STATE)
    expect(state["steps"][1]["result"] == a.read_lesson("git-conflicts"),
           "The read_lesson step's \"result\" should be the lesson's text, what the tool gave "
           "back: record the result itself, not the tool message.", see=STATE)
    expect(state["steps"][0]["arguments"] == {"query": "merge conflicts lesson project tasks"},
           f"The search step's \"arguments\" is {short(state['steps'][0]['arguments'])}: record the "
           "arguments as a dictionary, arguments_of(call).", see=STATE)
    shown = io.StringIO()
    try:
        with contextlib.redirect_stdout(shown):
            a.show_trace(state)
    except Exception as err:  # noqa: BLE001 - explained to the learner
        fail(f"show_trace(state) crashed with {type(err).__name__}: {err}. Keep show_trace as the "
             "starter has it, and give back the state from run_agent.", see=STATE)
    expect("Step 2: read_lesson" in shown.getvalue(),
           "show_trace(state) didn't print the read_lesson step.", see=STATE)
