# Learn AI Engineering, hands-on

Go from **no coding experience** to **building AI applications**, one small,
tested step at a time:

1. **Git**: save, share and undo your work like a professional.
2. **Python**: the language of AI engineering.
3. **LLM applications**: prompts, structured output, tool calling, RAG, agents
   and evals, then open models, fine-tuning, and putting an assistant into
   production: tracing, reliability, safety, an API and a deployment.

51 modules in all, and each track ends in a capstone project that brings its
modules together. See [`docs/CURRICULUM.md`](docs/CURRICULUM.md) for the full
list.

Every module is the same loop: **read** a short lesson → answer a **quiz** →
build a **project**. Automatic checks tell you, in seconds, exactly what's
done and what isn't.

<!-- progress:start -->
_Your progress card appears here after you run `uv run course init`._
<!-- progress:end -->

## Start here

1. Click **Use this template → Create a new repository** (top right of this
   page). Keep it **Public**: GitHub's automatic checks are free and unlimited
   for public repos, and your finished projects become a portfolio.
2. In **your new repo**, click **Code → Codespaces → Create codespace on main**.
   Wait a minute while it sets up. Everything is installed for you.
3. In the terminal at the bottom, run:

   ```bash
   uv run course status
   ```

4. Open [`modules/workspace/lesson.md`](modules/workspace/lesson.md) and follow it.

## Everyday commands

| Command | What it does |
|---|---|
| `uv run course status` | Your progress, and what to do next |
| `uv run course start <module>` | Start a module: creates your files in `work/<module>/` |
| `uv run course check` | Check your quizzes and projects, in seconds |
| `uv run course check -v` | Same, with the full test output |
| `uv run course upgrade` | Get the latest lessons and fixes (nothing you wrote in `work/` is changed) |

**Only edit files inside `work/`.** Everything else belongs to the course and
is replaced when you upgrade.

## Getting help

- Each module has a `hints.md` with hints from gentle to explicit.
- Ask in the course's **Discussions** tab.

There are no official solutions: the tests are the spec, and the hints are there
when you're stuck.

## For course authors

See [`docs/DESIGN.md`](docs/DESIGN.md) for how the platform works and why, and
[`docs/AUTHORING.md`](docs/AUTHORING.md) for adding a module.

To evaluate a module, run the Claude Code workflow in
[`.claude/workflows/evaluate-module.js`](.claude/workflows/evaluate-module.js).
One agent does the module as a beginner, using only the lesson. Two reviewers
check the tests and the reading. Other agents then try to disprove the serious
findings, and the module gets a green, amber or red verdict.

## Licence

Code (the `course` tool, tests and starter files) is under the [MIT licence](LICENSE).
Lesson text is under [CC BY-SA 4.0](LICENSE-CONTENT.md).
