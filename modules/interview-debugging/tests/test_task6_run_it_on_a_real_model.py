"""Run it on a real model"""

from _checks import TASK6, reply_matches_preview, run_jsonl_lines

from course.testing import expect, expect_env_not_tracked, expect_live_run, expect_no_keys_committed, fail, slug

OPTIONAL = False
MIN_CALLS = 3  # 3 questions, at least one model call each; a real model's own count can vary


def test_env_stays_out_of_git():
    """no .env file, and no API key, is tracked by Git"""
    expect_env_not_tracked(see=TASK6)
    expect_no_keys_committed(see=TASK6, paths=[f"work/{slug()}"])


def test_the_agent_finished_every_question_within_its_step_limit():
    """run.jsonl shows all 3 questions finishing, none of them hitting the step limit"""
    lines = run_jsonl_lines()
    if not lines:
        fail(f"work/{slug()}/run.jsonl is empty. Run `uv run course live {slug()}` again.",
             see=TASK6)
    answers = [t for t in lines if t.get("role") == "meta" and t.get("kind") == "answer"]
    expect(len(answers) == 3,
           f"run.jsonl has {len(answers)} finished question(s), and this task needs all 3. Don't "
           f"hand-edit the file: commit the one `uv run course live {slug()}` wrote.", see=TASK6)
    stuck = [a for a in answers if a.get("stopped") == "step_limit"]
    expect(not stuck,
           "run.jsonl shows a question that hit the agent's step limit instead of finishing: "
           "the bugs in Tasks 1-5 aren't all fixed yet (the repeated-tool-call loop in "
           "particular -- though a step-limit spike can also mean the model varied its "
           "arguments each time, so the exact-repeat it was looking for never showed up). Fix "
           f"desk/ until a local run of live.py finishes every question, then run "
           f"`uv run course live {slug()}` again.", see=TASK6)


def test_live_run_is_committed_and_real():
    """live_run.json is committed, from a real model, with at least 3 successful calls"""
    expect_live_run(min_calls=MIN_CALLS, see=TASK6)


def test_run_jsonl_matches_the_live_record():
    """every call in live_run.json is a run.jsonl line whose text starts with its preview"""
    record = expect_live_run(min_calls=MIN_CALLS, see=TASK6)
    calls = record["calls"]
    lines = run_jsonl_lines()
    model_lines = [t for t in lines if t.get("role") == "assistant" and t.get("call") is not None]
    expect(len(model_lines) == len(calls),
           f"work/{slug()}/live_run.json has {len(calls)} call(s), but run.jsonl has "
           f"{len(model_lines)} assistant line(s) with a call number. They should be the same "
           f"run: run `uv run course live {slug()}` once, then commit both files from it.",
           see=TASK6)
    for n, (call, line) in enumerate(zip(calls, model_lines), 1):
        preview = call.get("reply_preview") or ""
        text = line.get("text") or ""
        expect(reply_matches_preview(text, preview),
               f"live_run.json's call {n} has reply_preview {preview[:80]!r}, which isn't the "
               f"start of run.jsonl's matching line ({text[:80]!r}). Commit live_run.json and "
               "run.jsonl from the SAME run, unedited.", see=TASK6)
