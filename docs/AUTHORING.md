# Adding a module

1. Add an entry to `curriculum.toml`. Its position sets the order; `requires`
   lists modules it builds on (used for warnings, never blocking).
   Add `optional = true` for a module learners may skip if they already know the
   topic (e.g. Databases and SQL): it is labelled "(optional)", doesn't count toward
   "modules complete", earns a ⭐ when done, and "Next" passes over it. Say at the
   top of its lesson what later modules assume you know.
   A check may take 120 seconds. Set `check_timeout = <seconds>` for a module whose
   tests need longer (building Docker images, starting a database).
2. Create `modules/<slug>/` with:

   | File | Purpose |
   |---|---|
   | `lesson.md` | The reading. End with a "Your project" section. Quiz questions may only test what's in here. |
   | `quiz.yaml` | Questions (see below). |
   | `starter/` | Copied to `work/<slug>/` by `course start`. Learner-owned from then on. |
   | `tests/test_*.py` | pytest checks for the project. |
   | `hints.md` | Tiered hints in `<details>` blocks, gentle to explicit. |
   | `setup.py` (optional) | `setup(scenario_dir, work_dir)` builds a practice repo in `.scenarios/<slug>/`. |

## The project: tasks that build one thing

A module's hands-on part is one small project built in **3 to 6 required tasks, plus up to 2
optional ones** (a capstone may have more, so that no task goes long without a ✓):

- **Task 1 is a quick win**: almost a copy of a lesson example, so a beginner gets
  a ✓ within minutes.
- **Each task builds on the previous one**: same files, same repo, same story.
  Never a disconnected exercise.
- **Difficulty rises one step at a time.** Each task adds about one new idea or
  combines two the learner has already used.
- **Up to 2 optional tasks come last** (`OPTIONAL = True`): an extension of the
  same project for confident learners. A module is complete without them.

One test file per task, named `tests/test_task<N>_<short_name>.py`:

```python
"""Add up the scores"""          # the task title shown to learners

OPTIONAL = False                     # True for stretch tasks (omit = required)

def test_total_of_empty_list():
    """total([]) is 0"""           # each test is one check within the task
    ...
```

In `lesson.md`, the "Your project" section has a `### Task N: <title>` heading
per task, matching the test file docstrings, with the steps for that task.
`hints.md` groups hints by task too.

Every module needs a reference solution in `tests/solutions/<slug_with_underscores>.py`
(`solve(learner)` completes all required tasks), and its own end-to-end tests in
`tests/test_module_<slug_with_underscores>.py`.

## Quiz questions

```yaml
questions:
  - id: q1
    type: choice        # choice | multi | token
    prompt: What does `git push` do?
    options: {a: ..., b: ...}   # omit for token questions
    see: lesson.md#saving-your-work   # anchor shown when it's wrong
    salt: 3f9a2c1e      # any random string, unique per question
    answers: [<hash>, ...]
```

Never commit plaintext answers. Compute each accepted answer's hash with:

```bash
uv run course hash <slug> <qid> "<answer>"
```

`multi` answers are letters, e.g. `"a,c"`. `token` answers are compared
lowercased with whitespace collapsed; list a hash per accepted variant.

## Tests

Write checks for a beginner reading them, not a programmer:

```python
from course.testing import expect, call, load_solution, git, git_ok, work_dir

def test_greet():
    """greet() builds a greeting"""              # first docstring line = check name
    s = load_solution("solution.py")             # import crashes become friendly messages
    got = call(s.greet, "Ada")                   # NotImplementedError / crashes become friendly too
    expect(got == "Hello, Ada!",                 # the message is ALL a learner sees by default
           f"greet('Ada') should return 'Hello, Ada!' but returned {got!r}.",
           see="lesson.md#strings")
```

- Never hard-code paths: use `work_dir()`, `work_root()` and `module_dir()`.
- Git checks read **committed** state (`git show HEAD:...`, `git log`).
- Scenario and bundle checks assert on content and messages, never on hashes.

### Platform tests in CI

`.github/workflows/platform.yml` runs the platform's own tests (`tests/`) in
four shards per Python version, each its own job, so a run takes minutes
rather than half an hour. [pytest-split](https://jerry-git.github.io/pytest-split/)
picks the shards so they take about the same time, using each test's time in
`.test_durations`. A new test that isn't in the file yet counts as the average
test, so the file only needs refreshing when one shard gets noticeably slower
than the others.

Which Python versions run depends on why the workflow runs. Learners are on
3.12 (`.python-version`, the devcontainer, `check.yml`), so:

- a **pull request** runs only 3.12 (4 jobs);
- a **push to `main`** runs 3.12 and 3.13 (8 jobs);
- a **weekly run** on `main` (Mondays, 06:00 UTC) runs both too, so a newer
  Python's changes show up before the course moves to it (3.13 already
  changed the reason phrase for HTTP 422);
- you can run both on any branch **by hand**:
  `gh workflow run platform.yml --ref <branch>`.

Every CI job uploads the times it measured as an artifact
(`durations-<python>-<group>`). To refresh, take them from a recent green run
on `main` rather than running the whole suite yourself:

```bash
gh run list --workflow platform.yml --branch main --status success --limit 1
gh run download <run-id> -p 'durations-3.12-*' -D /tmp/durations
jq -S --indent 4 -s 'add' /tmp/durations/*/.test_durations > .test_durations
```

Commit `.test_durations` in a `ci:` pull request.

## LLM modules: the fake model server

LLM modules (25 onwards) are graded free and offline. Learners' code calls model APIs with
plain `httpx` (no `openai` or provider SDK), and every check points that code at the course's
fake model server, `src/course/fake_llm.py`. The fake answers like a real provider, from a JSON
script that the module keeps. Live models stay optional: a learner may point the same code at
Gemini's free tier, OpenRouter's free models or a local Ollama with their own key, but no check
ever needs one.

The fake is course-owned. Never copy it into `starter/`: a starter copy would go stale.

### Endpoints

| Endpoint | What it is |
|---|---|
| `POST /v1/chat/completions` | OpenAI-compatible chat completions. `"stream": true` sends server-sent events in OpenAI's chunk format, ending with `data: [DONE]`. |
| `GET /v1/models`, `GET /v1/models/<id>` | The script's models, in OpenAI's list shape. |
| `POST /v1/messages` | Anthropic-style Messages API, for module 26's adapter task. No streaming (a `stream: true` request gets a 400 that says so). |

`base_url` is the OpenAI-style base, `http://127.0.0.1:<port>/v1`: code adds
`/chat/completions` to it. `url` is the root, `http://127.0.0.1:<port>`: Anthropic-style code
adds `/v1/messages`.

**Keys, like a real provider:**

- `/v1/chat/completions` and `/v1/models` want `Authorization: Bearer <key>`.
- `/v1/messages` wants `x-api-key: <key>` and an `anthropic-version` header (any value, for
  example `2026-10-21`, the version in Anthropic's docs on 2026-12-11).
- A missing, empty or malformed key gets a 401 in that provider's error shape. Any key that
  isn't empty is accepted, unless the script sets `api_keys` or the check passes `api_key=`.

**The fake checks requests the way providers do**, and answers 400 with a real-looking error
when:

- `model` or `messages` is missing, `messages` is empty, or a role is unknown;
- an assistant `tool_calls` message isn't followed by one `tool` message for each call id, or a
  `tool` message answers no call. On `/v1/messages`, the same goes for `tool_use` and
  `tool_result` blocks;
- `response_format` is `json_schema` with `"strict": true`, and an object in the schema lacks
  `"additionalProperties": false` or doesn't list every property in `required`;
- the body isn't JSON (for example, it was sent with `data=` instead of `json=`);
- no rule matches and there is no `default`. The error names the last user message, so a learner
  can see what was sent.

It also answers 404 when the script lists `models` and the request names another, and 404 with
a hint for a wrong URL (`/chat/completions` without `/v1`, or `/v1/v1/...`).

### The script: `modules/<slug>/fake_llm.json`

```json
{
  "description": "Explain-my-error helper: replies for module 26",
  "model": "course-model",
  "models": ["course-model", "course-reasoner"],
  "rules": [
    {"name": "rate-limited", "when": {"last_user": "please retry"},
     "replies": [{"error": {"status": 429, "message": "Slow down.", "retry_after": 1}},
                 {"text": "Got it on the second try."}]},
    {"name": "weather", "when": {"tool": "get_weather", "last_role": "user"},
     "reply": {"tool_calls": [{"name": "get_weather", "arguments": {"city": "Paris"}}]}},
    {"name": "weather-answer", "when": {"last_role": "tool"},
     "reply": {"text": "It's 18°C in Paris."}},
    {"name": "extract", "when": {"response_format_type": "json_schema"},
     "reply": {"json": {"name": "Ada", "email": "ada@example.com"}}},
    {"name": "cut-off", "when": {"last_user": "essay"},
     "reply": {"text": "Once upon a", "finish_reason": "length"}},
    {"name": "refuse", "when": {"last_user": "pick a lock"},
     "reply": {"refusal": "I can't help with that."}},
    {"name": "reasoner", "when": {"model": "course-reasoner"},
     "reply": {"text": "42", "usage": {"prompt_tokens": 20, "reasoning_tokens": 300}}},
    {"name": "explain", "when": {"last_user_regex": "(?i)NameError"},
     "reply": {"text": "A NameError means Python doesn't know that name yet."}}
  ],
  "default": {"text": "I'm the course's fake model."}
}
```

Top-level keys (all optional):

| Key | Meaning |
|---|---|
| `model` | The model named in `GET /v1/models` when `models` is absent. Default `course-model`. |
| `models` | The models that exist. A request for any other gets a 404 `model_not_found`. |
| `api_keys` | The only keys accepted. Leave it out to accept any non-empty key. |
| `rules` | A list of rules, tried in order: the **first** match answers. Put specific rules first. |
| `default` | The reply when no rule matches. Without it, no match is a 400 `no_matching_rule`. |
| `description` | A note for authors. Ignored. |

A rule is `{"name": ..., "when": {...}, "reply": {...}}`, or `"replies": [...]` instead of
`"reply"`: the rule's first match gets the first reply, the second gets the second, and the last
one repeats. That's how to script "429, then success" for a retry task. `name` shows up in the
request log and in `requests[i]["rule"]` (the rule's index if it has no name).

`when` lists conditions that must **all** hold. Leave `when` out to match everything.

| Condition | Holds when |
|---|---|
| `api` | `"openai"` (`/v1/chat/completions`) or `"anthropic"` (`/v1/messages`) |
| `model` | the request's `model` equals this |
| `last_user` | the last user message contains this text (ignoring case) |
| `last_user_regex` | `re.search` finds this in the last user message (add `(?i)` to ignore case) |
| `system` / `has_system` | the system prompt contains this text (ignoring case) / there is (or isn't) one. In OpenAI requests, `system` and `developer` messages; in Anthropic ones, the top-level `system` |
| `any_message` | any message, the system prompt included, contains this text (ignoring case) |
| `has_tools` / `tool` | the request has (or hasn't) `tools` / has a tool with this name |
| `has_response_format` / `response_format_type` | the request has a `response_format` / its `type` is this (`json_schema`, `json_object`, `text`). On `/v1/messages`, `has_response_format` means `output_config` is set |
| `stream` | `stream` is (or isn't) true |
| `last_role` | the last message's role: `user`, `assistant`, `system`, `developer` or `tool`. An Anthropic user message made only of `tool_result` blocks counts as `tool` |
| `message_count` / `min_messages` | exactly / at least this many messages (the system prompt counts in OpenAI requests) |
| `params` | each listed top-level field equals this value, e.g. `{"temperature": 0}` |
| `call` | this is the Nth model request the server has answered (1 is the first) |

The "last user message" is the last one a person wrote: tool results don't count.

`call` and `replies` count from when the server started. A check's server is fresh each time,
but a learner's `uv run course fake-llm` keeps running, so a second run of their script carries
on from call N+1. Prefer stateless conditions (`last_role`, `message_count`, `last_user`) for
anything a learner will also try by hand.

A reply holds exactly one of these, except that `text` and `tool_calls` may go together:

| Reply | What the learner's code receives |
|---|---|
| `{"text": "..."}` | `message.content` is the text; `finish_reason` `stop` |
| `{"json": <any JSON value>}` | `message.content` is that value as a JSON **string**, ready for `json.loads` or Pydantic |
| `{"tool_calls": [{"name": "...", "arguments": {...}, "id": "call_x"}]}` | `message.content` is `null`, `message.tool_calls` lists them, `finish_reason` `tool_calls`. `arguments` is sent as a JSON string, as real APIs do. To send arguments that aren't valid JSON, write `arguments` as a string. `id` is optional; ids are made up otherwise |
| `{"refusal": "..."}` | `message.content` is `null`, `message.refusal` is the text, `finish_reason` `stop` |
| `{"error": {"status": 429, "message": "...", "retry_after": 2}}` | that HTTP status with a JSON error body. Optional: `type`, `code`, `param`, `retry_after` (sends `Retry-After`). Types and codes default to OpenAI's documented ones where its docs give them: 400 `invalid_request_error`, 429 `rate_limit_error` (code `null`), 503 `service_unavailable_error`/`server_is_overloaded`. For 401 (`invalid_request_error`/`invalid_api_key`) and 500 (`server_error`) the docs give no type, so these are the course's. Set `type` and `code` yourself when a check depends on them |

Reply modifiers:

- **`finish_reason`**: `"length"` makes a reply cut off by the token limit. Write the cut-off
  text yourself, e.g. half a JSON object. Also `stop`, `tool_calls` or `content_filter`.
- **`usage`**: any of `prompt_tokens`, `completion_tokens`, `reasoning_tokens` and
  `cached_tokens`. Whatever is left out is estimated at about 4 characters a token, which is not
  a real tokenizer, so give exact numbers whenever a check compares them. `completion_tokens`
  **includes** `reasoning_tokens`, as on real reasoning models: with only `reasoning_tokens: 300`
  and the text `"42"`, `completion_tokens` is 301. Every reply carries a full `usage` block:
  `prompt_tokens`, `completion_tokens`, `total_tokens`, `prompt_tokens_details.cached_tokens`
  and `completion_tokens_details.reasoning_tokens`.
- **`delay`**: seconds (up to 30) to wait before answering, to test timeouts.
- **`chunk_delay`**: seconds between streamed chunks.
- **`model`**: the model name in the reply (default: the one the request asked for).

The fake checks the script when it loads it, and names the file, the rule and the unknown key
for any mistake.

**Streaming** (`"stream": true` on `/v1/chat/completions`): `Content-Type: text/event-stream`,
chunked, one `data: {chunk}` event per chunk, separated by blank lines.

1. The first chunk's delta is `{"role": "assistant", "content": ""}`. When the reply has no
   text, `content` is `null`.
2. The text follows in word-sized pieces, as `{"content": "..."}` deltas, or `{"refusal": "..."}`
   for a refusal.
3. Each tool call follows: first `{"index", "id", "type": "function", "function": {"name",
   "arguments": ""}}`, then deltas with only `index` and `function.arguments` fragments.
4. A last chunk has an empty delta and the `finish_reason`.
5. With `"stream_options": {"include_usage": true}`, one more chunk follows, with
   `"choices": []` and the `usage`. Every other chunk then has `"usage": null`.
6. The stream ends with `data: [DONE]`.

An error reply is never streamed: it's the same JSON error as without `stream`.

**`/v1/messages`** uses the same rules and replies, sent in Anthropic's shape:

- `text` and `json` become a `text` block.
- `tool_calls` become `tool_use` blocks, with `input` as an object.
- `stop_reason` is `end_turn`, `max_tokens` (for `"finish_reason": "length"`) or `tool_use`.
- A refusal is `"content": []`, with `stop_reason` `refusal` and `stop_details`.
- Usage is `input_tokens` and `output_tokens`; `output_tokens` includes reasoning tokens.
- An error is `{"type": "error", "error": {"type", "message"}, "request_id"}`. The types are
  `authentication_error`, `rate_limit_error`, `api_error`, `overloaded_error` (529) and so on.

### In checks: `fake_llm()`

```python
from course.testing import expect, fake_llm, load_solution

def test_sends_the_question():
    """ask() sends your question and returns the reply"""
    s = load_solution("solution.py")
    with fake_llm(api_key="course-test-key") as llm:         # this module's fake_llm.json
        answer = s.ask(llm.base_url, "course-test-key", "What does NameError mean?")
        sent = llm.model_requests[-1]
    expect(sent["body"]["messages"][-1]["content"] == "What does NameError mean?", "...")
    expect(answer.startswith("A NameError"), "...")
```

- `fake_llm(script=None, *, api_key=None)` starts the server on a free port in a thread. The
  port is chosen by the operating system, so it's safe under `pytest -n` (xdist). The server
  always stops when the `with` block ends.
- `script` is one of: nothing (this module's `modules/<slug>/fake_llm.json`), another module's
  slug, a path to a `.json` file, or a dict (handy in platform tests).
- `api_key`: only this key is accepted, and any other gets a 401. Use it to prove the learner's
  code sent the key it was given, or the one from `.env`.
- A broken script raises `RuntimeError`, not a friendly failure: it's the course's bug.

The server it yields (`FakeLLMServer`) has:

- `base_url` (`http://127.0.0.1:<port>/v1`) and `url` (`http://127.0.0.1:<port>`).
- `requests`: every request, oldest first.
- `model_requests`: only those sent to `/v1/chat/completions` or `/v1/messages`.
- `last_request`, and `clear()` to forget the requests and restart call counts and `replies`
  sequences.

Each recorded request is a dict:

| Key | Value |
|---|---|
| `method`, `path` | e.g. `"POST"`, `"/v1/chat/completions"` |
| `headers` | names in lower case; the key masked to its last 4 characters (`"Bearer …-key"`) |
| `body` | the parsed JSON body, or `None` |
| `raw_body` | the body as text when it wasn't JSON, else `None` |
| `api` | `"openai"` or `"anthropic"` |
| `key` | the key sent, masked (`"…-key"`), or `None` |
| `auth_ok` | whether the key was accepted |
| `stream` | whether `stream` was true |
| `rule` | the name (or index) of the rule that answered, `"default"`, or `None` |
| `status` | the HTTP status sent back |

Judge what was **sent** (`body`), not the learner's printed output alone. For a missing key,
check `auth_ok` and `status` rather than parsing messages.

### For learners: `uv run course fake-llm <slug>`

```text
$ uv run course fake-llm llm-first-call
Fake model server for llm-first-call, with course-model
  OpenAI-compatible base URL: http://127.0.0.1:8100/v1
  Anthropic-style messages:   http://127.0.0.1:8100/v1/messages
  Any key that isn't empty works, for example course-test-key. It never calls a real model.
Ready: http://127.0.0.1:8100/v1  (press Ctrl+C to stop it)
POST /v1/chat/completions -> 200  (rule 'explain')
```

It serves `modules/<slug>/fake_llm.json` on port 8100 (`--port` picks another) until Ctrl+C,
and prints one line per request. The line that starts with `Ready:` comes last, and is flushed.
Tests can run it with `--port 0` and read the real port from that line. If the port is taken,
it says so and suggests `--port 8101`. Lessons tell learners to start it in a second terminal,
as python-http does with its fake weather API.

### Counting tokens: `course.tokenizer`

The course ships one tokenizer, SmolLM2-135M's (the model module 43 fine-tunes), as
`src/course/data/smollm2-135m-tokenizer.json`. The source, revision and Apache-2.0 licence are in
`src/course/data/README.md`. It loads from that file with the `tokenizers` package (the `llm`
dependency group) and never touches the network, so checks stay offline.

```python
from course.tokenizer import count_tokens, load_tokenizer

tok = load_tokenizer()                      # a tokenizers.Tokenizer, loaded once and cached
tok.encode("Hello, world!").tokens          # ['Hello', ',', 'Ġworld', '!']
tok.encode("Hello, world!").ids             # [19556, 28, 905, 17]
count_tokens("Hello, world!")               # 4 (no special tokens added)
```

- Learners' code may import `course.tokenizer` too, or load the same file with
  `Tokenizer.from_file(...)`. Never call `Tokenizer.from_pretrained(...)` or `tiktoken` in a
  graded path: they download their vocabularies on first use, and grading runs offline.
- `Ġ` marks a token that starts with a space. The vocabulary has 49,152 tokens.
- Its counts are SmolLM2's. A hosted model's `usage` numbers come from that model's own
  tokenizer and will differ a little, so lessons present the count as an estimate, and the fake
  model's scripts give exact `usage` numbers where a check compares them.

### Keys and `.env`

- **The course's key is `course-test-key`** (`course.fake_llm.TEST_KEY`). Never write anything
  shaped like a real key in a lesson, starter, script or test: GitHub's secret scanning and push
  protection would flag the learner's repo. A test that needs a real-looking key builds it at
  runtime from pieces, as `tests/test_fake_llm.py` does. Describe real keys in words ("an OpenAI
  key starts with `sk-`"), never with a full example.
- **Keys live in `.env` at the repo root**, loaded with `python-dotenv` (the `llm` dependency
  group), and `.env` is in `.gitignore`. Module 26 teaches it. One `.env` serves the whole track,
  with three variables that point at the learner's REAL provider: `LLM_BASE_URL`, `LLM_API_KEY`
  and `LLM_MODEL`. Learner code reads these three from the environment. Checks never read
  `.env`: they set the three themselves, pointing at the fake (`llm.base_url`,
  `course-test-key`, the script's model). A `.env.example` with the three names and no values
  may be committed.
- **Each module also has its own `work/<slug>/.env`**, copied from `starter/.env.example`, that
  points at the fake (`http://127.0.0.1:8100/v1`, `course-test-key`). Learner code loads the
  module `.env` first and the root one second. `load_dotenv` never overrides a variable that is
  already set, so a plain run hits the fake (and the lesson's printed outputs stay true) even
  when the root `.env` holds a real key, while `uv run course live` sets its own three variables
  first, so the live run reaches the real provider through the proxy. Both files are ignored by
  the root `.gitignore` line `.env`.
- **Two check helpers in `course.testing`:**
  - `expect_env_not_tracked(see=..., paths=None)` fails kindly if Git tracks a `.env` or
    `.env.<name>` file anywhere in the learner's repo, or only under `paths` (e.g.
    `paths=["work/<slug>"]`). `.env.example`, `.env.sample` and `.env.template` are fine. The
    message names the file, gives the `git rm --cached` fix and says to replace a pushed key.
    The whole-repo default also catches a `.env` from an earlier module (Docker Compose uses
    one, and teaches to ignore it); narrow it if a check should judge only this module.
  - `expect_no_keys_committed(see=..., paths=None)` fails if a tracked file holds something that
    looks like a real OpenAI, Anthropic, OpenRouter, Google, Hugging Face, Groq or GitHub key.
    It names the file and line but never prints the key. By default it scans every tracked file
    outside the course's own folders (`modules/`, `src/`, `tests/`, `docs/`, `scripts/`); pass
    `paths=["work/<slug>"]` to narrow it.

  Both read the files Git tracks now, the index included, so a `git add`ed `.env` counts. They
  don't search old commits.

### Live runs: `uv run course live <slug>`

Every LLM module has one REQUIRED task, the last required one ("Run it on a real model"), that
runs the learner's own code against a real model: a hosted provider with their own free key
(Gemini's free tier through its OpenAI-compatible endpoint, or OpenRouter's free models), or a
local Ollama as the fallback. The code itself is still graded on the fake; the live task is
graded only from the record the run leaves.

**Declaring it.** The module's entry in `curriculum.toml` gets a `live` key: the command to run,
from the repo root.

```toml
[[module]]
slug = "llm-first-call"
title = "Your first model call"
track = "LLM application engineering"
requires = ["python-http"]
live = "uv run python work/llm-first-call/helper.py"
```

Keep the number of calls the command makes small, so free-tier rate limits are fine (module
27's 20 calls are fine with a retry on 429).

**What `uv run course live <slug>` does:**

1. It reads `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL` from `.env` at the repo root, and
   refuses kindly, before running anything, when:
   - there is no `.env`, or one of the three is missing or empty;
   - the key is `course-test-key`;
   - `LLM_BASE_URL` points at the fake server (`localhost`/`127.0.0.1` port 8100), or isn't an
     `http(s)://` address.

   Other localhost URLs are allowed, so Ollama (`http://localhost:11434/v1`) works.
2. It starts a recording proxy on a free local port. The proxy forwards every request to
   `LLM_BASE_URL`'s host, with all headers (the key included) and the same path and query. It
   passes server-sent events through as they arrive, and works for OpenAI-compatible endpoints
   and `/v1/messages` alike. It never writes headers, keys or query strings anywhere.
3. It runs the `live` command with `LLM_BASE_URL` set to the proxy (the provider's path kept,
   e.g. `http://127.0.0.1:<port>/v1beta/openai`). The other two variables come from `.env`. It
   prints the program's own output, then a summary: calls, models, tokens.
4. It writes `work/<slug>/live_run.json`, which the learner commits.

If any reply carries the fake's `X-Course-Fake: 1` header (every fake reply does), the run is
refused and no record is written. It also refuses to save a run whose program made no calls.
When the program exits with an error, or no call got a 200, it still saves the record but exits
with 1 and says why (401: the key; 404: the URL or model; 429: a free-tier rate limit).

**The record, `work/<slug>/live_run.json`:**

```json
{
  "slug": "llm-first-call",
  "when": "2026-12-11T10:00:00Z",
  "upstream_host": "generativelanguage.googleapis.com",
  "calls": [
    {"path": "/v1beta/openai/chat/completions", "status": 200, "model": "gemini-2.5-flash",
     "response_id": "abc123", "finish_reason": "stop",
     "usage": {"prompt_tokens": 12, "completion_tokens": 40, "total_tokens": 52},
     "reply_preview": "A NameError means...", "seconds": 0.84, "message_count": 2}
  ]
}
```

- `when` is UTC, in ISO format. `upstream_host` is the provider's host, with its port if
  `LLM_BASE_URL` gives one.
- Each call has `path` (no query string), `status`, `model` (as the response names it),
  `response_id` (if any), `finish_reason` (`stop_reason` on `/v1/messages`), `usage` (exactly as
  returned; for a stream, from the chunk that carried it), `reply_preview` (the first 300
  characters of the reply text, or `name(arguments)` for each tool call; for an error, the
  error message), `seconds`, and `message_count` (the number of messages sent, the only thing
  kept from the request). Fields the reply didn't have are `null`.
- It never holds headers, keys or request bodies. Anything key-like in a preview, and the key
  itself, is replaced by `***`.

**Checking it: `expect_live_run(slug=None, *, min_calls=1, see=None) -> dict`** in
`course.testing`. It fails kindly unless `work/<slug>/live_run.json` is committed (it reads
`HEAD`, not the disk), is a record that `course live` wrote, is for this slug, isn't marked fake,
has no call answered by a fake model (`course-model`, any `course-*` name, or any model in a
module's `fake_llm.json`), and has at least `min_calls` calls with status 200. It returns the
record, so a module can check more:

```python
from course.testing import expect, expect_live_run

def test_ran_on_a_real_model():
    """Your helper ran on a real model"""
    run = expect_live_run(min_calls=20, see="lesson.md#task-6-run-it-on-a-real-model")
    expect(all(c["path"].endswith("/chat/completions") for c in run["calls"]), "...")
```

The platform tests never make a live call: `tests/test_live.py` puts a small local server in
the provider's place.

## Releasing

Releases are automated with [release-please](https://github.com/googleapis/release-please).
Nobody pushes to `main` or creates tags by hand.

1. Work on a branch and open a pull request. Its **title** must be a
   [conventional commit](https://www.conventionalcommits.org/):
   - `feat: add the branches-and-PRs module` (new module or feature → minor bump)
   - `fix: clarify the git-undo bundle step` (fix → patch bump)
   - `docs:`, `test:`, `ci:`, `chore:` (no release on their own)
2. CI runs the course check and the platform tests (`uv run pytest`, in four
   shards: see [Platform tests in CI](#platform-tests-in-ci)) on the PR.
3. **Squash-merge** it, so the PR title becomes the one commit on `main`.
4. release-please opens (or updates) a **release PR** that bumps the version in
   `pyproject.toml` and `course.toml` and updates `CHANGELOG.md`.
5. Merge the release PR when you want to ship. release-please then creates the
   `vX.Y.Z` tag and a GitHub release.

New learners' copies take the bumped `course.toml`, so their CI grades against
the new tag. Existing learners move to it with `uv run course upgrade`.
