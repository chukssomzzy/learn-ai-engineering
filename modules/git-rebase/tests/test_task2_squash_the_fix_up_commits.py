"""Squash the fix-up commits"""

from _bundle import (
    BUNDLE_CMD,
    LOST_NOTE,
    RECIPE,
    SEE_UNDO,
    SOUP_NO_PRICE,
    TITLE,
    TITLE_TYPO,
    UNDO_NOTE,
    WIFI,
    answer,  # noqa: F401 - pytest fixture
    changed_files,
    commit_list,
    extra_commits,
    find,
    leftover_fixups,
    lines,
    menu_commit,
    method_commit,
    notes,
    only_its_commits,
    only_wifi,
    own_commits,
    recipe_commit,
    same,
    show,
    soup_priced,
    task2_done,
    wifi_commit,
    wifi_kept,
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


def check_fixes_in_place(answer) -> None:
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
    if not soup_priced(show(answer, menu.sha, "menu.md")):
        if not soup_priced(show(answer, "soup", "menu.md")):
            fail(
                f"menu.md on soup has `{SOUP_NO_PRICE}` with no price: the \"oops\" commit was dropped, not "
                "squashed. To squash it, keep its line in the todo list and change pick to fixup."
                + LOST_NOTE + notes(answer, task2_done),
                see=SEE_FIXUP,
            )
        holder = find(answer, "menu.md", soup_priced)
        fail(
            f"The soup's price ended up in \"{holder.subject if holder else 'another commit'}\" instead of the "
            f"commit that puts the soup on the menu (\"{menu.subject}\"). fixup melds a commit into the one "
            "just ABOVE it in the todo list, so `oops` must sit right below `menu`." + UNDO_NOTE
            + notes(answer, task2_done),
            see=SEE_FIXUP,
        )


def test_each_fix_is_inside_the_commit_it_fixes(answer):
    """the typo fix is in the recipe commit, the price is in the menu commit"""
    check_fixes_in_place(answer)


def check_three_separate(answer) -> None:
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


def test_the_real_work_is_still_three_commits(answer):
    """the recipe, the cooking steps and the menu are still three separate commits"""
    check_three_separate(answer)


def test_the_wifi_commit_is_still_its_own(answer):
    """"Add the wifi details" is still a commit of its own"""
    check_fixes_in_place(answer)
    check_three_separate(answer)
    if wifi_kept(answer):
        return
    wifi = wifi_commit(answer)
    if wifi is None:
        fail(
            f"soup in your bundle has lost the \"{WIFI}\" commit (wifi.md is gone): its line was deleted from "
            "the todo list, or changed to drop. Only \"fix typo\" and \"oops\" should change in Task 2; keep "
            f"pick on the \"{WIFI}\" line. (It doesn't belong on soup, but optional Task 5 moves it to its own "
            "branch first, so it's never lost.)" + LOST_NOTE + notes(answer, task2_done),
            see=SEE_UNDO,
        )
    if not only_wifi(answer, wifi):
        others = [f for f in changed_files(answer, wifi) if f != "wifi.md"]
        if not same(wifi.subject, WIFI):
            fail(
                f"The wifi details were squashed into \"{wifi.subject}\": that commit now adds wifi.md as well "
                f"as its own change to {', '.join(others)}, and \"{WIFI}\" is no longer a commit of its own. "
                "The `fixup` (or `squash`) went on the wifi line too. Only \"fix typo\" and \"oops\" should be "
                f"fixups; keep pick on the \"{WIFI}\" line." + UNDO_NOTE + notes(answer, task2_done),
                see=SEE_FIXUP,
            )
        fail(
            f"The \"{WIFI}\" commit should add wifi.md and nothing else, but it also changes "
            f"{', '.join(others)}: another commit was melded into it. fixup melds a commit into the one just "
            "ABOVE it in the todo list, so each fix-up must sit right below the commit it fixes."
            + UNDO_NOTE + notes(answer, task2_done),
            see=SEE_FIXUP,
        )
    fail(
        f"The commit that adds wifi.md is now called \"{wifi.subject}\" instead of \"{WIFI}\". Only \"wip\" "
        "and \"menu\" get new messages. Put it back: from inside .scenarios/git-rebase run `git rebase -i main`, "
        f"change pick to reword on that line, save and close, then write `{WIFI}` as the message. Then make "
        f"the bundle again:\n  {BUNDLE_CMD}" + notes(answer, task2_done),
        see="lesson.md#reword",
    )


def test_soup_has_exactly_its_four_commits(answer):
    """soup has exactly four commits of its own: recipe, cooking steps, menu, wifi"""
    check_no_fixups(answer)
    if only_its_commits(answer):
        return
    fail(
        "soup in your bundle has commits besides the recipe, the cooking steps, the menu and the wifi "
        "details:\n" + commit_list(extra_commits(answer))
        + "\nAfter Task 2, soup should have exactly four commits of its own. soup's own commits now:\n"
        + commit_list(own_commits(answer))
        + "\nIf one of the extra commits repairs another, squash it in: from inside .scenarios/git-rebase run "
        "`git rebase -i main`, move its line to just below the commit it repairs and change pick to fixup. "
        f"Save and close, then make the bundle again:\n  {BUNDLE_CMD}" + notes(answer, task2_done),
        see=SEE_FIXUP,
    )
