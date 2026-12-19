"""Run it on a real model"""

from _checks import ENV, MODELS, SLUG, TASK5, committed_json

from course.testing import expect_env_not_tracked, expect_live_run, expect_no_keys_committed, fail

MIN_CALLS = 30  # 3 models x 10 questions; the run makes about 45 in all
PER_MODEL = 10  # the 10 questions, at least, answered by each model
LOCAL = ("localhost", "127.0.0.1", "[::1]", "::1", "0.0.0.0")
RUN_IT = f"uv run course live {SLUG}"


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
                 f"(docker compose exec ollama ollama pull {model})? Run `{RUN_IT}` again and "
                 "commit the new live_run.json.", see=TASK5)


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
