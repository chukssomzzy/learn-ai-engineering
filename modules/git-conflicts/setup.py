"""Builds the practice repo for this module in .scenarios/git-conflicts/.

The story: two cooks share a bean chilli recipe. Ada works on `main`. Bo made
four branches from the first commit, one idea each, and Ada changed the same
lines on main in the meantime. Every branch therefore conflicts with main in
exactly one place:

- `spicy`   (Task 1): the chilli flakes line, in "## Ingredients".
- `sides`   (Task 2): both cooks added a different line at the end of "## To serve".
- `party`   (Task 3): the "Serves" line at the top of chilli.md, and the end of
                      shopping.md (two files).
- `timings` (Task 4, optional): both cooks reworded the same sentence in "## Method".

Each conflict sits in its own section, so the merges can be done in any order
and one task's resolution never touches another's.

Authors, dates and settings are fixed (signing off, SHA-1, plain conflict
markers) so every learner gets the same repo and the same conflict output.
"""

import os
import subprocess
from pathlib import Path

ADA = {"GIT_AUTHOR_NAME": "Ada", "GIT_AUTHOR_EMAIL": "ada@example.com"}
BO = {"GIT_AUTHOR_NAME": "Bo", "GIT_AUTHOR_EMAIL": "bo@example.com"}
COMMITTER = {"GIT_COMMITTER_NAME": "Chef Bot", "GIT_COMMITTER_EMAIL": "chef@example.com"}

RECIPE = """\
# Bean chilli

Serves 4.

## Ingredients

- 2 tins of kidney beans
- 1 tin of chopped tomatoes
- 1 onion
- 1 teaspoon of chilli flakes

## Method

Fry the onion. Add the beans, tomatoes and chilli, then simmer.

## To serve

- a spoon of soured cream
"""

SHOPPING = """\
# Shopping list

- 2 tins of kidney beans
- 1 tin of chopped tomatoes
- 1 onion
"""


def _git(repo: Path, *args: str, who: dict | None = None, date: str | None = None) -> None:
    env = {**os.environ, **COMMITTER, **(who or ADA)}
    if date:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = date
    # A learner's global config must not change the repo (e.g. signed commits).
    cmd = ["git", "-c", "commit.gpgsign=false", *args]
    subprocess.run(cmd, cwd=repo, env=env, check=True, capture_output=True)


def _edit(repo: Path, name: str, old: str, new: str) -> None:
    path = repo / name
    text = path.read_text()
    assert old in text, f"{old!r} not in {name}"
    path.write_text(text.replace(old, new, 1))


def _commit(repo: Path, message: str, who: dict, hour: int) -> None:
    _git(repo, "commit", "--quiet", "-am", message, who=who, date=f"2025-03-03T{hour:02d}:00:00+00:00")


def setup(scenario_dir: Path, work_dir: Path) -> None:
    repo = scenario_dir
    repo.mkdir(parents=True)
    _git(repo, "init", "--quiet", "--initial-branch=main", "--object-format=sha1")
    # Plain <<<<<<< ======= >>>>>>> markers, whatever the learner's global config says.
    _git(repo, "config", "merge.conflictStyle", "merge")

    (repo / "chilli.md").write_text(RECIPE)
    (repo / "shopping.md").write_text(SHOPPING)
    _git(repo, "add", "chilli.md", "shopping.md")
    _commit(repo, "Start the chilli recipe", ADA, 9)

    # Bo's branches, all made from the first commit.
    _git(repo, "switch", "--quiet", "-c", "spicy")
    _edit(repo, "chilli.md", "- 1 teaspoon of chilli flakes", "- 3 teaspoons of chilli flakes")
    _commit(repo, "Make it spicy", BO, 10)

    _git(repo, "switch", "--quiet", "-c", "sides", "main")
    _edit(repo, "chilli.md", "- a spoon of soured cream\n", "- a spoon of soured cream\n- tortilla chips\n")
    _commit(repo, "Serve it with tortilla chips", BO, 11)

    _git(repo, "switch", "--quiet", "-c", "party", "main")
    _edit(repo, "chilli.md", "Serves 4.", "Serves 12.")
    _edit(repo, "shopping.md", "- 1 onion\n", "- 1 onion\n- 12 paper bowls\n")
    _commit(repo, "Scale it up for the party", BO, 12)

    _git(repo, "switch", "--quiet", "-c", "timings", "main")
    _edit(
        repo, "chilli.md",
        "Add the beans, tomatoes and chilli, then simmer.",
        "Add the beans, tomatoes and chilli, then simmer for 30 minutes.",
    )
    _commit(repo, "Say how long to simmer", BO, 13)

    # Meanwhile, Ada changes the same lines on main.
    _git(repo, "switch", "--quiet", "main")
    _edit(repo, "chilli.md", "- 1 teaspoon of chilli flakes", "- half a teaspoon of chilli flakes")
    _commit(repo, "Make it mild", ADA, 14)

    _edit(repo, "chilli.md", "- a spoon of soured cream\n", "- a spoon of soured cream\n- a bowl of rice\n")
    _commit(repo, "Serve it with rice", ADA, 15)

    _edit(repo, "chilli.md", "Serves 4.", "Serves 6.")
    _edit(repo, "shopping.md", "- 1 onion\n", "- 1 onion\n- 2 limes\n")
    _commit(repo, "It serves 6, and needs limes", ADA, 16)

    _edit(repo, "chilli.md", "Fry the onion.", "Fry the onion for 5 minutes.")
    _commit(repo, "Say how long to fry the onion", ADA, 17)
