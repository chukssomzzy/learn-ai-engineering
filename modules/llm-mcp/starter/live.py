"""Task 4: run your agent on a real model, with its tools over MCP.

Don't run this file yourself: run

    uv run course live llm-mcp

That command reads the .env in the course folder, runs this file with your real model, and
records each model call (no key, no prompt text) in live_run.json. It gives your agent two
tasks from the course's agent eval set, t01 (one search) and t09 (a search, then reading a
lesson). With MAX_STEPS = 5, that's at most 10 model calls, usually 5. You don't need to
change this file.
"""

import asyncio
import json
import sys
from pathlib import Path

from agent import AgentError, connect, first_error, run, show

ROOT = Path(__file__).resolve().parents[2]  # the course folder
TASKS = ("t01", "t09")


def load_tasks():
    """The tasks t01 and t09 from data/agent-tasks.jsonl."""
    with open(ROOT / "data" / "agent-tasks.jsonl", encoding="utf-8") as f:
        tasks = [json.loads(line) for line in f if line.strip()]
    return [task for task in tasks if task["id"] in TASKS]


def found_lessons(steps):
    """The lessons of the chunks the agent's searches gave back."""
    lessons = set()
    for step in steps:
        if step["tool"] != "search_lessons":
            continue
        try:
            chunks = json.loads(step["result"])
        except (TypeError, ValueError):
            continue
        if isinstance(chunks, list):
            lessons.update(chunk.get("lesson") for chunk in chunks if isinstance(chunk, dict))
    return lessons


def judge(task, result):
    """The two checks from Agents from scratch: the outcome, and the right tools."""
    answer = result["answer"].lower()
    missing = [phrase for phrase in task["must_say"] if phrase.lower() not in answer]
    used = {step["tool"] for step in result["steps"]}
    unused = [tool for tool in task["tools"] if tool not in used]
    unfound = [lesson for lesson in task["lessons"] if lesson not in found_lessons(result["steps"])]
    print(f"   outcome: {'fail, missing ' + ', '.join(missing) if missing else 'pass'}")
    problems = []
    if unused:
        problems.append(f"never called {', '.join(unused)}")
    if unfound:
        problems.append(f"no search found {', '.join(unfound)}")
    print(f"   right tools: {'fail, ' + '; '.join(problems) if problems else 'pass'}")
    print(f"   model calls: {result['model_calls']}")


async def main():
    client, model = connect()
    print(f"Model: {model}")
    tasks = load_tasks()
    async with client:
        results = await run(client, model, [task["task"] for task in tasks])
    for task, result in zip(tasks, results):
        print(f"\n{task['id']}: {task['task']}")
        show(result)
        judge(task, result)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as group:  # noqa: BLE001 - shown as the real error, below
        error = first_error(group)
        if isinstance(error, AgentError):
            print(f"AgentError: {str(error)[:300]}")
            if "429" in str(error)[:40]:
                print("429 is the free tier's rate limit: wait a minute, then run it again.")
            if "couldn't reach" in str(error):
                print("course live couldn't reach your provider. With Ollama, start it on the "
                      "machine your code runs on.")
            sys.exit(1)
        raise error from None
