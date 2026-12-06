"""Reference solution for git-pull-requests.

Tests can't use GitHub, so `github_merge` does what GitHub's merge button does, on GitHub's
side: in a scratch clone of the learner's bare `origin`, it merges the pushed branch with
GitHub's merge-commit message ("Merge pull request #N from owner/branch", body = PR title),
or squashes it ("Title (#N)"), and pushes `main` back. The learner's local `main` is then
genuinely behind until they `git pull`, exactly as after a real merge on GitHub.
"""

import tempfile
from pathlib import Path

from helpers import git

DIR = "work/git-pull-requests"
FAQ = f"{DIR}/faq.md"
GLOSSARY = f"{DIR}/glossary.md"
OWNER = "learner"


def write(learner: Path, path: str, text: str) -> None:
    (learner / path).write_text(text)


def append(learner: Path, path: str, text: str) -> None:
    f = learner / path
    f.write_text((f.read_text() if f.exists() else "") + text)


def commit(learner: Path, path: str, message: str) -> None:
    git(learner, "add", path)
    git(learner, "commit", "-q", "-m", message)


def github_merge(learner: Path, branch: str, number: int, title: str, *, squash: bool = False,
                 delete_branch: bool = False) -> None:
    """Merge pull request #number (branch -> main) on 'GitHub', i.e. in the bare origin."""
    url = git(learner, "remote", "get-url", "origin").strip()
    with tempfile.TemporaryDirectory() as tmp:
        gh = Path(tmp) / "github"
        git(Path(tmp), "clone", "-q", url, str(gh))
        if squash:
            subjects = git(gh, "log", "--reverse", "--format=%s", f"main..origin/{branch}").splitlines()
            git(gh, "merge", "-q", "--squash", f"origin/{branch}")
            git(gh, "commit", "-q", "-m", f"{title} (#{number})", "-m", "\n\n".join(f"* {s}" for s in subjects))
        else:
            git(gh, "merge", "-q", "--no-ff", f"origin/{branch}",
                "-m", f"Merge pull request #{number} from {OWNER}/{branch}", "-m", title)
        git(gh, "push", "-q", "origin", "main")
        if delete_branch:
            git(gh, "push", "-q", "origin", "--delete", branch)


def pull_main(learner: Path) -> None:
    git(learner, "switch", "-q", "main")
    git(learner, "pull", "-q")


def start_commit(learner: Path) -> None:
    """Commit the starter files and quiz on main, and push (main tracks origin/main, as in a Codespace)."""
    git(learner, "add", DIR)
    if git(learner, "diff", "--cached", "--name-only").strip():
        git(learner, "commit", "-q", "-m", "git-pull-requests: start the module")
    git(learner, "push", "-q", "-u", "origin", "main")


def push_faq(learner: Path, branch: str = "add-faq") -> None:
    """Task 1."""
    git(learner, "switch", "-q", "-c", branch)
    write(learner, FAQ, "# FAQ\n\n## What is a pull request?\nA request to merge one branch into another.\n")
    commit(learner, FAQ, "faq: add the first question")
    git(learner, "push", "-q", "-u", "origin", branch)


def merge_faq(learner: Path, *, squash: bool = False) -> None:
    """Task 2: merge the PR on GitHub, then bring it home."""
    github_merge(learner, "add-faq", 1, "Add a FAQ", squash=squash)
    pull_main(learner)


def push_glossary(learner: Path, commits: int = 2, branch: str = "add-glossary") -> None:
    """Task 3 up to the merge: one commit, push, (PR opened), more commits, push again."""
    pull_main(learner)
    git(learner, "switch", "-q", "-c", branch)
    terms = ["branch", "pull request", "merge commit", "remote"]
    for i in range(commits):
        if i == 0 and not (learner / GLOSSARY).exists():
            write(learner, GLOSSARY, "# Glossary\n\n")
        append(learner, GLOSSARY, f"- **{terms[i]}**: a word worth knowing.\n")
        commit(learner, GLOSSARY, f"glossary: add {terms[i]}")
        if i == 0:
            git(learner, "push", "-q", "-u", "origin", branch)
        else:
            git(learner, "push", "-q")


def merge_glossary(learner: Path, *, number: int = 2, branch: str = "add-glossary", squash: bool = False) -> None:
    github_merge(learner, branch, number, "Add a glossary", squash=squash)
    pull_main(learner)


def solve(learner: Path) -> None:
    """Complete every required task of an already-started module (quiz answered)."""
    start_commit(learner)
    push_faq(learner)
    merge_faq(learner)
    push_glossary(learner)
    merge_glossary(learner)


def tidy_up(learner: Path) -> None:
    """Optional Task 4: delete the merged branches on GitHub and locally, and prune."""
    git(learner, "push", "-q", "origin", "--delete", "add-faq", "add-glossary")
    git(learner, "switch", "-q", "main")
    git(learner, "branch", "-q", "-d", "add-faq", "add-glossary")
    git(learner, "fetch", "-q", "--prune")
