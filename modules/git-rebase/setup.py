"""Builds the practice repo for this module in .scenarios/git-rebase/.

The story: you started a `soup` branch for the Corner Cafe on Friday afternoon
and committed in a hurry. Meanwhile the team kept working on `main`, and Ada
has a price update waiting on her `prices` branch.

    main:   Start the cafe menu ── Add the opening hours ── Add a contact page
                     │                                              │
    prices:          │                                              └── Update the prices
                     │
    soup:            └── Add a tomato soup recipe   (title typo: "Tomatoe soup")
                         wip                        (adds the cooking steps)
                         menu                       (puts "- Tomato soup" on the menu, no price)
                         oops                       (adds the soup's price to the menu)
                         Add the wifi details       (belongs to another change: wifi.md)
                         fix typo                   (fixes the recipe's title)

- Task 1: `git rebase main` on soup. main only added new files, so no conflict.
- Task 2: squash "oops" into "menu" (right below it: change one word) and
  "fix typo" into the recipe commit (move the line up first).
- Task 3: reword "wip" and "menu".
- Task 4: merge `prices` into main, then rebase soup again: Ada changed the
  toastie line right above the soup line, so the menu commit conflicts.
- Task 5 (optional): cherry-pick the wifi commit onto its own branch and drop
  it from soup.

Authors, dates and settings are fixed (signing off, SHA-1, plain conflict
markers) so every learner gets the same repo and the same conflict.
"""

import os
import subprocess
from pathlib import Path

YOU = {"GIT_AUTHOR_NAME": "You", "GIT_AUTHOR_EMAIL": "you@example.com"}
ADA = {"GIT_AUTHOR_NAME": "Ada", "GIT_AUTHOR_EMAIL": "ada@example.com"}
COMMITTER = {"GIT_COMMITTER_NAME": "Cafe Bot", "GIT_COMMITTER_EMAIL": "cafe@example.com"}

README = """\
# Corner Cafe

The menu and recipes for the Corner Cafe.
"""

MENU = """\
# Corner Cafe menu

## Drinks

- Tea: 1.80
- Coffee: 2.20
- Lemonade: 2.00

## Food

- Cheese toastie: 4.00
"""

HOURS = """\
# Opening hours

Monday to Friday: 8am to 4pm
Saturday: 9am to 2pm
"""

CONTACT = """\
# Contact

Phone: 01234 567890
Email: hello@cornercafe.example
"""

RECIPE = """\
# Tomatoe soup

## Ingredients

- 6 ripe tomatoes
- 1 onion
- 2 cloves of garlic
- 500 ml of vegetable stock
"""

METHOD = """\

## Method

1. Fry the onion and garlic until soft.
2. Add the tomatoes and the stock, then simmer for 20 minutes.
3. Blend until smooth.
"""

WIFI = """\
# Wifi

Network: CornerCafe
Password: toast-and-tea
"""


def _git(repo: Path, *args: str, who: dict | None = None, date: str | None = None) -> None:
    env = {**os.environ, **COMMITTER, **(who or ADA)}
    if date:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = date
    # A learner's global config must not change the repo (e.g. signed commits).
    cmd = ["git", "-c", "commit.gpgsign=false", *args]
    subprocess.run(cmd, cwd=repo, env=env, check=True, capture_output=True)


def _edit(repo: Path, name: str, old: str, new: str) -> None:
    path = repo / name
    text = path.read_text()
    assert old in text, f"{old!r} not in {name}"
    path.write_text(text.replace(old, new, 1))


def _commit(repo: Path, message: str, who: dict, day: int, hour: int) -> None:
    _git(repo, "add", "-A")
    _git(repo, "commit", "--quiet", "-m", message, who=who, date=f"2025-05-{day:02d}T{hour:02d}:00:00+00:00")


def setup(scenario_dir: Path, work_dir: Path) -> None:
    repo = scenario_dir
    repo.mkdir(parents=True)
    _git(repo, "init", "--quiet", "--initial-branch=main", "--object-format=sha1")
    # Plain <<<<<<< ======= >>>>>>> markers, whatever the learner's global config says.
    _git(repo, "config", "merge.conflictStyle", "merge")

    (repo / "README.md").write_text(README)
    (repo / "menu.md").write_text(MENU)
    _commit(repo, "Start the cafe menu", ADA, 5, 9)

    # Your Friday afternoon, on the soup branch.
    _git(repo, "switch", "--quiet", "-c", "soup")
    (repo / "soup.md").write_text(RECIPE)
    _commit(repo, "Add a tomato soup recipe", YOU, 9, 13)
    with (repo / "soup.md").open("a") as fh:
        fh.write(METHOD)
    _commit(repo, "wip", YOU, 9, 14)
    _edit(repo, "menu.md", "- Cheese toastie: 4.00\n", "- Cheese toastie: 4.00\n- Tomato soup\n")
    _commit(repo, "menu", YOU, 9, 15)
    _edit(repo, "menu.md", "- Tomato soup\n", "- Tomato soup: 3.50\n")
    _commit(repo, "oops", YOU, 9, 16)
    (repo / "wifi.md").write_text(WIFI)
    _commit(repo, "Add the wifi details", YOU, 9, 17)
    _edit(repo, "soup.md", "# Tomatoe soup", "# Tomato soup")
    _commit(repo, "fix typo", YOU, 9, 18)

    # Meanwhile, the team on main: new files only, so Task 1's rebase has no conflict.
    _git(repo, "switch", "--quiet", "main")
    (repo / "hours.md").write_text(HOURS)
    _commit(repo, "Add the opening hours", ADA, 10, 9)
    (repo / "contact.md").write_text(CONTACT)
    _commit(repo, "Add a contact page", ADA, 10, 10)

    # Ada's price update, waiting on its own branch (Task 4).
    _git(repo, "switch", "--quiet", "-c", "prices")
    _edit(repo, "menu.md", "- Tea: 1.80", "- Tea: 2.00")
    _edit(repo, "menu.md", "- Cheese toastie: 4.00", "- Cheese toastie: 4.20")
    _commit(repo, "Update the prices", ADA, 11, 9)

    _git(repo, "switch", "--quiet", "soup")
