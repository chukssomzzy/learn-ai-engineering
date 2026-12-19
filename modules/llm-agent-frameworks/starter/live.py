"""Task 4: run your research team on a real model.

Don't run this file yourself: run

    uv run course live llm-agent-frameworks

That command reads the .env in the course folder, runs this file with your real model (with
--yes, so the draft is approved without asking you), and records each call (no key, no prompt
text) in live_run.json. It gives the team one task, t10, which needs two lessons. On the usual
path that's about 7 model calls; the client refuses to send more than MAX_CALLS. You don't need
to change this file.
"""

import sys

import httpx

from graph import ask_human, auto_approve, run_team, show
from shared import AgentError, check_run, connect, get_index, load_tasks

TASK_ID = "t10"
MAX_CALLS = 15  # the most requests the whole run may send, retries included


def main(yes):
    client, model = connect(max_calls=MAX_CALLS)
    task = next(task for task in load_tasks() if task["id"] == TASK_ID)
    print(f"Model: {model}")
    print("Indexing the lessons...", flush=True)
    get_index()
    print(f"\nTask {TASK_ID}: {task['task']}\n")
    with client:
        try:
            result = run_team(client, model, task["task"],
                              decide=auto_approve if yes else ask_human)
        except (AgentError, httpx.HTTPError) as err:
            print(f"{type(err).__name__}: {str(err)[:300]}")
            if "429" in str(err)[:40]:
                print("429 is the free tier's rate limit: wait a minute, then run it again.")
            if "couldn't reach" in str(err):
                print("course live couldn't reach your provider. With Ollama, start it on the "
                      "machine your code runs on.")
            return 1
    show(result)
    score = check_run(task, result)
    print(f"\nOutcome check (says {', '.join(task['must_say'])}): "
          f"{'passed' if score['outcome'] else 'failed'}")
    print(f"Right-tool check (searched {' and '.join(task['lessons'])}): "
          f"{'passed' if score['right_tool'] else 'failed'}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main("--yes" in sys.argv[1:]))
    except AgentError as err:
        sys.exit(str(err))
