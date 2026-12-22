"""Run it on a real model"""

import re

from _checks import ENV, SLUG, TASK6, committed_json

from course.testing import (
    FriendlyFailure, expect_env_not_tracked, expect_live_run, expect_no_keys_committed, fail,
)

MAX_CHATS = 6  # pass 1 (4 questions), the stream, and one spare
RUN_IT = f"uv run course live {SLUG}"
AGAIN = f"Run `{RUN_IT}` again and commit both files: git add work/{SLUG}/live_run.json work/{SLUG}/live_results.json"
ONE_VECTOR = re.compile(r"^1 vector of ")


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def is_chat(call):
    return str(call.get("path", "")).endswith("/chat/completions")


def is_question_embedding(call):
    """An embeddings request for one text (a question), that got an answer."""
    return (str(call.get("path", "")).endswith("/embeddings") and call.get("status") == 200
            and bool(ONE_VECTOR.match(str(call.get("reply_preview") or ""))))


def test_env_stays_out_of_git():
    """no .env file, and no API key, is tracked by Git"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(see=ENV, paths=[f"work/{SLUG}"])


def test_live_run_is_committed():
    """live_run.json, committed, records a run on a real model"""
    expect_live_run(SLUG, min_calls=2, see=TASK6)


def test_second_pass_made_no_model_calls():
    """the second pass came from the cache: no chat call after its first question"""
    record = expect_live_run(SLUG, min_calls=2, see=TASK6)
    calls = record["calls"]
    answered = [c for c in calls if is_chat(c) and c.get("status") == 200]
    if not answered:
        fail(f"Your live run has no answered chat call. {AGAIN}", see=TASK6)
    if len(answered) > MAX_CHATS:
        fail(f"Your live run made {len(answered)} answered chat calls, but it needs at most "
             f"{MAX_CHATS}: 4 questions, then one streamed answer, and the second pass from the "
             f"cache. Is the second pass asking the model again? {AGAIN}", see=TASK6)
    questions = [i for i, c in enumerate(calls) if is_question_embedding(c)]
    if len(questions) < 9:
        fail(f"Your live run embedded {len(questions)} question(s), but it asks 4 questions, "
             "streams one, then asks the 4 again: 9 in all. Did it stop early? Read its output. "
             f"{AGAIN}", see=TASK6)
    last_pass = questions[-4]
    late = [c for c in calls[last_pass:] if is_chat(c)]
    if late:
        fail(f"The second pass of your live run made {len(late)} chat call(s): it should come "
             "from the cache, with no model call at all. Does ask() get the cache "
             f"(cache=cache), and is cacheable() True for a whole answer? {AGAIN}", see=TASK6)


def test_results_are_committed():
    """live_results.json, committed, shows both passes and the time to first token"""
    rel = f"work/{SLUG}/live_results.json"
    data = committed_json(rel)
    if data is None:
        fail(f"{rel} isn't committed. The live run writes it next to live_run.json: commit them "
             f"together, git add work/{SLUG}/live_run.json {rel}.", see=TASK6)
    if data is ValueError or not isinstance(data, dict) or not all(
            isinstance(data.get(k), dict) for k in ("first_pass", "second_pass", "stream")):
        fail(f"The committed {rel} isn't what live() writes. {AGAIN}", see=TASK6)
    first, second, stream = data["first_pass"], data["second_pass"], data["stream"]
    if first.get("model_calls") == 0:
        scores = first.get("top_scores")
        fail(f"In your live run, the first pass made no model call: every question got \"I don't "
             f"know\" because its best chunk scored under ASSISTANT_MIN_SCORE (the top scores were "
             f"{scores}). Each embedding model scores differently: put ASSISTANT_MIN_SCORE for "
             "your provider in the .env at the top of the course folder (see Task 6), then "
             f"{AGAIN[0].lower() + AGAIN[1:]}", see=TASK6)
    if second.get("model_calls") != 0:
        fail(f"In {rel}, the second pass made {second.get('model_calls')} model call(s): it should "
             f"make none, every answer from the cache. {AGAIN}", see=TASK6)
    if second.get("cache_hits") != first.get("model_calls"):
        fail(f"In {rel}, the first pass made {first.get('model_calls')} model call(s) but the "
             f"second got {second.get('cache_hits')} cache hit(s): each answer the model gave "
             f"should come back from the cache. {AGAIN}", see=TASK6)
    ttft, seconds = stream.get("ttft"), stream.get("seconds")
    if not (_number(ttft) and _number(seconds)) or not 0 < ttft <= seconds:
        fail(f"In {rel}, the stream has ttft {ttft!r} and seconds {seconds!r}: the first token "
             f"comes after more than 0 seconds, and no later than the end. {AGAIN}", see=TASK6)
    try:
        record = expect_live_run(SLUG, min_calls=2, see=TASK6)
    except FriendlyFailure:
        return  # the live_run.json checks say what's wrong with it
    chats = [c for c in record["calls"] if is_chat(c) and c.get("status") == 200]
    if chats and _number(chats[-1].get("seconds")) and seconds + 0.5 < chats[-1]["seconds"]:
        fail(f"In {rel}, the streamed answer took {seconds} s, but live_run.json says that call "
             f"took {chats[-1]['seconds']} s. The two files should come from the same run. "
             f"{AGAIN}", see=TASK6)
