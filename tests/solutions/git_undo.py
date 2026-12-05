from pathlib import Path

from helpers import git

RECIPE_WITH_BOTH = (
    "# Tomato soup\n\n- 4 tomatoes\n- 1 onion\n- 1 litre of stock\n"
    "- 1 spoon of secret sauce (smoked paprika)\n- fresh basil leaves on top\n"
)


def lost_commit(scenario: Path, subject: str = "Add secret sauce") -> str:
    reflog = git(scenario, "log", "-g", "--format=%H %gs")
    return next(line.split()[0] for line in reflog.splitlines() if subject in line)


def bundle(learner: Path) -> None:
    git(learner / ".scenarios/git-undo", "bundle", "create", "-q", "../../work/git-undo/answer.bundle", "main")


def find_lost(learner: Path) -> None:
    """Task 1: the lost commit's short hash in lost.txt."""
    scenario = learner / ".scenarios/git-undo"
    (learner / "work/git-undo/lost.txt").write_text(lost_commit(scenario)[:7] + "\n")


def solve(learner: Path) -> None:
    """Tasks 1 and 2 (the required ones)."""
    scenario = learner / ".scenarios/git-undo"
    find_lost(learner)
    git(scenario, "cherry-pick", lost_commit(scenario))
    bundle(learner)


def rescue_garnish(learner: Path) -> None:
    """Optional task 3, after solve(): cherry-pick the garnish and solve the conflict."""
    scenario = learner / ".scenarios/git-undo"
    git(scenario, "cherry-pick", lost_commit(scenario, "Add a basil garnish"), check=False)
    assert "<<<<<<<" in (scenario / "recipe.md").read_text(), "expected a conflict"
    (scenario / "recipe.md").write_text(RECIPE_WITH_BOTH)
    git(scenario, "add", "recipe.md")
    git(scenario, "cherry-pick", "--continue", "--no-edit")
    bundle(learner)
