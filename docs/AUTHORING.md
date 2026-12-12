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

A module's hands-on part is one small project built in **3 to 6 numbered tasks** (a capstone
may have more, so that no task goes long without a ✓):

- **Task 1 is a quick win**: almost a copy of a lesson example, so a beginner gets
  a ✓ within minutes.
- **Each task builds on the previous one**: same files, same repo, same story.
  Never a disconnected exercise.
- **Difficulty rises one step at a time.** Each task adds about one new idea or
  combines two the learner has already used.
- **The last 1-2 tasks may be optional** (`OPTIONAL = True`): an extension of the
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
