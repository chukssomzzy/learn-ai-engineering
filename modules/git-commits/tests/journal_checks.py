"""Shared helpers for the git-commits task checks (not a test file itself)."""

import re

from course.testing import git, git_ok

DIR = "work/git-commits"
JOURNAL = f"{DIR}/journal.md"
GITIGNORE = f"{DIR}/.gitignore"


def strip_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)


def entries(text: str) -> list[str]:
    """Lines that start an entry: a heading like `## Day 1` (comments ignored)."""
    return [line.strip() for line in strip_comments(text).splitlines() if re.match(r"##\s+\S", line)]


def journal_at(rev: str) -> str:
    """The journal as it was in commit `rev` ("" if it didn't exist there)."""
    if not git_ok("rev-parse", "-q", "--verify", f"{rev}^{{commit}}"):
        return ""
    return git("show", f"{rev}:{JOURNAL}", check=False)


def entries_added(sha: str) -> int:
    """How many entry headings one commit added to the journal."""
    return len(entries(journal_at(sha))) - len(entries(journal_at(f"{sha}~1")))


def journal_commits() -> list[tuple[str, str]]:
    """(hash, subject) of every commit that changed the journal, oldest first."""
    if not git_ok("rev-parse", "-q", "--verify", "HEAD"):
        return []
    out = git("log", "--reverse", "--format=%H%x09%s", "--", JOURNAL, check=False)
    return [tuple(line.split("\t", 1)) for line in out.splitlines() if "\t" in line]


def is_labelled(subject: str) -> bool:
    return bool(re.match(r"journal: \S", subject))


def good_journal_commits() -> list[tuple[str, str]]:
    """Commits whose message starts `journal: ` and that add exactly one entry, oldest first."""
    return [(sha, subj) for sha, subj in journal_commits() if is_labelled(subj) and entries_added(sha) == 1]


def label_problem(subject: str) -> str:
    """Why a message isn't a `journal: ` label, naming the common slips."""
    m = re.match(r"(journal)\s*:(\s*)", subject, flags=re.IGNORECASE)
    if not m:
        return "message doesn't start with `journal: `"
    slips = []
    if m.group(1) != "journal":
        slips.append(f"`{m.group(1)}` must be all lowercase")
    if subject[m.end(1)] != ":":
        slips.append("no space before the colon")
    if m.group(2) != " ":
        slips.append("put exactly one space after the colon" if m.group(2) else "needs a space after the colon")
    if not slips:
        return "message doesn't start with `journal: `"
    return "message must start exactly `journal: `: " + ", ".join(slips)


def journal_report() -> str:
    """Every journal commit with ✓/✗ and the reason, for failure messages.

    Commits that were never meant to be entries (like Task 1's "git-commits: start the
    module") get a neutral · so a learner doesn't think they did something wrong.
    """
    good = good_journal_commits()
    lines = []
    for sha, subj in journal_commits():
        if (sha, subj) in good:
            lines.append(f"  ✓ {sha[:7]} {subj}")
            continue
        n = entries_added(sha)
        attempt = re.match(r"\s*journal", subj, flags=re.IGNORECASE)
        if not is_labelled(subj) and n == 0 and not attempt:
            lines.append(f"  · {sha[:7]} {subj}  (not an entry commit; that's fine)")
            continue
        if not is_labelled(subj):
            why = label_problem(subj)
        elif n <= 0:
            why = "adds no entry: an entry starts with a heading line like `## Day 1`"
        else:
            why = f"adds {n} entries, should add exactly 1"
        lines.append(f"  ✗ {sha[:7]} {subj}  ({why})")
    return "\n".join(lines) or "  (none yet)"


def unsaved_journal_hint() -> str:
    """A nudge if the journal has edits that aren't committed yet."""
    if git_ok("diff", "--quiet", "HEAD", "--", JOURNAL):
        return ""
    return (
        f"\nYour {JOURNAL} has changes that aren't committed yet. Saved isn't enough: "
        f"run `git add {JOURNAL}` and then `git commit -m \"journal: ...\"`."
    )


def is_ancestor(older: str, newer: str) -> bool:
    return git_ok("merge-base", "--is-ancestor", older, newer)


def files_changed(sha: str) -> list[str]:
    out = git("diff-tree", "--root", "--no-commit-id", "--name-only", "-r", sha, check=False)
    return [line for line in out.splitlines() if line]
