"""Run it on a real model"""

from _checks import ENV, SLOTS, SLUG, TASK4, committed_json, number

from course.testing import (
    FriendlyFailure, expect_env_not_tracked, expect_live_run, expect_no_keys_committed, fail,
)

LEVELS = [1, 2, 4, 8]
MIN_CHATS = sum(LEVELS)  # the benchmark's 15 requests; with the warm-up the run makes 16
LOCAL = ("localhost", "127.0.0.1", "[::1]", "::1", "0.0.0.0")
RUN_IT = f"uv run course live {SLUG}"
NAME = "smollm2-360m-instruct"  # in the alias the lesson gives, and in the GGUF's file name


def _is_smollm2(name) -> bool:
    return NAME in str(name or "").lower()


def _chats(record):
    return [c for c in record["calls"]
            if c.get("status") == 200 and str(c.get("path")).endswith("/chat/completions")]


def test_env_stays_out_of_git():
    """no .env file, and no API key, is tracked by Git"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(see=ENV, paths=[f"work/{SLUG}"])


def test_live_run_is_committed():
    """live_run.json, committed, records the benchmark on a real model"""
    record = expect_live_run(SLUG, min_calls=MIN_CHATS, see=TASK4)
    if len(_chats(record)) < MIN_CHATS:
        fail(f"Your live run has {len(_chats(record))} answered chat request(s), and the "
             f"benchmark sends {MIN_CHATS} (1 + 2 + 4 + 8) after its warm-up. Did it stop early? "
             f"Read what `{RUN_IT}` printed, then run it again and commit the new "
             "live_run.json.", see=TASK4)


def test_live_run_came_from_your_llama_cpp_server():
    """the run went to your own llama.cpp server, serving SmolLM2-360M-Instruct"""
    record = expect_live_run(SLUG, min_calls=MIN_CHATS, see=TASK4)
    host = str(record.get("upstream_host") or "")
    name = host.rpartition(":")[0] if host.count(":") == 1 or host.startswith("[") else host
    if name not in LOCAL:
        fail(f"Your live run went to {host}, but this task runs on your own llama.cpp server: in "
             "the .env at the top of the course folder, LLM_BASE_URL=http://localhost:8080/v1 "
             f"(or the port you published), LLM_API_KEY=llama and LLM_MODEL={NAME}. Then run "
             f"`{RUN_IT}` again and commit the new live_run.json.", see=TASK4)
    ok = {str(c.get("path")) for c in record["calls"] if c.get("status") == 200}
    if "/props" not in ok:
        fail(f"Your live run never got an answer from {host}/props, which only llama.cpp's "
             "server has. Is LLM_BASE_URL your llama.cpp server's (not Ollama's, on 11434)? "
             f"measure() asks it through server_info(). Run `{RUN_IT}` again and commit the new "
             "live_run.json.", see=TASK4)
    models = {str(c.get("model")) for c in _chats(record)}
    if not all(_is_smollm2(m) for m in models):
        fail(f"In your live run, the replies came from {', '.join(sorted(models))}, but this "
             f"task's server serves SmolLM2-360M-Instruct (it answers as {NAME}, its --alias). "
             f"Start the server from your compose.yaml, run `{RUN_IT}` again and commit the new "
             "live_run.json.", see=TASK4)


def test_results_are_committed():
    """results.json, committed, holds that run's server and its four rows"""
    rel = f"work/{SLUG}/results.json"
    again = f"Run `{RUN_IT}` again and commit the new {rel} with its live_run.json."
    data = committed_json(rel)
    if data is None:
        fail(f"{rel} isn't committed. The live run writes it: commit it with live_run.json, "
             f"git add work/{SLUG}/live_run.json {rel}.", see=TASK4)
    if (data is ValueError or not isinstance(data, dict) or not isinstance(data.get("server"), dict)
            or not isinstance(data.get("rows"), list)
            or not all(isinstance(r, dict) for r in data["rows"])):
        fail(f"The committed {rel} isn't what measure() writes. {again}", see=TASK4)
    server = data["server"]
    if str(server.get("model", "")).startswith("course-"):
        fail(f"The committed {rel} is from the fake model (its server is "
             f"{server.get('model')}): you ran the benchmark on the fake after your live run, "
             f"and it wrote over the file. {again}", see=TASK4)
    path = str(server.get("model_path") or "")
    if not _is_smollm2(path) or "q4_k_m" not in path.lower():
        fail(f"The committed {rel} says your server loaded {path or 'nothing'}, but it should "
             "serve SmolLM2-360M-Instruct-Q4_K_M.gguf, from your compose.yaml. " + again,
             see=TASK4)
    if server.get("slots") != SLOTS:
        fail(f"The committed {rel} says your server had {server.get('slots')!r} slots, but your "
             f"compose.yaml starts it with --parallel {SLOTS}. Was it started from that file "
             f"(docker compose -f work/{SLUG}/compose.yaml up -d)? " + again, see=TASK4)
    rows = data["rows"]
    if [r.get("requests") for r in rows] != LEVELS:
        fail(f"The committed {rel} has rows for {[r.get('requests') for r in rows]}, but the "
             f"benchmark measures {LEVELS} at once. " + again, see=TASK4)
    for row in rows:
        for key in ("tokens_per_second", "mean_latency", "seconds", "completion_tokens"):
            if not number(row.get(key)) or row[key] <= 0:
                fail(f"In the committed {rel}, the row for {row['requests']} at once has {key} "
                     f"{row.get(key)!r}, but it should be a number above 0. " + again, see=TASK4)
    try:
        record = expect_live_run(SLUG, min_calls=MIN_CHATS, see=TASK4)
    except FriendlyFailure:
        return  # the live_run.json checks above say what's wrong with it
    chats = _chats(record)
    recorded = sum((c.get("usage") or {}).get("completion_tokens") or 0 for c in chats)
    measured = sum(row["completion_tokens"] for row in rows)
    slowest = max((c.get("seconds") or 0 for c in chats), default=0)
    if measured > recorded or any(row["mean_latency"] > slowest + 1 for row in rows):
        fail(f"The committed {rel} doesn't fit your live_run.json: its rows count {measured} "
             f"tokens and the record {recorded}, or a row waited longer than any recorded "
             "request. The two files have to come from the same run. " + again, see=TASK4)
