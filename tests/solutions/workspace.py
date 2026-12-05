from pathlib import Path

from helpers import commit_all, course


def solve(learner: Path) -> None:
    course(learner, "init", "--repo", "ada/my-course")
    hello = learner / "work/workspace/hello.md"
    hello.write_text(hello.read_text().replace("___", "something"))
    commit_all(learner, "Complete the workspace module")
