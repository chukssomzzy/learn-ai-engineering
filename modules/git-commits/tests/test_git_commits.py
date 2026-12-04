import re

from course.testing import expect, git, git_ok

DIR = "work/git-commits"
JOURNAL = f"{DIR}/journal.md"


def strip_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)


def entries(text: str) -> list[str]:
    return [line for line in strip_comments(text).splitlines() if re.match(r"##\s+\S", line)]


def journal_commits() -> list[tuple[str, str]]:
    """(hash, subject) of every commit that changed the journal, oldest first."""
    out = git("log", "--reverse", "--format=%H%x09%s", "--", JOURNAL)
    return [tuple(line.split("\t", 1)) for line in out.splitlines() if "\t" in line]


def test_tmp_files_are_ignored():
    """a committed .gitignore ignores .tmp files"""
    committed = git("ls-files", f"{DIR}/.gitignore").strip()
    expect(
        committed,
        f"There's no committed {DIR}/.gitignore yet. Create it, then commit it.",
        see="lesson.md#ignoring-files-gitignore",
    )
    expect(
        git_ok("check-ignore", "-q", f"{DIR}/anything.tmp"),
        f"Your {DIR}/.gitignore doesn't ignore .tmp files yet. Add a pattern that matches "
        "every file ending in .tmp.",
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


def test_journal_has_three_entries():
    """the committed journal has at least 3 entries"""
    saved = git("show", f"HEAD:{JOURNAL}", check=False)
    expect(saved, f"{JOURNAL} isn't committed yet.", see="lesson.md#making-a-commit")
    found = entries(saved)
    expect(
        len(found) >= 3,
        f"Your committed journal has {len(found)} entr{'y' if len(found) == 1 else 'ies'}; it needs 3. "
        "Each entry starts with a line like `## Day 1`. (Saved but not committed doesn't count.)",
        see="lesson.md#your-project",
    )


def test_three_journal_commits():
    """at least 3 commits with messages starting 'journal: '"""
    subjects = [s for _, s in journal_commits()]
    good = [s for s in subjects if re.match(r"journal: \S", s)]
    expect(
        len(good) >= 3,
        f"Only {len(good)} commit(s) that changed the journal start with `journal: `. Found:\n"
        + ("\n".join(f"  - {s}" for s in subjects) or "  (none)"),
        see="lesson.md#good-commit-messages",
    )


def test_one_entry_per_commit():
    """each 'journal:' commit adds exactly one entry"""
    for sha, subject in journal_commits():
        if not subject.startswith("journal:"):
            continue
        diff = git("show", "--format=", "--unified=0", sha, "--", JOURNAL)
        added = [line[1:] for line in diff.splitlines() if line.startswith("+") and not line.startswith("+++")]
        count = len(entries("\n".join(added)))
        expect(
            count == 1,
            f"Commit {sha[:7]} \"{subject}\" adds {count} entries. Each journal commit should add exactly one.",
            see="lesson.md#good-commit-messages",
        )
