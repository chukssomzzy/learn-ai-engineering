"""Reference solution for llm-observability: trace the course assistant, in 7 tasks (1-6 required,
7 optional). Task 6 runs it on a real model: its records are live_run.json and traces.jsonl.

The learner writes observe.py (the starter with its stubs filled in, and the given step functions
traced), edits their copy of assistant.py twice (a logger in Task 1, embedding tokens in Task 4),
and adds compose.yaml (Task 3) and eval_cases.jsonl (Task 7). `observe_code(task)` and
`assistant_code(task)` give each file as it is at the end of a task, so a module test can plant
one mistake in the finished code and keep everything else right.
"""

import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SLUG = "llm-observability"
MODULE = ROOT / "modules" / SLUG
STARTER = (MODULE / "starter/observe.py").read_text()
ASSISTANT = (MODULE / "starter/assistant.py").read_text()
WORK = f"work/{SLUG}"


def function(text: str, name: str) -> str:
    """One top-level function's whole text (def line to the blank lines before the next one)."""
    match = re.search(rf"^def {name}\(.*?(?=\n\n\n|\Z)", text, re.MULTILINE | re.DOTALL)
    assert match, name
    return match.group(0)


def put(text: str, name: str, code: str) -> str:
    return text.replace(function(text, name), code.strip("\n"), 1)


# ---------------------------------------------------------------------------------------------
# Task 1

SETUP_LOGGING = '''
def setup_logging():
    """Task 1: configure logging once, for the whole program, at the level LOG_LEVEL names
    (DEBUG, INFO, WARNING or ERROR; INFO when it isn't set)."""
    level = os.environ.get("LOG_LEVEL") or "INFO"
    logging.basicConfig(level=level.upper(), force=True,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    for noisy in ("httpx", "httpcore"):  # they log every request, at INFO and DEBUG
        logging.getLogger(noisy).setLevel(logging.WARNING)
'''

ASK_1 = '''
def ask(client, index, settings, question, tracer, k=K):
    """Tasks 1 and 2: answer one question, like assistant.answer(), step by step. Gives back the
    same dictionary: "question", "answer", "citations", "chunks", "model" and "usage"."""
    start = time.perf_counter()
    try:
        vector = embed_question(client, settings, question, tracer)
        chunks = retrieve(index, vector, k, tracer)
        log.debug("Retrieved %s", ", ".join(chunk["id"] for chunk in chunks))
        result = {"question": question, "answer": assistant.NO_ANSWER, "citations": [],
                  "chunks": chunks, "model": None, "usage": None}
        if chunks[0]["score"] < settings["min_score"]:
            log.warning("I don't know: the best chunk scores %.2f, under %.2f",
                        chunks[0]["score"], settings["min_score"])
        else:
            reply = call_model(client, settings, question, chunks, tracer)
            text = reply["choices"][0]["message"].get("content") or ""
            result.update(answer=text, citations=assistant.cite(text, chunks),
                          model=reply.get("model"), usage=reply.get("usage"))
    except assistant.AssistantError as err:
        log.error("The model API answered %s, after %.2f s", err.status, time.perf_counter() - start)
        raise
    log.info("Asked %r in %.2f s", question, time.perf_counter() - start)
    return result
'''

# ---------------------------------------------------------------------------------------------
# Task 2

GEN_AI = '''
def gen_ai_attributes(operation, model, base_url):
    """Task 2: the GenAI attributes every model call's span starts with, as a dictionary."""
    return {
        "gen_ai.operation.name": operation,
        "gen_ai.provider.name": provider_name(base_url),
        "gen_ai.request.model": model,
    }
'''

SETUP_TRACING_2 = '''
def setup_tracing(traces):
    """Tasks 2, 3 and 4: the tracer provider your spans go through. Gives it back."""
    resource = Resource.create({"service.name": SERVICE})
    return TracerProvider(resource=resource)
'''

EMBED_2 = '''
def embed_question(client, settings, question, tracer):
    """Step 1: the question's vector, from POST /embeddings."""
    model = settings["embed_model"]
    with tracer.start_as_current_span(f"embeddings {model}", kind=SpanKind.CLIENT) as span:
        span.set_attributes(gen_ai_attributes("embeddings", model, settings["base_url"]))
        try:
            return assistant.embed(client, model, [question], settings["embed_dimensions"])[0]
        except assistant.AssistantError as err:
            span.set_attribute("error.type", str(err.status))
            raise
'''

RETRIEVE_2 = '''
def retrieve(index, vector, k, tracer):
    """Step 2: the k chunks closest to the question, best first, each with its "score"."""
    with tracer.start_as_current_span("retrieve") as span:
        chunks = [{**chunk, "score": score} for score, chunk in assistant.search(index, vector, k)]
        span.set_attribute("assistant.k", k)
        span.set_attribute("assistant.top_score", chunks[0]["score"])
        span.set_attribute("assistant.chunk_ids", [chunk["id"] for chunk in chunks])
        return chunks
'''

CALL_MODEL_2 = '''
def call_model(client, settings, question, chunks, tracer):
    """Step 3: ask the model, with the chunks. Gives back its whole reply, as parsed JSON."""
    model = settings["model"]
    with tracer.start_as_current_span(f"chat {model}", kind=SpanKind.CLIENT) as span:
        span.set_attributes(gen_ai_attributes("chat", model, settings["base_url"]))
        try:
            reply = assistant.chat(client, model, assistant.build_messages(question, chunks))
        except assistant.AssistantError as err:
            span.set_attribute("error.type", str(err.status))
            raise
        usage = reply.get("usage") or {}
        if reply.get("model"):
            span.set_attribute("gen_ai.response.model", reply["model"])
        if usage.get("prompt_tokens") is not None:
            span.set_attribute("gen_ai.usage.input_tokens", usage["prompt_tokens"])
        if usage.get("completion_tokens") is not None:
            span.set_attribute("gen_ai.usage.output_tokens", usage["completion_tokens"])
        return reply
'''

ASK_2 = '''
def ask(client, index, settings, question, tracer, k=K):
    """Tasks 1 and 2: answer one question, like assistant.answer(), step by step. Gives back the
    same dictionary: "question", "answer", "citations", "chunks", "model" and "usage"."""
    start = time.perf_counter()
    with tracer.start_as_current_span("ask") as span:
        if capture_content():
            span.set_attribute("assistant.question", question)
        try:
            vector = embed_question(client, settings, question, tracer)
            chunks = retrieve(index, vector, k, tracer)
            log.debug("Retrieved %s", ", ".join(chunk["id"] for chunk in chunks))
            result = {"question": question, "answer": assistant.NO_ANSWER, "citations": [],
                      "chunks": chunks, "model": None, "usage": None}
            if chunks[0]["score"] < settings["min_score"]:
                log.warning("I don't know: the best chunk scores %.2f, under %.2f",
                            chunks[0]["score"], settings["min_score"])
            else:
                reply = call_model(client, settings, question, chunks, tracer)
                text = reply["choices"][0]["message"].get("content") or ""
                result.update(answer=text, citations=assistant.cite(text, chunks),
                              model=reply.get("model"), usage=reply.get("usage"))
        except assistant.AssistantError as err:
            log.error("The model API answered %s, after %.2f s", err.status,
                      time.perf_counter() - start)
            raise
        span.set_attribute("assistant.no_answer", result["answer"] == assistant.NO_ANSWER)
        span.set_attribute("assistant.citations", result["citations"])
    log.info("Asked %r in %.2f s", question, time.perf_counter() - start)
    return result
'''

# ---------------------------------------------------------------------------------------------
# Task 3

SETUP_TRACING_3 = '''
def setup_tracing(traces):
    """Tasks 2, 3 and 4: the tracer provider your spans go through. Gives it back."""
    resource = Resource.create({"service.name": SERVICE, "openinference.project.name": SERVICE})
    provider = TracerProvider(resource=resource)
    if os.environ.get("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT"):
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    return provider
'''

NO_SHUTDOWN = "        pass  # Task 3: replace `pass` with provider.shutdown()"
SHUTDOWN = "        provider.shutdown()  # sends every span still waiting, before main() returns"

COMPOSE = """\
services:
  phoenix:
    image: arizephoenix/phoenix:23.2.0
    ports:
      - "127.0.0.1:6006:6006"  # the web page, and OTLP over HTTP at /v1/traces
      - "127.0.0.1:4317:4317"  # OTLP over gRPC
    environment:
      PHOENIX_ENABLE_AUTH: "false"  # no login: it only listens on this computer
"""

# ---------------------------------------------------------------------------------------------
# Task 4

SETUP_TRACING_4 = '''
def setup_tracing(traces):
    """Tasks 2, 3 and 4: the tracer provider your spans go through. Gives it back."""
    resource = Resource.create({"service.name": SERVICE, "openinference.project.name": SERVICE})
    provider = TracerProvider(resource=resource)
    if os.environ.get("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT"):
        provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    provider.add_span_processor(SimpleSpanProcessor(JsonlExporter(traces)))
    return provider
'''

CALL_MODEL_4 = CALL_MODEL_2.replace('''            span.set_attribute("gen_ai.usage.output_tokens", usage["completion_tokens"])
        return reply''', '''            span.set_attribute("gen_ai.usage.output_tokens", usage["completion_tokens"])
        price = cost(reply.get("model") or model, usage.get("prompt_tokens") or 0,
                     usage.get("completion_tokens") or 0)
        if price is not None:
            span.set_attribute("assistant.cost_usd", price)
        return reply''')

SPAN_RECORD = '''
def span_record(span):
    """Task 4: one finished span as a dictionary that json.dumps can write."""
    return {
        "name": span.name,
        "trace_id": format(span.context.trace_id, "032x"),
        "span_id": format(span.context.span_id, "016x"),
        "parent_id": format(span.parent.span_id, "016x") if span.parent else None,
        "kind": span.kind.name,
        "start": span.start_time,
        "ms": (span.end_time - span.start_time) / 1_000_000,
        "status": span.status.status_code.name,
        "attributes": dict(span.attributes),
    }
'''

NO_EXPORT = '''    def export(self, spans):
        raise NotImplementedError
'''
EXPORT = '''    def export(self, spans):
        with open(self.path, "a", encoding="utf-8") as f:
            for span in spans:
                f.write(json.dumps(span_record(span)) + "\\n")
        return SpanExportResult.SUCCESS
'''

COST = '''
def cost(model, input_tokens, output_tokens):
    """Task 4: what a call costs in dollars, from PRICES. None for a model PRICES doesn't know."""
    model = model.removeprefix("models/")
    if model not in PRICES:
        return None
    per_input, per_output = PRICES[model]
    return (input_tokens * per_input + output_tokens * per_output) / 1_000_000
'''

SUMMARY = '''
def summary(spans):
    """Task 4: one row per question (per `ask` trace), in the order they were asked."""
    rows = {}
    for span in spans:
        row = rows.setdefault(span["trace_id"], {"question": None, "ms": 0.0, "embed_tokens": 0,
                                                  "input_tokens": 0, "output_tokens": 0,
                                                  "cost": None})
        attributes = span["attributes"]
        operation = attributes.get("gen_ai.operation.name")
        if span["parent_id"] is None:  # the root span: the whole question
            row["question"] = attributes.get("assistant.question")
            row["ms"] = span["ms"]
        elif operation == "embeddings":
            row["embed_tokens"] += attributes.get("gen_ai.usage.input_tokens", 0)
        elif operation == "chat":
            row["input_tokens"] += attributes.get("gen_ai.usage.input_tokens", 0)
            row["output_tokens"] += attributes.get("gen_ai.usage.output_tokens", 0)
        if "assistant.cost_usd" in attributes:
            row["cost"] = (row["cost"] or 0) + attributes["assistant.cost_usd"]
    return list(rows.values())
'''

# The two edits to assistant.py: a logger of its own (Task 1), embedding tokens (Task 4).
A_IMPORT = "import json\nimport math\n"
A_IMPORT_1 = "import json\nimport logging\nimport math\n"
A_LOG_AT = 'NO_ANSWER = "I don\'t know: nothing in the lessons matches that question."\n'
A_LOG = A_LOG_AT + "log = logging.getLogger(__name__)  # this file's own logger\n"
A_PRINT = ('    print(f"Indexed {len(chunks)} chunks: {len(todo)} embedded, {len(chunks) - len(todo)} from "\n'
           '          "the cache.", file=sys.stderr)\n')
A_INFO = ('    log.info("Indexed %d chunks: %d embedded, %d from the cache.", len(chunks), len(todo),\n'
          '             len(chunks) - len(todo))\n')
A_DOTENV = "from dotenv import load_dotenv\n"
A_OTEL = "from dotenv import load_dotenv\nfrom opentelemetry import trace\n"
A_DATA = '        data = sorted(response.json()["data"], key=lambda item: item.get("index", 0))\n'
A_USAGE = A_DATA + '''        usage = response.json().get("usage") or {}  # Gemini sends none for embeddings
        if "prompt_tokens" in usage:  # on the span that's open now (embed_question's), if any
            trace.get_current_span().set_attribute("gen_ai.usage.input_tokens", usage["prompt_tokens"])
'''

# ---------------------------------------------------------------------------------------------
# Task 5

STEP_TIMES = '''
def step_times(spans):
    """Task 5: how long each step took, in milliseconds, by step name."""
    asks = {span["span_id"] for span in spans if span["name"] == "ask"}
    times = {}
    for span in spans:
        if span["parent_id"] in asks:
            times.setdefault(span["name"], []).append(span["ms"])
    return times
'''

PERCENTILE = '''
def percentile(values, p):
    """Task 5: the p-th percentile of a list of numbers, by the nearest-rank method."""
    ordered = sorted(values)
    rank = math.ceil(p / 100 * len(ordered))
    return ordered[max(rank, 1) - 1]
'''

SLOWEST = '''
def slowest_step(spans):
    """Task 5: the name of the step with the highest p50 (median) time."""
    times = step_times(spans)
    return max(times, key=lambda name: percentile(times[name], 50))
'''

# ---------------------------------------------------------------------------------------------
# Task 7

PASSES = '''
def passes(result, case):
    """Task 7: whether ask()'s result passes an eval case from eval_cases.jsonl."""
    if case["lesson"] is None:  # a question the lessons don't answer
        return result["answer"] == assistant.NO_ANSWER
    found = any(chunk["lesson"] == case["lesson"] and case["phrase"] in chunk["text"]
                for chunk in result["chunks"])
    said = case["must_say"].lower() in result["answer"].lower()
    cited = any(source.split("#")[0] == case["lesson"] for source in result["citations"])
    return found and said and cited
'''

K_4 = "K = 4  # how many chunks to retrieve for each question"
K_6 = "K = 6  # how many chunks to retrieve: 4 missed the stash chunk (5th), see eval_cases.jsonl"

CASE = {"id": "t01", "question": "Where can I put my unfinished changes before switching branches?",
        "lesson": "git-branches", "phrase": "saves them in a hidden shelf", "must_say": "git stash"}

# ---------------------------------------------------------------------------------------------
# Building the files


def observe_code(task: int) -> str:
    """observe.py as it is at the end of a task (0: the starter)."""
    text = STARTER
    if task >= 1:
        text = put(put(text, "setup_logging", SETUP_LOGGING), "ask", ASK_1)
    if task >= 2:
        for name, code in (("gen_ai_attributes", GEN_AI), ("setup_tracing", SETUP_TRACING_2),
                           ("embed_question", EMBED_2), ("retrieve", RETRIEVE_2),
                           ("call_model", CALL_MODEL_2), ("ask", ASK_2)):
            text = put(text, name, code)
    if task >= 3:
        text = put(text, "setup_tracing", SETUP_TRACING_3)
        assert NO_SHUTDOWN in text
        text = text.replace(NO_SHUTDOWN, SHUTDOWN)
    if task >= 4:
        for name, code in (("setup_tracing", SETUP_TRACING_4), ("call_model", CALL_MODEL_4),
                           ("span_record", SPAN_RECORD), ("cost", COST), ("summary", SUMMARY)):
            text = put(text, name, code)
        assert NO_EXPORT in text
        text = text.replace(NO_EXPORT, EXPORT)
    if task >= 5:
        for name, code in (("step_times", STEP_TIMES), ("percentile", PERCENTILE),
                           ("slowest_step", SLOWEST)):
            text = put(text, name, code)
    if task >= 7:
        text = put(text, "passes", PASSES)
        assert K_4 in text
        text = text.replace(K_4, K_6)
    return text


def assistant_code(task: int) -> str:
    """The learner's assistant.py at the end of a task."""
    text = ASSISTANT
    if task >= 1:
        for old, new in ((A_IMPORT, A_IMPORT_1), (A_LOG_AT, A_LOG), (A_PRINT, A_INFO)):
            assert text.count(old) == 1, old
            text = text.replace(old, new)
    if task >= 4:
        for old, new in ((A_DOTENV, A_OTEL), (A_DATA, A_USAGE)):
            assert text.count(old) == 1, old
            text = text.replace(old, new)
    return text


SOLUTION = observe_code(7)


def write(learner: Path, task: int = 7, observe: str | None = None, assistant: str | None = None,
          compose: bool | str | None = None, cases: list | None = None) -> None:
    """Write the learner's files as they are at the end of `task`, or the given text."""
    work = learner / WORK
    (work / "observe.py").write_text(observe_code(task) if observe is None else observe)
    (work / "assistant.py").write_text(assistant_code(task) if assistant is None else assistant)
    if compose is None:
        compose = task >= 3
    if compose:
        (work / "compose.yaml").write_text(COMPOSE if compose is True else compose)
    if cases is None and task >= 7:
        cases = [CASE]
    if cases is not None:
        (work / "eval_cases.jsonl").write_text("".join(json.dumps(c) + "\n" for c in cases))


# ---------------------------------------------------------------------------------------------
# Task 6: the live run's two records, as `course live` and observe.py --live write them


LIVE_MODEL = "gemini-3.5-flash-lite"
LIVE_CHATS = [(1203, 71), (1388, 58), (1129, 64), (1024, 39), (1170, 80)]  # prompt, completion


def live_call(path: str, *, status: int = 200, model: str = LIVE_MODEL, usage: dict | None = None,
              preview: str = "Run `git reset --soft HEAD~1` [git-undo#8].", message_count=2) -> dict:
    return {"path": path, "status": status, "model": model, "response_id": "resp-1",
            "finish_reason": "stop" if status == 200 and message_count else None, "usage": usage,
            "reply_preview": preview, "seconds": 1.2, "message_count": message_count}


def chat_call(prompt: int, completion: int, **kw) -> dict:
    usage = {"prompt_tokens": prompt, "completion_tokens": completion, "total_tokens": prompt + completion}
    return live_call("/v1beta/openai/chat/completions", usage=usage, **kw)


def embed_call(n: int) -> dict:
    return live_call("/v1beta/openai/embeddings", model="gemini-embedding-001", usage=None,
                     preview=f"{n} vectors of 3072 numbers", message_count=None)


def live_calls(chats=None) -> list:
    """The first live run: the index (100, 100, 56 chunks), then each question's embedding and
    chat call."""
    calls = [embed_call(100), embed_call(100), embed_call(56)]
    for prompt, completion in (LIVE_CHATS if chats is None else chats):
        calls += [embed_call(1), chat_call(prompt, completion)]
    return calls


def live_spans(chats=None, model: str = LIVE_MODEL) -> list:
    """traces.jsonl from the same run: one trace per question, as span_record() writes them."""
    spans = []
    for n, (prompt, completion) in enumerate(LIVE_CHATS if chats is None else chats):
        trace_id, root = f"{n + 1:032x}", f"{100 + n:016x}"
        start = 1766224800_000_000_000 + n * 3_000_000_000
        base = {"trace_id": trace_id, "parent_id": root, "status": "UNSET", "start": start}
        spans += [
            {**base, "name": "embeddings gemini-embedding-001", "span_id": f"{200 + n:016x}",
             "kind": "CLIENT", "ms": 310.2, "attributes": {
                 "gen_ai.operation.name": "embeddings", "gen_ai.provider.name": "gcp.gemini",
                 "gen_ai.request.model": "gemini-embedding-001"}},
            {**base, "name": "retrieve", "span_id": f"{300 + n:016x}", "kind": "INTERNAL",
             "ms": 41.7, "attributes": {"assistant.k": 4, "assistant.top_score": 0.71}},
            {**base, "name": f"chat {model}", "span_id": f"{400 + n:016x}", "kind": "CLIENT",
             "ms": 1180.5, "attributes": {
                 "gen_ai.operation.name": "chat", "gen_ai.provider.name": "gcp.gemini",
                 "gen_ai.request.model": model, "gen_ai.response.model": model,
                 "gen_ai.usage.input_tokens": prompt, "gen_ai.usage.output_tokens": completion,
                 "assistant.cost_usd": (prompt * 0.30 + completion * 2.50) / 1e6}},
            {**base, "name": "ask", "span_id": root, "parent_id": None, "kind": "INTERNAL",
             "ms": 1560.0, "attributes": {"assistant.no_answer": False,
                                          "assistant.citations": ["git-undo#8"]}},
        ]
    return spans


def _git(learner: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", *args],
                   cwd=learner, check=True, capture_output=True)


def write_live_run(learner: Path, calls: list | None = None, spans: list | None = None,
                   commit: bool = True, **top) -> None:
    """Write live_run.json (as `course live` would) and traces.jsonl, and commit both."""
    record = {"slug": SLUG, "when": "2026-12-20T10:00:00+00:00",
              "upstream_host": "generativelanguage.googleapis.com",
              "calls": live_calls() if calls is None else calls, **top}
    (learner / WORK / "live_run.json").write_text(json.dumps(record, indent=2) + "\n")
    lines = live_spans() if spans is None else spans
    (learner / WORK / "traces.jsonl").write_text("".join(json.dumps(s) + "\n" for s in lines))
    if commit:
        _git(learner, "add", f"{WORK}/live_run.json", f"{WORK}/traces.jsonl")
        _git(learner, "commit", "-q", "-m", "Live run")


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write(learner, 7)
    write_live_run(learner)


def solve_required(learner: Path) -> None:
    """Tasks 1-6: Task 7 isn't done."""
    write(learner, 6)
    write_live_run(learner)
