from pathlib import Path

from helpers import commit_all, git

JOURNAL = "work/git-commits/journal.md"
GITIGNORE = "work/git-commits/.gitignore"


def add_entry(learner: Path, day: int) -> None:
    journal = learner / JOURNAL
    journal.write_text(journal.read_text() + f"\n## Day {day}\nLearned thing {day}.\n")


def solve(learner: Path) -> None:
    """Complete every required task: ignore, first entry, three entries, selective commit."""
    d = learner / "work/git-commits"
    # Task 1
    (d / ".gitignore").write_text("*.tmp\n")
    commit_all(learner, "git-commits: start the module")
    solve_from_task2(learner)


def solve_from_task2(learner: Path) -> None:
    """Tasks 2-4, once Task 1's .gitignore is committed."""
    d = learner / "work/git-commits"
    # Tasks 2 and 3
    for day in (1, 2, 3):
        add_entry(learner, day)
        commit_all(learner, f"journal: add day {day}")
    # Task 4: both files edited, only .gitignore staged
    add_entry(learner, 4)
    (d / ".gitignore").write_text("# Scratch files from experiments\n*.tmp\n")
    git(learner, "add", GITIGNORE)
    git(learner, "commit", "-q", "-m", "git-commits: explain the ignore rule")
    git(learner, "add", JOURNAL)
    git(learner, "commit", "-q", "-m", "journal: add day 4")


def solve_detective(learner: Path) -> None:
    """Optional Task 5: name the commit that added the second entry."""
    out = git(learner, "log", "--format=%h %s", "--", JOURNAL)
    sha = next(line.split()[0] for line in out.splitlines() if line.endswith("journal: add day 2"))
    (learner / "work/git-commits/detective.txt").write_text(sha + "\n")
    commit_all(learner, "git-commits: find the day 2 commit")
