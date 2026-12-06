"""Reference solution for git-conflicts: merge Bo's branches into main in the practice repo."""

from pathlib import Path

from helpers import git

COMBINED = "Fry the onion for 5 minutes. Add the beans, tomatoes and chilli, then simmer for 30 minutes."


def scenario(learner: Path) -> Path:
    return learner / ".scenarios/git-conflicts"


def bundle(learner: Path) -> None:
    git(scenario(learner), "bundle", "create", "-q", "../../work/git-conflicts/answer.bundle", "main")


def merge(learner: Path, branch: str) -> None:
    """Start a merge that is expected to stop at a conflict."""
    repo = scenario(learner)
    git(repo, "-c", "merge.conflictStyle=merge", "merge", branch, check=False)
    assert git(repo, "rev-parse", "--verify", "-q", "MERGE_HEAD", check=False).strip(), f"{branch}: no conflict"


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


def finish(learner: Path, *files: str) -> None:
    repo = scenario(learner)
    git(repo, "add", *files)
    git(repo, "commit", "-q", "--no-edit")


def keep_theirs(ours, theirs):
    return theirs


def keep_both(ours, theirs):
    return ours + theirs


def task1(learner: Path) -> None:
    """Merge spicy and keep Bo's chilli line."""
    merge(learner, "spicy")
    resolve(scenario(learner) / "chilli.md", keep_theirs)
    finish(learner, "chilli.md")
    bundle(learner)


def task2(learner: Path) -> None:
    """Merge sides and keep both serving lines."""
    merge(learner, "sides")
    resolve(scenario(learner) / "chilli.md", keep_both)
    finish(learner, "chilli.md")
    bundle(learner)


def task3(learner: Path) -> None:
    """Merge party: Bo's "Serves 12." in chilli.md, both items in shopping.md (after a practice abort)."""
    repo = scenario(learner)
    merge(learner, "party")
    git(repo, "merge", "--abort")
    merge(learner, "party")
    resolve(repo / "chilli.md", keep_theirs)
    resolve(repo / "shopping.md", keep_both)
    finish(learner, "chilli.md", "shopping.md")
    bundle(learner)


def solve(learner: Path) -> None:
    """Tasks 1-3 (the required ones), with the bundle."""
    task1(learner)
    task2(learner)
    task3(learner)


def task4(learner: Path) -> None:
    """Optional task 4, after solve(): merge timings and combine both edits into one line."""
    merge(learner, "timings")
    resolve(scenario(learner) / "chilli.md", lambda ours, theirs: [COMBINED])
    finish(learner, "chilli.md")
    bundle(learner)
