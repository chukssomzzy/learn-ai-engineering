"""Choose what goes in a commit"""

from course.testing import expect, fail, git, git_ok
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
    if not lines:
        fail(
            "I need a commit that changes ONLY work/git-commits/.gitignore, made after your first journal "
            "entry. None of your commits since your first entry changed .gitignore.\n"
            "Edit .gitignore and journal.md, then stage just the .gitignore with "
            f"`git add {GITIGNORE}` (not `git add -A`), check `git status`, and commit. If `git status` "
            f"shows journal.md staged too, unstage it with `git restore --staged {JOURNAL}`.",
            see="lesson.md#task-4-choose-what-goes-in-a-commit",
        )
    if git_ok("diff", "--quiet", "HEAD", "--", JOURNAL):
        step4 = (
            "  4. Then write one more entry at the end of journal.md (e.g. `## Day 5`), and commit it on its "
            f"own: `git add {JOURNAL}`, then `git commit -m \"journal: add day 5\"`."
        )
    else:
        step4 = (
            "  4. Then commit the entry that's waiting in journal.md on its own: "
            f"`git add {JOURNAL}`, then `git commit -m \"journal: add day 5\"`."
        )
    fail(
        "I need a commit that changes ONLY work/git-commits/.gitignore, made after your first journal "
        "entry. Your commits that changed .gitignore after your first entry:\n" + "\n".join(lines) + "\n"
        "That's fine: you don't need to undo anything. Fix it with two new commits:\n"
        "  1. Add another comment line to .gitignore (e.g. `# Ignore editor leftovers`) and save.\n"
        f"  2. Stage only that file: `git add {GITIGNORE}`. Run `git status`: only .gitignore should be "
        f"under \"Changes to be committed\". If journal.md is there too, run `git restore --staged {JOURNAL}`.\n"
        "  3. Commit it: `git commit -m \"git-commits: explain the ignore rule\"`.\n"
        + step4,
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
    if later:
        return
    subject = git("log", "-1", "--format=%s", split).strip()
    after = (
        f"I need a `journal: ` commit that adds one entry AFTER your .gitignore-only commit "
        f"({split[:7]} {subject}). "
    )
    if git_ok("diff", "--quiet", "HEAD", "--", JOURNAL):
        # Nothing waiting in the journal: the held-back entry is already committed (with the
        # .gitignore, or before it), so committing "it" again would say "nothing to commit".
        how = (
            "Your journal has no uncommitted changes, so your Day 4 entry is already committed "
            "(before the .gitignore commit, or together with it). That's fine: write one more entry "
            f"at the end of journal.md (e.g. `## Day 5`), save, then `git add {JOURNAL}` and "
            "`git commit -m \"journal: add day 5\"`."
        )
    else:
        how = (
            "Your journal has changes that aren't committed yet: that's the entry you held back. "
            f"Commit it on its own: `git add {JOURNAL}`, then `git commit -m \"journal: add day 4\"`."
        )
    fail(
        after + how + " Your journal's commits:\n" + journal_report()
        + "\nCommits marked ✗ or · don't need fixing: just add the new commit.",
        see="lesson.md#task-4-choose-what-goes-in-a-commit",
    )
