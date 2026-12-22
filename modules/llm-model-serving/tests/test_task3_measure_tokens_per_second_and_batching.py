"""Measure tokens per second and batching"""

import json
import tempfile
from pathlib import Path

from _checks import (
    FAIR, FAKE_MODEL, KNEE, MODEL, SLOTS, TASK3, THROUGHPUT, close, explain_crash, get_function,
    model, number, run_local, run_with, solution,
)

from course.testing import fail

ROW_KEYS = ("requests", "seconds", "completion_tokens", "tokens_per_second", "mean_latency",
            "prefill_per_second", "decode_per_second")
TOKENS = 64  # the fake's benchmark reply is 64 tokens, as llama.cpp's is with ignore_eos


def check_row(row, n, transport, what, wall):
    """One run_batch() row, against what really happened: n replies, sent `wall` seconds apart
    at most, whose timings the transport kept."""
    if not isinstance(row, dict):
        fail(f"{what} gave back {str(row)[:200]!r}, but it should give back one row, a "
             f"dictionary with {', '.join(ROW_KEYS)}.", see=TASK3)
    missing = [k for k in ROW_KEYS if k not in row]
    if missing:
        fail(f"{what} gave back a row without {', '.join(missing)}. Each row has "
             f"{', '.join(ROW_KEYS)}.", see=TASK3)
    if row["requests"] != n:
        fail(f"{what} gave back \"requests\": {row['requests']!r}, but it sent {n}: put n there.",
             see=TASK3)
    if row["completion_tokens"] != TOKENS * n:
        fail(f"{what} gave back \"completion_tokens\": {row['completion_tokens']!r}, but its {n} "
             f"replies wrote {TOKENS} tokens each: add up every reply's completion_tokens.",
             see=THROUGHPUT)
    seconds = row["seconds"]
    if not number(seconds) or seconds <= 0 or seconds > wall + 0.1:
        fail(f"{what} gave back \"seconds\": {seconds!r}, but the whole batch took {wall:.2f} s. "
             "Time it with one stopwatch: started before the requests go, "
             "time.perf_counter() - started once the last reply is in.", see=THROUGHPUT)
    if not close(row["tokens_per_second"], row["completion_tokens"] / seconds, rel=0.03):
        fail(f"{what} gave back \"tokens_per_second\": {row['tokens_per_second']!r}, but its "
             f"{row['completion_tokens']} tokens over its {seconds} seconds is "
             f"{row['completion_tokens'] / seconds:.1f}. Throughput is all the requests' tokens "
             "together, divided by the seconds the whole batch took: not each request's speed "
             "added up, and not llama.cpp's decode speed.", see=THROUGHPUT)
    replies = transport.replies[-n:]
    first_done = min(float(r["timings"]["prompt_ms"]) + float(r["timings"]["predicted_ms"])
                     for r in replies) / 1000
    latency = row["mean_latency"]
    if not number(latency) or latency < first_done * 0.8 or latency > seconds + 0.05:
        fail(f"{what} gave back \"mean_latency\": {latency!r}. It's the average of each request's "
             "own seconds (the \"seconds\" complete() gives back), how long one user waited: "
             f"between {first_done:.2f} and {seconds} here.", see=THROUGHPUT)
    for key, where in (("prefill_per_second", "prompt_per_second"),
                       ("decode_per_second", "predicted_per_second")):
        mean = sum(r["timings"][where] for r in replies) / n
        if not close(row[key], mean, rel=0.03, abs_=0.2):
            fail(f"{what} gave back \"{key}\": {row[key]!r}, but the average of its replies' "
                 f"{key} is {mean:.1f}: add them up and divide by n.", see=TASK3)


def test_run_batch_sends_the_requests_at_once():
    """run_batch() sends n requests at once, with BENCH_OPTIONS, and measures the batch"""
    s = solution()
    run_batch = get_function(s, "run_batch")
    for n in (SLOTS, 2 * SLOTS):
        with model() as (llm, client, transport):
            what = f"run_batch(client, model, {n})"
            run = run_with(llm, what, run_batch, client, MODEL, n, explain=False)
            if run.error is not None:
                explain_crash(run)
            if transport.sent == 0 and run.chats:
                fail(f"{what} didn't use the client it was given. Pass that client to complete() "
                     "for every request: it knows the address, the key and the timeout.",
                     see=TASK3)
            if len(run.chats) != n:
                fail(f"{what} sent {len(run.chats)} request(s), but it should send exactly {n}.",
                     see=TASK3)
            if transport.peak < min(n, SLOTS):
                fail(f"{what} sent its {n} requests one after another (at most {transport.peak} "
                     "at once), so it measured one user, not a batch. Send them all at once with "
                     "a ThreadPoolExecutor(max_workers=n): pool.submit(complete, client, model, "
                     "prompt, **BENCH_OPTIONS) for each, then future.result() for each.",
                     see=FAIR)
            body = run.chats[-1]["body"] or {}
            missing = [k for k, v in s.BENCH_OPTIONS.items() if body.get(k) != v]
            if missing:
                fail(f"{what} sent its requests without {', '.join(missing)}. Pass "
                     "**BENCH_OPTIONS to complete(): every reply then has exactly max_tokens "
                     "tokens, and every prompt is read in full.", see=FAIR)
            messages = body.get("messages") or [{}]
            if messages[-1].get("content") != s.BENCH_PROMPT:
                fail(f"{what} didn't send BENCH_PROMPT, its prompt argument.", see=TASK3)
            check_row(run.value, n, transport, what, run.seconds)
        if n == 2 * SLOTS and run.value["mean_latency"] > 0.9 * run.value["seconds"]:
            fail(f"{what} gave back \"mean_latency\" {run.value['mean_latency']} for a batch of "
                 f"{run.value['seconds']} s, but with {SLOTS} slots half the requests finished "
                 "in about half the time. Average each request's own seconds.", see=THROUGHPUT)


def test_benchmark_warms_up_then_runs_each_level():
    """benchmark() sends one warm-up request, then a batch for each level, in order"""
    s = solution()
    benchmark = get_function(s, "benchmark")
    with model() as (llm, client, transport):
        what = "benchmark(client, model, levels=(1, 3))"
        run = run_with(llm, what, benchmark, client, MODEL, levels=(1, 3))
        rows = run.value
        if len(run.chats) != 5:
            warm = (" One of them should be a warm-up you don't time, before the first level."
                    if len(run.chats) == 4 else "")
            fail(f"{what} sent {len(run.chats)} request(s), but it should send 1 + 1 + 3 = 5: "
                 f"a warm-up, then one batch per level in levels.{warm}", see=FAIR)
        if not isinstance(rows, list) or [r.get("requests") if isinstance(r, dict) else r
                                          for r in rows] != [1, 3]:
            fail(f"{what} gave back {str(rows)[:200]!r}, but it should give back one row per "
                 "level, in order, from run_batch(): requests 1, then 3. Leave the warm-up out "
                 "of the rows.", see=TASK3)
        if transport.peak < 3:
            fail(f"{what} never had 3 requests in flight at once: does it call run_batch() for "
                 "each level?", see=TASK3)

    with model() as (llm, client, transport):
        what = "benchmark(client, model)"
        run = run_with(llm, what, benchmark, client, MODEL)
        rows = run.value
        if [r.get("requests") for r in rows] != list(s.LEVELS):
            fail(f"{what} gave back rows for {[r.get('requests') for r in rows]}, but it should "
                 f"run each of LEVELS, {list(s.LEVELS)}.", see=TASK3)
        speed = {r["requests"]: r["tokens_per_second"] for r in rows}
        if not speed[4] >= 2 * speed[1]:
            fail(f"On the fake with {SLOTS} slots, {what} measured {speed[1]} tokens/s for 1 "
                 f"request and {speed[4]} for 4 at once: 4 at once should be about 4 times as "
                 "much. Are the requests in a batch really sent at the same time?", see=FAIR)
        if speed[8] > 1.5 * speed[4]:
            fail(f"On the fake with {SLOTS} slots, {what} measured {speed[8]} tokens/s for 8 at "
                 f"once against {speed[4]} for 4, but 8 requests can't beat 4 when only 4 "
                 "generate at once. Count the batch's tokens over the batch's own seconds.",
                 see=THROUGHPUT)


KNEE_CASES = [
    # (the throughputs of 1, 2, 4, 8 at once), the knee with gain 1.25, why
    ((280.0, 560.0, 1110.0, 1112.0), 4, "the fake with 4 slots: it doubles up to 4, then stops"),
    ((12.8, 17.1, 19.3, 19.8), 2, "the lesson's CPU run: 1 to 2 adds 34%, 2 to 4 only 13%"),
    ((23.5, 26.7, 27.1, 26.9), 1, "a CPU that's already full with one request"),
    ((10.0, 19.0, 30.0, 31.0), 4, "the most throughput is at 8, but 8 adds almost nothing to 4"),
    ((10.0, 11.0, 30.0, 31.0), 1, "the first doubling that doesn't pay is 1 to 2"),
]
GPU = [(1, 216.4), (2, 384.2), (4, 714.0), (8, 993.1), (16, 1476.3), (32, 1871.2)]


def test_find_knee():
    """find_knee() finds the first doubling that adds less than KNEE_GAIN times the throughput"""
    s = solution()
    find_knee = get_function(s, "find_knee")

    def rows(speeds, levels=(1, 2, 4, 8)):
        return [{"requests": n, "tokens_per_second": t} for n, t in zip(levels, speeds)]

    for speeds, want, why in KNEE_CASES:
        got = run_local(f"find_knee(rows) for {list(speeds)}", find_knee, rows(speeds)).value
        if got != want:
            fail(f"find_knee() gave back {got!r} for the throughputs {list(speeds)} (1, 2, 4 and "
                 f"8 at once), but the knee is {want}: {why}. Walk through the rows in pairs; "
                 "the first time the next row's tokens_per_second is below this row's times "
                 "gain, this row's requests is the knee.", see=KNEE)
    got = run_local("find_knee(rows) for the T4's vLLM run", find_knee,
                    rows([t for _, t in GPU], [n for n, _ in GPU])).value
    if got != 32:
        fail(f"find_knee() gave back {got!r} for the T4's vLLM run in the lesson, where each "
             "doubling up to 32 still added more than 25%: when no doubling stops paying, give "
             "back the last row's requests.", see=KNEE)
    got = run_local("find_knee(rows, gain=1.5)", find_knee, rows((10.0, 19.0, 26.0, 27.0)),
                    gain=1.5).value
    if got != 2:
        fail(f"find_knee(rows, gain=1.5) gave back {got!r} for {[10.0, 19.0, 26.0, 27.0]}, but "
             "with gain 1.5 the knee is 2 (19 to 26 adds only 37%). Use the gain argument, not "
             "KNEE_GAIN.", see=KNEE)


def test_measure_writes_the_results():
    """measure() waits for the server, reads its props, benchmarks and saves results.json"""
    s = solution()
    measure = get_function(s, "measure")
    with tempfile.TemporaryDirectory() as folder, model() as (llm, client, transport):
        path = Path(folder) / "results.json"
        what = "measure(client, base_url, model, path=...)"
        run = run_with(llm, what, measure, client, llm.base_url, MODEL, path=path, limit=120)
        paths = run.paths()
        health = [i for i, p in enumerate(paths) if p.endswith("/health")]
        chats = [i for i, p in enumerate(paths) if p.endswith("/chat/completions")]
        if len(health) < 3 or (chats and chats[0] < health[-1]):
            fail(f"{what} didn't wait for the server first: call wait_until_ready(root) before "
                 "anything else (this fake says \"Loading model\" twice).", see=TASK3)
        if "/props" not in paths:
            fail(f"{what} didn't read the server's props: call server_info(root), and put it in "
                 "the results under \"server\".", see=TASK3)
        if not path.exists():
            fail(f"{what} didn't write the file it was given (path). Write the results there "
                 "with json.dump(data, f, indent=2).", see=TASK3)
        try:
            data = json.loads(path.read_text())
        except ValueError:
            fail(f"{what} wrote a file that isn't JSON. Use json.dump(data, f, indent=2).",
                 see=TASK3)
        if not isinstance(data, dict) or set(data) != {"server", "rows", "knee"}:
            fail(f"{what} wrote {str(data)[:200]!r}, but the file should hold a dictionary with "
                 "\"server\" (from server_info), \"rows\" (from benchmark) and \"knee\" (from "
                 "find_knee).", see=TASK3)
        if not isinstance(data["server"], dict) or data["server"].get("model") != FAKE_MODEL:
            fail(f"{what} wrote \"server\": {data['server']!r}, but it should be what "
                 "server_info(root) gives back.", see=TASK3)
        if [r.get("requests") for r in data["rows"]] != list(s.LEVELS):
            fail(f"{what} wrote rows for {[r.get('requests') for r in data['rows']]}, but they "
                 f"should be benchmark()'s, for each of LEVELS {list(s.LEVELS)}.", see=TASK3)
        if data["knee"] != s.find_knee(data["rows"]):
            fail(f"{what} wrote \"knee\": {data['knee']!r}, but find_knee() of its rows is "
                 f"{s.find_knee(data['rows'])}.", see=KNEE)
        if run.value != data:
            fail(f"{what} should give back the same dictionary it wrote to the file.", see=TASK3)
