"""Research agent: answers questions about the course lessons by planning, then searching and
reading them with tools, step by step, until it knows the answer.

Start the fake model in a second terminal before you try anything (see the lesson):

    uv run course fake-llm llm-agents

Then, in your first terminal, give it a task:

    uv run python work/llm-agents/agent.py "Before committing, how can I check which lines I've staged?"
"""

import json
import os
import sys
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

import index  # the in-memory search index over the lessons, given code

HERE = Path(__file__).parent  # work/llm-agents/
load_dotenv(HERE / ".env")  # this module's settings: the course's fake model
load_dotenv(HERE.parent.parent / ".env")  # the course folder's: your real model (Task 6)

MAX_STEPS = 6  # the most model calls the tool loop may make for one task (the plan not counted)
TRIES = 6  # how many times chat() sends a rate-limited (429) request before giving up

PLAN_SYSTEM = (
    "You plan research tasks for an agent that answers questions about a programming course. "
    "The agent can search the course's lessons (search_lessons) and read a whole lesson by its "
    "slug (read_lesson). Write a short plan for the user's task: 2 to 4 steps, one short "
    "sentence each. Don't answer the task yourself.")

# The plan's shape: {"steps": ["...", "..."]}, a strict JSON schema ("Structured output").
PLAN_FORMAT = {
    "type": "json_schema",
    "json_schema": {
        "name": "plan",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {"steps": {"type": "array", "items": {"type": "string"}}},
            "required": ["steps"],
            "additionalProperties": False,
        },
    },
}
FALLBACK_PLAN = ["Search the lessons for the task.", "Answer from what the search found."]

AGENT_SYSTEM = (
    "You are a research agent. You answer questions about a programming course using only its "
    "lessons, which you search and read with your tools: never answer from memory. Follow your "
    "plan. Before each tool call, say in one short sentence what you're looking for. When you "
    "know the answer, give it in a few sentences, with the exact commands or names the lessons "
    "use, and the slugs of the lessons you used.")

# Task 4: what the agent sends back when the model repeats a tool call it has already made.
REPEATED = ("You already made this exact call, and its result is above. Use it, or try "
            "something different.")
# Task 7 (optional): the message that tells the model it has one step left.
LAST_STEP = ("You have one step left. Call final_answer now with your best answer from what "
             "you've found, and say what you couldn't find.")


class AgentError(Exception):
    """The settings are missing, or the model API said no."""


# ---------------------------------------------------------------------------------------------
# The tools: given, ready to use. search_lessons and read_lesson are plain Python functions;
# TOOLS describes them to the model, and FUNCTIONS maps each name to its function.

_index = None  # built the first time a search needs it (a few seconds), then kept


def get_index():
    """The search index over every lesson, built once."""
    global _index
    if _index is None:
        _index = index.build_index()
    return _index


def search_lessons(query, k=3):
    """The k chunks closest in meaning to the query, best first. Each is a dictionary: "id",
    "lesson" (its slug), "title", "score" (the cosine similarity, rounded) and "text". A k that
    isn't a whole number from 1 to 10 raises ValueError, so a model can't flood its context."""
    if isinstance(k, bool) or not isinstance(k, int) or not 1 <= k <= 10:
        raise ValueError(f"k should be a whole number from 1 to 10, not {k!r}")
    results = index.search(get_index(), query, k)
    return [{"id": chunk["id"], "lesson": chunk["lesson"], "title": chunk["title"],
             "score": round(score, 4), "text": chunk["text"]} for score, chunk in results]


def read_lesson(lesson):
    """The whole text of one lesson (Markdown), by its slug. An unknown slug gives back a
    message that lists the real ones, so the model can try again."""
    lessons = index.load_lessons()
    for item in lessons:
        if item["slug"] == lesson:
            return item["text"]
    slugs = ", ".join(item["slug"] for item in lessons)
    return f"No lesson called {lesson!r}. Lessons: {slugs}."


SEARCH_TOOL = {
    "type": "function",
    "function": {
        "name": "search_lessons",
        "description": "Search the course lessons. Returns the k chunks closest in meaning to "
                       "the query, best first.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "What to look for"},
                "k": {"type": "integer", "description": "How many chunks (default 3)"},
            },
            "required": ["query"],
        },
    },
}

READ_TOOL = {
    "type": "function",
    "function": {
        "name": "read_lesson",
        "description": "The whole text of one lesson, by its slug (e.g. git-undo).",
        "parameters": {
            "type": "object",
            "properties": {
                "lesson": {"type": "string", "description": "The lesson's slug"},
            },
            "required": ["lesson"],
        },
    },
}

TOOLS = [SEARCH_TOOL, READ_TOOL]
FUNCTIONS = {"search_lessons": search_lessons, "read_lesson": read_lesson}


# ---------------------------------------------------------------------------------------------
# Talking to the model: given, ready to use


def settings():
    """LLM_BASE_URL, LLM_API_KEY and LLM_MODEL, from the environment (.env, see above)."""
    missing = [name for name in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")
               if not os.environ.get(name)]
    if missing:
        raise AgentError(f"{', '.join(missing)} isn't set. Copy .env.example to .env in "
                         "work/llm-agents/ (see the lesson).")
    return os.environ["LLM_BASE_URL"].rstrip("/"), os.environ["LLM_API_KEY"], os.environ["LLM_MODEL"]


def chat(messages, tools=None, response_format=None):
    """Send the conversation (and the tools, if any) to the model. Give back its message, a
    dictionary. A rate-limited request (429) is sent again, after the wait the API asks for
    (Retry-After), or 2, 4, 8... seconds."""
    base_url, key, model = settings()
    body = {"model": model, "messages": messages}
    if tools:
        body["tools"] = tools
    if response_format is not None:
        body["response_format"] = response_format
    for attempt in range(1, TRIES + 1):
        response = httpx.post(f"{base_url}/chat/completions", json=body, timeout=120,
                              headers={"Authorization": f"Bearer {key}"})
        if response.status_code != 429 or attempt == TRIES:
            break
        try:
            wait = float(response.headers["Retry-After"])
        except (KeyError, ValueError):
            wait = 2 ** attempt
        print(f"rate-limited (429): waiting {wait:g} seconds, then trying again", file=sys.stderr)
        time.sleep(wait)
    if response.is_error:
        raise AgentError(f"the model API answered {response.status_code}: {response.text}")
    return response.json()["choices"][0]["message"]


def arguments_of(call):
    """A tool call's arguments as a dictionary, or None if they aren't a JSON object."""
    try:
        arguments = json.loads(call["function"]["arguments"] or "{}")
    except json.JSONDecodeError:
        return None
    return arguments if isinstance(arguments, dict) else None


def tool_message(call, result):
    """The tool message that answers one tool call: text as it is, anything else as JSON."""
    content = result if isinstance(result, str) else json.dumps(result)
    return {"role": "tool", "tool_call_id": call["id"], "content": content}


def show_trace(state):
    """Print an agent's state as a trace: the task, the plan, each step, the answer (Task 3)."""
    print(f"Task: {state['task']}")
    print("Plan:")
    for line in numbered(state["plan"]).splitlines():
        print(f"  {line}")
    for note in state["notes"]:
        print(f"Thought: {note}")
    for n, step in enumerate(state["steps"], start=1):
        result = step["result"]
        if isinstance(result, list):
            seen = ", ".join(chunk["id"] for chunk in result)
        elif isinstance(result, str):
            seen = f"{len(result)} characters"
        else:
            seen = json.dumps(result)
        print(f"Step {n}: {step['tool']} {json.dumps(step['arguments'])} -> {seen}")
    print(f"Answer: {state['answer']}")
    print(f"Status: {state['status']}, after {state['model_calls']} model calls")


# ---------------------------------------------------------------------------------------------
# Your code. Replace each `raise NotImplementedError` with your own.


def make_plan(task):
    """Task 1: ask the model for a short plan for the task, in one call with PLAN_FORMAT. Give
    back its steps, a list of strings (FALLBACK_PLAN if the reply isn't the JSON asked for)."""
    raise NotImplementedError


def numbered(plan):
    """Task 1: the plan's steps as numbered lines, "1. ...", "2. ...", joined with newlines."""
    raise NotImplementedError


def first_messages(task, plan):
    """Task 2: the conversation the tool loop starts from: the system prompt, the task, then
    the plan."""
    raise NotImplementedError


def run_tool(name, arguments):
    """Task 2: run one tool with its arguments (a dictionary). Give back what the tool gave
    back, or {"error": "..."} if it couldn't run."""
    raise NotImplementedError


def new_state(task, plan):
    """Task 3: the agent's state at the start of a task, as a dictionary."""
    raise NotImplementedError


def record_step(state, name, arguments, result):
    """Task 3: add one tool call, and what it gave back, to the state."""
    raise NotImplementedError


def is_repeat(state, name, arguments):
    """Task 4: True if the state already has a step with this tool and these arguments."""
    raise NotImplementedError


# Task 4: describe the final_answer tool to the model. Replace None with its definition.
FINAL_ANSWER_TOOL = None


def run_agent(task, max_steps=MAX_STEPS):
    """Plan the task, then let the model act with tools until it answers. Give back the result.

    Task 2: plan, then the tool loop, for at most max_steps model calls.
    Task 3: keep the agent's state, and give it back.
    Task 4: stop when done: final_answer, no tool calls, the step limit; spot repeated calls.
    Task 7 (optional): a step budget and a final report.
    """
    raise NotImplementedError


def main(task):
    result = run_agent(task)
    if "steps" in result:
        show_trace(result)  # from Task 3 on: the whole trace
    else:
        print(result["answer"])  # Task 2: no state yet, only the answer


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    if len(sys.argv) < 2:
        sys.exit("Give it a task, in quotes: "
                 "uv run python work/llm-agents/agent.py \"Which pytest fixture gives a test a "
                 "temporary folder?\"")
    main(" ".join(sys.argv[1:]))
