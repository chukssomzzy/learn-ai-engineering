"""Shared by the task checks: the recipe's expected lines, the practice repo,
and the `answer` fixture that clones work/git-conflicts/answer.bundle.

Each task owns one part of the files (see setup.py), and judges only that part:

    Task 1  chilli.md "## Ingredients"   (merge `spicy`)
    Task 2  chilli.md "## To serve"      (merge `sides`)
    Task 3  chilli.md top (title, Serves) and all of shopping.md   (merge `party`)
    Task 4  chilli.md "## Method"        (merge `timings`, optional)

so a slip in one task (even committed conflict markers) can't fail another.

Checks assert on content and commit messages, never on hashes. CI has no practice
repo, only the committed bundle, so the practice repo is used for nicer messages only.
"""

from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

import pytest

from course.testing import fail, git, git_ok, work_dir, work_root

BUNDLE_CMD = "git bundle create ../../work/git-conflicts/answer.bundle main"
RESET_CMD = "uv run course start git-conflicts --reset-scenario"
MARKERS = ("<<<<<<<", "=======", ">>>>>>>", "|||||||")
TOP = "(top)"  # chilli.md's lines above the first "## " heading

# The recipe, line by line (blank lines are ignored everywhere).
TITLE = "# Bean chilli"
SERVES_ADA, SERVES_BO = "Serves 6.", "Serves 12."
INGREDIENTS = ["- 2 tins of kidney beans", "- 1 tin of chopped tomatoes", "- 1 onion"]
MILD, SPICY = "- half a teaspoon of chilli flakes", "- 3 teaspoons of chilli flakes"
FRY_ADA = "Fry the onion for 5 minutes. Add the beans, tomatoes and chilli, then simmer."
SIMMER_BO = "Fry the onion. Add the beans, tomatoes and chilli, then simmer for 30 minutes."
COMBINED = "Fry the onion for 5 minutes. Add the beans, tomatoes and chilli, then simmer for 30 minutes."
CREAM, RICE, CHIPS = "- a spoon of soured cream", "- a bowl of rice", "- tortilla chips"
SHOP_TITLE = "# Shopping list"
LIMES, BOWLS = "- 2 limes", "- 12 paper bowls"


@dataclass(frozen=True)
class Task:
    number: int
    branch: str
    tip: str          # the message of the branch's commit, which the merge must join
    files: tuple      # (file, section) pairs this task owns; section None = whole file
    bo_line: str      # a line only Bo's branch has, to spot a hand-copied change
    see: str


TASK1 = Task(1, "spicy", "Make it spicy", (("chilli.md", "## Ingredients"),), SPICY,
             "lesson.md#task-1-resolve-your-first-conflict")
TASK2 = Task(2, "sides", "Serve it with tortilla chips", (("chilli.md", "## To serve"),), CHIPS,
             "lesson.md#task-2-keep-both-changes")
TASK3 = Task(3, "party", "Scale it up for the party", (("chilli.md", TOP), ("shopping.md", None)),
             SERVES_BO, "lesson.md#task-3-a-conflict-across-two-files")
TASK4 = Task(4, "timings", "Say how long to simmer", (("chilli.md", "## Method"),), SIMMER_BO,
             "lesson.md#task-4-combine-two-edits-into-one-line")
TASKS = (TASK1, TASK2, TASK3, TASK4)


# --------------------------------------------------------------------------- reading files


def is_marker(line: str) -> bool:
    return line.startswith(MARKERS)


def show(repo: Path, path: str) -> str:
    """A file as committed on main in `repo`, or "" if it isn't there."""
    if not git_ok("cat-file", "-e", f"main:{path}", cwd=repo):
        return ""
    return git("show", f"main:{path}", cwd=repo)


def sections(text: str) -> dict[str, list[str]]:
    """chilli.md split at its "## " headings: {heading: non-blank lines}. TOP holds the lines before."""
    out: dict[str, list[str]] = {TOP: []}
    current = TOP
    for raw in text.splitlines():
        line = raw.rstrip()
        if line.startswith("## "):
            current = line
            out.setdefault(current, [])
        elif line.strip():
            out[current].append(line)
    return out


def part(repo: Path, file: str, section: str | None) -> list[str]:
    """The non-blank lines of one task's part of a file on main."""
    text = show(repo, file)
    if section is None:
        return [line.rstrip() for line in text.splitlines() if line.strip()]
    return sections(text).get(section, [])


def where(file: str, section: str | None) -> str:
    if section is None:
        return file
    if section == TOP:
        return f"the top of {file} (above \"## Ingredients\")"
    return f"the \"{section}\" part of {file}"


def bullet_list(lines: list[str]) -> str:
    return "\n".join(f"  {line}" for line in lines) if lines else "  (nothing)"


# --------------------------------------------------------------------------- history


def subjects(repo: Path) -> list[str]:
    """Commit messages (first lines) on main, newest first."""
    if not git_ok("rev-parse", "--verify", "--quiet", "main", cwd=repo):
        return []
    return git("log", "--format=%s", "main", cwd=repo).splitlines()


def merged(repo: Path, task: Task) -> bool:
    """True if main has a merge commit with the branch's commit as one of its parents."""
    if not git_ok("rev-parse", "--verify", "--quiet", "main", cwd=repo):
        return False
    names = dict(line.split(" ", 1) for line in git("log", "--format=%H %s", "main", cwd=repo).splitlines())
    for line in git("log", "--merges", "--format=%P", "main", cwd=repo).splitlines():
        if any(names.get(parent) == task.tip for parent in line.split()):
            return True
    return False


def owned_markers(repo: Path, task: Task, only: str | None = None) -> list[tuple]:
    """The task's (file, section) parts (in file `only`, if given) that still have marker lines on main."""
    return [
        (f, s) for f, s in task.files
        if (only is None or f == only) and any(is_marker(line) for line in part(repo, f, s))
    ]


# --------------------------------------------------------------------------- what each task needs


def task1_ok(repo: Path) -> bool:
    got = part(repo, "chilli.md", "## Ingredients")
    return got in ([*INGREDIENTS, MILD], [*INGREDIENTS, SPICY])


def task2_ok(repo: Path) -> bool:
    got = part(repo, "chilli.md", "## To serve")
    return got[:1] == [CREAM] and sorted(got[1:]) == sorted([RICE, CHIPS])


def task3_serves_ok(repo: Path) -> bool:
    return part(repo, "chilli.md", TOP) == [TITLE, SERVES_BO]


def task3_shopping_ok(repo: Path) -> bool:
    got = part(repo, "shopping.md", None)
    return got[:4] == [SHOP_TITLE, *INGREDIENTS] and sorted(got[4:]) == sorted([LIMES, BOWLS])


def task4_ok(repo: Path) -> bool:
    return part(repo, "chilli.md", "## Method") == [COMBINED]


CONTENT_OK = {
    1: task1_ok,
    2: task2_ok,
    3: lambda repo: task3_serves_ok(repo) and task3_shopping_ok(repo),
    4: task4_ok,
}


def done(repo: Path | None, task: Task) -> bool:
    """The task's whole check, for any copy of the repo: merged AND its part is right."""
    return repo is not None and merged(repo, task) and CONTENT_OK[task.number](repo)


# --------------------------------------------------------------------------- the practice repo


def practice_repo() -> Path | None:
    """The local practice repo, or None (always None in CI)."""
    repo = work_root() / ".scenarios" / "git-conflicts"
    return repo if (repo / ".git").exists() else None


def bundle_is_behind(answer: Path) -> bool:
    """True if the practice repo's main is a different commit from the bundle's main."""
    repo = practice_repo()
    if repo is None or not git_ok("rev-parse", "--verify", "--quiet", "main", cwd=repo):
        return False
    return git("rev-parse", "main", cwd=repo).strip() != git("rev-parse", "main", cwd=answer).strip()


def stale(answer: Path, task: Task) -> bool:
    """The practice repo has moved on since the bundle AND passes this task there."""
    return bundle_is_behind(answer) and done(practice_repo(), task)


STALE_NOTE = (
    "Your practice repo already has this right, but answer.bundle was made before that. "
    f"Make the bundle again from inside .scenarios/git-conflicts:\n  {BUNDLE_CMD}"
)


def merge_in_progress() -> bool:
    repo = practice_repo()
    return repo is not None and git_ok("rev-parse", "--verify", "--quiet", "MERGE_HEAD", cwd=repo)


def in_progress_note() -> str:
    """Advice when the practice repo is stopped in the middle of a merge (never in CI)."""
    if not merge_in_progress():
        return ""
    repo = practice_repo()
    head = git("rev-parse", "MERGE_HEAD", cwd=repo).strip()
    branch = next(
        (t.branch for t in TASKS
         if git_ok("rev-parse", "--verify", "--quiet", t.branch, cwd=repo)
         and git("rev-parse", t.branch, cwd=repo).strip() == head),
        "a branch",
    )
    name = f"`{branch}`" if branch != "a branch" else branch
    unmerged = git("diff", "--name-only", "--diff-filter=U", cwd=repo).split()
    with_markers = [
        f for f in ("chilli.md", "shopping.md")
        if (repo / f).is_file() and any(is_marker(line) for line in (repo / f).read_text().splitlines())
    ]
    start = f"\nYour practice repo is still in the middle of merging {name} (`git status` says so). "
    finish = (
        "Or, to back out and start that merge again, run `git merge --abort`. "
        f"Then make the bundle again:\n  {BUNDLE_CMD}"
    )
    if unmerged:
        files = " and ".join(unmerged)
        add = " ".join(unmerged)
        return start + (
            f"{files} still {'has' if len(unmerged) == 1 else 'have'} a conflict. Fix the file, delete the "
            f"marker lines, save, then run `git add {add}` and `git commit --no-edit`. " + finish
        )
    if with_markers:
        files = " and ".join(with_markers)
        return start + (
            f"You ran `git add`, but {files} still {'has' if len(with_markers) == 1 else 'have'} marker "
            f"lines (<<<<<<<, ======= or >>>>>>>). Delete them, save, run `git add {' '.join(with_markers)}` "
            "again, then `git commit --no-edit`. " + finish
        )
    return start + (
        "The conflicts are fixed but the merge isn't committed yet. Finish it with `git commit --no-edit`, "
        f"then make the bundle again:\n  {BUNDLE_CMD}"
    )


def branch_note() -> str:
    """Advice when the practice repo isn't on main (never in CI)."""
    repo = practice_repo()
    if repo is None or merge_in_progress():
        return ""
    current = git("branch", "--show-current", cwd=repo).strip()
    if current and current != "main":
        return (
            f"\nYour practice repo is on the `{current}` branch, not main. Merges go into the branch "
            "you're on, so switch back first with `git switch main`."
        )
    return ""


# --------------------------------------------------------------------------- messages


def not_merged_message(answer: Path, task: Task) -> str:
    """main in the bundle has no merge commit joining the task's branch."""
    start = f"main in your bundle hasn't merged the `{task.branch}` branch yet. "
    if stale(answer, task):
        return start + STALE_NOTE
    in_bundle = task.bo_line in show(answer, "chilli.md") + show(answer, "shopping.md")
    if in_bundle and task.tip not in subjects(answer):
        start = (
            f"Bo's line `{task.bo_line}` is on main in your bundle, but main's history has no merge "
            f"commit joining the `{task.branch}` branch. A merge commit has two parents, one from each "
            "branch; copying the change by hand (or `git merge --squash`) doesn't make one. "
        )
    note = in_progress_note()
    if note:  # finishing (or aborting) that merge comes first
        return start + note.lstrip("\n")
    files = " ".join(dict.fromkeys(f for f, _ in task.files))
    return start + (
        f"From inside .scenarios/git-conflicts, on main, run `git merge {task.branch}`, fix the conflict, "
        f"then `git add {files}` and `git commit --no-edit`. Make the bundle again:\n  {BUNDLE_CMD}"
        + branch_note()
    )


def markers_message(answer: Path, task: Task, found: list[tuple]) -> str:
    """Conflict markers are committed in the task's part of the files."""
    places = [where(f, s) for f, s in found]
    start = (
        f"{' and '.join(places)} on main in your bundle still "
        f"{'has' if len(places) == 1 else 'have'} conflict marker lines (<<<<<<<, ======= or >>>>>>>). "
    )
    if stale(answer, task):
        return start + STALE_NOTE
    files = " and ".join(dict.fromkeys(f for f, _ in found))
    return start + (
        "They were committed, so that merge is over and `git merge --abort` won't work now. "
        f"In .scenarios/git-conflicts, open {files}, keep the lines you want, delete the marker lines "
        "and save. Then commit the fix and make the bundle again:\n"
        f"  git commit -am \"Remove conflict markers\"\n  {BUNDLE_CMD}" + in_progress_note()
    )


def fix_message(answer: Path, task: Task, problem: str, file: str) -> str:
    """The merge is done but the content is wrong: fix it with a normal commit."""
    if stale(answer, task):
        return problem + "\n" + STALE_NOTE
    return problem + (
        f"\nThe merge is already committed, so fix it with a normal commit: in .scenarios/git-conflicts, "
        f"edit {file}, save, then:\n  git commit -am \"Fix the {task.branch} merge\"\n  {BUNDLE_CMD}"
    )


def check_merged_and_clean(answer: Path, task: Task, only: str | None = None) -> None:
    """Shared first steps of every content check: merged, and no markers in this task's part
    (of file `only`, if given)."""
    if not merged(answer, task):
        fail(not_merged_message(answer, task), see=task.see)
    found = owned_markers(answer, task, only)
    if found:
        fail(markers_message(answer, task, found), see="lesson.md#when-the-markers-got-committed")


def check_merge_commit(answer: Path, task: Task) -> None:
    """The task's "is it merged?" check."""
    if not merged(answer, task):
        fail(not_merged_message(answer, task), see=task.see)


@pytest.fixture(scope="module")
def answer():
    """A fresh clone of the learner's bundle, on main."""
    bundle = work_dir() / "answer.bundle"
    if not bundle.is_file():
        fail(
            "work/git-conflicts/answer.bundle doesn't exist yet. From inside .scenarios/git-conflicts run:\n"
            f"  {BUNDLE_CMD}" + in_progress_note(),
            see="lesson.md#handing-in-your-work-git-bundle",
        )
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / "answer"
        if not git_ok("clone", "--quiet", "--branch", "main", str(bundle), str(dest), cwd=Path(tmp)):
            fail(
                "answer.bundle can't be opened, or it has no `main` branch. Make it again from inside "
                f".scenarios/git-conflicts with:\n  {BUNDLE_CMD}",
                see="lesson.md#handing-in-your-work-git-bundle",
            )
        if not (dest / "chilli.md").is_file():
            fail(
                "answer.bundle doesn't contain the practice repo (there's no chilli.md in it). It was "
                "probably made from the course folder. Run `pwd` to check where you are, `cd "
                f".scenarios/git-conflicts`, then:\n  {BUNDLE_CMD}",
                see="lesson.md#moving-between-the-two-repos",
            )
        yield dest
