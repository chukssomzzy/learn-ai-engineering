"""Three entries, one commit each"""

from course.testing import expect, git
from journal_checks import JOURNAL, entries, good_journal_commits, journal_report, unsaved_journal_hint

OPTIONAL = False
NEEDED = 3


def test_journal_has_three_entries():
    """the committed journal has at least 3 entries"""
    saved = git("show", f"HEAD:{JOURNAL}", check=False)
    expect(saved, f"{JOURNAL} isn't committed yet. Do Task 1 first.", see="lesson.md#task-1-ignore-temporary-files")
    found = entries(saved)
    expect(
        len(found) >= NEEDED,
        f"Your committed journal has {len(found)} entr{'y' if len(found) == 1 else 'ies'}; it needs {NEEDED}. "
        "Each entry starts with a heading line like `## Day 1` (two # signs, a space, then a title). "
        "Saved but not committed doesn't count." + unsaved_journal_hint(),
        see="lesson.md#task-3-three-entries-one-commit-each",
    )


def test_one_commit_per_entry():
    """3 'journal: ' commits that each add exactly one entry"""
    good = good_journal_commits()
    expect(
        len(good) >= NEEDED,
        f"You need {NEEDED} commits whose message starts with `journal: ` and that each add exactly "
        f"one entry. You have {len(good)}. Your journal's commits:\n" + journal_report()
        + "\nAdd more entries, one per commit. Earlier commits marked ✗ or · are fine: you don't need to fix them.",
        see="lesson.md#good-commit-messages",
    )
