"""An honest timer for your own practice. Never graded, never read by any check: this is for you.

A real screen gives you a clock, and nobody is there to tell you when it runs out except
yourself. This writes your own times to work/interview-coding/timings.jsonl, so you can see, over
a few attempts, whether you're getting inside each kata's timebox -- and the capstone's report
(later in this track) will show them back to you.

    uv run python work/interview-coding/drill.py start top_k        # starts the clock
    ... write top_k() in top_k.py, run your tests ...
    uv run python work/interview-coding/drill.py stop top_k         # stops it, logs the time

Each task names its own timebox in the lesson. There's no penalty here for running over --
that's the point of a "cold redo": once you've solved a kata with the lesson open, close it,
start a blank copy of the file, and try the same kata again from scratch, inside its timebox,
with no notes and no assistant. The second time is the one that tells you something.
"""

import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent  # work/interview-coding/
LOG = HERE / "timings.jsonl"
STATE = HERE / ".drill_state.json"  # which tasks are currently running, and since when


def _load_state() -> dict:
    if not STATE.is_file():
        return {}
    try:
        return json.loads(STATE.read_text())
    except ValueError:
        return {}


def _save_state(state: dict) -> None:
    STATE.write_text(json.dumps(state))


def start(task: str) -> None:
    state = _load_state()
    if task in state:
        print(f"{task} is already running (started {time.time() - state[task]:.0f}s ago). "
              f"Run `drill.py stop {task}` first if you want to restart it.")
        return
    state[task] = time.time()
    _save_state(state)
    print(f"Started timing {task}. Go.")


def stop(task: str) -> None:
    state = _load_state()
    if task not in state:
        print(f"{task} isn't running. Start it first: `drill.py start {task}`.")
        return
    seconds = time.time() - state.pop(task)
    _save_state(state)
    when = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    entry = {"task": task, "seconds": round(seconds, 1), "when": when}
    with LOG.open("a") as f:
        f.write(json.dumps(entry) + "\n")
    minutes = seconds / 60
    print(f"{task}: {minutes:.1f} minutes. Logged to {LOG.name} (never graded).")


def main() -> None:
    if len(sys.argv) != 3 or sys.argv[1] not in ("start", "stop"):
        sys.exit("Usage: uv run python work/interview-coding/drill.py start|stop <task>")
    {"start": start, "stop": stop}[sys.argv[1]](sys.argv[2])


if __name__ == "__main__":
    main()
