import re

from course.testing import expect, git, git_ok

DIR = "work/git-commits"
JOURNAL = f"{DIR}/journal.md"
NEEDED = 3


def strip_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)


def entries(text: str) -> list[str]:
    """Lines that start an entry: a heading like `## Day 1` (comments ignored)."""
    return [line for line in strip_comments(text).splitlines() if re.match(r"##\s+\S", line)]


def journal_commits() -> list[tuple[str, str]]:
    """(hash, subject) of every commit that changed the journal, oldest first."""
    out = git("log", "--reverse", "--format=%H%x09%s", "--", JOURNAL)
    return [tuple(line.split("\t", 1)) for line in out.splitlines() if "\t" in line]


def entries_added(sha: str) -> int:
    """How many entry headings one commit added to the journal."""
    before = git("show", f"{sha}~1:{JOURNAL}", check=False) if git_ok("rev-parse", "-q", "--verify", f"{sha}~1") else ""
    after = git("show", f"{sha}:{JOURNAL}", check=False)
    return len(entries(after)) - len(entries(before))


def test_tmp_files_are_ignored():
    """a committed .gitignore ignores .tmp files"""
    expect(
        git("ls-files", f"{DIR}/.gitignore").strip(),
        f"There's no committed {DIR}/.gitignore yet. Create it, then commit it.",
        see="lesson.md#ignoring-files-gitignore",
    )
    expect(
        git_ok("diff", "--quiet", "HEAD", "--", f"{DIR}/.gitignore"),
        f"You've changed {DIR}/.gitignore since your last commit. Commit it, so the committed "
        "version is the one that counts.",
        see="lesson.md#making-a-commit",
    )
    expect(
        git_ok("check-ignore", "-q", f"{DIR}/anything.tmp"),
        f"Your {DIR}/.gitignore doesn't ignore .tmp files yet. It needs the pattern `*.tmp` on a "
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


def test_journal_has_three_entries():
    """the committed journal has at least 3 entries"""
    saved = git("show", f"HEAD:{JOURNAL}", check=False)
    expect(saved, f"{JOURNAL} isn't committed yet.", see="lesson.md#making-a-commit")
    found = entries(saved)
    expect(
        len(found) >= NEEDED,
        f"Your committed journal has {len(found)} entr{'y' if len(found) == 1 else 'ies'}; it needs {NEEDED}. "
        "Each entry starts with a heading line like `## Day 1` (two # signs, a space, then a title). "
        "Saved but not committed doesn't count.",
        see="lesson.md#your-project",
    )


def test_one_commit_per_entry():
    """3 'journal: ' commits that each add exactly one entry"""
    commits = journal_commits()
    labelled = [(sha, subj) for sha, subj in commits if re.match(r"journal: \S", subj)]
    good = [(sha, subj) for sha, subj in labelled if entries_added(sha) == 1]
    if len(good) >= NEEDED:
        return
    lines = []
    for sha, subj in commits:
        n = entries_added(sha)
        status = "✓" if (sha, subj) in good else "✗"
        why = "" if status == "✓" else (
            "  (message doesn't start with `journal: `)" if (sha, subj) not in labelled
            else f"  (adds {n} entries, should add exactly 1)"
        )
        lines.append(f"  {status} {sha[:7]} {subj}{why}")
    expect(
        False,
        f"You need {NEEDED} commits whose message starts with `journal: ` and that each add exactly "
        f"one entry. You have {len(good)}. Your journal's commits:\n" + ("\n".join(lines) or "  (none)")
        + "\nAdd more entries, one per commit. Earlier commits that don't count are fine: you don't need to fix them.",
        see="lesson.md#good-commit-messages",
    )
