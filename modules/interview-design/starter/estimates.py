"""Task 2: Estimate.

Five functions, each a method, not a lookup: given the numbers in your own ASSUMPTIONS below
(filled in from your answers in questions.md), a design-review interviewer should be able to
redo every one of these by hand from what you say out loud.

Fill in ASSUMPTIONS with your own numbers (there's no one right answer -- the customer's email
in brief.md gives none, which is the point: Task 1 is where you decide them), then write the
five functions. Keep each `def` line exactly as it is: render_estimates.py and the checks call
them by these names and keyword arguments.
"""

from __future__ import annotations

# Your own numbers, from questions.md's stated assumptions. render_estimates.py reads this dict
# and prints design.md's Estimates table from it -- keep the two in step as you change this.
ASSUMPTIONS = {
    "requests_per_day": 0,  # TODO: users x requests per user per day (or per claim/ticket/doc)
    "peak_to_average": 0,  # TODO: how many times busier than average your peak hour runs
    "p95_latency_slo_s": 0,  # TODO: your stated latency target, end to end
    "system_prompt_tokens": 0,  # TODO
    "question_tokens": 0,  # TODO: the user's own message
    "history_tokens": 0,  # TODO: conversation so far, resent every turn (0 if there's none)
    "chunks_per_request": 0,  # TODO: how many chunks retrieval returns (0 if it doesn't retrieve)
    "tokens_per_chunk": 0,  # TODO
    "output_tokens": 0,  # TODO: the model's reply
    "corpus_chunks": 0,  # TODO: how many chunks are indexed in total
    "embedding_dimensions": 0,  # TODO
    "price_input_per_million_usd": 0.0,  # TODO: an assumption for the exercise, not a quote
    "price_output_per_million_usd": 0.0,  # TODO
}


def tokens_per_request(*, system_prompt_tokens: int, question_tokens: int, history_tokens: int,
                       chunks_per_request: int, tokens_per_chunk: int,
                       output_tokens: int) -> dict:
    """{"input": ..., "output": ...}: the tokens one request sends and gets back, built up from
    its parts. Everything that goes TO the model (system prompt, the question, history kept so
    far, and the retrieved chunks) is input; the reply is output."""
    raise NotImplementedError


def daily_cost(*, requests_per_day: float, input_tokens: int, output_tokens: int,
               price_input_per_million_usd: float, price_output_per_million_usd: float) -> float:
    """USD/day: one request's cost, from a price per MILLION tokens, times how many requests a
    day sees."""
    raise NotImplementedError


def peak_concurrency(*, requests_per_day: float, peak_to_average: float,
                     p95_latency_slo_s: float) -> float:
    """Little's law: concurrency = throughput x latency. Peak throughput scales the day's
    average requests/second up by peak_to_average; latency is your stated p95 target, the
    longest a request should still be in flight."""
    raise NotImplementedError


def index_bytes(*, corpus_chunks: int, embedding_dimensions: int, overhead: float = 1.5) -> float:
    """n x dim x 4 bytes (each number in a float32 vector) x overhead. `overhead` is a rule of
    thumb for an index's own bookkeeping on top of the raw vectors (HNSW's links between them,
    plus ids and metadata); 1.5 is this lesson's rule of thumb, not a given fact."""
    raise NotImplementedError


def tokens_per_second_needed(*, requests_per_day: float, peak_to_average: float,
                             input_tokens: int, output_tokens: int) -> dict:
    """{"prefill": ..., "decode": ...}: input and output tokens/second needed AT PEAK. Two
    numbers, not one, because prefill (reading the prompt) and decode (writing the reply) are
    different kinds of work, bought and sized separately."""
    raise NotImplementedError
