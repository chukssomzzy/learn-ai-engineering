"""Given code: prints design.md's Estimates table from your own estimates.py.

Run it after Task 2:

    uv run python work/interview-design/render_estimates.py

Task 3's design.md must include this table's text, in its Estimates section, EXACTLY as
printed here -- the check runs this same script against your estimates.py and compares the
output, so a number in design.md that isn't what your own functions compute is caught. That's
the point: the table is a report of what your code says, not a second place to retype it by
hand and let the two drift apart.

You don't change this file.
"""

from __future__ import annotations

import estimates


def render() -> str:
    a = estimates.ASSUMPTIONS
    tpr = estimates.tokens_per_request(
        system_prompt_tokens=a["system_prompt_tokens"], question_tokens=a["question_tokens"],
        history_tokens=a["history_tokens"], chunks_per_request=a["chunks_per_request"],
        tokens_per_chunk=a["tokens_per_chunk"], output_tokens=a["output_tokens"])
    cost = estimates.daily_cost(
        requests_per_day=a["requests_per_day"], input_tokens=tpr["input"],
        output_tokens=tpr["output"], price_input_per_million_usd=a["price_input_per_million_usd"],
        price_output_per_million_usd=a["price_output_per_million_usd"])
    concurrency = estimates.peak_concurrency(
        requests_per_day=a["requests_per_day"], peak_to_average=a["peak_to_average"],
        p95_latency_slo_s=a["p95_latency_slo_s"])
    index = estimates.index_bytes(
        corpus_chunks=a["corpus_chunks"], embedding_dimensions=a["embedding_dimensions"])
    tps = estimates.tokens_per_second_needed(
        requests_per_day=a["requests_per_day"], peak_to_average=a["peak_to_average"],
        input_tokens=tpr["input"], output_tokens=tpr["output"])
    rows = [
        ("Tokens per request, input", f"{tpr['input']:,}"),
        ("Tokens per request, output", f"{tpr['output']:,}"),
        ("Daily cost (USD)", f"{cost:,.2f}"),
        ("Peak concurrency", f"{concurrency:.2f}"),
        ("Index size (bytes)", f"{index:,.0f}"),
        ("Prefill tokens/second needed, at peak", f"{tps['prefill']:.1f}"),
        ("Decode tokens/second needed, at peak", f"{tps['decode']:.1f}"),
    ]
    lines = ["| Metric | Value |", "|---|---|"]
    lines += [f"| {label} | {value} |" for label, value in rows]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    print(render())
