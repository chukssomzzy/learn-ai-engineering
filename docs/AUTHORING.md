# Adding a module

1. Add an entry to `curriculum.toml`. Its position sets the order; `requires`
   lists modules it builds on (used for warnings, never blocking).
2. Create `modules/<slug>/` with:

   | File | Purpose |
   |---|---|
   | `lesson.md` | The reading. End with a "Your project" section. Quiz questions may only test what's in here. |
   | `quiz.yaml` | Questions (see below). |
   | `starter/` | Copied to `work/<slug>/` by `course start`. Learner-owned from then on. |
   | `tests/test_*.py` | pytest checks for the project. |
   | `hints.md` | Tiered hints in `<details>` blocks, gentle to explicit. |
   | `setup.py` (optional) | `setup(scenario_dir, work_dir)` builds a practice repo in `.scenarios/<slug>/`. |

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

## Releasing

1. `uv run pytest`: the platform tests run every module end to end.
2. Update `version` in this repo's `course.toml` to the new tag, commit, then
   `git tag vX.Y.Z && git push --tags`. Learners' CI uses the tag in their own
   `course.toml`; they move to it with `uv run course upgrade`.
