"""Reference solution for git-rebase: tidy the soup branch in the practice repo.

Interactive rebases run without a person: GIT_SEQUENCE_EDITOR is a small Python
script that rewrites the todo list to a given plan, and GIT_EDITOR is one
that rewrites commit messages (or `true`, which keeps them).
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

from helpers import git

TODO_EDITOR = r'''
import json, re, sys
plan, todo = json.load(open(sys.argv[1])), sys.argv[2]
commands = {}
for line in open(todo).read().splitlines():
    m = re.match(r"^(\w+) ([0-9a-f]+) (?:# )?(.*)$", line)
    if m:
        commands[m.group(3)] = m.group(2)
missing = [s for _, s in plan if s not in commands]
assert not missing, f"not in the todo list: {missing}; have {list(commands)}"
open(todo, "w").write("".join(f"{verb} {commands[s]} {s}\n" for verb, s in plan))
'''

MESSAGE_EDITOR = r'''
import json, sys
renames, path = json.load(open(sys.argv[1])), sys.argv[2]
text = open(path).read()
first, _, rest = text.partition("\n")
open(path, "w").write(renames.get(first.strip(), first) + "\n" + rest)
'''

TIDY = [
    ("pick", "Add a tomato soup recipe"),
    ("fixup", "fix typo"),
    ("pick", "wip"),
    ("pick", "menu"),
    ("fixup", "oops"),
    ("pick", "Add the wifi details"),
]
RENAMES = {"wip": "Add the cooking steps", "menu": "Put the soup on the menu"}
REWORD = [
    ("pick", "Add a tomato soup recipe"),
    ("reword", "wip"),
    ("reword", "menu"),
    ("pick", "Add the wifi details"),
]
DROP_WIFI = [
    ("pick", "Add a tomato soup recipe"),
    ("pick", "Add the cooking steps"),
    ("pick", "Put the soup on the menu"),
    ("drop", "Add the wifi details"),
]


def scenario(learner: Path) -> Path:
    return learner / ".scenarios/git-rebase"


def bundle(learner: Path) -> None:
    git(scenario(learner), "bundle", "create", "-q", "../../work/git-rebase/answer.bundle", "--all")


def _script(learner: Path, name: str, code: str, data) -> str:
    """Write an editor script and its data next to the learner's repo; return the editor command."""
    folder = learner.parent / "editors"
    folder.mkdir(exist_ok=True)
    (folder / f"{name}.py").write_text(code)
    (folder / f"{name}.json").write_text(json.dumps(data))
    return " ".join(shlex.quote(str(p)) for p in (sys.executable, folder / f"{name}.py", folder / f"{name}.json"))


def _git_with_editors(repo: Path, *args: str, check: bool = True, **editors: str) -> str:
    """Run git with GIT_SEQUENCE_EDITOR / GIT_EDITOR set. Those win over any config, so set them
    here (a CI or a developer's shell may already have, e.g., GIT_EDITOR=vim)."""
    env = {**os.environ, **editors}
    r = subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", *args],
        cwd=repo, env=env, capture_output=True, text=True, check=False,
    )
    if check and r.returncode:
        raise AssertionError(f"git {args} failed: {r.stderr}")
    return r.stdout


def rebase_i(learner: Path, plan, renames: dict | None = None, check: bool = True) -> str:
    """`git rebase -i main` on soup, with the todo list rewritten to `plan` ((verb, subject) pairs)
    and commit messages renamed by `renames` ({old first line: new first line})."""
    repo = scenario(learner)
    git(repo, "switch", "-q", "soup")
    return _git_with_editors(
        repo, "-c", "rebase.instructionFormat=%s", "rebase", "-q", "-i", "main", check=check,
        GIT_SEQUENCE_EDITOR=_script(learner, "todo", TODO_EDITOR, plan),
        GIT_EDITOR=_script(learner, "message", MESSAGE_EDITOR, renames or {}),
    )


def rebase_continue(learner: Path, check: bool = True) -> str:
    """`git rebase --continue`, keeping the commit's message (as closing the editor does)."""
    return _git_with_editors(scenario(learner), "rebase", "--continue", check=check, GIT_EDITOR="true")


def own_commit(learner: Path, subject: str, branch: str = "soup") -> str:
    out = git(scenario(learner), "log", "--format=%H %s", branch, "--not", "main")
    return next(line.split(" ", 1)[0] for line in out.splitlines() if line.split(" ", 1)[1] == subject)


def resolve(path: Path, pick) -> None:
    """Replace each conflict block with pick(ours, theirs), a list of lines."""
    out: list[str] = []
    ours: list[str] = []
    theirs: list[str] = []
    side = None
    for line in path.read_text().splitlines():
        if line.startswith("<<<<<<<"):
            side, ours, theirs = "ours", [], []
        elif line.startswith("=======") and side == "ours":
            side = "theirs"
        elif line.startswith(">>>>>>>") and side == "theirs":
            out += pick(ours, theirs)
            side = None
        elif side == "ours":
            ours.append(line)
        elif side == "theirs":
            theirs.append(line)
        else:
            out.append(line)
    path.write_text("\n".join(out) + "\n")


def keep_both_changes(ours, theirs):
    """main's (Ada's) toastie line, plus the soup line from your commit."""
    return ours + [line for line in theirs if line.startswith("- Tomato soup")]


def start_price_conflict(learner: Path) -> Path:
    """Merge Ada's prices into main, then rebase soup onto it: stops at the menu conflict."""
    repo = scenario(learner)
    git(repo, "switch", "-q", "main")
    git(repo, "merge", "-q", "--no-ff", "--no-edit", "prices")
    git(repo, "switch", "-q", "soup")
    git(repo, "-c", "merge.conflictStyle=merge", "rebase", "-q", "main", check=False)
    assert (repo / ".git/rebase-merge").exists() and "<<<<<<<" in (repo / "menu.md").read_text(), "no conflict"
    return repo


def continue_rebase(learner: Path, *files: str) -> None:
    repo = scenario(learner)
    git(repo, "add", *files)
    rebase_continue(learner)


def task1(learner: Path) -> None:
    """Rebase soup onto main (no conflict)."""
    repo = scenario(learner)
    git(repo, "switch", "-q", "soup")
    git(repo, "rebase", "-q", "main")
    bundle(learner)


def task2(learner: Path) -> None:
    """Squash "fix typo" into the recipe and "oops" into "menu"."""
    rebase_i(learner, TIDY)
    bundle(learner)


def task3(learner: Path) -> None:
    """Reword "wip" and "menu"."""
    rebase_i(learner, REWORD, RENAMES)
    bundle(learner)


def task4(learner: Path) -> None:
    """Bring Ada's prices into main, rebase soup onto it, keep both changes."""
    repo = start_price_conflict(learner)
    resolve(repo / "menu.md", keep_both_changes)
    continue_rebase(learner, "menu.md")
    bundle(learner)


def solve(learner: Path) -> None:
    """Tasks 1-4 (the required ones), with the bundle."""
    task1(learner)
    task2(learner)
    task3(learner)
    task4(learner)


def task5(learner: Path) -> None:
    """Optional task 5, after solve(): copy the wifi commit to its own branch, drop it from soup."""
    repo = scenario(learner)
    wifi = own_commit(learner, "Add the wifi details")
    git(repo, "switch", "-q", "-c", "wifi", "main")
    git(repo, "cherry-pick", wifi)
    rebase_i(learner, DROP_WIFI)
    bundle(learner)
