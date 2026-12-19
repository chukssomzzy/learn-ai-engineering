"""Research agent: answers questions about the course's lessons, with tools it gets over MCP.

Start the fake model in a second terminal before you try anything (see the lesson):

    uv run course fake-llm llm-mcp

Then, in your first terminal, ask a question:

    uv run python work/llm-mcp/agent.py "What is the first heading of the git-undo lesson?"

Once you've done Task 3, ask for a study plan with the server's prompt, or attach a lesson
(the server's resource lesson://git-undo) to your question:

    uv run python work/llm-mcp/agent.py "/plan merge conflicts"
    uv run python work/llm-mcp/agent.py "@git-undo What is the first heading of this lesson?"
"""

import asyncio
import json
import os
import random
import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv
from mcp import ClientSession, StdioServerParameters, stdio_client

HERE = Path(__file__).parent  # work/llm-mcp/, where your .env and server.py are
MAX_STEPS = 5  # the most model calls the agent makes for one question

SYSTEM = ("You answer questions about a programming course's lessons. Use the tools to search "
          "the lessons and to read them: never answer from memory. Answer in two or three short "
          "sentences, and name the lesson your answer comes from.")
GAVE_UP = "I gave up: I had no answer within the step limit."

# Task 2: the environment variables your server needs, besides the few every server gets.
PASSED_ON = ("HF_HOME", "HF_HUB_OFFLINE", "COURSE_TORCH_THREADS", "PYTHONPATH")


class AgentError(Exception):
    """The model API said no, or the agent can't run."""


# ---------------------------------------------------------------------------------------------
# Talking to the model: given, ready to use


def connect():
    """An async client and a model name, from .env: the one in this folder first (the fake
    model), then the one at the top of the course folder (your real model, Task 4). A setting
    that's already in the environment wins: `uv run course live` sets them itself."""
    load_dotenv(HERE / ".env")  # load_dotenv never replaces a setting that's already there
    load_dotenv(HERE.parent.parent / ".env")
    missing = [name for name in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")
               if not os.environ.get(name)]
    if missing:
        raise AgentError(f"{', '.join(missing)} isn't set. Copy .env.example to .env in "
                         "work/llm-mcp/ (see the lesson).")
    key = os.environ["LLM_API_KEY"]
    client = httpx.AsyncClient(base_url=os.environ["LLM_BASE_URL"], timeout=60,
                               headers={"Authorization": f"Bearer {key}"})
    return client, os.environ["LLM_MODEL"]


def wait_seconds(response, attempt):
    """How long to wait before trying again: the Retry-After header if the API sent one as a
    number of seconds (at most 60), or else 1, 2, 4... seconds, plus a little randomness."""
    retry_after = response.headers.get("retry-after", "")
    if retry_after.strip().isdigit():
        return min(int(retry_after), 60)
    return 2 ** attempt + random.random()


async def chat(client, model, messages, tools, tries=4):
    """Send the conversation and the tools to the model. Give back its message, a dictionary.
    A 429 (too many requests) or 503 (busy) is tried again, up to `tries` times in all."""
    body = {"model": model, "messages": messages, "tools": tools}
    for attempt in range(tries):
        response = await client.post("/chat/completions", json=body)
        if response.status_code in (429, 503) and attempt < tries - 1:
            seconds = wait_seconds(response, attempt)
            print(f"(the model API answered {response.status_code}: trying again in "
                  f"{seconds:.0f} s)", file=sys.stderr)
            await asyncio.sleep(seconds)
            continue
        if response.is_error:
            raise AgentError(f"the model API answered {response.status_code}: {response.text}")
        return response.json()["choices"][0]["message"]


# ---------------------------------------------------------------------------------------------
# The agent: given. It's the loop from Tool calling, as in Agents from scratch: ask the model,
# run the tools it asks for, send back their results, and repeat until it answers.


async def run_agent(client, model, task, session, tools, system=SYSTEM, max_steps=MAX_STEPS):
    """Answer one task. `tools` are the tool definitions sent to the model; each tool call goes
    through call_tool(session, name, arguments), which you write in Task 2. Gives back
    {"answer": text, "steps": [{"tool", "arguments", "result"}, ...], "model_calls": n}."""
    messages = [{"role": "system", "content": system}, {"role": "user", "content": task}]
    steps = []
    for calls in range(1, max_steps + 1):
        message = await chat(client, model, messages, tools)
        messages.append(message)  # as it came: some providers need their extra fields back
        if not message.get("tool_calls"):
            return {"answer": message.get("content") or "", "steps": steps, "model_calls": calls}
        for call in message["tool_calls"]:
            name = call["function"]["name"]
            try:
                arguments = json.loads(call["function"]["arguments"] or "{}")
            except json.JSONDecodeError:
                arguments = None
            if isinstance(arguments, dict):
                result = await call_tool(session, name, arguments)
            else:
                result = f"Error: the arguments for {name} weren't a JSON object."
            steps.append({"tool": name, "arguments": arguments, "result": result})
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})
    return {"answer": GAVE_UP, "steps": steps, "model_calls": max_steps}


def first_error(err):
    """The first real error inside an ExceptionGroup. Code inside `async with stdio_client(...)`
    runs in a task group, which wraps any error it raises in an ExceptionGroup."""
    while isinstance(err, BaseExceptionGroup) and err.exceptions:
        err = err.exceptions[0]
    return err


def show(result):
    """Print the steps the agent took, then its answer."""
    for step in result["steps"]:
        arguments = json.dumps(step["arguments"])
        try:
            found = json.loads(step["result"])
        except (TypeError, ValueError):
            found = None
        if isinstance(found, list) and all(isinstance(item, dict) for item in found):
            got = f"{len(found)} chunks: " + ", ".join(str(item.get("id")) for item in found)
        else:
            got = " ".join(str(step["result"]).split())[:70]
        print(f"  {step['tool']}({arguments}) -> {got}")
    print(result["answer"])


# ---------------------------------------------------------------------------------------------
# Your code


def server_params():
    """How to start your MCP server: this Python, running server.py in this folder, with the
    environment variables in PASSED_ON that are set. (Task 2)"""
    raise NotImplementedError


def to_openai_tool(tool):
    """One MCP tool, as a tool definition in the shape Chat Completions wants. (Task 2)"""
    raise NotImplementedError


async def list_openai_tools(session):
    """Every tool the server has, as Chat Completions tool definitions. (Task 2)"""
    raise NotImplementedError


async def call_tool(session, name, arguments):
    """Call one tool on the server. Give back its result as text, for the model. (Task 2)

    Optional Task 5: ask the user first, if the tool is risky.
    """
    raise NotImplementedError


async def answer_all(session, client, model, tasks):
    """Answer each task with the agent, using the server's tools. Give back the results, in
    order. (Task 2)

    Task 3: tell the model which lessons there are, turn "/plan <topic>" into the server's
    study_plan prompt, and attach the resource lesson://<slug> to "@<slug> <question>".
    """
    raise NotImplementedError


async def run(client, model, tasks):
    """Start the server, open a session to it, and answer the tasks over it. (Task 2)"""
    raise NotImplementedError


# Task 3: lesson_list, lesson_resource and prompt_text go here.


# Optional Task 5: is_risky goes here.


async def main(question):
    client, model = connect()
    async with client:
        for result in await run(client, model, [question]):
            show(result)


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    if len(sys.argv) < 2:
        sys.exit("Ask a question, in quotes: uv run python work/llm-mcp/agent.py "
                 "\"What is the first heading of the git-undo lesson?\"")
    try:
        asyncio.run(main(" ".join(sys.argv[1:])))
    except Exception as group:  # noqa: BLE001 - shown as the real error, below
        error = first_error(group)
        if isinstance(error, AgentError):
            sys.exit(str(error))
        raise error from None
