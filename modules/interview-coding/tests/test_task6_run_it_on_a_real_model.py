"""Run it on a real model"""

from _checks import TASK6, expected_preview_text, reply_matches_preview, stream_lines

from course.testing import (
    expect, expect_env_not_tracked, expect_live_run, expect_no_keys_committed, fail, slug,
)

MIN_CALLS = 3  # live.py always asks all three questions


def test_env_stays_out_of_git():
    """no .env file, and no API key, is tracked by Git"""
    expect_env_not_tracked(see=TASK6)
    expect_no_keys_committed(see=TASK6, paths=[f"work/{slug()}"])


def test_streams_jsonl_has_one_line_per_attempt_and_a_tool_call():
    """streams.jsonl has at least one line per question, and the tool-call question got a tool.

    A retried question gets more than one line."""
    lines = stream_lines(see=TASK6)
    if len(lines) < 3:
        fail(f"work/{slug()}/streams.jsonl has {len(lines)} line(s), but live.py always asks "
             "all three questions. Run `uv run course live interview-coding` again.", see=TASK6)
    with_tools = [line for line in lines if line.get("tool_calls")]
    expect(len(with_tools) >= 1, "None of streams.jsonl's lines has a tool call, but one "
           "question always asks the model to use get_time. Was this file edited by hand?",
           see=TASK6)


def test_a_successful_call_s_ttft_is_measured_before_it_finished():
    """time to first token, where it's recorded, is always before the call as a whole finished"""
    lines = stream_lines(see=TASK6)
    timed = [line for line in lines if line.get("ttft") is not None and line.get("seconds")]
    expect(len(timed) >= 1, "None of streams.jsonl's lines has a measured ttft, but a successful "
           "streamed call always does.", see=TASK6)
    expect(any(line["ttft"] < line["seconds"] for line in timed),
           "No line has ttft < seconds: the time to the first token should always come before "
           "the call finished, not after.", see=TASK6)


def test_live_run_is_committed_and_real():
    """live_run.json is committed, from a real model, with at least 3 successful calls"""
    expect_live_run(min_calls=MIN_CALLS, see=TASK6)


def test_live_run_matches_streams_jsonl():
    """every call in live_run.json is a streams.jsonl line whose assembled reply starts with it"""
    record = expect_live_run(min_calls=MIN_CALLS, see=TASK6)
    calls = record["calls"]
    lines = stream_lines(see=TASK6)
    expect(len(calls) == len(lines),
           f"work/{slug()}/live_run.json has {len(calls)} call(s), but streams.jsonl has "
           f"{len(lines)} line(s). They should be the same run: run "
           "`uv run course live interview-coding` once, then commit both files from it.",
           see=TASK6)
    record_models = sorted({c["model"] for c in calls if c.get("model")})
    stream_models = sorted({line["model"] for line in lines if line.get("model")})
    expect(record_models == stream_models,
           f"live_run.json's calls name model(s) {record_models}, but streams.jsonl's lines "
           f"name {stream_models}. Commit live_run.json and streams.jsonl from the same run.",
           see=TASK6)
    for n, (call, line) in enumerate(zip(calls, lines), 1):
        preview = call.get("reply_preview") or ""
        text = expected_preview_text(line)
        expect(reply_matches_preview(text, preview),
               f"live_run.json's call {n} has reply_preview {preview[:80]!r}, which isn't the "
               f"start of streams.jsonl's matching line ({text[:80]!r}). Commit live_run.json "
               "and streams.jsonl from the same run, unedited.", see=TASK6)
