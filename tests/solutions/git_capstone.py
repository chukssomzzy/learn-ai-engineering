"""Reference solution for git-capstone: the lesson's steps, in the learner's clone `me`."""

import subprocess
import sys
from pathlib import Path

from helpers import git

AREA = ".scenarios/git-capstone"

PANCAKES = """\
# Pancakes

Serves 4.

## Ingredients

- 100 g of flour
- 2 eggs
- 300 ml of milk

## Method

Whisk everything into a smooth batter, then fry thin pancakes in a hot pan.
"""

LEMONADE_LINE = "- [Lemonade](recipes/lemonade.md)"
PANCAKES_LINE = "- [Pancakes](recipes/pancakes.md)"
SOUP_LINE = "- [Tomato soup](recipes/tomato-soup.md)"


def me(learner: Path) -> Path:
    return learner / AREA / "me"


def team(learner: Path, step: str, check: bool = True) -> subprocess.CompletedProcess:
    """Run the generated teammate script, as the lesson does: `python ../team.py <step>`."""
    r = subprocess.run([sys.executable, "../team.py", step], cwd=me(learner), capture_output=True, text=True)
    if check:
        assert r.returncode == 0, r.stdout + r.stderr
    return r


def bundle(learner: Path) -> None:
    git(me(learner), "bundle", "create", "-q", "../../../work/git-capstone/answer.bundle", "--all")


def append(path: Path, line: str) -> None:
    with path.open("a") as fh:
        fh.write(line + "\n")


def edit(path: Path, old: str, new: str) -> None:
    text = path.read_text()
    assert old in text, f"{old!r} not in {path}"
    path.write_text(text.replace(old, new, 1))


def merge_branch(learner: Path, branch: str) -> None:
    git(me(learner), "switch", "-q", "main")
    git(me(learner), "merge", "-q", "--no-ff", "--no-edit", branch)


def push_rejected(learner: Path) -> str:
    r = subprocess.run(["git", "push"], cwd=me(learner), capture_output=True, text=True)
    assert r.returncode != 0 and "rejected" in r.stderr, r.stderr
    return r.stderr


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


def alphabetical(ours, theirs):
    return sorted(ours + theirs, key=str.lower)


# --------------------------------------------------------------------------- the tasks


def task1(learner: Path) -> None:
    """Clone, add yourself to TEAM.md on a branch, merge it with a merge commit, push."""
    git(learner / AREA, "clone", "-q", "shared.git", "me")
    git(me(learner), "switch", "-q", "-c", "join-the-team")
    append(me(learner) / "TEAM.md", "- Ada: new cook")
    git(me(learner), "commit", "-qam", "Add me to the team")
    merge_branch(learner, "join-the-team")
    git(me(learner), "push", "-q")
    bundle(learner)


def task2_until_rejected(learner: Path) -> None:
    """Task 2 up to the rejected push: pancakes merged locally, Sam ships the lemonade."""
    git(me(learner), "switch", "-q", "-c", "add-pancakes")
    (me(learner) / "recipes" / "pancakes.md").write_text(PANCAKES)
    git(me(learner), "add", "recipes/pancakes.md")
    git(me(learner), "commit", "-qm", "Add the pancakes recipe")
    merge_branch(learner, "add-pancakes")
    team(learner, "task2")
    push_rejected(learner)


def task2(learner: Path) -> None:
    """Rejected, then a merge pull (keeps your merge commit), then push."""
    task2_until_rejected(learner)
    git(me(learner), "pull", "-q", "--no-rebase", "--no-edit")
    git(me(learner), "push", "-q")
    bundle(learner)


def task3_until_conflict(learner: Path) -> None:
    """List the pancakes on a branch, Priya lists the lemonade, pull, merge: conflict."""
    repo = me(learner)
    git(repo, "switch", "-q", "main")
    git(repo, "pull", "-q", "--no-rebase", "--no-edit")
    git(repo, "switch", "-q", "-c", "list-pancakes")
    edit(repo / "index.md", SOUP_LINE, f"{PANCAKES_LINE}\n{SOUP_LINE}")
    git(repo, "commit", "-qam", "List the pancakes on the home page")
    team(learner, "task3")
    git(repo, "switch", "-q", "main")
    git(repo, "pull", "-q", "--no-rebase", "--no-edit")
    git(repo, "-c", "merge.conflictStyle=merge", "merge", "--no-ff", "--no-edit", "list-pancakes", check=False)
    assert git(repo, "rev-parse", "--verify", "-q", "MERGE_HEAD", check=False).strip(), "no conflict"


def task3(learner: Path) -> None:
    """Resolve: keep both lines, in alphabetical order. Push."""
    task3_until_conflict(learner)
    repo = me(learner)
    resolve(repo / "index.md", alphabetical)
    git(repo, "add", "index.md")
    git(repo, "commit", "-q", "--no-edit")
    git(repo, "push", "-q")
    bundle(learner)


def task4(learner: Path) -> None:
    """Sam pushes add-smoothie; switch to it, fix it with a commit, merge it with a merge commit, push."""
    repo = me(learner)
    team(learner, "task4")
    git(repo, "fetch", "-q")
    git(repo, "switch", "-q", "add-smoothie")
    edit(repo / "recipes" / "smoothie.md", "blend for 30 minutes", "blend for 30 seconds")
    git(repo, "commit", "-qam", "Blend the smoothie for 30 seconds")
    git(repo, "push", "-q")
    git(repo, "switch", "-q", "main")
    git(repo, "pull", "-q", "--no-rebase", "--no-edit")
    merge_branch(learner, "add-smoothie")
    git(repo, "push", "-q")
    bundle(learner)


def solve(learner: Path) -> None:
    """Tasks 1-4 (the required ones), with the bundle."""
    task1(learner)
    task2(learner)
    task3(learner)
    task4(learner)


def task5(learner: Path) -> None:
    """Optional Task 5, after solve(): tag main as v1.0 and push the tag."""
    repo = me(learner)
    git(repo, "switch", "-q", "main")
    git(repo, "tag", "v1.0")
    git(repo, "push", "-q", "origin", "v1.0")
    bundle(learner)
