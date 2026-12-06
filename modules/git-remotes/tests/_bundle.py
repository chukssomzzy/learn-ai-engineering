"""Shared by the task checks: names, the practice area, and the `answer` fixture
that opens work/git-remotes/answer.bundle.

The learner hands in their clone (.scenarios/git-remotes/me) as a bundle made
with `--all`, so it carries both their own branches (refs/heads/*: what they
committed and pulled) and their remote-tracking branches (refs/remotes/origin/*:
what shared.git had the last time they pushed, fetched or pulled). That's enough
to tell "committed" from "pushed", and to spot a force-push that dropped Sam's
work, even in CI where there's no practice area.

Checks assert on commit messages, authors and file content, never on hashes.
The practice area is used only to make messages more precise.
"""

import tempfile
from pathlib import Path

import pytest

from course.testing import fail, git, git_ok, work_dir, work_root

BUNDLE_CMD = "git bundle create ../../../work/git-remotes/answer.bundle --all"
RESET_CMD = "uv run course start git-remotes --reset-scenario"
ME = ".scenarios/git-remotes/me"

SAM_EMAIL = "sam@example.com"
SNACKS = "Add the snack rota"
SCHEDULE = "Add the meeting schedule"
BRANCH = "party-plan"
SAMS_BRANCH = "party-games"  # Sam pushes it in Task 4 (teammate.py task4); not checked

MAIN = "refs/heads/main"
ORIGIN_MAIN = "refs/remotes/origin/main"
ORIGIN_BRANCH = f"refs/remotes/origin/{BRANCH}"
LOCAL_BRANCH = f"refs/heads/{BRANCH}"

# What Sam's first commit put in the files the learner edits.
TEAM_START = ["# Team", "- Sam"]
IDEAS_START = ["# Project ideas", "- A bot that waters the office plants"]

SEE_BUNDLE = "lesson.md#handing-in-your-work-git-bundle"
SEE_FOLDERS = "lesson.md#finding-your-way-between-folders"


# --------------------------------------------------------------------------- reading a repo


def has_ref(repo: Path, ref: str) -> bool:
    return git_ok("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", cwd=repo)


def commits(repo: Path, ref: str) -> list[tuple[str, str, list[str]]]:
    """(message, author email, files changed) for each commit reachable from `ref`."""
    if not has_ref(repo, ref):
        return []
    out = git("log", "--format=%x1e%s%x1f%ae", "--name-only", ref, cwd=repo)
    found = []
    for record in out.split("\x1e")[1:]:
        lines = [line for line in record.splitlines() if line.strip()]
        subject, _, email = lines[0].partition("\x1f")
        found.append((subject, email.strip().lower(), lines[1:]))
    return found


def show(repo: Path, ref: str, path: str) -> str | None:
    """A file as committed at `ref`, or None."""
    if not git_ok("cat-file", "-e", f"{ref}:{path}", cwd=repo):
        return None
    return git("show", f"{ref}:{path}", cwd=repo)


def new_lines(text: str | None, start: list[str]) -> list[str]:
    """Non-empty lines that weren't in Sam's version of the file."""
    if text is None:
        return []
    return [line.strip() for line in text.splitlines() if line.strip() and line.strip() not in start]


def learner_changed(repo: Path, ref: str, path: str) -> bool:
    """True if a commit by someone other than Sam changed `path`."""
    return any(email != SAM_EMAIL and path in files for _, email, files in commits(repo, ref))


def has_sam(repo: Path, ref: str, subject: str) -> bool:
    return any(s == subject and email == SAM_EMAIL for s, email, _ in commits(repo, ref))


def added_name(repo: Path, ref: str) -> bool:
    return learner_changed(repo, ref, "team.md") and bool(new_lines(show(repo, ref, "team.md"), TEAM_START))


def added_idea(repo: Path, ref: str) -> bool:
    return learner_changed(repo, ref, "ideas.md") and bool(new_lines(show(repo, ref, "ideas.md"), IDEAS_START))


def branch_done(repo: Path, ref: str) -> bool:
    return learner_changed(repo, ref, "party.md") and show(repo, ref, "party.md") is not None


# --------------------------------------------------------------------------- each task's whole check


def task1_done(repo: Path) -> bool:
    return added_name(repo, MAIN) and added_name(repo, ORIGIN_MAIN)


def task2_done(repo: Path) -> bool:
    return has_sam(repo, MAIN, SNACKS) and show(repo, MAIN, "snacks.md") is not None


def task3_done(repo: Path) -> bool:
    return added_idea(repo, ORIGIN_MAIN) and all(has_sam(repo, ORIGIN_MAIN, s) for s in (SNACKS, SCHEDULE))


def task4_done(repo: Path) -> bool:
    return branch_done(repo, ORIGIN_BRANCH)


# --------------------------------------------------------------------------- the practice area (never in CI)


def area() -> Path | None:
    path = work_root() / ".scenarios" / "git-remotes"
    return path if (path / "shared.git").is_dir() else None


def my_clone() -> Path | None:
    """The learner's clone, or None (always None in CI). The lesson calls it `me`,
    but a clone with another name (e.g. a plain `git clone shared.git`) works too."""
    a = area()
    if a is None:
        return None
    if (a / "me" / ".git").exists():
        return a / "me"
    others = sorted(p for p in a.iterdir() if p.name != "teammate" and (p / ".git").exists())
    return others[0] if others else None


def shared_repo() -> Path | None:
    a = area()
    return a / "shared.git" if a is not None else None


def sam_clone() -> Path | None:
    a = area()
    return a / "teammate" if a is not None and (a / "teammate" / ".git").exists() else None


def in_progress(repo: Path) -> str | None:
    """"rebase" or "merge" if the clone is stopped in the middle of one."""
    gitdir = repo / ".git"
    if (gitdir / "rebase-merge").exists() or (gitdir / "rebase-apply").exists():
        return "rebase"
    if (gitdir / "MERGE_HEAD").exists():
        return "merge"
    return None


def edited_not_committed(path: str, start: list[str]) -> bool:
    """True if the learner's clone has new lines in `path` on disk that its last commit doesn't."""
    me = my_clone()
    if me is None or not (me / path).is_file():
        return False
    on_disk = new_lines((me / path).read_text(), start)
    committed = new_lines(show(me, "HEAD", path), start) if has_ref(me, "HEAD") else []
    return bool(on_disk) and on_disk != committed


def refs(repo: Path) -> dict[str, str]:
    """Branches and remote-tracking branches (not HEAD) and the commit each points at."""
    out = git("for-each-ref", "--format=%(refname) %(objectname)", "refs/heads", "refs/remotes", cwd=repo)
    return {
        name: sha for name, sha in (line.split() for line in out.splitlines())
        if not name.endswith("/HEAD")
    }


def bundle_is_behind(answer: Path) -> bool:
    """True if the learner's clone has moved on since the bundle was made."""
    me = my_clone()
    return me is not None and refs(me) != refs(answer)


def stale_note(answer: Path, done) -> str:
    """Extra advice, only when the clone has moved on AND passes this task there."""
    me = my_clone()
    if me is not None and bundle_is_behind(answer) and done(me):
        return (
            "\nYour clone in .scenarios/git-remotes/me is already done, but answer.bundle was made "
            f"before that. Make it again from inside .scenarios/git-remotes/me:\n  {BUNDLE_CMD}"
        )
    return ""


def unfinished_note() -> str:
    """Advice when the clone is stopped in the middle of a rebase or merge."""
    me = my_clone()
    state = in_progress(me) if me is not None else None
    if state == "rebase":
        return (
            "\nYour clone is stopped in the middle of a rebase (`git status` says \"rebase in progress\"). "
            "If Git reported a CONFLICT, open the file, keep the lines you want, delete the marker lines, "
            "then `git add <file>` and `git rebase --continue`. Careful: in a rebase the sides are swapped. "
            "The lines under `<<<<<<< HEAD` are Sam's, and the lines just above `>>>>>>>` (which names your "
            "commit) are yours. In VS Code, \"Accept Current Change\" keeps Sam's and \"Accept Incoming "
            "Change\" keeps yours. To give up and go back to before the pull, run `git rebase --abort`."
        )
    if state == "merge":
        return (
            "\nYour clone is stopped in the middle of a merge (`git status` says \"All conflicts fixed but "
            "you are still merging\" or lists unmerged paths). Fix any conflicted file, `git add` it, then "
            "`git commit --no-edit` to finish the merge."
        )
    return ""


# --------------------------------------------------------------------------- the bundle


def missing_bundle_message() -> str:
    a, me = area(), my_clone()
    if a is not None and me is None:
        return (
            "work/git-remotes/answer.bundle doesn't exist yet, and there's no clone at "
            f"{ME} either. Start with Task 1: from the course folder run\n"
            "  cd .scenarios/git-remotes\n  git clone shared.git me"
        )
    return (
        "work/git-remotes/answer.bundle doesn't exist yet. Hand in your clone from inside "
        f"{ME} (run `pwd` to check where you are):\n  {BUNDLE_CMD}"
    )


@pytest.fixture(scope="module")
def answer():
    """A mirror of the learner's bundle: every branch and remote-tracking branch, as refs."""
    bundle = work_dir() / "answer.bundle"
    if not bundle.is_file():
        not_cloned = area() is not None and my_clone() is None
        fail(missing_bundle_message(), see="lesson.md#task-1-clone-the-shared-repo-and-push" if not_cloned else SEE_BUNDLE)
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / "answer.git"
        if not git_ok("clone", "--quiet", "--mirror", str(bundle), str(dest), cwd=Path(tmp)):
            fail(
                "answer.bundle can't be opened. Make it again from inside "
                f"{ME}:\n  {BUNDLE_CMD}",
                see=SEE_BUNDLE,
            )
        if not has_ref(dest, ORIGIN_MAIN) and show(dest, MAIN, "team.md") is not None:
            fail(
                "answer.bundle was made from shared.git, not from your own clone. "
                "The check needs your clone, because it remembers what you pushed and pulled. "
                f"Go into your clone with `cd {ME}` (from the course folder), then:\n  {BUNDLE_CMD}",
                see=SEE_BUNDLE,
            )
        if show(dest, ORIGIN_MAIN, "team.md") is None and show(dest, MAIN, "team.md") is None:
            fail(
                "answer.bundle doesn't contain the team notes repo (there's no team.md in it). It was "
                "probably made from the course folder. Run `pwd` to check where you are, "
                f"`cd {ME}` from the course folder, then:\n  {BUNDLE_CMD}",
                see=SEE_FOLDERS,
            )
        yield dest
