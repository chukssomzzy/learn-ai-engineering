"""Run it on a real model"""

from _checks import SLUG, TASK5, reply_matches_preview, transcript_lines

from course.testing import (
    expect, expect_env_not_tracked, expect_live_run, expect_no_keys_committed, fail, slug,
)

MIN_CALLS = 4  # a recruiter screen's whole interview: opening, two questions, feedback


def transcript():
    return transcript_lines(see=TASK5)


def test_env_stays_out_of_git():
    """no .env file, and no API key, is tracked by Git"""
    expect_env_not_tracked(see=TASK5)
    expect_no_keys_committed(see=TASK5, paths=[f"work/{slug()}"])


def test_the_run_is_a_finished_recruiter_screen():
    """screen.jsonl is a finished recruiter screen, not another kind of interview"""
    lines = transcript()
    if not lines:
        fail(f"work/{SLUG}/screen.jsonl is empty. Run `uv run course live interview-loop` again.",
             see=TASK5)
    start, end = lines[0], lines[-1]
    expect(start.get("role") == "meta" and start.get("kind") == "start",
           f"work/{SLUG}/screen.jsonl's first line isn't the interviewer's own start record. "
           "Don't hand-edit the transcript: commit the file interviewer.py wrote.", see=TASK5)
    expect(start.get("mode") == "recruiter",
           f"screen.jsonl records a {start.get('mode')!r} interview, not a recruiter screen. "
           "Task 5's live command runs `interviewer.py recruiter`: run "
           "`uv run course live interview-loop`.", see=TASK5)
    expect(end.get("role") == "meta" and end.get("kind") == "end" and end.get("stopped") is None,
           f"screen.jsonl's run didn't finish (stopped: {end.get('stopped')!r}). Run it again, "
           "answer all three questions, and commit the finished transcript.", see=TASK5)


def test_live_run_is_committed_and_real():
    """live_run.json is committed, from a real model, with at least 4 successful calls"""
    expect_live_run(min_calls=MIN_CALLS, see=TASK5)


def test_transcript_matches_the_live_record():
    """every call in live_run.json is a transcript line whose text starts with its preview"""
    record = expect_live_run(min_calls=MIN_CALLS, see=TASK5)
    calls = record["calls"]
    model_lines = [t for t in transcript()
                   if t.get("role") == "interviewer" and t.get("call") is not None]
    expect(len(model_lines) == len(calls),
           f"work/{SLUG}/live_run.json has {len(calls)} call(s), but screen.jsonl has "
           f"{len(model_lines)} interviewer line(s) with a call number. They should be the same "
           "run: run `uv run course live interview-loop` once, then commit both files from it.",
           see=TASK5)
    record_models = sorted({c["model"] for c in calls if c.get("model")})
    transcript_models = sorted({t["model"] for t in model_lines if t.get("model")})
    expect(record_models == transcript_models,
           f"live_run.json's calls name model(s) {record_models}, but screen.jsonl's name "
           f"{transcript_models}. Commit live_run.json and screen.jsonl from the SAME run.",
           see=TASK5)
    for n, (call, line) in enumerate(zip(calls, model_lines), 1):
        preview = call.get("reply_preview") or ""
        text = line.get("text") or ""
        expect(reply_matches_preview(text, preview),
               f"live_run.json's call {n} has reply_preview {preview[:80]!r}, which isn't the "
               f"start of screen.jsonl's matching line ({text[:80]!r}). Commit live_run.json and "
               "screen.jsonl from the same run, unedited.", see=TASK5)
