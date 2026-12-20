"""Run it on a real model"""

from _checks import ENV, TASK6, WEAKEST

from course.testing import expect, expect_env_not_tracked, expect_live_run, expect_no_keys_committed


def test_no_key_is_committed():
    """no .env file and no key is committed"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(paths=["work/llm-finetune-data"], see=ENV)


def test_live_run_is_committed():
    """live_run.json is committed, with an answer from a real model for each weakest lesson"""
    expect_live_run("llm-finetune-data", min_calls=WEAKEST, see=TASK6)


def test_live_run_asked_for_questions():
    """the live run asked for new questions: one user message each, and JSON replies"""
    record = expect_live_run("llm-finetune-data", min_calls=WEAKEST, see=TASK6)
    ok = [c for c in record["calls"] if c.get("status") == 200]
    chats = [c for c in ok if str(c.get("path", "")).endswith("/chat/completions")]
    expect(len(chats) >= WEAKEST,
           f"Your live run has {len(chats)} successful chat call(s), and generating for the "
           f"{WEAKEST} weakest lessons makes one each. Finish Task 4, run "
           "`uv run course live llm-finetune-data` again, and commit the new live_run.json.",
           see=TASK6)
    asked = [c for c in chats if c.get("message_count") == 1]
    expect(len(asked) >= WEAKEST,
           f"Only {len(asked)} of the live run's calls look like generate()'s (one user message, "
           "so message_count 1). The live run should run prepare.py --live, which asks for new "
           "questions for each weakest lesson: run `uv run course live llm-finetune-data` "
           "again.", see=TASK6)
    previews = [str(c.get("reply_preview") or "") for c in asked]
    json_like = [p for p in previews if "question" in p.lower() and "{" in p]
    expect(len(json_like) * 2 >= len(previews),
           f"Only {len(json_like)} of the live run's {len(previews)} replies look like the JSON "
           f"asked for. The first began: {previews[0][:120]!r}. Read Real models: some small "
           "models ignore the shape they're asked for. Try another model, run it again, and "
           "commit the new live_run.json.", see=TASK6)
