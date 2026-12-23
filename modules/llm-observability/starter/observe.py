"""Your layer: logs, traces and costs for the course assistant (assistant.py, beside this file).

The lesson walks you through it, one task at a time. Each piece you write is marked: a function
with `raise NotImplementedError` inside, or a comment that says "Task N". Keep the `def` lines
as they are.

Try it (with the fake model running, see the lesson):

    uv run python work/llm-observability/observe.py "How do I undo my last commit?"
    uv run python work/llm-observability/observe.py --all       # the ten QUESTIONS
    uv run python work/llm-observability/observe.py --report    # Tasks 4 and 5: read the traces
"""

import json
import logging
import math
import os
import signal
import sys
import time
from pathlib import Path

from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (BatchSpanProcessor, SimpleSpanProcessor, SpanExporter,
                                            SpanExportResult)
from opentelemetry.trace import SpanKind

import assistant  # the given assistant, beside this file

HERE = Path(__file__).resolve().parent
TRACES = HERE / "traces.jsonl"  # Task 4: one JSON line per span
SERVICE = "course-assistant"  # the service.name your traces carry, and the Phoenix project
K = 4  # how many chunks to retrieve for each question

# Dollars per million tokens, (input, output). From https://aistudio.google.com/docs/pricing on
# 2026-12-20: the paid tier's standard prices. Gemini's free tier costs nothing; these show what
# the same calls would cost on the paid tier. Add your own model if it isn't here.
PRICES = {
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "gemini-embedding-001": (0.15, 0.0),
    "course-model": (0.30, 2.50),  # the fake model, priced like Gemini 3.5 Flash-Lite
    "course-embed": (0.15, 0.0),  # the fake's embeddings, priced like gemini-embedding-001
}

# Ten questions for --all (Task 5): eight the lessons answer, two they don't.
QUESTIONS = [
    "How do I undo my last commit?",
    "What does a KeyError mean?",
    "How do I run one test file with pytest?",
    "Where can I put my unfinished changes before switching branches?",
    "How do I cancel a merge that went wrong?",
    "Why does my function give back None?",
    "How do I sort a dictionary by value?",
    "How do I keep a password file out of Git?",
    "What's a good recipe for pasta?",
    "How do I deploy my app to Kubernetes?",
]
LIVE_QUESTIONS = QUESTIONS[:5]  # Task 6: five questions on a real model, gentle on a free tier

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------------------------
# Task 1: logs


def setup_logging():
    """Task 1: configure logging once, for the whole program, at the level LOG_LEVEL names
    (DEBUG, INFO, WARNING or ERROR; INFO when it isn't set)."""
    raise NotImplementedError


def capture_content():
    """Given code: whether to put the question itself in the trace. Off unless
    OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT is SPAN_ONLY (or SPAN_AND_EVENT)."""
    value = os.environ.get("OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT", "")
    return value.strip().upper() in ("SPAN_ONLY", "SPAN_AND_EVENT")


def provider_name(base_url):
    """Given code: gen_ai.provider.name, a best guess from LLM_BASE_URL. The GenAI conventions
    list well-known names ("gcp.gemini" is Gemini's API); for others, a name of your own."""
    if "generativelanguage.googleapis.com" in base_url or "/v1beta/openai" in base_url:
        return "gcp.gemini"
    if "openrouter.ai" in base_url or base_url.rstrip("/").endswith("/api/v1"):
        return "openrouter"
    if ":11434" in base_url:
        return "ollama"
    return "openai_compatible"  # some other OpenAI-compatible API, like the course's fake


# ---------------------------------------------------------------------------------------------
# The three steps of a question. Given code: Task 2 puts each in a span, Task 4 adds costs.


def embed_question(client, settings, question, tracer):
    """Step 1: the question's vector, from POST /embeddings."""
    model = settings["embed_model"]
    return assistant.embed(client, model, [question], settings["embed_dimensions"])[0]


def retrieve(index, vector, k, tracer):
    """Step 2: the k chunks closest to the question, best first, each with its "score"."""
    return [{**chunk, "score": score} for score, chunk in assistant.search(index, vector, k)]


def call_model(client, settings, question, chunks, tracer):
    """Step 3: ask the model, with the chunks. Gives back its whole reply, as parsed JSON."""
    model = settings["model"]
    return assistant.chat(client, model, assistant.build_messages(question, chunks))


def ask(client, index, settings, question, tracer, k=K):
    """Tasks 1 and 2: answer one question, like assistant.answer(), step by step. Gives back the
    same dictionary: "question", "answer", "citations", "chunks", "model" and "usage"."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Task 2: traces


def gen_ai_attributes(operation, model, base_url):
    """Task 2: the GenAI attributes every model call's span starts with, as a dictionary."""
    raise NotImplementedError


def setup_tracing(traces):
    """Tasks 2, 3 and 4: the tracer provider your spans go through. Gives it back."""
    return TracerProvider()  # Task 2: replace this line


# ---------------------------------------------------------------------------------------------
# Task 4: tokens and cost, in a file of your own


def span_record(span):
    """Task 4: one finished span as a dictionary that json.dumps can write."""
    raise NotImplementedError


class JsonlExporter(SpanExporter):
    """Task 4: an exporter of your own. It adds one JSON line per span to a file."""

    def __init__(self, path):
        self.path = Path(path)

    def export(self, spans):
        raise NotImplementedError

    def shutdown(self):
        pass  # nothing to close: export() opens and closes the file each time


def cost(model, input_tokens, output_tokens):
    """Task 4: what a call costs in dollars, from PRICES. None for a model PRICES doesn't know."""
    raise NotImplementedError


def read_traces(path):
    """Given code: the spans in a traces.jsonl file, as dictionaries, in the order they ended."""
    path = Path(path)
    if not path.is_file():
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def summary(spans):
    """Task 4: one row per question (per `ask` trace), in the order they were asked."""
    raise NotImplementedError


def show_summary(rows):
    """Given code: print summary()'s rows as a table."""
    print(f"{'question':44} {'ms':>8} {'embed tok':>9} {'in tok':>7} {'out tok':>7} {'cost $':>10}")
    for row in rows:
        question = (row["question"] or "(not recorded)")[:44]
        money = "-" if row["cost"] is None else f"{row['cost']:.6f}"
        print(f"{question:44} {row['ms']:8.1f} {row['embed_tokens']:9} {row['input_tokens']:7} "
              f"{row['output_tokens']:7} {money:>10}")


# ---------------------------------------------------------------------------------------------
# Task 5: the slow step


def step_times(spans):
    """Task 5: how long each step took, in milliseconds, by step name."""
    raise NotImplementedError


def percentile(values, p):
    """Task 5: the p-th percentile of a list of numbers, by the nearest-rank method."""
    raise NotImplementedError


def slowest_step(spans):
    """Task 5: the name of the step with the highest p50 (median) time."""
    raise NotImplementedError


def report(spans):
    """Given code: print each step's p50 and p95, and the slowest step."""
    times = step_times(spans)
    print(f"{'step':28} {'calls':>5} {'p50 ms':>8} {'p95 ms':>8}")
    for name, values in times.items():
        print(f"{name:28} {len(values):5} {percentile(values, 50):8.1f} {percentile(values, 95):8.1f}")
    if times:
        print(f"Slowest step: {slowest_step(spans)}")


# ---------------------------------------------------------------------------------------------
# Task 7 (optional): an eval case from a bad trace


def passes(result, case):
    """Task 7: whether ask()'s result passes an eval case from eval_cases.jsonl."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Running it


RETRY_AFTER = {}  # the last Retry-After header a reply carried


def remember_retry_after(response):
    """Given code: an httpx event hook. It keeps the Retry-After header of every reply."""
    RETRY_AFTER["seconds"] = response.headers.get("retry-after")


def ask_patiently(client, index, settings, question, tracer, tries=4):
    """Given code: ask(), tried again after a 429 (a free tier's rate limit), waiting as long as
    Retry-After says (at most 60 s), else 10, 20, then 40 s. Each try is a trace of its own."""
    for attempt in range(tries):
        try:
            return ask(client, index, settings, question, tracer)
        except assistant.AssistantError as err:
            if err.status != 429 or attempt == tries - 1:
                raise
            seconds = RETRY_AFTER.get("seconds") or ""
            wait = min(int(seconds), 60) if seconds.isdigit() else 10 * 2 ** attempt
            print(f"(429: trying again in {wait} s)", file=sys.stderr)
            time.sleep(wait)


def main(argv):
    """Given code: ask one question, or --all of QUESTIONS, or --live (Task 6); --report reads
    traces.jsonl (Tasks 4 and 5)."""
    if argv == ["--report"]:
        spans = read_traces(TRACES)
        show_summary(summary(spans))
        print()
        try:
            report(spans)
        except NotImplementedError:  # step_times() and the rest are Task 5
            print("(The step table comes in Task 5.)")
        return
    questions = {"--all": QUESTIONS, "--live": LIVE_QUESTIONS}.get(" ".join(argv), [" ".join(argv)])
    settings = assistant.load_settings()  # also loads .env, so LOG_LEVEL and the rest are there
    setup_logging()
    if argv in (["--all"], ["--live"]):
        TRACES.unlink(missing_ok=True)  # start the file afresh: it holds this run's traces only
    provider = setup_tracing(TRACES)
    tracer = provider.get_tracer("observe")
    try:
        with assistant.connect(settings) as client:
            client.event_hooks["response"].append(remember_retry_after)
            index = assistant.build_index(client, settings)
            for question in questions:
                result = ask_patiently(client, index, settings, question, tracer)
                top = result["chunks"][0]["score"] if result["chunks"] else 0
                print(f"\n{question}  (top score {top:.2f})\n{result['answer']}")
                if result["citations"]:
                    print("Sources: " + ", ".join(result["citations"]))
        if len(questions) > 1:
            try:
                rows = summary(read_traces(TRACES))
            except NotImplementedError:  # summary() is Task 4
                rows = []
            if rows:
                print()
                show_summary(rows)
    finally:
        pass  # Task 3: replace `pass` with provider.shutdown()


def stop_on_sigterm(signum, frame):
    """Given code: turn SIGTERM (how Docker and servers stop a program) into an ordinary exit, so
    `finally` blocks still run and main() can flush its spans. Without it, nothing runs."""
    raise SystemExit(128 + signum)  # 143: the usual exit code after SIGTERM


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    signal.signal(signal.SIGTERM, stop_on_sigterm)
    if not sys.argv[1:]:
        sys.exit("Ask a question, in quotes: "
                 "uv run python work/llm-observability/observe.py \"How do I undo my last commit?\"")
    try:
        main(sys.argv[1:])
    except assistant.AssistantError as err:
        sys.exit(str(err))
