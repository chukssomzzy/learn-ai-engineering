# Curriculum outline

The course takes a beginner from no coding experience to building and deploying LLM
applications, in 51 modules and 3 capstones. An optional Interview prep track, after the LLM
capstone, then rehearses getting hired on the strength of it. Learners are assumed to know
basic terminal and Linux use; everything else is taught.

- **Audience:** beginners to juniors with no real experience.
- **Path:** Start here → Git essentials → Python, with deeper Git modules placed once there is
  real code to version → LLM application engineering. Each track ends in a capstone.
- **Every module** is a short lesson, a quiz on that lesson, then one hands-on project built in
  3 to 6 required tasks, plus up to 2 optional ones (a capstone may have more), easy to hard.
  Each task builds on the last; the optional ones come at the end, as extensions.
- **Grading:** tests run in seconds with `uv run course check` in a Codespace, and again on
  GitHub Actions on every push.
- **Status:** Built = released in the course. Built, unreleased = written and tested, waiting to
  be merged and released. In progress = being written. Planned = outlined here, not written
  yet. Modules marked *optional* can be skipped by anyone who already knows the topic.

```mermaid
flowchart LR
    A["Start here<br/>module 0"] --> B["Git essentials<br/>modules 1–5"] --> C(["Git capstone<br/>team workflow"])
    C --> D["Python, with Git going deeper<br/>modules 6–24 (3 optional)"] --> E(["Python capstone<br/>study tracker"])
    E --> F["LLM application engineering<br/>modules 25–50 (2 optional)"] --> G(["LLM capstone<br/>course assistant"])
```

Module numbers here start at 0 and leave out the capstones. `uv run course status` starts at 1
and numbers the capstones too, so from module 6 on its numbers are two or three higher.

## Track 0: Start here

One module gets a beginner from a GitHub account to a first green check, with nothing installed.

| # | Module | What you learn | Project and its tasks | Status |
| --- | --- | --- | --- | --- |
| 0 | Your workspace | Repos, Codespaces, the terminal, the course CLI, commit and push, GitHub Actions | **Your learner profile:** link the course to your repo → introduce yourself → *add your goals in a second commit* | Built |

## Track 1: Git essentials

Five modules cover the Git a beginner needs to submit and share work; the track ends in the Git
capstone.

| # | Module | What you learn | Project and its tasks | Status |
| --- | --- | --- | --- | --- |
| 1 | Commits and history | Status, staging, commits, diff, log, `.gitignore`, `git restore --staged`, secrets | **Your Git journal:** ignore temp files → first entry → three entries, one commit each → choose what goes in a commit → *find the commit that added an entry* | Built |
| 2 | Branches | What a branch is, `switch`, `merge`, fast-forward vs merge commit, `log --graph`, deleting branches | **Grow your site on branches:** start a branch → merge it back with a merge commit → two features in parallel → *read the branch graph* | Built |
| 3 | Pull requests on GitHub | Pushing a branch, opening a PR, updating it, reviewing, merging, cleaning up branches | **Your first PRs:** push a branch → open and merge a PR → update a PR before merging → *tidy up*. Graded from the PR merge commits in your repo's history | Built |
| 4 | Merge conflicts | Why conflicts happen, conflict markers, ours vs theirs (and how a rebase swaps them), `git diff --check`, `merge --abort` | **Settle a recipe dispute:** resolve your first conflict → keep both changes → a conflict across two files → *combine two edits into one line* | Built |
| 5 | Remotes and syncing | `clone`, `fetch` vs `pull`, remote-tracking branches, rejected pushes, `pull --rebase`, working on a teammate's branch | **Keep up with a teammate:** clone the shared repo and push → get your teammate's work → push after a rejection → *share a branch* | Built |

## Track 2: Python, with Git going deeper

Fifteen modules teach the Python and tooling an LLM engineer uses daily, and four Git modules
sit between them once there is real code to rescue, rewrite and debug. Three are optional
(Databases and SQL, Docker, Docker Compose): skip them if you already know the topic, because
later modules assume it. The track ends in the Python capstone.

| # | Module | What you learn | Project and its tasks | Status |
| --- | --- | --- | --- | --- |
| 6 | Your first Python functions | Values, strings, lists, functions, return vs print, if/elif/else, loops | **Report-card toolkit:** `greet` → `grade` → `initials` → `report_line` using the others → `count_passes` from scratch → *`best_score` without `max()`* | Built |
| 7 | Lists and loops in depth | Indexing, slicing, `range`, list methods, `sorted` vs `.sort()`, `enumerate`, `zip`, `sum`/`min`/`max`, comprehensions, mutability, `while` | **Gradebook stats:** class average → students above average → rank the class without changing your lists → number the top students → *share places when scores tie* | Built |
| 8 | Undo anything: reflog and cherry-pick | HEAD, `reset`, reflog, cherry-pick, conflicts, everyday undos, bundles | **Rescue the recipe repo:** find the lost commit → cherry-pick it back → *rescue a garnish through a real conflict* | Built |
| 9 | Dictionaries and sets | Key-value lookups, `.get()`, counting, grouping, sorting by value with `key=`, tuples, set operations | **Word-frequency counter:** count words → ignore case and punctuation → top words with ties in order → group words by first letter → *words two texts share* → *leave out stop words* | Built |
| 10 | Text processing | String methods, `split`/`join`, f-string widths and alignment, character checks, returning two values, `enumerate(start=1)` | **Contact-list cleaner:** tidy a name → split a line into fields → line contacts up in a table → clean a whole list and report skipped lines → *flag duplicate emails* → *keep only the phone digits* | Built |
| 11 | Files and paths | `pathlib`, encodings, `with open`, reading line by line, `glob`, CSV, JSON, relative vs absolute paths | **Journal analyser:** read the journal → split it into entries → summarise it as JSON → save the entries as CSV → *summarise a whole folder* | Built |
| 12 | Errors and exceptions | Tracebacks, exception types, `try`/`except`, catching only what you expect, `raise`, your own exception class, `raise ... from err`, `else`/`finally` | **Safe settings loader:** turn text into a port → explain a missing file → explain broken JSON → reject bad values → fill in defaults → *report every problem at once* | Built |
| 13 | Testing with pytest | Writing tests, `assert`, reading pytest output, edge cases, `pytest.raises`, `parametrize`, test-first fixes, using AI coding assistants well and checking their output with tests | **Bug hunt:** you write the tests for a small shop module → they must catch planted bugs → edge cases → bad discounts raise → find and fix the real bug → *a parametrised test* | Built |
| 14 | Rewriting history: rebase | `rebase`, interactive rebase (fixup, reword, reorder, drop), conflicts mid-rebase, the golden rule, recovering with `ORIG_HEAD` and the reflog | **Tidy a messy branch:** put your branch on top of main → squash fix-ups → reword messages → rebase through a conflict → *move a stray commit to its own branch* | Built |
| 15 | Modules, packages and uv | Modules and imports, `if __name__ == "__main__"`, packages, relative imports, `python -m`, `pyproject.toml` and entry points, what uv does | **Package your toolkit:** split out a module → make a package → print the report with `python -m` → handle a missing file → describe it in `pyproject.toml` → *test your package* | Built |
| 16 | Classes and dataclasses | Classes, `self`, methods, `@dataclass`, `field(default_factory=...)`, custom exceptions from methods, dates and `timedelta` | **Library system:** describe a book → members and a library → find a book or member → lend and return → overdue fines → *save and load as JSON* | Built |
| 17 | Databases and SQL *(optional: skip if you know SQL)* | Tables, `SELECT`/`WHERE`, foreign keys, `JOIN` and `LEFT JOIN`, `GROUP BY`, indexes, transactions, SQLite from Python, `?` parameters against SQL injection | **Library database:** create the tables → add and find books → lend and return → overdue loans with a JOIN → loans per member with GROUP BY and an index → *lend several books all-or-nothing* | Built |
| 18 | Finding bugs with git bisect | Binary search through history, `bisect start/good/bad/reset/skip/log`, `bisect run` and exit codes | **Find the breaking commit:** bisect by hand → automate with `git bisect run` → fix the bug on a branch → *skip a commit you can't test* | Built |
| 19 | HTTP and JSON APIs | Requests and responses, status codes, `httpx`, query parameters, mocking | **Weather client:** fetch one city from a local fake API → unknown cities and server errors → timeouts and connection errors → many cities with one client → *cache responses* | Built |
| 20 | Type hints and Pydantic | Type hints, Pydantic models, validating untrusted data | **Validate a messy order export:** a model for one order → reject bad orders with readable reasons → check the whole file with line numbers → save the clean orders → *custom validators* | Built |
| 21 | Async Python | `async`/`await`, `asyncio.gather`, concurrency limits | **Fast fetcher:** one async request → many at once with `gather` → one shared client → a concurrency limit → keep going when some fail → *retry with backoff* | Built |
| 22 | Tags, releases and CI | Semantic versions, tags, GitHub Actions for your own code | **Ship your package:** a CI workflow that runs your tests → bump the version and write a changelog → an annotated, prefixed tag (`reportcard-v0.2.0`) → *a release built from the tag* | Built |
| 23 | Containers with Docker *(optional: skip if you know Docker)* | Images vs containers, `docker run`, ports, volumes, writing a `Dockerfile`, small images, `.dockerignore` | **Containerise your package:** run a ready-made image → a `Dockerfile` for the `report` command → install it with uv (layer cache) → pass config and mount data → *a smaller multi-stage image* | Built |
| 24 | Multi-service apps with Docker Compose *(optional: skip if you know Compose)* | `compose.yaml`, services, networks, environment variables and secrets, health checks, volumes for data | **Library app with Postgres:** run Postgres with Compose → add the app service → health checks and start order → *a persistent named volume* → *a seed script* | Built |

## Track 3: LLM application engineering

Twenty-six modules (two optional) build one assistant step by step, from a single model call to
a deployed, evaluated, traced service. The bar is a professional AI engineer's work: every
project is built and measured, and fine-tuning really trains a model. The track was revised on
2026-12-10 against 2026 job postings, the roadmap.sh AI Engineer roadmap and Chip Huyen's *AI
Engineering* (the review is in `docs/llm-track-review.md`).

- **Grading stays free and offline:** checks use a fake model client and recorded responses.
- **Every module runs on a real model too:** its last required task runs your own code against a
  real model with your own free key (Gemini's free tier or OpenRouter's free models; a local
  Ollama if you can't get one), through `uv run course live <module>`. The run's record is
  committed and checked. (GitHub Models, the old plan, was retired in July 2026.)
- **Every project measures something:** from module 27 on, each one ends with numbers on a small
  eval set.
- **Fine-tuning is graded on what it produces:** the dataset, the training config, the loss log
  and the saved adapter, re-checked on a held-out eval. CPU training (modules 41 and 43, on the
  Codespace) is graded from those committed artifacts, never by retraining. Module 43 also
  requires a QLoRA run on a free GPU notebook (Colab, or Kaggle), graded from the committed
  notebook and its results record: its last required task, in place of a `course live` run.
  Module 50's last required task is likewise its real deployment, graded from the record its
  smoke test commits.

| # | Module | What you learn | Project and its tasks | Status |
| --- | --- | --- | --- | --- |
| 25 | How LLMs work, for builders | Tokens, context windows, knowledge cut-off dates, sampling (temperature, top-p), reasoning models (hidden thinking tokens billed as output, effort or thinking budget instead of temperature), cost per call read from the response's `usage` | **Cost estimator:** count tokens → cost of one call → cost of a conversation → see how temperature and top-p change the output → read the cost from a reasoning model's `usage` (reasoning tokens included) and compare it with the tokenizer estimate → *trim history to fit a context limit* | Built |
| 26 | Your first model call | HTTP chat APIs called directly with `httpx`, system prompts, parameters, keeping keys out of code (a `.env` file, ignored by Git with `.gitignore`, because Docker Compose is optional), OpenAI-compatible APIs vs providers' own APIs, what an SDK does for you | **Explain-my-error helper:** send one message with `httpx`, with the key read from `.env` → add a system prompt → a multi-turn chat → one client for any OpenAI-compatible provider (Gemini, OpenRouter, local Ollama) → an adapter for a differently shaped API (Anthropic's or Gemini's own) → *stream the reply (server-sent events)* | Built |
| 27 | Prompt engineering | Clear instructions, few-shot examples, delimiters, prompt templates, defensive prompting, measuring a prompt | **Ticket classifier:** a zero-shot prompt → few-shot examples → a template with variables → score it on a 20-example eval set → *compare two prompt versions on it* | Built |
| 28 | Structured output | JSON schemas, Pydantic parsing, schema-enforced output (`response_format`, strict-compatible schemas), replies cut off by the token limit (`finish_reason: "length"`), refusals, retrying invalid output as the fallback | **Email field extractor:** extract one field → a full Pydantic model → send the Pydantic schema as `response_format` → detect a cut-off reply and a refusal → retry on invalid JSON as the fallback → *handle missing fields* → *the same schema through the module 26 adapter* | Built |
| 29 | Tool calling | Defining tools, running them, the tool loop, several tool calls in one turn (one tool message per id, in order), tool failures and bad arguments sent back as error results | **Study-planner assistant:** one tool → the model picks between two → a multi-step tool loop → several tool calls in one turn, answered in order → tool failures go back as error results, and the loop stops after N in a row (graded offline with recorded replies) → *refuse unsafe tool calls* | Built |
| 30 | Context engineering and memory | Context budgets, summarising and compacting history, long-term memory, prompt caching | **Long-chat assistant:** keep a conversation inside a token budget → summarise old turns → remember facts across sessions → use prompt caching → *measure what it saves* | Built |
| 31 | Embeddings and search | Vectors, cosine similarity, chunking, semantic search, local embedding models (sentence-transformers with `BAAI/bge-small-en-v1.5`, on CPU-only PyTorch) | **Search the course lessons:** embed a sentence → rank chunks by similarity → chunk whole lessons → *recommend related lessons* | Built |
| 32 | Vector databases | What a vector store adds, indexing, metadata filters; Postgres with pgvector through Docker Compose (Qdrant as an option) | **Move search into pgvector:** start it with Compose → index the lesson chunks → query with a metadata filter → *update an edited lesson in place* | Built |
| 33 | Retrieval-augmented generation (RAG) | Retrieve, augment, generate; citing sources; RAG vs a long context | **Course Q&A bot:** retrieve top chunks → answer from them → cite sources → *say "I don't know" when retrieval is weak* | Built |
| 34 | Evals 1: test sets and metrics | Building test sets from real questions, a dev set and a held-out set, retrieval metrics (recall@k), answer metrics, the noise of a small set (standard error, counting flipped answers), synthetic test cases | **Grade your Q&A bot:** a test set → split it into dev and held-out → retrieval metrics → measure the noise of a small set → answer metrics → *generate extra test cases with a model, and check them* | Built |
| 35 | Retrieval tuning | Measuring retrieval on a dev set, telling a real gain from noise, chunk size and overlap, structure-aware chunking (headings, sentences), parent/child chunks, contextual chunk headers, query rewriting, hybrid search (keywords plus vectors), reranking, choosing an embedding model | **Make the Q&A bot find the right chunks:** a baseline recall@k → compare chunk sizes and overlaps → split by heading and by sentence → parent/child chunks → add context to each chunk → rewrite the query → hybrid search and rerank → *try a second embedding model*. Every step is measured on the dev set and recorded as beating the noise or not ("no real change" is a valid result); held-out recall@k is reported once, at the end | Built |
| 36 | Evals 2: judges and regression gates | LLM-as-judge, checking a judge against human labels, A/B tests of prompts, evals in CI, learning from bad answers | **Guard your Q&A bot:** a judge prompt → check it against 30 human labels → A/B test two prompts → fail CI on a regression → *turn logged bad answers into new test cases* | Built |
| 37 | Agents from scratch | Plan-act loops (ReAct), state, stopping conditions, step budgets, evaluating agents (outcome checks, right-tool checks, several runs per task) | **Research agent:** a plan step → act with tools → keep state → stop when done → an agent eval set of 10–15 tasks with outcome and right-tool checks, each run several times, reporting success rate and steps → *a step budget and a final report* → *pass^k* | Built |
| 38 | MCP: servers and clients | The Model Context Protocol: tools, resources and prompts; writing a server; calling one as a client; permissions | **Share your tools:** expose the course search as an MCP server → call it from your agent → add a resource and a prompt → *ask before a risky tool runs* | Built |
| 39 | Agent frameworks and multi-agent | What a framework (LangGraph) adds, graphs and state, supervisors and workers, a human in the loop | **Rebuild the research agent:** in LangGraph → a supervisor with two worker agents → a human approval step → *compare it with your hand-built agent on the agent eval set from module 37* | Built |
| 40 | Open models: Hugging Face and Ollama | Open vs closed models, the Hugging Face Hub, running models locally with Ollama (in a Docker container), quantisation (GGUF), a starter `.gitignore` for model files (weights go to the Hub, Git LFS or an artifact store; commit the script and config) | **Go local:** pick a model from the Hub → run Ollama in a Docker container and pull SmolLM2 360M in three quantisations (`q4_K_M`, `q8_0`, `fp16`) → compare the quantisations' sizes (Ollama's `/api/tags` and `/api/show`) and answers → switch your assistant to it and run it on your local Ollama (`course live`, the last required task) → *compare quality and speed with a hosted model on your eval set* | Built |
| 41 | Training basics | Tensors, a training loop in PyTorch, loss, train and validation splits, loss curves, overfitting, checkpoints, a starter `.gitignore` for model output (checkpoints, `*.safetensors`; weights go to the Hub, Git LFS or an artifact store; commit the script and config) | **Train a tiny model:** tensors → a training loop (bag of words → lesson, on `data/finetune-questions.jsonl`) → a validation split and loss curves → spot and fix overfitting → a real model labels new questions, and you train on them (`course live`, the last required task) → *save and reload a checkpoint* | Built |
| 42 | Fine-tuning vs RAG, and the data | When fine-tuning helps and when RAG is better, dataset engineering: cleaning, deduplicating, splitting, synthetic examples, training formats (prompt/completion, chat messages) | **Build a training set:** decide RAG or fine-tune for three cases → clean and deduplicate examples → split them → generate and filter extra examples → save the data in one training format (prompt/completion or chat messages), checked by the grader → *write a data card* | Built |
| 43 | Fine-tune an open model | Full fine-tuning of a small classifier, LoRA with Hugging Face PEFT, loss on the completion only, the same format in training and eval, evaluating base vs tuned, adapters, GPU notebooks (Colab, Kaggle), QLoRA, DPO, a starter `.gitignore` for model output (`*.safetensors`, `*.gguf`, checkpoints; weights go to the Hub, Git LFS or an artifact store; commit the script and config) | **Fine-tune for real:** fine-tune a small classifier on the CPU → your own LoRA loop on SmolLM2-135M (CPU), with loss on the completion only → evaluate base vs tuned on held-out data, in exactly the training format → save and merge the adapter → QLoRA on a 1–3B model with TRL's `SFTTrainer` on a free GPU (Colab, or Kaggle if Colab has none), graded from the committed notebook and its results record: the last required task, and an exception to the live rule (no `course live` run; module 50's deployment is the other) → *DPO on preference pairs* | Built |
| 44 | Multimodal AI *(optional)* | Image understanding, speech-to-text with a local Whisper model, text-to-speech | **Give the assistant eyes and ears:** describe an image → transcribe a voice question → answer it → *speak the answer back* | Built |
| 45 | Observability and tracing | Logging with levels, then traces and spans on top, OpenTelemetry, Phoenix (run locally), cost and tokens per step, finding slow steps | **Trace the assistant:** log with levels → trace every request → view traces in Phoenix → cost and tokens per step → find the slow step → *turn a bad trace into an eval case* | Built |
| 46 | Reliability, latency and cost | Retries, timeouts, exact and semantic caching (embedding similarity, a threshold, wrong hits), rate limits, fallback models, streaming, latency and cost budgets | **Harden the assistant:** retries with backoff → exact response caching → semantic caching: reuse the answer to a question that means the same, tune the threshold on a labelled set and count wrong hits → fall back to a second model → stream for perceived speed → *a latency and cost budget test* | Built |
| 47 | Safety, security and guardrails | Prompt injection (direct, and indirect through retrieved text and tool results), why no filter fully prevents it (Prompt Injection, LLM01 in OWASP's 2026 Top 10 for LLM Applications), least privilege and no path for sending data out (Excessive Agency, LLM03 in the same 2026 edition; the "lethal trifecta"), data leaks, secrets, input and output guardrails, moderation, bias and fairness | **Defend the Q&A bot:** measure the attack success rate of planted injections (in chunks and in the message) → add defences and measure it again → an injection arrives in a tool result: remove or scope the tool that can send data out → redact personal data → input and output guardrails → moderate → *a red-team and bias test set* | Built |
| 48 | Serving with FastAPI | Endpoints, request models, streaming (SSE), async generators and `async for` (building on generators from python-files), configuration, request logs to stdout, API-key auth, stopping generation when the client disconnects (Unbounded Consumption, LLM06 in OWASP's 2026 Top 10 for LLM Applications) | **Assistant API:** a health endpoint → an ask endpoint → stream answers → require an API key → *a per-key rate limit and token quota that return 429 with `Retry-After`* | Built |
| 49 | Serving open models fast *(optional)* | Inference servers, llama.cpp's server, OpenAI-compatible endpoints, tokens per second, batching, vLLM | **Serve a model:** serve a quantised model with llama.cpp on the CPU → call it as an OpenAI-compatible endpoint → measure tokens per second and batching → *vLLM on a free GPU notebook* | Built |
| 50 | Deployment | Deploying containers, the full stack with Compose, environment config, secrets, CI/CD, a free host (Render) with managed Postgres (Neon), hosted embeddings, cold starts, smoke tests | **Ship it:** a production image for the API (no PyTorch: embeddings come from the provider) → the full stack (API, Postgres with pgvector) in Compose → deploy to Render's free tier, with Postgres on Neon's free plan and Gemini embeddings → a deploy workflow → the real deployment and its smoke test (`/health`, a request without a key refused, an answer with citations), whose committed record is graded (`expect_deploy_run`): the last required task, in place of a `course live` run → *run your evals after a deploy* | Built |

## Capstones

Each track ends in a larger project that combines its modules, graded by a bigger test suite and
built in tasks like any module.

| Capstone | After module | Project | Status |
| --- | --- | --- | --- |
| Git: team workflow | 5 | Scripted teammates push to a shared remote. You branch, merge through merge commits, resolve conflicts and sync to ship three features without losing anyone's work, then *tag a release*. | Built |
| Python: study tracker | 24 | **Study tracker:** a packaged `study` command, built in 9 tasks: set up the package → a validated `Session` model → save and log sessions to SQLite → totals, the week and the streak → the `report` and `streak` commands → your own tests, which must catch planted bugs → CI on every push → release 1.0.0 with a changelog, a lock file and an annotated `studytrack-v1.0.0` tag → *optionally, run it in a container with its data in a volume* | Built |
| LLM: course assistant | 50 | **Course assistant:** one pipeline that combines the track, built in 11 tasks: assemble the assistant → structured answers with scoped citations → train a MiniLM router on the CPU (trained in the capstone, not reused from the fine-tuning module) → route every question, as a boost → escalate hard questions to a bounded tool loop → its search as an MCP server → a trace per answer → defend it against prompt injection → an eval suite and regression gate → the gate in CI → serve it with FastAPI and run it on a real model → *optionally, package it locally with Docker Compose (no cloud deploy), and measure whether the router beats the noise* | Built |

## Track 4: Interview prep *(optional)*

An optional track for a learner who's finished the LLM capstone and now has to get hired. Five
modules and a capstone rehearse the rounds an AI-engineer interview loop actually runs (a
screen, a knowledge round, coding, debugging, system design, then a full mock interview), built
from reading real 2026 job postings and hiring pages, not a generic interview-prep book. Every
module is optional: skipping the whole track costs nothing. `uv run course status`'s "Next"
doesn't point into an optional track today -- start it yourself, with
`uv run course start interview-loop`, whenever you're ready -- but that's a platform behaviour,
not a rule about this track, and a pending change (#181) may alter it.

| Module | What you learn | Project and its tasks | Status |
| --- | --- | --- | --- |
| How AI-engineer interviews work, and your portfolio | The rounds a loop runs, AI-allowed vs AI-banned rounds, reading a posting against your own work, the portfolio README, STAR stories and a project deep dive, the 60-second introduction, what this track can't do for you | **Your interview kit:** map a posting to your own evidence → a portfolio README, one section per capstone → two STAR stories and a deep dive → your 60-second introduction → run a recruiter screen on a real model → *questions you ask them* → *a second posting, and its gaps* | Built, unreleased |
| The knowledge round | Planned | Planned | Planned |
| The coding round | Planned | Planned | Planned |
| The debugging round | Planned | Planned | Planned |
| The system design round | Planned | Planned | Planned |
| Capstone: mock interview loop | Planned | Planned | Planned |

## Build order and totals

All 51 modules and the three capstones are built and released (the optional Interview prep
track's first module, interview-loop, is also Built, unreleased: written and tested, waiting
to be merged): 0–24 and the Git and Python
capstones by v0.11.3, the first five LLM modules (25–29) in v0.12.0, modules 30–34 (context
engineering, embeddings, vector databases, RAG, evals 1) in v0.13.0, module 35 (retrieval
tuning) in v0.14.0, modules 36–39 (evals 2, agents, MCP, agent frameworks) in v0.15.0, modules
40–41 (open models, training basics) in v0.16.0, modules 42–44 (fine-tuning data, fine-tuning,
multimodal) in v0.17.0, modules 45–50 (observability, reliability, safety, serving with
FastAPI, serving open models, deployment) in v0.18.0, and the LLM capstone in v0.19.0 and
v0.20.0. Modules 25–39 were each also run on a real model (Gemini's free tier) before
release; module 50's real deploy to Render is left for a later pass. Modules are built in course
order, each one finished, evaluated by the blind-learner workflow
(`.claude/workflows/evaluate-module.js`) and released before the next. Modules 35–39 share one
set of infrastructure (reranker, second embedding model, embedding cache, per-run fake-model
variants, background fake model for CI, the agent eval set, MCP and LangGraph), built first so
that they can then be written in parallel.

1. **LLM track (done):** modules 40 to 50, then the LLM capstone. Modules 40–44 share one set of infrastructure (SmolLM2, Whisper and a local voice as pinned models, peft and the `multimodal` group, the fine-tuning dataset, the fake's Ollama endpoints and image and audio parts, the GPU-run check), built first; see AUTHORING's "Training and open-model modules (40–44)". The training sizes come from the CPU-training spike, whose results are in the fine-tuning decision under Open questions. Modules 45–50 share one set of infrastructure (the shared course assistant, scriptable embeddings and a llama.cpp mode in the fake, FastAPI and OpenTelemetry, the deployment check), built first; see AUTHORING's "Production modules (45–50)".

### Open questions

- [x] HTTP modules (19, 26 onwards): **decided:** tests start a tiny local HTTP server (standard library) serving fixed JSON; learners use real `httpx` against localhost, and grading stays offline.
- [x] Live models (25 onwards): **decided:** GitHub Models was retired in July 2026. Graded checks use a fake client. **Changed 2026-12-11:** every module also has a required live run, through one OpenAI-compatible client with the learner's own free key (Gemini free tier or OpenRouter free models; a local Ollama as the fallback), recorded by `course live` and checked from the committed record.
- [x] Caching (2026-12-12): **decided:** module 25 explains the KV cache (why a repeated prefix is cheaper and the first token is slow), module 30 uses provider prompt caching, and module 46 adds semantic caching after exact caching, building on embeddings from module 31.
- [x] Model client (26 onwards): **decided:** learners call the HTTP APIs directly with `httpx` (taught in module 19), not through a provider SDK, so they see the requests, streaming, errors and retries an SDK hides. Module 26 also adapts a second, differently shaped API and shows what an SDK does for you. No `openai` dependency.
- [x] Retrieval tuning (35): **decided:** a module of its own, after Evals 1, so every chunking and retrieval change is measured with recall@k.
- [x] Module 19 onwards: **decided:** per-track uv dependency groups (e.g. `python-extras`, `llm`). **Changed when building 19:** uv installs every group by default (`default-groups = "all"`), because a plain `uv sync` removes groups it wasn't asked for and would silently take packages away from a learner. The groups still record which track needs what.
- [x] Docker modules (23, 24, 32, 40, 49, 50): **decided:** enable Docker-in-Docker in the devcontainer when module 23 is built, not before (done). A module can set `check_timeout` in `curriculum.toml` when its checks build images. Still open: keeping image builds fast enough for quick feedback.
- [x] Optional modules (17, 23, 24, 44, 49): **decided:** they don't count toward the "N of M modules complete" total, so skipping costs nothing; completing one earns a ⭐.
- [x] Vector databases (32): **decided:** Postgres with pgvector, reusing Compose from module 24; Qdrant is mentioned as an option.
- [x] Embeddings and grading (31–35, decided 2026-12-12): **sentence-transformers** with `BAAI/bge-small-en-v1.5` (384 dimensions, about 130 MB). PyTorch comes from the CPU-only index (about 200 MB, not the 2.5 GB GPU build); the rerankers in 35 and fine-tuning in 41–43 reuse it. Checks run the **real model**, cached between CI runs, so similarity scores in lessons and checks are the real ones. Hosted embeddings (Gemini's free endpoint) appear only as a live comparison. **Changed 2026-12-20:** batch 5's shared assistant (modules 45–50) always embeds over HTTP (`POST {LLM_BASE_URL}/embeddings` with `LLM_EMBED_MODEL`): the fake serves bge's real vectors in checks, the learner's provider (Gemini, or Ollama) in live runs and production, so module 50's image runs without PyTorch.
- [x] Docker for the LLM track (decided 2026-12-12): module 32 runs pgvector through Compose, so it requires the Docker modules (23, 24). They stay optional in the Python track; learners who already know Docker can still skip the lessons, but the LLM track needs Docker working.
- [x] Frameworks (39): **decided:** the framework module is about agents (LangGraph), not RAG chains, because that's what 2026 job postings ask for.
- [x] Fine-tuning (41–43): **decided:** real training on the Codespace CPU (a small classifier, and LoRA on SmolLM2-135M), graded from the dataset, config, loss log and adapter. **Changed 2026-12-19:** QLoRA on a 1–3B model on a free GPU notebook (Colab, or Kaggle when Colab gives no GPU) is required, because professionals fine-tune on GPUs. It's graded like a live run, from what the learner commits: the notebook and a results record (the GPU's name, the loss log, base vs tuned scores on held-out data in the training format). DPO stays optional. **Spike, 2026-12-19** (branch `spike/cpu-training`, float32, free 2-core Codespace with 8 GB): LoRA on SmolLM2-135M trains at about 180–220 tokens a second whatever the batch, so batch 4 × 128 tokens for 150–200 steps takes 7–9 minutes in under 3 GB. About 1,000 tokens a step is the ceiling (8 × 256 was killed for memory). A full fine-tune of the classifier (MiniLM or bge-small) takes 1–2 minutes for 3 epochs, and needs a harder task than Git vs Python, which reached 100%. The 4-core machine is only 1.15× faster. Load the model in float32: transformers 5 loads SmolLM2 in bfloat16, which trained 3.7–35× slower on these CPUs. **Quality spike, 2026-12-19** (`quality.py`, 544 Gemini-written questions labelled with one of the eight corpus lessons, 109 held out): the MiniLM classifier reached **74 %** on the 8-lesson task (8 epochs, about 30 s; 57 % after 3); LoRA on SmolLM2-135M needs **about 300 steps** to beat a 3-shot base (**48 % vs 25 %** right lesson); **QLoRA on a free T4** (SmolLM2-1.7B, 4-bit, 110 steps) went from **11 % (3-shot base) to 62 %** right lesson in **2.2 minutes** of training, peak GPU memory 2 GB. The cleaned questions are `data/finetune-questions.jsonl` (435 rows, the same split).
- [x] Modules 40–44 (owner decisions, 2026-12-19): module 40 runs **SmolLM2** (the family 43 fine-tunes), 360M in three quantisations, in Ollama in a Docker container. Module 41's last required task is a real model labelling data, through `course live`. Module 43's learners write their own LoRA loop on the CPU, then use TRL's `SFTTrainer` on the GPU, and its last required task is the GPU run, graded from the committed notebook and its results record (`course.testing.expect_gpu_run`), not `course live`: an exception to the live rule (module 50's graded deployment, decided 2026-12-20, is the other). Module 44 is built now, with faster-whisper (Whisper tiny) and sherpa-onnx's Kitten voice in an on-demand `multimodal` group.
- [x] Deployment (50): **decided:** Render's free tier (no card; it sleeps when idle). Hugging Face Spaces now charges for app Spaces. **Changed 2026-12-20:** Postgres with pgvector runs on **Neon's free plan** (permanent, no card, scales to zero), because Render's free Postgres is deleted after 30 days; locally the same stack runs in Compose (the API plus `pgvector/pgvector`), with only `DATABASE_URL` different. The deployed service uses a hosted key (Gemini's free tier) kept as a Render secret.
- [x] Reranker (35, decided 2026-12-17): **`cross-encoder/ms-marco-MiniLM-L-6-v2`**, a sentence-transformers cross-encoder on the CPU, pinned to one revision (the Hub now names the repo `cross-encoder/ms-marco-MiniLM-L6-v2` and redirects the old name; the course pins the new one).
- [x] Hybrid search (35, decided 2026-12-17): **BM25 written by hand in Python**, no new dependency, so learners see how keyword scoring works.
- [x] Evals in CI (36, decided 2026-12-17): the learner's regression gate runs in their own GitHub workflow **on the fake model**, started with `course fake-llm --background`, so no secrets go to GitHub.
- [x] Modules 45–50 (owner decisions, 2026-12-20): **one shared course assistant** (RAG over the eight lessons, with citations): modules 45, 46, 47, 48 and 50 ship an identical copy in their starters and each adds its own layer (tracing, reliability, guardrails, an API, deployment), never building on another module's layer, so learners never depend on their own earlier code and the modules can be written in parallel. **One embedding path**: over HTTP everywhere (see the embeddings entry). **Module 50's real run is the deployment**: its last required task deploys to Render and runs the learner's smoke test against their own `onrender.com` URL, graded from the committed record (`course.testing.expect_deploy_run`), since `course live` can't record a model called from Render, and Ollama can't be the model there. **Module 49 is optional**; its optional GPU part uses vLLM if a Colab T4 test passes. OWASP risks are cited by name and edition (the 2026 Top 10 for LLM Applications).
- [x] LangGraph (39, decided 2026-12-17): the graph's nodes call **the learner's own `httpx` client**, not `langchain-openai` or `openai`, so the requests stay the ones they wrote.

## Sources

- [roadmap.sh: AI Engineer roadmap](https://roadmap.sh/ai-engineer), checked against Track 3 on 2026-12-06.
- Track 3 revised on 2026-12-10 after a review against 27 AI-engineer job postings from 2026, the current roadmap.sh roadmap, Chip Huyen's *AI Engineering* ([table of contents](https://github.com/chiphuyen/aie-book/blob/main/ToC.md)), [Maxime Labonne's LLM course](https://github.com/mlabonne/llm-course) and published CPU fine-tuning runs. The full review, with its sources, is in [`llm-track-review.md`](llm-track-review.md).
