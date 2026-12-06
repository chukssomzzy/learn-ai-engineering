"""Reword unclear messages"""

from _bundle import (
    BUNDLE_CMD,
    LOST_NOTE,
    MENU_NEW,
    MENU_OLD,
    METHOD_NEW,
    METHOD_OLD,
    answer,  # noqa: F401 - pytest fixture
    commit_list,
    menu_commit,
    method_commit,
    notes,
    own_commits,
    same,
    task3_done,
)
from course.testing import fail

OPTIONAL = False

SEE = "lesson.md#task-3-reword-unclear-messages"
SEE_REWORD = "lesson.md#reword"

HOW = (
    "From inside .scenarios/git-rebase run `git rebase -i main` and change pick to reword on the "
    f"`{METHOD_OLD}` and `{MENU_OLD}` lines. Save and close. Git then opens each commit's message in turn: "
    "replace the first line with the new message, save and close. Then make the bundle again:\n"
    f"  {BUNDLE_CMD}"
)


def check(answer, commit, what: str, old: str, new: str) -> None:
    if commit is None:
        fail(
            f"soup in your bundle has no commit that adds {what} any more. soup's own commits now:\n"
            + commit_list(own_commits(answer)) + LOST_NOTE + notes(answer, task3_done),
            see="lesson.md#undoing-a-botched-rebase",
        )
    if same(commit.subject, new):
        return
    if same(commit.subject, old):
        fail(
            f"The commit that adds {what} is still called \"{commit.subject}\", which doesn't say what it does. "
            f"Reword it to exactly:\n  {new}\n" + HOW + notes(answer, task3_done),
            see=SEE_REWORD,
        )
    fail(
        f"The commit that adds {what} is called \"{commit.subject}\". The team's message for it is exactly:\n"
        f"  {new}\n" + HOW.replace(f"`{METHOD_OLD}` and `{MENU_OLD}` lines", f"\"{commit.subject}\" line")
        + notes(answer, task3_done),
        see=SEE,
    )


def test_cooking_steps_commit_is_reworded(answer):
    """the "wip" commit is now "Add the cooking steps\""""
    check(answer, method_commit(answer), "the cooking steps to soup.md", METHOD_OLD, METHOD_NEW)


def test_menu_commit_is_reworded(answer):
    """the "menu" commit is now "Put the soup on the menu\""""
    check(answer, menu_commit(answer), "the soup to menu.md", MENU_OLD, MENU_NEW)
