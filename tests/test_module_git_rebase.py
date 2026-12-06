"""git-rebase: the module's checks, driven through the CLI."""

import json
import shutil

import pytest
from helpers import commit_all, course, git, start
from solutions import git_rebase as sol

SLUG = "git-rebase"
NONE_DONE = {1: False, 2: False, 3: False, 4: False, 5: False}


def task_status(learner, tmp_path) -> dict[int, bool]:
    report = tmp_path / "report.json"
    course(learner, "check", SLUG, "--json", str(report))
    module = json.loads(report.read_text())["modules"][0]
    return {t["number"]: t["passed"] for t in module["tasks"]}


def check(learner):
    return course(learner, "check", SLUG)


def done_up_to(n: int) -> dict[int, bool]:
    return {k: k <= n for k in NONE_DONE}


def test_reference_solution_passes_locally_and_in_ci(learner, tmp_path):
    start(learner, SLUG)
    repo = sol.scenario(learner)
    assert (repo / ".git").is_dir()
    assert git(repo, "branch", "--show-current").strip() == "soup"
    r = check(learner)
    assert r.returncode == 1 and "answer.bundle doesn't exist yet" in r.stdout, r.stdout
    assert "(after the task above)" in r.stdout  # Task 2 folded until Task 1 passes

    sol.task1(learner)  # task 1 alone is a quick win
    assert task_status(learner, tmp_path) == done_up_to(1)
    r = check(learner)
    assert "still has its fix-up commits" in r.stdout, r.stdout

    sol.task2(learner)
    assert task_status(learner, tmp_path) == done_up_to(2)
    sol.task3(learner)
    assert task_status(learner, tmp_path) == done_up_to(3)
    sol.task4(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert task_status(learner, tmp_path) == done_up_to(4)  # optional not needed

    commit_all(learner, "Tidy the soup branch")
    shutil.rmtree(learner / ".scenarios")  # CI has no practice repo: the committed files must pass
    assert course(learner, "ci").returncode == 0


def test_optional_task_can_be_completed(learner, tmp_path):
    start(learner, SLUG)
    sol.solve(learner)
    sol.task5(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert task_status(learner, tmp_path) == done_up_to(5)
    commit_all(learner, "Move the wifi commit")
    shutil.rmtree(learner / ".scenarios")
    assert course(learner, "ci", "--progress-dir", str(tmp_path / "ci")).returncode == 0


def test_merging_main_instead_of_rebasing_is_named(learner, tmp_path):
    start(learner, SLUG)
    repo = sol.scenario(learner)
    git(repo, "merge", "-q", "--no-ff", "--no-edit", "main")
    sol.bundle(learner)
    r = check(learner)
    assert "soup in your bundle has a merge commit (\"Merge branch 'main' into soup\")" in r.stdout, r.stdout
    assert task_status(learner, tmp_path) == NONE_DONE

    # following the advice fixes it: a rebase leaves the merge out
    git(repo, "rebase", "-q", "main")
    sol.bundle(learner)
    assert task_status(learner, tmp_path) == done_up_to(1)


def test_rebasing_main_onto_soup_is_named(learner):
    start(learner, SLUG)
    repo = sol.scenario(learner)
    git(repo, "switch", "-q", "main")
    git(repo, "rebase", "-q", "soup")  # the wrong way round
    sol.bundle(learner)
    r = check(learner)
    assert "main in your bundle has your soup work on it" in r.stdout, r.stdout
    assert "git reset --hard ORIG_HEAD" in r.stdout, r.stdout

    git(repo, "reset", "-q", "--hard", "ORIG_HEAD")  # following the advice
    sol.task1(learner)
    assert "has your soup work on it" not in check(learner).stdout


def test_rebase_on_the_wrong_branch_is_explained(learner):
    start(learner, SLUG)
    repo = sol.scenario(learner)
    git(repo, "switch", "-q", "main")
    git(repo, "rebase", "-q", "main")  # "Current branch main is up to date."
    sol.bundle(learner)
    r = check(learner)
    assert "doesn't sit on top of main yet" in r.stdout, r.stdout
    assert "on the `main` branch" in r.stdout and "git switch soup" in r.stdout, r.stdout


def test_rebase_in_progress_is_explained(learner, tmp_path):
    start(learner, SLUG)
    sol.task1(learner)
    sol.task2(learner)
    sol.task3(learner)
    repo = sol.start_price_conflict(learner)
    sol.bundle(learner)  # made mid-rebase (detached HEAD): still opens
    r = check(learner)
    assert "middle of a rebase" in r.stdout and "menu.md still has a conflict" in r.stdout, r.stdout
    assert "git rebase --continue" in r.stdout and "git rebase --abort" in r.stdout, r.stdout
    assert task_status(learner, tmp_path) == done_up_to(3)

    git(repo, "add", "menu.md")  # markers added
    assert "still has marker lines" in check(learner).stdout

    sol.resolve(repo / "menu.md", sol.keep_both_changes)
    git(repo, "add", "menu.md")
    assert "Finish it with `git rebase --continue`" in check(learner).stdout
    sol.rebase_continue(learner)
    sol.bundle(learner)
    assert task_status(learner, tmp_path) == done_up_to(4)


def test_abort_puts_everything_back(learner, tmp_path):
    start(learner, SLUG)
    sol.task1(learner)
    sol.task2(learner)
    sol.task3(learner)
    repo = sol.start_price_conflict(learner)
    git(repo, "rebase", "--abort")
    assert not (repo / ".git/rebase-merge").exists()
    sol.bundle(learner)
    r = check(learner)
    assert "doesn't sit on top of it yet" in r.stdout, r.stdout
    assert task_status(learner, tmp_path) == done_up_to(3)


def test_fixups_not_squashed_are_named(learner, tmp_path):
    start(learner, SLUG)
    sol.task1(learner)
    plan = [("reword" if s in sol.RENAMES else "pick", s) for _, s in sol.TIDY]
    sol.rebase_i(learner, [plan[i] for i in (0, 2, 3, 4, 5, 1)], sol.RENAMES)  # reworded, fix-ups still there
    sol.bundle(learner)
    r = check(learner)
    assert "still has its fix-up commits" in r.stdout and "- fix typo" in r.stdout, r.stdout
    assert "fixup 5e6f7a8 fix typo" in r.stdout, r.stdout
    assert task_status(learner, tmp_path) == {**done_up_to(1), 3: True}  # Task 3 doesn't need Task 2


def test_fixup_without_moving_the_line_is_named(learner, tmp_path):
    start(learner, SLUG)
    sol.task1(learner)
    in_place = [(("fixup" if s in ("fix typo", "oops") else "pick"), s) for _, s in sol.TIDY]
    in_place = [in_place[i] for i in (0, 2, 3, 4, 5, 1)]  # the setup's order: fix typo stays last
    sol.rebase_i(learner, in_place)
    sol.bundle(learner)
    r = check(learner)
    assert 'The typo fix ended up in "Add the wifi details"' in r.stdout, r.stdout
    assert "git reset --hard ORIG_HEAD" in r.stdout, r.stdout
    assert task_status(learner, tmp_path) == done_up_to(1)

    git(sol.scenario(learner), "reset", "-q", "--hard", "ORIG_HEAD")  # following the advice
    sol.task2(learner)
    assert task_status(learner, tmp_path) == done_up_to(2)


def test_dropped_fixup_gets_the_reflog_hint(learner, tmp_path):
    start(learner, SLUG)
    sol.task1(learner)
    plan = [(v, s) if s != "fix typo" else ("drop", s) for v, s in sol.TIDY]
    sol.rebase_i(learner, plan)
    sol.bundle(learner)
    r = check(learner)
    assert 'was dropped, not squashed' in r.stdout and "git reflog soup" in r.stdout, r.stdout
    assert task_status(learner, tmp_path) == done_up_to(1)


def test_too_much_squashing_is_named(learner, tmp_path):
    start(learner, SLUG)
    sol.task1(learner)
    plan = [("fixup" if s == "wip" else v, s) for v, s in sol.TIDY]
    sol.rebase_i(learner, plan)
    sol.bundle(learner)
    r = check(learner)
    assert "The recipe and the cooking steps are now one commit" in r.stdout, r.stdout
    assert task_status(learner, tmp_path)[2] is False


def test_messages_not_reworded_are_named(learner, tmp_path):
    start(learner, SLUG)
    sol.task1(learner)
    sol.task2(learner)
    sol.bundle(learner)
    r = check(learner)
    assert 'is still called "wip"' in r.stdout and "Add the cooking steps" in r.stdout, r.stdout
    assert 'is still called "menu"' in r.stdout, r.stdout

    renames = {"wip": "Added cooking stuff", "menu": "Put the soup on the menu."}  # case and "." are fine
    sol.rebase_i(learner, sol.REWORD, renames)
    sol.bundle(learner)
    r = check(learner)
    assert 'is called "Added cooking stuff"' in r.stdout, r.stdout
    assert task_status(learner, tmp_path) == done_up_to(2)


def test_lost_commit_gets_the_reflog_hint_and_orig_head_recovers_it(learner, tmp_path):
    start(learner, SLUG)
    sol.task1(learner)
    plan = [(v, s) for v, s in sol.TIDY if s != "wip"]  # deleting a line drops the commit
    sol.rebase_i(learner, plan)
    sol.bundle(learner)
    r = check(learner)
    assert "has lost some of its work" in r.stdout and "git reset --hard ORIG_HEAD" in r.stdout, r.stdout
    assert task_status(learner, tmp_path) == NONE_DONE

    git(sol.scenario(learner), "reset", "-q", "--hard", "ORIG_HEAD")
    sol.bundle(learner)
    assert task_status(learner, tmp_path) == done_up_to(1)


def test_reflog_entry_recovers_too(learner, tmp_path):
    """The other way back: soup@{1} is where soup was before its last move."""
    start(learner, SLUG)
    sol.task1(learner)
    sol.task2(learner)
    sol.rebase_i(learner, [(v, s) for v, s in sol.REWORD if s != "menu"], sol.RENAMES)  # dropped "menu"
    repo = sol.scenario(learner)
    git(repo, "commit", "-q", "--allow-empty", "-m", "Something else")  # ORIG_HEAD no longer helps
    git(repo, "reset", "-q", "--hard", "soup@{2}")
    sol.bundle(learner)
    assert task_status(learner, tmp_path) == done_up_to(2)


def test_keeping_only_head_side_is_named(learner, tmp_path):
    start(learner, SLUG)
    sol.task1(learner)
    sol.task2(learner)
    sol.task3(learner)
    repo = sol.start_price_conflict(learner)
    sol.resolve(repo / "menu.md", lambda ours, theirs: ours)  # "Accept Current Change": Ada's only
    git(repo, "add", "menu.md")
    sol.rebase_continue(learner, check=False)
    if (repo / ".git/rebase-merge").exists():  # nothing left of the commit: Git suggests --skip
        git(repo, "rebase", "--skip")
    sol.bundle(learner)
    r = check(learner)
    # Task 1 already fails (the soup line is lost), so its message carries the swapped-sides advice
    assert "has lost some of its work" in r.stdout and "git reset --hard ORIG_HEAD" in r.stdout, r.stdout
    assert "keeping only the HEAD side" in r.stdout and "sides are swapped" in r.stdout, r.stdout
    assert task_status(learner, tmp_path)[4] is False


def test_keeping_only_your_side_is_named(learner, tmp_path):
    start(learner, SLUG)
    sol.task1(learner)
    sol.task2(learner)
    sol.task3(learner)
    repo = sol.start_price_conflict(learner)
    sol.resolve(repo / "menu.md", lambda ours, theirs: theirs)  # "Accept Incoming Change": yours only
    sol.continue_rebase(learner, "menu.md")
    sol.bundle(learner)
    r = check(learner)
    assert "so Ada's new price (`- Cheese toastie: 4.20`) was undone" in r.stdout, r.stdout
    assert task_status(learner, tmp_path) == done_up_to(3)

    # following the advice fixes it
    menu = repo / "menu.md"
    menu.write_text(menu.read_text().replace("- Cheese toastie: 4.00", "- Cheese toastie: 4.20"))
    git(repo, "commit", "-q", "-am", "Fix the menu after the rebase")
    sol.bundle(learner)
    assert task_status(learner, tmp_path) == done_up_to(4)


def test_keeping_both_toastie_lines_is_named(learner):
    start(learner, SLUG)
    sol.task1(learner)
    sol.task2(learner)
    sol.task3(learner)
    repo = sol.start_price_conflict(learner)
    sol.resolve(repo / "menu.md", lambda ours, theirs: ours + theirs)  # "Accept Both Changes"
    sol.continue_rebase(learner, "menu.md")
    sol.bundle(learner)
    assert "has two toastie lines" in check(learner).stdout


def test_committed_markers_are_named_and_the_fix_works(learner, tmp_path):
    start(learner, SLUG)
    sol.task1(learner)
    sol.task2(learner)
    sol.task3(learner)
    repo = sol.start_price_conflict(learner)
    sol.continue_rebase(learner, "menu.md")  # markers and all
    sol.bundle(learner)
    r = check(learner)
    assert "menu.md on soup in your bundle still has conflict marker lines" in r.stdout, r.stdout
    assert 'git commit -am "Fix the menu after the rebase"' in r.stdout, r.stdout
    assert task_status(learner, tmp_path) == done_up_to(3)

    sol.resolve(repo / "menu.md", sol.keep_both_changes)
    git(repo, "commit", "-q", "-am", "Fix the menu after the rebase")
    sol.bundle(learner)
    assert task_status(learner, tmp_path) == done_up_to(4)  # the extra commit doesn't break Tasks 2-3


def test_stale_bundle_is_explained(learner):
    start(learner, SLUG)
    sol.bundle(learner)  # bundled before rebasing anything
    git(sol.scenario(learner), "rebase", "-q", "main")
    r = check(learner)
    assert r.returncode == 1 and "made before that" in r.stdout, r.stdout


def test_untouched_repo_has_no_stale_note(learner):
    start(learner, SLUG)
    sol.bundle(learner)
    git(sol.scenario(learner), "commit", "-q", "--allow-empty", "-m", "Something else")
    r = check(learner)
    assert "doesn't sit on top of main yet" in r.stdout, r.stdout
    assert "made before that" not in r.stdout, r.stdout


def test_bundle_from_wrong_folder_is_explained(learner):
    start(learner, SLUG)
    git(learner, "bundle", "create", "-q", "work/git-rebase/answer.bundle", "--all")
    r = check(learner)
    assert r.returncode == 1 and "doesn't contain the practice repo" in r.stdout, r.stdout


def test_bundle_without_soup_is_explained(learner):
    start(learner, SLUG)
    git(sol.scenario(learner), "bundle", "create", "-q", "../../work/git-rebase/answer.bundle", "main")
    r = check(learner)
    assert "has no soup branch" in r.stdout and "--all" in r.stdout, r.stdout


def test_optional_slip_does_not_block(learner, tmp_path):
    start(learner, SLUG)
    sol.solve(learner)
    git(sol.scenario(learner), "branch", "wifi", "soup")  # made from soup, not main
    sol.bundle(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "probably made from soup instead of main" in r.stdout, r.stdout
    assert task_status(learner, tmp_path) == done_up_to(4)

    commit_all(learner, "Tidy soup, wifi half done")
    shutil.rmtree(learner / ".scenarios")  # CI: no practice repo, same result
    assert task_status(learner, tmp_path) == done_up_to(4)
    assert course(learner, "ci").returncode == 0


def test_correct_bundle_survives_scenario_reset(learner, tmp_path):
    start(learner, SLUG)
    sol.solve(learner)
    sol.task5(learner)
    course(learner, "start", SLUG, "--reset-scenario")
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert task_status(learner, tmp_path) == done_up_to(5)


def test_stray_fixup_on_the_wifi_line_is_named(learner, tmp_path):
    start(learner, SLUG)
    sol.task1(learner)
    plan = [("fixup" if s == "Add the wifi details" else v, s) for v, s in sol.TIDY]  # one fixup too many
    sol.rebase_i(learner, plan)
    sol.bundle(learner)
    r = check(learner)
    assert 'The wifi details were squashed into "menu"' in r.stdout, r.stdout
    assert "git reset --hard ORIG_HEAD" in r.stdout, r.stdout
    assert task_status(learner, tmp_path) == done_up_to(1)

    git(sol.scenario(learner), "reset", "-q", "--hard", "ORIG_HEAD")  # following the advice
    sol.task2(learner)
    assert task_status(learner, tmp_path) == done_up_to(2)


def test_dropped_wifi_commit_gets_the_reflog_hint(learner, tmp_path):
    start(learner, SLUG)
    sol.task1(learner)
    sol.rebase_i(learner, [(v, s) for v, s in sol.TIDY if s != "Add the wifi details"])  # line deleted
    sol.bundle(learner)
    r = check(learner)
    assert 'has lost the "Add the wifi details" commit' in r.stdout, r.stdout
    assert "git reflog soup" in r.stdout and "squashed into" not in r.stdout, r.stdout
    assert task_status(learner, tmp_path) == done_up_to(1)

    git(sol.scenario(learner), "reset", "-q", "--hard", "ORIG_HEAD")
    sol.task2(learner)
    sol.task3(learner)
    sol.task4(learner)
    assert task_status(learner, tmp_path) == done_up_to(4)


def test_extra_commit_after_task2_is_named(learner, tmp_path):
    start(learner, SLUG)
    sol.task1(learner)
    sol.task2(learner)
    repo = sol.scenario(learner)
    (repo / "soup.md").write_text((repo / "soup.md").read_text() + "Serve hot.\n")
    git(repo, "commit", "-q", "-am", "more soup")
    sol.bundle(learner)
    r = check(learner)
    assert "should have exactly four commits of its own" in r.stdout and "- more soup" in r.stdout, r.stdout
    assert task_status(learner, tmp_path) == done_up_to(1)


@pytest.mark.parametrize("soup_line", ["- Tomato Soup: 3.50", "  * tomato soup : 3.50  "])
def test_soup_line_case_and_bullet_are_accepted(learner, tmp_path, soup_line):
    start(learner, SLUG)
    sol.task1(learner)
    sol.task2(learner)
    sol.task3(learner)
    repo = sol.start_price_conflict(learner)
    sol.resolve(repo / "menu.md", lambda ours, theirs: ours + [soup_line])
    sol.continue_rebase(learner, "menu.md")
    sol.bundle(learner)
    r = check(learner)
    assert r.returncode == 0 and "lost some of its work" not in r.stdout, r.stdout
    assert task_status(learner, tmp_path) == done_up_to(4)


def test_mistyped_soup_line_is_a_menu_mismatch_not_lost_work(learner, tmp_path):
    start(learner, SLUG)
    sol.task1(learner)
    sol.task2(learner)
    sol.task3(learner)
    repo = sol.start_price_conflict(learner)
    sol.resolve(repo / "menu.md", lambda ours, theirs: ours + ["- Tomatoe soup: 3.5"])
    sol.continue_rebase(learner, "menu.md")
    sol.bundle(learner)
    r = check(learner)
    assert "reads `- Tomatoe soup: 3.5` and should be exactly `- Tomato soup: 3.50`" in r.stdout, r.stdout
    assert "lost some of its work" not in r.stdout and "reset --hard" not in r.stdout, r.stdout
    assert task_status(learner, tmp_path) == done_up_to(3)

    # following the advice fixes it
    menu = repo / "menu.md"
    menu.write_text(menu.read_text().replace("- Tomatoe soup: 3.5", "- Tomato soup: 3.50"))
    git(repo, "commit", "-q", "-am", "Fix the menu after the rebase")
    sol.bundle(learner)
    assert task_status(learner, tmp_path) == done_up_to(4)


def test_task5_before_task4_keeps_tasks_2_and_3(learner, tmp_path):
    """Task 5 moves the wifi commit off soup: Task 2 counts it on the wifi branch."""
    start(learner, SLUG)
    sol.task1(learner)
    sol.task2(learner)
    sol.task3(learner)
    sol.task5(learner)
    assert task_status(learner, tmp_path) == {**done_up_to(3), 5: True}
    sol.task4(learner)
    assert task_status(learner, tmp_path) == done_up_to(5)
