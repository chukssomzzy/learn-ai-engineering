"""Shared helpers for the git-branches task checks (not a test file itself).

Pass/fail is decided only from `main`'s commits, so the checks give the same
answer locally and in CI. In CI (GitHub Actions, fetch-depth 0) there is usually
no local `main`: it exists only as `origin/main`, and HEAD may be detached. The
current branch, local branches and the reflog are only used to pick a more
helpful message.
"""

from course.testing import expect, git, git_ok, work_dir

DIR = "work/git-branches"
ABOUT = f"{DIR}/about.md"
CONTACT = f"{DIR}/contact.md"
LINKS = f"{DIR}/links.md"
GRAPH = f"{DIR}/graph.txt"


def ref_exists(ref: str) -> bool:
    return git_ok("rev-parse", "-q", "--verify", f"{ref}^{{commit}}")


def main_ref() -> str | None:
    """Your `main` branch: the local one if it exists, else the copy fetched from GitHub."""
    for ref in ("refs/heads/main", "refs/remotes/origin/main"):
        if ref_exists(ref):
            return ref
    return None


def require_main() -> str:
    ref = main_ref()
    expect(
        ref,
        "I can't find a branch called main in your repo. It's the branch you started on, and every "
        "task in this module merges into it. Run `git branch` to list your branches.",
        see="lesson.md#what-a-branch-is",
    )
    return ref


def has_local_main() -> bool:
    return ref_exists("refs/heads/main")


def current_branch() -> str | None:
    """The branch you're on, or None (detached HEAD, as in CI)."""
    out = git("symbolic-ref", "-q", "--short", "HEAD", check=False).strip()
    return out or None


def on_branch_hint() -> str:
    """If you're on some other branch than main, say so (local repos only)."""
    branch = current_branch()
    if not has_local_main() or not branch or branch == "main":
        return ""
    return (
        f"\nYou're on branch `{branch}` right now. A merge brings commits INTO the branch you're on, "
        f"so merging while you're on `{branch}` does nothing to main (Git just says \"Already up to "
        "date\"). Switch to main first: `git switch main`."
    )


def merge_in_progress_hint() -> str:
    if not git_ok("rev-parse", "-q", "--verify", "MERGE_HEAD"):
        return ""
    return (
        "\nA merge is still in progress: it was started but never committed (this happens if an "
        "editor opened and you closed it without saving). Finish it with `git commit --no-edit`."
    )


def first_parent_chain(main: str) -> set[str]:
    """Commits made directly on main: main, its first parent, that one's first parent..."""
    return set(git("rev-list", "--first-parent", main).split())


def commits_touching(path: str) -> list[str]:
    """Every non-merge commit on any branch (or GitHub copy of one) that added or changed `path`."""
    out = git("rev-list", "--branches", "--remotes", "HEAD", "--full-history", "--no-merges", "--", path,
              check=False)
    return out.split()


def merges_touching(main: str, path: str) -> list[str]:
    """Merge commits on main whose merged-in side (second parent) added or changed `path`."""
    merges = git("rev-list", "--first-parent", "--min-parents=2", main).split()
    return [
        m for m in merges
        if git("rev-list", "--full-history", f"{m}^1..{m}^2", "--", path, check=False).strip()
    ]


def on_main(main: str, path: str) -> bool:
    return git_ok("cat-file", "-e", f"{main}:{path}")


def saved_on_disk(path: str) -> bool:
    return (work_dir() / path.removeprefix(f"{DIR}/")).is_file()


def subject(sha: str) -> str:
    return git("log", "-1", "--format=%s", sha).strip()


def fast_forwarded(branch: str | None = None) -> bool:
    """True if your local reflog shows main was fast-forwarded (never true in CI: no reflog there)."""
    out = git("reflog", "show", "--format=%gs", "refs/heads/main", check=False)
    for line in out.splitlines():
        if "Fast-forward" in line and (branch is None or f"merge {branch}:" in line):
            return True
    return False


def branches_containing(sha: str) -> list[str]:
    out = git("branch", "--contains", sha, "--format=%(refname:short)", check=False)
    return [b for b in out.split() if b != "main"]


def no_branch_in_history(path: str, branch: str, page: str, new_branch: str) -> str:
    """The message for a page that reached main without a branch, with a recovery that adds commits only."""
    if fast_forwarded(branch):
        why = (
            f"You merged {branch} with a fast-forward (`git merge {branch}`, without `--no-ff`): main "
            "just slid forward onto the branch's commit, so main's history shows no branch at all."
        )
    else:
        why = (
            f"Either it was committed while you were on main, or {branch} was merged with a "
            "fast-forward (`git merge` without `--no-ff`). Either way, main's history shows no branch."
        )
    return (
        f"{path} is on main, but it didn't arrive through a branch. {why}\n"
        "That's fine: you don't need to undo anything. Make a new branch and change the page there:\n"
        "  1. git switch main\n"
        f"  2. git switch -c {new_branch}\n"
        f"  3. Add a line to {path} and save.\n"
        f"  4. git add {path}\n"
        f"  5. git commit -m \"site: update the {page} page\"\n"
        "  6. git switch main\n"
        f"  7. git merge --no-ff --no-edit {new_branch}\n"
        "Always merge with `--no-ff`: it makes a merge commit even when a fast-forward is possible."
    )
