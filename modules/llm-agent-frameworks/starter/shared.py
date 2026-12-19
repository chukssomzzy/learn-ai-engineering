"""Given code, shared by both agents: talking to the model, the two tools, the task set and how a
run is scored. You don't change this file.

- connect() reads .env and gives back a client and a model name;
- chat() sends messages (and tools) to the model and gives back its message;
- chat_json() asks for JSON that fits a schema (structured output) and gives back a dictionary;
- TOOLS describes search_lessons and read_lesson to the model, and run_tool() runs one call;
- load_tasks() reads data/agent-tasks.jsonl, and check_run() scores one run of a task.
"""

import json
import os
import random
import re
import sys
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

from index import build_index, search

HERE = Path(__file__).parent  # work/llm-agent-frameworks/, where your .env is
ROOT = HERE.parent.parent  # the course folder
CORPUS = ROOT / "data" / "course-lessons.jsonl"
TASKS = ROOT / "data" / "agent-tasks.jsonl"


class AgentError(Exception):
    """The model API said no, or the agent can't run."""


# ---------------------------------------------------------------------------------------------
# Talking to the model


def connect(max_calls=None):
    """A client and a model name, from .env: the one in this folder first (the fake model),
    then the one at the top of the course folder (your real model, Task 4). A setting that's
    already in the environment wins: `uv run course live` sets them itself.

    With max_calls, the client refuses to send more than that many requests: a hard budget,
    whatever the agents do."""
    load_dotenv(HERE / ".env")  # load_dotenv never replaces a setting that's already there
    load_dotenv(ROOT / ".env")
    missing = [name for name in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")
               if not os.environ.get(name)]
    if missing:
        raise AgentError(f"{', '.join(missing)} isn't set. Copy .env.example to .env in "
                         "work/llm-agent-frameworks/ (see the lesson).")
    sent = []

    def count(request):
        if max_calls is not None and len(sent) >= max_calls:
            raise AgentError(f"the budget of {max_calls} model calls is used up")
        sent.append(request.url.path)

    key = os.environ["LLM_API_KEY"]
    client = httpx.Client(base_url=os.environ["LLM_BASE_URL"], timeout=60,
                          headers={"Authorization": f"Bearer {key}"},
                          event_hooks={"request": [count]})
    return client, os.environ["LLM_MODEL"]


def wait_seconds(response, attempt):
    """How long to wait before trying again: the Retry-After header if the API sent one as a
    number of seconds (at most 60), or else 1, 2, 4... seconds, plus a little randomness."""
    retry_after = response.headers.get("retry-after", "")
    if retry_after.strip().isdigit():
        return min(int(retry_after), 60)
    return 2 ** attempt + random.random()


def post(client, body, tries=4):
    """POST body to /chat/completions and give back the reply's message. A 429 (too many
    requests) or 503 (busy) is tried again, up to `tries` times in all."""
    for attempt in range(tries):
        response = client.post("/chat/completions", json=body)
        if response.status_code in (429, 503) and attempt < tries - 1:
            seconds = wait_seconds(response, attempt)
            print(f"(the model API answered {response.status_code}: trying again in "
                  f"{seconds:.0f} s)", file=sys.stderr)
            time.sleep(seconds)
            continue
        if response.is_error:
            raise AgentError(f"the model API answered {response.status_code}: {response.text}")
        return response.json()["choices"][0]["message"]


def chat(client, model, messages, tools=None):
    """Send the messages (and the tools, if any) to the model. Give back its message: a
    dictionary with "content", and "tool_calls" when it asks for tools."""
    body = {"model": model, "messages": messages}
    if tools:
        body["tools"] = tools
    return post(client, body)


def chat_json(client, model, messages, name, schema):
    """Ask for a reply that fits the JSON schema (structured output, strict). Give back the
    reply as a dictionary."""
    body = {"model": model, "messages": messages,
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": name, "strict": True, "schema": schema}}}
    text = post(client, body).get("content") or ""
    found = re.search(r"\{.*\}", text, re.DOTALL)  # some models wrap JSON in ```json fences
    try:
        return json.loads(found.group(0) if found else text)
    except ValueError:
        raise AgentError(f"the model's reply isn't JSON: {text[:200]!r}") from None


# ---------------------------------------------------------------------------------------------
# The tools: plain Python functions. The model never runs them: your code does.

TOOLS = [
    {"type": "function", "function": {
        "name": "search_lessons",
        "description": "Search the course lessons. Returns the k chunks closest in meaning to the "
                       "query, best first.",
        "parameters": {"type": "object",
                       "properties": {"query": {"type": "string", "description": "What to look for"},
                                      "k": {"type": "integer", "description": "How many chunks (default 3)"}},
                       "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "read_lesson",
        "description": "The whole text of one lesson, by its slug (e.g. git-undo).",
        "parameters": {"type": "object",
                       "properties": {"lesson": {"type": "string", "description": "The lesson's slug"}},
                       "required": ["lesson"]}}},
]

_index = None  # built the first time search_lessons needs it, then kept


def get_index():
    """The search index over the lessons: built once (it takes a few seconds), then kept."""
    global _index
    if _index is None:
        _index = build_index()
    return _index


def search_lessons(query, k=3):
    """The k chunks closest in meaning to the query, best first."""
    return [{"id": chunk["id"], "lesson": chunk["lesson"], "title": chunk["title"],
             "score": round(score, 4), "text": chunk["text"]}
            for score, chunk in search(get_index(), query, k)]


def read_lesson(lesson):
    """The whole text of one lesson, by its slug. An unknown slug gives back an error message."""
    with open(CORPUS, encoding="utf-8") as f:
        lessons = [json.loads(line) for line in f if line.strip()]
    for item in lessons:
        if item["slug"] == lesson:
            return item["text"]
    return (f"No lesson called {lesson!r}. Lessons: "
            f"{', '.join(item['slug'] for item in lessons)}.")


FUNCTIONS = {"search_lessons": search_lessons, "read_lesson": read_lesson}


def run_tool(call):
    """Run one tool call from the model. Give back two things: the tool message that answers it,
    and the step to record, {"tool", "arguments", "result"}. A bad call never crashes: its error
    goes back to the model as the result."""
    name = call["function"]["name"]
    raw = call["function"].get("arguments") or "{}"
    try:
        arguments = json.loads(raw)
    except ValueError:
        arguments = raw
    if name not in FUNCTIONS:
        result = f"Error: there is no tool called {name!r}. The tools: {', '.join(FUNCTIONS)}."
    elif not isinstance(arguments, dict):
        result = f"Error: the arguments aren't a JSON object: {raw[:100]}"
    else:
        try:
            result = FUNCTIONS[name](**arguments)
        except TypeError as err:
            result = f"Error: bad arguments for {name}: {err}"
    content = result if isinstance(result, str) else json.dumps(result)
    message = {"role": "tool", "tool_call_id": call["id"], "content": content}
    return message, {"tool": name, "arguments": arguments, "result": result}


# ---------------------------------------------------------------------------------------------
# The eval set, and how a run is scored


def load_tasks(path=None):
    """The twelve tasks of data/agent-tasks.jsonl, as dictionaries."""
    with open(path or TASKS, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def check_run(task, result):
    """Score one run of a task. result is what an agent gives back: {"answer", "steps", "calls"}.

    outcome: every must_say phrase is in the answer (ignoring case).
    right_tool: every tool in task["tools"] was called, and every lesson in task["lessons"] is
    the lesson of a chunk that a search_lessons call returned.
    passed: both."""
    answer = (result["answer"] or "").lower()
    outcome = all(phrase.lower() in answer for phrase in task["must_say"])
    used = {step["tool"] for step in result["steps"]}
    found = {chunk["lesson"] for step in result["steps"]
             if step["tool"] == "search_lessons" and isinstance(step["result"], list)
             for chunk in step["result"]}
    right_tool = set(task["tools"]) <= used and set(task["lessons"]) <= found
    return {"outcome": outcome, "right_tool": right_tool, "passed": outcome and right_tool}


def show_steps(steps):
    """Print each tool call an agent made, and what came back, in one line each."""
    for step in steps:
        arguments = ", ".join(f"{k}={v!r}" for k, v in step["arguments"].items()) \
            if isinstance(step["arguments"], dict) else repr(step["arguments"])
        result = step["result"]
        if isinstance(result, list):
            shown = ", ".join(chunk["id"] for chunk in result)
        else:
            shown = f"{len(result)} characters" if not result.startswith("Error") else result
        print(f"  {step['tool']}({arguments}) -> {shown}")
