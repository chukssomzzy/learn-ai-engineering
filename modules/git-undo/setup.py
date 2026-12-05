"""Builds the practice repo for this module in .scenarios/git-undo/.

The story: a commit adding the secret sauce was thrown away by a careless
`git reset --hard`, and new work (dessert) was committed on top. Later someone
added a basil garnish on a branch called `garnish`, switched back to main and
deleted the branch with `git branch -D`. Both lost commits are still in the
reflog.

- Task 1: find the lost sauce commit with `git reflog`.
- Task 2: bring it back onto main with cherry-pick, keeping the dessert.
- Task 3 (optional): bring the garnish back too. It conflicts with the sauce
  (both add a line at the end of recipe.md), so the learner resolves a conflict.

Author, committer and dates are fixed (and signing is off) so every learner
gets the same hashes. The lesson's reflog example and the task 1 test rely on
them:

    9021976  Add secret sauce
    b8977e2  Add dessert
    3f51c5d  Add a basil garnish
    eaff69c  Start the recipe
"""

import os
import subprocess
from pathlib import Path

ENV = {
    "GIT_AUTHOR_NAME": "Chef Bot",
    "GIT_AUTHOR_EMAIL": "chef@example.com",
    "GIT_COMMITTER_NAME": "Chef Bot",
    "GIT_COMMITTER_EMAIL": "chef@example.com",
}


def _git(repo: Path, *args: str, date: str | None = None) -> None:
    env = {**os.environ, **ENV}
    if date:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = date
    # A learner's global config must not change the hashes (e.g. signed commits).
    cmd = ["git", "-c", "commit.gpgsign=false", *args]
    subprocess.run(cmd, cwd=repo, env=env, check=True, capture_output=True)


def setup(scenario_dir: Path, work_dir: Path) -> None:
    repo = scenario_dir
    repo.mkdir(parents=True)
    _git(repo, "init", "--quiet", "--initial-branch=main", "--object-format=sha1")

    (repo / "recipe.md").write_text("# Tomato soup\n\n- 4 tomatoes\n- 1 onion\n- 1 litre of stock\n")
    _git(repo, "add", "recipe.md")
    _git(repo, "commit", "--quiet", "-m", "Start the recipe", date="2025-01-06T09:00:00+00:00")

    with (repo / "recipe.md").open("a") as fh:
        fh.write("- 1 spoon of secret sauce (smoked paprika)\n")
    _git(repo, "commit", "--quiet", "-am", "Add secret sauce", date="2025-01-06T10:00:00+00:00")

    # The first mistake.
    _git(repo, "reset", "--quiet", "--hard", "HEAD~1")

    (repo / "dessert.md").write_text("# Dessert\n\nBaked apples with cinnamon.\n")
    _git(repo, "add", "dessert.md")
    _git(repo, "commit", "--quiet", "-m", "Add dessert", date="2025-01-06T11:00:00+00:00")

    # The second mistake: work on a branch, then the branch is deleted.
    _git(repo, "checkout", "--quiet", "-b", "garnish")
    with (repo / "recipe.md").open("a") as fh:
        fh.write("- fresh basil leaves on top\n")
    _git(repo, "commit", "--quiet", "-am", "Add a basil garnish", date="2025-01-06T12:00:00+00:00")
    _git(repo, "checkout", "--quiet", "main")
    _git(repo, "branch", "--quiet", "-D", "garnish")
