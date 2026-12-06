"""Shared helpers for the git-pull-requests task checks (not a test file itself).

Pull requests are checked from Git history only, never through the GitHub API, so the
same checks work in a Codespace (after `git pull`) and in CI (fetch-depth 0).

How a GitHub merge shows up in history:
- 'Create a merge commit': a commit with two parents, subject
  "Merge pull request #<N> from <owner>/<branch>", body = the PR title.
- 'Squash and merge': a one-parent commit whose subject ends with " (#<N>)".

`main` is always named explicitly: in CI there is often no local `main` (a branch push or
a pull_request event checks out something else), only `refs/remotes/origin/main`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from course.testing import git, git_ok

DIR = "work/git-pull-requests"
FAQ = f"{DIR}/faq.md"
GLOSSARY = f"{DIR}/glossary.md"

LOCAL_MAIN = "refs/heads/main"
ORIGIN_MAIN = "refs/remotes/origin/main"

PR_MERGE = re.compile(r"^Merge pull request #(\d+) from [^/\s]+/(\S+)")
PR_SQUASH = re.compile(r" \(#(\d+)\)$")
NOT_FEATURE_BRANCHES = {"main", "HEAD", "progress"}


def exists(ref: str) -> bool:
    return git_ok("rev-parse", "-q", "--verify", f"{ref}^{{commit}}")


def main_ref() -> str | None:
    """Your `main`: the local branch if there is one (Codespace), else GitHub's (CI)."""
    for ref in (LOCAL_MAIN, ORIGIN_MAIN):
        if exists(ref):
            return ref
    return None


def github_main() -> str | None:
    """GitHub's `main`, as your repo last saw it (it's only updated by fetch/pull)."""
    return ORIGIN_MAIN if exists(ORIGIN_MAIN) else main_ref()


def current_branch() -> str:
    return git("branch", "--show-current", check=False).strip()


def short(name: str) -> str:
    return name.removeprefix("refs/heads/").removeprefix("refs/remotes/")


@dataclass
class Merge:
    """A commit on main that merged something: a PR merge, a PR squash, or a local merge."""

    sha: str
    parents: list[str]
    subject: str
    body: str

    @property
    def number(self) -> int | None:
        m = PR_MERGE.match(self.subject) if self.is_merge else PR_SQUASH.search(self.subject)
        return int(m.group(1)) if m else None

    @property
    def is_merge(self) -> bool:
        return len(self.parents) >= 2

    @property
    def is_pr(self) -> bool:
        if self.is_merge:
            return bool(PR_MERGE.match(self.subject))
        return bool(PR_SQUASH.search(self.subject))

    @property
    def squashed(self) -> bool:
        return self.is_pr and not self.is_merge

    @property
    def branch(self) -> str | None:
        """The PR's branch, from "Merge pull request #1 from owner/<branch>" (None for squash)."""
        m = PR_MERGE.match(self.subject) if self.is_merge else None
        return m.group(2) if m else None

    def touches(self, path: str) -> bool:
        """Did this commit bring a change to `path` into main?"""
        if not self.parents:
            return False
        return bool(git("diff", "--name-only", self.parents[0], self.sha, "--", path, check=False).strip())

    def commits_for(self, path: str) -> int:
        """How many of the PR's commits changed `path` (squash: the bullet list in the body)."""
        if self.is_merge:
            out = git("rev-list", f"{self.parents[0]}..{self.parents[1]}", "--", path, check=False)
            return len(out.split())
        # GitHub's default squash message lists each squashed commit as "* <subject>".
        return max(1, sum(1 for line in self.body.splitlines() if line.startswith("* ")))

    @property
    def short(self) -> str:
        return f"{self.sha[:7]} {self.subject}"


def merges_on(ref: str | None) -> list[Merge]:
    """Every PR merge, PR squash and local merge commit reachable from `ref`, newest first."""
    if not ref or not exists(ref):
        return []
    out = git("log", "--format=%H%x1f%P%x1f%s%x1f%b%x1e", ref, check=False)
    found = []
    for record in out.split("\x1e"):
        fields = record.strip("\n").split("\x1f")
        if len(fields) < 4:
            continue
        sha, parents, subject, body = fields
        m = Merge(sha, parents.split(), subject, body)
        if m.is_merge or m.is_pr:
            found.append(m)
    return found


def prs_touching(path: str, ref: str | None) -> list[Merge]:
    return [m for m in merges_on(ref) if m.is_pr and m.touches(path)]


def local_merges_touching(path: str, ref: str | None) -> list[Merge]:
    """Merge commits that aren't GitHub PR merges (e.g. `git merge add-faq` in a Codespace)."""
    return [m for m in merges_on(ref) if m.is_merge and not m.is_pr and m.touches(path)]


def in_tree(ref: str | None, path: str) -> bool:
    return bool(ref) and git_ok("cat-file", "-e", f"{ref}:{path}")


def remote_branches() -> list[str]:
    """Remote-tracking branches like refs/remotes/origin/add-faq (not main/HEAD/progress)."""
    out = git("for-each-ref", "--format=%(refname)", "refs/remotes/origin/", check=False)
    return [r for r in out.split() if r.removeprefix("refs/remotes/origin/") not in NOT_FEATURE_BRANCHES]


def local_branches() -> list[str]:
    out = git("for-each-ref", "--format=%(refname)", "refs/heads", check=False)
    return [r for r in out.split() if r != LOCAL_MAIN]


def count(*rev_args: str, path: str) -> int:
    return len(git("rev-list", *rev_args, "--", path, check=False).split())


def pending_branches(path: str, base: str | None, still_different: bool = False) -> list[tuple[str, int]]:
    """Pushed branches with commits changing `path` that `base` doesn't have: (name, how many).

    still_different: skip branches whose `path` already matches `base`. Their change reached main
    some other way, e.g. 'Rebase and merge', which copies commits instead of merging them.
    """
    if not base:
        return []
    found = []
    for ref in remote_branches():
        n = count(ref, "--not", base, path=path)
        if n and still_different and git_ok("diff", "--quiet", base, ref, "--", path):
            continue
        if n:
            found.append((ref.removeprefix("refs/remotes/origin/"), n))
    return found


def pushed_branches() -> list[str]:
    """Branches that were pushed: remote-tracking ones, plus local ones with an upstream (`-u`).

    The second kind covers a branch already deleted on GitHub and pruned. A CI clone has only
    the first kind.
    """
    found = list(remote_branches())
    out = git("for-each-ref", "--format=%(refname) %(upstream)", "refs/heads", check=False)
    for line in out.splitlines():
        ref, _, upstream = line.partition(" ")
        if ref != LOCAL_MAIN and upstream.strip():
            found.append(ref)
    return found


def fast_forwarded_branch(path: str, base: str | None) -> str | None:
    """A pushed branch with commits changing `path` that `base` took in whole, with no merge commit.

    That's what `git merge add-faq` on `main` does when `main` hasn't moved (a fast-forward):
    the branch's commits become `main`'s own, so the history shows no merge at all. Only call
    this once you know no pull request brought `path` into `base`. 'Rebase and merge' doesn't
    match: it copies the commits, so the branch itself is never part of `main`.
    """
    if not base or not exists(base):
        return None
    for ref in pushed_branches():
        if count(ref, path=path) and is_ancestor(ref, base):
            return short(ref).removeprefix("origin/")
    return None


def fast_forward_in_reflog(branch: str) -> bool:
    """Did your Codespace's `main` record `git merge <branch>` as a fast-forward? (No reflog in CI.)"""
    out = git("reflog", "show", "--format=%gs", LOCAL_MAIN, check=False)
    pattern = re.compile(rf"^merge (?:origin/)?{re.escape(branch)}: Fast-forward")
    return any(pattern.match(line) for line in out.splitlines())


def unpushed_branches(path: str) -> list[tuple[str, int]]:
    """Local branches with commits changing `path` that aren't on GitHub (any remote branch)."""
    found = []
    for ref in local_branches():
        n = count(ref, "--not", "--remotes", path=path)
        if n:
            found.append((short(ref), n))
    return found


def uncommitted(path: str) -> bool:
    """Saved on disk but not committed (new or changed)."""
    return bool(git("status", "--porcelain", "--", path, check=False).strip())


def on_branch_note() -> str:
    b = current_branch()
    if b and b != "main":
        return f" (You're on branch `{b}` right now: `git pull` there won't update `main`.)"
    return ""


PULL_NUDGE = (
    "Already merged it on GitHub? Then your Codespace just hasn't heard yet: run `git switch main` "
    "and then `git pull`, and check again."
)


def is_ancestor(older: str, newer: str) -> bool:
    return git_ok("merge-base", "--is-ancestor", older, newer)


def not_pulled_message(path: str) -> str | None:
    """If GitHub's main has a PR merge for `path` that your local main doesn't: what to run.

    Checks never fetch, so this only shows up once something has fetched (`git pull` on another
    branch, `git fetch`, VS Code's auto-fetch). Every other "not merged yet" message carries the
    same nudge, for the not-fetched case.
    """
    if not exists(LOCAL_MAIN) or not exists(ORIGIN_MAIN):
        return None
    new = [m for m in prs_touching(path, ORIGIN_MAIN) if not is_ancestor(m.sha, LOCAL_MAIN)]
    if not new:
        return None
    pr = new[0]
    ahead = git("rev-list", f"{ORIGIN_MAIN}..{LOCAL_MAIN}", check=False).split()
    if ahead:
        return (
            f"Pull request #{pr.number} is merged on GitHub ({pr.short}), but your local `main` doesn't have "
            f"it, and your `main` also has {len(ahead)} commit(s) GitHub's doesn't (for example a "
            "`git merge` you ran in your Codespace). Bring GitHub's `main` in on top with:\n"
            "  git switch main\n  git pull --rebase\nthen check again."
        )
    return (
        f"Pull request #{pr.number} is merged on GitHub ({pr.short}), but your local `main` doesn't have "
        "it yet. Bring it home:\n  git switch main\n  git pull\nthen check again." + on_branch_note()
    )


def new_branch_name(base: str) -> str:
    """A branch name that doesn't exist yet, for 'make one more PR' fixes."""
    name, n = base, 2
    while exists(f"refs/heads/{name}") or exists(f"refs/remotes/origin/{name}"):
        name, n = f"{base}-{n}", n + 1
    return name


def one_more_pr_steps(path: str, branch: str, what: str, two_commits: bool = False) -> str:
    """The fix for every dead end: one more small change, through a pull request."""
    name = path.rsplit("/", 1)[-1]
    steps = [
        f"`git switch main`, then `git pull`, then `git switch -c {branch}`.",
        f"{what} in {name}, save, then `git add {path}` and `git commit -m \"...\"`.",
        f"`git push -u origin {branch}`, and open a pull request for it on GitHub.",
    ]
    if two_commits:
        steps.append(
            f"{what} again (a second change), then `git add {path}`, `git commit -m \"...\"` and `git push`. "
            "The pull request now shows 2 commits."
        )
    steps += [
        "Merge it with 'Create a merge commit'.",
        "`git switch main`, then `git pull`, and check again.",
    ]
    return "You don't need to undo anything. Send one more small change through a pull request:\n" + "\n".join(
        f"  {i}. {step}" for i, step in enumerate(steps, 1)
    )


def local_merge_message(path: str, merge: Merge, branch: str, what: str, two_commits: bool = False) -> str:
    return (
        f"Your `main` has {merge.short}: you merged with `git merge` in your Codespace, so GitHub never saw "
        "a pull request. Both make a merge commit, but a pull request is merged on GitHub, where it can be "
        "reviewed first, and its merge commit's message starts `Merge pull request #`.\n"
        + one_more_pr_steps(path, branch, what, two_commits)
    )


def fast_forward_message(path: str, merged: str, branch: str, what: str, two_commits: bool = False) -> str:
    if fast_forward_in_reflog(merged):
        how = (
            f"You ran `git merge {merged}` on `main` in your Codespace and pushed `main`. Because `main` hadn't "
            "moved since you made the branch, Git fast-forwarded: it slid `main` up to the branch's last commit "
            "and made no merge commit at all."
        )
    else:
        how = (
            f"Your branch `{merged}` is on GitHub, but its commits reached GitHub's `main` without a pull request. "
            f"Most likely you ran `git merge {merged}` on `main` in your Codespace, Git fast-forwarded (slid "
            "`main` up to the branch's last commit, with no merge commit), and you pushed `main`."
        )
    return (
        how + " So the merge happened in your Codespace, not through a pull request on GitHub, and GitHub "
        "never saw a pull request.\n" + one_more_pr_steps(path, branch, what, two_commits)
    )


def already_merged_message(path: str, branch: str, pr: Merge, new_branch: str, what: str) -> str:
    """New commits pushed to a branch whose pull request was already merged."""
    return (
        f"You pushed a new commit to `{branch}`, but its pull request #{pr.number} is already merged "
        f"({pr.short}). A merged pull request is finished: it doesn't pick up commits pushed to its branch "
        "afterwards, so this commit won't reach `main` that way. New commits need a new branch and a new "
        "pull request.\n"
        + one_more_pr_steps(path, new_branch, what, two_commits=True)
    )


def straight_to_main_message(path: str, branch: str, what: str, two_commits: bool = False) -> str:
    return (
        f"{path} is on `main`, but no pull request merge commit brought it there. Either it was committed "
        "straight to `main`, or the pull request was merged with 'Rebase and merge', which copies the "
        "commits without a merge commit, so `git log` can't tell it was a pull request.\n"
        + one_more_pr_steps(path, branch, what, two_commits)
    )


def open_and_merge_message(branch: str) -> str:
    return (
        f"Your branch `{branch}` is on GitHub, but it isn't merged into `main` through a pull request yet. "
        f"On GitHub, open a pull request for it ('Compare & pull request', `base: main ← compare: {branch}`) "
        "and merge it with 'Create a merge commit'. Then bring the merge home:\n"
        "  git switch main\n  git pull\n"
        "Already merged it on GitHub? Then just run those two commands." + on_branch_note()
    )
