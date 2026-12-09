# Manual checks on real GitHub

The automated tests run everything locally and offline. A few things only happen on real
GitHub, in a real Codespace, so a person checks them before or just after a release. Each
part takes 5 to 15 minutes. Tick the boxes as you go.

Use a **throwaway repo**. Nothing here touches the course repo itself.

## Setup (once)

1. On the course repo's page, click **Use this template → Create a new repository**.
   Name it something like `course-check-2026-12`, and make it **Public**.
2. In the new repo, click **Code → Codespaces → Create codespace on main**, and wait for it
   to finish setting up.
3. In the Codespace terminal:

   ```bash
   uv run course init
   ```

The shortcut used below: the course keeps reference solutions in `tests/solutions/`, and
each one commits and pushes to `origin main`. In a Codespace, `origin` is real GitHub, so
running a solution pushes real commits and tags and starts the real workflows. The commits
are made as `Test <test@example.com>`, which is fine in a throwaway repo.

The course's own **Course check** workflow will be red in this repo. The solutions answer
a test quiz, not the real one. That's expected, so ignore it here.

## A. Docker in a fresh Codespace (modules 23 and 24)

- [ ] `docker info` prints settings, not `Cannot connect to the Docker daemon`.
- [ ] Interactive mode works. Type `print(1 + 1)`, see `2`, then press Ctrl+D to leave:

  ```bash
  docker run --rm -it python:3.12-slim python
  ```

- [ ] Ports reach the browser. Run the command below. The **Ports** tab should show 8000,
  and its globe icon opens a page listing the container's folders. Press Ctrl+C to stop.

  ```bash
  docker run --rm -it -p 8000:8000 python:3.12-slim python -m http.server 8000
  ```

- [ ] Compose works, which proves Docker-in-Docker has the compose plugin:

  ```bash
  docker compose version
  ```

## B. Tags and a release from a tag (module 22, git-releases)

Run every task of git-releases, the optional release one included:

```bash
uv run python -c "import sys; sys.path[:0] = ['tests']; from pathlib import Path; from solutions import git_releases as g; g.solve_all(Path('.'))"
```

Then on GitHub, in the repo:

- [ ] **Actions tab:** **reportcard tests** ran on the pushes and is green.
- [ ] **Actions tab:** **reportcard release** ran twice, once for the tag `reportcard-v0.2.0`
  and once for `reportcard-v0.3.0`. If it ran only for `reportcard-v0.3.0`, that's fine:
  the release workflow only exists from the 0.3.0 commit on.
- [ ] **reportcard release** is green. If it's red at "Create the GitHub release" with
  `HTTP 403` or `Resource not accessible by integration`, the `permissions: contents: write`
  line isn't taking effect. Note it down: the lesson would need a step about **Settings →
  Actions → General → Workflow permissions**.
- [ ] **Releases** (right side of the repo's home page) shows `reportcard-v0.3.0` with two
  files attached: a `.whl` and a `.tar.gz`.
- [ ] **Tags** lists `reportcard-v0.2.0` and `reportcard-v0.3.0`.

## C. The Python capstone's release (after the capstone is released)

This needs a template repo made **after** the release that includes the capstone, so
`tests/solutions/python_capstone.py` is in it. Make a new throwaway repo, or run
`uv run course upgrade` in the one above and commit the result.

```bash
uv run python -c "import sys; sys.path[:0] = ['tests']; from pathlib import Path; from solutions import python_capstone as c; c.solve_all(Path('.'))"
```

- [ ] **Actions tab:** **studytrack tests** ran and is green.
- [ ] **Actions tab:** **studytrack release** ran for the tag `studytrack-v1.0.0` and is green.
- [ ] **Releases** shows `studytrack-v1.0.0` with a `.whl` and a `.tar.gz`.
- [ ] The tag push did **not** start **reportcard release**, because `studytrack-v1.0.0`
  doesn't match `reportcard-v*`.
- [ ] The optional Docker task works in the Codespace, with the commands from Task 9 of the
  capstone lesson, run from the repo's top folder. The report should list both sessions,
  because `/data` keeps the database between runs:

  ```bash
  docker build -t studytrack work/python-capstone
  mkdir -p work/python-capstone/data
  docker run --rm -v "$PWD/work/python-capstone/data:/data" studytrack log Python 30
  docker run --rm -v "$PWD/work/python-capstone/data:/data" studytrack log Git 15
  docker run --rm -v "$PWD/work/python-capstone/data:/data" studytrack report
  ```

- [ ] `git status` doesn't list `work/python-capstone/data/study.db`, because `*.db` is
  ignored.

## D. Upgrading an old Codespace to get Docker (optional)

Learners who made their Codespace before v0.7.0 have no Docker. The docker lesson tells them
to upgrade and rebuild. To check that path:

1. In a throwaway repo, set `version = "v0.6.0"` in `course.toml`. Remove the
   `docker-in-docker` line from `.devcontainer/devcontainer.json`. Commit and push.
2. Create a **new** Codespace on it. Check that `docker info` fails.
3. Run `uv run course upgrade`. Commit and push what it changed.
4. Open the Command Palette (Ctrl+Shift+P) and choose **Codespaces: Rebuild Container**.

- [ ] After the rebuild, `docker info` works, and `work/` and your commits are still there.

## When you're done

Delete the throwaway repos and their Codespaces (**github.com/codespaces**). Write anything
that failed in a GitHub issue on the course repo, with the workflow run's link.
