"""Find the lost commit"""

import re

from _bundle import practice_repo
from course.testing import expect, fail, git, git_ok, work_dir

OPTIONAL = False

# The one hash this module checks. The lost commit isn't in the learner's bundle
# (it's unreachable by design), so CI can't look it up. setup.py fixes author,
# dates and signing, so every practice repo has this exact "Add secret sauce" commit.
LOST_SAUCE = "90219764cb8aa7b19cd1b828ce6ba716df31d93c"
SEE = "lesson.md#task-1-find-the-lost-commit"


def describe(short: str) -> str:
    """What the learner's hash is in their practice repo, if we can tell."""
    repo = practice_repo()
    if repo is None or not git_ok("rev-parse", "--verify", "--quiet", f"{short}^{{commit}}", cwd=repo):
        return (
            f"{short} isn't the lost commit. Run `git reflog` inside .scenarios/git-undo and copy the "
            "hash at the start of the line that says `commit: Add secret sauce`."
        )
    subject = git("log", "-1", "--format=%s", short, cwd=repo).strip()
    if subject == "Add secret sauce":
        return (
            f"{short} is a copy of the sauce commit that cherry-pick made, so it has a new hash. "
            "lost.txt needs the original lost commit: the hash on the line that says "
            "`commit: Add secret sauce` in `git reflog`."
        )
    return (
        f"{short} is the \"{subject}\" commit, not the lost one. In `git reflog`, copy the hash at the "
        "start of the line that says `commit: Add secret sauce`."
    )


def test_lost_txt_names_the_sauce_commit():
    """work/git-undo/lost.txt holds the lost commit's hash"""
    path = work_dir() / "lost.txt"
    if not path.is_file():
        fail(
            "work/git-undo/lost.txt doesn't exist. Create it (in the editor: right-click the "
            "work/git-undo folder, New File, name it lost.txt) and put the lost commit's hash in it.",
            see=SEE,
        )
    hashes = list(dict.fromkeys(re.findall(r"\b[0-9a-f]{4,40}\b", path.read_text().lower())))
    if not hashes:
        fail(
            "work/git-undo/lost.txt doesn't contain a commit hash yet. Run `git reflog` inside "
            ".scenarios/git-undo, find the line that says `commit: Add secret sauce`, and copy the "
            "7 characters at its start into lost.txt. Save the file.",
            see=SEE,
        )
    expect(
        len(hashes) == 1,
        f"work/git-undo/lost.txt contains {len(hashes)} different hashes ({', '.join(hashes)}). "
        "Keep only the one for the lost commit.",
        see=SEE,
    )
    short = hashes[0]
    expect(
        len(short) >= 7,
        f"{short} is too short. Copy all 7 characters at the start of the reflog line.",
        see=SEE,
    )
    expect(LOST_SAUCE.startswith(short), describe(short), see=SEE)
