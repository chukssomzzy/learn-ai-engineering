"""Choose what goes in a commit"""

from course.testing import expect, git
from journal_checks import (
    GITIGNORE,
    JOURNAL,
    files_changed,
    good_journal_commits,
    is_ancestor,
    journal_report,
)

OPTIONAL = False


def gitignore_only_commit() -> str | None:
    """The first commit after your first journal entry that changed only the .gitignore."""
    good = good_journal_commits()
    if not good:
        return None
    first = good[0][0]
    out = git("rev-list", "--reverse", f"{first}..HEAD", "--", GITIGNORE, check=False)
    for sha in out.split():
        if files_changed(sha) == [GITIGNORE]:
            return sha
    return None


def test_commit_with_only_the_gitignore():
    """a commit that changes only .gitignore"""
    good = good_journal_commits()
    expect(
        good,
        "This task comes after your first journal entry. Do Task 2 first.",
        see="lesson.md#task-2-commit-your-first-journal-entry",
    )
    if gitignore_only_commit():
        return
    first = good[0][0]
    out = git("rev-list", "--reverse", f"{first}..HEAD", "--", GITIGNORE, check=False)
    lines = []
    for sha in out.split():
        others = [f.removeprefix("work/git-commits/") for f in files_changed(sha) if f != GITIGNORE]
        subject = git("log", "-1", "--format=%s", sha).strip()
        also = f"also changed {', '.join(others)}" if others else "a merge or combined commit"
        lines.append(f"  ✗ {sha[:7]} {subject}  ({also})")
    found = (
        "Your commits that changed .gitignore after your first entry:\n" + "\n".join(lines)
        if lines else "None of your commits since your first entry changed .gitignore."
    )
    expect(
        False,
        "I need a commit that changes ONLY work/git-commits/.gitignore, made after your first journal "
        f"entry. {found}\n"
        "Edit .gitignore and journal.md, then stage just the .gitignore with "
        f"`git add {GITIGNORE}` (not `git add -A`), check `git status`, and commit. "
        "Commits marked ✗ are fine: just make a new one.",
        see="lesson.md#task-4-choose-what-goes-in-a-commit",
    )


def test_held_back_entry_committed_after():
    """the entry you held back is committed in its own commit afterwards"""
    split = gitignore_only_commit()
    expect(
        split,
        "First make the commit that changes only .gitignore (the check above).",
        see="lesson.md#task-4-choose-what-goes-in-a-commit",
    )
    later = [sha for sha, _ in good_journal_commits() if sha != split and is_ancestor(split, sha)]
    expect(
        later,
        f"You committed the .gitignore on its own. Now commit the journal entry you held back: "
        f"`git add {JOURNAL}`, then `git commit -m \"journal: add day 4\"`. Your journal's commits:\n"
        + journal_report(),
        see="lesson.md#task-4-choose-what-goes-in-a-commit",
    )
