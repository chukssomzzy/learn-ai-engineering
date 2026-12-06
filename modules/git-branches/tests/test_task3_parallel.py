"""Two features in parallel"""

import re

from branch_checks import (
    CONTACT,
    DIR,
    LINKS,
    branches_containing,
    commits_touching,
    current_branch,
    first_parent_chain,
    has_local_main,
    merge_in_progress_hint,
    merges_touching,
    no_branch_in_history,
    on_branch_hint,
    on_main,
    require_main,
    saved_on_disk,
    subject,
)
from course.testing import expect, fail, git, git_ok

OPTIONAL = False

PAGES = [(CONTACT, "add-contact", "contact"), (LINKS, "add-links", "links")]
MERGED_BRANCHES = ["add-about", "add-contact", "add-links"]


def explain_missing(main: str, path: str, branch: str, page: str) -> None:
    """Fail with the reason `path` isn't on main yet."""
    touching = commits_touching(path)
    if touching:
        holders = branches_containing(touching[0])
        name = holders[0] if holders else branch
        fail(
            f"{path} is committed on your {name} branch, but that branch isn't merged into main yet. "
            f"(If `git branch -d {name}` said the branch is \"not fully merged\", this is why: Git refuses "
            "to delete a branch whose commits aren't merged, so you don't lose them.) Merge it first:\n"
            "  git switch main\n"
            f"  git merge --no-ff --no-edit {name}"
            + on_branch_hint() + merge_in_progress_hint(),
            see="lesson.md#deleting-merged-branches",
        )
    if saved_on_disk(path):
        fail(
            f"{path} is saved but not committed anywhere yet. Switch to its branch (`git switch {branch}`, "
            f"or create it from main with `git switch main` then `git switch -c {branch}`); the file comes "
            "with you because it isn't committed. Then:\n"
            f"  git add {path}\n"
            f"  git commit -m \"site: add the {page} page\"",
            see="lesson.md#committing-on-a-branch",
        )
    fail(
        f"I can't find {path} in any commit yet. Start its branch from main and commit the page there:\n"
        "  git switch main\n"
        f"  git switch -c {branch}\n"
        f"  (create {path} and save it)\n"
        f"  git add {path}\n"
        f"  git commit -m \"site: add the {page} page\"\n"
        "Then switch back to main and merge it (Task 3 shows every step).",
        see="lesson.md#task-3-two-features-in-parallel",
    )


def test_both_pages_are_on_main():
    """contact.md and links.md are on main"""
    main = require_main()
    for path, branch, page in PAGES:
        if not on_main(main, path):
            explain_missing(main, path, branch, page)


def files_in(sha: str) -> set[str]:
    """The files a (non-merge) commit added or changed."""
    return set(git("diff-tree", "--no-commit-id", "--name-only", "-r", "--root", sha).split())


def merged_branch_name(merge: str) -> str | None:
    """`add-links` from Git's default message `Merge branch 'add-links'`, else None."""
    found = re.match(r"Merge branch '([^']+)'", subject(merge))
    return found.group(1) if found else None


def fork_point(merge: str) -> str:
    """The commit the merged branch started from (where it left main's line)."""
    return git("merge-base", f"{merge}^1", f"{merge}^2").strip()


def started_from_other_page(main: str, merge: str, other_path: str) -> bool:
    """True if the merged branch didn't start from main but from a commit that already had the other page.

    That's the shape you get when you create add-links while you're still on add-contact.
    Decided from main's history only, so it's the same locally and in CI.
    """
    base = fork_point(merge)
    if not base or base in first_parent_chain(main):
        return False
    return git_ok("cat-file", "-e", f"{base}:{other_path}")


def own_merge_recovery(path: str, page: str) -> str:
    return (
        "That's fine: you don't need to undo anything. Give "
        f"{page}.md its own branch, started from main, and its own merge:\n"
        "  1. git switch main\n"
        f"  2. git switch -c update-{page}\n"
        f"  3. Add a line to {path} and save.\n"
        f"  4. git add {path}\n"
        f"  5. git commit -m \"site: update the {page} page\"\n"
        "  6. git switch main\n"
        f"  7. git merge --no-ff --no-edit update-{page}"
    )


def explain_stacked(merges: list[str], path: str, page: str, other_page: str) -> None:
    """`page`'s branch was merged on its own, but it started from the other page's branch."""
    merge = merges[-1]  # the oldest: the merge that first brought the page in
    branch = merged_branch_name(merge) or f"add-{page}"
    base = fork_point(merge)
    fail(
        f"{page}.md came into main through its own merge ({merge[:7]} {subject(merge)}), but {branch} "
        f"didn't start from main. It started from {base[:7]} {subject(base)}, a commit on your "
        f"add-{other_page} branch, so it looks like you created {branch} while you were still on "
        f"add-{other_page}. A new branch starts from the commit you're on: always `git switch main` "
        "before `git switch -c`.\n" + own_merge_recovery(path, page),
        see="lesson.md#making-and-switching-branches-git-switch",
    )


def explain_shared(shared: str) -> None:
    """Both pages came in through one merge: say why, from the commits that merge brought in."""
    brought = git("rev-list", "--no-merges", f"{shared}^1..{shared}^2").split()
    together = next((c for c in brought if {CONTACT, LINKS} <= files_in(c)), None)
    head = (
        f"contact.md and links.md both came into main through the same merge ({shared[:7]} "
        f"{subject(shared)}). Each page should arrive through its own merge.\n"
    )
    if together:
        fail(
            head + f"They were committed together, in one commit ({together[:7]} {subject(together)}), so "
            "one branch carried both pages. On each branch, add only that branch's page "
            f"(for example `git add {CONTACT}`), not the whole folder (`git add {DIR}`).\n"
            + own_merge_recovery(LINKS, "links"),
            see="lesson.md#committing-on-a-branch",
        )
    contact_commits = [c for c in brought if CONTACT in files_in(c)]
    links_commits = [c for c in brought if LINKS in files_in(c)]
    contact_first = any(
        git_ok("merge-base", "--is-ancestor", c, l) for c in contact_commits for l in links_commits
    )
    earlier, later = ("contact", "links") if contact_first else ("links", "contact")
    later_path = LINKS if contact_first else CONTACT
    name = merged_branch_name(shared)
    if name and name != f"add-{later}":
        why = f"Both pages were committed on {name}, one after the other, so merging {name} brought in both."
    else:
        why = (
            f"This usually happens when you create add-{later} while you're still on add-{earlier}: a new "
            f"branch starts from the commit you're on, so add-{later} carried {earlier}.md along with it. "
            "Always `git switch main` before `git switch -c`."
        )
    fail(head + why + "\n" + own_merge_recovery(later_path, later),
         see="lesson.md#making-and-switching-branches-git-switch")


def test_each_page_has_its_own_merge():
    """each page came into main through its own merge commit"""
    main = require_main()
    expect(
        all(on_main(main, path) for path, _, _ in PAGES),
        "First get both pages onto main (the check above).",
        see="lesson.md#task-3-two-features-in-parallel",
    )
    contact_merges = merges_touching(main, CONTACT)
    links_merges = merges_touching(main, LINKS)
    for (path, branch, page), merges in zip(PAGES, (contact_merges, links_merges)):
        if not merges:
            fail(no_branch_in_history(path, branch, page, f"update-{page}"),
                 see="lesson.md#keeping-the-branch-visible")
    clean_contact = [m for m in contact_merges if not started_from_other_page(main, m, LINKS)]
    clean_links = [m for m in links_merges if not started_from_other_page(main, m, CONTACT)]
    if any(a != b for a in clean_contact for b in clean_links):
        return
    if not clean_links:
        explain_stacked(links_merges, LINKS, "links", "contact")
    if not clean_contact:
        explain_stacked(contact_merges, CONTACT, "contact", "links")
    explain_shared(clean_contact[0])


def test_merged_branches_are_deleted():
    """add-about, add-contact and add-links are deleted"""
    main = require_main()
    expect(
        all(on_main(main, path) for path, _, _ in PAGES),
        "This is the last step: delete the branches after both pages are merged into main.",
        see="lesson.md#deleting-merged-branches",
    )
    out = git("branch", "--list", *MERGED_BRANCHES, "--format=%(refname:short)", check=False)
    left = out.split()
    if not left:
        return
    here = current_branch()
    lines = []
    for name in left:
        if git_ok("merge-base", "--is-ancestor", f"refs/heads/{name}", main):
            lines.append(f"  git branch -d {name}")
        else:
            lines.append(
                f"  {name} has commits that aren't on main yet, so `git branch -d {name}` refuses "
                f"(\"not fully merged\"). Merge it first: `git switch main`, then "
                f"`git merge --no-ff --no-edit {name}`, then `git branch -d {name}`."
            )
    note = ""
    if here in left and has_local_main():
        note = f"\nYou're on {here}, and Git won't delete the branch you're on. Run `git switch main` first."
    fail(
        f"These merged branches still exist: {', '.join(left)}. Their work is safe on main, so the "
        "labels can go. From main, delete them:\n" + "\n".join(lines) + note
        + f"\nRun `git branch` afterwards: only main (and any other branches you made) should be left. "
        f"Your pages in {DIR}/ stay where they are.",
        see="lesson.md#deleting-merged-branches",
    )
