"""Shared by the task checks: the expected commits and lines, the practice repo,
and the `answer` fixture that clones work/git-rebase/answer.bundle.

The bundle is made with `--all`, so it has main, soup, prices and (Task 5) wifi.
Commits are found by what they change, never by hash or position:

    recipe  the soup commit that adds soup.md
    method  the soup commit that adds "## Method" to soup.md
    menu    the soup commit that adds a soup line to menu.md (any spelling)
    wifi    the soup commit that adds wifi.md

because rewording changes subjects and Task 5 removes the wifi commit. Each
`*_done(repo)` function is a whole task's check for any copy of the repo (the
bundle's clone or the local practice repo), used for the "bundle is older than
your practice repo" note. CI has no practice repo, only the committed bundle,
so the practice repo is used for nicer messages only.
"""

from __future__ import annotations

import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

import pytest

from course.testing import fail, git, git_ok, work_dir, work_root

BUNDLE_CMD = "git bundle create ../../work/git-rebase/answer.bundle --all"
RESET_CMD = "uv run course start git-rebase --reset-scenario"
MARKERS = ("<<<<<<<", "=======", ">>>>>>>", "|||||||")

TEAM = ("Start the cafe menu", "Add the opening hours", "Add a contact page")
PRICES = "Update the prices"
RECIPE = "Add a tomato soup recipe"
METHOD_OLD, METHOD_NEW = "wip", "Add the cooking steps"
MENU_OLD, MENU_NEW = "menu", "Put the soup on the menu"
WIFI = "Add the wifi details"
FIXUPS = ("fix typo", "oops")

TITLE_TYPO, TITLE = "# Tomatoe soup", "# Tomato soup"
METHOD_HEADING = "## Method"
SOUP_NO_PRICE, SOUP_LINE = "- Tomato soup", "- Tomato soup: 3.50"
TOASTIE_OLD, TOASTIE_NEW = "- Cheese toastie: 4.00", "- Cheese toastie: 4.20"
TEA_OLD, TEA_NEW = "- Tea: 1.80", "- Tea: 2.00"
WIFI_LINE = "Password: toast-and-tea"

SEE_BUNDLE = "lesson.md#handing-in-your-work-git-bundle"
SEE_UNDO = "lesson.md#undoing-a-botched-rebase"


# --------------------------------------------------------------------------- reading a repo


def has_branch(repo: Path, name: str) -> bool:
    return git_ok("rev-parse", "--verify", "--quiet", f"refs/heads/{name}", cwd=repo)


def show(repo: Path, rev: str, path: str) -> str | None:
    """A file as committed in `rev`, or None if it isn't there."""
    if not git_ok("cat-file", "-e", f"{rev}:{path}", cwd=repo):
        return None
    return git("show", f"{rev}:{path}", cwd=repo)


def lines(text: str | None) -> list[str]:
    """Non-blank lines without trailing spaces."""
    return [line.rstrip() for line in (text or "").splitlines() if line.strip()]


def has_markers(text: str | None) -> bool:
    return any(line.startswith(MARKERS) for line in (text or "").splitlines())


def subjects(repo: Path, ref: str) -> list[str]:
    """Commit messages (first lines) in `ref`'s history, newest first."""
    if not has_branch(repo, ref):
        return []
    return git("log", "--format=%s", ref, cwd=repo).splitlines()


def same(a: str, b: str) -> bool:
    """Commit subjects compared the forgiving way: case, spaces and a final full stop don't matter."""
    def norm(s: str) -> str:
        return " ".join(s.strip().rstrip(".").split()).casefold()
    return norm(a) == norm(b)


def food(text: str | None) -> list[str]:
    """The lines under "## Food" in menu.md."""
    out, inside = [], False
    for line in lines(text):
        if line.startswith("## "):
            inside = line == "## Food"
        elif inside:
            out.append(line)
    return out


@dataclass(frozen=True)
class Commit:
    sha: str
    subject: str
    merge: bool


def own_commits(repo: Path, branch: str = "soup") -> list[Commit]:
    """`branch`'s own commits (the ones main doesn't have), oldest first."""
    if not has_branch(repo, branch):
        return []
    out = git("log", "--reverse", "--format=%H%x00%s%x00%P", branch, "--not", "main", cwd=repo)
    commits = []
    for line in out.splitlines():
        sha, subject, parents = line.split("\x00")
        commits.append(Commit(sha, subject, len(parents.split()) > 1))
    return commits


def adds(repo: Path, commit: Commit, path: str, has) -> bool:
    """True if `has(text)` is false before `commit` and true after it."""
    if commit.merge:
        return False
    return not has(show(repo, f"{commit.sha}^", path)) and has(show(repo, commit.sha, path))


def item(line: str) -> str:
    """A menu line compared the forgiving way: the bullet (-, * or +), capital letters and spaces don't
    matter, so "* Tomato Soup : 3.50" counts as "- Tomato soup: 3.50"."""
    text = line.strip().lstrip("-*+").casefold()
    return " ".join(re.sub(r"\s*:\s*", ": ", text).split())


def soup_lines(text: str | None) -> list[str]:
    """menu.md's lines about the soup, as written: any spelling, price or bullet. main's menu has none."""
    return [
        line.strip() for line in lines(text)
        if not line.lstrip().startswith(("#", *MARKERS)) and any(w in line.casefold() for w in ("soup", "tomato"))
    ]


def has_soup_line(text: str | None) -> bool:
    """True if menu.md still has a soup line at all, even a mistyped one (so a typo isn't "lost work")."""
    return bool(soup_lines(text))


def soup_line_right(text: str | None) -> bool:
    """True if menu.md has the soup line with its price, written the forgiving way (see item())."""
    return any(item(line) == item(SOUP_LINE) for line in lines(text))


def soup_priced(text: str | None) -> bool:
    """True if menu.md's soup line has a price, i.e. "oops" is in. Spelling is Task 4's business."""
    return any(any(ch.isdigit() for ch in line) for line in soup_lines(text))


def has_method(text: str | None) -> bool:
    return METHOD_HEADING in lines(text)


def exists(text: str | None) -> bool:
    return text is not None


def find(repo: Path, path: str, has, branch: str = "soup") -> Commit | None:
    """The first of `branch`'s own commits that adds something to `path`."""
    return next((c for c in own_commits(repo, branch) if adds(repo, c, path, has)), None)


def recipe_commit(repo: Path) -> Commit | None:
    return find(repo, "soup.md", exists)


def method_commit(repo: Path) -> Commit | None:
    return find(repo, "soup.md", has_method)


def menu_commit(repo: Path) -> Commit | None:
    return find(repo, "menu.md", has_soup_line)


def wifi_commit(repo: Path, branch: str = "soup") -> Commit | None:
    return find(repo, "wifi.md", exists, branch)


def changed_files(repo: Path, commit: Commit) -> list[str]:
    return git("diff-tree", "--no-commit-id", "--name-only", "-r", commit.sha, cwd=repo).split()


def commit_list(commits: list[Commit]) -> str:
    return "\n".join(f"  - {c.subject}" for c in commits) if commits else "  (none)"


def bullet_list(found: list[str]) -> str:
    return "\n".join(f"  {line}" for line in found) if found else "  (nothing)"


# --------------------------------------------------------------------------- what each task needs


def main_has_soup_work(repo: Path) -> bool:
    return any(show(repo, "main", f) is not None for f in ("soup.md", "wifi.md"))


def contains(repo: Path, ancestor: str, ref: str) -> bool:
    return git_ok("merge-base", "--is-ancestor", ancestor, ref, cwd=repo)


def soup_merges(repo: Path) -> list[Commit]:
    return [c for c in own_commits(repo) if c.merge]


def soup_work_kept(repo: Path) -> bool:
    """soup still has its recipe, cooking steps and a menu line about the soup (its exact text is
    Task 4's business, the wifi commit Task 2's)."""
    recipe = show(repo, "soup", "soup.md")
    return recipe is not None and has_method(recipe) and has_soup_line(show(repo, "soup", "menu.md"))


def task1_done(repo: Path | None) -> bool:
    return (
        repo is not None
        and has_branch(repo, "soup")
        and not main_has_soup_work(repo)
        and all(s in subjects(repo, "soup") for s in TEAM)
        and not soup_merges(repo)
        and soup_work_kept(repo)
    )


def leftover_fixups(repo: Path) -> list[Commit]:
    """Fix-up commits still on soup: "fix typo", "oops", or `--fixup`'s "fixup! ..." commits."""
    return [
        c for c in own_commits(repo)
        if any(same(c.subject, f) for f in FIXUPS) or c.subject.startswith(("fixup!", "squash!", "amend!"))
    ]


def typo_fixed_in_recipe(repo: Path) -> bool:
    c = recipe_commit(repo)
    return c is not None and TITLE in lines(show(repo, c.sha, "soup.md"))


def price_in_menu_commit(repo: Path) -> bool:
    c = menu_commit(repo)
    return c is not None and soup_priced(show(repo, c.sha, "menu.md"))


def three_separate(repo: Path) -> bool:
    found = [recipe_commit(repo), method_commit(repo), menu_commit(repo)]
    return all(found) and len({c.sha for c in found}) == 3


def only_wifi(repo: Path, commit: Commit | None) -> bool:
    return commit is not None and changed_files(repo, commit) == ["wifi.md"]


def wifi_kept(repo: Path) -> bool:
    """The "Add the wifi details" commit is still a commit of its own: on soup (adds wifi.md and nothing
    else, under its own message), or, after Task 5 moved it, on the wifi branch."""
    on_soup = wifi_commit(repo)
    if on_soup is not None:
        return only_wifi(repo, on_soup) and same(on_soup.subject, WIFI)
    return only_wifi(repo, wifi_commit(repo, "wifi"))


def extra_commits(repo: Path) -> list[Commit]:
    """soup's own commits besides the recipe, cooking steps, menu and wifi ones."""
    known = {c.sha for c in (recipe_commit(repo), method_commit(repo), menu_commit(repo), wifi_commit(repo)) if c}
    return [c for c in own_commits(repo) if c.sha not in known]


def only_its_commits(repo: Path) -> bool:
    """After Tasks 2-3, soup has exactly its 4 commits (3 once Task 5 moved wifi). Task 4's fix-up advice
    may add a "Fix the menu after the rebase" commit, so extras are fine once Ada's prices are on main."""
    return PRICES in subjects(repo, "main") or not extra_commits(repo)


def task2_done(repo: Path | None) -> bool:
    return (
        repo is not None
        and not leftover_fixups(repo)
        and typo_fixed_in_recipe(repo)
        and price_in_menu_commit(repo)
        and three_separate(repo)
        and wifi_kept(repo)
        and only_its_commits(repo)
    )


def task3_done(repo: Path | None) -> bool:
    if repo is None:
        return False
    method, menu = method_commit(repo), menu_commit(repo)
    return (
        method is not None and same(method.subject, METHOD_NEW)
        and menu is not None and same(menu.subject, MENU_NEW)
    )


def menu_right(text: str | None) -> bool:
    """Ada's prices and your soup line, written the forgiving way (see item()), and no markers."""
    return (
        not has_markers(text)
        and sorted(item(line) for line in food(text)) == sorted(item(x) for x in (TOASTIE_NEW, SOUP_LINE))
        and any(item(line) == item(TEA_NEW) for line in lines(text))
    )


def task4_done(repo: Path | None) -> bool:
    return (
        repo is not None
        and has_branch(repo, "soup")
        and PRICES in subjects(repo, "main")
        and contains(repo, "main", "soup")
        and not soup_merges(repo)
        and menu_right(show(repo, "soup", "menu.md"))
        and not has_markers(show(repo, "soup", "soup.md"))
    )


def task5_done(repo: Path | None) -> bool:
    if repo is None or not has_branch(repo, "wifi"):
        return False
    on_wifi = own_commits(repo, "wifi")
    return (
        len(on_wifi) == 1
        and changed_files(repo, on_wifi[0]) == ["wifi.md"]
        and WIFI_LINE in lines(show(repo, "wifi", "wifi.md"))
        and show(repo, "soup", "wifi.md") is None
        and wifi_commit(repo) is None
    )


# --------------------------------------------------------------------------- the practice repo


def practice_repo() -> Path | None:
    """The local practice repo, or None (always None in CI)."""
    repo = work_root() / ".scenarios" / "git-rebase"
    return repo if (repo / ".git").exists() else None


def refs(repo: Path) -> dict[str, str]:
    out = git("for-each-ref", "--format=%(refname) %(objectname)", "refs/heads", cwd=repo)
    return dict(line.split(" ", 1) for line in out.splitlines())


def bundle_is_behind(answer: Path) -> bool:
    """True if the practice repo's branches differ from the bundle's."""
    repo = practice_repo()
    return repo is not None and refs(repo) != refs(answer)


def stale_note(answer: Path, done) -> str:
    """Extra advice, only when the practice repo has moved on AND passes this task there."""
    if bundle_is_behind(answer) and done(practice_repo()):
        return (
            "\nYour practice repo already has this right, but answer.bundle was made before that. "
            f"Make the bundle again from inside .scenarios/git-rebase:\n  {BUNDLE_CMD}"
        )
    return ""


def state(repo: Path) -> str | None:
    """"rebase", "merge" or "cherry-pick" if the repo is stopped in the middle of one."""
    gitdir = repo / ".git"
    if (gitdir / "rebase-merge").exists() or (gitdir / "rebase-apply").exists():
        return "rebase"
    if (gitdir / "MERGE_HEAD").exists():
        return "merge"
    if (gitdir / "CHERRY_PICK_HEAD").exists():
        return "cherry-pick"
    return None


def with_markers(repo: Path) -> list[str]:
    return [
        f for f in ("menu.md", "soup.md")
        if (repo / f).is_file() and has_markers((repo / f).read_text())
    ]


def in_progress_note() -> str:
    """Advice when the practice repo is stopped in the middle of something (never in CI)."""
    repo = practice_repo()
    doing = state(repo) if repo else None
    if doing is None:
        return ""
    unmerged = git("diff", "--name-only", "--diff-filter=U", cwd=repo).split()
    marked = with_markers(repo)
    if doing == "merge":
        return (
            "\nYour practice repo is stopped in the middle of a merge (`git status` says so). This module "
            "rebases instead of merging: run `git merge --abort` to back out, then `git rebase main` on soup."
        )
    if doing == "cherry-pick":
        return (
            "\nYour practice repo is stopped in the middle of a cherry-pick. Fix any conflict, `git add` the "
            "file and run `git cherry-pick --continue --no-edit`, or `git cherry-pick --abort` to back out."
        )
    start = (
        "\nYour practice repo is stopped in the middle of a rebase (`git status` says \"rebase in progress\"). "
        "The soup branch only moves when the rebase finishes, so a bundle made now still has the old soup. "
    )
    abort = "Or run `git rebase --abort` to go back to before the rebase. "
    then = f"Then make the bundle again:\n  {BUNDLE_CMD}"
    if unmerged:
        files = " and ".join(unmerged)
        return start + (
            f"{files} still {'has' if len(unmerged) == 1 else 'have'} a conflict. Careful: in a rebase the "
            "sides are swapped. The part under `<<<<<<< HEAD` is main's version; your own commit is the part "
            "above the `>>>>>>>` line that names your commit. Fix the file, delete the marker lines, save, "
            f"then `git add {' '.join(unmerged)}` and `git rebase --continue`. " + abort + then
        )
    if marked:
        files = " and ".join(marked)
        return start + (
            f"You ran `git add`, but {files} still {'has' if len(marked) == 1 else 'have'} marker lines "
            f"(<<<<<<<, ======= or >>>>>>>). Delete them, save, run `git add {' '.join(marked)}` again, "
            "then `git rebase --continue`. " + abort + then
        )
    return start + "Finish it with `git rebase --continue`. " + abort + then


def branch_note() -> str:
    """Advice when the practice repo isn't on soup (never in CI)."""
    repo = practice_repo()
    if repo is None or state(repo):
        return ""
    current = git("branch", "--show-current", cwd=repo).strip()
    if current and current != "soup":
        return (
            f"\nYour practice repo is on the `{current}` branch. A rebase moves the branch you're on, so "
            "switch to soup first with `git switch soup`."
        )
    return ""


def notes(answer: Path, done) -> str:
    """Everything worth adding to a failure: rebase in progress, wrong branch, old bundle."""
    return in_progress_note() + branch_note() + stale_note(answer, done)


UNDO_STEPS = (
    "If you've only just finished that rebase, put soup back to how it was before it, from inside "
    ".scenarios/git-rebase:\n  git switch soup\n  git reset --hard ORIG_HEAD\n"
    "If you've done more since, `git reflog soup` lists every place soup has been, newest first: find the "
    "line from before the mistake and run `git reset --hard soup@{N}` with its number. Or start over with "
    f"`{RESET_CMD}` (from the course folder). Then redo the rebase and make the bundle again."
)
LOST_NOTE = "\nNothing is really lost: Git keeps the old commits. " + UNDO_STEPS
UNDO_NOTE = "\nTo redo it, undo that rebase first. " + UNDO_STEPS


# --------------------------------------------------------------------------- the fixture


@pytest.fixture(scope="module")
def answer():
    """A fresh mirror clone of the learner's bundle: every branch, as in the practice repo."""
    bundle = work_dir() / "answer.bundle"
    if not bundle.is_file():
        fail(
            "work/git-rebase/answer.bundle doesn't exist yet. From inside .scenarios/git-rebase run:\n"
            f"  {BUNDLE_CMD}" + in_progress_note(),
            see=SEE_BUNDLE,
        )
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / "answer.git"
        if not git_ok("clone", "--quiet", "--mirror", str(bundle), str(dest), cwd=Path(tmp)):
            fail(
                "answer.bundle can't be opened. Make it again from inside .scenarios/git-rebase with:\n"
                f"  {BUNDLE_CMD}",
                see=SEE_BUNDLE,
            )
        if show(dest, "main", "menu.md") is None:
            fail(
                "answer.bundle doesn't contain the practice repo (there's no menu.md on its main). It was "
                "probably made from the course folder. Run `pwd` to check where you are, `cd "
                f".scenarios/git-rebase`, then:\n  {BUNDLE_CMD}",
                see="lesson.md#moving-between-the-two-repos",
            )
        if not has_branch(dest, "soup"):
            fail(
                "answer.bundle has no soup branch. Make it with `--all`, which packs every branch, from "
                f"inside .scenarios/git-rebase:\n  {BUNDLE_CMD}",
                see=SEE_BUNDLE,
            )
        yield dest
