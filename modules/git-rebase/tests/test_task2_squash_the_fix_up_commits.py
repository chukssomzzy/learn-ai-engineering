"""Squash the fix-up commits"""

from _bundle import (
    BUNDLE_CMD,
    LOST_NOTE,
    RECIPE,
    SOUP_LINE,
    SOUP_NO_PRICE,
    TITLE,
    TITLE_TYPO,
    UNDO_NOTE,
    answer,  # noqa: F401 - pytest fixture
    commit_list,
    find,
    leftover_fixups,
    lines,
    menu_commit,
    method_commit,
    notes,
    own_commits,
    recipe_commit,
    show,
    task2_done,
)
from course.testing import expect, fail

OPTIONAL = False

SEE = "lesson.md#task-2-squash-the-fix-up-commits"
SEE_FIXUP = "lesson.md#squash-and-fixup"

TODO = (
    "  pick 1a2b3c4 Add a tomato soup recipe\n"
    "  fixup 5e6f7a8 fix typo\n"
    "  pick 9b0c1d2 wip\n"
    "  pick 3e4f5a6 menu\n"
    "  fixup 7b8c9d0 oops\n"
    "  pick 1e2f3a4 Add the wifi details\n"
)


def check_no_fixups(answer) -> None:
    left = leftover_fixups(answer)
    if not left:
        return
    if any(c.subject.startswith(("fixup!", "squash!", "amend!")) for c in left):
        fail(
            "soup in your bundle still has `git commit --fixup` commits:\n" + commit_list(left)
            + "\nThey're only squashed when you rebase with --autosquash. From inside .scenarios/git-rebase "
            f"run `git rebase -i --autosquash main`, save and close the todo list, then make the bundle "
            f"again:\n  {BUNDLE_CMD}" + notes(answer, task2_done),
            see="lesson.md#bonus-git-commit---fixup-and---autosquash",
        )
    fail(
        "soup in your bundle still has its fix-up commits:\n" + commit_list(left)
        + "\nSquash each one into the commit it fixes. From inside .scenarios/git-rebase run "
        "`git rebase -i main`. In the todo list, change `oops` from pick to fixup (it's already right below "
        "`menu`), move the `fix typo` line up to just below `Add a tomato soup recipe` and change it to "
        "fixup too, so the list reads (your hashes differ):\n" + TODO
        + f"Save and close the file, then make the bundle again:\n  {BUNDLE_CMD}" + notes(answer, task2_done),
        see=SEE_FIXUP,
    )


def test_fixup_commits_are_gone(answer):
    """"fix typo" and "oops" are no longer commits of their own"""
    check_no_fixups(answer)


def test_each_fix_is_inside_the_commit_it_fixes(answer):
    """the typo fix is in the recipe commit, the price is in the menu commit"""
    check_no_fixups(answer)
    recipe = recipe_commit(answer)
    if recipe is None or menu_commit(answer) is None:
        fail(
            "soup in your bundle has lost a commit: there's no commit that adds soup.md, or none that puts "
            "the soup on the menu. soup's own commits now:\n" + commit_list(own_commits(answer)) + LOST_NOTE
            + notes(answer, task2_done),
            see="lesson.md#undoing-a-botched-rebase",
        )
    if TITLE not in lines(show(answer, recipe.sha, "soup.md")):
        if TITLE_TYPO in lines(show(answer, "soup", "soup.md")):
            fail(
                f"soup.md on soup still starts with `{TITLE_TYPO}`: the \"fix typo\" commit was dropped, not "
                "squashed. Deleting a line in the todo list (or changing it to drop) throws that commit "
                "away; to squash it, keep the line and change pick to fixup." + LOST_NOTE
                + notes(answer, task2_done),
                see=SEE_FIXUP,
            )
        holder = find(answer, "soup.md", lambda text: TITLE in lines(text))
        fail(
            f"The typo fix ended up in \"{holder.subject if holder else 'another commit'}\" instead of "
            f"\"{RECIPE}\", so the recipe commit still has `{TITLE_TYPO}`. fixup melds a commit into the one "
            "just ABOVE it in the todo list, so move the `fix typo` line to just below "
            f"`{RECIPE}` before you change it to fixup." + UNDO_NOTE + notes(answer, task2_done),
            see=SEE_FIXUP,
        )
    menu = menu_commit(answer)
    if SOUP_LINE not in lines(show(answer, menu.sha, "menu.md")):
        if SOUP_NO_PRICE in lines(show(answer, "soup", "menu.md")):
            fail(
                f"menu.md on soup has `{SOUP_NO_PRICE}` with no price: the \"oops\" commit was dropped, not "
                "squashed. To squash it, keep its line in the todo list and change pick to fixup."
                + LOST_NOTE + notes(answer, task2_done),
                see=SEE_FIXUP,
            )
        holder = find(answer, "menu.md", lambda text: SOUP_LINE in lines(text))
        fail(
            f"The soup's price ended up in \"{holder.subject if holder else 'another commit'}\" instead of the "
            f"commit that puts the soup on the menu (\"{menu.subject}\"). fixup melds a commit into the one "
            "just ABOVE it in the todo list, so `oops` must sit right below `menu`." + UNDO_NOTE
            + notes(answer, task2_done),
            see=SEE_FIXUP,
        )


def test_the_real_work_is_still_three_commits(answer):
    """the recipe, the cooking steps and the menu are still three separate commits"""
    check_no_fixups(answer)
    found = {"the recipe": recipe_commit(answer), "the cooking steps": method_commit(answer),
             "the menu line": menu_commit(answer)}
    missing = [name for name, c in found.items() if c is None]
    if missing:
        fail(
            f"soup in your bundle has lost {' and '.join(missing)}. soup's own commits now:\n"
            + commit_list(own_commits(answer)) + LOST_NOTE + notes(answer, task2_done),
            see="lesson.md#undoing-a-botched-rebase",
        )
    names = list(found)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            expect(
                found[a].sha != found[b].sha,
                f"{a.capitalize()} and {b} are now one commit (\"{found[a].subject}\"): too much was "
                "squashed. Only the fix-ups (\"fix typo\" and \"oops\") should be melded into other commits; "
                "keep pick on the others." + UNDO_NOTE + notes(answer, task2_done),
                see=SEE,
            )
