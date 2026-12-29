# Design

This records the decisions behind the course platform and why they were made.
Change it when a decision changes.

## Audience and curriculum

- Learners range from absolute beginners to juniors with no real experience.
- Path: **Module 0 (workspace)** → **Git essentials** → **Python**, with advanced
  Git modules interleaved once there is real code to version → **LLM application
  engineering** (APIs, structured output, tool calling, RAG, agents, evals,
  deployment). ML training is out of scope.
- A module takes 1–3 hours and is always *read → quiz → project*. Later LLM
  modules, where one project builds a pipeline or a team of agents and ends
  with a real-model run, may take up to about 4 hours; say so in the lesson's
  intro. Each track ends in a capstone.
- Order lives in `curriculum.toml`. Module folders are named by slug, not number,
  so modules can be inserted without renaming.

## Delivery

- One public **template monorepo** (this repo). A learner clicks *Use this
  template* and gets their own public copy. Actions run in their copy: free and
  unlimited for public repos, no infrastructure for us, and a portfolio for them.
- **Codespaces is the default workspace.** `.devcontainer/` ships Python 3.12, uv,
  Git and `gh`. Local setup is an optional later module.

## Files: course-owned vs learner-owned

| Path | Owner | On `course upgrade` |
|---|---|---|
| `modules/<slug>/` (lesson, hints, quiz questions, tests, starter, setup) | course | replaced |
| `src/course/`, `curriculum.toml`, `pyproject.toml`, `uv.lock`, the course's own workflows (`.github/workflows/check.yml`, `platform.yml`, `release-please.yml`), `.devcontainer/`, `docs/` | course | replaced |
| Learners' own workflow files in `.github/workflows/` (module Tags, releases and CI) | learner | never touched |
| `work/<slug>/` (starter copy, `quiz.yaml` answers, solutions) | learner | nothing the learner wrote changes. A quiz's new questions are added to the end of `quiz.yaml` (answers never change; `course check` does the same for a sheet an older upgrade left behind). A starter file the course changed replaces the learner's copy only if that copy is still the old starter, byte for byte; an edited copy is kept and named, with a `git diff` to see the course's change. A file new to a starter is copied in. |
| `course.toml` | learner (`version` is bumped by upgrade) | `version` updated |
| `.scenarios/` (generated practice repos; gitignored) | learner, local only | untouched |

Rule for learners: **you only ever edit inside `work/`.** The one exception is module Tags, releases and CI, where learners add workflow files of their own to `.github/workflows/` (GitHub only runs workflows from there); they never edit the course's three.

## The checker has two roots

Every check takes a **course root** (where `modules/` and the checker come from)
and a **work root** (the learner's repo).

- Local `course check`: both are the working tree. Results in seconds.
- CI `course ci`: the course root is the upstream repo cloned at the tag pinned in
  `course.toml`. The work root is the learner's checkout. Edited tests or quiz
  keys in the learner's copy are ignored.
- `course upgrade` reuses the same fetch.

**Trust is deterrence, not security.** A learner can edit the workflow or
`course.toml` too. We make honest work the easy path and tampering visible. We do
not try to stop a determined cheater, who only cheats themselves.

### Which course root CI trusts

`course.toml`:

```toml
upstream = "https://github.com/OWNER/learn-ai-engineering.git"
version = "v0.1.0"   # release tag; "unreleased" before the first release
```

CI uses local files (with a warning in the job summary) when:
- `version = "unreleased"`, or
- the repo *is* the upstream (the push event's `repository.is_template` is true,
  or `GITHUB_REPOSITORY` matches the upstream slug).

Otherwise it clones `upstream` at `version`.

## A module's project is built in tasks

Each module's hands-on part is **one project, built in numbered tasks**, easy to
hard. Task 1 is a quick win that's almost a copy of a lesson example. Each later
task builds on the previous one's work, and the last one or two are **optional**
extensions of the same project.

- A module is complete when every **required** task passes. Optional tasks earn a
  ⭐ on the progress page.
- The checker lists tasks in order with a ✓ each, expands only the next
  unfinished one, and keeps optional tasks folded until the required ones pass.
- Tasks come from test file names: `tests/test_task2_<name>.py` is task 2. Its
  module docstring is the task title, and `OPTIONAL = True` marks a stretch task.

## Grading a module

1. **Quiz.** `modules/<slug>/quiz.yaml` holds the questions. The learner answers
   in `work/<slug>/quiz.yaml`. Allowed types:
   - `choice`: one letter.
   - `multi`: several letters, sorted before hashing.
   - `token`: a short exact answer such as a command or flag, lowercased with
     whitespace collapsed.

   A question can list several accepted hashes. The hash is
   `sha256(f"{salt}:{qid}:{normalised}")`, with a per-question salt. Feedback is
   per question, with a link to the lesson section. Retries are unlimited.

   **Question banks** (the Interview prep track's knowledge round; `bank:` in `quiz.yaml`):
   a large pool of questions, each with an `area`. `course start` draws a fixed-size sample,
   deterministically, from `sha256(f"{seed}:{qid}")` (never the `random` module, so a local
   check and CI always agree), and the quiz passes at a percentage (e.g. 80%), not all-correct.
   Draw counts and the pass mark are frozen per sheet at the bank revision it was drawn at, so
   growing the bank or raising the pass mark only affects new draws. Explanations are stored
   encrypted (AUTHORING.md, "Question banks"), and only decrypt for the right answer; `course
   explain <slug>` shows them, locked until the quiz passes. `course redraw <slug>` gives a
   fresh draw, for a retake. A normal quiz keeps today's all-correct rule unchanged.
   **What a bank buys, honestly:** friction, not prevention — with unlimited rechecks the total
   score is still an oracle a determined learner can solve by elimination (same stance as
   "Trust is deterrence" above). A sheet claiming a bank revision newer than the course
   currently has is refused outright, but a learner can still claim an *older* one than the
   course has — same as choosing their own seed, that's deterrence, not prevention.

   **`since` on a normal quiz's question** (`since: "1.1.0"`): the course can add a question to
   an existing module's quiz without turning every learner who already passed it red. It counts
   toward passing only on an answer sheet started at or after that release; on an older sheet
   it's an optional extra — shown, gradable, never required. `course start` stamps a sheet with
   the course version only once a `since` question exists in that module's quiz, so every
   current sheet is untouched; a sheet with no stamp counts as before every `since`. A stamp
   that isn't a release number ("unreleased", a contributor's own build) counts as *after*
   every `since` instead: running unreleased content means seeing its newest state, not one
   that's permanently optional for lack of a release number.
2. **Project.** It is graded only after the quiz passes (soft gate). The tests are
   pytest files in `modules/<slug>/tests/`, run in a subprocess with a timeout.
   Tests read `COURSE_WORK_DIR` / `COURSE_ROOT` through helpers in
   `course.testing`.
3. **Friendly failures.** Tests fail through `course.testing.expect(cond, message,
   see="lesson.md#anchor")`. The CLI prints only the friendly message and lesson
   link. `--verbose` adds the raw pytest output.

### The three grading paths (one MVP module each)

| Path | MVP module | How it is checked |
|---|---|---|
| Real repo | `git-commits` | Pure `git log` on the learner's repo (no GitHub API, so it works offline and in CI). |
| Scenario bundle | `git-undo` | `course start` generates a practice repo in `.scenarios/<slug>/` with fixed author and dates. The learner repairs it and runs `git bundle create work/<slug>/answer.bundle --all`. Tests clone the bundle and assert on content and commit messages, never on SHAs. |
| Python | `python-functions` | pytest imports `work/<slug>/solution.py`. |

The planned LLM track grades against a fake LLM client, plus a non-blocking
live-eval job that uses GitHub Models through `GITHUB_TOKEN` (`permissions:
models: read`). It is not in the MVP.

## Feedback and CI

- Local is the primary loop: `uv run course check`.
- **CI triggers on every push to any branch and on pull requests**, with no `paths:`
  filter, because real-repo Git modules change refs, not files. It grades every
  **started** module (one with a `work/<slug>/` folder).
- **A fresh copy with nothing started is green.** A beginner's first Actions run
  must never be a red X.
- A started-but-unfinished module is red. Red means "not done yet", and the
  summary says so.
- Checkout uses `fetch-depth: 0` so history checks see everything.
- Superseded runs on the same ref are cancelled.

## Progress

- On pushes to `main`, CI writes `progress.svg`, `PROGRESS.md` and `progress.json`
  to an orphan **`progress` branch** (created on first run, `contents: write`,
  in a concurrency group). No bot commits land on `main`, so learners never get
  rejected pushes because of the bot.
- The README on `main` can't know the learner's `owner/repo`. Module 0 has the
  learner run `course init`, which writes their repo's absolute
  `raw.githubusercontent.com/.../progress/progress.svg` URL into the README. The
  learner commits that themselves; it doubles as their first commit.

## Gating across modules

There is no hard block. The CLI and progress always show **"Next: <module>"**.
Checking a module whose prerequisites aren't green prints a warning naming them.

## Other decisions

- Toolchain: uv + pytest, Python ≥ 3.12.
- No official solutions. Instead: clear failure messages, tiered `hints.md`
  files, and GitHub Discussions on upstream.
- Licences: MIT for code, CC BY-SA 4.0 for lesson prose.
- The platform's own test suite (`tests/`) runs in CI only on the template repo
  (`github.event.repository.is_template`).

## Not verifiable locally (check on real GitHub before launch)

- The template-copy flow and the Actions run in a copy.
- The Codespace boot.
- The `progress` branch push and how the README image renders and caches.
- Module 0 screenshots.
