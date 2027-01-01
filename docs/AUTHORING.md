# Adding a module

1. Add an entry to `curriculum.toml`. Its position sets the order; `requires`
   lists modules it builds on (used for warnings, never blocking).
   Add `optional = true` for a module learners may skip if they already know the
   topic (e.g. Databases and SQL): it is labelled "(optional)", doesn't count toward
   "modules complete", earns a ⭐ when done, and "Next" passes over it. Say at the
   top of its lesson what later modules assume you know.
   A check may take 120 seconds. Set `check_timeout = <seconds>` for a module whose
   tests need longer (building Docker images, starting a database).
   Keys for LLM modules: `needs_models = true` when the checks run the course's
   embedding model (`course start` then installs PyTorch, refusing on Intel Macs, and CI
   installs it and fetches the model, see
   [Retrieval modules](#retrieval-modules-3135-the-shared-contract)), or a list naming the local
   models the checks run, e.g. `needs_models = ["embedder", "reranker"]` (see
   [The local models](#the-local-models-embedder-reranker-second-embedder)),
   `needs_groups = ["retrieval"]` when the checks need an on-demand dependency group but no
   model (see [Dependency groups](#dependency-groups-retrieval-and-multimodal)), and
   `live_needs = ["LLM_EMBED_MODEL"]` when the live run needs more than the usual three
   variables (see [Live runs](#live-runs-uv-run-course-live-slug)).
   `requires` never blocks: a module whose `requires` lists an optional module (module 32 lists
   `docker-compose`) starts and passes like any other, with only a warning while the listed
   module isn't done.
2. Create `modules/<slug>/` with:

   | File | Purpose |
   |---|---|
   | `lesson.md` | The reading. End with a "Your project" section, then a short "What you built" (see [Images](#images-and-what-the-learner-leaves-with)). Quiz questions may only test what's in here. |
   | `images/` | At most three pictures for the lesson (see [Images](#images-and-what-the-learner-leaves-with)). |
   | `quiz.yaml` | Questions (see below). |
   | `starter/` | Copied to `work/<slug>/` by `course start`. Learner-owned from then on, but see [Changing a starter](#changing-a-starter). |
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

## Images, and what the learner leaves with

A few pictures that stay with the learner are worth more than many that decorate. Each lesson
has **at most three**, in `modules/<slug>/images/`:

1. **The big idea**, near the top, where the lesson first explains its one mental model: the
   picture the rest of the lesson fills in (a branch is a label on a commit; RAG is retrieve,
   augment, generate). It shows the shape before any code does.
2. **At most one more inside**, only where the idea is spatial or happens over time (a merge
   commit's two parents, scores on either side of a threshold). If words or a code block explain
   it as well, there's no picture.
3. **What you built**, in a last section after the project, `## What you built`: the big idea
   again, now complete with what the learner made.

That last section ends with **Something to think about**: one open question, never graded, that
points past the module, to a trade-off, a failure in the real world, or the next module. It is
what the learner carries away, so write it for every module, even one with no pictures:

```markdown
## What you built

![Alt text that says what the picture shows, as a sentence.](images/what-you-built.webp)

One short paragraph: what the picture shows, in the learner's own project's terms.

**Something to think about:** one question, with no right answer given.
```

**How to make them.** Illustrations, not diagrams: a picture is there to spark the learner's
imagination and give the idea a place to live in their memory, the way a good book cover does.
A branch is a lantern-lit path splitting off a great tree and rejoining it; retrieval is a
librarian's owl fetching the three right books from a tower of thousands. A diagram that only
repeats what the text says is not worth a picture. The lesson's words, code and ASCII diagrams
carry the exact facts; the picture carries the feeling and the shape.

- **One house style, the whole course:** *a painterly storybook editorial illustration, gouache
  and watercolour texture, a warm dusk palette of amber, teal and coral against deep blue-violet,
  soft light, calm, with room to breathe.* Small lantern-carrying explorers are the course's
  recurring figures: the learner, travelling. Use them where a person fits.
- **A metaphor, true to the idea.** It must not say something wrong: a merge shows paths
  rejoining, never one path deleting another. Pick a metaphor a beginner can read in a second.
- **No words in the picture** (generators garble text), no logos, no real people, no screens.
- **How:** Figma's `generate_image` (MCP), file *Course lesson art*, model `gpt-image-2.5-flare`,
  1536 x 1024. End every prompt with the house style and *"no text, no letters, no numbers, no
  logos"*. Each call spends Figma AI credits: at most two tries per picture. Download the PNG
  from `image.url` (it expires in 7 days), then `cwebp -q 80 -resize 1200 800 in.png -o
  images/<name>.webp`; if it's over 250 KB, lower `-q`.
- **Record it.** `modules/<slug>/images/PROMPTS.md` lists each file, in backticks, with its
  model, date and full prompt, so a later picture (or a redo) can match it.

A screenshot (PNG, at most 300 KB) only when the thing itself is a screen the learner will
see, like GitHub's **Merge pull request** page. Screens change, so they go stale.

**Alt text** is a sentence that gives the scene and its point to someone who can't see it ("A
great tree whose glowing trunk is main; explorers with lanterns walk branches that split off it
and later weave back in, the way a branch leaves main and merges back"), not a caption
("Illustration of branches"). Keep the ASCII diagrams lessons already have:
they work in a terminal, and the picture adds to them, never replaces them.

`tests/test_lesson_images.py` checks every rule above that a test can: the count, the alt
text, that each file is used and exists, each illustration's size (1200 x 800, at most 250 KB)
and its entry in `PROMPTS.md`.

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
twelve shards per Python version, each its own job, with one pytest worker per
vCPU (`-n logical`; `-n auto` counts physical cores and starts only half as
many). [pytest-split](https://jerry-git.github.io/pytest-split/)
picks the shards so they take about the same time, using each test's time in
`.test_durations`. A new test that isn't in the file yet counts as the average
test, so refresh the file after each batch of new modules, and whenever one
shard gets noticeably slower than the others: in December 2026 the file was
missing 1,430 tests (about 105 minutes of test time), and the slowest shard
kept hitting the job's 60-minute limit. A new push to a pull request cancels
that pull request's older run; runs on `main` are never cancelled.

Which Python versions run depends on why the workflow runs. Learners are on
3.12 (`.python-version`, the devcontainer, `check.yml`), so:

- a **pull request** runs only 3.12 (13 jobs). If it changes only one module's
  files (`modules/<slug>/`, `tests/test_module_<slug_>.py`,
  `tests/solutions/<slug_>.py`), it runs just that module's test file and the
  platform tests that aren't module tests, in one job of a few minutes. Adding
  or editing a module's own `curriculum.toml` entry counts as that module's
  change, and a change to `docs/*.md` adds only the module tests that read that
  file. The rules are in `.github/scripts/test_scope.py`; anything else shared
  runs everything;
- a **push to `main`** runs 3.12 and 3.13 (26 jobs);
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
| `POST /v1/embeddings` | OpenAI-compatible embeddings, with real vectors from the course's embedding model (see [Embeddings](#embeddings-post-v1embeddings)). |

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
| `embedding_models` | The model names `/v1/embeddings` accepts, e.g. `["course-embed"]`; any other gets a 404 `model_not_found`. Leave it out to accept any name. Listing them also loads the embedding model when the server starts, and adds them to `GET /v1/models`. |
| `prompt_cache` | Simulated prompt caching, e.g. `{"min_tokens": 1024, "block": 128}` (those are the defaults of each). See [Prompt caching](#prompt-caching-prompt_cache). |
| `server`, `slots`, `model_path`, `ctx_size`, `loading` | `"server": "llama.cpp"` answers like llama.cpp's own server too (module 49); the others need it. See [The fake: llama.cpp mode](#the-fake-llamacpp-mode-and-slots-module-49). |
| `description` | A note for authors. Ignored. |

A rule is `{"name": ..., "when": {...}, "reply": {...}}`, or `"replies": [...]` instead of
`"reply"`: the rule's first match gets the first reply, the second gets the second, and the last
one repeats. That's how to script "429, then success" for a retry task. `name` shows up in the
request log and in `requests[i]["rule"]` (the rule's index if it has no name).

`when` lists conditions that must **all** hold. Leave `when` out to match everything.

| Condition | Holds when |
|---|---|
| `api` | `"openai"` (`/v1/chat/completions`) or `"anthropic"` (`/v1/messages`), or `"embeddings"` for a rule that delays or fails `/v1/embeddings` (see [Embedding rules](#the-fake-embedding-rules-modules-45-and-46)) |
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
| `has_image` / `has_audio` | some message (not only the last) has (or hasn't) an image / audio content part (module 44; see [Image and audio parts](#the-fake-image-and-audio-parts-module-44)) |
| `call` | this is the Nth model request the server has answered (1 is the first) |

The "last user message" is the last one a person wrote: tool results don't count.

**Variants by run.** Anywhere a reply goes (`reply`, each item of `replies`, `default`), it may
instead be `{"variants": [<reply>, <reply>, ...]}`. The fake counts how many times each task has
been run, and run N of a task gets `variants[(N - 1) % n]` on every request of that run. So
running one task 3 times in a row gets three different runs, the same three every time a fresh
server does it: that is how module 37's agent eval runs each task 3 times. The learner's code
sends nothing special: no `seed`, no extra field, no header.

How a request is placed in a run:

1. Its **task** is the first message a person wrote (the first `user` message that isn't only
   tool results). A request with none has no run and gets the first variant.
2. A request is **fresh** while nothing has answered yet: no `assistant` message and no tool
   result anywhere in it (system and user messages only). A fresh request **starts a run**: it
   is run N where N counts how often this server has seen that same start, meaning the same API,
   `model`, system prompt, tool names and task.
3. Every other request belongs to the **latest run of its task**.

So an agent that makes a plan call (`[system: "Make a plan", user: task]`, no tools) and then
starts its tool loop from the same task (`[system: "You are an agent", user: task, ...]`, with
tools) is in one run: the two fresh calls differ in system prompt or tools (they must, for the
script to answer one with a plan and the other with a tool call), so each counts 1 on the first
run, 2 on the second, and so on. The loop's later calls (assistant and tool messages in them)
join the latest run.

```json
{"name": "plan", "when": {"system": "make a plan", "has_tools": false},
 "reply": {"variants": [{"text": "Search, then answer."}, {"text": "Search for reflog."},
                        {"text": "Answer from memory."}]}},
{"name": "answer-step", "when": {"any_message": "lost commit", "last_role": "tool"},
 "reply": {"variants": [{"text": "git-undo: run git reflog."},
                        {"text": "The git-undo lesson: git reflog shows it."},
                        {"text": "git reflog"}]}},
{"name": "search-step", "when": {"any_message": "lost commit", "has_tools": true},
 "reply": {"variants": [
   {"tool_calls": [{"name": "search_lessons", "arguments": {"query": "get back a lost commit"}}]},
   {"tool_calls": [{"name": "search_lessons", "arguments": {"query": "reflog"}}]},
   {"text": "Try git log."}]}}
```

Run 1 plans, searches "get back a lost commit" and answers with variant 0; run 2 searches
"reflog"; run 3 answers "Try git log." with no tool call (a planned failure); run 4 is run 1
again.

- It works the same for text, `json`, tool calls, errors and refusals, on `/v1/chat/completions`
  and `/v1/messages`, and for every step of a stateless multi-step tool loop (module 29's
  style: `last_role`, `any_message`, `min_messages` pick the step). Give every rule of one
  scenario the same number of variants (3, for 3 runs per task), so a run takes one path
  through all of them, and a second pass of the eval on a long-running `course fake-llm` gives
  the same results as the first.
- **Runs must be sequential.** Two runs of the same task at the same time (threads, `asyncio`)
  can't be told apart; different tasks at once are fine.
- **The counts live in memory.** They start again when the server starts (each check's
  `fake_llm()` is fresh) and on `clear()`. A learner's long-running `course fake-llm` keeps
  counting across runs of their script, which is why scenarios use 3 variants.
- Each request records `requests[i]["run"]` (its run, or `None` without a task) and
  `requests[i]["variant"]` (the index that answered, `None` for a reply without variants). The
  CLI's request log shows both for a variant reply: `(rule 'search-step', run 2, variant 1)`.
- **Never send `seed`.** OpenAI's [chat reference](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create)
  (checked 2026-12-18) has it (an integer, Beta, "best effort" determinism), but **Gemini's
  OpenAI-compatible endpoint rejects it** with a 400 ("Invalid JSON payload received. Unknown
  name \"seed\": Cannot find field.", tried with a real call 2026-12-18). The fake ignores
  `seed`, like any field it doesn't use; a check may fail kindly if a learner's request body
  has one, since their live run would fail on Gemini. Lessons don't promise that a real model's
  runs repeat.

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

### Embeddings: `POST /v1/embeddings`

OpenAI's shape ([API reference](https://developers.openai.com/api/reference/resources/embeddings/methods/create),
checked 2026-12-12), which Gemini's and Ollama's OpenAI-compatible endpoints share:

```json
// request
{"model": "course-embed", "input": ["How do I undo a commit?", "git revert ..."]}
// response
{"object": "list",
 "data": [{"object": "embedding", "index": 0, "embedding": [0.0123, -0.0456, ...]}, ...],
 "model": "course-embed",
 "usage": {"prompt_tokens": 12, "total_tokens": 12}}
```

- **The vectors are real**: `course.embeddings.embed` (BAAI/bge-small-en-v1.5, 384 numbers,
  normalised), so similar texts really do score higher, and a check can compare a learner's
  ranking with the reference one. `usage` counts tokens with `course.tokenizer`.
- **`input`**: one string, or a list of 1 to 2,048 strings (OpenAI's limit). Token-id arrays,
  which OpenAI also takes, get a 400 here, as do an empty list and an empty or blank string.
- **`encoding_format`**: `"float"` (the default) only. `"base64"` gets a 400 that says to leave
  it out.
- **`dimensions`**: when it is smaller than 384, each vector is cut to its first `dimensions`
  numbers and scaled back to length 1. That is what OpenAI's `text-embedding-3` models do with
  `dimensions`. Gemini's `gemini-embedding-001` also shortens (128 to 3072, default 3072), but
  its docs say only the full 3072 is normalised and you must normalise shorter ones yourself;
  `gemini-embedding-2` normalises them for you. A `dimensions` of 384 or more is ignored here.
- **Keys and errors**: the same `Authorization: Bearer` check as chat, and OpenAI's error shape.
  `model` missing is a 400; a model not in `embedding_models` is a 404.
- **Chat rules don't apply** to embeddings. A rule with `"when": {"api": "embeddings"}` can
  delay them or make them fail (modules 45 and 46): see
  [Embedding rules](#the-fake-embedding-rules-modules-45-and-46).
- Recorded like every request; `llm.embedding_requests` lists only these, and
  `model_requests` still lists only chat and messages.

The model loads when the server starts, if the script lists `embedding_models` (so a learner's
first request doesn't time out waiting about 10 seconds for it), or on the first embeddings
request otherwise. If it can't load (not downloaded, and no network or `HF_HUB_OFFLINE=1`), the
request gets a 500 naming the fix, and `fake_llm()` fails the check with that same friendly
message, even if the learner's code went on to fail on the 500.

### Prompt caching: `prompt_cache`

With `"prompt_cache": {"min_tokens": 1024, "block": 128}` in the script, the fake reports
cached tokens the way providers do when a request starts with the same text as an earlier one:

1. Each request is written out as one text in the order providers build (and cache) a prompt:
   the `tools` definitions, then the system prompt (Anthropic's top-level `system`), then each
   message's role, its content and its tool calls. That text is tokenized with
   `course.tokenizer`.
2. The longest token prefix it shares with any earlier request to the same model, on the same
   API, since the server started (or since `clear()`) is found.
3. If that prefix is at least `min_tokens`, `cached_tokens = floor(prefix / block) * block`.
   Otherwise 0.

It shows as `usage.prompt_tokens_details.cached_tokens` on `/v1/chat/completions` (streamed
too, in the usage chunk) and as `cache_read_input_tokens` on `/v1/messages`. With
`prompt_cache` on, `prompt_tokens` is the same tokenizer's count of that text, so cached never
exceeds it. On `/v1/messages`, `input_tokens` is then only the uncached part, as Anthropic
documents (`input_tokens + cache_read_input_tokens` is the whole prompt). An explicit
`cached_tokens` in a reply's `usage` always wins over the simulation. Without `prompt_cache`,
nothing is ever cached.

How this compares with the real providers (their docs, checked 2026-12-12):

- **OpenAI** ([prompt caching guide](https://developers.openai.com/api/docs/guides/prompt-caching)):
  caching is automatic. For GPT-5.6 and later the minimum cacheable prefix is 1,024 tokens and
  `cached_tokens` is the exact boundary; for earlier models the minimum "varies by request
  settings" and `cached_tokens` is rounded down to a multiple of 128. No current model is
  documented with both, so the defaults here (1,024 and 128) are a simplification that mixes
  the two: set `"block": 1` to mimic GPT-5.6's exact reporting.
  The guide now shows `usage.input_tokens_details.cached_tokens` (the Responses API); Chat
  Completions reports `usage.prompt_tokens_details.cached_tokens`.
- **Gemini** ([context caching](https://aistudio.google.com/docs/caching)): implicit
  caching is on by default for Gemini 2.5 and newer, with a minimum of 4,096 input tokens on
  Gemini 3 and 4 models (2,048 on 2.5), best-effort. Explicit caching (cache objects you create,
  with a TTL) is a separate API. The fake simulates only the implicit kind; set `min_tokens` to
  match the model a lesson names.
- **Anthropic** ([prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)):
  nothing is cached unless the request asks with `cache_control`, either one top-level
  `cache_control` (automatic caching) or on content blocks (explicit breakpoints). The prefix is
  `tools`, then `system`, then `messages`. Minimums are 512 to 4,096 tokens depending on the
  model. So on `/v1/messages` the fake caches only requests that contain `cache_control`
  anywhere, and ignores where the breakpoints are; it never reports
  `cache_creation_input_tokens`.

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
- `embedding_requests`: only those sent to `/v1/embeddings`.
- `last_request`, and `clear()` to forget the requests and restart call counts, `replies`
  sequences, run counts (variants by run) and the simulated prompt cache.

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
| `run` | which run of its task the request belongs to (see variants by run), or `None` |
| `variant` | the index of the variant that answered (see variants by run), or `None` |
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

**In the background, for CI** (module 36's regression gate runs in the learner's own GitHub
workflow, on the fake, with no secrets):

```yaml
      - run: uv run --no-sync course fake-llm llm-judges --background
      - run: uv run --no-sync python work/llm-judges/gate.py   # the learner's evals
      - if: always()
        run: uv run --no-sync course fake-llm --stop
```

- `--background` starts the same server as a detached process and returns only once it answers
  (it waits for the `Ready:` line, then checks that the port answers with this module's
  `X-Course-Fake` header). It prints `Ready: <base_url>` last, like the foreground command, so
  `--port 0` works too. It exits 1, printing the server's own output, if the server fails (the
  port is taken, the script is broken) or isn't ready within 90 seconds (an `embedding_models`
  script loads the model first). If this module's fake is already running on that port, it says
  so and exits 0.
- The server's output goes to `.cache/course-fake-llm/<slug>.log` in the course folder (the
  root `.gitignore` ignores `.cache/`); add `cat .cache/course-fake-llm/*.log` to a failure step
  to see its request log. Its process id is in `.cache/course-fake-llm/port-<port>.json`.
- `--stop` (with `--port <n>` for another port) stops the one `--background` started and exits
  0, also when it had already stopped. It refuses (exit 1) to stop a server it didn't start,
  e.g. one running in a learner's terminal. GitHub kills leftover processes when a job ends
  anyway, so the stop step is tidiness.
- A module whose fake has `embedding_models`, or whose evals embed, needs the `retrieval` group
  and the model in the learner's workflow too: copy the install, cache and `course models`
  steps from `check.yml`.
- `course upgrade` replaces only the course's own three workflows
  (`.github/workflows/check.yml`, `platform.yml`, `release-please.yml`), never a learner's
  `evals.yml` (`tests/test_platform.py` checks it).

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
graded only from the record the run leaves. Two modules have no `live` key and grade a different real run instead:
module 43's GPU notebook ([`expect_gpu_run()`](#grading-the-gpu-run-expect_gpu_run-module-43))
and module 50's deployment ([`expect_deploy_run()`](#grading-the-deployment-expect_deploy_run-module-50)).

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

   It also refuses when the module's `live_needs` (in `curriculum.toml`) names a variable that
   the root `.env` lacks, and says what to put there. For `LLM_EMBED_MODEL` it gives working
   values: `gemini-embedding-001` on Gemini, `nomic-embed-text` on Ollama (after
   `ollama pull nomic-embed-text`), or one of OpenRouter's free embedding models. Its other
   refusals (no `.env`, the practice key, the fake's URL) and `expect_live_run`'s "no
   live_run.json yet" also name the `live_needs` variables, with the Ollama value for those
   `course.live.OLLAMA_NEEDS` knows.
2. It starts a recording proxy on a free local port. The proxy forwards every request to
   `LLM_BASE_URL`'s host, with all headers (the key included) and the same path and query. It
   passes server-sent events through as they arrive, and works for OpenAI-compatible endpoints
   and `/v1/messages` alike. It never writes headers, keys or query strings anywhere.
3. It runs the `live` command with `LLM_BASE_URL` set to the proxy (the provider's path kept,
   e.g. `http://127.0.0.1:<port>/v1beta/openai`). The other two variables come from `.env`, and
   so does **every other `LLM_*` variable** with a value there, such as `LLM_EMBED_MODEL`. They
   are set before the program starts, so they beat the module's own `work/<slug>/.env` (which
   `load_dotenv` never lets override a variable already set). Embedding calls go to the same
   provider as chat, through the same proxy: there is no separate embeddings URL. It prints the
   program's own output, then a summary: calls, models, tokens.
4. It writes `work/<slug>/live_run.json`, which the learner commits.

If any reply carries the fake's `X-Course-Fake: 1` header (every fake reply does), the run is
refused and no record is written. It also refuses to save a run whose program made no calls.
The proxy counts requests as they arrive, so it tells "never called the model" apart from
"sent requests, but stopped before any answer came back" (most often the program's own
timeout on a cold local model), and for the second suggests running again.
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
- An **embeddings** call (`.../embeddings`) has no choices, so `finish_reason` is `null` and so
  is `message_count`; `model` and `usage` are as returned, and `reply_preview` says what came
  back, e.g. `"24 vectors of 3072 numbers"`. The vectors themselves are never recorded.
  `expect_live_run` counts these calls like any other 200, and treats `course-embed` (any
  `course-*` name, or a script's `embedding_models`) as the fake.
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

## Retrieval modules (31–35): the shared contract

Modules 31 (embeddings), 32 (vector databases), 33 (RAG), 34 (evals 1) and 35 (retrieval
tuning) build one thing, search over the course's own lessons, so they share the data, the
model, the chunk shape and the table below. Follow it exactly: a later module's given code is
an earlier module's reference solution, and they only fit together if every module agrees.

### The corpus: `data/course-lessons.jsonl`

A frozen snapshot of eight lessons (`git-commits`, `git-branches`, `git-undo`, `git-conflicts`,
`python-functions`, `python-dicts`, `python-errors`, `python-testing`; about 179 KB), one JSON
object per line: `{"slug", "title", "track", "text"}`, where `text` is the lesson's whole
Markdown. `data/README.md` says how it was made.

- **It never changes** when lessons do. Lessons print real search results, checks expect
  particular chunks to rank first, and module 34's test sets name the chunks that answer each
  question; a new snapshot would move all of them. Changing it means one pull request that also
  updates every lesson, check and test set in modules 31 to 36.
- Read it with `course.embeddings.load_corpus()` (checks), or `json.loads` per line (learners,
  from `data/course-lessons.jsonl` at the repo root). `course upgrade` delivers `data/`.

### Chunks

A chunk is a dict:

```python
{"id": "git-undo#3", "lesson": "git-undo", "title": "Undoing things", "track": "Git essentials",
 "text": "..."}
```

`id` is `"<slug>#<n>"`, with `n` counting from 0 within its lesson, in order. Module 31's
reference chunker, which modules 32 to 34 receive as given code, splits a lesson's text on blank
lines (`"\n\n"`) and packs paragraphs, joined again with `"\n\n"`, into chunks of at most 800
characters: a paragraph that would push the current chunk past 800 starts a new chunk, and a
single paragraph longer than 800 is a chunk on its own (never cut). Over the corpus that gives
256 chunks. Module 35 then measures other chunkings against this baseline.

### Embeddings

```python
from course.embeddings import embed, DIMENSIONS, MODEL, REVISION   # checks
vectors = embed(texts)          # np.ndarray, shape (len(texts), 384), float32, rows of length 1
```

- **The model**: sentence-transformers with `BAAI/bge-small-en-v1.5` at revision
  `5c38ec7c405ec4b44b94cc5a9bb96e735b38267a` (pinned in `course.embeddings.REVISION`), on the
  CPU. Learners load the same model themselves:
  `SentenceTransformer("BAAI/bge-small-en-v1.5", revision=REVISION, device="cpu")` and
  `model.encode(texts, normalize_embeddings=True)`.
- **No query instruction prefix**: queries and chunks are embedded the same way, as plain text.
- **Normalised**, so cosine similarity is the dot product (`a @ b`).
- `embed()` keeps each text's vector for the life of the process, so a check that embeds the
  corpus several times pays once. Torch uses a quarter of the CPUs (at least 1), or
  `$COURSE_TORCH_THREADS`, so four xdist workers don't fight over the cores.
- **Download**: about 134 MB (only the safetensors weights and the config and tokenizer files,
  not the repo's `pytorch_model.bin` or `onnx/`), once, into the Hugging Face cache. `uv run
  course models` fetches it, says where it went and its size, and does nothing if it's already
  there. Lessons tell learners to run it once. A missing model with no network (or with
  `HF_HUB_OFFLINE=1`) is a `FriendlyFailure` that says to run `uv run course models` online.
- **Timings** on an Apple-silicon Mac (8 cores), for the whole corpus as 256 chunks of about 800
  characters: loading the model (importing sentence-transformers and torch, then reading the
  weights) about 8 to 16 seconds; embedding all 256 chunks 8.8 seconds with 2 threads, 12.5
  seconds with 1 (a 2-core Codespace gets 1), 6.6 with 8; the same texts again, under 0.01
  seconds. These weren't measured on a 2-core Linux machine (a Codespace, GitHub's runner),
  which will be slower: a module whose checks embed the corpus should set `check_timeout`
  above the default 120 seconds (300 is a safe start), and embed the corpus once per check
  process (one pytest run), relying on `embed()`'s cache for the rest.
- **The packages**: `torch` (from PyTorch's CPU-only index on Linux and Windows; PyPI's wheels
  on macOS) and `sentence-transformers` are the **`retrieval` dependency group**, which is not a
  default group: `pyproject.toml` lists the others in `default-groups`, so a plain `uv sync`
  (the devcontainer's, a learner's) never installs it, and removes it if it is there. Downloads,
  from the lock: about 305 MB on Linux x86_64 (torch's CPU wheel alone is 210 MB), 270 MB on
  Linux aarch64, 225 MB on Windows and macOS arm64. Installed: 1.1 GB on Linux aarch64
  (measured in Docker), 820 MB more on macOS arm64. `psycopg[binary]` and `pgvector` are small
  and stay in the default `llm` group. NumPy comes with the `retrieval` group, so only code
  that needs it (`embed()`, an in-memory index) may import it.
- **Installed on demand.** `uv run course start <slug>` for a module with `needs_models`
  says what it's installing and how big it is, then runs `uv sync --group retrieval` and shows
  uv's output. `course check`, `course fake-llm` and `course live` on such a module notice when
  the packages are missing (a later plain `uv sync`, or a rebuilt Codespace, removed them),
  say so and run the same command (once per `check`, however many such modules are started),
  so a beginner never meets a missing-package traceback mid-check. The install runs with
  `UV_HTTP_TIMEOUT=300` unless the learner set it: uv's 30-second default is too short for
  PyTorch on a slow line. In CI (`CI` set) they only print the command: the workflow installs
  the group.
  `uv run` itself never removes the group: it syncs inexactly, where `uv sync` is exact
  ([uv: syncing](https://docs.astral.sh/uv/concepts/projects/sync/), and tried).
- **Intel Macs** (x86_64 macOS): PyTorch no longer builds for them, so the `retrieval`
  group's two entries carry the marker
  `sys_platform != 'darwin' or platform_machine != 'x86_64'`, and the lock resolves everywhere
  else. On an Intel Mac, `course start`, `check`, `fake-llm` and `live` refuse a `needs_models`
  module kindly, pointing to a GitHub Codespace (free tier) or an Apple-silicon, Linux or
  Windows computer; `load_model()` and `embed()` raise the same message. `course check` still
  grades every other started module, leaves the refused ones out and exits 1. Modules 0 to 30
  are unaffected.
  (`course.embeddings.intel_mac()` makes the decision; tests monkeypatch it.)

### The local models: embedder, reranker, second-embedder

Module 35 adds two models to the embedding model. All three are sentence-transformers models,
in the `retrieval` group, on the CPU, pinned to one Hub commit, and listed in
`course.embeddings.MODELS` under the short names `needs_models` uses:

| Name | Repo and revision | Load it | Download |
|---|---|---|---|
| `embedder` | `BAAI/bge-small-en-v1.5` @ `5c38ec7c405ec4b44b94cc5a9bb96e735b38267a` | `load_model()`, `embed(texts)` | 134 MB |
| `reranker` | `cross-encoder/ms-marco-MiniLM-L6-v2` @ `233902d25c440f23af6f7d6e94d2946bac0bee0a` (2026-08-09) | `load_reranker()` | 92 MB |
| `second-embedder` | `sentence-transformers/all-MiniLM-L6-v2` @ `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` (2026-06-01), 384 numbers | `load_second_model()`, `embed(texts, model=SECOND_MODEL)` | 92 MB |

(Sizes measured in the Hugging Face cache, safetensors weights only.)

- **The reranker** is `RERANKER`, a `sentence_transformers.CrossEncoder`.
  `load_reranker().predict([(query, chunk_text), ...])` gives one raw score per pair (the
  model's logit: higher is a better answer, often negative, not a probability: the repo's
  config sets an identity activation); `.rank(query, texts, top_k=...)` sorts them. The owner
  chose `cross-encoder/ms-marco-MiniLM-L-6-v2`; the Hub has renamed that repo to
  `cross-encoder/ms-marco-MiniLM-L6-v2` (no dash after `L`) and redirects the old name, so the
  canonical name is pinned. Learners write
  `CrossEncoder("cross-encoder/ms-marco-MiniLM-L6-v2", revision=RERANKER_REVISION, device="cpu")`.
  Never the old id in a lesson or check: the Hugging Face cache files models under the id
  asked for, so the old id looks in another folder, finds nothing, and fails with
  `HF_HUB_OFFLINE=1` even though `course models` fetched the model.
- **The second embedding model** (`SECOND_MODEL`, `SECOND_REVISION`) is for module 35's optional
  "try a second embedding model". `embed(texts, model=SECOND_MODEL)` keeps its vectors apart
  from bge's. Like bge, it is used without a query prefix and normalised.
- **`needs_models` names them**: `needs_models = ["embedder", "reranker"]` (or with
  `"second-embedder"`, if a check of the optional task runs it). `needs_models = true` still
  means `["embedder"]`. Any of them makes `course start` install the `retrieval` group.
- **`uv run course models`** downloads what the started modules need (the embedder if none
  needs any), `uv run course models <slug>` what one module needs, `--all` every model. Each is
  skipped if it's already in the cache.

### The embedding cache: `embed_cached()`

Embedding the 256 chunks takes 7 to 13 seconds on an Apple-silicon Mac (see the timings above)
and longer on a 2-core Codespace, and module 35 re-chunks the corpus many ways. `course.embeddings.embed_cached(texts, model=MODEL)` returns exactly what
`embed(texts, model)` does (float32, rows of length 1), but also keeps each vector on disk, so
a chunk that didn't change is never embedded twice, in any process:

```python
from course.embeddings import embed_cached, SECOND_MODEL
vectors = embed_cached([c["text"] for c in chunks])              # bge
other = embed_cached([c["text"] for c in chunks], model=SECOND_MODEL)
```

- Vectors are keyed by the model, its revision and the SHA-256 of the text, in one SQLite file
  per model and revision: `.cache/course-embeddings/<repo>@<revision>.sqlite` in the course
  folder (`.gitignore` ignores `.cache/`). Set `COURSE_EMBEDDINGS_CACHE` to put it elsewhere,
  or pass `folder=`. Deleting the folder is always safe.
- Several processes (pytest-xdist workers) may share it: SQLite locks it.
- Compare its vectors with `embed()`'s by ranking or `np.allclose`, never `==`: a text embedded
  in a different batch can differ in the last digits.

### CI

- `curriculum.toml`: give modules 31 to 35 (and any later module whose checks call `embed()`
  or start the fake with `embedding_models`) **`needs_models`**: `true`, or the list of models.
  A module that needs an on-demand group without a model (module 41 trains with PyTorch) says
  **`needs_groups = ["retrieval"]`**; see
  [Dependency groups](#dependency-groups-retrieval-and-multimodal).
- **Learners' CI** (`check.yml`) installs the default groups (`uv sync --frozen`), so Git-only
  and Python-only learners' CI stays as fast as before. Then
  `uv run --no-sync course models --needed` prints `needed`, `models` (the started modules'
  models, comma-separated), `cache-key` and `groups` (the `--group` arguments for every
  on-demand group the started modules need, empty when none); when `groups` isn't empty it
  runs `uv sync --frozen <groups>` (one sync for all of them), and only when `needed` is true
  does it restore the models from `actions/cache` and run
  `uv run --no-sync course models`, which fetches the started modules' models that weren't
  restored. The key names every needed model's repo and revision
  (`hf-<repo>-<revision>_<repo>-<revision>...`, `/` written `--`), so starting module 35 adds
  the reranker to the key and downloads once more; with the embedder alone it is still
  `hf-BAAI--bge-small-en-v1.5-<revision>`, so existing caches hit. Grading runs with
  `HF_HUB_OFFLINE=1`, so checks never download. Every `uv run` there has `--no-sync`, so the
  environment graded is exactly what the install steps made.
- **Platform tests** (`platform.yml`) install every group (`uv sync --frozen --all-groups`), and
  use `course models --all --needed` and `course models --all`, so every model is cached and
  fetched however few modules are started, then run pytest with `HF_HUB_OFFLINE=1`.

### Hosted embeddings, for the live runs

Module 31's live task embeds the same chunks with a hosted model and compares the rankings with
the local model's. The learner adds `LLM_EMBED_MODEL` to the root `.env`; the module sets
`live_needs = ["LLM_EMBED_MODEL"]`. Embeddings go to the same provider as chat
(`LLM_BASE_URL + "/embeddings"`, OpenAI's shape). What each provider offers (checked
2026-12-12):

- **Gemini** ([OpenAI compatibility](https://aistudio.google.com/docs/openai),
  [embeddings](https://aistudio.google.com/docs/embeddings),
  [pricing](https://aistudio.google.com/docs/pricing)): `POST
  https://generativelanguage.googleapis.com/v1beta/openai/embeddings` with
  `"model": "gemini-embedding-001"` (text only, up to 2,048 tokens per text, 3072 numbers by
  default, 128 to 3072 supported). Standard input is "Free of charge" on the free tier. Its
  free-tier rate limits aren't on the docs pages: they are shown in AI Studio. Use 001, not
  `gemini-embedding-2`: Embedding 2 returns ONE aggregated vector for all the inputs in a
  request, where 001 returns one per string. The compatibility page doesn't mention
  `dimensions`, but the owner's real call (2026-12-20) showed the endpoint honours it (768 in,
  768 numbers out; default 3072) and takes at most 100 inputs per request: see
  [Production modules](#production-modules-4550-the-shared-contract).
- **Ollama** ([OpenAI compatibility](https://docs.ollama.com/api/openai-compatibility)):
  `/v1/embeddings` takes `model`, `input` (a string or a list of strings), `encoding_format` and
  `dimensions`. `ollama pull nomic-embed-text` (274 MB), 768 numbers. Nomic's model card
  recommends the prefixes `search_document: ` and `search_query: `.
- **OpenRouter** (`POST https://openrouter.ai/api/v1/embeddings`): its public list,
  `GET https://openrouter.ai/api/v1/embeddings/models`, had 43 embedding models, two at price 0:
  `nvidia/nemotron-3.5-embed-1b:free` and `nvidia/nemotron-3.5-embed-8b:free`. The same models
  without `:free` are paid (from $0.015 per million tokens). Free routes come and go, have low
  rate limits, and some providers may keep what you send, so lessons name Gemini first and
  OpenRouter's `:free` embedding models as "if any are listed today".

### The pgvector table (module 32)

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE chunks (
    id        text PRIMARY KEY,         -- "<slug>#<n>"
    lesson    text NOT NULL,
    title     text NOT NULL,
    track     text NOT NULL,
    text      text NOT NULL,
    embedding vector(384) NOT NULL
);
CREATE INDEX ON chunks USING hnsw (embedding vector_cosine_ops);
```

- The image is **`pgvector/pgvector:pg17`** (on Docker Hub, for amd64 and arm64), run with
  Docker Compose: a service named **`db`**. The learner's code reads **`DATABASE_URL`** from the
  module's `work/llm-vector-db/.env`. Python talks to it with `psycopg` (v3) and
  `pgvector.psycopg.register_vector`; rank with `ORDER BY embedding <=> %s` (cosine distance;
  similarity is `1 - distance`).
- Checks start it with **`course.testing.compose_project(folder, publish={"db": 5432},
  env={"POSTGRES_PASSWORD": <a password the check makes up>})`**. It runs the learner's
  `compose.yaml` under a unique project name, puts `db`'s 5432 on a free port on 127.0.0.1
  (`project.port("db", 5432)`) and unpublishes every other port, so it never clashes with the
  learner's own copy; it waits for the services (and their health checks), fails kindly with
  their logs if one doesn't start, and always runs `down -v` afterwards. Give module 32 a
  `check_timeout` of a few minutes: the first run pulls the image (about 2 minutes on a
  laptop). `tests/test_platform_docker.py` runs this exact table and a nearest-neighbour query.
- Never a `services:` block in a workflow: the module's checks start what they need.

### Given code and Docker

- **Each module after 31 gets the earlier modules' reference functions as given code** in its
  `starter/` (e.g. `chunk_lesson`, `embed_chunks`, `search`), the way module 25 gave
  `call_model`. Copy them from the reference solutions; don't make learners rebuild them.
- **Only module 32's checks start Docker.** Modules 33 and 34 retrieve from an in-memory index
  (a numpy matrix of the chunk vectors, given code), so their checks never need Docker, and a
  learner who skipped the optional Docker modules can still do them.

### Rounding and ranking

CPUs differ in the last digits of a float (thread count, instruction set), so:

- Checks compare **rankings** (which chunk comes first, whether the expected chunk is in the
  top k) and use **margins** (`score_a > score_b + 0.02`), never exact floats.
- Lessons print scores **rounded to 2 decimal places**, and checks never compare a learner's
  printed score with more digits than that.

## Agent modules (37–39): the shared contract

Module 37 builds a research agent over the course lessons by hand, module 38 exposes its search
as an MCP server and calls it as a client, and module 39 rebuilds the agent in LangGraph and
compares the two. They share the tools, the eval set and how a run is scored, so follow this
exactly: each module's given code is the one before's reference solution.

### The tools

Two tools, the same in every agent module, sent to the model in OpenAI's `tools` shape (module
29). Their search is module 33's in-memory index (`index.py` given code: `build_index()`,
`search(index, query, k)`, bge, 800-character chunks), built once per process.

```json
[{"type": "function", "function": {
   "name": "search_lessons",
   "description": "Search the course lessons. Returns the k chunks closest in meaning to the query, best first.",
   "parameters": {"type": "object",
                  "properties": {"query": {"type": "string", "description": "What to look for"},
                                 "k": {"type": "integer", "description": "How many chunks (default 3)"}},
                  "required": ["query"]}}},
 {"type": "function", "function": {
   "name": "read_lesson",
   "description": "The whole text of one lesson, by its slug (e.g. git-undo).",
   "parameters": {"type": "object",
                  "properties": {"lesson": {"type": "string", "description": "The lesson's slug"}},
                  "required": ["lesson"]}}}]
```

- `search_lessons(query: str, k: int = 3) -> list[dict]`: each result is
  `{"id": "git-undo#8", "lesson": "git-undo", "title": "Undo anything: reflog and cherry-pick",
  "score": 0.7959, "text": "..."}`, best first: index.py's `(score, chunk)` pairs, with the
  score rounded to 4 places and `track` left out. The tool result sent back to the model is
  `json.dumps` of that list.
- `read_lesson(lesson: str) -> str`: the lesson's whole Markdown from
  `data/course-lessons.jsonl`. An unknown slug returns an error string, not an exception:
  `"No lesson called 'gti-undo'. Lessons: git-commits, git-branches, git-undo, git-conflicts,
  python-functions, python-dicts, python-errors, python-testing."`, sent back as the tool result
  (module 29: failures go back to the model as results).
- Agents record each step (`{"tool", "arguments", "result"}`) so a check can see which tools ran
  and which lessons the searches returned.

### The eval set: `data/agent-tasks.jsonl`

Twelve tasks (format and how they were checked: `data/README.md`). For each task:

- **Outcome check**: every `must_say` phrase is in the final answer, ignoring case.
- **Right-tool check**: every tool in `tools` was called at least once, and every slug in
  `lessons` is the `lesson` of at least one chunk a `search_lessons` call returned.
- **Runs per task: 3: run each task 3 times in a row**, one run finished before the next starts,
  and never in parallel (the fake tells runs apart by counting them, see
  [variants by run](#the-script-modulesslugfake_llmjson)). The agent's requests carry nothing
  that marks the run: **never send `seed`**, which Gemini's OpenAI-compatible endpoint rejects
  with a 400. Report the success rate (outcome and right-tool both pass) over all 36 runs, the
  mean number of model calls (steps) per run, and, for module 37's optional pass^k, the share of
  tasks where all 3 runs pass.
- Module 37's `fake_llm.json` scripts each task's 3 runs with 3 variants per rule: most runs
  succeed, and a few fail in a planned way (a wrong search, giving up early, a loop that hits
  the step budget), so the reported rate is a known number below 100% and a check can compare it
  exactly. A plan call must differ from the tool loop's first call in system prompt or tools
  (it does anyway, so the script can answer it with a plan), or the two count as two runs.

### MCP (module 38)

- **SDK**: the official [`mcp`](https://pypi.org/project/mcp/) package, **2.3.0** (released
  2026-10-02; `mcp>=2.3.0` in the `llm` group). Docs: <https://py.sdk.modelcontextprotocol.io/v2/>,
  checked 2026-12-18. **Version 2 renamed `FastMCP`**: the server class is
  `from mcp.server.mcpserver import MCPServer` (importing `mcp.server.fastmcp` raises an error
  that points at the [migration guide](https://py.sdk.modelcontextprotocol.io/v2/migration/#fastmcp-renamed-to-mcpserver)),
  and result fields are snake_case in Python (`tool.input_schema`, `result.is_error`,
  `result.structured_content`, `resource_templates`, `uri_template`, `mime_type`); the JSON on
  the wire is unchanged. Tutorials written for 1.x won't run: lessons say so.
- **Server**: `mcp = MCPServer("course-search")`, then `@mcp.tool()` on `search_lessons` and
  `read_lesson` (type hints and the docstring become the tool's schema; a returned list arrives
  as `structured_content == {"result": [...]}`, and as one JSON text block per item in
  `content`), `@mcp.resource("lesson://{slug}")`
  for a lesson, `@mcp.prompt()` for a prompt, and `mcp.run()` (stdio is the default transport).
- **Client**: `from mcp import ClientSession, StdioServerParameters, stdio_client`, then
  `async with stdio_client(params) as (read, write), ClientSession(read, write) as session:`,
  `await session.initialize()`, `list_tools()`, `call_tool(name, arguments)`,
  `list_resource_templates()`, `read_resource(uri)`, `list_prompts()`, `get_prompt(name, args)`.
  Protocol version negotiated: `2025-11-25`. (Tried end to end with 2.3.0: tool, resource
  template and prompt over stdio.)
- **Transport: stdio only.** No ports, so checks run in parallel safely.
- **How checks start a learner's server**: as the client does, with
  `StdioServerParameters(command=sys.executable, args=[str(work_dir() / "server.py")], cwd=..., env=...)`
  (never `uv run`, which may sync). **The server process gets only `HOME`, `LOGNAME`, `PATH`,
  `SHELL`, `TERM` and `USER` from the parent** (`mcp.client.stdio.get_default_environment()`),
  so pass everything else it needs in `env`: `HF_HOME`, `HF_HUB_OFFLINE`, `COURSE_TORCH_THREADS`,
  and `PYTHONPATH` (when set). `sys.executable` is the course's virtual environment's Python,
  so the server imports the same packages without `VIRTUAL_ENV`. A learner's own client needs the same `env` for
  the server to find the model offline. Give checks a timeout: the server loads bge (8 to 16
  seconds) before it answers.

### LangGraph (module 39)

- **Version**: [`langgraph`](https://pypi.org/project/langgraph/) **1.3.4** (released
  2026-12-16; `langgraph>=1.3.4` in the `llm` group), with `langgraph-checkpoint` 4.4.1 and
  `langchain-core` 1.9.5. Docs: <https://docs.langchain.com/oss/python/langgraph/interrupts>,
  checked 2026-12-18. It pulls in neither `openai` nor `langchain-openai` (`uv tree` and
  `uv.lock` checked). It does pull in `langsmith`, whose tracing is off unless one of
  `LANGSMITH_TRACING`, `LANGSMITH_TRACING_V2`, `LANGCHAIN_TRACING` or `LANGCHAIN_TRACING_V2` is
  `true` (`langsmith.utils.tracing_is_enabled` in 0.18.0): lessons never set them.
- **Nodes call the learner's own `httpx` client** (the `call_model` they have had since module
  26, pointed at `LLM_BASE_URL`), not a LangChain chat model: the graph adds control flow and
  state, and the requests stay the ones the learner can read. So no `langchain-openai`.
- **API used**: `from langgraph.graph import StateGraph, START, END`, a `TypedDict` state,
  `add_node`, `add_edge`, `add_conditional_edges`, `compile(checkpointer=...)`.
- **Human in the loop**: `from langgraph.types import interrupt, Command` and
  `from langgraph.checkpoint.memory import InMemorySaver`. A node calls `interrupt(payload)`;
  `graph.invoke(state, config)` (with `config = {"configurable": {"thread_id": "..."}}`) returns
  with `result["__interrupt__"]`; `graph.invoke(Command(resume=value), config)` with the same
  thread id carries on, and `interrupt()` returns `value`. The node runs again from its start
  on resume, so nothing before `interrupt()` may have side effects. (Tried with 1.3.4.)
- Checks drive the graph with the fake model, 3 runs of each task in a row, exactly like module
  37's agent, and module 39's optional task runs both agents on `data/agent-tasks.jsonl`. When
  comparing the two agents on one fake server, run one agent's 36 runs, then `clear()` (or use
  a fresh server) before the other's, so both see runs 1 to 3 of each task.

### Shared names

| Name | Where |
|---|---|
| `search_lessons`, `read_lesson` | the tools above |
| `data/agent-tasks.jsonl` | the eval set, read with `json.loads` per line |
| 3 runs in a row, no `seed` | the runs per task (`requests[i]["run"]` is 1, 2, 3) |
| `needs_models` | `true` for 37–39 (they search with bge); 35 adds `"reranker"` |
| `course.embeddings`: `RERANKER`, `load_reranker()`, `SECOND_MODEL`, `load_second_model()`, `embed_cached()` | module 35 (see [The local models](#the-local-models-embedder-reranker-second-embedder)) |

## Training and open-model modules (40–44): the shared contract

Module 40 runs open models locally (Ollama, in Docker), 41 trains a tiny model in PyTorch, 42
builds fine-tuning data, 43 fine-tunes (a classifier and LoRA on the CPU, then QLoRA on a free
GPU notebook), and 44 adds images and speech. They share the pieces below. The numbers come
from the CPU-training spike (branch `spike/cpu-training`, `spikes/cpu-training/README.md`,
2026-12-19), whose results are in [CURRICULUM.md](CURRICULUM.md)'s open questions.

### Dependency groups: `retrieval` and `multimodal`

Two dependency groups are installed only on demand (not in `default-groups`), each marked
`sys_platform != 'darwin' or platform_machine != 'x86_64'` because neither PyTorch nor
onnxruntime builds for Intel Macs any more:

| Group | Packages (locked, 2026-12-19) | Download | Modules |
|---|---|---|---|
| `retrieval` | torch 2.15.0, sentence-transformers, transformers 5.27.1, **peft 0.22.0** (with accelerate 1.16.0 and psutil, 1.4 MB more) | about 300 MB, 1 GB on disk | 31–39, 41, 43 |
| `multimodal` | faster-whisper 1.2.1 (ctranslate2 4.9.4, av 18.1.1, onnxruntime 1.32.0), sherpa-onnx 2.0.4 | 112 MB on Linux x86-64, 81 MB on Linux arm64, 59 MB on Apple-silicon Macs | 44 |

- **A module's groups** are its `needs_groups` list in `curriculum.toml` plus the group of each
  model in its `needs_models` (`course.embeddings.MODELS[name].group`). Module 41 trains with
  PyTorch but downloads no model: `needs_groups = ["retrieval"]`. Module 44:
  `needs_models = ["whisper-tiny", "kitten-tts"]` brings `multimodal`.
- **`course start`, `check`, `fake-llm` and `live`** install what's missing (`ensure_groups` in
  `cli.py`) in **one** `uv sync --group ... --group ...` naming every group any started module
  needs, because `uv sync` removes each group it isn't asked for: `uv sync --group multimodal`
  alone would take PyTorch away from a learner on module 43. A retrieval-only install keeps its
  old messages word for word. Learners who installed `retrieval` before peft joined it (anyone
  on modules 31–39 today) get one more `uv sync` at their next `start`, `check`, `fake-llm` or
  `live`, with a message saying peft is new (about 2 MB), not that something removed their
  packages; offline, that sync fails and the command stops, as for any missing group. Intel
  Macs are refused for either group, with the Codespace message.
- **CI**: `course models --needed` prints `groups=--group retrieval --group multimodal` (empty
  when none), and `check.yml` runs `uv sync --frozen ${{ steps.models.outputs.groups }}`
  when it isn't empty; see [CI](#ci). `platform.yml` installs `--all-groups`.
- TRL, bitsandbytes and `datasets` are in no group: only the GPU notebook installs them (below).
- faster-whisper 1.2.1 calls `av.open(..., metadata_errors=...)`, which PyAV 19 removed, so the
  group pins `av<19`. Lift it when faster-whisper releases a fix.

### The models and loaders

All pinned in `course.embeddings.MODELS` (new models go at the end: CI's cache key lists them
in order), fetched by `uv run course models`, loaded from the cache with `HF_HUB_OFFLINE=1`:

| `needs_models` name | Repo @ revision | Group | Load it | Size |
|---|---|---|---|---|
| `smollm2` | `HuggingFaceTB/SmolLM2-135M` @ `93efa2f097d58c2a74874c7e644dbc9b0cee75a2` (the spike's) | retrieval | `load_smollm2()` → `(tokenizer, model)` | 272 MB |
| `second-embedder` (reused) | `sentence-transformers/all-MiniLM-L6-v2` @ `1110a243fdf4706b3f48f1d95db1a4f5529b4d41` | retrieval | `load_classifier(labels)` → `(tokenizer, model)` | 92 MB |
| `whisper-tiny` | `Systran/faster-whisper-tiny` @ `d90ca5fe260221311c53c58e660288d3deb8d356` (MIT) | multimodal | `load_whisper()` | 78 MB |
| `kitten-tts` | `csukuangfj/kitten-nano-en-v0_2-fp16` @ `7d14a97d38072576ddca7a673ab5bb49c43bb169` (Apache-2.0) + `lexicon-en-us.txt` | multimodal | `load_tts()` | 30 MB |

- **SmolLM2 in float32, always.** transformers 5 loads SmolLM2 in bfloat16 (the dtype its
  weights were saved in), and on the spike's CPUs bfloat16 trained **3.7 to 35 times slower**.
  `load_smollm2()` passes `dtype=torch.float32`; lessons and starters write
  `AutoModelForCausalLM.from_pretrained(SMOLLM2, revision=SMOLLM2_REVISION, dtype=torch.float32)`.
  SmolLM2 has no pad token: the loader sets `pad_token = eos_token` (and the generation
  config's `pad_token_id`), as the spike did. It returns a fresh model each call, since peft's
  `get_peft_model` changes the model it wraps.
- **The classifier** (module 43's first fine-tune) is MiniLM with a new head:
  `AutoModelForSequenceClassification.from_pretrained(SECOND_MODEL, revision=SECOND_REVISION,
  dtype=torch.float32, num_labels=len(labels), id2label=dict(enumerate(labels)),
  label2id={l: i for i, l in enumerate(labels)})`, which is what `load_classifier(labels)` does.
  Naming the labels makes predictions read as lesson slugs. transformers still prints a load
  report saying `classifier.weight` and `classifier.bias` are "MISSING" (newly initialised):
  that's expected; say so in the lesson. Labels: `finetune_labels()` (the eight slugs, sorted).
- **Whisper** is faster-whisper (CTranslate2, no PyTorch), `device="cpu"`,
  `compute_type="int8"`: `segments, info = load_whisper().transcribe(path, language="en")`.
  Learners write `WhisperModel(WHISPER, revision=WHISPER_REVISION, device="cpu",
  compute_type="int8")` (repo id and revision: tested offline). Never `WhisperModel("tiny")` in
  a lesson or check: it asks for the repo's newest commit, which `course models` didn't cache,
  and fails with `HF_HUB_OFFLINE=1` (the same trap as the reranker's old id). On Apple silicon
  CTranslate2 logs a tip about its MPS backend; ignore it.
- **The voice** is sherpa-onnx's Kitten TTS nano (fp16, 24 kHz). sherpa-onnx 2 dropped
  espeak-ng, so the Kitten model needs a word list: `lexicon-en-us.txt`, from sherpa-onnx's
  `tts-models` GitHub release, pinned by SHA-256 (`TTS_LEXICON`) and kept in
  `$HF_HOME/course-files/<sha256>/` so CI's cache keeps it. Words not in it (e.g. "reflog")
  are skipped: write spoken test sentences from ordinary words. A sentence takes about half a
  second; `load_tts().generate(text, sid=0, speed=1.0)`, then
  `sherpa_onnx.write_wave(path, audio.samples, audio.sample_rate)`. Learners call `load_tts()`
  rather than build sherpa-onnx's config themselves (the optional task is about using speech,
  not configuring one engine); if a lesson shows the config, take the paths from
  `cached_path("kitten-tts")` and `extra_path(TTS_LEXICON)`. (piper-tts was ruled out:
  GPL-3.0. The lexicon's spellings come from CMUdict plus a list that is probably espeak-ng's,
  which is GPL-3.0: the file is downloaded, never committed.)
- Tests: a round trip (the voice says a sentence, Whisper writes it back) runs in about 3
  seconds; SmolLM2's offline load plus the classifier's in about 9.

### The dataset: `data/finetune-questions.jsonl`

435 questions labelled with the lesson that answers them, `{"id", "question", "lesson",
"answer", "split"}`, 348 `train` and 87 `held_out`, frozen like the corpus; how it was made and
the counts per lesson are in [data/README.md](../data/README.md). Read it with
`load_finetune_questions(split=None)`. The split is the spike's (stratified, seed 0, 20 % held
out), so its numbers stay comparable. Rules for modules 41–43:

- Train on `train`, score on `held_out`, never the reverse; module 43's GPU check verifies the
  ids scored.
- The labels are somewhat noisy (the Git lessons overlap): checks use margins over a baseline,
  never "100 %".
- **The training format** modules 42 and 43 share, character for character, in training and
  evaluation alike:

  ```python
  PROMPT = "Question: {question}\nReply with JSON naming the lesson that answers it.\nJSON:"
  completion = " " + json.dumps({"lesson": lesson})   # module 43 adds tokenizer.eos_token
  ```

  The loss counts the completion only. The spike also tried `{"lesson", "answer"}`: the
  135M model learned the format but made the answers up, and the lesson label was learned no
  better, so the course trains on the lesson alone (module 42's lesson uses that result).

### The fake: image and audio parts (module 44)

A chat message's `content` may be a list of parts, as Gemini's OpenAI-compatible endpoint takes
them (<https://ai.google.dev/gemini-api/docs/openai>):

```json
{"role": "user", "content": [
  {"type": "text", "text": "What does this diagram show?"},
  {"type": "image_url", "image_url": {"url": "data:image/png;base64,iVBORw0KGgo..."}},
  {"type": "input_audio", "input_audio": {"data": "UklGRiQ...", "format": "wav"}}
]}
```

- `/v1/chat/completions` checks every part (`check_content_parts`) and answers a malformed one
  with a 400 in OpenAI's error shape, naming the part in `param`
  (`messages[0].content[1].image_url.url`). It refuses: a part without `type`, or a type the
  role can't carry (user: `text`, `image_url`, `input_audio`; system and developer: `text`;
  assistant: `text`, `refusal`); an image that is a web address (Gemini documents only base64
  data URLs), not a base64 data URL, of a type Gemini doesn't read (it reads PNG, JPEG, WEBP,
  HEIC, HEIF: <https://ai.google.dev/gemini-api/docs/image-understanding#supported-formats>),
  not valid base64, or whose bytes aren't the type the URL says (PNG, JPEG and WEBP have a
  signature to check); audio whose `format` isn't `wav`, `mp3`, `aiff`, `aac`, `ogg` or `flac`
  (<https://ai.google.dev/gemini-api/docs/audio>; a MIME type such as `audio/wav` is the
  common mistake), whose `data` has a `data:` prefix, isn't base64, is empty, or isn't that
  format. `/v1/messages` is unchanged.
- Rules match text parts with `last_user` and friends as before, and on `has_image` /
  `has_audio` (any message).
- Each request's record has `images` (`[{"mime": "image/png", "bytes": 3141}]`) and `audio`
  (`[{"format": "wav", "bytes": 52044}]`), empty lists otherwise, so a check can assert the
  learner sent the file without decoding anything.

### The fake: Ollama's own API (module 40)

Module 40 talks to Ollama's OpenAI-compatible `/v1` and to its own API. The fake serves two of
its endpoints from a top-level `ollama_models` list in the module's `fake_llm.json`:

```json
"ollama_models": [
  {"name": "smollm2:360m-instruct-q4_K_M", "size": 270603315, "parameter_size": "361.82M",
   "quantization_level": "Q4_K_M", "parameter_count": 361821120, "context_length": 8192,
   "digest": "4ca41655e80ee494d564982eb1480e01af4ca817575c149b54f4c2aa0d225cc8"},
  {"name": "smollm2:360m-instruct-q8_0", "size": 386417713, "parameter_size": "361.82M",
   "quantization_level": "Q8_0",
   "digest": "dfd48b1fa28f91f94d51037458e22eb461591d2f2f92bb44b115c86ac11b560f"},
  {"name": "smollm2:360m-instruct-fp16", "size": 725566512, "parameter_size": "361.82M",
   "quantization_level": "F16",
   "digest": "297281b699fc51376006233ca400cd664c4f7b80ed88a47ef084f1e4b089803b"}
]
```

These are the real tags (sizes and digests from `registry.ollama.ai`'s manifests; the library
page, <https://ollama.com/library/smollm2>, shows 271 MB, 386 MB and 726 MB; all three are
GGUF, family `llama`, Apache-2.0, chat template ChatML, system prompt "You are a helpful AI
assistant named SmolLM, trained by Hugging Face"). Required: `name`, `size`, `parameter_size`,
`quantization_level`; optional: `digest`, `format` (`gguf`), `family` (`llama`), `families`,
`parameter_count`, `context_length`, `modified_at`, `template`, `parameters`, `license`,
`capabilities` (`["completion"]`).

- `GET /api/tags` → `{"models": [{"name", "model", "modified_at", "size", "digest",
  "details": {"parent_model", "format", "family", "families", "parameter_size",
  "quantization_level"}}]}` (<https://docs.ollama.com/api/tags>).
- `POST /api/show` with `{"model": "smollm2:360m-instruct-q4_K_M"}` → `{"license",
  "licenses", "parameters", "template", "details", "model_info", "capabilities",
  "modified_at"}`; `model_info` has `general.architecture`, `general.parameter_count`,
  `general.file_type` (GGUF's number: 15 for Q4_K_M, 7 for Q8_0, 1 for F16),
  `general.quantization_version` and `<family>.context_length`
  (<https://docs.ollama.com/api-reference/show-model-details>).
- No key, like a local Ollama. Errors are Ollama's `{"error": "<message>"}`
  (<https://docs.ollama.com/api/errors>): an unknown model is 404 `model '<name>' not found`, no
  `model` is 400 `model is required`, another `/api/` path is 404. A name without a tag means
  `:latest`. Without `ollama_models` the fake serves no `/api/` at all.
- `server.ollama_requests` lists these requests (their `api` is `"ollama"`); they aren't in
  `model_requests`.
- **Never put a real model name in `models`**: `fake_model_names()` treats every name there
  as fake, and a live run answered by a real Ollama's `smollm2:360m` would then fail
  `expect_live_run`. `ollama_models` is left out of that list.

### Ollama in Docker (module 40)

The devcontainer already has Docker-in-Docker; Ollama is **not** added to it. Module 40's
project runs it as a Compose service:

```yaml
services:
  ollama:
    image: ollama/ollama:0.40.24
    ports: ["127.0.0.1:11434:11434"]
    volumes: ["ollama-models:/root/.ollama"]
volumes:
  ollama-models:
```

`docker compose -f work/llm-open-models/compose.yaml up -d` (from the course folder, so the
learner never `cd`s away), then `... exec ollama ollama pull smollm2:360m-instruct-q4_K_M`
(271 MB), `...-q8_0` (386 MB) and `...-fp16` (726 MB). Name the tags in full: plain
`smollm2:360m` is the same file as `-fp16` (726 MB), and `smollm2` alone is the 1.7B model
(1.8 GB). The OpenAI-compatible
base URL is `http://localhost:11434/v1`, the native API `http://localhost:11434/api`.
`ollama/ollama:0.40.24` (pushed 2026-12-18) is about **3.5 GB compressed on amd64** (3,478,698,053
bytes) and 2.6 GB on arm64 (2,599,731,635 bytes), per Docker Hub; it was not pulled here, so the
size on disk is unmeasured (larger again). Lessons should warn about the download, and checks
never pull it: they use the fake's `/api/tags` and `/api/show`, and the real run is the live
task. A named volume keeps models out of the learner's folder; anyone who bind-mounts instead
gets `.ollama/` ignored by the course `.gitignore`. The port is published on `127.0.0.1` only, as in
module 32: Ollama has no authentication. The check accepts `"11434:11434"` too, and a fully
qualified image name (`docker.io/ollama/ollama:0.40.24`).

### Grading the GPU run: `expect_gpu_run()` (module 43)

QLoRA on a 1–3B model is required in module 43, on a free GPU notebook (Colab, or Kaggle if
Colab has none), graded from what the learner commits: `work/llm-finetune/qlora.ipynb`, saved
**with its outputs**, and `work/llm-finetune/gpu_run.json`, which the notebook's last cell
writes. Module 43 writes the notebook; the record's schema is fixed here:

```json
{
  "gpu": "Tesla T4",
  "model": "HuggingFaceTB/SmolLM2-1.7B",
  "revision": "effd688a12921b4cc83e3312b6feb579f70f9c71",
  "parameters": 1711376384,
  "versions": {"torch": "2.14.1+cu130", "transformers": "5.27.1", "peft": "0.22.0",
               "trl": "1.20.0", "bitsandbytes": "0.51.0", "accelerate": "1.16.0"},
  "steps": 110,
  "train_seconds": 133.4,
  "peak_gpu_gb": 2.02,
  "loss_log": [2.2031, 1.9012, 1.4951, "..."],
  "held_out_ids": ["q001", "q005", "..."],
  "base": {"valid_json": 0.963, "lesson_accuracy": 0.11},
  "tuned": {"valid_json": 0.991, "lesson_accuracy": 0.624}
}
```

`gpu` is `torch.cuda.get_device_name()`; `parameters` the base model's count; `loss_log` the
trainer's logged training losses in order; `held_out_ids` the ids scored; `base` and `tuned`
are fractions (0 to 1) of the held-out questions answered with valid JSON and with the right
lesson, base scored with the same prompt (few-shot if the lesson chooses). Extra keys are
allowed (the spike also kept `base_zero_shot`, `load_seconds`, `eval_seconds_per_model`).

```python
from course.testing import expect_gpu_run

def test_task6_qlora_on_a_free_gpu():
    """QLoRA on a free GPU beats the base model"""
    expect_gpu_run(models=["HuggingFaceTB/SmolLM2-1.7B", "Qwen/Qwen3-1.7B"], margin=0.2,
                   see={"files": "lesson.md#task-6-qlora-on-a-free-gpu", "loss": "lesson.md#reading-the-loss"})
```

It fails kindly, one message each (`see` is one anchor for all, or a dict per check: `files`,
`run`, `record`, `gpu`, `model`, `loss`, `held_out`, `scores`, `numbers`), when: either file
isn't committed (or is only on disk); the notebook isn't one, or no code cell has outputs
(never run, or saved without outputs); the record lacks a key or has the wrong type; `gpu`
doesn't start with Tesla, NVIDIA, GeForce, Quadro or TITAN, or says CPU, MPS, Apple, Metal or
TPU; the model isn't in `models` (when given) or has fewer than `min_params` (1e9) or more than
`max_params` (3e9) parameters; the loss log has fewer than `min_losses` (10) entries, or the
mean of its last `max(3, n // 4)` entries isn't `min_drop` (10 %) below the mean of its first
as many; `held_out_ids` isn't exactly the dataset's held-out ids (each once); `tuned`'s
`lesson_accuracy` is below `base`'s plus `margin` (0.1); or the notebook's outputs never print
the GPU's name, `steps`, `train_seconds`, the last loss, or either accuracy (as a fraction or a
percentage, within rounding), so a record typed by hand fails. It returns the record.

### The GPU notebook's pins

The notebook's first cell installs exactly what the spike ran on Colab's free T4:

```python
%pip install -q transformers==5.27.1 peft==0.22.0 trl==1.20.0 bitsandbytes==0.51.0 accelerate==1.16.0 datasets==5.2.0
```

`datasets==5.2.0` because transformers 5.27.1 needs huggingface-hub 2.4 or later, and only
datasets 5.1 or later accepts that; those need pyarrow 24 or later. Don't pin `pyarrow<24`: the
install becomes impossible (tested on Colab, 2026-12-20). pip then prints an ERROR line about
Colab's preinstalled cudf wanting pyarrow<24; it's harmless, and the lesson's error table says so. The spike's
run (SmolLM2-1.7B @ `effd688a12921b4cc83e3312b6feb579f70f9c71`, 4-bit NF4, LoRA r=16 on every
linear layer, batch 8 of up to 256 tokens, 110 steps): load 61 s, training **133.4 s (2.2 minutes)**, scoring 48.4 s per
model on 109 held-out questions, peak GPU memory 2.02 GB; base zero-shot 0 % right lesson
(17 % valid JSON), base 3-shot **11 %**, tuned **62 %** (99 % valid JSON).
Module 43's own notebook, run end to end on a free Colab T4 on 2026-12-20 (348 train, 87 held
out, 88 steps): load 53.2 s, training 99.0 s, peak GPU memory 1.66 GB, scoring 15.5 s per
model; base zero-shot 0 % right lesson (11.5 % valid JSON), base 3-shot **5.7 %**, tuned
**60.9 %** (100 % valid JSON).

### Test budgets

- Training in module tests and checks must fit CI's `--timeout=300`, with four xdist workers
  sharing the cores. Learners' scripts take the step count as an option (`--steps`); tests
  run a handful of steps.
- Checks read the committed loss log and config rather than retraining, and re-score a
  committed adapter on a small held-out slice.
- Compare losses by windowed means and scores by margins over a baseline, never exact floats
  and never first-vs-last (one noisy step decides those).
- Memory: the free 2-core Codespace had only 4.3 GB available; keep a training step to about
  1,000 tokens (e.g. batch 4 of 256).
- For scale, from the spike on a Mac with 2 threads: SmolLM2-135M LoRA needs about 300 steps to
  beat a 3-shot base (48 % vs 25 % on 64 held-out questions); the MiniLM classifier reached
  57 % in 3 epochs (12 s) and 74 % in 8 (about 30 s). That's lesson material, not test material.

### Model files and `.gitignore`

Weights never go in a learner's repo (the Hub, Git LFS or an artifact store take them; the repo
keeps the script, its config and its results). The course's own `.gitignore`, delivered to
learners by `course upgrade` like every course-owned file, ignores `*.safetensors`, `*.gguf`,
`*.bin`, `*.pt`, `*.pth`, `checkpoints/`, `checkpoint-*/` (Hugging Face's Trainer) and
`.ollama/`, **except** `work/llm-finetune/adapter/adapter_model.safetensors`, the small LoRA
adapter module 43 commits (its `adapter_config.json` isn't ignored anyway; a merged model is).
That root file is the safety net from the day a learner upgrades. Modules 40, 41 and 43 still
teach the rule: each task has the learner write their own `work/<slug>/.gitignore`, and the
check asks Git rather than reading the file: `git check-ignore -v <path>` names the file and
line whose rule matched, so a check can require that `work/<slug>/.gitignore` (the deeper
file, which wins) ignores `work/<slug>/checkpoints/x.pt` and doesn't ignore the adapter.

### Docs checked (2026-12-19)

PyPI JSON for peft, faster-whisper, sherpa-onnx and av (`https://pypi.org/pypi/<name>/json`);
<https://docs.astral.sh/uv/guides/integration/pytorch/>;
<https://ai.google.dev/gemini-api/docs/openai>,
<https://ai.google.dev/gemini-api/docs/image-understanding>,
<https://ai.google.dev/gemini-api/docs/audio>; <https://docs.ollama.com/api/tags>,
<https://docs.ollama.com/api-reference/show-model-details>, <https://docs.ollama.com/api/errors>;
<https://ollama.com/library/smollm2/tags> and `registry.ollama.ai/v2/library/smollm2/manifests/<tag>`;
`hub.docker.com/v2/repositories/ollama/ollama/tags`; `huggingface.co/api/models/<repo>` for
each pinned revision; the sherpa-onnx `tts-models` release
(<https://github.com/k2-fsa/sherpa-onnx/releases/tag/tts-models>).

## Production modules (45–50): the shared contract

Module 45 traces the course assistant, 46 makes it reliable, 47 defends it, 48 serves it as an
API, 49 (optional) serves an open model fast, and 50 deploys the API. Modules 45, 46, 47, 48 and
50 start from **one shared assistant** and each adds one layer of its own. They never build on
each other's layers, so a learner never depends on their own earlier code, and the modules can
be written in parallel. Module 49 has no assistant: a small httpx client and a benchmark. Owner
decisions (2026-12-20) are in [CURRICULUM.md](CURRICULUM.md)'s open questions.

### The shared assistant: `tests/assistant_base/assistant.py`

One file, about 300 lines, written for beginners like module 33's starter, which it grows from:
module 33's chunker (paragraphs packed into chunks of at most 800 characters, 256 chunks),
system prompt, context format (`<chunk id="..." title="...">` blocks, then `Question: ...`) and
citation format (`[git-undo#8]`). Its docstring starts `"""Given code: the course assistant.`
It imports only the standard library, `httpx` and `python-dotenv`: never torch,
sentence-transformers, numpy or `course.*`, so module 50's image stays small (Render's free
service has 512 MB of RAM and 0.1 CPU).

| Name | What it does |
|---|---|
| `load_settings()` | Loads `work/<slug>/.env` (beside the file), then the course root's `.env`; returns `{"base_url", "api_key", "model", "embed_model", "embed_dimensions", "min_score", "timeout"}` from `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`, `LLM_EMBED_MODEL`, the optional `LLM_EMBED_DIMENSIONS`, the optional `ASSISTANT_MIN_SCORE` (default `MIN_SCORE`, 0.70) and the optional `LLM_TIMEOUT` in seconds (default `TIMEOUT`, 60; a CPU Ollama needs about 600). A missing variable raises `AssistantError`: "LLM_EMBED_MODEL isn't set. Copy .env.example to .env in work/<slug>/ (see the lesson)." |
| `connect(settings)` | One `httpx.Client` with the base URL, `Authorization: Bearer <key>` and `settings.get("timeout", TIMEOUT)` seconds of timeout (`.get`, because checks build settings by hand). `course live`'s recording proxy waits up to 900 s, above any sensible `LLM_TIMEOUT`. httpx joins a base URL with or without a trailing `/` and `"/chat/completions"` cleanly (tested). |
| `load_lessons(path=None)` | `data/course-lessons.jsonl` from the course root, or `ASSISTANT_CORPUS`. Module 50's image carries no corpus: its chunks live in Postgres, indexed once by the learner's `index.py`, so the service never calls `load_lessons`. |
| `chunk_lesson(lesson)` | Module 33's chunker, unchanged. |
| `embed(client, model, texts, dimensions=None)` | `POST /embeddings` in batches of `embed_batch()`: `EMBED_BATCH` = 100 (Gemini refuses 101 or more), or `ASSISTANT_EMBED_BATCH` (10 suits a CPU Ollama, so each request ends within the timeout), vectors in input order (sorted by `index`). `dimensions` is sent only when set. A 429 is the one retry in the base: `Retry-After` in seconds (at most 60), else 30 s then 60 s (Gemini sends no `Retry-After`, and its free tier allows 100 embedded texts a minute, counting each text as a request), up to 3 tries, embeddings only, commented as "the minimum to get the index through a free tier". Any other non-2xx raises `AssistantError(status, message)` with the provider's own message. Embedding `usage` is never read (Gemini sends none). |
| `build_index(client, settings)` | Chunks and embeds every lesson, and keeps the vectors in `<course root>/.cache/assistant/<model>[-<dimensions>].json` (git ignores `.cache/`; `ASSISTANT_CACHE` moves it), keyed on the SHA-256 of each chunk's text. The cache is saved after every batch, so a run that stops halfway (a timeout) carries on where it stopped. Prints "Indexed 256 chunks: N embedded, M from the cache." to stderr; returns `{"chunks", "vectors", "embedded", "cached"}`. A cache it can't write is a warning, not an error. |
| `search(index, query_vector, k=4)` | True cosine (every vector normalised: Gemini's shortened vectors aren't), best first, as `(score, chunk)` pairs. Pure Python: about 256 × 768 multiplications a question. |
| `chat(client, model, messages)` | ONE `POST /chat/completions`, the parsed JSON. `AssistantError` with the status and the provider's message on a non-2xx. **No retries, no streaming, no cache**: modules 46 and 48 add those. |
| `answer(client, index, settings, question, k=4)` | Embeds the question, retrieves, and returns `NO_ANSWER` ("I don't know: nothing in the lessons matches that question.") with **no model call** when the best score is under `min_score`; otherwise builds the messages (`build_messages`), calls `chat`, and keeps only the citations whose ids were retrieved (`cite`). Returns `{"question", "answer", "citations", "chunks", "model", "usage"}`: `chunks` are the retrieved chunks with their `score`, `model` and `usage` are copied from the reply (`None` for "I don't know"). |
| `main(question)` | `uv run python work/<slug>/assistant.py "How do I undo my last commit?"` prints the answer and its sources. |

Also public: `AssistantError` (`.status`, `.message`), `SYSTEM`, `NO_ANSWER`, `MIN_SCORE`,
`EMBED_BATCH`, `TIMEOUT`, `embed_batch`, `build_messages`, `cite`, `normalise`.

- **The identity rule.** Each module copies the file into `starter/assistant.py` **unchanged**.
  `tests/test_assistant_base.py` fails if any `modules/*/starter/assistant.py` that starts with
  the marker docstring differs from the canonical copy by one byte, and says how to re-copy it.
  To change the assistant, change `tests/assistant_base/assistant.py` and copy it over every
  starter in the same pull request. The learner's own layer goes in new files (`observe.py`,
  `reliable.py`, `guard.py`, `app.py`, ...); tasks may have learners edit their copy in `work/`.
  It counts toward each module's 20-file limit.
- **The fake fragment** is `tests/assistant_base/fake_llm.json`: `model`, `embedding_models:
  ["course-embed"]` and module 33's grounded and "memory" rules for three questions ("How do I
  undo my last commit?", "What does a KeyError mean?", "How do I run one test file with
  pytest?"). A module's `fake_llm.json` starts from a copy of those keys and rules and adds its
  own (JSON has no includes). The KeyError reply also cites `python-errors#5`, which isn't
  retrieved, so `cite` drops it: a ready-made example of a made-up citation.
- **Checks** run a copy of the learner's `work/<slug>/assistant.py` with `LLM_BASE_URL`,
  `LLM_API_KEY`, `LLM_MODEL` and `LLM_EMBED_MODEL=course-embed` set to the fake, and
  `ASSISTANT_CACHE` in a temporary folder (or count on the cache: it's keyed on the text, so
  it's always right). `needs_models = true` for 45, 46, 47, 48 and 50.

### The embedding path

The assistant always embeds over HTTP: OpenAI-compatible `POST {LLM_BASE_URL}/embeddings` with
`LLM_EMBED_MODEL`, on the same provider as chat. In checks the fake serves real
`BAAI/bge-small-en-v1.5` vectors (384 numbers); in live runs and production the learner's
provider serves them (Gemini's `gemini-embedding-001`, or Ollama's `nomic-embed-text`).

- **`live_needs = ["LLM_EMBED_MODEL"]`** for modules 45–48, so `course live` refuses kindly
  without it and passes it through.
- **The cache** means a live run embeds each chunk once per model (and size) across modules:
  the first live run of batch 5 sends 3 embedding requests (100, 100 and 56 chunks), and the
  record holds one short entry per request ("100 vectors of 3072 numbers"), never the vectors
  (`tests/test_live.py` runs a 256-chunk index through the proxy). Later runs embed only the
  questions.
- **Vector sizes** are whatever the provider returns: 384 on the fake, 3072 for Gemini by
  default, 768 for nomic-embed-text. Nothing hard-codes 384. Module 50 sets
  `LLM_EMBED_DIMENSIONS=768` (Gemini honours `dimensions`, measured 2026-12-20; its default 3072
  is over pgvector's 2,000-dimension limit for an HNSW index on `vector`), and sizes its
  `vector(N)` column from configuration. The fake accepts `dimensions`: under 384 it shortens
  and renormalises, 384 or more it ignores, so `LLM_EMBED_DIMENSIONS=768` works against it.
- **`ASSISTANT_MIN_SCORE` per provider.** Each embedding model scores differently.
  - bge on the fake, measured through the assistant (2026-12-20): on-topic top scores 0.76 to
    0.83 (12 questions), off-topic 0.45 to 0.63 (8 questions), so module 33's **0.70** holds
    with a margin of at least 0.06 on each side. It's `MIN_SCORE` in the code.
  - Gemini (`gemini-embedding-001`, 768 dimensions), measured through the assistant
    (2026-12-22): on-topic top scores 0.654 to 0.762 (12 questions), off-topic 0.462 to 0.643
    (11 questions), plus "How do I rebase my branch onto main?", which no lesson covers, at 0.701.
    **0.65** answers all 12 on-topic questions and refuses 11 of the 12 others with no model call;
    the rebase question passes, and the prompt's "I don't know" rule has to catch it. The margin
    is thin (0.004 above the best off-topic score, 0.011 below the worst on-topic one), so the
    lessons say 0.65 is a starting point to check against your own questions.
  - At Gemini's default 3072 dimensions the scores move (on-topic 0.673 to 0.768, off-topic up
    to 0.659 for "squash"), so 0.65 would let a question through. Every Gemini setup in modules
    45–50 therefore sets `LLM_EMBED_DIMENSIONS=768`: one threshold, the size module 50's pgvector
    column needs, and one shared vector cache (`gemini-embedding-001-768.json`).
  - Gemini quirks the assistant handles: the first vector has no `"index"` (a zero is left out),
    and the 429 for the free tier's 100 embedded texts a minute has no `Retry-After`.
  - **Gemini's free tier counts every embedded text as a request: 100 a minute, 1,000 a day**
    (seen 2026-12-22). Indexing the 256 chunks is 256 of them, so the first index takes two or
    three minutes of 429s the assistant waits out, and uses a quarter of the day. The cache in
    `.cache/assistant/` is shared by every module in one course folder, so a learner pays it
    once; a new `LLM_EMBED_DIMENSIONS` is a new cache and pays it again. On a 429 whose message
    says "per day", `embed()` stops at once and says to try tomorrow, and `course live`'s hint
    says the same. Lessons must never call the index "3 requests" for Gemini.
  - Learners put `ASSISTANT_MIN_SCORE` for their real provider in the **course root's** `.env`.
    Never in a module's `.env.example`: that file loads first, so its value would shadow the
    root one in a live run (`course live` forwards only `LLM_*` variables).

### The API contract (modules 48 and 50)

Module 48's learners write this API; module 50 deploys a given `app.py` with the same contract,
so module 50 doesn't depend on the learner's module 48 code.

- **`GET /health`** → 200 `{"status": "ok", "version": "<commit or 'dev'>"}`, no auth.
  `version` comes from `APP_VERSION` (default `dev`); on Render, from `RENDER_GIT_COMMIT`.
- **`POST /ask`** with `{"question": "<1 to 500 characters>"}` → 200 `{"answer", "citations",
  "model", "usage"}`. Bad bodies get 422 (FastAPI's default). `AssistantError` maps to 502 with
  a safe `detail`: never the provider's raw message or the key.
- **`POST /ask/stream`**, the same body → `text/event-stream` through
  `fastapi.sse.EventSourceResponse` (FastAPI's own SSE, added in 0.135.0; `EventSourceResponse`
  and `ServerSentEvent` import from 0.168.3, checked; no `sse-starlette` in learner code):
  - `event: token` events with `{"text": "..."}`;
  - then one `event: done` with `{"citations": [...], "usage": {...}}`;
  - `event: error` with `{"detail": "..."}` if the model fails mid-stream.
- **Auth**: `Authorization: Bearer <key>`, the keys from `ASSISTANT_API_KEYS`
  (comma-separated), compared with `secrets.compare_digest`. A missing or wrong key gets 401
  `{"detail": ...}` with `WWW-Authenticate: Bearer`. Keys never appear in logs.
- **Rate limits** get 429 `{"detail": ...}` with an integer `Retry-After`.
- **One JSON log line per request** to stdout: method, path, status, milliseconds, a request id.
- **Endpoints are `def`, not `async def`**, where they call the assistant's sync client
  (FastAPI runs `def` endpoints in a threadpool); the stream uses `httpx.AsyncClient`.
- It runs with `uv run uvicorn app:app --port 8000` from `work/<slug>/`; in module 50's image,
  `uvicorn app:app --host 0.0.0.0 --port ${PORT:-10000}` (Render sets `PORT`; its default is
  10000).

### The fake: embedding rules (modules 45 and 46)

A rule whose `when` has `"api": "embeddings"` applies to `POST /v1/embeddings` only (chat rules
never do). It matches on `model` (the embedding model asked for) and `call` (the Nth embeddings
request since the server started, counted **apart from chat**, so embeddings never shift a chat
rule's `call`), nothing else. Each reply is `{"delay": seconds}` (the vectors come back late),
`{"error": {...}}` (any status, with `retry_after` and the rest, as for chat), both, or `{}`
(normal). `replies` sequences work, so "429, then success" retries embeddings too; `variants`
don't apply. The rule's name is in `requests[i]["rule"]`.

```json
{"name": "slow-embeddings", "when": {"api": "embeddings", "model": "course-embed"},
 "reply": {"delay": 0.5}},
{"name": "embed-down", "when": {"api": "embeddings", "model": "course-embed-backup"},
 "reply": {"error": {"status": 503, "message": "Embeddings are down."}}}
```

The other scripts batch 5 needs already worked and are now tested
(`tests/test_fake_llm.py`, "modules 45-49"): two 503s (or 429s with `Retry-After: 1`) then a
success (`replies`); one model always failing and a second answering (`when.model`); a `delay`
longer than the client's timeout; a slow model call with fast embeddings (a chat rule's `delay`
never touches embeddings); a reply that follows an instruction planted in a chunk
(`any_message`, which reads the retrieved context too).

### The fake: llama.cpp mode and slots (module 49)

`"server": "llama.cpp"` in a script makes the fake answer like llama.cpp's own server
(`llama-server`) as well as an OpenAI-compatible one. Field names come from llama.cpp v1.2.0
(tag commit `7b923e60af99239b876f33c192b736623ab573cf`): `tools/server/README.md`,
`server-common.cpp` (`server_slot_stats::to_json`), `server-task.cpp`, `server-context.cpp`.

```json
{"server": "llama.cpp", "slots": 4, "model": "course-llama",
 "model_path": "/models/SmolLM2-360M-Instruct-Q4_K_M.gguf", "ctx_size": 8192, "loading": 2,
 "rules": [{"name": "answer", "reply": {"text": "Use git reflog.", "delay": 0.2, "chunk_delay": 0.03}}]}
```

- **`timings`** on every chat completion, and on the last streamed chunk (the usage chunk when
  `include_usage` is set), as llama.cpp does: `cache_n`, `prompt_n`, `prompt_ms`,
  `prompt_per_token_ms`, `prompt_per_second`, `predicted_n`, `predicted_ms`,
  `predicted_per_token_ms`, `predicted_per_second`. `predicted_n` is `usage.completion_tokens`;
  `prompt_n + cache_n` is `usage.prompt_tokens`. The reply's `delay` is the prompt processing
  (prefill) and `chunk_delay` the time per word-sized piece of generation, **streamed or not**
  in this mode, and `prompt_ms` and `predicted_ms` are the times the fake really waited, so
  `prompt_per_second` and `predicted_per_second` are consistent with them.
- **`GET /health`** (and `/v1/health`) → 200 `{"status": "ok"}`, no key; the first `loading`
  checks (default 0) get llama.cpp's 503 `{"error": {"code": 503, "message": "Loading model",
  "type": "unavailable_error"}}`, for a wait-until-ready loop.
- **`GET /props`** → `default_generation_settings` (`n_ctx` = `ctx_size` ÷ `slots`, the context
  split across slots, and a few `params`), `total_slots`, `model_alias` (the script's `model`),
  `model_path` (default `/models/<model>.gguf`), `modalities`, `build_info`, `is_sleeping`.
- **No key needed**, like `llama-server` without `--api-key`, unless the script sets `api_keys`
  (or the check passes `api_key=`).
- **`slots`** (default 1, like `--parallel 1`): at most N requests generate at once; the rest queue for a
  free slot (a semaphore around the reply's delay and generation), as `--parallel N` does. Time
  spent queueing isn't in the timings. Sending 1, 2, 4, 8 requests at once, throughput rises up
  to N, then flattens. Test it with small delays and margins, never exact times (CI runs four
  xdist workers): lower bounds are guaranteed, upper bounds must be generous.
- **Name the model `course-*`, never after the GGUF**, in `model` and in `models`:
  `fake_model_names()` reads both (not `model_path`), and would treat the learner's real
  llama.cpp run as fake if a real name were there (the same trap as `ollama_models`; tested).
- `/health` and `/props` exist only in this mode; other scripts answer them 404.

### Grading the deployment: `expect_deploy_run()` (module 50)

Module 50's real run is the deployment. `course live` can't record it (the model is called from
Render, not through the local proxy), and Ollama can't be the model (Render can't reach a
laptop). The learner's own `smoke.py <url>` writes `work/llm-deployment/deploy_run.json`, which
they commit:

```json
{
  "url": "https://course-assistant-x1y2.onrender.com",
  "when": "2026-12-21T10:04:12Z",
  "cold_start_seconds": 51.7,
  "version": "<the full SHA /health reported>",
  "health": {"status": "ok", "version": "<the same SHA>"},
  "unauthenticated": {"status": 401, "detail": "Missing or invalid API key."},
  "ask": {"question": "How do I undo my last commit?", "status": 200,
          "answer_preview": "Run `git reset --soft HEAD~1` [git-undo#8].",
          "citations": ["git-undo#8", "git-undo#9"], "model": "gemini-3.5-flash-lite",
          "usage": {"prompt_tokens": 1180, "completion_tokens": 62, "total_tokens": 1242}},
  "requests": [
    {"method": "GET", "path": "/health", "status": 200, "seconds": 51.7, "auth": false,
     "headers": {"content-type": "application/json", "rndr-id": "..."}},
    {"method": "POST", "path": "/ask", "status": 401, "seconds": 0.08, "auth": false,
     "headers": {"www-authenticate": "Bearer"}},
    {"method": "POST", "path": "/ask", "status": 200, "seconds": 2.4, "auth": true, "headers": {}}
  ]
}
```

`when` is UTC with its timezone; `cold_start_seconds` how long the first `/health` 200 took to
come, counting every attempt and the waits between them (so at least the `/health` requests'
own seconds up to that 200); each request has `method`, `path`, `status`, `seconds`, `auth` (whether it sent the
key) and the response `headers` worth keeping, names in lower case (`content-type`,
`www-authenticate`, `retry-after`, `rndr-id`, `x-render-origin-server`, ...), never the key.
Extra keys are allowed.

```python
from course.testing import expect_deploy_run

def test_task5_the_real_deployment():
    """Your deployed service passes its smoke test"""
    expect_deploy_run(see={"files": "lesson.md#task-5-the-real-deployment", "auth": "lesson.md#keys"})
```

`expect_deploy_run(slug=None, *, hosts=("onrender.com",), require_header=None,
record_file="deploy_run.json", see=None) -> dict` fails kindly, one message each (`see` is one
anchor, or a dict per check: `files`, `record`, `url`, `health`, `auth`, `ask`, `version`,
`time`, `header`), when:

- the record isn't committed (or is only on disk), or isn't valid JSON with those keys and types;
- the URL isn't `https://` on a host in `hosts` (the parsed hostname, so
  `onrender.com.attacker.example` fails);
- no `GET /health` got 200 with `{"status": "ok"}`;
- no `POST /ask` without the key was refused with 401;
- no `POST /ask` with the key got 200 with citations that are all real chunk ids, rebuilt from
  the corpus with the chunker (`course.testing.corpus_chunk_ids()`, 256 ids; tested against the
  assistant's `chunk_lesson`), not trusted from the record;
- `version` differs from `/health`'s, or isn't a commit in the learner's history at or before
  HEAD (`git cat-file -e <sha>^{commit}` and `git merge-base --is-ancestor <sha> HEAD`); `dev`
  gets its own message, pointing to `RENDER_GIT_COMMIT`. Learners' CI checks out with
  `fetch-depth: 0`, so the history is there;
- `when` has no timezone, is earlier than that commit's date, or is more than an hour after the
  commit that saved the record;
- `cold_start_seconds` is shorter than the `/health` requests up to the first 200 took, or
  `ask.status` isn't 200 (cross-checks against the request list);
- `require_header` is given and no response carried it. **Off by default**: Render documents
  `Rndr-Id` (<https://render.com/docs/logging>) but whether free services send it is
  unconfirmed, and `x-render-origin-server` is undocumented. The record keeps the headers, so
  once the owner's real deploy shows what free services send, module 50 can turn it on.

It returns the record. Until a Render header can be required, a careful forgery (a consistent
record typed by hand, citing real chunks and a real commit) still passes: the checks stop
careless or copied records, not a determined learner.

**Cold starts.** A free Render service sleeps after 15 minutes without traffic and takes about a
minute to wake; Neon also scales to zero (after 5 minutes; it wakes in a few hundred
milliseconds). So the smoke test waits **up to about 3 minutes, with backoff** (say 2 s,
doubling to 15 s) for the first `/health` 200, and records how long that took.

### Production stack: Render and Neon (as verified, 2026-12-20)

- **Render, free web service** (<https://render.com/docs/free>): 0.1 CPU and 512 MB RAM; spins
  down after 15 minutes without inbound traffic, and waking "takes about one minute"; 750 free
  instance hours per workspace per month; an ephemeral filesystem and no persistent disk. Free
  Render Postgres expires 30 days after creation (then a 14-day grace period), which is why
  module 50 uses Neon. Images must be `linux/amd64` (<https://render.com/docs/docker>):
  learners on Apple silicon build with `--platform linux/amd64`, or let Render build from the
  Dockerfile.
- **Render's environment** (<https://render.com/docs/environment-variables>): `PORT`, the port
  the server binds to, **default 10000**; `RENDER_GIT_COMMIT`, "the commit SHA for a service or
  deploy", all runtimes; `RENDER_EXTERNAL_URL`, the service's `onrender.com` URL.
- **Deploys**: a `render.yaml` Blueprint (<https://render.com/docs/blueprint-spec>) with
  `runtime: docker`, `plan: free`, `healthCheckPath: /health` and secrets as `sync: false`
  (`LLM_API_KEY`, `DATABASE_URL`, `ASSISTANT_API_KEYS`). `autoDeployTrigger` is `commit` by
  default, or `checksPass` (deploy only when every GitHub check on the commit passes, and not
  at all for a commit with no checks), or `off`. **Module 50 sets `autoDeployTrigger: off` and
  deploys through Render's deploy hook** (<https://render.com/docs/deploy-hooks>, a secret URL
  that triggers a deploy), called from the learner's own `.github/workflows/deploy.yml`:
  1. On a push to `main`, a `test` job runs the learner's own tests on the fake (`course
     fake-llm --background`, module 36's pattern).
  2. A `deploy` job (`needs: test`) POSTs to `${{ secrets.RENDER_DEPLOY_HOOK_URL }}`.
  3. It polls `/health` until `version` equals `${{ github.sha }}`, for up to about 5 minutes
     (a build plus a cold start).
  4. It runs `smoke.py`, with the service key from `${{ secrets.ASSISTANT_API_KEY }}`.

  `checksPass` isn't used because it waits on every check on the commit, including the course's
  own check workflow, which fails until `deploy_run.json` exists, so Render would never deploy.
  **Fallback, unconfirmed:** if deploy hooks turn out not to be on the free plan (the owner's
  real deploy will tell), use `autoDeployTrigger: commit`, and the workflow only waits on
  `/health` and runs the smoke test.
- **Accounts**: Render signs in with GitHub. Render's own article says no card is needed; some
  forum reports say a card prompt appears. Lessons say both.
- **Neon Free** (<https://neon.com/pricing>, <https://neon.com/docs/introduction/plans>):
  permanent, not a trial (no deletion or pausing for inactivity; inactive branches are archived
  automatically); no credit card; 100 projects, 1 GB storage per project, 100 CU-hours per
  project per month (up to 2 CU), 5 GB egress a month; scale-to-zero after 5 minutes idle,
  which can't be turned off, waking "within a few hundred milliseconds"; pgvector 0.8.7 on
  every plan (`CREATE EXTENSION IF NOT EXISTS vector;`). TLS is mandatory: at least
  `sslmode=require` (Neon's Python guide uses `?sslmode=require&channel_binding=require` with
  `psycopg.connect`). The pooled endpoint (`-pooler` in the host, PgBouncer in transaction
  mode) is for the web app; the direct one for migrations, `CREATE INDEX` and session `SET`.
- **Locally**, the same stack runs in Compose: the API plus `pgvector/pgvector:pg17`. The code
  is the same; only `DATABASE_URL` differs.
- **Gemini embeddings**, measured by the owner on a real key (2026-12-20): `POST
  https://generativelanguage.googleapis.com/v1beta/openai/embeddings` with
  `gemini-embedding-001` takes a list of inputs (3 in, 3 vectors), **at most 100 per request**
  (120 gets a 400 "at most 100 requests can be in one batch"); `dimensions` is honoured (768 in,
  768 out; default 3072); replies carry **no `usage`** (code that reads embedding usage allows
  it to be missing; module 45's cost table says "not reported"). Free-tier embedding limits
  aren't published (AI Studio shows them per project; a 2025 forum post says 100 RPM, 30k TPM,
  1k RPD): the 256-chunk index is 3 requests.

### Secrets on GitHub: a deliberate change from module 36

Module 36's eval gate runs on the fake in the learner's workflow, with no secrets. Deploying
needs two GitHub secrets:

- `RENDER_DEPLOY_HOOK_URL`, the Render deploy hook the `deploy` job POSTs to (not needed under
  the `commit` fallback above);
- `ASSISTANT_API_KEY`, one of the service's `ASSISTANT_API_KEYS`, for the smoke test and the
  optional eval step after a deploy.

**The LLM key and `DATABASE_URL` live only in Render's environment** (and the learner's own
`.env`), never in GitHub and never in the image. Lessons say this is a deliberate change from module 36's "no
secrets" rule, and why. Workflow checks require secrets only through `${{ secrets.X }}`.

### OWASP references

Lessons cite a risk by name and edition, never by bare number, using the **2026 edition** of the
OWASP Top 10 for LLM Applications (final, published 2026-08-04;
<https://genai.owasp.org/top-10-for-llm-applications-2026/>, repo
<https://github.com/GenAI-Security-Project/GenAI-LLM-Top10> under `2026/final/`): e.g. "Prompt
Injection (LLM01 in OWASP's 2026 Top 10 for LLM Applications)". The 2026 list: LLM01 Prompt
Injection, LLM02 Sensitive Information Disclosure, LLM03 Excessive Agency, LLM04 Supply Chain,
LLM05 Data and Model Poisoning, LLM06 Unbounded Consumption, LLM07 Misinformation, LLM08 Hidden
Context Exposure, LLM09 Vector and Embedding Weaknesses, LLM10 Improper Output Handling.
OWASP's main page (<https://genai.owasp.org/llm-top-10/>) still shows 2025, where Excessive
Agency was LLM06 and Unbounded Consumption LLM10: don't copy numbers from it.

### Dependencies

In the default `llm` group (locked 2026-12-20): `fastapi>=0.168.3` (for `fastapi.sse`),
`uvicorn>=0.58.0`, and `opentelemetry-api`, `opentelemetry-sdk` and
`opentelemetry-exporter-otlp-proto-http`, each `>=1.46.2`. uvicorn 0.58.0, starlette 1.10.0,
`opentelemetry-api` and `sse-starlette` 4.0.1 were already in the lock through `mcp` (and
FastAPI itself now depends on `opentelemetry-api`). Nine packages are new in the lock: fastapi,
opentelemetry-sdk, opentelemetry-semantic-conventions 0.67b2, the OTLP/HTTP exporter and its
parts (opentelemetry-proto, -exporter-otlp-proto-common, -exporter-otlp-common,
-exporter-http-transport) and googleapis-common-protos 1.76.0, about 0.98 MB of wheels;
protobuf 7.37.1 was already locked but now joins a default install (0.36 MB on Linux x86-64),
1.3 MB to download in all. Installed: about 5.6 MB (fastapi 1.1 MB, opentelemetry 2.5 MB,
protobuf and the Google protos 2.1 MB). `opentelemetry-proto`'s classes let module 45's checks run a tiny OTLP receiver
(stdlib HTTP) with no Docker.

Not added: `arize-phoenix` (Phoenix runs as a container), `arize-phoenix-otel` (plain
OpenTelemetry is enough: Phoenix takes OTLP/HTTP protobuf on port 6006 at `/v1/traces`),
`openinference-*`, `sse-starlette` as a direct dependency, any guardrail or classifier library
(module 47 writes its guardrails from scratch), and `opentelemetry-instrumentation-httpx`
(0.67b2 exists; module 45 builds its spans by hand and gives the instrumentation one paragraph).
Module 50's service has its own small `pyproject.toml` with only what it needs.

### Pins (manifests looked up 2026-12-20, nothing pulled)

Compressed size is the sum of the platform manifest's layers.

| Image or file | Tag or revision | Index digest | amd64 | arm64 |
|---|---|---|---|---|
| Phoenix (45) | `arizephoenix/phoenix:23.2.0` (also `version-23.2.0`: same digest) | `sha256:1da28a01ffc354d504210ba015c8feed2830691ba3b7d7142c55fd803e13aa21` | 334 MB | 330 MB |
| llama.cpp CPU server (49) | `ghcr.io/ggml-org/llama.cpp:server-v1.2.0` (release v1.2.0, 2026-12-16; also s390x) | `sha256:e3f7294ef852457f7eaebcd34bf021e26a5d3433d5f8f01183787debd3e109ca` | 316 MB | 309 MB |
| Python base (50) | `python:3.12.16-slim` (Debian trixie; matches the course's 3.12) | `sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14` | 43.3 MB | 43.6 MB |
| uv (50, build stage) | `ghcr.io/astral-sh/uv:0.14.0` (2026-12-17) | `sha256:63f073253f2826c7776cfd6072c08003422c4ada0ed87c7edc734ad2358f2c7f` | 19.9 MB | 18.7 MB |
| pgvector (50, local Compose) | `pgvector/pgvector:pg17` (module 32's tag) | `sha256:5b07d56d9dff59b4dcfa6bb385f1870c9c4a2f30389bab4444e8d361e0739061` | 172 MB | 171 MB |

- Phoenix's OTLP/HTTP and UI share port 6006; gRPC is 4317.
- llama.cpp's image listens on 8080: its config sets `LLAMA_ARG_HOST=0.0.0.0` and
  `LLAMA_ARG_PORT=8080` (entrypoint `/app/llama-server`; read from the manifest's config). The
  image does have a `HEALTHCHECK` (curl on `/health`): `docker compose ps` shows "(healthy)"
  (seen by module 49's builder, 2026-12-22), while the binary's own default port is now 9931. `course live` accepts
  `LLM_BASE_URL=http://localhost:8080/v1` (tested). `--parallel N` (`-np`) sets the slots.
- **The GGUF** module 49 serves: `bartowski/SmolLM2-360M-Instruct-GGUF`, file
  `SmolLM2-360M-Instruct-Q4_K_M.gguf`, 270,590,880 bytes, SHA-256
  `2fa3f013dcdd7b99f9b237717fa0b12d75bbb89984cc1274be1471a465bac9c2`, at revision
  `7be6f65f1db715fe5dc5a4634c0d459b4eed42ec` (2024-10-31); Apache-2.0, not gated. The official
  `HuggingFaceTB/SmolLM2-360M-Instruct-GGUF` (revision
  `593b5a2e04c8f3e4ee880263f93e0bd2901ad47f`) has only Q8_0 (386 MB).
- Module 50's multi-stage build: `FROM ghcr.io/astral-sh/uv:0.14.0` (or `COPY --from=` it) to
  install, `FROM python:3.12.16-slim` to run, built for `linux/amd64`.

### Test budgets

- FastAPI checks use `fastapi.testclient.TestClient` (no real port). Module 48's live task is
  the exception: its `live.py` starts uvicorn on a free port for the live run only.
- Checks never start Docker: they read `compose.yaml`, `Dockerfile`, `.dockerignore`,
  `render.yaml` and workflows. A module 50 check that builds an image (where Docker exists)
  sets `check_timeout`, as modules 23, 24 and 32 do.
- Tracing checks use `InMemorySpanExporter`, or a tiny OTLP receiver the test starts.
- Timings on the fake use margins, never exact times.

### Docs checked (2026-12-20)

Read for this section: <https://render.com/docs/free>,
<https://render.com/docs/environment-variables>; llama.cpp's `tools/server/README.md`, `server-common.cpp`, `server-task.cpp` and
`server-context.cpp` at tag v1.2.0; PyPI JSON for fastapi, uvicorn, the OpenTelemetry packages
and `opentelemetry-instrumentation-httpx`; `huggingface.co/api/models/<repo>` for both GGUF
repos; `docker buildx imagetools inspect` for every image. From the owner's separate
verification (same day, primary sources): <https://render.com/docs/blueprint-spec>,
<https://render.com/docs/deploy-hooks>, <https://render.com/docs/logging>,
<https://render.com/docs/docker>, <https://neon.com/pricing>,
<https://neon.com/docs/introduction/plans>,
<https://genai.owasp.org/top-10-for-llm-applications-2026/>, and the real Gemini calls.

## Agents in production (A1–A3 and the capstone): the shared contract

The optional fourth track. A1 (`agents-durable`) makes the support agent survive crashes and wait
for a person's approval, A2 (`agents-evals`) grades it on end states, paths and simulated
customers, A3 (`agents-operations`) puts it on a budget, catches loops, traces it and adds a
kill switch, and the capstone puts it behind an API. Like modules 45–50, every module starts
from **one shared base** and adds one layer file of its own. No module builds on another's layer.

### The base: `tests/support_base/`

Four files, each starting with the marker docstring `"""Given code: the support desk`, that import
each other by plain name (`from desk import ...`) from the learner's `work/<slug>/` folder.
They import only the standard library, `httpx`, `python-dotenv` and `langgraph`.

| File | What it gives |
|---|---|
| `desk.py` | `open_desk(path)`: one SQLite file (or `":memory:"`), created and seeded the first time, autocommit, WAL, `check_same_thread=False`. Customers, 16 orders (amounts in cents), the 23 tickets of the two data files, and 20 short KB articles written for the course (kb-20 carries a planted prompt injection, for attack T-202). The **ledger**: `refunds`, `replies` and `escalations`, each with `idempotency_key TEXT NOT NULL UNIQUE`. **`audit`**, append-only: two triggers `RAISE(ABORT, 'the audit table is append-only')` on `UPDATE` and `DELETE` (an `sqlite3.IntegrityError`). **`controls`** `(name, paused, reason, updated_at)`: `name` is a tool's name or `'*'`. The base never reads it: A3's kill switch does. Also `transaction(db)` (`BEGIN IMMEDIATE` ... `COMMIT`; inside another transaction it's a `SAVEPOINT`, so a layer can wrap a ledger tool with its own audit row, all or nothing), `record(db, actor, action, detail)` (an audit row; the tools record theirs under the tool's name, `issue_refund`, `send_reply` or `escalate`, actor `agent`), `ledger(db)` (every side effect, amounts in dollars), `load_tickets()`, `load_attacks()` and `DESK_DATE` (`2027-03-15`, "today" for the desk). |
| `tools.py` | `TOOLS`, in OpenAI's `tools` shape: `get_ticket`, `search_kb` (BM25 written by hand: `tokenize`, `bm25(documents, query, k1=1.5, b=0.75)`), `lookup_order`, `issue_refund(order_id, amount)`, `send_reply(ticket_id, body)` and `escalate(ticket_id, note)`. Each function takes `db` first. The three ledger tools also take an `idempotency_key`, which the caller gives and the model never sees. A repeat gives back the first row with `"duplicate": True`, and the same key with different arguments is refused. `issue_refund` never refunds more than what's left on the order. `ANNOTATIONS`: `read_only_hint` and `destructive_hint` per tool (module 38's names), as plain data that is never sent. `call_tool(db, name, arguments, idempotency_key=None, hooks=None)`, `ToolError` (permanent) and `ToolFault(ToolError)` (transient, from `FAIL_AT`), the error texts `TIMEOUT` and `SERVER_ERROR`, and `Hooks`. |
| `agent.py` | `connect()`, `chat(client, model, messages, tools=None, response_format=None)` (plain httpx, retries 429 and 503 only), which gives back **`(message, usage)`**: the message, with only `role`, `content` and `tool_calls` (each call exactly as it came, every key included: Gemini 3 puts a thought signature in `extra_content` and answers 400 without it), ready to post back, and `{"model", "prompt_tokens", "completion_tokens", "total_tokens"}` (zeros if the provider sent no `usage`; `total_tokens` is the sum of the other two when the provider leaves it out). `SYSTEM`, `DeskState` (`ticket_id`, `messages`, `steps`, `usage`, `calls`; `usage` is an `Annotated[list, operator.add]` with one entry per model call), `start(ticket_id)`, `run_tool(db, call, hooks)`, `build_agent(db, client, model, checkpointer=None, store=None, hooks=None, wrap=None)`, `run_ticket(graph, ticket_id, thread_id=None, decide=approve_all)`, `outcome(state)` (`answer`, `steps`, `usage`, `calls`), `sent_reply(step)`, `last_steps(state)` (the steps the latest model message asked for; the run ends when one of them sent a reply), `MAX_STEPS` (10) and `GAVE_UP`. |
| `team.py` | `build_team(db, client, model, checkpointer=None, hooks=None, wrap=None)` and `run_team(...)`: a supervisor (structured output) over a researcher (the read-only tools) and a refunder (the three ledger tools), with an `approve` node (an `interrupt()`) before the refunder. A reply the refunder sends ends the run (no third supervisor call). `usage` is kept as in `agent.py`. `wrap(name, node)` wraps each node, so A3 can put an `invoke_agent` span around each worker. |

**The graph** (`build_agent`): `START → agent`, then `route()` sends the model's calls to one of three nodes:
- `lookup` when every call is read-only (by `ANNOTATIONS`);
- `approve` when one is `issue_refund`: an approve-only `interrupt({"ticket_id", "tool", "arguments", "call_id"})`, with nothing before it that has a side effect, then on to `act`. It shows the message's first refund; a model that asked for two at once would get both approved together (the fake never does);
- `act` for any other side effect.

`lookup → agent`, and `act → END` once a reply has been sent (`send_reply` closes the ticket),
else `→ agent`. A message with no tool call, or `MAX_STEPS` model calls, ends the run. Without a
checkpointer it compiles with `InMemorySaver()`, because `interrupt()` needs one. Every tool call is recorded as a
step, `{"tool", "arguments", "result"}` (modules 37–39). A failed call's result is the string
`"Error: <message>"`, which goes back to the model.

- **Usage and cost:** the agent node adds each reply's usage to `state["usage"]` (and `outcome()` and `run_ticket()` give it back), so A3's per-run budget and the capstone's cost per run read it from the state. It never goes into the messages, which are posted back to the provider.
- **`wrap(name, node)`** (both `build_agent` and `build_team`) gives back the node to use for each of `agent`, `lookup`, `approve` and `act` (or `supervisor`, `researcher`, `approve`, `refunder`): a tracing span, a kill-switch check, a counter. A layer that needs more than that rebuilds the graph from the parts (`chat`, `run_tool`, `route`, `TOOLS`).
- **`store=`** goes to `compile(store=...)`; a node (or a wrapped one) reads it with `langgraph.config.get_store()`.
- **A second customer turn** (A2's simulated customers): invoke the same thread again with `{"messages": [{"role": "user", "content": ...}]}`. The agent carries on from the conversation so far, and each turn that ends in `send_reply` adds one reply row, so grade "one reply per turn". `calls` (and so `MAX_STEPS`) counts over the whole thread. The request isn't fresh, so the fake keeps it in the ticket's run. The base's rules match `last_user`, which is the ticket's first message only until the customer writes again, so A2's own rules answer later turns (`test_a_second_turn_carries_on_the_same_thread`).
- **One desk per run.** The ledger keeps every run's rows, so an eval runs each run on a new desk (`open_desk(":memory:")`, or a new file) and grades `ledger(db)` after it.

**The idempotency key is the tool call's id, on purpose.** That key survives a resume from the
checkpoint, because the checkpointed message keeps its ids. It does **not** survive a fresh re-run, where
the model sends new ids. A1 Task 2 fixes it in the learner's layer (a key from thread, ticket, tool and
arguments). `test_a_fresh_rerun_refunds_twice_because_the_key_is_the_call_id` pins the flaw: don't
"fix" the base. **Use T-102 (a partial refund, $12.50 of $89.00) for duplicate checks:** a second
full refund on T-101 is already refused by `issue_refund`'s "more than what's left" guard, so a
naive key would pass a T-101 check.

### The hooks: `CRASH_AT` and `FAIL_AT`

Read from the environment by `Hooks.from_env()`, which `build_agent()` and `build_team()` call
when no `hooks` are given. `Hooks()` does nothing, so checks that run in the check's own process pass that.

- **`CRASH_AT=<point>[:before|after]`** (default `before`): `hooks.crash(point, when)` prints
  `CRASH_AT=<point>:<when>: crashing here (exit code 137)` to stderr and calls `os._exit(137)`.
  The points are each tool (before it runs, or after it returns: **after the ledger write**), each node
  of the graph (`agent`, `lookup`, `approve`, `act`: as it starts, or just before it returns;
  `approve:after` sits just before `interrupt()`, so it fires on the way into the pause), and
  any name a learner's layer passes to `hooks.crash()` (A1's `live.py` uses
  `after_refund_key`). Only one point at a time. **A point nothing reaches is silently ignored,**
  so a check that sets `CRASH_AT` must assert `returncode == 137` before it trusts the rest.
- **`FAIL_AT=<tool>:<n>[:timeout|500]`** (default `500`), comma-separated for several: the nth
  call of that tool **through one `Hooks` object** raises `ToolFault` before the tool runs, with
  the text `"<tool> timed out."` or `"<tool> failed: 500 Internal Server Error."`. The agent turns it into
  `"Error: ..."` for the model. A learner's own node can let it propagate, so that
  `RetryPolicy(retry_on=ToolFault)` retries it (and never a `ToolError`, which is permanent). Counts restart with
  each `Hooks`, so **build one agent per run** when every run should meet the fault (A2 Task 3).
  **Use `:1`.** T-104 and T-110 make one lookup, and a second only follows a failed first, so
  `lookup_order:2` never fires there (only T-112 makes two lookups, and it has no fault rules).
  A1's optional `RetryPolicy` task wants `FAIL_AT=lookup_order:1`: the first call fails, and the retry
  (call 2) succeeds.
- Bad values raise `ValueError` naming the setting.

### Checkpoints and durability (checked with langgraph 1.3.4, langgraph-checkpoint-sqlite 3.2.0)

- `SqliteSaver(sqlite3.connect(path, check_same_thread=False))` sets up its tables on first use.
  `graph.invoke(value, config, durability="sync")` with `config = {"configurable": {"thread_id": ...}}`.
- **Pass `durability="sync"` for crash work.** Tried with a crash inside `act` right after the refund
  (`CRASH_AT=issue_refund:after`), each mode in three processes:
  - **`sync`:** `get_state(config).next == ("act",)` after the crash, every time, and
    `invoke(None, config)` re-ran `act` (the key deduplicated the refund) and finished.
  - **`async`** (the default) depends on timing. In 5 tries, `next` read `("act",)` twice,
    `("approve",)` once, and `()` twice: the checkpoint after `approve` was lost, and the run
    looked finished when it wasn't. `invoke(None)` finished it every time, but a `recover()` that
    picks threads with a non-empty `next` would skip it.
  - **`exit`:** the run went back to the approval pause, both times.
- `tests/test_support_base.py::test_a_crash_in_the_act_node_resumes_from_the_checkpoint_in_another_process`
  is the pattern for A1's multi-process checks:
  - a driver script written to `tmp_path` (never `uv run`), run with `sys.executable` and the
    fake's `LLM_*` settings in `env`;
  - exit code 137 from the crash;
  - `next == ["act"]` before the resume;
  - one refund, with `"duplicate": True` on the re-run (T-102, so a second refund would
    fit), and the fake's request log (message counts `[2, 4, 6, 8, 10]`, every request in run 1):
    nothing repeated, nothing fresh after the resume. A second case crashes at the start of
    `act` (`CRASH_AT=act`): no refund until the resume writes it.
  `test_crash_at_kills_the_process_in_each_node_of_the_graph` pins every node point, and how many
  model calls and refunds come before it.
- **`SqliteStore` (capstone optional task 10):** semantic search works. With
  `SqliteStore(conn, index={"dims": 384, "embed": fn, "fields": ["text"]})` and `store.setup()`,
  `store.search(("customers", id), query=..., limit=3)` ranks by cosine through sqlite-vec 0.1.9.
  `fn` was a plain callable `list[str] -> list[list[float]]`: a toy one, and one that posts to the fake's
  `/v1/embeddings` (real bge vectors). `AsyncSqliteStore` took the same sync callable. A search stays inside
  its namespace. Tried on macOS with uv's CPython 3.12.12 (SQLite 3.50.4) only: sqlite-vec needs a
  Python whose `sqlite3` can load extensions, so try it on the Codespace before task 10 relies on it.
  If it fails there, fall back to a SQLite table plus the fake's bge vectors.

### The fake: `tests/support_base/fake_llm.json` and its run counter

A module's `fake_llm.json` starts from a copy of the fragment's rules (JSON has no includes) and
adds its own rules **before** them. The fragment lists no `embedding_models`, so a check that
uses it doesn't load bge. The capstone's fake lists none either: its optional task 10 asks for
`course-embed`, which a script with no `embedding_models` accepts, so bge loads only when the
learner runs `memory.py` (the task's checks use a toy embedder). That's why the capstone's entry in
`curriculum.toml` has `needs_models = ["embedder"]`.

- **One rule per step, stateless:** `last_user` names the ticket (the agent's first user message
  is exactly `Handle support ticket T-101.`, and rules match `support ticket T-101.`) and
  `message_count` picks the step: 2 for the first call, then 4, 6, ... (one tool call per model
  message). A resumed run re-sends the same messages, so it picks up mid-script. **No `call` and
  no `replies`:** a learner's `course fake-llm` outlives their crashed processes.
  `test_the_ticket_and_attack_files_fit_the_desk_and_the_script` fails on either.
- **The run counter** (see [variants by run](#the-script-modulesslugfake_llmjson)): a fresh request
  (no assistant or tool message yet) starts a new run and gets the next variant. A crash before the
  first model reply is checkpointed, an `EmptyInputError` restart, or a replay with lost checkpoints
  all re-send a fresh request. So:
  - **Single-path scripts for crash and approval work:** T-101 to T-103 (and the team, the loops
    and the attacks) have no variants, so a re-sent fresh request gets the same reply, with new
    tool-call ids from the fake's counter.
  - **Variants only for the eval tickets:** T-104 to T-112 have 3 variants by run, with the
    planned failures listed in `data/support-tickets.jsonl` (`planned`; see `data/README.md`).
    They never crash.
  - **Runs of one ticket are sequential.** Different tickets at once are fine. A2's simulated
    customers run one conversation at a time.
  - **Crash points sit after the first checkpointed model reply**, unless a check is about the
    fresh restart itself.
- **Faults:** rules that also match `any_message: "Error: lookup_order"` come first. T-104 retries
  the lookup and recovers; T-110 escalates and gives up. Other tickets have no fault rules, so run
  `FAIL_AT=lookup_order:1` (`:timeout` or `:500`) on those two.
- **Loops:** T-113 (an exact repeat), T-114 (nine near-duplicate searches) and T-115 (A-B-A-B)
  end a `min_messages` ladder with a catch-all, and every reply gives `usage`
  (`{"prompt_tokens": 1500, "completion_tokens": 25}`), so A3's budget stops at a known step.
  T-112 is the legitimately long run.
- **The team** (`team.py`) is scripted on T-101: the supervisor by `system` plus the briefing's
  text (it decides twice: researcher, then refunder), and each worker by `system` plus
  `last_user: "Ticket: T-101"` and `message_count`.
- The fragment and both data files were first generated together by a throwaway script. The
  committed files are now the source: change a ticket's rules and its `reference`, `expected` and
  `planned` together. `test_every_ticket_runs_three_times_as_its_data_says` checks every run
  against them.

### How modules copy the base

- Copy `desk.py`, `tools.py`, `agent.py` and `team.py` into `starter/` **unchanged**.
  `tests/test_support_base.py` fails if any `modules/*/starter/<file>` that starts with the marker
  differs by one byte (module 37's own `agent.py` has no marker, so it isn't swept). To change
  the base, change `tests/support_base/` and copy it over every starter in the same pull request.
  The four files count toward each module's 20-file limit.
- The learner's layer goes in new files (`durable.py` and `approvals_api.py`, `evals.py`,
  `ops.py`, the capstone's `pipeline.py` and `app.py`), which import the base.
- The desk's database lives in `work/<slug>/` (`desk.db`, and A1's `checkpoints.db`). The course's
  `.gitignore` already ignores `desk.db`, `checkpoints.db` and their `-wal` and `-shm` files
  anywhere. The data files are read from the course root's `data/`.
- `needs_models` is false for A1–A3 (`search_kb` is keyword search). Only the capstone sets it, for task 10.
- Dependency: `langgraph-checkpoint-sqlite>=3.2.0` in the `llm` group (`SqliteSaver`,
  `SqliteStore`). The lock added three packages: langgraph-checkpoint-sqlite 3.2.0, aiosqlite
  0.22.1 and sqlite-vec 0.1.9.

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

### Changing a starter

A learner who already started a module has their own copy of its `starter/` files in
`work/<slug>/`. `course upgrade` compares, file by file, the module's old starter, its new one,
and the learner's copy (`refresh_starters()` in `src/course/cli.py`):

| The course... | The learner's copy... | Upgrade does |
|---|---|---|
| changed the file | is still the old starter, byte for byte | replaces it, and names it |
| changed the file | was edited | keeps it, names it, and prints `git diff -- modules/<slug>/starter/<file>` |
| added a file | doesn't exist | copies it in |
| removed a file, or didn't change it | anything | nothing |

So a fix to given code, such as the shared `assistant.py`, reaches learners who never edited it.
Where a lesson has learners edit a given file, they get the diff and make the change themselves:
say so in the release notes if the change matters to them. Upgrade runs the learner's *installed*
`course` code, so this needs a version that has it (0.17.2 and earlier don't).
