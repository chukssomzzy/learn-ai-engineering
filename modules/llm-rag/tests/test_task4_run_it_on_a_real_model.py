"""Run it on a real model"""

from _checks import ENV, TASK4

from course.testing import expect_env_not_tracked, expect_live_run, expect_no_keys_committed, fail

SLUG = "llm-rag"
QUESTIONS = 3  # ask.py asks three questions: one model call each
MIN_PROMPT_TOKENS = 200  # a question alone is about 10 tokens; with 4 chunks, near 1,000


def test_env_stays_out_of_git():
    """no .env file, and no API key, is tracked by Git"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(see=ENV, paths=[f"work/{SLUG}"])


def test_live_run_is_committed():
    """live_run.json, committed, records your bot's answers from a real model"""
    expect_live_run(SLUG, min_calls=QUESTIONS, see=TASK4)


def test_live_run_sent_the_chunks():
    """each question went to the model with its chunks in the prompt"""
    record = expect_live_run(SLUG, min_calls=QUESTIONS, see=TASK4)
    ok = [call for call in record["calls"] if call.get("status") == 200]
    other = [call.get("path") for call in ok if not str(call.get("path")).endswith("/chat/completions")]
    if other:
        fail(f"Your live run called {other[0]}, but ask.py only asks the model questions, at "
             "/chat/completions. Keep ask.py as the starter has it, run `uv run course live "
             "llm-rag` again, and commit the new live_run.json.", see=TASK4)
    counted = [call["usage"]["prompt_tokens"] for call in ok
               if isinstance(call.get("usage"), dict)
               and isinstance(call["usage"].get("prompt_tokens"), int)]
    if counted and max(counted) < MIN_PROMPT_TOKENS:
        fail(f"In your live run, the biggest prompt was {max(counted)} tokens, but a question with "
             f"4 chunks of lessons is several hundred. It looks like the chunks never reached the "
             "model. Does ask() send build_messages(question, chunks)? Fix it, run "
             "`uv run course live llm-rag` again, and commit the new live_run.json.", see=TASK4)
