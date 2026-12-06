import subprocess
import sys
from pathlib import Path

from helpers import git

AREA = ".scenarios/git-remotes"


def me(learner: Path) -> Path:
    return learner / AREA / "me"


def teammate(learner: Path, step: str) -> str:
    """Run the generated teammate script, as the lesson does: `python ../teammate.py <step>`."""
    r = subprocess.run(
        [sys.executable, "../teammate.py", step], cwd=me(learner), capture_output=True, text=True
    )
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout


def bundle(learner: Path) -> None:
    git(me(learner), "bundle", "create", "-q", "../../../work/git-remotes/answer.bundle", "--all")


def append(path: Path, line: str) -> None:
    with path.open("a") as fh:
        fh.write(line + "\n")


def clone_and_push(learner: Path) -> None:
    """Task 1: clone shared.git into me, add a name to team.md, push, bundle."""
    git(learner / AREA, "clone", "-q", "shared.git", "me")
    append(me(learner) / "team.md", "- Ada")
    git(me(learner), "commit", "-qam", "Add me to the team")
    git(me(learner), "push", "-q")
    bundle(learner)


def pull_snacks(learner: Path) -> None:
    """Task 2: Sam pushes, you pull."""
    teammate(learner, "task2")
    git(me(learner), "pull", "-q")
    bundle(learner)


def commit_idea_and_get_rejected(learner: Path) -> None:
    """Task 3 up to the rejected push."""
    append(me(learner) / "ideas.md", "- A rota for watering the plant bot")
    git(me(learner), "commit", "-qam", "Add an idea")
    teammate(learner, "task3")
    r = subprocess.run(["git", "push"], cwd=me(learner), capture_output=True, text=True)
    assert r.returncode != 0 and "rejected" in r.stderr, r.stderr


def push_after_rejection(learner: Path) -> None:
    """Task 3: commit, Sam pushes, push is rejected, pull --rebase, push."""
    commit_idea_and_get_rejected(learner)
    git(me(learner), "pull", "-q", "--rebase")
    git(me(learner), "push", "-q")
    bundle(learner)


def solve(learner: Path) -> None:
    """Tasks 1-3 (the required ones)."""
    clone_and_push(learner)
    pull_snacks(learner)
    push_after_rejection(learner)


def switch_to_sams_branch(learner: Path) -> None:
    """Task 4 steps 4-5 (practice, not checked): Sam pushes party-games, you fetch and switch to it."""
    teammate(learner, "task4")
    git(me(learner), "fetch", "-q")
    r = subprocess.run(["git", "switch", "origin/party-games"], cwd=me(learner), capture_output=True, text=True)
    assert r.returncode != 0 and "a branch is expected" in r.stderr, r.stderr
    git(me(learner), "switch", "-q", "party-games")
    upstream = git(me(learner), "rev-parse", "--abbrev-ref", "party-games@{upstream}").strip()
    assert upstream == "origin/party-games", upstream


def share_branch(learner: Path) -> None:
    """Optional Task 4, after solve()."""
    git(me(learner), "switch", "-q", "-c", "party-plan")
    (me(learner) / "party.md").write_text("# Party plan\n- Friday after the demo\n")
    git(me(learner), "add", "party.md")
    git(me(learner), "commit", "-qm", "Start the party plan")
    git(me(learner), "push", "-q", "-u", "origin", "party-plan")
    switch_to_sams_branch(learner)
    bundle(learner)
