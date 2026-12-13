"""Run it on a real model"""

import re

from _checks import ENV, TASK6

from course.testing import expect, expect_env_not_tracked, expect_live_run, expect_no_keys_committed

DEV_SIZE = 15  # one model call per dev question
CITED = re.compile(r"[a-z][a-z0-9-]*#\d+")


def test_no_key_is_committed():
    """no .env file and no key is committed"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(paths=["work/llm-evals"], see=ENV)


def test_live_run_is_committed():
    """live_run.json is committed, with an answer from a real model for each dev question"""
    expect_live_run("llm-evals", min_calls=DEV_SIZE, see=TASK6)


def test_live_run_graded_the_bot():
    """the live run asked the Q&A bot's questions: answers that cite chunks, or "I don't know\""""
    record = expect_live_run("llm-evals", min_calls=DEV_SIZE, see=TASK6)
    ok = [c for c in record["calls"] if c.get("status") == 200]
    chats = [c for c in ok if str(c.get("path", "")).endswith("/chat/completions")]
    expect(len(chats) >= DEV_SIZE,
           f"Your live run has {len(chats)} successful chat call(s), and grading the {DEV_SIZE} dev "
           "questions makes one each. Run `uv run course live llm-evals` again (finish Task 5 "
           "first), and commit the new live_run.json.", see=TASK6)
    bot_shaped = [c for c in chats if c.get("message_count") == 2]
    expect(len(bot_shaped) >= DEV_SIZE,
           f"Only {len(bot_shaped)} of the live run's calls look like the bot's (a system prompt and "
           "one user message, so message_count 2). The live run should run evals.py, which asks "
           "the bot each dev question: run `uv run course live llm-evals` again.", see=TASK6)
    previews = [str(c.get("reply_preview") or "") for c in bot_shaped]
    answered = [p for p in previews if CITED.search(p) or "know" in p.lower()]
    expect(len(answered) * 2 >= len(previews),
           f"Only {len(answered)} of the live run's {len(previews)} answers cite a chunk, like "
           "[git-undo#8], or say \"I don't know\". The first was: "
           f"{previews[0][:120]!r}. Read Real models: some small models ignore the system prompt. "
           "Try another model, run it again, and commit the new live_run.json.", see=TASK6)
