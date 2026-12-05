from pathlib import Path

from helpers import git


def lost_commit(scenario: Path, subject: str = "Add secret sauce") -> str:
    reflog = git(scenario, "log", "-g", "--format=%H %gs")
    return next(line.split()[0] for line in reflog.splitlines() if subject in line)


def bundle(learner: Path) -> None:
    git(learner / ".scenarios/git-undo", "bundle", "create", "-q", "../../work/git-undo/answer.bundle", "main")


def solve(learner: Path) -> None:
    scenario = learner / ".scenarios/git-undo"
    git(scenario, "cherry-pick", lost_commit(scenario))
    bundle(learner)
