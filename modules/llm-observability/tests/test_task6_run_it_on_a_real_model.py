"""Run it on a real model"""

import json

from _checks import ENV, TASK6, expect, fail

from course.testing import (expect_env_not_tracked, expect_live_run, expect_no_keys_committed,
                            fake_model_names, git, git_ok)

SLUG = "llm-observability"
TRACES = f"work/{SLUG}/traces.jsonl"
MIN_ANSWERS = 3  # of the five questions, at least three should reach the model
MARGIN = 0.05  # tokens in the trace and in the record should agree to within 5%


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
    return spans


def chat_spans(spans):
    return [s for s in spans if isinstance(s, dict)
            and (s.get("attributes") or {}).get("gen_ai.operation.name") == "chat"
            and s.get("status") != "ERROR"]


def test_no_key_is_committed():
    """no .env file and no key is committed"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(paths=[f"work/{SLUG}"], see=ENV)


def test_live_run_is_committed():
    """live_run.json is committed, from a run on a real model"""
    record = expect_live_run(SLUG, min_calls=MIN_ANSWERS, see=TASK6)
    answered = chats(record)
    expect(len(answered) >= MIN_ANSWERS,
           f"Your live run has {len(answered)} answered chat call(s); at least {MIN_ANSWERS} of the "
           "five questions should reach the model. If the others said \"I don't know\", your "
           "embedding model scores lower than the fake's: see Real models for "
           "ASSISTANT_MIN_SCORE, then run it again.", see=TASK6)


def test_the_trace_matches_the_record():
    """traces.jsonl holds the same model calls as live_run.json"""
    record = expect_live_run(SLUG, min_calls=MIN_ANSWERS, see=TASK6)
    spans = committed_traces()
    found = chat_spans(spans)
    fakes = fake_model_names()
    faked = sorted({str((s.get("attributes") or {}).get("gen_ai.response.model")) for s in found
                    if (s.get("attributes") or {}).get("gen_ai.response.model") in fakes})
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
        attributes = span.get("attributes") or {}
        model = attributes.get("gen_ai.response.model")
        expect(model == call.get("model"),
               f"A chat span says the model was {model!r}, but the record says {call.get('model')!r}: "
               "the span's gen_ai.response.model comes from the reply's \"model\".", see=TASK6)
        sent = (call.get("usage") or {}).get("prompt_tokens")
        traced = attributes.get("gen_ai.usage.input_tokens")
        if sent is not None:
            expect(isinstance(traced, int) and abs(traced - sent) <= MARGIN * sent,
                   f"A chat span says {traced!r} input tokens, but the record says {sent}: both come "
                   "from the reply's usage.prompt_tokens. Commit the traces.jsonl of the same run.",
                   see=TASK6)
