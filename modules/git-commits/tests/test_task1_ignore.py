"""Ignore temporary files"""

from course.testing import expect, git, git_ok
from journal_checks import DIR, GITIGNORE

OPTIONAL = False


def test_tmp_files_are_ignored():
    """a committed .gitignore ignores .tmp files"""
    expect(
        git("ls-files", GITIGNORE).strip(),
        f"There's no committed {GITIGNORE} yet. Create it with the line `*.tmp` in it, then commit it "
        "(Task 1 shows the commands).",
        see="lesson.md#task-1-ignore-temporary-files",
    )
    expect(
        git_ok("diff", "--quiet", "HEAD", "--", GITIGNORE),
        f"You've changed {GITIGNORE} since your last commit. Commit it, so the committed "
        "version is the one that counts.",
        see="lesson.md#making-a-commit",
    )
    expect(
        git_ok("check-ignore", "-q", f"{DIR}/anything.tmp"),
        f"Your {GITIGNORE} doesn't ignore .tmp files yet. It needs the pattern `*.tmp` on a "
        "line of its own (comments go on separate lines).",
        see="lesson.md#ignoring-files-gitignore",
    )


def test_no_tmp_file_is_committed():
    """no .tmp file is committed"""
    tracked = [f for f in git("ls-files", DIR).splitlines() if f.endswith(".tmp")]
    expect(
        not tracked,
        f"{', '.join(tracked)} is committed, but .tmp files shouldn't be. Stop tracking it with:\n"
        f"  git rm --cached {tracked[0] if tracked else ''}\nthen commit.",
        see="lesson.md#ignoring-files-gitignore",
    )
