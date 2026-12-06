from pathlib import Path

from helpers import commit_all, course


def solve(learner: Path) -> None:
    # Task 1: link the course to the repo, and commit.
    course(learner, "init", "--repo", "ada/my-course")
    commit_all(learner, "Link the course to my repo")
    # Task 2: fill in every blank, and commit.
    hello = learner / "work/workspace/hello.md"
    hello.write_text(hello.read_text().replace("___", "something"))
    commit_all(learner, "Say hello")


def add_goals(learner: Path) -> None:
    """Task 3 (optional): a My goals section, in its own commit."""
    hello = learner / "work/workspace/hello.md"
    hello.write_text(hello.read_text() + "\n## My goals\n\n- Build a chatbot\n")
    commit_all(learner, "Add my goals")
