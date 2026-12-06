"""Commit your first journal entry"""

from course.testing import expect
from journal_checks import good_journal_commits, journal_report, unsaved_journal_hint

OPTIONAL = False


def test_first_entry_in_its_own_commit():
    """a 'journal: ' commit that adds exactly one entry"""
    expect(
        good_journal_commits(),
        "I can't find your first journal entry yet. Write one entry at the end of "
        "work/git-commits/journal.md (a heading line like `## Day 1` and a sentence), then commit "
        "just that, with a message that starts exactly `journal: ` (lowercase `journal`, a colon, "
        "then a space: `Journal:` or `journal:add` don't count). Your journal's commits so far:\n"
        + journal_report()
        + "\nEarlier commits are fine as they are: you don't need to fix them. Commits marked · (like your "
        "Task 1 commit) aren't entries. If one is marked ✗, just make a new commit that adds one entry."
        + unsaved_journal_hint(),
        see="lesson.md#task-2-commit-your-first-journal-entry",
    )
