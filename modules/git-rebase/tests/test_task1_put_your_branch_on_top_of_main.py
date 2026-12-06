"""Put your branch on top of main"""

from _bundle import (
    BUNDLE_CMD,
    LOST_NOTE,
    PRICES,
    RESET_CMD,
    SEE_UNDO,
    TEAM,
    answer,  # noqa: F401 - pytest fixture
    commit_list,
    has_soup_line,
    main_has_soup_work,
    notes,
    own_commits,
    show,
    soup_merges,
    soup_work_kept,
    subjects,
    task1_done,
)
from course.testing import expect, fail

OPTIONAL = False

SEE = "lesson.md#task-1-put-your-branch-on-top-of-main"


def test_main_only_has_the_teams_work(answer):
    """main still has only the team's commits"""
    found = subjects(answer, "main")
    for subject in TEAM:
        expect(
            subject in found,
            f"main in your bundle is missing the team's commit \"{subject}\". main should keep all of its "
            f"own history. From the course folder, start over with `{RESET_CMD}`." + notes(answer, task1_done),
            see=SEE,
        )
    if main_has_soup_work(answer):
        fail(
            "main in your bundle has your soup work on it (soup.md or wifi.md is there). A rebase or merge "
            "changes the branch you're ON, so you were probably on main when you ran it. Put main back from "
            "inside .scenarios/git-rebase:\n  git switch main\n  git reset --hard ORIG_HEAD\n"
            "(ORIG_HEAD is where main was before that command; if you've done more since, `git reflog main` "
            "shows where main has been.) Then `git switch soup`, `git rebase main`, and make the bundle "
            f"again:\n  {BUNDLE_CMD}" + notes(answer, task1_done),
            see=SEE_UNDO,
        )


def test_soup_sits_on_top_of_main(answer):
    """soup's history starts from main's newest commit"""
    found = subjects(answer, "soup")
    expect(
        all(s in found for s in TEAM),
        "soup in your bundle doesn't sit on top of main yet: its history doesn't have main's newer "
        f"commits (\"{TEAM[1]}\", \"{TEAM[2]}\"). From inside .scenarios/git-rebase run:\n"
        f"  git switch soup\n  git rebase main\nthen make the bundle again:\n  {BUNDLE_CMD}"
        + notes(answer, task1_done),
        see=SEE,
    )


def test_soup_is_a_straight_line(answer):
    """soup has no merge commits: it was rebased, not merged"""
    for merge in soup_merges(answer):
        fail(
            f"soup in your bundle has a merge commit (\"{merge.subject}\"), so main was merged into soup "
            "instead of soup being rebased onto main. The point of this module is a straight line of "
            "commits. A rebase leaves merge commits out, so from inside .scenarios/git-rebase run:\n"
            f"  git switch soup\n  git rebase main\nthen make the bundle again:\n  {BUNDLE_CMD}"
            + notes(answer, task1_done),
            see="lesson.md#rebase-or-merge",
        )


def test_soup_keeps_all_its_work(answer):
    """soup still has the recipe, the cooking steps and the menu line"""
    if soup_work_kept(answer):
        return
    sides = ""
    if not has_soup_line(show(answer, "soup", "menu.md")) and PRICES in subjects(answer, "main"):
        sides = (
            "\nIf the soup line went missing in Task 4's conflict, it was probably solved by keeping only the "
            "HEAD side (\"Accept Current Change\"). In a rebase the sides are swapped: HEAD is main's version, "
            "and your own commit is the other side."
        )
    fail(
        "soup in your bundle has lost some of its work: it should still have soup.md (with its "
        "\"## Method\" part) and a \"- Tomato soup\" line in menu.md. A commit was probably dropped, or "
        "skipped with `git rebase --skip`, during a rebase. soup's own commits now:\n"
        + commit_list(own_commits(answer)) + sides + LOST_NOTE + notes(answer, task1_done),
        see=SEE_UNDO,
    )
