"""Run it on a real model"""

from _checks import ENV, MODELS, SLUG, TASK5, committed_json

from course.testing import (
    FriendlyFailure, expect_env_not_tracked, expect_live_run, expect_no_keys_committed, fail,
)

MIN_CALLS = 30  # 3 models x 10 questions; the run makes about 45 in all
PER_MODEL = 10  # the 10 questions, at least, answered by each model
LOCAL = ("localhost", "127.0.0.1", "[::1]", "::1", "0.0.0.0")
RUN_IT = f"uv run course live {SLUG}"
# A row's tokens_per_second is its timed replies' tokens over the client's seconds, which include
# the recorder's own seconds for those replies. So it can't beat the fastest reply the record
# shows for that model; the slack covers rounding and a reply the timing caught unevenly.
SPEED_SLACK = 1.5


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def fastest_reply(record, model):
    """The most tokens a second any of model's chat replies in the record got, or None."""
    rates = []
    for c in record["calls"]:
        if c.get("status") != 200 or c.get("model") != model:
            continue
        usage = c.get("usage")
        tokens = usage.get("completion_tokens") if isinstance(usage, dict) else None
        seconds = c.get("seconds")
        if _number(tokens) and _number(seconds) and seconds > 0:
            rates.append(tokens / seconds)
    return max(rates) if rates else None


def test_env_stays_out_of_git():
    """no .env file, and no API key, is tracked by Git"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(see=ENV, paths=[f"work/{SLUG}"])


def test_live_run_is_committed():
    """live_run.json, committed, records the comparison on a real model"""
    expect_live_run(SLUG, min_calls=MIN_CALLS, see=TASK5)


def test_live_run_came_from_your_ollama():
    """the run went to your own Ollama, and each SmolLM2 file answered"""
    record = expect_live_run(SLUG, min_calls=MIN_CALLS, see=TASK5)
    host = str(record.get("upstream_host") or "")
    name, _, port = host.rpartition(":")
    if port != "11434" or name not in LOCAL:
        fail(f"Your live run went to {host}, but this task runs on your own Ollama: in the .env at "
             "the top of the course folder, LLM_BASE_URL=http://localhost:11434/v1, "
             f"LLM_API_KEY=ollama and LLM_MODEL={MODELS[0]}. Then run `{RUN_IT}` again and "
             "commit the new live_run.json.", see=TASK5)
    ok = [c for c in record["calls"] if c.get("status") == 200]
    paths = {str(c.get("path")) for c in ok}
    for endpoint in ("/api/tags", "/api/show"):
        if endpoint not in paths:
            fail(f"Your live run never asked Ollama's {endpoint}: model_facts() should, for each "
                 f"model. Run `{RUN_IT}` again and commit the new live_run.json.", see=TASK5)
    chats = [c for c in ok if str(c.get("path")).endswith("/chat/completions")]
    for model in MODELS:
        answered = sum(1 for c in chats if c.get("model") == model)
        if answered < PER_MODEL:
            fail(f"In your live run, {model} answered {answered} request(s), but each of the three "
                 f"files should answer the {PER_MODEL} questions at least. Did you pull all three "
                 f"(docker compose -f work/{SLUG}/compose.yaml exec ollama ollama pull {model})? "
                 f"Run `{RUN_IT}` again and commit the new live_run.json.", see=TASK5)


def test_results_are_committed():
    """results.json, committed, holds the three models' numbers from that run"""
    rel = f"work/{SLUG}/results.json"
    data = committed_json(rel)
    if data is None:
        fail(f"{rel} isn't committed. The live run writes it: commit it with live_run.json, "
             f"git add work/{SLUG}/live_run.json work/{SLUG}/results.json.", see=TASK5)
    if data is ValueError or not isinstance(data, dict) or not isinstance(data.get("models"), list):
        fail(f"The committed {rel} isn't what compare() writes. Run `{RUN_IT}` again and commit "
             "the new file.", see=TASK5)
    names = [row.get("name") for row in data["models"] if isinstance(row, dict)]
    if names != MODELS:
        fail(f"The committed {rel} has the models {names}, but it should have the three SmolLM2 "
             f"files, in order: {', '.join(MODELS)}. Run `{RUN_IT}` again and commit the new "
             "file.", see=TASK5)
    again = f"Run `{RUN_IT}` again and commit the new {rel} with its live_run.json."
    asked = data.get("questions")
    n = len(asked) if isinstance(asked, list) else 0
    for row in data["models"]:
        name = row["name"]
        for key in ("valid_json", "lesson_accuracy"):
            value = row.get(key)
            if not _number(value) or not 0 <= value <= 1:
                fail(f"In the committed {rel}, {name} has {key} {value!r}, but quality() gives a "
                     f"fraction from 0 to 1 there. {again}", see=TASK5)
            if n and abs(value * n - round(value * n)) > 1e-6:
                fail(f"In the committed {rel}, {name} has {key} {value!r}, which isn't a count out "
                     f"of the {n} questions. {again}", see=TASK5)
        if row["lesson_accuracy"] > row["valid_json"]:
            fail(f"In the committed {rel}, {name} found the right lesson more often "
                 f"({row['lesson_accuracy']}) than it wrote valid JSON ({row['valid_json']}), "
                 f"which can't happen: a right answer is valid JSON too. {again}", see=TASK5)
        speed = row.get("tokens_per_second")
        if not _number(speed) or speed <= 0:
            fail(f"In the committed {rel}, {name} has tokens_per_second {speed!r}, but "
                 f"tokens_per_second() gives a number above 0. {again}", see=TASK5)
    try:
        record = expect_live_run(SLUG, min_calls=MIN_CALLS, see=TASK5)
    except FriendlyFailure:
        return  # the live_run.json checks above say what's wrong with it
    for row in data["models"]:
        best = fastest_reply(record, row["name"])
        if best is not None and row["tokens_per_second"] > best * SPEED_SLACK + 1:
            fail(f"In the committed {rel}, {row['name']} ran at {row['tokens_per_second']} tokens "
                 f"a second, but in your live_run.json its fastest reply got {best:.1f}. The two "
                 "files should come from the same run: did you run compare on the fake model "
                 f"afterwards (its speeds are made up)? {again}", see=TASK5)
