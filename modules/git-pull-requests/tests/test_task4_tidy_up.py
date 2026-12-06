"""Tidy up"""

from course.testing import expect
from pr_checks import FAQ, GLOSSARY, current_branch, exists, main_ref, prs_touching

OPTIONAL = True

SEE = "lesson.md#cleaning-up-branches"


def merged_branch_names() -> list[str]:
    """Branches your pull requests merged (from their merge commits), plus the lesson's two names."""
    main = main_ref()
    names = []
    for path in (FAQ, GLOSSARY):
        for pr in prs_touching(path, main):
            if pr.branch and pr.branch not in names:
                names.append(pr.branch)
    for name in ("add-faq", "add-glossary"):
        if name not in names:
            names.append(name)
    return names


def require_merged_prs() -> None:
    main = main_ref()
    expect(
        main and prs_touching(FAQ, main) and prs_touching(GLOSSARY, main),
        "Tidying up comes after your pull requests are merged. Finish Tasks 2 and 3 first.",
        see="lesson.md#task-4-tidy-up",
    )


def test_merged_branches_deleted_in_codespace():
    """your merged branches are deleted in your Codespace"""
    require_merged_prs()
    left = [n for n in merged_branch_names() if exists(f"refs/heads/{n}")]
    if not left:
        return
    on = current_branch()
    switch = "  git switch main\n" if on in left else ""
    note = f"You're on `{on}`, and Git can't delete the branch you're on, so switch first.\n" if on in left else ""
    expect(
        False,
        f"These merged branches are still in your Codespace: {', '.join(left)}. {note}Delete them:\n"
        f"{switch}  git branch -d {' '.join(left)}\n"
        "If `-d` says \"not fully merged\", run `git switch main` and `git pull` first, then try again.",
        see=SEE,
    )


def test_merged_branches_deleted_on_github():
    """your merged branches are deleted on GitHub (and pruned)"""
    require_merged_prs()
    left = [n for n in merged_branch_names() if exists(f"refs/remotes/origin/{n}")]
    expect(
        not left,
        f"Your repo still knows these branches on GitHub: {', '.join('origin/' + n for n in left)}.\n"
        "  1. On GitHub, delete each one: the 'Delete branch' button on its merged pull request "
        f"(or run `git push origin --delete {' '.join(left)}`).\n"
        "  2. Then forget them in your Codespace too: `git fetch --prune`.\n"
        "Already deleted them on GitHub? Then step 2 is all you need.",
        see=SEE,
    )
