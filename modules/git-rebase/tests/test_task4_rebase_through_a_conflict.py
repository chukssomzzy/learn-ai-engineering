"""Rebase through a conflict"""

from _bundle import (
    BUNDLE_CMD,
    PRICES,
    SOUP_LINE,
    TEA_NEW,
    TEA_OLD,
    TOASTIE_NEW,
    TOASTIE_OLD,
    UNDO_NOTE,
    answer,  # noqa: F401 - pytest fixture
    bullet_list,
    contains,
    food,
    has_markers,
    has_soup_line,
    item,
    lines,
    notes,
    show,
    soup_line_right,
    soup_lines,
    soup_merges,
    subjects,
    task4_done,
)
from course.testing import expect, fail

OPTIONAL = False

SEE = "lesson.md#task-4-rebase-through-a-conflict"
SEE_SIDES = "lesson.md#ours-and-theirs-are-swapped"
FIX_COMMIT = (
    "The rebase is already finished, so fix it with a normal commit: in .scenarios/git-rebase, on soup, "
    "edit menu.md, save, then:\n  git commit -am \"Fix the menu after the rebase\"\n  " + BUNDLE_CMD
)


def prices_message(answer) -> str:
    return (
        f"main in your bundle doesn't have Ada's \"{PRICES}\" commit yet. From inside .scenarios/git-rebase, "
        "merge her branch into main, then go back to soup and rebase:\n"
        "  git switch main\n  git merge --no-ff --no-edit prices\n  git switch soup\n  git rebase main\n"
        f"Solve the conflict, then make the bundle again:\n  {BUNDLE_CMD}" + notes(answer, task4_done)
    )


def check_rebased(answer) -> None:
    """Shared first steps: Ada's prices are on main, and soup sits on top of that main."""
    if PRICES not in subjects(answer, "main"):
        fail(prices_message(answer), see=SEE)
    for merge in soup_merges(answer):
        fail(
            f"soup in your bundle has a merge commit (\"{merge.subject}\"): main was merged into soup instead "
            "of soup being rebased onto it. From inside .scenarios/git-rebase run `git switch soup` and "
            "`git rebase main` (a rebase leaves merge commits out), solve the conflict, then make the bundle "
            f"again:\n  {BUNDLE_CMD}" + notes(answer, task4_done),
            see="lesson.md#rebase-or-merge",
        )
    if not contains(answer, "main", "soup"):
        fail(
            "main has Ada's prices now, but soup in your bundle doesn't sit on top of it yet. From inside "
            ".scenarios/git-rebase run:\n  git switch soup\n  git rebase main\n"
            f"Solve the conflict, then make the bundle again:\n  {BUNDLE_CMD}" + notes(answer, task4_done),
            see=SEE,
        )


def test_main_has_adas_prices(answer):
    """main has Ada's "Update the prices" commit"""
    if PRICES not in subjects(answer, "main"):
        fail(prices_message(answer), see=SEE)


def test_soup_sits_on_top_of_the_new_main(answer):
    """soup was rebased onto the new main"""
    check_rebased(answer)


def test_menu_keeps_both_changes(answer):
    """the menu has Ada's new prices and your soup, with no conflict markers"""
    check_rebased(answer)
    menu = show(answer, "soup", "menu.md")
    marked = [f for f in ("menu.md", "soup.md") if has_markers(show(answer, "soup", f))]
    if marked:
        fail(
            f"{' and '.join(marked)} on soup in your bundle still {'has' if len(marked) == 1 else 'have'} "
            "conflict marker lines (<<<<<<<, ======= or >>>>>>>): they were added and the rebase went on. "
            "Open the file, keep the lines you want, delete the marker lines and save. "
            + FIX_COMMIT.replace("edit menu.md", f"edit {' and '.join(marked)}") + notes(answer, task4_done),
            see=SEE,
        )
    got = food(menu)
    norm = [item(line) for line in got]  # "* Tomato Soup: 3.50" counts as "- Tomato soup: 3.50"
    if item(TOASTIE_NEW) in norm and not has_soup_line(menu):
        fail(
            f"The menu on soup has Ada's `{TOASTIE_NEW}` but your `{SOUP_LINE}` is gone: the conflict was "
            "solved by keeping only the HEAD side (or \"Accept Current Change\"). In a rebase the sides are "
            "swapped: HEAD is main's version, and your own commit is the other side, the one whose >>>>>>> "
            "line names your commit. Here you needed both: Ada's toastie price and your soup line."
            + UNDO_NOTE + notes(answer, task4_done),
            see=SEE_SIDES,
        )
    if item(TOASTIE_OLD) in norm and item(TOASTIE_NEW) not in norm:
        fail(
            f"The menu on soup says `{TOASTIE_OLD}`, so Ada's new price (`{TOASTIE_NEW}`) was undone: the "
            "conflict was solved by keeping only your side. Keep Ada's toastie line and your soup line. "
            + FIX_COMMIT + notes(answer, task4_done),
            see=SEE_SIDES,
        )
    if item(TOASTIE_OLD) in norm and item(TOASTIE_NEW) in norm:
        fail(
            f"The menu on soup has two toastie lines, `{TOASTIE_NEW}` and `{TOASTIE_OLD}` (that's what "
            f"\"Accept Both Changes\" does here). Keep only Ada's `{TOASTIE_NEW}`. "
            + FIX_COMMIT + notes(answer, task4_done),
            see=SEE,
        )
    soup = soup_lines("\n".join(got))
    if soup and not soup_line_right("\n".join(got)):
        fail(
            f"Your soup line is in menu.md on soup, but it reads `{soup[0]}` and should be exactly "
            f"`{SOUP_LINE}` (capital letters and the bullet don't matter; the words and the price do). "
            "Correct that line. " + FIX_COMMIT + notes(answer, task4_done),
            see=SEE,
        )
    expected = [TOASTIE_NEW, SOUP_LINE]
    expect(
        sorted(norm) == sorted(item(line) for line in expected),
        "\"## Food\" in menu.md on soup should be exactly Ada's toastie line and your soup line:\n"
        f"{bullet_list(expected)}\nYour bundle has:\n{bullet_list(got)}\n" + FIX_COMMIT
        + notes(answer, task4_done),
        see=SEE,
    )
    expect(
        any(item(line) == item(TEA_NEW) for line in lines(menu)),
        f"The menu on soup lost Ada's other change: tea should be `{TEA_NEW}`"
        + (f", not `{TEA_OLD}`" if TEA_OLD in lines(menu) else "") + ". " + FIX_COMMIT + notes(answer, task4_done),
        see=SEE,
    )
