# Depth review: topics the course oversimplifies

*2026-12-10. Outline only: nothing here is applied yet.*

**The question.** Which topics does a professional AI engineer need, but the course teaches in a
version that would mislead them at work or leaves out the part that makes it work? The two
examples you caught were the "everyone uses the OpenAI SDK" assumption and chunking with no
measured retrieval tuning.

**How this list was made.** Four reviewers read the actual lessons, and the plan for the LLM
track. A skeptic then tried to refute every finding: was it covered somewhere else, was it truly
needed, was the fix the right size? Of 24 findings, **22 survived**. Two of them are the same
gap (no logging), so the list below has **21**.

Sizes:
- **S** is a paragraph or a short example.
- **M** is a lesson section, sometimes with an optional graded step.

Nothing here needs a new module.

"New quiz question" means writing a new question with its salted answer hash, and adding the
answer to your local answer key.

---

## A. Git (6), all built modules

| # | Gap | Why it matters at work | Proposed fix | Size |
| --- | --- | --- | --- | --- |
| A1 | **Protected `main` is never shown.** Every module pushes straight to `main`, and the only rejected push taught is "pull, then push". | On almost every team, pushes to `main` are refused (`GH006 Protected branch update failed`, `GH013 ... must be made through a pull request`), and PRs wait for reviews and checks. "Pull and retry" doesn't fix that. | git-pull-requests: a short reading section, "How main is guarded at work": rulesets, required reviews (CODEOWNERS in one line), required checks, and what each blocked state looks like. Show the push error and its real fix (push a branch, open a PR). git-remotes: a two-line note that a "protected branch" rejection is different. New quiz question. | S |
| A2 | **A secret caught before the push.** The lesson covers a leaked key, but not GitHub refusing the push (`Push cannot contain secrets`). It never warns that `revert` leaves the secret in history. | Learners handle API keys from module 26 on, and public repos have push protection on by default. | git-commits: two sentences: don't click "bypass", take the key out of your unpushed commits, and rotate it if it was ever public. git-undo: one row, "a secret or too-big file in unpushed commits → `reset --soft origin/main`, remove, ignore, commit again", plus "`revert` hides a change but it's still in history". New quiz question. Plan note: module 26 teaches `.env` and `.gitignore` itself, because docker-compose is optional. | S |
| A3 | **Squash-merge is treated as rare,** and one lesson tip is wrong on squash teams. "`git branch -d` refused? Push and PR it" sends you to re-PR work that's already merged. | Squash-and-merge is the default on many teams, and the PR title becomes the commit on `main`. | git-pull-requests "Merging on GitHub": a paragraph on squash teams: write the PR title like a commit message, and use `git branch -D` once the PR says Merged. Fix the "Still refused?" tip to cover both cases. Grading keeps merge commits. | S |
| A4 | **Large files and model files.** `.gitignore` teaches only `*.tmp` and one exact file name: no folders, no `!` exceptions, no `git check-ignore`, nothing on size limits. | GitHub refuses files over 100 MiB (`GH001`). A merged SmolLM2 model is over 500 MB. The course's `git add -A` habit will hit this in module 43. | git-commits: folder patterns, a `!` exception, `git check-ignore -v`, and the 50/100 MiB limits in one sentence. git-undo: the shared row from A2. Plan: the starter `.gitignore` in modules 40, 41 and 43 ignores model output and checkpoints. Their lessons say weights go to the Hugging Face Hub, Git LFS or an artifact store, and the script plus config is what gets committed. | S |
| A5 | **Git outside a Codespace is never taught.** No `git config user.name/email`, HTTPS vs SSH, `gh auth login`, or the two classic sign-in errors. | Day one on a work laptop: commits carry the wrong author, pushes fail with "password authentication was removed" or `Permission denied (publickey)`. | git-remotes: a reading section, "Git on your own computer": identity (and GitHub's noreply address), HTTPS vs SSH, `gh auth login` or an SSH key, the two errors and their fixes, and a line on signed commits. New quiz question. | S |
| A6 | **No `git stash`, and no staging part of a file** (`git add -p`). The branch lesson quotes Git's "commit your changes or stash them" but never teaches stash. | Juniors now work alongside AI coding agents that edit many files at once. Keeping some changes and dropping others is the safety net. | git-branches: `git stash`, `stash pop` and `stash list`. git-commits "Choose what goes in a commit": `git add -p`, VS Code's "Stage Selected Ranges", and `git restore -p`. python-testing's AI-assistants section: two bullets, "commit before letting an assistant edit" and "read `git diff` before staging". git-pull-requests: a line that PRs opened by AI agents get the same review. (The skeptic cut the rest: the AI judgement side is already taught.) | S |

## B. Core Python (5), all built modules

| # | Gap | Why it matters at work | Proposed fix | Size |
| --- | --- | --- | --- | --- |
| B1 | **No `logging` anywhere, and errors go to stdout.** Diagnostics are always `print()`, and `error:` lines go to stdout, even in the capstone. | Every service logs with levels. httpx logs each request at DEBUG, which is how you debug at the HTTP level, the reason we chose `httpx`. FastAPI and uvicorn log too. Module 45 (tracing) assumes logs exist. | python-packages, after "A main function": a section "Messages, data and logs": stdout vs stderr (`print(..., file=sys.stderr)`), `getLogger(__name__)`, `basicConfig` once in `main`, the four levels, `logger.exception`, and never logging keys or full prompts. Checks keep accepting either stream. python-http: one optional step that logs a failed city. Plan: module 45 adds "logging with levels, then tracing on top"; module 48 adds "request logs to stdout". | M |
| B2 | **pytest fixtures are only used, never written.** No `@pytest.fixture`, no `conftest.py`. The capstone's tests repeat the same setup in every test. | Every real test suite has `conftest.py` with shared fixtures. The LLM track's fake model client needs one in many test files. | python-testing: a section "Your own fixtures": `@pytest.fixture`, a fresh value per test, `conftest.py`, and `yield` for teardown. New quiz question. Capstone (unreleased): rewrite its "testing the command" example around a `db` fixture in `tests/conftest.py`. | M |
| B3 | **Generators and `yield` are never taught.** "Reading line by line" says it's how to handle big files, but every function returns a whole list. | Streaming answers (modules 26, 46, 48) are fed by generators. Indexing and dataset cleaning (32, 42) process items one at a time. Fixtures with teardown use `yield`. | python-files: a section "Generators: one item at a time", covering `yield`, that one pass uses the generator up, `list(gen)`, and `itertools.batched`. An optional Task 6, `iter_entries(path)`, checked to be a generator. New quiz question. Plan: module 26 or 48 lists "async generators and `async for`". | M |
| B4 | **Regex is a "preview" that is never used.** The lesson promises "you'll meet regex again", and you never do. | The plan's required tasks need it: split by heading or sentence (35), redact personal data (47), pull JSON or `[1]` citations out of replies (28, 33), clean data (42). | python-text: turn the preview into a real section: `re.search` and groups, `findall` vs `sub`, flags, greedy vs non-greedy, testing edge cases. Replace optional Task 6 with a well-defined regex task (for example, phone numbers or `[n]` markers), under a new function name. New quiz question. | M |
| B5 | **Only uv is shown,** never `venv`, activating an environment, `which python`, `pip` or `requirements.txt`. The docker-compose starter even ships a `requirements.txt` that's never explained. | Same shape as your SDK example. Many AI repos, Hugging Face examples and Colab notebooks (module 43's QLoRA) use `pip` and `requirements.txt`. "Installed it but still `ModuleNotFoundError`" is the classic wrong-environment problem. | python-packages "What uv does": a subsection "Without uv: venv, pip and requirements.txt", covering `python -m venv`, activating and deactivating, `which python`, `python -m pip install -r`, and moving between pip and uv. It goes in the ungraded try-it, with a line in the `ModuleNotFoundError` checklist. New quiz question. | S |

## C. Applied Python (2), built modules

| # | Gap | Why it matters at work | Proposed fix | Size |
| --- | --- | --- | --- | --- |
| C1 | **HTTP is GET-only.** No POST, no `json=` body, no headers, no `Authorization: Bearer`. The status table stops at 200/400/404/500, and the lesson defers POST "to later", which never comes. | **Every LLM API call is a POST with a JSON body and an auth header**, and 401, 403, 422 and 429 are the first errors you hit. Module 26 assumes module 19 taught this. It didn't. | python-http: a section "Sending data and credentials: POST, `json=` and headers", covering a key from the environment, default headers on the client, and never printing the key. Add 401, 403, 422 and 429 to the table. Error bodies say why, so include `err.response.text`. The fake API gets a `POST /reports` that needs a key, with an optional graded step. | M |
| C2 | **The async lesson contradicts itself on 429.** It says 429 is worth retrying, then Task 6 states "a status under 500 won't change" as fact. | 429 is the most common retryable LLM-API error. The course's free-tier live path hits it from module 27 on, long before Reliability (46). | python-async: Task 6 retries 429 as well as 500 and up. Replace the false sentence. The fake API gets `/limited/N`, which answers 429 with `Retry-After` and then succeeds. Two checks are added: 429 is retried, and 404 fails after one try. This makes released Task 6 stricter. | S |

## D. The planned LLM track (8), CURRICULUM.md rows only

| # | Gap | Why it matters at work | Proposed change to the plan | Size |
| --- | --- | --- | --- | --- |
| D1 | **Tool calling (29)** never covers several tool calls in one turn, or tool failures. | Models call several tools at once by default. A loop that answers only the first call gets a 400 on the next request. Tool errors and bad arguments must go back to the model. | Row 29 adds "several tool calls in one turn (one tool message per id, in order)" and "tool failures go back as error results; stop after N in a row". Graded offline with recorded replies. | M |
| D2 | **Structured output (28)** teaches only "prompt, parse, retry". | Providers now enforce a JSON Schema while generating, and retrying is the fallback. Two failures remain: a reply cut off by the token limit, and a refusal. | Row 28: send the Pydantic schema as `response_format` (strict-compatible). Detect `finish_reason: "length"` and refusals. Retrying becomes the fallback. *Optional:* the same schema through the module 26 adapter. | M |
| D3 | **The eval plans teach tuning on the test set.** "Graded on whether recall@k improved on a fixed test set" (35). Nothing covers noise on a 20–30 example set. | On a 20-example set, one example moves the score 5 points, so most "improvements" are noise, and a CI gate flakes. This follows Anthropic's "Adding Error Bars to Evals". | Row 34 adds a dev/held-out split and the noise of a small set (standard error, counting flipped answers). Row 35 measures each step on the dev set, records whether the change beats the noise ("no real change" is a valid result), and reports held-out recall once at the end. The review doc changes to match. | M |
| D4 | **Safety (47)** says injections can be "blocked", and only defends the Q&A bot. | OWASP LLM01: no filter fully prevents injection. Indirect injection comes through retrieved text and tool results. The fix is design: least privilege, and no path for sending data out (OWASP LLM06; the "lethal trifecta"). | Row 47: measure the attack success rate (injections in chunks and in the message) before and after defences. A task where an injection arrives in a tool result, and you remove or scope the tool that can send data out. A short lesson section on LLM01/LLM06 and the trifecta. Redaction, moderation and bias stay. | M |
| D5 | **Agents (37)** are never measured. Row 39 compares against "your eval set", but no row builds one for an agent. | Agents and evals are the two most-asked skills. Agents vary between runs, so you judge the outcome, not the agent's claim, over several trials (Anthropic, "Demystifying evals for AI agents"). | Row 37 adds an agent eval set of 10–15 tasks with outcome checks and right-tool checks, each run several times, reporting success rate and steps. *Optional:* pass^k. Row 39 reuses the set. | M |
| D6 | **The public API (48, 50)** goes live with an *optional* API key and no limits. | OWASP LLM10 (unbounded consumption): a public endpoint on your own key gets abused or drains your quota. A client that disconnects mid-stream still costs tokens. | Row 48: the API key is required. *Optional:* a per-key rate limit and token quota returning 429 with `Retry-After`. A lesson line on stopping generation when the client disconnects. Row 50's smoke test also checks that a request without a key is refused. | S |
| D7 | **The basics (25)** treat temperature and top-p as the main controls, and estimate cost from visible tokens. | Many current models are reasoning models: hidden thinking tokens are billed as output, the controls are effort or thinking budget, and some reject temperature. A visible-token estimate can be several times too low. | Row 25: a section on reasoning models. Cost is read from the response's `usage`, including reasoning tokens, and compared with the tokenizer estimate. | S |
| D8 | **The fine-tuning data (42, 43)** never covers chat templates or "loss on the reply only". | Most real supervised fine-tuning work is getting data into the training format and masking the prompt. A format mismatch between training and eval quietly wrecks results. | Row 42: save the data in one training format (prompt/completion or chat messages), checked by the grader. Row 43: LoRA trains with loss on the completion only, and the eval uses exactly the training format. | S |

---

## Refuted (not doing)

- **Database migrations (python-sql).** Real, but not core for this job: none of the 27 postings
  or the reference curricula mention it.
- **A catch-all at the program's edge (python-errors).** Already taught in three places,
  including a graded task.

## If we apply these

- **Released modules get stricter in one place:** C2 adds a check to released async Task 6.
  Everything else in groups A–C is reading material, optional tasks, or a new optional
  replacement task (B4). Required work learners have already passed stays green.
- **New quiz questions:** about 8.
- **The plan changes (D)** are edits to CURRICULUM.md rows. No module count changes.
- **A note on the stopped run:** the workflow had started applying some fixes before I stopped
  it. Those edits are saved in `evaluations/depth-review-unrequested-fixes.patch` (not
  committed, not applied). The working tree is back to how it was.
