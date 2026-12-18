"""Given code for optional Task 5: the research agent built by hand, with no framework, as in
*Agents from scratch*. You don't change this file.

It plans first (one call with structured output), then loops: call the model with the tools,
run the tools it asks for, repeat. It keeps its state in a dictionary, and stops when the model
answers, when it makes the same tool call twice, or after MAX_STEPS calls in the loop.

    >>> client, model = connect()
    >>> result = run_agent(client, model, "Which pytest fixture gives a test its own temporary folder to write files in?")
    >>> result["calls"], result["stopped"]
    (3, 'answered')
"""

from shared import TOOLS, chat, chat_json, run_tool

MAX_STEPS = 6  # the most model calls in the loop (the plan call comes on top)
GAVE_UP = "I gave up: no answer within the step limit."

SYSTEM = (
    "You are a research agent for a programming course. Use the tools to find what the course's "
    "lessons say: search_lessons for chunks, read_lesson for a whole lesson. Answer the task only "
    "from what the tools give back, with the commands and names exactly as the lessons write "
    "them, in two or three sentences."
)
PLAN_SYSTEM = (
    "Write a short numbered plan, three steps at most, for answering the task with two tools: "
    "search_lessons (search the course lessons) and read_lesson (one whole lesson)."
)
PLAN = {"type": "object", "properties": {"steps": {"type": "array", "items": {"type": "string"}}},
        "required": ["steps"], "additionalProperties": False}


def make_plan(client, model, task):
    """One call: a short plan for the task, as a list of steps."""
    messages = [{"role": "system", "content": PLAN_SYSTEM}, {"role": "user", "content": task}]
    return chat_json(client, model, messages, "plan", PLAN)["steps"]


def run_agent(client, model, task, max_steps=MAX_STEPS):
    """Plan, then act with the tools until the model answers. Give back the state:
    {"task", "plan", "steps", "calls", "answer", "stopped"}."""
    state = {"task": task, "plan": [], "steps": [], "calls": 0, "answer": GAVE_UP,
             "stopped": "step limit"}
    state["plan"] = make_plan(client, model, task)
    state["calls"] += 1
    plan = "\n".join(f"{n}. {step}" for n, step in enumerate(state["plan"], 1))
    messages = [{"role": "system", "content": f"{SYSTEM}\n\nYour plan:\n{plan}"},
                {"role": "user", "content": task}]
    seen = set()  # every (tool, arguments) called so far
    for _ in range(max_steps):
        message = chat(client, model, messages, TOOLS)
        state["calls"] += 1
        calls = message.get("tool_calls") or []
        if not calls:
            state["answer"] = message.get("content") or ""
            state["stopped"] = "answered"
            break
        asked = [(call["function"]["name"], call["function"]["arguments"]) for call in calls]
        if any(key in seen for key in asked):
            state["stopped"] = "repeated a tool call"
            break
        seen.update(asked)
        messages.append(message)
        for call in calls:
            reply, step = run_tool(call)
            messages.append(reply)
            state["steps"].append(step)
    return state
