from pathlib import Path

from helpers import commit_all


def solve(learner: Path) -> None:
    d = learner / "work/git-commits"
    (d / ".gitignore").write_text("*.tmp\n")
    commit_all(learner, "git-commits: start the module")
    journal = d / "journal.md"
    for day in (1, 2, 3):
        journal.write_text(journal.read_text() + f"\n## Day {day}\nLearned thing {day}.\n")
        commit_all(learner, f"journal: add day {day}")
