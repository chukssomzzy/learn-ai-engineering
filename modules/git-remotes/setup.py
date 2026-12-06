"""Builds the practice area for this module in .scenarios/git-remotes/.

The story: you join a small team. Sam started a "team notes" repo and put it on
a shared server. Here the server is a plain folder, so everything works offline:

    .scenarios/git-remotes/
        shared.git/     a bare repository: the stand-in for GitHub
        teammate/       Sam's clone of it
        teammate.py     makes Sam fetch, commit and push (python ../teammate.py task2)
        me/             not created here: the learner clones it in Task 1

- Task 1: clone shared.git into me/, add your name to team.md, push.
- Task 2: Sam pushes snacks.md (teammate.py task2); you fetch and pull.
- Task 3: you commit an idea, Sam pushes schedule.md (teammate.py task3), your
  push is rejected, you pull --rebase (or merge) and push.
- Task 4 (optional): push a `party-plan` branch with `git push -u`. Then Sam
  pushes a `party-games` branch (teammate.py task4); you fetch it and
  `git switch party-games` to get your own tracking branch. Not checked.

Sam only ever adds new files the learner is never told to edit, so pulling
never hits a conflict.

Sam's first commit has a fixed author, date and hash (signing off, SHA-1), so
every learner starts from the same `Start the team notes` commit. The commits
teammate.py makes later sit on top of the learner's, so their hashes differ per
learner anyway; they use the current time so `git log` lists them in the order
they really happened. The checks never rely on hashes.
"""

import os
import subprocess
from pathlib import Path

SAM = {
    "GIT_AUTHOR_NAME": "Sam Teammate",
    "GIT_AUTHOR_EMAIL": "sam@example.com",
    "GIT_COMMITTER_NAME": "Sam Teammate",
    "GIT_COMMITTER_EMAIL": "sam@example.com",
}

README = "# Team notes\n\nNotes for our small team. Sam started this repo.\n"
TEAM = "# Team\n\n- Sam\n"
IDEAS = "# Project ideas\n\n- A bot that waters the office plants\n"

# The script Sam "runs". It is plain Python with no imports from the course, so a
# learner can read it, and it works from any folder.
TEAMMATE_PY = r'''"""Makes your teammate Sam do some work and push it to shared.git.

    python ../teammate.py task2    (Task 2: Sam pushes a snack rota)
    python ../teammate.py task3    (Task 3: Sam pushes a meeting schedule)
    python ../teammate.py task4    (Task 4: Sam pushes a party-games branch)

Each time, Sam first gets the latest commits from shared.git, then commits and
pushes. Running a step twice is safe: Sam only pushes once.
"""

import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHARED = HERE / "shared.git"
SAM_CLONE = HERE / "teammate"

SAM = {
    "GIT_AUTHOR_NAME": "Sam Teammate",
    "GIT_AUTHOR_EMAIL": "sam@example.com",
    "GIT_COMMITTER_NAME": "Sam Teammate",
    "GIT_COMMITTER_EMAIL": "sam@example.com",
}

# step: (commit message, file Sam adds, its content, branch Sam pushes to)
STEPS = {
    "task2": (
        "Add the snack rota",
        "snacks.md",
        "# Snack rota\n\nWho brings snacks to the Friday meeting.\n\n- Sam: oranges\n",
        "main",
    ),
    "task3": (
        "Add the meeting schedule",
        "schedule.md",
        "# Meetings\n\n- Monday 09:30: plan the week\n- Friday 16:00: demo and snacks\n",
        "main",
    ),
    "task4": (
        "Start the party games",
        "games.md",
        "# Party games\n\n- Musical chairs\n",
        "party-games",
    ),
}


def git(*args):
    env = {**os.environ, **SAM}
    result = subprocess.run(
        ["git", "-c", "commit.gpgsign=false", *args],
        cwd=SAM_CLONE, env=env, capture_output=True, text=True,
    )
    if result.returncode != 0:
        sys.exit(f"Sam's git {args[0]} failed:\n{result.stderr.strip()}")
    return result.stdout


def on_shared(subject, branch="main"):
    """True if `branch` on shared.git has a commit by Sam with this message."""
    if f"origin/{branch}" not in git("branch", "-r", "--format=%(refname:short)").split():
        return False
    log = git("log", "--format=%s|%ae", f"origin/{branch}")
    return f"{subject}|sam@example.com" in log.splitlines()


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in STEPS:
        sys.exit("Usage: python teammate.py task2   (or task3, task4)")
    step = sys.argv[1]
    subject, filename, content, branch = STEPS[step]

    # Sam gets the latest work first, exactly like `git pull` would.
    git("remote", "set-url", "origin", str(SHARED))
    git("fetch", "--quiet", "--prune", "origin")
    if on_shared(subject, branch):
        print(f'Sam already pushed "{subject}" to shared.git. Nothing new to do.')
        return
    if step == "task3" and not on_shared(STEPS["task2"][0]):
        sys.exit(
            'Sam hasn\'t pushed "Add the snack rota" yet, or it was lost. '
            "Run  python ../teammate.py task2  first."
        )
    if branch == "main":
        git("switch", "--quiet", "main")
        git("reset", "--quiet", "--hard", "origin/main")
    else:  # a new branch of Sam's own, starting from main on shared.git
        git("switch", "--quiet", "-C", branch, "origin/main")
    (SAM_CLONE / filename).write_text(content)
    git("add", filename)
    git("commit", "--quiet", "-m", subject)
    git("push", "--quiet", "origin", branch)
    if branch == "main":
        print(f"Sam got the latest work from shared.git, added {filename} and pushed one commit:")
    else:
        print(f"Sam made a new branch, {branch}, added {filename} on it and pushed it:")
    print(f"  {subject}")
    print("Your clone doesn't know about it yet. Git only talks to the remote when you ask it to.")


if __name__ == "__main__":
    main()
'''


def _git(repo: Path, *args: str, date: str | None = None) -> None:
    env = {**os.environ, **SAM}
    if date:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = date
    # A learner's global config must not change the hashes (e.g. signed commits).
    cmd = ["git", "-c", "commit.gpgsign=false", *args]
    subprocess.run(cmd, cwd=repo, env=env, check=True, capture_output=True)


def setup(scenario_dir: Path, work_dir: Path) -> None:
    area = scenario_dir
    area.mkdir(parents=True)
    shared, sam = area / "shared.git", area / "teammate"

    _git(area, "init", "--quiet", "--bare", "--initial-branch=main", "--object-format=sha1", "shared.git")

    # Sam's own repo: the first commit, then a push to the shared one.
    sam.mkdir()
    _git(sam, "init", "--quiet", "--initial-branch=main", "--object-format=sha1")
    (sam / "README.md").write_text(README)
    (sam / "team.md").write_text(TEAM)
    (sam / "ideas.md").write_text(IDEAS)
    _git(sam, "add", "README.md", "team.md", "ideas.md")
    _git(sam, "commit", "--quiet", "-m", "Start the team notes", date="2025-03-03T09:00:00+00:00")
    _git(sam, "remote", "add", "origin", str(shared.resolve()))
    _git(sam, "push", "--quiet", "-u", "origin", "main")

    (area / "teammate.py").write_text(TEAMMATE_PY)
