"""Read the branch graph"""

import re

from branch_checks import (
    CONTACT,
    GRAPH,
    current_branch,
    has_local_main,
    merges_touching,
    require_main,
    saved_on_disk,
    subject,
)
from course.testing import expect, fail, git, git_ok

OPTIONAL = True

HASH = re.compile(r"\b[0-9a-fA-F]{7,40}\b")


def test_graph_names_the_contact_merge():
    """graph.txt names the merge commit that brought in contact.md"""
    main = require_main()
    if not git_ok("cat-file", "-e", f"{main}:{GRAPH}"):
        here = current_branch()
        if git_ok("cat-file", "-e", f"HEAD:{GRAPH}") and has_local_main() and here and here != "main":
            fail(
                f"{GRAPH} is committed on your {here} branch, not on main. Merge it into main:\n"
                "  git switch main\n"
                f"  git merge --no-ff --no-edit {here}",
                see="lesson.md#merging-git-merge",
            )
        if saved_on_disk(GRAPH):
            fail(
                f"{GRAPH} is saved but not committed on main yet. On main:\n"
                f"  git add {GRAPH}\n"
                "  git commit -m \"git-branches: read the graph\"",
                see="lesson.md#task-4-read-the-branch-graph",
            )
        fail(f"I can't find {GRAPH} on main yet.", see="lesson.md#task-4-read-the-branch-graph")

    text = git("show", f"{main}:{GRAPH}")
    tokens = HASH.findall(text)
    expect(
        tokens,
        f"{GRAPH} should contain a commit hash: the 7 letters and digits (0-9 and a-f) just before a "
        "commit's message in `git log --oneline --graph --all`, like `fec2878`. Skip the `*` and any `|` "
        "in front of it.",
        see="lesson.md#seeing-the-branch-graph",
    )
    sha = None
    for token in tokens:
        full = git("rev-parse", "-q", "--verify", f"{token.lower()}^{{commit}}", check=False).strip()
        if full and git_ok("merge-base", "--is-ancestor", full, main):
            sha = full
            break
    expect(
        sha,
        f"There's no commit {tokens[0]} on main. Copy the hash from `git log --oneline --graph --all`.",
        see="lesson.md#seeing-the-branch-graph",
    )

    targets = merges_touching(main, CONTACT)
    expect(targets, "First finish Task 3, so contact.md comes into main through a merge commit.",
           see="lesson.md#task-3-two-features-in-parallel")
    if sha in targets:
        return
    parents = len(git("rev-list", "--parents", "-n", "1", sha).split()) - 1
    if parents < 2:
        touched = git("diff-tree", "--root", "--no-commit-id", "--name-only", "-r", sha).split()
        detail = (
            "That's the commit that added contact.md on your add-contact branch, not the merge that "
            "brought it into main."
            if CONTACT in touched else "That's an ordinary commit with one parent, not a merge commit."
        )
        fail(
            f"Commit {sha[:7]} ({subject(sha)}) isn't it. {detail} In the graph, the merge commit is the "
            "`*` where two lines join, with a message like `Merge branch 'add-contact'`.",
            see="lesson.md#seeing-the-branch-graph",
        )
    fail(
        f"Commit {sha[:7]} ({subject(sha)}) is a merge commit, but it didn't bring in contact.md. Look for "
        "the merge whose message names add-contact, like `Merge branch 'add-contact'`.",
        see="lesson.md#seeing-the-branch-graph",
    )
