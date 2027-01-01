"""Run it on a real model"""

import ast
import json

from _checks import ENV, MULTI, STOPS, TASK5

from course.testing import (expect, expect_env_not_tracked, expect_live_run, expect_no_keys_committed,
                            fail, git, git_ok, module_dir, work_root)

SIM_RUNS = "work/agents-evals/sim_runs.jsonl"
MIN_CALLS = 4  # two conversations: at least a lookup and a reply each
RUN_IT = "Run `uv run course live agents-evals` again and commit both files it leaves."


def live_settings():
    """LIVE_TICKETS and MAX_TURNS, as the starter's live.py has them."""
    tree = ast.parse((module_dir() / "starter/live.py").read_text())
    found = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) in ("LIVE_TICKETS", "MAX_TURNS"):
            found[node.targets[0].id] = ast.literal_eval(node.value)
    return found["LIVE_TICKETS"], found["MAX_TURNS"]


def chats(record):
    return [c for c in record["calls"] if c.get("status") == 200
            and str(c.get("path", "")).endswith("/chat/completions")]


def committed_sims():
    if not git_ok("cat-file", "-e", f"HEAD:{SIM_RUNS}"):
        if (work_root() / SIM_RUNS).is_file():
            fail(f"{SIM_RUNS} isn't committed yet: git add {SIM_RUNS}, then commit. The check "
                 "compares it with live_run.json.", see=TASK5)
        fail(f"There's no {SIM_RUNS}: live.py writes it when both conversations finish. {RUN_IT}",
             see=TASK5)
    try:
        lines = [json.loads(line) for line in git("show", f"HEAD:{SIM_RUNS}").splitlines() if line.strip()]
    except ValueError:
        lines = None
    if not lines or not all(isinstance(line, dict) for line in lines):
        fail(f"The committed {SIM_RUNS} isn't what live.py writes (one conversation per line). "
             f"{RUN_IT}", see=TASK5)
    return lines


def test_no_key_is_committed():
    """no .env file and no key is committed"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(paths=["work/agents-evals"], see=ENV)


def test_live_run_is_committed():
    """live_run.json is committed, from a run on a real model"""
    expect_live_run("agents-evals", min_calls=MIN_CALLS, see=TASK5)


def test_two_conversations():
    """sim_runs.jsonl holds the two conversations, within the turn cap"""
    tickets, max_turns = live_settings()
    sims = committed_sims()
    got = [s.get("ticket_id") for s in sims]
    expect(got == list(tickets),
           f"The committed {SIM_RUNS} holds the conversations {got}, but live.py runs "
           f"{list(tickets)}, in that order. (A run that stopped partway leaves only the "
           f"conversations that finished.) {RUN_IT}", see=TASK5)
    for sim in sims:
        turns, stop = sim.get("turns"), sim.get("stop")
        expect(isinstance(turns, list) and 1 <= len(turns) <= max_turns and stop in STOPS,
               f"{sim['ticket_id']}'s conversation in {SIM_RUNS} has "
               f"{len(turns) if isinstance(turns, list) else turns!r} turn(s) and stop {stop!r}: it "
               f"should have 1 to {max_turns} turns, and stop with one of {STOPS}. {RUN_IT}", see=TASK5)
        calls = sim.get("calls")
        expect(isinstance(calls, list) and calls and all(c.get("role") in ("agent", "customer") for c in calls),
               f"{sim['ticket_id']}'s conversation has no model calls with a role: simulate() should "
               f"give back every call, {{\"role\": \"agent\" or \"customer\", ...usage}}. {RUN_IT}",
               see=MULTI)


def test_records_agree():
    """sim_runs.jsonl's calls are live_run.json's, in order, with the same models and tokens"""
    record = expect_live_run("agents-evals", min_calls=MIN_CALLS, see=TASK5)
    sims = committed_sims()
    ours = [c for sim in sims for c in sim.get("calls") or []]
    theirs = chats(record)
    expect(len(ours) == len(theirs),
           f"Your {SIM_RUNS} lists {len(ours)} model call(s), but live_run.json recorded "
           f"{len(theirs)} successful chat call(s). Both files must come from the same run: commit "
           "the pair that `uv run course live agents-evals` left together." + " " + RUN_IT, see=TASK5)
    for n, (mine, seen) in enumerate(zip(ours, theirs), start=1):
        usage = seen.get("usage") or {}
        same_model = mine.get("model") == seen.get("model")
        same_tokens = usage.get("prompt_tokens") is None or mine.get("prompt_tokens") == usage.get("prompt_tokens")
        expect(same_model and same_tokens,
               f"Call {n} in {SIM_RUNS} ({mine.get('role')}: {mine.get('model')}, "
               f"{mine.get('prompt_tokens')} prompt tokens) isn't call {n} of live_run.json "
               f"({seen.get('model')}, {usage.get('prompt_tokens')} prompt tokens). Both files must "
               "come from the same run, and simulate() must list its calls in the order it made "
               f"them. {RUN_IT}", see=MULTI)
    k, at = 0, 0
    for sim in sims:
        k = 0
        for mine in sim.get("calls") or []:
            seen = theirs[at]
            at += 1
            if mine.get("role") != "customer":
                continue
            k += 1
            expect(seen.get("message_count") == 2 * k,
                   f"The customer's call {k} in {sim['ticket_id']}'s conversation sent "
                   f"{seen.get('message_count')} messages, but it should send {2 * k}: the system "
                   "prompt and the agent's first reply, then two more each turn. Build them with "
                   f"customer_messages(). {RUN_IT}", see=MULTI)
