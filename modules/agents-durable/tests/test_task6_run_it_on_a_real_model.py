"""Run it on a real model"""

import json

from _checks import ENV, SLUG, TASK6

from course.testing import (
    expect_env_not_tracked, expect_live_run, expect_no_keys_committed, fail, git, git_ok,
)

MIN_CALLS = 4  # the ticket, an order lookup, the refund, the reply: at the very least
AGAIN = (f"Run `uv run course live {SLUG}` again, and commit live_run.json, history.json and "
         "audit.jsonl together.")


def committed(name):
    """A record live.py wrote, as committed (GitHub never sees your disk)."""
    rel = f"work/{SLUG}/{name}"
    if not git_ok("cat-file", "-e", f"HEAD:{rel}"):
        fail(f"{rel} isn't committed. live.py writes it during `uv run course live {SLUG}`: "
             f"commit it with live_run.json. Run: git add work/{SLUG}/ && git commit -m "
             "\"Live run\"", see=TASK6)
    return git("show", f"HEAD:{rel}")


def history():
    try:
        record = json.loads(committed("history.json"))
    except ValueError:
        record = None
    if not isinstance(record, dict) or not isinstance(record.get("usage"), list):
        fail(f"The committed history.json isn't the record live.py writes. Don't edit it by "
             f"hand. {AGAIN}", see=TASK6)
    return record


def audit():
    rows = []
    for line in committed("audit.jsonl").splitlines():
        try:
            rows.append(json.loads(line))
        except ValueError:
            fail(f"A line of the committed audit.jsonl isn't JSON. {AGAIN}", see=TASK6)
    return rows


def test_env_stays_out_of_git():
    """no .env file, and no API key, is tracked by Git"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(see=ENV, paths=[f"work/{SLUG}"])


def test_live_run_is_committed():
    """live_run.json, committed, records your agent's run on a real model"""
    expect_live_run(SLUG, min_calls=MIN_CALLS, see=TASK6)


def test_the_history_is_this_run():
    """history.json's model calls are the ones live_run.json recorded"""
    record = expect_live_run(SLUG, min_calls=MIN_CALLS, see=TASK6)
    calls = [c for c in record["calls"] if c.get("status") == 200]
    usage = history()["usage"]
    if len(usage) != len(calls):
        fail(f"history.json keeps {len(usage)} model calls in the thread, but live_run.json "
             f"recorded {len(calls)} that worked. A run that carries on from its checkpoint "
             "never asks the model twice for one step, so the two should match. " + AGAIN,
             see=TASK6)
    for n, (kept, sent) in enumerate(zip(usage, calls), 1):
        if (kept.get("model") != sent.get("model")
                or kept.get("prompt_tokens") != (sent.get("usage") or {}).get("prompt_tokens")):
            fail(f"Model call {n} in history.json doesn't match call {n} in live_run.json (the "
                 f"model or the prompt's tokens differ): the two come from different runs. "
                 + AGAIN, see=TASK6)


def test_the_run_crashed_and_carried_on():
    """the run was killed after the refund's key was saved, then finished with one refund"""
    record = history()
    crash = record.get("crash") or {}
    if crash.get("exit_code") != 137 or crash.get("at") != "after_refund_key":
        fail(f"history.json says the crash was {crash!r}, but live.py kills the API at "
             f"after_refund_key (exit code 137). Keep live.py as the starter has it. {AGAIN}",
             see=TASK6)
    if not record.get("finished"):
        fail("history.json says the run didn't finish after the restart. Run it again and read "
             f"live.py's output to see where it stopped. {AGAIN}", see=TASK6)
    rows = audit()
    actions = [(r.get("actor"), r.get("action"), (r.get("detail") or {}).get("tool"))
               for r in rows]
    refunds = [n for n, (_, action, _) in enumerate(actions) if action == "issue_refund"]
    if len(refunds) != 1:
        fail(f"audit.jsonl has {len(refunds)} refunds, but the run should refund exactly once, "
             "even though it was killed on the way. Do the Task 2 checks pass? " + AGAIN,
             see=TASK6)
    decided = [n for n, (_, action, tool) in enumerate(actions)
               if action in ("approve", "edit") and tool == "issue_refund"]
    restarts = [n for n, (actor, action, _) in enumerate(actions) if action == "restart"]
    if not decided or decided[0] > refunds[0]:
        fail("audit.jsonl has no reviewer's approval of the refund before the refund itself. "
             "Your API records each decision before it resumes the run (Task 5). " + AGAIN,
             see=TASK6)
    if not restarts or not decided[0] < restarts[0] < refunds[0]:
        fail("audit.jsonl should read: the approval, the restart after the crash, then the "
             "refund. " + AGAIN, see=TASK6)
