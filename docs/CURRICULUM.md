# Curriculum outline

The course takes a beginner from no coding experience to building and deploying LLM
applications, in 43 modules and 3 capstones. Learners are assumed to know basic terminal and
Linux use; everything else is taught.

- **Audience:** beginners to juniors with no real experience.
- **Path:** Start here → Git essentials → Python, with deeper Git modules placed once there is
  real code to version → LLM application engineering. Each track ends in a capstone.
- **Every module** is a short lesson, a quiz on that lesson, then one hands-on project built in
  3 to 6 numbered tasks (capstones have more), easy to hard. Each task builds on the last; the
  final one or two are optional extensions.
- **Grading:** tests run in seconds with `uv run course check` in a Codespace, and again on
  GitHub Actions on every push.
- **Status:** Built = released in the course. Built, unreleased = written and tested, waiting to
  be merged and released. In progress = being written. Planned = outlined here, not written
  yet. Modules marked *optional* can be skipped by anyone who already knows the topic.

```mermaid
flowchart LR
    A["Start here<br/>module 0"] --> B["Git essentials<br/>modules 1–5"] --> C(["Git capstone<br/>team workflow"])
    C --> D["Python, with Git going deeper<br/>modules 6–24 (3 optional)"] --> E(["Python capstone<br/>study tracker"])
    E --> F["LLM application engineering<br/>modules 25–42"] --> G(["LLM capstone<br/>course assistant"])
```

Module numbers here count every planned module. `uv run course status` numbers only the
modules built so far, so its numbers are smaller.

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

Eighteen modules build one assistant step by step, from a single model call to a deployed,
evaluated service. They cover every section of the roadmap.sh AI Engineer roadmap, plus evals,
observability and deployment, which that roadmap leaves out. Graded tests use a fake model
client, so they are free and repeatable; an optional live job calls real models through GitHub
Models with the built-in `GITHUB_TOKEN`.

| # | Module | What you learn | Project and its tasks | Status |
| --- | --- | --- | --- | --- |
| 25 | How LLMs work, for builders | Tokens, context windows, knowledge cut-off dates, temperature, cost per call | **Cost estimator:** count tokens → cost of one call → cost of a conversation → *trim history to fit a context limit* | Planned |
| 26 | Your first model call | Chat APIs, system prompts, parameters, keeping keys out of code, the provider landscape (OpenAI, Claude, Gemini, Mistral) | **Explain-my-error helper:** send one message → add a system prompt → a multi-turn chat → a thin layer to switch providers → *stream the reply* | Planned |
| 27 | Prompt engineering | Clear instructions, few-shot examples, delimiters, prompt templates | **Ticket classifier:** a zero-shot prompt → few-shot examples → a template with variables → *compare two prompt versions* | Planned |
| 28 | Structured output | JSON schemas, Pydantic parsing, retrying invalid output | **Email field extractor:** extract one field → a full Pydantic model → retry on invalid JSON → *handle missing fields* | Planned |
| 29 | Tool calling | Defining tools, running them, the tool loop | **Study-planner assistant:** one tool → the model picks between two → a multi-step tool loop → *refuse unsafe tool calls* | Planned |
| 30 | Embeddings and search | Vectors, cosine similarity, chunking, semantic search, classification and recommendations | **Search the course lessons:** embed a sentence → rank chunks by similarity → chunk whole lessons → *recommend related lessons* | Planned |
| 31 | Vector databases | What a vector store adds, indexing, metadata filters; Qdrant or Postgres with pgvector run through Docker Compose | **Move search into a vector store:** start the store with Compose → index the lesson chunks → query with a metadata filter → *update an edited lesson in place* | Planned |
| 32 | Retrieval-augmented generation (RAG) | Retrieve, augment, generate; citing sources; RAG vs a long context | **Course Q&A bot:** retrieve top chunks → answer from them → cite sources → *say "I don't know" when retrieval is weak* | Planned |
| 33 | RAG with a framework | LangChain or LlamaIndex, what a framework hides, when to use one | **Rebuild the Q&A bot with a framework:** load documents → a retriever → a chain that answers → *compare it with your hand-built version on the same questions* | Planned |
| 34 | Evals | Test sets, metrics, LLM-as-judge, catching regressions | **Grade your Q&A bot:** a test set → exact-match and retrieval metrics → a judge prompt → *fail CI on a regression* | Planned |
| 35 | Agents | Plan-act loops (ReAct), state, stopping conditions, guardrails, connecting tools over MCP (Model Context Protocol) | **Research agent:** a plan step → act with tools → stop when done → expose a tool as an MCP server → *a step budget and a final report* | Planned |
| 36 | Open models: Hugging Face and Ollama | Open vs closed models, finding models on the Hugging Face Hub, running models locally with Ollama (in a container) | **Go local:** pick a model from the Hub → run a small model with Ollama → switch your assistant to it → *compare quality and speed with a hosted model on your eval set* | Planned |
| 37 | Fine-tuning vs RAG | When fine-tuning helps and when RAG is better, preparing training data, fine-tuning through an API | **Prepare a fine-tune:** decide RAG or fine-tune for three scenarios → build a clean training file → validate it → *run a small fine-tune and evaluate it* | Planned |
| 38 | Multimodal AI | Image understanding, image generation, speech-to-text, text-to-speech | **Give the assistant eyes and ears:** describe an image → transcribe a voice question → answer it → *speak the answer back* | Planned |
| 39 | Reliability, cost and observability | Retries, timeouts, caching, rate limits, logging and tracing | **Harden the assistant:** retries with backoff → response caching → structured logs → *a cost report per request* | Planned |
| 40 | Safety, security and ethics | Prompt injection, data leaks, secrets, validating outputs, moderation APIs, per-user tracking, bias and fairness | **Defend the Q&A bot:** block planted injections → redact personal data → moderate inputs and outputs → *a red-team and bias test set* | Planned |
| 41 | Serving with FastAPI | Endpoints, request models, streaming, configuration | **Assistant API:** a health endpoint → an ask endpoint → stream answers → *API-key auth* | Planned |
| 42 | Deployment | Deploying containers, the full stack with Compose, environment config, CI/CD, smoke tests | **Ship it:** a production image for the API → the full stack (API, Postgres, vector store) in Compose → a deploy workflow → *a post-deploy smoke test* | Planned |

## Capstones

Each track ends in a larger project that combines its modules, graded by a bigger test suite and
built in tasks like any module.

| Capstone | After module | Project | Status |
| --- | --- | --- | --- |
| Git: team workflow | 5 | Scripted teammates push to a shared remote. You branch, merge through merge commits, resolve conflicts and sync to ship three features without losing anyone's work, then *tag a release*. | Built |
| Python: study tracker | 24 | **Study tracker:** a packaged `study` command, built in 9 tasks: set up the package → a validated `Session` model → save and log sessions to SQLite → totals, the week and the streak → the `report` and `streak` commands → your own tests, which must catch planted bugs → CI on every push → release 1.0.0 with a changelog, a lock file and an annotated `studytrack-v1.0.0` tag → *optionally, run it in a container with its data in a volume* | Built, unreleased |
| LLM: course assistant | 42 | A deployed assistant that answers questions about this course with RAG and citations, uses tools, returns structured output, passes its eval suite and is defended against prompt injection. | Planned |

## Build order and totals

Modules 0–24 (25 of 43), the Git capstone and the Python capstone are built: 0–24 and the Git
capstone are released (v0.7.0); the Python capstone is built and waiting to be released. Modules are built in course order, each one finished, evaluated by the blind-learner
workflow (`.claude/workflows/evaluate-module.js`) and released before the next.

1. **LLM track:** modules 25 to 42, then the LLM capstone.

### Open questions

- [x] HTTP modules (19, 26 onwards): **decided:** tests start a tiny local HTTP server (standard library) serving fixed JSON; learners use real `httpx` against localhost, and grading stays offline.
- [ ] GitHub Models free tier: are its rate limits enough for the optional live-eval job across many learners?
- [x] Module 19 onwards: **decided:** per-track uv dependency groups (e.g. `python-extras`, `llm`). **Changed when building 19:** uv installs every group by default (`default-groups = "all"`), because a plain `uv sync` removes groups it wasn't asked for and would silently take packages away from a learner. The groups still record which track needs what.
- [x] Docker modules (23, 24, 31, 42): **decided:** enable Docker-in-Docker in the devcontainer when module 23 is built, not before (done). A module can set `check_timeout` in `curriculum.toml` when its checks build images. Still open: keeping image builds fast enough for quick feedback.
- [x] Optional modules (17, 23, 24): **decided:** they don't count toward the "N of M modules complete" total, so skipping costs nothing; completing one earns a ⭐.
- [ ] Vector databases (31): Qdrant or Postgres with pgvector as the default store, both run through Compose?
- [ ] RAG with a framework (33): LangChain or LlamaIndex?
- [ ] Fine-tuning (37): which provider's fine-tuning API, given free CI can't train models?
- [ ] Deployment (42): which free hosting platform to target?

## Sources

- [roadmap.sh: AI Engineer roadmap](https://roadmap.sh/ai-engineer), checked against Track 3 on 2026-12-06.
