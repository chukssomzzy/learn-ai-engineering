"""Builds the practice repo for this module in .scenarios/git-undo/.

The story: a commit adding the secret sauce was thrown away by a careless
`git reset --hard`, and new work (dessert) was committed on top. The learner
must find the lost commit with `git reflog` and bring it back without losing
the dessert.

Author, committer and dates are fixed so every learner gets the same history.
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
    subprocess.run(["git", *args], cwd=repo, env=env, check=True, capture_output=True)


def setup(scenario_dir: Path, work_dir: Path) -> None:
    repo = scenario_dir
    repo.mkdir(parents=True)
    _git(repo, "init", "--quiet", "--initial-branch=main")

    (repo / "recipe.md").write_text("# Tomato soup\n\n- 4 tomatoes\n- 1 onion\n- 1 litre of stock\n")
    _git(repo, "add", "recipe.md")
    _git(repo, "commit", "--quiet", "-m", "Start the recipe", date="2025-01-06T09:00:00+00:00")

    with (repo / "recipe.md").open("a") as fh:
        fh.write("- 1 spoon of secret sauce (smoked paprika)\n")
    _git(repo, "commit", "--quiet", "-am", "Add secret sauce", date="2025-01-06T10:00:00+00:00")

    # The mistake.
    _git(repo, "reset", "--quiet", "--hard", "HEAD~1")

    (repo / "dessert.md").write_text("# Dessert\n\nBaked apples with cinnamon.\n")
    _git(repo, "add", "dessert.md")
    _git(repo, "commit", "--quiet", "-m", "Add dessert", date="2025-01-06T11:00:00+00:00")
