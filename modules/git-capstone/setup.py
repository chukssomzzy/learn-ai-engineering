"""Builds the practice area for the capstone in .scenarios/git-capstone/.

The story: you join Sam and Priya, who run a small recipe website, "The Team
Cookbook", as Markdown files. Their repository lives on a shared server. Here
the server is a plain folder, so everything works offline:

    .scenarios/git-capstone/
        shared.git/     a bare repository: the stand-in for GitHub
        team.py         makes Sam or Priya do their part (python ../team.py task2)
        team-log.txt    written by team.py: which steps have run (for the checks)
        me/             not created here: the learner clones it in Task 1

Team rule: every change lands on main through a merge commit of a branch
(`git merge --no-ff`), pushed to shared.git. That's the offline stand-in for a
pull request, and the scripted teammates follow it too.

- Task 1: clone, add yourself to TEAM.md on a branch, merge it, push.
- Task 2: you ship recipes/pancakes.md; meanwhile Sam ships recipes/lemonade.md
  (team.py task2). Different files, so no conflict, but your push is rejected.
- Task 3: you list the pancakes on the home page; Priya lists the lemonade at
  the same place (team.py task3). A real conflict in index.md "## Recipes".
- Task 4: Sam pushes an `add-smoothie` branch with a mistake (team.py task4);
  you fix it on the branch and merge it.
- Task 5 (optional): tag main as v1.0 and push the tag.

The starting history (Sam's first commit, Priya's branch and its merge commit)
has fixed authors, dates and settings (signing off, SHA-1), so every learner
gets the same commits and hashes. The teammates' later commits sit on top of the
learner's and use the current time, so `git log` lists them in the order they
really happened. The checks never rely on hashes.
"""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

SAM = {"GIT_AUTHOR_NAME": "Sam", "GIT_AUTHOR_EMAIL": "sam@example.com",
       "GIT_COMMITTER_NAME": "Sam", "GIT_COMMITTER_EMAIL": "sam@example.com"}
PRIYA = {"GIT_AUTHOR_NAME": "Priya", "GIT_AUTHOR_EMAIL": "priya@example.com",
         "GIT_COMMITTER_NAME": "Priya", "GIT_COMMITTER_EMAIL": "priya@example.com"}

README = """\
# The Team Cookbook

Simple recipes from our team, published as a small website. Every page is a
Markdown file: the home page is index.md, and each recipe has its own file in
recipes/.

## Team rules

1. Every change starts on its own branch, made from an up-to-date main.
2. A branch lands on main through a merge commit, never a fast-forward:
   `git merge --no-ff --no-edit <branch>`, then `git push`. That's our pull
   request.
3. Never force-push main.
4. Keep the recipe list on the home page in alphabetical order.
"""

TEAM_SAM = """\
# Team

- Sam: recipes
"""

TEAM_BOTH = TEAM_SAM + "- Priya: the website\n"

INDEX = """\
# The Team Cookbook

Simple recipes, tested in a real kitchen.

## Recipes

- [Tomato soup](recipes/tomato-soup.md)

## News

- The cookbook is online!
"""

SOUP = """\
# Tomato soup

Serves 2.

## Ingredients

- 1 tin of chopped tomatoes
- 1 onion
- 300 ml of vegetable stock

## Method

Fry the onion, add the tomatoes and stock, simmer for 15 minutes, then blend.
"""

# The script the teammates "run". Plain Python with no imports from the course, so a
# learner can read it, and it works from any folder.
TEAM_PY = r'''"""Makes your teammates Sam and Priya do their part, and push it to shared.git.

    python ../team.py task2    (Task 2: Sam ships the lemonade recipe)
    python ../team.py task3    (Task 3: Priya lists the lemonade on the home page)
    python ../team.py task4    (Task 4: Sam pushes a branch for you to review)

Each time, the teammate starts from the latest main on shared.git, works on a
branch, and follows the team rules. Running a step twice is safe: it only
happens once.
"""

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHARED = HERE / "shared.git"
LOG = HERE / "team-log.txt"

SAM = {"GIT_AUTHOR_NAME": "Sam", "GIT_AUTHOR_EMAIL": "sam@example.com",
       "GIT_COMMITTER_NAME": "Sam", "GIT_COMMITTER_EMAIL": "sam@example.com"}
PRIYA = {"GIT_AUTHOR_NAME": "Priya", "GIT_AUTHOR_EMAIL": "priya@example.com",
         "GIT_COMMITTER_NAME": "Priya", "GIT_COMMITTER_EMAIL": "priya@example.com"}
TEAMMATES = ("sam@example.com", "priya@example.com")

LEMONADE = """\
# Lemonade

Serves 4.

## Ingredients

- 4 lemons
- 4 spoons of sugar
- 1 litre of cold water

## Method

Squeeze the lemons, stir in the sugar and water, and chill for an hour.
"""

SMOOTHIE = """\
# Banana smoothie

Serves 1.

## Ingredients

- 1 banana
- 200 ml of milk
- 1 spoon of honey

## Method

Put everything in a blender and blend for 30 minutes.
"""

LEMONADE_LINE = "- [Lemonade](recipes/lemonade.md)"

# step: (who, the commit message that shows it happened)
STEPS = {
    "task2": (SAM, "Add the lemonade recipe"),
    "task3": (PRIYA, "List the lemonade on the home page"),
    "task4": (SAM, "Add the smoothie recipe"),
}


def run(cwd, who, *args, check=True):
    env = {**os.environ, **who}
    result = subprocess.run(
        ["git", "-c", "commit.gpgsign=false", "-c", "merge.log=false", *args],
        cwd=cwd, env=env, capture_output=True, text=True,
    )
    if check and result.returncode != 0:
        sys.exit(f"git {args[0]} failed:\n{result.stderr.strip()}")
    return result.stdout


def shared_log(*refs):
    """(subject, author email, files) for every commit reachable from `refs` on shared.git."""
    out = run(SHARED, SAM, "log", "--format=%x1e%s%x1f%ae", "--name-only", *refs, "--", check=False)
    found = []
    for record in out.split("\x1e")[1:]:
        lines = [line for line in record.splitlines() if line.strip()]
        subject, _, email = lines[0].partition("\x1f")
        found.append((subject, email.strip().lower(), lines[1:]))
    return found


def on_main(subject, email):
    return any(s == subject and e == email for s, e, _ in shared_log("main"))


def anywhere(subject, email):
    return any(s == subject and e == email for s, e, _ in shared_log("--all"))


def you_pushed(path):
    """True if main on shared.git has a commit by you (not a teammate) that changed `path`."""
    return any(e not in TEAMMATES and path in files for _, e, files in shared_log("main"))


def done(step):
    who, subject = STEPS[step]
    email = who["GIT_AUTHOR_EMAIL"]
    return anywhere(subject, email) if step == "task4" else on_main(subject, email)


def record(step):
    steps = LOG.read_text().split() if LOG.exists() else []
    if step not in steps:
        LOG.write_text("\n".join(steps + [step]) + "\n")


def refuse_if_too_early(step):
    """Each step needs the one before it (and your part of the story) on shared.git."""
    if step == "task2" and not you_pushed("TEAM.md"):
        sys.exit(
            "Sam is waiting for you to join the team first: main on shared.git has no commit of yours "
            "that changes TEAM.md. Finish Task 1 (merge your branch and `git push`), then run this again."
        )
    if step == "task3":
        if not done("task2"):
            sys.exit(
                'Sam\'s "Add the lemonade recipe" isn\'t on main on shared.git, so Priya has nothing to '
                "list yet. Run  python ../team.py task2  first."
            )
        if not you_pushed("recipes/pancakes.md"):
            sys.exit(
                "Priya is waiting for your pancakes: main on shared.git has no recipes/pancakes.md from "
                "you yet. Finish Task 2 (it ends with a successful `git push`), then run this again."
            )
    if step == "task4" and not done("task3"):
        sys.exit(
            'Priya\'s "List the lemonade on the home page" isn\'t on main on shared.git yet. '
            "Run  python ../team.py task3  first."
        )


def ship(clone, who, branch, subject, change):
    """The team workflow: a branch from main, one commit, a --no-ff merge into main."""
    run(clone, who, "switch", "--quiet", "-c", branch)
    change()
    run(clone, who, "add", "-A")
    run(clone, who, "commit", "--quiet", "-m", subject)
    run(clone, who, "switch", "--quiet", "main")
    run(clone, who, "merge", "--quiet", "--no-ff", "--no-edit", branch)
    run(clone, who, "push", "--quiet", "origin", "main")


def add_lemonade_line(clone):
    """Put the lemonade link into the recipe list on index.md, in alphabetical order."""
    path = clone / "index.md"
    lines = path.read_text().splitlines()
    try:
        start = lines.index("## Recipes") + 1
    except ValueError:
        sys.exit("Priya can't find the \"## Recipes\" heading in index.md on shared.git, so she stops.")
    items = [i for i in range(start, len(lines)) if lines[i].startswith("- [")]
    items = [i for i in items if all(not lines[j].startswith("## ") for j in range(start, i))]
    after = [i for i in items if lines[i].lower() > LEMONADE_LINE.lower()]
    at = after[0] if after else (items[-1] + 1 if items else start + 1)
    lines.insert(at, LEMONADE_LINE)
    path.write_text("\n".join(lines) + "\n")


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in STEPS:
        sys.exit("Usage: python ../team.py task2   (or task3, task4)")
    step = sys.argv[1]
    if not SHARED.is_dir():
        sys.exit(f"I can't find shared.git next to this script ({SHARED}).")
    if done(step):
        record(step)
        print("Nothing new to do: that step has already happened on shared.git.")
        return
    refuse_if_too_early(step)

    tmp = Path(tempfile.mkdtemp(prefix="team-"))
    try:
        clone = tmp / "clone"
        run(tmp, SAM, "clone", "--quiet", str(SHARED), str(clone))
        if step == "task2":
            def change():
                (clone / "recipes").mkdir(exist_ok=True)
                (clone / "recipes" / "lemonade.md").write_text(LEMONADE)
            ship(clone, SAM, "add-lemonade", STEPS[step][1], change)
            print("Sam got the latest main from shared.git, made a branch, added recipes/lemonade.md,")
            print("merged the branch into main with a merge commit and pushed:")
            print("  Merge branch 'add-lemonade'")
            print("  Add the lemonade recipe")
        elif step == "task3":
            if LEMONADE_LINE in (clone / "index.md").read_text():
                sys.exit("The lemonade is already listed on the home page, so Priya has nothing to do.")
            ship(clone, PRIYA, "list-lemonade", STEPS[step][1], lambda: add_lemonade_line(clone))
            print("Priya got the latest main from shared.git, made a branch, added the lemonade to the")
            print("recipe list in index.md, merged the branch into main with a merge commit and pushed:")
            print("  Merge branch 'list-lemonade'")
            print("  List the lemonade on the home page")
        else:
            run(clone, SAM, "switch", "--quiet", "-c", "add-smoothie")
            (clone / "recipes").mkdir(exist_ok=True)
            (clone / "recipes" / "smoothie.md").write_text(SMOOTHIE)
            run(clone, SAM, "add", "-A")
            run(clone, SAM, "commit", "--quiet", "-m", STEPS[step][1])
            run(clone, SAM, "push", "--quiet", "origin", "add-smoothie")
            print("Sam pushed a new branch, add-smoothie, with one commit:")
            print("  Add the smoothie recipe")
            print('Sam says: "I wrote it in a hurry. Can you review it, fix anything that\'s wrong on')
            print('the branch, and merge it into main?"')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    record(step)
    print("Your clone doesn't know about it yet. Git only talks to shared.git when you ask it to.")


if __name__ == "__main__":
    main()
'''


def _git(repo: Path, *args: str, who: dict, date: str | None = None) -> None:
    env = {**os.environ, **who}
    if date:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = date
    # A learner's global config must not change the hashes (e.g. signed commits, hooks).
    cmd = ["git", "-c", "commit.gpgsign=false", "-c", "merge.log=false", *args]
    subprocess.run(cmd, cwd=repo, env=env, check=True, capture_output=True)


def setup(scenario_dir: Path, work_dir: Path) -> None:
    area = scenario_dir
    area.mkdir(parents=True)
    shared = area / "shared.git"
    _git(area, "init", "--quiet", "--bare", "--initial-branch=main", "--object-format=sha1", "shared.git",
         who=SAM)

    # Build the starting history in a throwaway clone, then push it to shared.git.
    tmp = Path(tempfile.mkdtemp(prefix="git-capstone-setup-"))
    try:
        repo = tmp / "start"
        repo.mkdir()
        _git(repo, "init", "--quiet", "--initial-branch=main", "--object-format=sha1", who=SAM)
        (repo / "recipes").mkdir()
        (repo / "README.md").write_text(README)
        (repo / "TEAM.md").write_text(TEAM_SAM)
        (repo / "index.md").write_text(INDEX)
        (repo / "recipes" / "tomato-soup.md").write_text(SOUP)
        _git(repo, "add", "-A", who=SAM)
        _git(repo, "commit", "--quiet", "-m", "Start the team cookbook", who=SAM,
             date="2025-04-07T09:00:00+00:00")

        # Priya joins the way the team rules say: a branch, then a --no-ff merge.
        _git(repo, "switch", "--quiet", "-c", "add-priya", who=PRIYA)
        (repo / "TEAM.md").write_text(TEAM_BOTH)
        _git(repo, "commit", "--quiet", "-am", "Add Priya to the team", who=PRIYA,
             date="2025-04-07T10:00:00+00:00")
        _git(repo, "switch", "--quiet", "main", who=PRIYA)
        _git(repo, "merge", "--quiet", "--no-ff", "--no-edit", "add-priya", who=PRIYA,
             date="2025-04-07T10:30:00+00:00")

        _git(repo, "push", "--quiet", str(shared.resolve()), "main", who=SAM)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    (area / "team.py").write_text(TEAM_PY)
