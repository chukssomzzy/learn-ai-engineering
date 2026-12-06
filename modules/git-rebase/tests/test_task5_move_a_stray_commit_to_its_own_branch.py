"""Move a stray commit to its own branch"""

from _bundle import (
    BUNDLE_CMD,
    WIFI,
    WIFI_LINE,
    answer,  # noqa: F401 - pytest fixture
    changed_files,
    commit_list,
    has_branch,
    lines,
    notes,
    own_commits,
    show,
    task5_done,
    wifi_commit,
)
from course.testing import fail

OPTIONAL = True

SEE = "lesson.md#task-5-move-a-stray-commit-to-its-own-branch"
COPY = (
    "  git switch -c wifi main\n  git cherry-pick <hash>\n  git switch soup\n"
)


def find_it(answer) -> str:
    """Where to get the wifi commit's hash from."""
    if wifi_commit(answer) is not None:
        return f"`git log --oneline main..soup` shows the \"{WIFI}\" commit's hash."
    return (
        f"soup doesn't have the \"{WIFI}\" commit any more, but Git still does: `git reflog` lists it on a line "
        f"ending in \"{WIFI}\", with its hash at the start."
    )


def test_wifi_commit_has_its_own_branch(answer):
    """a `wifi` branch, made from main, has just the wifi commit"""
    if not has_branch(answer, "wifi"):
        fail(
            f"Your bundle has no `wifi` branch yet. {find_it(answer)} From inside .scenarios/git-rebase, copy "
            "that commit onto a new branch made from main:\n" + COPY
            + f"then make the bundle again:\n  {BUNDLE_CMD}" + notes(answer, task5_done),
            see=SEE,
        )
    extra = own_commits(answer, "wifi")
    if not extra:
        fail(
            f"The `wifi` branch in your bundle has no commits of its own yet: it's the same as main. "
            f"{find_it(answer)} From inside .scenarios/git-rebase run `git switch wifi` and "
            f"`git cherry-pick <hash>`, then make the bundle again:\n  {BUNDLE_CMD}" + notes(answer, task5_done),
            see=SEE,
        )
    if len(extra) > 1:
        fail(
            f"The `wifi` branch in your bundle has {len(extra)} commits that main doesn't have:\n"
            + commit_list(extra)
            + "\nIt should have just the wifi commit, so it was probably made from soup instead of main. "
            f"Make it again from main. {find_it(answer)} Then, from inside .scenarios/git-rebase:\n"
            "  git switch main\n  git branch -D wifi\n" + COPY
            + f"and make the bundle again:\n  {BUNDLE_CMD}" + notes(answer, task5_done),
            see=SEE,
        )
    files = changed_files(answer, extra[0])
    if files != ["wifi.md"] or WIFI_LINE not in lines(show(answer, "wifi", "wifi.md")):
        fail(
            f"The commit on `wifi` should add wifi.md and nothing else, but it changes: {', '.join(files)}. "
            f"Copy the \"{WIFI}\" commit itself with cherry-pick. {find_it(answer)} Then, from inside "
            ".scenarios/git-rebase:\n  git switch main\n  git branch -D wifi\n" + COPY
            + f"and make the bundle again:\n  {BUNDLE_CMD}" + notes(answer, task5_done),
            see=SEE,
        )


def test_soup_no_longer_has_the_wifi_commit(answer):
    """soup no longer has the wifi commit"""
    if wifi_commit(answer) is not None or show(answer, "soup", "wifi.md") is not None:
        fail(
            f"soup in your bundle still has the \"{WIFI}\" commit. Once it's safe on the wifi branch, drop it "
            "from soup: from inside .scenarios/git-rebase run `git switch soup` and `git rebase -i main`, "
            f"change pick to drop on the \"{WIFI}\" line (or delete that line), save and close. Then make the "
            f"bundle again:\n  {BUNDLE_CMD}" + notes(answer, task5_done),
            see="lesson.md#reorder-and-drop",
        )
