"""Run it on a real model"""

import json

from _checks import SLUG, TASK5, committed_text, reply_matches_preview, transcript_lines

from course.testing import (
    expect, expect_env_not_tracked, expect_live_run, expect_no_keys_committed, fail, slug,
)

MIN_CALLS = 2  # a design review: one call to score the sections and ask, one to score the answers


def transcript():
    return transcript_lines(see=TASK5)


def test_env_stays_out_of_git():
    """no .env file, and no API key, is tracked by Git"""
    expect_env_not_tracked(see=TASK5)
    expect_no_keys_committed(see=TASK5, paths=[f"work/{slug()}"])


def test_the_run_is_a_finished_design_review():
    """review.jsonl is a finished design review, not another kind of interview"""
    lines = transcript()
    if not lines:
        fail(f"work/{SLUG}/review.jsonl is empty. Run `uv run course live interview-design` "
             "again.", see=TASK5)
    start, end = lines[0], lines[-1]
    expect(start.get("role") == "meta" and start.get("kind") == "start",
           f"work/{SLUG}/review.jsonl's first line isn't the interviewer's own start record. "
           "Don't hand-edit the transcript: commit the file interviewer.py wrote.", see=TASK5)
    expect(start.get("mode") == "review",
           f"review.jsonl records a {start.get('mode')!r} interview, not a design review. "
           "Task 5's live command runs `interviewer.py review`: run "
           "`uv run course live interview-design`.", see=TASK5)
    expect(end.get("role") == "meta" and end.get("kind") == "end" and end.get("stopped") is None,
           f"review.jsonl's run didn't finish (stopped: {end.get('stopped')!r}). Run it again, "
           "answer the three follow-ups, and commit the finished transcript.", see=TASK5)


def test_live_run_is_committed_and_real():
    """live_run.json is committed, from a real model, with at least 2 successful calls"""
    expect_live_run(min_calls=MIN_CALLS, see=TASK5)


def test_transcript_matches_the_live_record():
    """every call in live_run.json is a transcript line whose text starts with its preview"""
    record = expect_live_run(min_calls=MIN_CALLS, see=TASK5)
    calls = record["calls"]
    model_lines = [t for t in transcript()
                   if t.get("role") == "interviewer" and t.get("call") is not None]
    expect(len(model_lines) == len(calls),
           f"work/{SLUG}/live_run.json has {len(calls)} call(s), but review.jsonl has "
           f"{len(model_lines)} interviewer line(s) with a call number. They should be the same "
           "run: run `uv run course live interview-design` once, then commit both files from it.",
           see=TASK5)
    record_models = sorted({c["model"] for c in calls if c.get("model")})
    transcript_models = sorted({t["model"] for t in model_lines if t.get("model")})
    expect(record_models == transcript_models,
           f"live_run.json's calls name model(s) {record_models}, but review.jsonl's name "
           f"{transcript_models}. Commit live_run.json and review.jsonl from the SAME run.",
           see=TASK5)
    for n, (call, line) in enumerate(zip(calls, model_lines), 1):
        preview = call.get("reply_preview") or ""
        text = line.get("text") or ""
        expect(reply_matches_preview(text, preview),
               f"live_run.json's call {n} has reply_preview {preview[:80]!r}, which isn't the "
               f"start of review.jsonl's matching line ({text[:80]!r}). Commit live_run.json "
               "and review.jsonl from the same run, unedited.", see=TASK5)


def test_review_json_is_committed_and_shaped():
    """review.json (--json-out) is committed, with the fields interviewer.py writes"""
    rel = f"work/{SLUG}/review.json"
    text = committed_text(rel)
    if text is None:
        fail(f"{rel} isn't committed yet. Run `uv run course live interview-design`, which "
             "writes it, then commit it.", see=TASK5)
    try:
        data = json.loads(text)
    except ValueError:
        fail(f"The committed {rel} isn't valid JSON. Run the live command again and commit the "
             "new file.", see=TASK5)
    expect(isinstance(data, dict) and {"follow_ups", "model"} <= set(data),
           f"The committed {rel} doesn't look like interviewer.py's own output ({data!r}). "
           "Don't hand-edit it: commit the file the live command wrote.", see=TASK5)
    ups = data.get("follow_ups")
    expect(isinstance(ups, list) and len(ups) == 3,
           f"work/{SLUG}/review.json's follow_ups has {len(ups) if isinstance(ups, list) else 0} "
           "entries, not the 3 the helper always asks (filled up from the rubric's own "
           "fallback_follow_ups if the model gave fewer).", see=TASK5)


def test_review_json_matches_the_transcript():
    """review.json's model and follow-up questions match review.jsonl's own run"""
    rel = f"work/{SLUG}/review.json"
    text = committed_text(rel)
    if text is None:
        fail(f"{rel} isn't committed yet. Run `uv run course live interview-design`, which "
             "writes it, then commit it.", see=TASK5)
    try:
        data = json.loads(text)
    except ValueError:
        fail(f"The committed {rel} isn't valid JSON. Run the live command again and commit the "
             "new file.", see=TASK5)
    lines = transcript()
    model_lines = [t for t in lines if t.get("role") == "interviewer" and t.get("call") is not None]
    transcript_models = {t["model"] for t in model_lines if t.get("model")}
    expect(data.get("model") in transcript_models,
           f"work/{SLUG}/review.json names model {data.get('model')!r}, which isn't among "
           f"review.jsonl's own model(s) ({sorted(transcript_models)}). Commit review.json and "
           "review.jsonl from the same run.", see=TASK5)
    asked = {t.get("text") for t in lines if t.get("kind") == "follow_up"}
    ups = data.get("follow_ups") or []
    answered = {u.get("question") for u in ups if isinstance(u, dict)}
    expect(answered <= asked,
           f"work/{SLUG}/review.json's follow-up question(s) don't match what review.jsonl "
           "actually asked. Commit review.json and review.jsonl from the same run, unedited.",
           see=TASK5)
