"""Estimate"""

from _checks import TASK2, call_estimates, estimates_module

from course.testing import expect, fail

# dp-01 in data/interview/design-prompts.jsonl, the same shape as this module's own brief, and
# the lesson's own worked example: a fixed scenario, so Task 2 is graded the same whatever a
# learner's own ASSUMPTIONS end up being (Task 1's job, not this one's).
SCENARIO = {"system_prompt_tokens": 500, "question_tokens": 60, "history_tokens": 600,
            "chunks_per_request": 5, "tokens_per_chunk": 250, "output_tokens": 180,
            "requests_per_day": 18000, "peak_to_average": 4, "p95_latency_slo_s": 4,
            "price_input_per_million_usd": 0.35, "price_output_per_million_usd": 2.80,
            "corpus_chunks": 6000, "embedding_dimensions": 768}


def test_tokens_per_request_on_the_worked_example():
    """tokens_per_request matches the lesson's worked example exactly"""
    module = estimates_module()
    got = call_estimates(module, "tokens_per_request",
                         system_prompt_tokens=SCENARIO["system_prompt_tokens"],
                         question_tokens=SCENARIO["question_tokens"],
                         history_tokens=SCENARIO["history_tokens"],
                         chunks_per_request=SCENARIO["chunks_per_request"],
                         tokens_per_chunk=SCENARIO["tokens_per_chunk"],
                         output_tokens=SCENARIO["output_tokens"])
    expect(isinstance(got, dict) and set(got) == {"input", "output"},
           f"tokens_per_request(...) returned {got!r}. Return a dict with exactly \"input\" and "
           "\"output\" keys, as the starter's docstring shows.", see=TASK2)
    expect(got == {"input": 2410, "output": 180},
           f"tokens_per_request(...) on the lesson's worked example returned {got!r}, not "
           "{'input': 2410, 'output': 180}. Re-read *Try it against this worked example first* "
           "in the lesson.", see=TASK2)


def test_daily_cost_on_the_worked_example():
    """daily_cost matches the lesson's worked example exactly"""
    module = estimates_module()
    got = call_estimates(module, "daily_cost", requests_per_day=SCENARIO["requests_per_day"],
                         input_tokens=2410, output_tokens=180,
                         price_input_per_million_usd=SCENARIO["price_input_per_million_usd"],
                         price_output_per_million_usd=SCENARIO["price_output_per_million_usd"])
    expect(isinstance(got, (int, float)) and abs(got - 24.255) < 1e-6,
           f"daily_cost(...) on the lesson's worked example returned {got!r}, not 24.255. "
           "(tokens_in x price_in + tokens_out x price_out) / 1,000,000, times requests_per_day.",
           see=TASK2)


def test_peak_concurrency_on_the_worked_example():
    """peak_concurrency matches the lesson's worked example exactly (Little's law)"""
    module = estimates_module()
    got = call_estimates(module, "peak_concurrency",
                         requests_per_day=SCENARIO["requests_per_day"],
                         peak_to_average=SCENARIO["peak_to_average"],
                         p95_latency_slo_s=SCENARIO["p95_latency_slo_s"])
    expect(isinstance(got, (int, float)) and abs(got - 10.0 / 3) < 1e-6,
           f"peak_concurrency(...) on the lesson's worked example returned {got!r}, not about "
           "3.333. concurrency = throughput x latency: (requests_per_day / 86400 x "
           "peak_to_average) x p95_latency_slo_s.", see=TASK2)


def test_index_bytes_on_the_worked_example():
    """index_bytes matches the lesson's worked example exactly"""
    module = estimates_module()
    got = call_estimates(module, "index_bytes", corpus_chunks=SCENARIO["corpus_chunks"],
                         embedding_dimensions=SCENARIO["embedding_dimensions"])
    expect(isinstance(got, (int, float)) and abs(got - 27_648_000) < 1,
           f"index_bytes(...) on the lesson's worked example returned {got!r}, not 27,648,000. "
           "n x dim x 4 bytes x overhead (the default overhead, 1.5, as the starter gives it).",
           see=TASK2)


def test_tokens_per_second_needed_on_the_worked_example():
    """tokens_per_second_needed returns separate prefill and decode figures"""
    module = estimates_module()
    got = call_estimates(module, "tokens_per_second_needed",
                         requests_per_day=SCENARIO["requests_per_day"],
                         peak_to_average=SCENARIO["peak_to_average"],
                         input_tokens=2410, output_tokens=180)
    expect(isinstance(got, dict) and set(got) == {"prefill", "decode"},
           f"tokens_per_second_needed(...) returned {got!r}. Return a dict with exactly "
           "\"prefill\" and \"decode\" keys: the lesson explains why they're two numbers, not "
           "one.", see=TASK2)
    expect(abs(got["decode"] - 150.0) < 1e-6 and abs(got["prefill"] - 2008.333333) < 1e-3,
           f"tokens_per_second_needed(...) on the lesson's worked example returned {got!r}, not "
           "about {'prefill': 2008.33, 'decode': 150.0}.", see=TASK2)


def test_assumptions_are_filled_in():
    """estimates.py's ASSUMPTIONS no longer holds every one of the starter's placeholder values"""
    module = estimates_module()
    a = getattr(module, "ASSUMPTIONS", None)
    expect(isinstance(a, dict) and set(a) >= {
        "requests_per_day", "peak_to_average", "p95_latency_slo_s", "system_prompt_tokens",
        "question_tokens", "history_tokens", "chunks_per_request", "tokens_per_chunk",
        "output_tokens", "corpus_chunks", "embedding_dimensions", "price_input_per_million_usd",
        "price_output_per_million_usd"},
           "estimates.py's ASSUMPTIONS is missing one of the starter's keys. Keep every key the "
           "starter gave you; change only the values.", see=TASK2)
    if all(not v for v in a.values()):
        fail("estimates.py's ASSUMPTIONS still has the starter's placeholder values (every one "
             "is still 0). Fill it in with your own numbers from Task 1's questions.md -- some, "
             "like history_tokens or chunks_per_request, can genuinely stay 0 if your design "
             "has no conversation history or doesn't retrieve, but not every value at once.",
             see=TASK2)


# A second, held-out scenario (dp-02 in data/interview/design-prompts.jsonl, never printed in
# the lesson): catches a function that returns a number hard-coded to only the worked example.
SCENARIO_2 = {"system_prompt_tokens": 400, "question_tokens": 40, "history_tokens": 0,
             "chunks_per_request": 6, "tokens_per_chunk": 400, "output_tokens": 150,
             "requests_per_day": 4800, "peak_to_average": 3, "p95_latency_slo_s": 6,
             "price_input_per_million_usd": 0.35, "price_output_per_million_usd": 2.80,
             "corpus_chunks": 132000, "embedding_dimensions": 1024}


def test_tokens_per_request_on_a_second_scenario():
    """tokens_per_request also matches a second, unpublished scenario, not just the worked one"""
    module = estimates_module()
    got = call_estimates(module, "tokens_per_request",
                         system_prompt_tokens=SCENARIO_2["system_prompt_tokens"],
                         question_tokens=SCENARIO_2["question_tokens"],
                         history_tokens=SCENARIO_2["history_tokens"],
                         chunks_per_request=SCENARIO_2["chunks_per_request"],
                         tokens_per_chunk=SCENARIO_2["tokens_per_chunk"],
                         output_tokens=SCENARIO_2["output_tokens"])
    expect(got == {"input": 2840, "output": 150},
           f"tokens_per_request(...) returned {got!r} on a second scenario, not "
           "{'input': 2840, 'output': 150}. If it matched the lesson's worked example but not "
           "this one, it's returning a number hard-coded to that example instead of computing "
           "it from its arguments.", see=TASK2)


def test_daily_cost_on_a_second_scenario():
    """daily_cost also matches a second, unpublished scenario, not just the worked one"""
    module = estimates_module()
    got = call_estimates(module, "daily_cost", requests_per_day=SCENARIO_2["requests_per_day"],
                         input_tokens=2840, output_tokens=150,
                         price_input_per_million_usd=SCENARIO_2["price_input_per_million_usd"],
                         price_output_per_million_usd=SCENARIO_2["price_output_per_million_usd"])
    expect(isinstance(got, (int, float)) and abs(got - 6.7872) < 1e-4,
           f"daily_cost(...) returned {got!r} on a second scenario, not about 6.7872. If it "
           "matched the worked example but not this one, it's returning a hard-coded number.",
           see=TASK2)


def test_peak_concurrency_on_a_second_scenario():
    """peak_concurrency also matches a second, unpublished scenario, not just the worked one"""
    module = estimates_module()
    got = call_estimates(module, "peak_concurrency",
                         requests_per_day=SCENARIO_2["requests_per_day"],
                         peak_to_average=SCENARIO_2["peak_to_average"],
                         p95_latency_slo_s=SCENARIO_2["p95_latency_slo_s"])
    expect(isinstance(got, (int, float)) and abs(got - 1.0) < 1e-6,
           f"peak_concurrency(...) returned {got!r} on a second scenario, not 1.0. If it "
           "matched the worked example but not this one, it's returning a hard-coded number.",
           see=TASK2)


def test_index_bytes_with_a_non_default_overhead():
    """index_bytes's overhead argument actually changes the result, not just its default"""
    module = estimates_module()
    got = call_estimates(module, "index_bytes", corpus_chunks=SCENARIO_2["corpus_chunks"],
                         embedding_dimensions=SCENARIO_2["embedding_dimensions"], overhead=2.0)
    expect(isinstance(got, (int, float)) and abs(got - 1_081_344_000) < 1,
           f"index_bytes(..., overhead=2.0) returned {got!r}, not 1,081,344,000. Its overhead "
           "keyword argument has to actually scale the result, not just use the default 1.5.",
           see=TASK2)


def test_tokens_per_second_needed_on_a_second_scenario():
    """tokens_per_second_needed also matches a second, unpublished scenario"""
    module = estimates_module()
    got = call_estimates(module, "tokens_per_second_needed",
                         requests_per_day=SCENARIO_2["requests_per_day"],
                         peak_to_average=SCENARIO_2["peak_to_average"],
                         input_tokens=2840, output_tokens=150)
    expect(isinstance(got, dict) and
           abs(got.get("prefill", -1) - 473.333333) < 1e-3 and
           abs(got.get("decode", -1) - 25.0) < 1e-6,
           f"tokens_per_second_needed(...) returned {got!r} on a second scenario, not about "
           "{'prefill': 473.33, 'decode': 25.0}. If it matched the worked example but not this "
           "one, it's returning hard-coded numbers.", see=TASK2)
