# Observability and tracing

Your course assistant works: it finds chunks of the lessons, asks a model,
and cites its sources. Now imagine it's in use, and someone says "it was slow
this morning", or "it gave me a wrong answer about `git stash`", or your bill
doubles. With `print()` you can't answer any of that. You need to know, for
each question it was asked, which steps ran, how long each took, how many
tokens it sent, what it cost, and what went wrong.

That's **observability**: you can ask a running program a question about its
behaviour and get the answer from what it recorded, without changing the code
first. In this module you'll add a layer around the assistant that records
**logs**, **traces** and **costs**, view the traces in **Phoenix**, a tracing
tool you run in Docker, and find the slow step from the numbers:

```
$ uv run python work/llm-observability/observe.py --report
question                                           ms embed tok  in tok out tok     cost $
How do I undo my last commit?                   118.4         8    1180      62   0.000509
What does a KeyError mean?                       70.6         6    1105      48   0.000452
...
What's a good recipe for pasta?                  53.1         8       0       0          -

step                         calls   p50 ms   p95 ms
embeddings course-embed         10     48.7     76.0
retrieve                        10      8.2     33.0
chat course-model                8      2.5      7.2
Slowest step: embeddings course-embed
```

(Your times will differ: they depend on your computer, and on what else it's
doing.)

It builds on *Retrieval-augmented generation (RAG)*, where you built the
question-answering bot this assistant grew from, and on *Evals 1: test sets and
metrics*, whose test-case format you'll reuse in the last, optional task.

Everything runs on your own computer, against the course's **fake model**: a
small server that answers like a real model API, with replies recorded in
advance, and that makes real embeddings with a small model on your computer.
In the last required task you run it on a real model, so you'll need a free
key of your own (Google Gemini or OpenRouter) or Ollama (see *Your project*).

Start the module now, so your files are ready while you read:

```bash
uv run course start llm-observability
```

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt. The lines under
  it are what Python shows back. Lines starting with `...` are the rest of a
  block: press Enter on an empty `...` line to run the block.
- Commands like `uv ...` or `cp ...` with no `>>>` in front: type them in the
  **terminal**. If you see `>>>`, type `exit()` first.
- Other code blocks: Python code for a file.

## Logs, metrics and traces

There are three kinds of record a program can keep about itself. People call
them the three **signals**:

- **Logs**: lines of text, each with a time and a **level** that says how
  much it matters. "Asked 'How do I undo my last commit?' in 0.42 s." Good for
  "what happened, in what order".
- **Metrics**: numbers counted or measured over time, like requests a minute,
  or the 95th-percentile response time (see *p50 and p95*). Cheap to keep for years, good for
  graphs and alarms, but a metric can't tell you about one request.
- **Traces**: the story of one request, step by step: it took 1.6 s, of which
  0.3 s embedding the question, 0.04 s searching, and 1.2 s waiting for the
  model, which used 1,180 tokens. Good for "why was **this** one slow, or
  wrong".

An LLM app needs traces more than most programs, because one question is
several calls to other services, each slow, each billed by the token, and each
able to fail on its own. You'll write logs in Task 1 and traces from Task 2 on;
in Task 5 you'll compute metrics (percentiles) from your traces.

![A lighthouse with its near wall cut away: a spark of light climbs from the door through a workshop, a library and the lamp room, and glass tubes light up along its path, one long tube for the whole climb and a shorter one in each room with a gauge beside it, while the keeper writes in a logbook below: one question's journey, step by step, timed and written down.](images/keeper-sees-inside.webp)

## Start the fake model

The fake model needs a terminal of its own, because it keeps running, waiting
for requests, until you stop it.

1. Open a **second terminal**: click the `+` in the terminal panel.
2. In it, in the course folder, run:

   ```bash
   uv run course fake-llm llm-observability
   ```

   You'll see:

   ```
   Fake model server for llm-observability, with course-model, course-embed
     Loading the embedding model...
     OpenAI-compatible base URL: http://127.0.0.1:8100/v1
     Anthropic-style messages:   http://127.0.0.1:8100/v1/messages
     Embeddings:                 http://127.0.0.1:8100/v1/embeddings, with course-embed
     Any key that isn't empty works, for example course-test-key. It never calls a real model.
   Ready: http://127.0.0.1:8100/v1  (press Ctrl+C to stop it)
   ```

3. Leave it running, and go back to your **first** terminal for everything
   else.

It answers chat requests from recorded replies, and embedding requests
(`course-embed`) with real vectors from a small model, BAAI's
bge-small-en-v1.5, running on your computer. For each request, it prints a
line like `POST /v1/chat/completions -> 200  (rule 'undo-grounded')`: the
rule is the recorded reply it chose.

If it says `Port 8100 is already in use`, a fake model is already running in
another terminal, maybe one you started for an earlier module. The message
says which module it serves when it can tell; the first line in that terminal
always does:

- **`llm-observability`**: it's this module's. Use that one.
- **Another module** (like `llm-rag`): its recorded replies are for that
  module, so every answer here would come back wrong. Click in its terminal,
  press **Ctrl+C**, and run the command above again.
- If you can't find it, run this one on another port:
  `uv run course fake-llm llm-observability --port 8101`. Then use `8101` in
  place of `8100` in `LLM_BASE_URL` in `work/llm-observability/.env`.

## Your .env file

The assistant reads its settings from a file called `.env`, not from the code,
so the same code can talk to the fake model now and a real one later. Copy the
example, in the course folder:

```bash
cp work/llm-observability/.env.example work/llm-observability/.env
```

```
LLM_BASE_URL=http://127.0.0.1:8100/v1
LLM_API_KEY=course-test-key
LLM_MODEL=course-model
LLM_EMBED_MODEL=course-embed
LOG_LEVEL=INFO
OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=SPAN_ONLY
```

The first four are the model API, your key, the chat model and the embedding
model. `LOG_LEVEL` is for Task 1, and the last line for *Privacy*. (The file
also has comments: lines starting with `#`, which nothing reads. The last one
is a setting for Task 3, turned off until then.)

`course-test-key` only works with the fake model, so it's no secret. A real key
is, and it goes in a `.env` file too. So a `.env` file must **never** be
committed. The `.gitignore` at the top of the course folder has a line `.env`,
which covers a `.env` in any folder. Check that Git ignores yours:

```bash
git check-ignore -v work/llm-observability/.env
```

```
.gitignore:21:.env	work/llm-observability/.env
```

The line names the rule that ignores the file (the line number may differ in
your copy). If the command prints nothing, put a line `.env` back in the
`.gitignore` at the top of the course folder. The checks fail if Git tracks a
`.env` file.

In Task 6 you'll put a real model's settings in a second `.env`, at the top of
the course folder. The assistant reads the one in `work/llm-observability/`
first, then the one at the top, and a setting it already has is never
replaced, so trying your code keeps using the fake model.
`uv run course live` sets the real ones itself, before your code starts. So:

| When you run | It talks to | Settings from |
|---|---|---|
| `observe.py`, or the `>>>` prompt | the fake model | `work/llm-observability/.env` |
| `uv run course live llm-observability` (Task 6) | your real model | the `.env` at the top of the course folder |
| `uv run course check llm-observability` | the checks' own fake model | neither: the checks set their own |

A real key only ever goes in the top one.

## Logging with levels

Python's `logging` module writes lines like this one:

```
2026-12-22 03:44:05,680 INFO __main__: Asked 'How do I undo my last commit?' in 0.15 s
```

Every line has a **level**. From least to most serious:

| Level | For | In this module |
|---|---|---|
| `DEBUG` | details you only want while hunting a bug | the ids of the chunks retrieved |
| `INFO` | normal events worth a line | each question, and how long it took |
| `WARNING` | something odd, but the program carries on | "I don't know", and why |
| `ERROR` | something failed | the model API answered 503 |

You choose a level when you set logging up, and every line **below** it is
dropped. At `INFO` you see INFO, WARNING and ERROR lines; at `WARNING`, only
the last two; at `DEBUG`, everything. So you can log generously at DEBUG, and
it costs nothing until you need it. The level comes from a setting, here
`LOG_LEVEL` in `.env`, so you can turn on DEBUG without changing the code.

Three rules make logging work in a program with more than one file:

1. **Each file gets its own logger**, named after the file:
   `log = logging.getLogger(__name__)` at the top, then `log.info(...)`,
   `log.debug(...)`. `__name__` is the module's name (`assistant`, or
   `__main__` for the file you ran), and it's printed on each line, so you
   can see where a line came from. `logging.info(...)` without a logger of
   your own goes through the **root** logger, named `root`, which tells you
   nothing.
2. **Configure logging once, in the program that runs**, never in a file that
   others import. `logging.basicConfig()` does it: the level, and the format of
   each line. A library that configured logging would fight with every program
   that uses it.
3. **Pass the values as arguments**: `log.info("Asked %r in %.2f s", question,
   seconds)`, not an f-string. The `%r` and `%.2f` are filled in only if the
   line is really written, so a dropped DEBUG line costs almost nothing.

```python
level = os.environ.get("LOG_LEVEL") or "INFO"
logging.basicConfig(level=level.upper(), force=True,
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
```

`level=` takes a level's name as text, like `"DEBUG"`. `force=True` matters:
`basicConfig()` does **nothing at all** if logging was already set up (by a
test runner, a web server, or an earlier call), and `force=True` replaces the
old setup instead. Without it, your `LOG_LEVEL` is silently ignored there.

Libraries log too. `httpx` logs every request at INFO, and `httpcore`, which it
uses underneath, logs a dozen lines per request at DEBUG. Turn them down, or
DEBUG drowns in them:

```python
for noisy in ("httpx", "httpcore"):
    logging.getLogger(noisy).setLevel(logging.WARNING)
```

**Never log a secret**: not the key, not the settings dictionary (it holds the
key), not the request's headers. Anyone who can read the logs could use it.
And don't log whole prompts at INFO: they're long, and with real users they
can hold personal data (see *Privacy*).

**Structured logs.** The lines above are for people. A service in production
usually writes each log line as **one JSON object** instead, like
`{"time": "...", "level": "INFO", "logger": "__main__", "message": "Asked",
"question": "...", "seconds": 0.15, "trace_id": "..."}`, so a log store can
search and filter by field ("every ERROR with status 503 in the last hour")
instead of by matching text. Putting the trace's id in each line links a log
line to its trace: inside a span, `format(trace.get_current_span().get_span_context().trace_id, "032x")`
is the same 32 hex digits your trace shows (see *Spans and traces*), so you
could log `log.info("Asked %r (trace %s)", question, trace_id)` and search
Phoenix for that id. You'd do it with a `logging.Formatter` subclass that
`json.dumps` the record, or a library such as `python-json-logger`. This
module keeps the text format, which is easier to read while you learn.

## Spans and traces

A **span** is one step of the work, timed: it has a name, a start time and an
end time. A **trace** is all the spans of one request. Spans nest: a span
started while another is open becomes its **child**, and the span with no
parent is the **root**. One question to your assistant makes a trace like
this:

```
ask                              1.56 s   (the root: the whole question)
├── embeddings course-embed      0.31 s   (POST /embeddings: the question's vector)
├── retrieve                     0.04 s   (search the index, on your computer)
└── chat course-model            1.18 s   (POST /chat/completions)
```

Each span also carries:

- **Attributes**: key–value pairs about it, like the model's name, the tokens
  used, the chunk ids. Keys are dotted names, like `gen_ai.request.model`;
  values are text, numbers, `True`/`False`, or lists of one of those.
- **A status**: `UNSET` (the default: nothing went wrong), `OK`, or `ERROR`.
- **Events**: things that happened at a moment during the span, like an
  exception (see *Errors on a span*).
- **A kind**: `CLIENT` for a call to another service (the two model calls),
  `SERVER` for handling a call from outside, `INTERNAL` (the default) for work
  inside your program.
- **Ids**: every trace has a 128-bit **trace id** (32 hex digits: the digits 0
  to 9 and the letters a to f, as in Git's commit ids), and every
  span a 64-bit **span id** (16 hex digits). A child stores its parent's span
  id. That's how a tool rebuilds the tree from spans that arrive in any order.

**Context propagation.** A trace can cross programs. When your code calls a
service that's traced too, it sends a header saying which trace and span the
call belongs to, so the other side's spans join the same trace. The standard
header, from the W3C's Trace Context recommendation, is `traceparent`:
`00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01` is the version
(`00`), the trace id, the parent span's id, and flags (`01`: this trace is
being recorded). OpenTelemetry's HTTP client instrumentation adds it to your
requests for you. The model APIs here don't send their spans back to you, so
your trace stops at the `chat` span: from outside, the provider is one span.

## OpenTelemetry's parts

**OpenTelemetry** (OTel) is the open standard for traces, metrics and logs,
and the Python packages that implement it. It's vendor-neutral: you write your
spans once, and send them to whichever tool you like (Phoenix, Jaeger,
Grafana, Langfuse, Datadog...). Its parts:

- **The API** (`opentelemetry-api`): what code calls to make spans:
  `tracer.start_as_current_span(...)`, `span.set_attribute(...)`. A library can
  use only the API: with no SDK set up, its spans cost nearly nothing and go
  nowhere.
- **The SDK** (`opentelemetry-sdk`): what makes the spans real, and sends them
  somewhere. You set it up once, in the program that runs.
- **The tracer provider** (`TracerProvider`): the SDK's centre. It makes
  tracers, and passes every finished span to its processors.
- **A tracer**: what you start spans with, `provider.get_tracer("observe")`.
  Its name says which code made the spans.
- **A span processor**: gets each span when it starts and ends, and hands
  finished ones to an exporter, one at a time or in batches (see *Sending
  spans: processors and exporters*).
- **An exporter**: sends spans somewhere: over the network with **OTLP**
  (the OpenTelemetry protocol) to a tool like Phoenix, to the terminal, to a
  list in memory (the checks use that), or to a file of your own (Task 4).
- **The resource**: attributes about the program itself, attached to every
  span it sends. The one every tool reads is `service.name`.

```python
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider

resource = Resource.create({"service.name": SERVICE})
provider = TracerProvider(resource=resource)
tracer = provider.get_tracer("observe")

with tracer.start_as_current_span("ask") as span:
    span.set_attribute("assistant.k", 4)
    ...  # a span started in here is a child of "ask"
```

`start_as_current_span()` starts a span, makes it the **current** span while
the `with` block runs (so spans started inside it become its children), and
ends it when the block ends. `trace.get_current_span()` (with `from
opentelemetry import trace`) gives you whichever span is current, from
anywhere: Task 4 uses it to add tokens to a span from inside `assistant.py`.

In a real service you'd also call `trace.set_tracer_provider(provider)` once
at startup, so every library's spans go through it. Python lets you set that
**once** per program, though, which makes it awkward in tests that build a
provider again and again. Your code here doesn't set it: `main()` asks your
`setup_tracing()` for a provider, and passes its tracer to every step. The
checks do the same with their own, which is how they read your spans.

## The GenAI conventions

Spans are only useful if tools understand them. OpenTelemetry's **semantic
conventions** fix the names: an HTTP span's status code is
`http.response.status_code`, not `status` in one program and `code` in
another. For calls to generative AI models there are the **GenAI
conventions**. A model call's span:

- is a `CLIENT` span, named `{operation} {model}`, like
  `chat gemini-3.5-flash-lite` or `embeddings gemini-embedding-001`;
- has `gen_ai.operation.name` (`chat`, `embeddings`, ...),
  `gen_ai.provider.name`, and `gen_ai.request.model`, the model you asked for;
- when the reply comes, `gen_ai.response.model` (the model that answered,
  which can differ: a provider may answer `models/gemini-3.5-flash-lite`, or a
  dated version), `gen_ai.usage.input_tokens` and
  `gen_ai.usage.output_tokens`;
- `gen_ai.response.finish_reasons`: why the model stopped, like `["stop"]`
  or `["length"]` (out of tokens), worth recording when you want to spot
  answers cut short (your code doesn't have to);
- on an error, `error.type` (see *Errors on a span*).

`gen_ai.provider.name` has well-known values, such as `openai`, `gcp.gemini`
(Gemini's API), `anthropic`, `aws.bedrock`; the conventions say to use one of
those when it applies, and a name of your own otherwise. The given
`provider_name(base_url)` guesses it from `LLM_BASE_URL`, and says
`openai_compatible` for the fake.

Two things to know about them, as of December 2026:

- **They're still in "Development".** Names can change between versions
  (`gen_ai.provider.name` replaced `gen_ai.system`, for example). In June 2026
  they moved out of the main conventions into a repository of their own,
  `open-telemetry/semantic-conventions-genai`, whose first release, v0.1.0,
  came out in November 2026. Pin the version you follow, and read the
  changelog when you upgrade.
- **There's a second convention, OpenInference**, from Arize, with names like
  `llm.model_name`, `llm.token_count.prompt` and an `openinference.span.kind`
  of `LLM`, `EMBEDDING` or `RETRIEVER`. Phoenix was built on it. Since version
  15.10 (May 2026), Phoenix also **converts `gen_ai.*` attributes** to
  OpenInference as spans arrive: your `chat` span shows up as an LLM span
  with its model and tokens, your `embeddings` span as an EMBEDDING span. So
  you write the OpenTelemetry standard, and Phoenix reads it.

Your own attributes need names too. Don't invent `gen_ai.*` ones: that
namespace belongs to the conventions. Use a prefix of your own. This module
uses `assistant.*`: `assistant.k`, `assistant.top_score`,
`assistant.chunk_ids`, `assistant.citations`, `assistant.no_answer`,
`assistant.cost_usd`.

## Errors on a span

When an exception leaves a `start_as_current_span()` block, OpenTelemetry
records it for you before the span ends: an `exception` **event** on the span,
with the exception's type, message and traceback, and the span's status set
to `ERROR`. The exception carries on up, to the parent span (which records it
too) and to your caller. So the one thing to do is **let it go**: catch it to
add something, then `raise` it again. Swallow it, and the trace says
everything went fine.

The GenAI conventions add one attribute: **`error.type`**, a short,
low-cardinality name for what went wrong (one of a few possible values, not a
whole message), so a tool can count errors by kind.
For a failed HTTP call it's the status code, as text:

```python
try:
    reply = assistant.chat(client, model, messages)
except assistant.AssistantError as err:
    span.set_attribute("error.type", str(err.status))  # like "503"
    raise
```

The same applies to logs: log the error at ERROR, with the status, and
`raise` again. A function that logs an error and then returns as if nothing
happened hides it from its caller.

## Privacy

A trace can hold far more than timings. The GenAI conventions define
`gen_ai.input.messages` and `gen_ai.output.messages` for the whole prompt and
reply. They're **opt-in**: off unless you turn them on, because prompts carry
what users typed, and that can be names, email addresses, health questions or
pasted secrets. Your traces then sit in a tracing tool, often kept for weeks,
readable by everyone with access, and maybe hosted by another company.

OpenTelemetry's own GenAI instrumentations read one setting for it,
`OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT`: `NO_CONTENT` (the
default) records no content, and `SPAN_ONLY`, `EVENT_ONLY` or `SPAN_AND_EVENT`
record it on spans, on events, or both. Your code follows the same setting
for the one piece of content it records, the **question**: the given
`capture_content()` is `True` only when it's `SPAN_ONLY` or `SPAN_AND_EVENT`,
and only then does the `ask` span get `assistant.question`. Your `.env` turns
it on, because the questions here are made up and you'll want to see them in
Phoenix; with real users, think before you do. Either way, the prompt itself,
the system message and the chunks never go in a span.

## Phoenix in Docker

**Phoenix**, from Arize, is an open-source tool for LLM traces: it receives
spans over OTLP, keeps them, and shows each trace as a tree, with models,
tokens and costs. It runs on your computer, in Docker (see *Multi-service apps
with Docker Compose*). This compose file runs it:

```yaml
services:
  phoenix:
    image: arizephoenix/phoenix:23.2.0
    ports:
      - "127.0.0.1:6006:6006"  # the web page, and OTLP over HTTP at /v1/traces
      - "127.0.0.1:4317:4317"  # OTLP over gRPC
    environment:
      PHOENIX_ENABLE_AUTH: "false"  # no login: it only listens on this computer
```

- **The image is pinned**: `23.2.0`, released on 2026-12-18. `latest` would
  give you a different Phoenix next month. The download is about 330 MB, and
  it takes about 1.5 GB on disk once unpacked.
- **Port 6006** serves the web page **and** receives OTLP over HTTP, at
  `http://localhost:6006/v1/traces`. Port 4317 receives OTLP over gRPC (a
  binary protocol programs use to call each other), another way to send the
  same spans; your code uses HTTP, but it's standard to publish
  both.
- **`PHOENIX_ENABLE_AUTH: "false"`.** Since Phoenix 21.0 (November 2026), the
  Docker image asks for a login by default, and refuses spans that don't
  carry an API key. That's right for a shared server, and in the way on your
  own computer. Turn it off **only** together with the next point.
- **`127.0.0.1:` in front of each port** publishes it on this computer only.
  Without it, Docker publishes on every network your computer is on, and with
  the login off, anyone on the same Wi-Fi could read your traces.
- **Where the traces go**: Phoenix keeps them in a SQLite file inside the
  container. `docker compose down` deletes the container, and the traces with
  it. To keep them, mount a volume at `/root/.phoenix` (or point
  `PHOENIX_WORKING_DIR` at one). Here, losing them is fine: run the questions
  again.

Phoenix puts traces in **projects**. It reads the project's name from a
resource attribute, `openinference.project.name`, and puts spans without one
in a project called `default`. So your resource carries both names:

```python
resource = Resource.create({"service.name": SERVICE, "openinference.project.name": SERVICE})
```

Run it from the course folder (`-f` says where the file is), wait a few
seconds, and open the page:

```bash
docker compose -f work/llm-observability/compose.yaml up -d
```

Then go to [http://localhost:6006](http://localhost:6006). In a Codespace,
the **Ports** tab lists 6006: click the globe icon next to it. When you're
done with Phoenix:

```bash
docker compose -f work/llm-observability/compose.yaml down
```

**Hosted alternatives.** You don't have to run your own. Langfuse, LangSmith,
Arize AX, Honeycomb, Datadog and others receive the same OTLP spans as hosted
services, most with a free tier: you change the exporter's endpoint and add an
API key in a header, and your code stays the same. That's the point of
writing OpenTelemetry instead of one tool's own SDK. What differs is where your
data lives, how long it's kept, what it costs at your volume, and how well each
one shows LLM spans. The course uses Phoenix because it runs on your computer
with no account.

## Sending spans: processors and exporters

The provider hands finished spans to its **span processors**, and each
processor to its **exporter**. Two processors come with the SDK:

- **`SimpleSpanProcessor`** exports each span the moment it ends, and your
  code waits while it does. Fine for a fast exporter, like a file on disk or a
  list in memory. Over the network, every span would make your code wait for a
  round trip.
- **`BatchSpanProcessor`** puts ended spans in a queue, and a background
  thread (a second line of work inside your program, running alongside your
  code) sends them in batches: every 5 seconds by default, or as soon as 512
  are waiting. Your code never waits. It's the one to use for OTLP. Its
  defaults: a 5,000 ms delay (`OTEL_BSP_SCHEDULE_DELAY`), batches of 512, a
  queue of 2,048 spans (more than that, and new spans are dropped). The OTLP
  exporter gives each request 10 seconds (`OTEL_EXPORTER_OTLP_TIMEOUT`)
  before it gives up.

**The OTLP exporter** sends spans over HTTP:

```python
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

if os.environ.get("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT"):
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
```

`OTLPSpanExporter()` reads where to send from the environment, so the address
lives in `.env`, not in code:

- `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` is used exactly as written, so it ends
  in `/v1/traces`: `http://localhost:6006/v1/traces` for Phoenix.
- `OTEL_EXPORTER_OTLP_ENDPOINT` is a base: the exporter adds `/v1/traces` to
  it (and `/v1/metrics` for metrics).
- With neither, it sends to `http://localhost:4318/v1/traces`, the standard
  OTLP port. Nothing listens there in this course, so each export fails and
  logs an error. That's why the exporter is added **only** when the variable
  is set.

A provider can have several processors: the same span can go to Phoenix and
to a file (Task 4).

**Sampling.** A busy service makes millions of spans a day, and keeping all of
them costs money. **Sampling** keeps some: `OTEL_TRACES_SAMPLER=traceidratio`
with `OTEL_TRACES_SAMPLER_ARG=0.1` keeps a random 10% of traces, decided when
each trace starts (**head sampling**); the default, `parentbased_always_on`,
keeps them all, and follows the caller's decision when a `traceparent` says
the trace is or isn't recorded. Deciding at the start can't know which traces
will turn out slow or failed, which are the ones you want; **tail sampling**
decides after a trace ends, in a separate service such as the OpenTelemetry
Collector, and keeps every error and every slow trace plus a share of the
rest. An LLM app makes few, expensive requests, so keeping every trace is
usually fine at first. This module keeps them all.

## Flush before you exit

`BatchSpanProcessor` sends spans in the background, every 5 seconds. So when
`main()` returns, the last spans are probably still in its queue. What
happens to them depends on how the program ends:

- `TracerProvider` registers a function with Python's `atexit`, which runs
  when the program ends normally, and sends what's waiting. So a script that
  just ends is usually fine.
- But `atexit` functions don't run when the program is **killed**: by a
  signal it doesn't handle (`SIGTERM`, which is how Docker and most servers
  stop a program), by a crash of Python itself, or by `os._exit()`. Those
  spans are lost, and they're often the interesting ones: the last requests
  before something went wrong.
- And a long-running program (a server, a notebook, a test run that calls
  `main()`) doesn't end at all: the spans wait for the next 5-second tick.

So say it yourself, at the point where the work is done:

```python
try:
    ...  # the questions
finally:
    provider.shutdown()  # sends every span still waiting, then stops
```

`provider.shutdown()` asks each processor to send everything it holds (a
"force flush"), waits for it, and shuts the exporters down. `finally` runs it
even when a question raised an error, and those spans matter most. There's
also `provider.force_flush()`, which sends without shutting down, for a
server that keeps running; the OpenTelemetry spec says to call it only when
you need to, since the batch processor sends on its own.

**`finally` isn't enough on its own for SIGTERM.** A signal that Python has
no handler for ends the program on the spot: no `finally` block runs, and no
`atexit` function either. So a program that should flush when it's stopped
**handles SIGTERM**, by turning it into an ordinary exit. Then the exit
unwinds through every `with` and `finally` on its way out, like an error
would:

```python
import signal

def stop_on_sigterm(signum, frame):
    raise SystemExit(128 + signum)  # 143: the usual exit code after SIGTERM

signal.signal(signal.SIGTERM, stop_on_sigterm)
```

Your starter does exactly this, at the bottom of `observe.py`, before it
calls `main()`. (Ctrl+C sends a different signal, SIGINT, which Python
already turns into a `KeyboardInterrupt` error, so `finally` runs then too.)
`SIGKILL` (`docker kill`, or a container that ignores SIGTERM for 10
seconds) can't be handled at all: nothing saves those spans. A web framework
usually has a shutdown hook of its own (FastAPI's `lifespan`, for example),
and that's where `provider.shutdown()` goes in a server.

## Tokens and cost

Model APIs charge by the **token**, with different prices for **input**
(prompt) tokens and **output** (completion) tokens, written as dollars per
**million** tokens. Gemini's paid-tier prices (from
[aistudio.google.com/docs/pricing](https://aistudio.google.com/docs/pricing),
read on 2026-12-20) are in `PRICES` in your starter:

```python
PRICES = {
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "gemini-embedding-001": (0.15, 0.0),
    ...
}
```

So one call's cost is:

```
cost = (input_tokens × input price + output_tokens × output price) / 1,000,000
```

For the undo question, on the fake (priced like Gemini 3.5 Flash-Lite): 1,180
input tokens and 62 output tokens are (1,180 × 0.30 + 62 × 2.50) / 1,000,000 =
(354 + 155) / 1,000,000 = **$0.000509**. That looks like nothing, but a
thousand questions a day is about 51 cents a day, and it's the shape that
matters:

- **Input tokens are most of the prompt, and most of it is the chunks.** The
  question is about a dozen tokens; the four chunks are about a thousand. Each
  extra chunk you retrieve costs on every question.
- **Output tokens cost about 8 times as much each** (2.50 against 0.30). A
  model that rambles costs more than one that's brief.
- **"I don't know" is free**: it never calls the model.
- **Embedding a question costs almost nothing**: about 10 tokens, at $0.15 per
  million. Even embedding the whole course once (about 200,000 characters,
  so some tens of thousands of tokens) costs under a cent. This module leaves
  embedding cost out of the totals.

Gemini's **free tier** costs nothing, within its rate limits. `PRICES` shows
what the same calls would cost on the paid tier, which is what you'd plan
with. Prices change: date them, as the comment in your starter does. A model
`PRICES` doesn't know gets a cost of `None`, not `0`: an unknown cost that
looks free is worse than one that says it's unknown. (Phoenix works out costs
too, from its own price table of common models, so it may show a cost for
Gemini's models even before your code does.)

The tokens come from the reply's `usage`: `prompt_tokens` and
`completion_tokens` for a chat call. An embeddings reply may have
`usage.prompt_tokens` too. The fake sends it; **Gemini sends no usage for
embeddings**, so on Gemini your embedding spans will have no tokens. Code that
reads usage must cope with it missing.

## Your own exporter

Any class that subclasses `SpanExporter` and has an `export(spans)` method is
an exporter. `export()` gets a list of finished spans and gives back
`SpanExportResult.SUCCESS` (or `FAILURE`). Yours writes each span as one line
of JSON, to `traces.jsonl`: a format, called **JSON Lines**, that you can add
to without reading the file first, read a line at a time, and commit.

A finished span (a `ReadableSpan`) has what you need, but not in a shape
`json.dumps()` can write:

| Key | From the span | Note |
|---|---|---|
| `"name"` | `span.name` | |
| `"trace_id"` | `format(span.context.trace_id, "032x")` | a big integer; as 32 hex digits it matches what tools show |
| `"span_id"` | `format(span.context.span_id, "016x")` | 16 hex digits |
| `"parent_id"` | `format(span.parent.span_id, "016x")` | `span.parent` is `None` for the root: then `None` |
| `"kind"` | `span.kind.name` | `"CLIENT"` or `"INTERNAL"` |
| `"start"` | `span.start_time` | nanoseconds since 1970 |
| `"ms"` | `(span.end_time - span.start_time) / 1_000_000` | how long it took: nanoseconds to milliseconds |
| `"status"` | `span.status.status_code.name` | `"UNSET"`, `"OK"` or `"ERROR"` |
| `"attributes"` | `dict(span.attributes)` | a list attribute comes back as a tuple; JSON writes it as a list |

A JSON line from your file, for the `retrieve` step:

```json
{"name": "retrieve", "trace_id": "9654b26071aceb583a495e1daf079230", "span_id": "d743badf1d156d6a", "parent_id": "d9bc4661079b87a2", "kind": "INTERNAL", "start": 1797911649581181000, "ms": 4.026, "status": "UNSET", "attributes": {"assistant.k": 4, "assistant.top_score": 0.7962920949170207, "assistant.chunk_ids": ["git-undo#8", "git-undo#9", "git-commits#6", "git-undo#17"]}}
```

Open the file with `"a"` (append), never `"w"`: `export()` is called again for
every span, and `"w"` would empty the file each time. The file lives beside
`observe.py`; `--all` and `--live` delete it first, so it holds one run's
traces, and a single question adds to it.

Spans arrive **in the order they end**, so a child comes before its parent:
`embeddings`, `retrieve`, `chat`, then `ask`. To put a trace back together,
group lines by `trace_id`, and find each span's parent by `parent_id`.

## p50 and p95

"The chat call takes 1.2 seconds" hides the fact that it doesn't always. Ask
the same thing ten times and you get ten times. Two numbers describe them
well:

- **p50**, the **median**: half the calls were faster, half slower. The
  typical call.
- **p95**: 95% of the calls were at least this fast. The slow calls your
  users notice. A page that loads in 1 s at p50 but 9 s at p95 makes one
  visit in twenty miserable.

The **average** (the mean) is a poor summary of times. One very slow call
pulls it up: for 3, 4, 5, 6, 7, 8, 9, 11, 12 and 40 ms, the mean is 10.5 ms,
slower than seven of the ten calls, while the p50 is 7 ms.

To compute a percentile by the **nearest-rank** method, sort the values, and
take the one at position ⌈p / 100 × n⌉, counting from 1 (⌈ ⌉ rounds up, which
is `math.ceil()`):

| | p50 | p95 |
|---|---|---|
| position, for n = 10 | ⌈0.50 × 10⌉ = 5 | ⌈0.95 × 10⌉ = 10 |
| sorted values: 3 4 5 6 **7** 8 9 11 12 **40** | 7 | 40 |

With 10 values, p95 is simply the slowest one: a percentile needs enough
values to mean much. With 100 values, p95 is the 95th; with 1,000, the 950th.
(Other methods, like `statistics.quantiles()`, interpolate between two
values, and give slightly different numbers. Nearest-rank always gives one of
your real values.)

Your report gives each **step** its p50 and p95, and names the slowest step:
the one with the highest p50. On the fake, the chat replies are recorded and
come back at once. The embedding is real (a small model on your CPU), but the
fake remembers each text's vector: the first `--all` after you start the fake
embeds the ten questions, and embedding is the slowest step; run it again and
the vectors come from memory, and `retrieve` (Python comparing the question
with 256 vectors) is often the slowest. Both are right: your report says
what really happened. On a real model it's usually the chat call: in Task 6,
compare.

## From a bad trace to an eval case

Traces don't only show what's slow. They show what went **wrong**, one
question at a time, with everything needed to understand why. Run `--all` and
look at the stash question's answer:

```
Where can I put my unfinished changes before switching branches?  (top score 0.80)
Commit your changes before you switch branches, so they aren't lost.
```

No sources, and it never says `git stash`. The trace says why. The `ask`
span has `"assistant.citations": []`, and the `retrieve` span lists the chunks
the model was given:

```
"assistant.chunk_ids": ["git-branches#4", "git-branches#14", "git-branches#1", "git-branches#3"]
```

All four are from the right lesson, but none is the chunk about `git stash`,
`git-branches#5`. Retrieve six instead of four and you see why:

| Rank | Chunk | Score |
|---|---|---|
| 1 | git-branches#4 | 0.800 |
| 2 | git-branches#14 | 0.789 |
| 3 | git-branches#1 | 0.788 |
| 4 | git-branches#3 | 0.776 |
| 5 | **git-branches#5** | **0.772** |
| 6 | git-conflicts#13 | 0.769 |

The right chunk ranks **fifth**, 0.004 behind the fourth: just outside `k=4`.
So the model had nothing about stashing, and answered from what it knew.

A bad trace you've understood is the best test case you can get: a real
question that really failed. Turn it into an **eval case**, in the same format
as in *Evals 1: test sets and metrics*, one JSON object per line:

```json
{"id": "t01", "question": "Where can I put my unfinished changes before switching branches?", "lesson": "git-branches", "phrase": "saves them in a hidden shelf", "must_say": "git stash"}
```

- `"lesson"`: the lesson that answers it.
- `"phrase"`: a few words copied exactly from the chunk that answers it (here,
  from its sentence about what `git stash` does). A chunk's id can change when
  the lessons are re-chunked; its words don't.
- `"must_say"`: words a right answer can't do without.
- For a question the lessons don't answer, `"lesson"`, `"phrase"` and
  `"must_say"` are all `null`, and the right answer is "I don't know".

The case passes when a retrieved chunk is from that lesson and holds the
phrase, the answer says `must_say` (ignoring capitals), and a citation is from
that lesson. Then the loop is: the case **fails** with the code as it was,
you make a fix, the case **passes**, and it stays in the test set so the bug
can't come back unnoticed. The fix here is to retrieve more chunks, `K = 6`.
That fix has a price: two more chunks in every prompt, so on a real model
more input tokens on every question. (On the fake, only the stash question's
tokens change, because its replies, tokens and all, are recorded in advance,
and only the stash question gets a different reply.) Run your other eval cases too
before you keep a fix: a change that saves one question can break another.

## Real models

The checks only ever use the fake model, but the assistant works with any
provider that has an OpenAI-compatible API for chat **and** embeddings. Only
the settings change, never your code:

| Provider | `LLM_BASE_URL` | `LLM_MODEL` | `LLM_EMBED_MODEL` |
|---|---|---|---|
| Google Gemini (free key) | `https://generativelanguage.googleapis.com/v1beta/openai/` | `gemini-3.5-flash-lite` | `gemini-embedding-001` |
| OpenRouter (free models end in `:free`) | `https://openrouter.ai/api/v1` | a `:free` chat model | a `:free` embedding model, like `nvidia/nemotron-3.5-embed-1b:free` |
| Ollama, on the machine your code runs on | `http://localhost:11434/v1` | `llama3.2:3b` | `nomic-embed-text` |

`LLM_MODEL` and `LLM_EMBED_MODEL` are names exactly as the provider's model
list writes them. Model names change over time: if you get a 404, ask the
provider for its list, `GET` on `/models` under your `LLM_BASE_URL` with your
key, and copy a name from it.

A few things differ from the fake:

- **The first run embeds the whole course.** The index is 256 chunks of
  lessons, sent in 3 embedding requests (100, 100 and 56).
  Gemini's free tier counts each **text**, not each request: that's 256 of
  its 100 a minute and 1,000 a day. So the first index on Gemini takes two or
  three minutes, with 429s that the assistant waits out by itself (`(embeddings:
  429, trying again in 30 s)`). The vectors are kept in `.cache/assistant/` in
  the course folder, one file per embedding model and size, shared by every
  module, so you pay the 256 once: later runs (and other modules with the same
  model and `LLM_EMBED_DIMENSIONS`) embed only the questions.
- **Scores differ.** Each embedding model scores similarity on its own scale.
  The assistant says "I don't know" when the best chunk scores under
  `ASSISTANT_MIN_SCORE`, 0.70 unless you set it, which is right for the fake's
  model (Gemini's is 0.65, set in Task 6). If a real model says "I don't
  know" to questions the lessons answer, look at the `(top score ...)` that
  `observe.py` prints after each question: the answerable questions score higher than the pasta and Kubernetes ones. Pick a value
  between the two groups, and put it in the `.env` at the top of the course
  folder, as `ASSISTANT_MIN_SCORE=` and your value. Never in the one in your module
  folder: that one is read first, and would replace it in live runs too.
- **The slow step changes.** A real chat call takes about a second or more;
  embedding one question over the network takes a fraction of that.
- **No embedding tokens on Gemini**, whose embeddings replies carry no usage
  (see *Tokens and cost*).
- **Rate limits.** Free tiers allow only so many requests a minute. The given
  `ask_patiently()` waits and tries again when it hears 429. Each try is a
  trace of its own: the failed one has an ERROR `chat` span with
  `error.type` `"429"`, which is the trace working as it should.

A real key is a secret: it stays in `.env`, which Git ignores. Never paste it
into your code, a commit, a log line or a span. If a key ever gets committed,
delete it from the file and commit, and treat the key as leaked even if you
never pushed: the old commit still holds it, in your Git history. Delete it on
the provider's website, and make a new one.

## Functions

The rules from *Your first Python functions* still hold. A few things to know
for this module:

- **Keep the `def` lines as the starter has them.** `ask(client, index,
  settings, question, tracer, k=K)` has a parameter with a **default**: `main()`
  calls it without `k`, and the checks pass `k=2`, `k=4` or `k=6`. Use the
  parameter in your code, not the constant `K`.
- **Use the `tracer` you're given.** Every step function gets one: start its
  spans with `tracer.start_as_current_span(...)`. A tracer from anywhere else
  (`trace.get_tracer(...)`, or a provider of your own) sends spans somewhere
  the checks, and `main()`'s exporters, never see.
- **`return` gives a value back**; `print()` only shows it. Every function you
  write returns its result: `setup_tracing()` returns the provider,
  `span_record()` a dictionary, `percentile()` a number. (`main()`,
  `show_summary()` and `report()` print: they're given.)
- **Some code is given, and some given code you change.** `embed_question()`,
  `retrieve()` and `call_model()` work already; Task 2 asks you to wrap each in
  a span, keeping what it does. Keep the constants (`SERVICE`, `QUESTIONS`,
  `LIVE_QUESTIONS`) as they are: the fake's recorded replies depend on them.
- **Raising an error** stops the function and hands the problem to whoever
  called it (*Errors and exceptions*). Here you'll mostly **re-raise**: catch
  an `AssistantError` to log it or add `error.type`, then `raise` on its own,
  which raises the same error again.

## Try your function

Make sure the fake model is running in your second terminal, and that you've
made your `.env` (see *Your .env file*). To run the whole thing, from the
course folder:

```bash
uv run python work/llm-observability/observe.py "How do I undo my last commit?"
uv run python work/llm-observability/observe.py --all
uv run python work/llm-observability/observe.py --report
```

The first asks one question, the second the ten `QUESTIONS`, and the third
(from Task 4) reads `traces.jsonl` and prints the tables. To try one function
on its own, open the prompt with your file loaded:

```bash
uv run python -i work/llm-observability/observe.py
```

Your functions are ready to use, and so is the given code: `assistant` (the
assistant file, already imported), `QUESTIONS`, `TRACES`, `PRICES`,
`read_traces()`... Most functions need settings, a client and an index first:

```python
>>> settings = assistant.load_settings()
>>> client = assistant.connect(settings)
>>> index = assistant.build_index(client, settings)
```

The prompt loads your file **once**, when it starts. After you edit and save
`observe.py` (or `assistant.py`), type `exit()` and run the same command again
(the Up arrow key brings it back). The new prompt has forgotten every name you
typed, so each task's example starts with the lines that make them again.

Don't leave test lines like `print(ask(...))` at the bottom of your file. The
checks load your whole file, and a stray line runs as soon as it loads.

## Reading an error

Read a traceback from the bottom up: the last line says **what** went wrong,
the `File` lines above it say **where**. An error from the model API reads
`AssistantError: the model API answered ...`, with the provider's own message
after it. These are the ones you'll meet:

| Last line | What it usually means |
|---|---|
| `httpx.ConnectError: [Errno 111] Connection refused` | Nothing is listening there. Is the fake model running in your second terminal? (The `Errno` number varies: 61 on a Mac.) |
| `AssistantError: the model API answered 502: ... couldn't reach localhost:11434: [Errno 111] Connection refused` | In Task 6, with Ollama: Connection refused on port 11434 means Ollama isn't running on the machine your code runs on. Start it, and in a Codespace, install it there (see Task 6). |
| `AssistantError: LLM_BASE_URL, LLM_API_KEY, LLM_MODEL, LLM_EMBED_MODEL isn't set...` (or some of them) | There's no `.env` in `work/llm-observability/`, or it's missing a line: copy `.env.example` to `.env`. |
| `NotImplementedError` | A function you haven't written yet, or one it calls. The traceback's `File` lines name it. |
| `ValueError: Unknown level: 'VERBOSE'` | `LOG_LEVEL` must be a level's name: `DEBUG`, `INFO`, `WARNING` or `ERROR`. |
| A warning `Invalid type dict for attribute '...' value`, and the attribute is missing | A span attribute must be text, a number, `True`/`False`, or a list of one kind of those. Not a dictionary, and not `None`. |
| `WARNING ... Transient error HTTPConnectionPool(host='localhost', port=6006): ... Failed to establish a new connection`, then `ERROR ... Failed to export spans batch due to timeout, max retries or shutdown.` | Your OTLP exporter can't reach anything (the port may say 4318, the default). Is Phoenix running (`docker compose ... up -d`)? Is `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` set, and does it end in `/v1/traces`? If you've stopped Phoenix, put the `#` back in front of that line. |
| An export error that mentions `401` or `Unauthorized` | Phoenix's login is on: `PHOENIX_ENABLE_AUTH: "false"` is missing from `compose.yaml`. Add it, then `docker compose ... up -d` again. |
| `Bind for 127.0.0.1:6006 failed: port is already allocated` | Another Phoenix (or another program) already uses port 6006. `docker ps` lists the running containers; stop the other one. |
| `json.decoder.JSONDecodeError` reading `traces.jsonl` | A line isn't one JSON object: each span must be `json.dumps(...)` then `"\n"`. Delete the file and run `--all` again. |
| `httpx.ReadTimeout: timed out` | No answer within the assistant's 60 seconds (`LLM_TIMEOUT`). With Ollama on a CPU it's usually embedding the lessons, 100 chunks a request, which can take minutes per request: add `ASSISTANT_EMBED_BATCH=10` to the `.env` at the top of the course folder and run it again, which carries on where it stopped (see Task 6's Ollama steps). If it's a chat call, add `LLM_TIMEOUT=600` there. |
| `AssistantError: the model API answered 401: ...` | No key, or a wrong one: check `LLM_API_KEY` in the `.env` your run uses. |
| `AssistantError: the model API answered 402: ...` | The key's project has billing turned on but no credit. Make a key in a new project, on the free tier. |
| `AssistantError: the model API answered 429: ...` | A real model's free tier allows only so many requests a minute, and `ask_patiently()` already waited and tried again. Wait a minute, then run it again. If the message says "per day", it's the daily limit (on Gemini, 1,000 embedded texts): run it again tomorrow, and it carries on from the cache, since the vectors made so far are saved. |
| `AssistantError: the model API answered 404: ...` | The model's name is wrong, or the model is gone: see *Real models* for how to list the names. |

A warning about `HF_TOKEN` or unauthenticated requests when the fake model
starts is harmless: the embedding model it downloads is public.

## Your project

You'll build the layer in `work/llm-observability/observe.py`, around the
course assistant in `assistant.py` beside it. Your folder has:

- `observe.py`: the starter. At the top, the settings (`SERVICE`, `K`,
  `PRICES`, `QUESTIONS`...), then a function for each piece you write, each
  with `raise NotImplementedError` ("not written yet") inside, the three step
  functions and other helpers, ready-made, and `main()`, ready-made. Each
  piece you change is marked with its task.
- `assistant.py`: the course assistant, the same file as in the other modules
  that use it. Tasks 1 and 4 ask for one small change each.
- `.env.example`: the fake model's settings.

You'll add three files: `compose.yaml` (Task 3), `traces.jsonl` (written by
your code; you commit the one from Task 6), and `eval_cases.jsonl` (Task 7).

**Before you start: the last required task needs a real model.** Tasks 1 to 5
run on the fake model, but Task 6 runs your layer on a real one, and the
module isn't complete without it. For that you need either a free API key
(Google Gemini or OpenRouter: a sign-up in the browser, no card) or Ollama,
which runs small models on the machine your code runs on, with no key (a
download of about 2 GB). Task 6 walks you through both. Task 3 also needs
Docker, as in *Multi-service apps with Docker Compose*. Phoenix's image takes
about 1.5 GB and can take several minutes to download, so start the download
now, in another terminal, and it'll be ready by Task 3: `docker pull
arizephoenix/phoenix:23.2.0`.

You started the module at the top of this lesson. (If not, run
`uv run course start llm-observability` now.)

**First, the quiz.** Answer the questions in
`work/llm-observability/quiz.yaml`, then check it:

```bash
uv run course check llm-observability
```

The project is only graded once the quiz passes. Wrong answers come with a link
to the section to re-read.

**How every task works.** Write the task's code, **save**, **try** it with the
fake model running (see *Try your function*), then commit, check and push:

```bash
git add work/llm-observability
git commit -m "llm-observability: <the task>"
uv run course check llm-observability
git push
```

Commit before you check: some checks read your last commit, and GitHub grades
only what you push. The checks don't use your fake model or your `.env`: they
start their own fake model, and set their own settings. The first check run
embeds the lessons with the fake's model, which takes about a minute; after
that, about half a minute. Each task gets a ✓ when its checks pass. The
checker points at the next unfinished task and explains what's wrong.

### Task 1: Log with levels

```bash
LOG_LEVEL=DEBUG uv run python work/llm-observability/observe.py "How do I undo my last commit?"
```

```
2026-12-22 03:44:05,501 INFO assistant: Indexed 256 chunks: 0 embedded, 256 from the cache.
2026-12-22 03:44:05,676 DEBUG __main__: Retrieved git-undo#8, git-undo#9, git-commits#6, git-undo#17
2026-12-22 03:44:05,680 INFO __main__: Asked 'How do I undo my last commit?' in 0.15 s

How do I undo my last commit?  (top score 0.80)
Run `git reset --soft HEAD~1`: it undoes your last commit and keeps its changes staged [git-undo#8]. If you've already pushed it, use `git revert <hash>` instead, which adds a new commit that reverses it [git-undo#8, git-undo#9].
Sources: git-undo#8, git-undo#9
```

(`LOG_LEVEL=DEBUG` in front of a command sets it for that command only, and
beats the one in `.env`. The first time, the index line says `256 embedded,
0 from the cache`: the fake embeds the lessons once, which takes a minute.)

1. Make your `.env` and check Git ignores it (see *Your .env file*), if you
   haven't yet.
2. Write `setup_logging()` (see *Logging with levels*): the level from
   `LOG_LEVEL`, `"INFO"` when it isn't set; `logging.basicConfig()` with
   `level=level.upper()`, `force=True` and the format
   `"%(asctime)s %(levelname)s %(name)s: %(message)s"`; and `httpx` and
   `httpcore` turned down to WARNING.
3. Write `ask(client, index, settings, question, tracer, k=K)`. It does what
   `assistant.answer()` does, through the three given steps, and gives back the
   same dictionary:
   - `start = time.perf_counter()`.
   - `vector = embed_question(client, settings, question, tracer)`, then
     `chunks = retrieve(index, vector, k, tracer)`.
   - `log.debug("Retrieved %s", ", ".join(chunk["id"] for chunk in chunks))`.
   - `result = {"question": question, "answer": assistant.NO_ANSWER,
     "citations": [], "chunks": chunks, "model": None, "usage": None}`.
   - If `chunks[0]["score"] < settings["min_score"]`: log a WARNING that says
     "I don't know", with the best score and the minimum. Otherwise:
     `reply = call_model(client, settings, question, chunks, tracer)`,
     `text = reply["choices"][0]["message"].get("content") or ""`, and
     `result.update(answer=text, citations=assistant.cite(text, chunks),
     model=reply.get("model"), usage=reply.get("usage"))`.
   - Put the steps in a `try:`, with `except assistant.AssistantError as
     err:` that logs at ERROR with `err.status` and the time so far, then
     `raise`.
   - At the end, `log.info("Asked %r in %.2f s", question,
     time.perf_counter() - start)`, and return `result`.
4. In your `assistant.py`: add `import logging` with the other imports, a
   logger of its own, `log = logging.getLogger(__name__)`, below `NO_ANSWER`,
   and turn the `print(f"Indexed ...", file=sys.stderr)` at the end of
   `build_index()` into `log.info("Indexed %d chunks: %d embedded, %d from the
   cache.", ...)` with the same three numbers. Don't call `basicConfig()` in
   it: `observe.py` configures logging for both.
5. Run the example above, then the same with `LOG_LEVEL=WARNING` and the
   pasta question: the only log line should be the WARNING (the question and
   "I don't know" are still printed, as always). Then commit, check
   and push. The first time, `git status` lists only the new folder,
   `work/llm-observability/`. To see the files in it, run `git status -uall`
   (`-u` for untracked, `all` for every file): it should list `observe.py`,
   `assistant.py`, `quiz.yaml` and `.env.example`, but **not** `.env`:

   ```bash
   git status -uall
   git add work/llm-observability
   git commit -m "llm-observability: log with levels"
   uv run course check llm-observability
   git push
   ```

### Task 2: Trace every request

```bash
uv run python -i work/llm-observability/observe.py
```

```python
>>> settings = assistant.load_settings()
>>> client = assistant.connect(settings)
>>> index = assistant.build_index(client, settings)
>>> from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
>>> provider = setup_tracing(TRACES)
>>> memory = InMemorySpanExporter()
>>> provider.add_span_processor(SimpleSpanProcessor(memory))
>>> result = ask(client, index, settings, "How do I undo my last commit?", provider.get_tracer("try"))
>>> [span.name for span in memory.get_finished_spans()]
['embeddings course-embed', 'retrieve', 'chat course-model', 'ask']
>>> dict(memory.get_finished_spans()[2].attributes)
{'gen_ai.operation.name': 'chat', 'gen_ai.provider.name': 'openai_compatible', 'gen_ai.request.model': 'course-model', 'gen_ai.response.model': 'course-model', 'gen_ai.usage.input_tokens': 1180, 'gen_ai.usage.output_tokens': 62}
>>> dict(memory.get_finished_spans()[3].attributes)
{'assistant.question': 'How do I undo my last commit?', 'assistant.no_answer': False, 'assistant.citations': ('git-undo#8', 'git-undo#9')}
```

`InMemorySpanExporter` keeps spans in a list, which is how you (and the
checks) can look at them. The spans come in the order they **ended**: the
three steps, then `ask`.

1. Write `gen_ai_attributes(operation, model, base_url)`: a dictionary with
   `gen_ai.operation.name`, `gen_ai.provider.name` (from the given
   `provider_name(base_url)`) and `gen_ai.request.model` (see *The GenAI
   conventions*).
2. In `setup_tracing(traces)`, replace the marked line: a `Resource` with
   `"service.name": SERVICE`, a `TracerProvider(resource=resource)`, and
   `return provider` (see *OpenTelemetry's parts*).
3. Wrap each given step in a span, keeping what it does:
   - `embed_question()`: `with tracer.start_as_current_span(f"embeddings
     {model}", kind=SpanKind.CLIENT) as span:`, then
     `span.set_attributes(gen_ai_attributes("embeddings", model,
     settings["base_url"]))`, and the call inside the `with`.
   - `retrieve()`: a span named `"retrieve"` (an ordinary INTERNAL span), with
     `assistant.k`, `assistant.top_score` (the best chunk's score) and
     `assistant.chunk_ids` (a list of the ids).
   - `call_model()`: a CLIENT span named `f"chat {model}"`, with
     `gen_ai_attributes("chat", ...)`; after the reply,
     `gen_ai.response.model` (the reply's `"model"`) and
     `gen_ai.usage.input_tokens` and `gen_ai.usage.output_tokens` (its
     `usage`'s `prompt_tokens` and `completion_tokens`), each only if the
     reply has it.
   - In both model calls, catch `assistant.AssistantError as err`, set
     `error.type` to `str(err.status)`, and `raise` (see *Errors on a span*).
4. In `ask()`, put everything in `with tracer.start_as_current_span("ask") as
   span:`, so the three steps become its children. Task 1's `try:` goes
   **inside** the `with`, so an error is logged, then passes through the
   `ask` span, which records it; the INFO line and `return result` stay at the
   end of the function, after the `with`. Add `assistant.question`
   only `if capture_content():` (see *Privacy*), and, once the answer is in,
   `assistant.no_answer` (`True` for "I don't know") and
   `assistant.citations`. Keep Task 1's logging.
5. Try the example above, and the pasta question: its trace has no `chat`
   span, since it never reaches the model. Then commit, check and push:

   ```bash
   git add work/llm-observability
   git commit -m "llm-observability: trace every request"
   uv run course check llm-observability
   git push
   ```

### Task 3: View traces in Phoenix

1. Make `work/llm-observability/compose.yaml` with the compose file from
   *Phoenix in Docker*, and start Phoenix:

   ```bash
   docker compose -f work/llm-observability/compose.yaml up -d
   ```

2. In `setup_tracing()`, add `"openinference.project.name": SERVICE` to the
   resource, and, only when `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` is set,
   `provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))` (see
   *Sending spans: processors and exporters*).
3. At the end of `main()`, replace the `pass` under `finally:` with
   `provider.shutdown()` (see *Flush before you exit*). It's the one line of
   `main()` you change.
4. In `work/llm-observability/.env`, take the `#` off the line
   `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://localhost:6006/v1/traces`, and run
   all ten questions:

   ```bash
   uv run python work/llm-observability/observe.py --all
   ```

5. Open [http://localhost:6006](http://localhost:6006) and the
   `course-assistant` project. There's one trace per question. Open one: the
   `ask` span with its three children, the `chat` span with its model and
   tokens. Find the two "I don't know" traces, with no `chat` span. Then look
   at the stash question's trace, and keep it in mind for Task 7.
6. Commit, check and push:

   ```bash
   git add work/llm-observability
   git commit -m "llm-observability: view traces in Phoenix"
   uv run course check llm-observability
   git push
   ```

   The check doesn't need Phoenix: it reads your `compose.yaml`, and sends your
   spans to a small OTLP receiver of its own, as Phoenix would get them. It
   also checks that they all arrived **before** `main()` returned, and in
   batches. Stop Phoenix when you're done with it (`docker compose -f
   work/llm-observability/compose.yaml down`), and put the `#` back in front of
   the endpoint line in `.env` while Phoenix isn't running, or each run logs an
   export error.

### Task 4: Cost and tokens per step

```python
>>> cost("course-model", 1180, 62)
0.000509
>>> cost("gemini-3.5-flash-lite", 1_000_000, 0)
0.3
>>> cost("llama3.2:3b", 1180, 62)
>>>
```

(The last gives back `None`, which the prompt doesn't show.)

1. Write `cost(model, input_tokens, output_tokens)` (see *Tokens and cost*):
   take `"models/"` off the front of the name (`model.removeprefix("models/")`:
   Gemini sometimes adds it), give back `None` for a model `PRICES` doesn't
   have, and otherwise the cost in dollars.
2. In `call_model()`, after the tokens, add `assistant.cost_usd` to the span:
   the `cost()` of the model that answered (the reply's `"model"`, or `model`
   if it has none), with the reply's tokens. Only when it isn't `None`, and
   only on the chat span: the embedding's cost is left out (see *Tokens and
   cost*).
3. In your `assistant.py`, record the embedding's tokens: add `from
   opentelemetry import trace` with the imports, and in `embed()`, after the
   line `data = sorted(...)`, read `usage = response.json().get("usage") or
   {}`, and `if "prompt_tokens" in usage:`, set `gen_ai.usage.input_tokens` on
   `trace.get_current_span()`. That's your `embeddings` span, open around the
   call. (When `build_index()` embeds the lessons, no span is open, and
   setting an attribute on "no span" does nothing.)
4. Write `span_record(span)` and `JsonlExporter.export(spans)` (see *Your own
   exporter*), and in `setup_tracing()`, add
   `provider.add_span_processor(SimpleSpanProcessor(JsonlExporter(traces)))`.
5. Write `summary(spans)`: one row per trace, in the order the traces appear
   in the file, each a dictionary with `"question"` (the root span's
   `assistant.question`, or `None`), `"ms"` (the root span's), `"embed_tokens"`
   (the embedding span's input tokens), `"input_tokens"` and `"output_tokens"`
   (the chat span's), and `"cost"` (the sum of the spans' `assistant.cost_usd`,
   which only the chat span has,
   or `None` if none has one). The root span is the one whose `parent_id` is
   `None`; the others tell you what they are by `attributes["gen_ai.operation.name"]`:
   `"embeddings"` or `"chat"` (`retrieve` has none). An attribute that's
   missing counts as 0 tokens. A dictionary keyed
   by `trace_id` keeps the order the traces first appear.
6. Run `--all`, then `--report`. The summary should look like the one at the
   top of this lesson; under it, `(The step table comes in Task 5.)`. Check your costs by
   hand for one question. Then commit, check and push (Git doesn't ignore
   `traces.jsonl`; commit it or not, as you like, until Task 6):

   ```bash
   git add work/llm-observability
   git commit -m "llm-observability: cost and tokens per step"
   uv run course check llm-observability
   git push
   ```

### Task 5: Find the slow step

```python
>>> percentile([12.0, 3.0, 7.0, 40.0, 5.0, 9.0, 8.0, 6.0, 11.0, 4.0], 50)
7.0
>>> percentile([12.0, 3.0, 7.0, 40.0, 5.0, 9.0, 8.0, 6.0, 11.0, 4.0], 95)
40.0
```

1. Write `step_times(spans)`: a dictionary from each step's name to the list
   of its `"ms"`, for every span whose parent is an `ask` span (so the three
   steps, and never `ask` itself). First collect the `span_id`s of the `ask`
   spans in a set.
2. Write `percentile(values, p)` by the nearest-rank method (see *p50 and
   p95*). Sort with `sorted(values)`, which makes a new list: `values.sort()`
   would reorder the caller's list.
3. Write `slowest_step(spans)`: the name in `step_times(spans)` with the
   highest p50, worked out from the data. `max()` with a `key=` function
   compares the names by what the function gives back for each:
   `max(times, key=lambda name: percentile(times[name], 50))`. (A `lambda` is
   a one-line function with no name, as in *Dictionaries and sets*, where
   `sorted(..., key=...)` works the same way.)
4. Run `--all`, then `--report`:

   ```
   step                         calls   p50 ms   p95 ms
   embeddings course-embed         10     48.7     76.0
   retrieve                        10      8.2     33.0
   chat course-model                8      2.5      7.2
   Slowest step: embeddings course-embed
   ```

   That's from the course's test computer, a Mac with Apple silicon that was
   busy with other work, on the first `--all` after starting the fake. Yours
   will differ, and on a second run `retrieve` is often the slowest instead:
   *p50 and p95* says why, and both are right. The `chat` step has 8 calls: the
   two "I don't know" questions never reach the model. The check makes each
   step slow in turn, and your `slowest_step()` must find whichever it is.
5. Commit, check and push:

   ```bash
   git add work/llm-observability
   git commit -m "llm-observability: find the slow step"
   uv run course check llm-observability
   git push
   ```

### Task 6: Run it on a real model

The last required task. So far your layer has only traced the fake model,
whose chat replies are recorded and come back instantly. Now run it on a real
model, with a free key of your own or Ollama. Your code doesn't change: only
the settings do.

The checks can't call a real model (they have no key, and a real model's
answers change every run), so this task is checked through **two records** of
the same run. `uv run course live llm-observability` runs your code on your
real model, through a small recorder on your computer, and writes
`work/llm-observability/live_run.json`: for each request, the status, the
model, the tokens used, and the first 300 characters of the reply, never your
key or the messages. And your own code writes `traces.jsonl`, as always. The
check compares them: the same number of answered chat calls, the same models,
and the same tokens.

It runs `uv run python work/llm-observability/observe.py --live`: the first
five `QUESTIONS`, so **5 chat requests** and **5 embedding requests**, plus, the
first time you use an embedding model, the 256 lesson chunks (see *Real
models*). On Gemini, which counts each embedded text, that's 256 the first
time, which means two or three minutes of 429s the assistant waits out, then
one per question: 5 embeddings and 5 chat requests a run after that, well
within the free tier. With Ollama there's no limit to count.

1. **Get a free key.** Pick one:
   - **Google Gemini** (the default): go to
     [aistudio.google.com/apikey](https://aistudio.google.com/apikey), sign in
     with a Google account, and click **Create API key**. The free tier needs no
     card. If a request ever fails with 402, the key's project has billing
     turned on with no credit: make a key in a new project instead.
   - **OpenRouter**: sign up at [openrouter.ai](https://openrouter.ai), and make
     a key on the **Keys** page of your account settings. Use a free chat model
     and a free embedding model (their ids end in `:free`).

   No key, or don't want one? Use Ollama: see the end of this task.
2. **Fill in `.env` at the top of the course folder**, next to
   `curriculum.toml` (not the one in `work/llm-observability/`: that one stays
   on the fake model). If you made it in an earlier module, it's already there:
   check it has an `LLM_EMBED_MODEL` line. If not, make it by copying the
   example, and check that Git ignores it **before** your key goes in. In the
   course folder:

   ```bash
   cp work/llm-observability/.env.example .env
   git check-ignore -v .env
   ```

   ```
   .gitignore:21:.env	.env
   ```

   (The line number may differ.) If it prints nothing, put the line `.env`
   back in the `.gitignore` at the top of the course folder, and run it again.
   Now open the new `.env` in the editor and replace its four `LLM_` lines
   with your provider's lines, all of them, with your own key in place of
   `paste-your-key-here`. For Gemini, that's these six:

   ```
   LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
   LLM_API_KEY=paste-your-key-here
   LLM_MODEL=gemini-3.5-flash-lite
   LLM_EMBED_MODEL=gemini-embedding-001
   LLM_EMBED_DIMENSIONS=768
   ASSISTANT_MIN_SCORE=0.65
   ```

   `LLM_EMBED_DIMENSIONS=768` asks Gemini for shorter vectors (768 numbers, not 3072), the
   size the deployment module needs too. `ASSISTANT_MIN_SCORE=0.65` is Gemini's "I don't
   know" threshold at that size, measured on this course's lessons: questions they answer
   scored 0.654 to 0.762, others mostly under 0.65. Check it against your own questions.

   For OpenRouter, `LLM_BASE_URL=https://openrouter.ai/api/v1` and free
   models as `LLM_MODEL` and `LLM_EMBED_MODEL`.
3. **Run it**, in the course folder:

   ```bash
   uv run course live llm-observability
   ```

   It prints each question's answer with its top score, then your summary
   table, then the recorder's summary: how many requests, which models, how
   many tokens. The first time, it embeds the lessons first, which takes a
   little while.
4. **Read it.** If most answers are "I don't know", your embedding model
   scores lower than the fake's: set `ASSISTANT_MIN_SCORE` (see *Real
   models*), and run it again. Then `uv run python
   work/llm-observability/observe.py --report`: which step is slowest now? How
   does a real model's token count compare with the fake's, and what would the
   five questions cost on the paid tier? If Phoenix is running and your
   endpoint line is on, the traces are there too.
5. **Commit both records**, check, and push:

   ```bash
   git add work/llm-observability
   git commit -m "llm-observability: run it on a real model"
   uv run course check llm-observability
   git push
   ```

   The check wants at least 3 answered chat requests, and a `traces.jsonl`
   from the same run. If you run `observe.py` again on the fake afterwards,
   it rewrites `traces.jsonl`: run `uv run course live llm-observability`
   again before you commit.

If the run stops with 429 even after `ask_patiently()`'s retries, the free
tier's limit was hit: wait a minute and run it again. If the message says
**per day**, it's the daily limit: run it again tomorrow. The vectors made so
far are saved, so the next run carries on from the cache. 401 or 403 means the key is wrong. Any other status: read the
message the provider sent, which the run prints.

**No key? Run the models with Ollama.** Ollama runs small open models, with an
OpenAI-compatible API and no account. `localhost` in `LLM_BASE_URL` means the
machine your code runs on, so Ollama must run **there**:

1. Install it and start it.
   - **In a GitHub Codespace**, install it inside the Codespace. In a
     terminal: `curl -fsSL https://ollama.com/install.sh | sh`. Then open
     another terminal (the `+`), run `ollama serve` in it, and leave it
     running, like the fake model.
   - **On your own computer** (Mac, Windows or Linux), use the normal
     installer from [ollama.com/download](https://ollama.com/download). It
     starts Ollama for you.

   If you ran Ollama in Docker in *Open models: Hugging Face and Ollama*, that
   works too: start it again with the same `docker compose -f ... up -d`, and
   run the `ollama` commands below with `docker compose -f ... exec ollama` in
   front.
2. Pull a chat model and an embedding model: `ollama pull llama3.2:3b` (about
   2 GB) and `ollama pull nomic-embed-text` (about 270 MB). `ollama list`
   shows them once the pulls have finished. A chat model you pulled for an
   earlier module, like `smollm2:360m-instruct-q4_K_M`, works too: put its name in
   `LLM_MODEL`. Its answers will be worse; the traces will be just as good.
3. In the `.env` at the top of the course folder (make it and check Git
   ignores it as in step 2, if you haven't yet):

   ```
   LLM_BASE_URL=http://localhost:11434/v1
   LLM_API_KEY=ollama
   LLM_MODEL=llama3.2:3b
   LLM_EMBED_MODEL=nomic-embed-text
   ASSISTANT_EMBED_BATCH=10
   ```

   Ollama ignores the key, but it can't be empty. `ASSISTANT_EMBED_BATCH`
   is for a CPU: step 4 says why.
4. Run `uv run course live llm-observability`, and carry on from step 4 above.
   On a CPU, the first run is slow: it embeds all 256 lesson chunks, and
   one request of 100 chunks took 241 s on a computer with 2 CPU cores. The
   assistant waits 60 s for each reply (`LLM_TIMEOUT`), then stops with
   `httpx.ReadTimeout`. `ASSISTANT_EMBED_BATCH=10` sends 10 chunks a request
   instead of 100: a tenth of the work each, so roughly 25 s on that
   computer. The first run still takes several minutes. The assistant saves
   the vectors after every request, so if a run stops partway, running it
   again carries on where it stopped; after that, they all come from the
   cache. If a `chat` call times out instead, add `LLM_TIMEOUT=600` to the
   same `.env` (600 seconds). Your trace's `chat` spans show how long each
   answer took. If the run says it `couldn't reach localhost:11434` (`Connection
   refused`), Ollama isn't running on this machine: go back to step 1.

### Task 7: Turn a bad trace into an eval case

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

```python
>>> settings = assistant.load_settings()
>>> client = assistant.connect(settings)
>>> index = assistant.build_index(client, settings)
>>> provider = setup_tracing(TRACES)
>>> tracer = provider.get_tracer("try")
>>> case = {"id": "t01", "question": QUESTIONS[3], "lesson": "git-branches", "phrase": "saves them in a hidden shelf", "must_say": "git stash"}
>>> before = ask(client, index, settings, case["question"], tracer, k=4)
>>> before["answer"], before["citations"]
("Commit your changes before you switch branches, so they aren't lost.", [])
>>> passes(before, case)
False
>>> after = ask(client, index, settings, case["question"], tracer, k=6)
>>> passes(after, case)
True
```

These replies are the fake model's, and this task is meant for the fake, whose
retrieval has this gap on purpose. A real model with its own embeddings may not:
on Gemini (December 2026) the same question is answered well at `k=4`, citing
`git-branches#5`, so there's no bad trace to find. Run `--all` with the module's
own `.env`, which points at the fake.

1. Find the bad trace: run `--all`, and in `traces.jsonl` (or Phoenix) find the
   answered question with `"assistant.citations": []`. Look at its `retrieve`
   span's chunk ids (see *From a bad trace to an eval case*).
2. Make `work/llm-observability/eval_cases.jsonl` with one line: the case for
   that question, with `"lesson"`, a `"phrase"` of 3 to 10 words copied exactly from one line
   of the `git-branches` lesson's sentence about `git stash` (in
   `data/course-lessons.jsonl`, or retrieve with `k=6` and read the chunk's
   `"text"`), and `"must_say"`.
3. Write `passes(result, case)`: for a case whose `"lesson"` is `None`, whether
   the answer is `assistant.NO_ANSWER`; otherwise, whether a retrieved chunk
   has that `"lesson"` and holds the phrase, the answer holds `must_say`
   (compare both in lower case), and a citation's lesson (the part before `#`)
   is that lesson.
4. Make the fix: change `K = 4` to `K = 6` at the top of `observe.py`, with a
   comment saying why. Run `--all` again: the stash question now answers with
   `git stash`, and cites `git-branches#5`. Compare its input tokens in the
   summary with before. (`--all` rewrites `traces.jsonl` with the fake's
   traces: step 5 keeps them out of your commit.)
5. Commit, check and push. Add just the two files you changed: your `--all`
   runs replaced `traces.jsonl` with the fake model's traces, and Task 6 checks
   that the committed one comes from your real-model run. Then `git restore`
   puts the committed one back on your disk too:

   ```bash
   git add work/llm-observability/observe.py work/llm-observability/eval_cases.jsonl
   git commit -m "llm-observability: turn a bad trace into an eval case"
   git restore work/llm-observability/traces.jsonl
   uv run course check llm-observability
   git push
   ```

   (If you haven't done Task 6 yet, `git restore` says the file isn't known
   to Git: that's fine, Task 6's run writes a new one.)

   The check runs your case against your `ask()` with `k=4`, where it must
   fail, and with your `K`, where it must pass.

## What you built

![The same cut-away lighthouse at night, its glass tubes glowing with the trails of many questions and one room glowing brighter than the rest, while the keeper lifts a lantern toward it beside an open logbook and a small scale of copper coins: every question leaves a timed, costed trace, and the numbers point to the slow step.](images/what-you-built.webp)

A layer around the course assistant that lets you see inside it. The long
tube is your `ask` span, and the three shorter ones are its children,
`embeddings`, `retrieve` and `chat`, each timed, with the chat span carrying
its model and tokens. The logbook is your two records: the log lines
`setup_logging()` lets through, and `traces.jsonl`, one JSON line per span
from your own exporter, the same spans Phoenix draws as trees. The coins are
`cost()` on every chat span, and the brightest room is whichever step
`slowest_step()` picks out from the p50s, on the fake or, after Task 6, on a
real model. And if you did Task 7, one bad trace became an eval case that
keeps the stash question from going wrong again unnoticed.

**Something to think about:** one morning, a third of the chat calls hit a
429, and `ask_patiently()` waits and tries again. Every question still gets
its answer, only later. Which of your records would show it first: the log
lines, the traces, or the p95 in your report? And how long should the
assistant keep waiting before it does something else instead?
