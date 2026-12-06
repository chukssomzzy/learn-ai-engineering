"""git-commits: the module's checks, driven through the CLI."""

from helpers import commit_all, course, git, start
from solutions import git_commits
from solutions.git_commits import GITIGNORE, JOURNAL, add_entry


def check(learner):
    return course(learner, "check", "git-commits")


def ticked(stdout: str, n: int) -> bool:
    return any(line.strip().startswith(f"✓ Task {n}") for line in stdout.splitlines())


def test_reference_solution_passes(learner):
    start(learner, "git-commits")
    git_commits.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert all(ticked(r.stdout, n) for n in (1, 2, 3, 4)), r.stdout
    assert not ticked(r.stdout, 5), r.stdout  # optional, not done, doesn't block


def test_fresh_start_fails_in_plain_english(learner):
    start(learner, "git-commits")
    r = check(learner)
    assert r.returncode == 1
    assert "Unexpected error" not in r.stdout, r.stdout
    assert "There's no committed work/git-commits/.gitignore" in r.stdout
    # Later tasks stay folded to one line until the task before them passes.
    assert "Task 2: Commit your first journal entry  (after the task above)" in r.stdout, r.stdout


def test_first_task_is_a_quick_win(learner):
    start(learner, "git-commits")
    (learner / GITIGNORE).write_text("*.tmp\n")
    commit_all(learner, "git-commits: start the module")
    r = check(learner)
    assert ticked(r.stdout, 1) and not ticked(r.stdout, 2), r.stdout
    assert "Unexpected error" not in r.stdout, r.stdout


def test_committed_tmp_file_is_caught_and_fixable(learner):
    start(learner, "git-commits")
    commit_all(learner, "Start git-commits")  # beginner mistake: scratch.tmp committed
    r = check(learner)
    assert r.returncode == 1 and "git rm --cached work/git-commits/scratch.tmp" in r.stdout

    (learner / GITIGNORE).write_text("*.tmp\n")
    git(learner, "rm", "-q", "--cached", "work/git-commits/scratch.tmp")
    commit_all(learner, "Ignore tmp files")
    assert ticked(check(learner).stdout, 1)
    git_commits.solve_from_task2(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout


def test_uncommitted_gitignore_edit_is_explained(learner):
    start(learner, "git-commits")
    (learner / GITIGNORE).write_text("# nothing yet\n")
    commit_all(learner, "git-commits: start the module")
    (learner / GITIGNORE).write_text("*.tmp\n")  # saved, not committed
    r = check(learner)
    assert "since your last commit" in r.stdout, r.stdout


def test_entry_without_journal_prefix_is_explained(learner):
    start(learner, "git-commits")
    (learner / GITIGNORE).write_text("*.tmp\n")
    commit_all(learner, "git-commits: start the module")
    add_entry(learner, 1)
    commit_all(learner, "add day 1")
    r = check(learner)
    assert "message doesn't start with `journal: `" in r.stdout, r.stdout


def test_saved_but_uncommitted_entry_is_explained(learner):
    start(learner, "git-commits")
    (learner / GITIGNORE).write_text("*.tmp\n")
    commit_all(learner, "git-commits: start the module")
    add_entry(learner, 1)
    r = check(learner)
    assert "has changes that aren't committed yet" in r.stdout, r.stdout


def test_two_entries_in_one_commit_is_explained_and_recoverable(learner):
    start(learner, "git-commits")
    (learner / GITIGNORE).write_text("*.tmp\n")
    commit_all(learner, "git-commits: start")
    journal = learner / JOURNAL
    journal.write_text(journal.read_text() + "\n## Day 1\na\n\n## Day 2\nb\n")
    commit_all(learner, "journal: two at once")
    for day in (3, 4):
        add_entry(learner, day)
        commit_all(learner, f"journal: day {day}")
    r = check(learner)
    assert r.returncode == 1 and "adds 2 entries, should add exactly 1" in r.stdout, r.stdout
    assert ticked(r.stdout, 2), r.stdout  # day 3 is a good first entry commit

    add_entry(learner, 5)
    commit_all(learner, "journal: day 5")
    r = check(learner)
    assert ticked(r.stdout, 3), r.stdout


def test_gitignore_committed_with_journal_is_explained_and_recoverable(learner):
    start(learner, "git-commits")
    (learner / GITIGNORE).write_text("*.tmp\n")
    commit_all(learner, "git-commits: start the module")
    for day in (1, 2, 3):
        add_entry(learner, day)
        commit_all(learner, f"journal: add day {day}")
    # beginner mistake: git add -A takes both files into one commit
    add_entry(learner, 4)
    (learner / GITIGNORE).write_text("# Scratch files\n*.tmp\n")
    commit_all(learner, "journal: add day 4")
    r = check(learner)
    assert r.returncode == 1
    assert "ONLY work/git-commits/.gitignore" in r.stdout and "also changed journal.md" in r.stdout, r.stdout

    # recover: another .gitignore edit staged on its own, then a journal entry
    add_entry(learner, 5)
    (learner / GITIGNORE).write_text("# Scratch files from experiments\n*.tmp\n")
    git(learner, "add", GITIGNORE)
    git(learner, "commit", "-q", "-m", "git-commits: explain the ignore rule")
    r = check(learner)
    assert "that's the entry you held back" in r.stdout, r.stdout
    git(learner, "add", JOURNAL)
    git(learner, "commit", "-q", "-m", "journal: add day 5")
    r = check(learner)
    assert r.returncode == 0, r.stdout



def do_tasks_1_to_3(learner):
    (learner / GITIGNORE).write_text("*.tmp\n")
    commit_all(learner, "git-commits: start the module")
    for day in (1, 2, 3):
        add_entry(learner, day)
        commit_all(learner, f"journal: add day {day}")


def test_combined_commit_recovers_with_new_commits_only(learner):
    """Eval finding: .gitignore + entry committed together used to dead-end in Task 4."""
    start(learner, "git-commits")
    do_tasks_1_to_3(learner)
    # beginner mistake: git add -A takes both files into the .gitignore commit
    add_entry(learner, 4)
    (learner / GITIGNORE).write_text("# Scratch files from experiments\n*.tmp\n")
    commit_all(learner, "git-commits: explain the ignore rule")
    r = check(learner)
    assert r.returncode == 1 and "also changed journal.md" in r.stdout, r.stdout
    assert "you don't need to undo anything" in r.stdout, r.stdout
    assert "git restore --staged work/git-commits/journal.md" in r.stdout, r.stdout
    assert "`## Day 5`" in r.stdout, r.stdout

    # follow the message: another comment line, committed on its own
    (learner / GITIGNORE).write_text("# Scratch files from experiments\n# Ignore editor leftovers\n*.tmp\n")
    git(learner, "add", GITIGNORE)
    git(learner, "commit", "-q", "-m", "git-commits: explain the ignore rule again")
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "✓ a commit that changes only .gitignore" in r.stdout, r.stdout
    # Day 4 is already committed: the message must not send the learner to "nothing to commit"
    assert "already committed" in r.stdout and "`## Day 5`" in r.stdout, r.stdout
    assert "journal: add day 4" not in r.stdout.split("already committed")[1].split("\n")[0], r.stdout

    # then one more entry, committed on its own
    add_entry(learner, 5)
    git(learner, "add", JOURNAL)
    git(learner, "commit", "-q", "-m", "journal: add day 5")
    r = check(learner)
    assert r.returncode == 0 and ticked(r.stdout, 4), r.stdout


def test_entry_committed_before_gitignore_is_explained_and_recoverable(learner):
    start(learner, "git-commits")
    do_tasks_1_to_3(learner)
    add_entry(learner, 4)
    git(learner, "add", JOURNAL)
    git(learner, "commit", "-q", "-m", "journal: add day 4")
    (learner / GITIGNORE).write_text("# Scratch files from experiments\n*.tmp\n")
    git(learner, "add", GITIGNORE)
    git(learner, "commit", "-q", "-m", "git-commits: explain the ignore rule")
    r = check(learner)
    assert r.returncode == 1 and "already committed" in r.stdout and "`## Day 5`" in r.stdout, r.stdout
    add_entry(learner, 5)
    commit_all(learner, "journal: add day 5")
    r = check(learner)
    assert r.returncode == 0 and ticked(r.stdout, 4), r.stdout


def test_start_commit_is_neutral_and_message_slips_are_named(learner):
    """Eval finding: the lesson's own Task 1 commit was marked ✗, and `Journal:` got a generic reason."""
    start(learner, "git-commits")
    (learner / GITIGNORE).write_text("*.tmp\n")
    commit_all(learner, "git-commits: start the module")
    add_entry(learner, 1)
    commit_all(learner, "Journal: add day 1")
    add_entry(learner, 2)
    commit_all(learner, "journal:add day 2")
    r = check(learner)
    assert r.returncode == 1, r.stdout
    start_lines = [l.strip() for l in r.stdout.splitlines() if "git-commits: start the module" in l]
    assert start_lines and all(l.startswith("·") for l in start_lines), r.stdout
    day1 = next(l for l in r.stdout.splitlines() if "Journal: add day 1" in l)
    assert day1.strip().startswith("✗") and "`Journal` must be all lowercase" in day1, r.stdout
    day2 = next(l for l in r.stdout.splitlines() if "journal:add day 2" in l)
    assert "needs a space after the colon" in day2, r.stdout
    assert "Earlier commits are fine as they are" in r.stdout, r.stdout

def test_detective_task_can_be_done(learner):
    start(learner, "git-commits")
    git_commits.solve(learner)
    git_commits.solve_detective(learner)
    r = check(learner)
    assert r.returncode == 0 and ticked(r.stdout, 5), r.stdout


def test_detective_accepts_a_pasted_log_line(learner):
    start(learner, "git-commits")
    git_commits.solve(learner)
    line = next(l for l in git(learner, "log", "--oneline", "--", JOURNAL).splitlines() if l.endswith("day 2"))
    (learner / "work/git-commits/detective.txt").write_text(line + "\n")
    commit_all(learner, "git-commits: detective")
    assert ticked(check(learner).stdout, 5)


def test_wrong_detective_hash_is_explained_and_does_not_block(learner):
    start(learner, "git-commits")
    git_commits.solve(learner)
    wrong = git(learner, "log", "-1", "--format=%h", "--grep", "journal: add day 3").strip()
    (learner / "work/git-commits/detective.txt").write_text(wrong + "\n")
    r = check(learner)
    assert r.returncode == 0 and "saved but not committed" in r.stdout, r.stdout
    commit_all(learner, "git-commits: detective")
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "Your second entry is `## Day 2`" in r.stdout and "didn't add it" in r.stdout, r.stdout
    (learner / "work/git-commits/detective.txt").write_text("not-a-hash\n")
    commit_all(learner, "git-commits: detective again")
    assert "should start with a commit hash" in check(learner).stdout
