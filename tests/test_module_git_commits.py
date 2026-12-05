"""git-commits: the module's checks, driven through the CLI."""

from helpers import commit_all, course, git, start
from solutions import git_commits


def test_reference_solution_passes(learner):
    start(learner, "git-commits")
    git_commits.solve(learner)
    r = course(learner, "check", "git-commits")
    assert r.returncode == 0, r.stdout


def test_committed_tmp_file_is_caught_and_fixable(learner):
    start(learner, "git-commits")
    d = learner / "work/git-commits"
    commit_all(learner, "Start git-commits")  # beginner mistake: scratch.tmp committed
    r = course(learner, "check", "git-commits")
    assert r.returncode == 1 and "git rm --cached" in r.stdout

    (d / ".gitignore").write_text("*.tmp\n")
    git(learner, "rm", "-q", "--cached", "work/git-commits/scratch.tmp")
    commit_all(learner, "Ignore tmp files")
    journal = d / "journal.md"
    for day in (1, 2, 3):
        journal.write_text(journal.read_text() + f"\n## Day {day}\nLearned thing {day}.\n")
        commit_all(learner, f"journal: add day {day}")
    r = course(learner, "check", "git-commits")
    assert r.returncode == 0, r.stdout


def test_two_entries_in_one_commit_is_explained(learner):
    start(learner, "git-commits")
    d = learner / "work/git-commits"
    (d / ".gitignore").write_text("*.tmp\n")
    commit_all(learner, "Start")
    journal = d / "journal.md"
    journal.write_text(journal.read_text() + "\n## Day 1\na\n\n## Day 2\nb\n")
    commit_all(learner, "journal: two at once")
    for day in (3, 4):
        journal.write_text(journal.read_text() + f"\n## Day {day}\nx\n")
        commit_all(learner, f"journal: day {day}")
    r = course(learner, "check", "git-commits")
    assert r.returncode == 1 and "adds 2 entries" in r.stdout


def test_bad_journal_commit_is_recoverable(learner):
    start(learner, "git-commits")
    d = learner / "work/git-commits"
    (d / ".gitignore").write_text("*.tmp\n")
    commit_all(learner, "git-commits: start")
    journal = d / "journal.md"
    journal.write_text(journal.read_text() + "\n## Day 1\na\n\n## Day 2\nb\n")
    commit_all(learner, "journal: two at once")
    for day in (3, 4, 5):
        journal.write_text(journal.read_text() + f"\n## Day {day}\nx\n")
        commit_all(learner, f"journal: add day {day}")
    r = course(learner, "check", "git-commits")
    assert r.returncode == 0, r.stdout
