"""Run it on a real model"""

import json

from _checks import ENV, TASK6, expect, fail, short

from course.testing import (expect_env_not_tracked, expect_live_run, expect_no_keys_committed,
                            fake_model_names, git, git_ok)

SLUG = "agents-operations"
TRACES = f"work/{SLUG}/traces.jsonl"
MIN_CALLS = 4  # T-105 and T-104 take 3 or 4 calls each on most models; T-101 takes 1
MARGIN = 0.05  # tokens in the trace and in the record should agree to within 5%
TICKETS = ["T-105", "T-104", "T-101"]


def chats(record):
    return [c for c in record["calls"]
            if c.get("status") == 200 and str(c.get("path", "")).endswith("/chat/completions")]


def committed_traces():
    if not git_ok("cat-file", "-e", f"HEAD:{TRACES}"):
        fail(f"{TRACES} isn't committed. The live run writes it beside live_run.json: commit both, "
             f"`git add work/{SLUG}`, then check again.", see=TASK6)
    spans = []
    for n, line in enumerate(git("show", f"HEAD:{TRACES}").splitlines(), 1):
        if line.strip():
            try:
                spans.append(json.loads(line))
            except ValueError:
                fail(f"Line {n} of the committed traces.jsonl isn't JSON. Run `uv run course live "
                     f"{SLUG}` again and commit both files.", see=TASK6)
    return [s for s in spans if isinstance(s, dict)]


def attributes(span):
    return span.get("attributes") or {}


def chat_spans(spans):
    return [s for s in spans if attributes(s).get("gen_ai.operation.name") == "chat"
            and s.get("status") != "ERROR"]


def test_no_key_is_committed():
    """no .env file and no key is committed"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(paths=[f"work/{SLUG}"], see=ENV)


def test_live_run_is_committed():
    """live_run.json is committed, from a run on a real model"""
    record = expect_live_run(SLUG, min_calls=MIN_CALLS, see=TASK6)
    answered = chats(record)
    expect(len(answered) >= MIN_CALLS,
           f"Your live run has {len(answered)} answered chat call(s); three tickets should make at "
           f"least {MIN_CALLS}. Read live.py's output: did a ticket stop with an error?", see=TASK6)


def test_the_trace_matches_the_record():
    """traces.jsonl holds the same model calls as live_run.json"""
    record = expect_live_run(SLUG, min_calls=MIN_CALLS, see=TASK6)
    found = chat_spans(committed_traces())
    fakes = fake_model_names()
    faked = sorted({str(attributes(s).get("gen_ai.response.model")) for s in found
                    if attributes(s).get("gen_ai.response.model") in fakes})
    expect(not faked,
           f"The committed traces.jsonl is from a run on the fake model ({', '.join(faked)}), not "
           f"your live run. `uv run course live {SLUG}` writes a fresh one: run it, then commit "
           "both files together.", see=TASK6)
    calls = chats(record)
    expect(len(found) == len(calls),
           f"live_run.json has {len(calls)} answered chat call(s), but traces.jsonl has {len(found)} "
           "chat span(s). They come from the same run only if you commit both files after the same "
           f"`uv run course live {SLUG}`: run it again, then `git add work/{SLUG}` and commit.",
           see=TASK6)
    for call, span in zip(calls, found):
        model = attributes(span).get("gen_ai.response.model")
        expect(model == call.get("model"),
               f"A chat span says the model was {model!r}, but the record says {call.get('model')!r}: "
               "the span's gen_ai.response.model comes from the reply's \"model\".", see=TASK6)
        sent = (call.get("usage") or {}).get("prompt_tokens")
        traced = attributes(span).get("gen_ai.usage.input_tokens")
        if sent is not None:
            expect(isinstance(traced, int) and abs(traced - sent) <= MARGIN * sent,
                   f"A chat span says {traced!r} input tokens, but the record says {sent}: both come "
                   "from the reply's usage.prompt_tokens. Commit the traces.jsonl of the same run.",
                   see=TASK6)


def test_the_tiny_budget_stopped_its_run():
    """the three runs are in the trace, and the one with the tiny budget stopped after one call"""
    expect_live_run(SLUG, min_calls=MIN_CALLS, see=TASK6)
    roots = [s for s in committed_traces() if s.get("parent_id") is None]
    agents = [r for r in roots if attributes(r).get("gen_ai.operation.name") == "invoke_agent"]
    tickets = [attributes(r).get("desk.ticket_id") for r in agents]
    expect(tickets == TICKETS,
           f"The committed traces.jsonl has invoke_agent runs for {tickets}; live.py runs {TICKETS}, "
           "in that order, into a fresh file. Run `uv run course live agents-operations` again and "
           "commit both files.", see=TASK6)
    tiny = attributes(agents[-1])
    expect(tiny.get("desk.stopped") == "budget" and tiny.get("desk.calls") == 1,
           f"T-101's run, with a budget of 100 tokens, has desk.stopped {tiny.get('desk.stopped')!r} "
           f"and desk.calls {tiny.get('desk.calls')!r}; expected 'budget' after 1 call: every "
           "model's first call uses more than 100 tokens, so the budget must stop the second. "
           "(If live.py says T-101 used no tool at all, your model answered without one: small "
           "models do. Try a bigger one, or run it again.)",
           see=TASK6)
    for root in agents[:2]:
        a = attributes(root)
        expect(a.get("desk.stopped") != "budget",
               f"{a.get('desk.ticket_id')}'s run stopped on its budget of 30,000 tokens: "
               f"{short(a)}. A real model may wander, but not that far on an easy ticket: read "
               "live.py's output for what it did.", see=TASK6)
