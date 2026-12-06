"""Find the commit that added an entry"""

import re

from course.testing import expect, git, git_ok, work_dir
from journal_checks import DIR, JOURNAL, entries, journal_at

OPTIONAL = True

DETECTIVE = f"{DIR}/detective.txt"


def test_detective_names_the_right_commit():
    """detective.txt names the commit that added your second entry"""
    saved = git("show", f"HEAD:{DETECTIVE}", check=False)
    committed = git_ok("cat-file", "-e", f"HEAD:{DETECTIVE}")
    expect(
        not committed or saved.strip(),
        f"Your committed {DETECTIVE} is empty. Paste the commit's hash into it, save, and commit again.",
        see="lesson.md#task-5-find-the-commit-that-added-an-entry",
    )
    if not committed:
        on_disk = (work_dir() / "detective.txt").is_file()
        expect(
            False,
            f"{DETECTIVE} is saved but not committed yet. Commit it." if on_disk
            else f"I can't find a committed {DETECTIVE} yet.",
            see="lesson.md#task-5-find-the-commit-that-added-an-entry",
        )
    words = saved.split()
    token = words[0] if words else ""
    expect(
        re.fullmatch(r"[0-9a-fA-F]{7,40}", token),
        f"{DETECTIVE} should start with a commit hash: at least 7 characters of 0-9 and a-f, like "
        f"`3f9a2c1`. It starts with {token!r}.",
        see="lesson.md#finding-the-commit-that-made-a-change",
    )
    sha = token.lower()
    expect(
        git_ok("rev-parse", "-q", "--verify", f"{sha}^{{commit}}") and git_ok("merge-base", "--is-ancestor", sha, "HEAD"),
        f"There's no commit {sha} in your history. Copy the hash from `git log --oneline -- {JOURNAL}`.",
        see="lesson.md#finding-the-commit-that-made-a-change",
    )
    heads = entries(journal_at("HEAD"))
    expect(len(heads) >= 2, "Your committed journal needs at least 2 entries first.",
           see="lesson.md#task-3-three-entries-one-commit-each")
    target = heads[1]
    subject = git("log", "-1", "--format=%s", sha).strip()
    added = entries(journal_at(sha)).count(target) > entries(journal_at(f"{sha}~1")).count(target)
    expect(
        added,
        f"Your second entry is `{target}`, but commit {sha[:7]} ({subject}) didn't add it. "
        f"Look at `git log --oneline -- {JOURNAL}`, then `git show <hash>` each candidate until you "
        f"see `+{target}` among the added lines.",
        see="lesson.md#finding-the-commit-that-made-a-change",
    )
