"""Run it on a real model"""

from _checks import ENV, TASK5

from course.testing import expect_env_not_tracked, expect_live_run, expect_no_keys_committed, fail

SLUG = "llm-api"
RUN_IT = f"uv run course live {SLUG}"
QUESTIONS = 3  # live.py asks three questions, one of them streamed


def is_chat(call):
    return str(call.get("path", "")).endswith("/chat/completions")


def is_embeddings(call):
    return str(call.get("path", "")).endswith("/embeddings")


def test_env_stays_out_of_git():
    """no .env file, and no API key, is tracked by Git"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(see=ENV, paths=[f"work/{SLUG}"])


def test_live_run_is_committed():
    """live_run.json is committed: your API ran on a real model"""
    expect_live_run(SLUG, min_calls=QUESTIONS, see=TASK5)


def test_live_run_answered_every_question():
    """the real model answered all three questions, from the lessons, through your API"""
    record = expect_live_run(SLUG, min_calls=QUESTIONS, see=TASK5)
    calls = record["calls"]
    chats = [call for call in calls if is_chat(call)]
    answered = [call for call in chats if call.get("status") == 200]
    if not any(is_embeddings(call) and call.get("status") == 200 for call in calls):
        fail("Your live run has no embeddings request answered with 200: the questions should be "
             "embedded by your provider, through LLM_EMBED_MODEL in the course folder's .env "
             "(gemini-embedding-001 on Gemini, nomic-embed-text on Ollama). Set it, run "
             f"`{RUN_IT}` again, and commit the new live_run.json.", see=TASK5)
    if len(answered) < QUESTIONS:
        failed = sorted({str(call.get("status")) for call in chats if call.get("status") != 200})
        why = (f" The others got {', '.join(failed)}: 429 is the free tier's rate limit (wait a "
               "minute and run it again, or until tomorrow if its message says \"per day\"), 401 or 403 your key, 404 the model's name."
               if failed else " Did the run stop early? Read what it printed.")
        fail(f"Your live run has {len(answered)} answered request(s) to /chat/completions, and "
             f"live.py asks {QUESTIONS} questions.{why} Run `{RUN_IT}` again, and commit the new "
             "live_run.json.", see=TASK5)
    if not any((call.get("message_count") or 0) == 2 for call in answered):
        fail("No answered request in your live run looks like the assistant's: a system message "
             "and one user message with the chunks. Keep live.py and assistant.py as the starter "
             f"has them, run `{RUN_IT}` again, and commit the new live_run.json.", see=TASK5)
    sized = [call["usage"]["prompt_tokens"] for call in answered
             if isinstance(call.get("usage"), dict) and isinstance(call["usage"].get("prompt_tokens"), int)]
    if sized and max(sized) < 200:
        fail(f"The prompts in your live run were at most {max(sized)} tokens. A question with its "
             "4 chunks is several hundred: did the chunks reach the model? Keep assistant.py as "
             f"the starter has it, run `{RUN_IT}` again, and commit the new live_run.json.",
             see=TASK5)
