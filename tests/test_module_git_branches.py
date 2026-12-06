"""git-branches: the module's checks, driven through the CLI."""

import json

from helpers import commit_all, course, git, start
from solutions import git_branches
from solutions.git_branches import ABOUT, CONTACT, GRAPH, LINKS, merge, page_on_branch


def check(learner):
    return course(learner, "check", "git-branches")


def ticked(stdout: str, n: int) -> bool:
    return any(line.strip().startswith(f"✓ Task {n}") for line in stdout.splitlines())


def task_status(repo, tmp_path) -> dict[int, bool]:
    report = tmp_path / "report.json"
    course(repo, "check", "git-branches", "--json", str(report))
    module = json.loads(report.read_text())["modules"][0]
    return {t["number"]: t["passed"] for t in module["tasks"]}


def no_crash(r):
    assert "Unexpected error" not in r.stdout and "Traceback" not in r.stdout, r.stdout


def add_line(learner, path: str) -> None:
    f = learner / path
    f.write_text(f.read_text() + "\nOne more line.\n")


def test_reference_solution_passes_locally_and_in_ci(learner):
    start(learner, "git-branches")
    git_branches.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert all(ticked(r.stdout, n) for n in (1, 2, 3)), r.stdout
    assert not ticked(r.stdout, 4), r.stdout  # optional, not done, doesn't block
    assert not git(learner, "status", "--porcelain")  # solve() committed everything
    assert course(learner, "ci").returncode == 0


def test_ci_layout_with_only_origin_main(learner, tmp_path):
    """GitHub Actions: fetch-depth 0, no local main, HEAD often detached, no reflog."""
    start(learner, "git-branches")
    git_branches.solve(learner)
    git_branches.solve_graph(learner)
    git(learner, "push", "-q", "origin", "main")
    ci = tmp_path / "ci-checkout"
    git(tmp_path, "clone", "-q", str(tmp_path / "origin.git"), str(ci))
    git(ci, "checkout", "-q", "--detach")
    git(ci, "branch", "-q", "-D", "main")
    assert not git(ci, "branch", "--list", "main").strip()
    r = course(ci, "ci")
    assert r.returncode == 0, r.stdout + r.stderr
    assert task_status(ci, tmp_path) == {1: True, 2: True, 3: True, 4: True}


def test_ci_on_a_pushed_branch_before_merging(learner, tmp_path):
    """Pushing add-about after Task 1: CI checks out that branch; main exists only as origin/main."""
    start(learner, "git-branches")
    git_branches.task1(learner)
    git(learner, "push", "-q", "origin", "add-about")
    ci = tmp_path / "ci-checkout"
    git(tmp_path, "clone", "-q", "--branch", "add-about", str(tmp_path / "origin.git"), str(ci))
    assert not git(ci, "branch", "--list", "main").strip()
    r = check(ci)
    no_crash(r)
    assert ticked(r.stdout, 1) and not ticked(r.stdout, 2), r.stdout
    assert "git merge --no-ff --no-edit add-about" in r.stdout, r.stdout
    assert "You're on branch" not in r.stdout, r.stdout  # no local main: no guess about where you are


def test_fresh_start_fails_in_plain_english(learner):
    start(learner, "git-branches")
    r = check(learner)
    assert r.returncode == 1
    no_crash(r)
    assert "I can't find work/git-branches/about.md in any commit yet" in r.stdout, r.stdout
    assert "Task 2: Merge it back with a merge commit  (after the task above)" in r.stdout, r.stdout


def test_first_task_is_a_quick_win(learner, tmp_path):
    start(learner, "git-branches")
    git_branches.task1(learner)  # learner stays on add-about, as the lesson says
    r = check(learner)
    no_crash(r)
    assert ticked(r.stdout, 1) and not ticked(r.stdout, 2), r.stdout
    assert "You're on branch `add-about`" in r.stdout and "git switch main" in r.stdout, r.stdout
    assert task_status(learner, tmp_path) == {1: True, 2: False, 3: False, 4: False}


def test_saved_but_uncommitted_about_is_explained(learner):
    start(learner, "git-branches")
    git_branches.start_commit(learner)
    (learner / ABOUT).write_text("# About me\n")  # on main, saved, not committed
    r = check(learner)
    assert "saved but not committed" in r.stdout and "You're on main right now" in r.stdout, r.stdout
    git(learner, "switch", "-q", "-c", "add-about")
    commit_all(learner, "site: add the about page")
    assert ticked(check(learner).stdout, 1)


def test_about_committed_on_main_is_explained_and_recoverable(learner, tmp_path):
    start(learner, "git-branches")
    git_branches.start_commit(learner)
    # beginner mistake: forgot `git switch -c`, so the page lands on main
    (learner / ABOUT).write_text("# About me\n")
    git(learner, "add", ABOUT)
    git(learner, "commit", "-q", "-m", "site: add the about page")
    git(learner, "switch", "-q", "-c", "add-about")  # too late: the branch is just a second label
    r = check(learner)
    assert r.returncode == 1 and "didn't arrive through a branch" in r.stdout, r.stdout
    assert "you don't need to undo anything" in r.stdout and "git switch -c update-about" in r.stdout, r.stdout

    # follow the message
    git(learner, "switch", "-q", "main")
    git(learner, "switch", "-q", "-c", "update-about")
    add_line(learner, ABOUT)
    git(learner, "add", ABOUT)
    git(learner, "commit", "-q", "-m", "site: update the about page")
    assert task_status(learner, tmp_path)[1]
    git(learner, "switch", "-q", "main")
    merge(learner, "update-about")
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: False, 4: False}
    git_branches.task3(learner)  # add-about is an ancestor of main, so `-d` deletes it fine
    r = check(learner)
    assert r.returncode == 0, r.stdout


def test_fast_forward_merge_is_explained_and_recoverable(learner, tmp_path):
    start(learner, "git-branches")
    git_branches.task1(learner)
    git(learner, "switch", "-q", "main")
    git(learner, "merge", "-q", "add-about")  # beginner mistake: no --no-ff
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "You merged add-about with a fast-forward" in r.stdout and "--no-ff" in r.stdout, r.stdout
    assert "git switch -c update-about" in r.stdout, r.stdout

    git(learner, "switch", "-q", "-c", "update-about")
    add_line(learner, ABOUT)
    git(learner, "add", ABOUT)
    git(learner, "commit", "-q", "-m", "site: update the about page")
    git(learner, "switch", "-q", "main")
    merge(learner, "update-about")
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: False, 4: False}


def test_merging_while_still_on_the_branch_is_explained(learner):
    start(learner, "git-branches")
    git_branches.task1(learner)
    git(learner, "merge", "--no-ff", "--no-edit", "add-about")  # on add-about: "Already up to date."
    r = check(learner)
    assert ticked(r.stdout, 1) and not ticked(r.stdout, 2), r.stdout
    assert "isn't merged into main" in r.stdout and "Already up to" in r.stdout, r.stdout
    assert "Switch to main first: `git switch main`" in r.stdout, r.stdout


def test_unfinished_merge_is_explained(learner):
    start(learner, "git-branches")
    git_branches.task1(learner)
    git(learner, "switch", "-q", "main")
    git(learner, "merge", "-q", "--no-ff", "--no-commit", "add-about")  # like closing the editor unsaved
    r = check(learner)
    assert "A merge is still in progress" in r.stdout and "git commit --no-edit" in r.stdout, r.stdout
    git(learner, "commit", "-q", "--no-edit")
    assert ticked(check(learner).stdout, 2)


def test_deleting_before_merging_is_refused_and_explained(learner):
    start(learner, "git-branches")
    git_branches.task1(learner)
    git_branches.task2(learner)
    page_on_branch(learner, "add-contact", CONTACT, "# Contact\n", "site: add the contact page")
    git(learner, "switch", "-q", "main")
    page_on_branch(learner, "add-links", LINKS, "# Links\n", "site: add the links page")
    git(learner, "switch", "-q", "main")
    merge(learner, "add-links")
    # beginner mistake: delete add-contact before merging it; `-d` refuses
    out = git(learner, "branch", "-d", "add-about", "add-contact", "add-links", check=False)
    assert git(learner, "branch", "--list", "add-contact").strip(), out
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "committed on your add-contact branch" in r.stdout and "not fully merged" in r.stdout, r.stdout
    assert "git merge --no-ff --no-edit add-contact" in r.stdout, r.stdout

    merge(learner, "add-contact")
    git(learner, "branch", "-q", "-d", "add-contact")
    r = check(learner)
    assert r.returncode == 0, r.stdout


def test_branch_made_from_the_wrong_branch_is_explained_and_recoverable(learner):
    start(learner, "git-branches")
    git_branches.task1(learner)
    git_branches.task2(learner)
    page_on_branch(learner, "add-contact", CONTACT, "# Contact\n", "site: add the contact page")
    # beginner mistake: forgot `git switch main`, so add-links starts from add-contact
    page_on_branch(learner, "add-links", LINKS, "# Links\n", "site: add the links page")
    git(learner, "switch", "-q", "main")
    merge(learner, "add-links")  # brings contact.md and links.md in one merge
    git(learner, "merge", "--no-ff", "--no-edit", "add-contact")  # Already up to date
    git(learner, "branch", "-q", "-d", "add-about", "add-contact", "add-links")
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "both came into main through the same merge" in r.stdout, r.stdout
    assert "while you're still on add-contact" in r.stdout and "git switch -c update-links" in r.stdout, r.stdout

    git(learner, "switch", "-q", "-c", "update-links")
    add_line(learner, LINKS)
    git(learner, "add", LINKS)
    git(learner, "commit", "-q", "-m", "site: update the links page")
    git(learner, "switch", "-q", "main")
    merge(learner, "update-links")
    r = check(learner)
    assert r.returncode == 0, r.stdout


def give_links_its_own_merge(learner):
    """The recovery the Task 3 messages print: a fresh update-links branch from main."""
    git(learner, "switch", "-q", "main")
    git(learner, "switch", "-q", "-c", "update-links")
    add_line(learner, LINKS)
    git(learner, "add", LINKS)
    git(learner, "commit", "-q", "-m", "site: update the links page")
    git(learner, "switch", "-q", "main")
    merge(learner, "update-links")
    git(learner, "branch", "-q", "-d", "update-links")


def test_links_branch_made_from_contact_is_caught_even_in_lesson_order(learner):
    start(learner, "git-branches")
    git_branches.task1(learner)
    git_branches.task2(learner)
    page_on_branch(learner, "add-contact", CONTACT, "# Contact\n", "site: add the contact page")
    # beginner mistake: forgot `git switch main`, so add-links starts from add-contact
    page_on_branch(learner, "add-links", LINKS, "# Links\n", "site: add the links page")
    git(learner, "switch", "-q", "main")
    merge(learner, "add-contact")
    merge(learner, "add-links")  # two separate merges, in the lesson's order
    git(learner, "branch", "-q", "-d", "add-about", "add-contact", "add-links")
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "but add-links didn't start from main" in r.stdout, r.stdout
    assert "site: add the contact page" in r.stdout and "while you were still on add-contact" in r.stdout, r.stdout
    assert "git switch -c update-links" in r.stdout, r.stdout

    give_links_its_own_merge(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout


def test_contact_branch_made_from_links_is_caught(learner):
    start(learner, "git-branches")
    git_branches.task1(learner)
    git_branches.task2(learner)
    page_on_branch(learner, "add-links", LINKS, "# Links\n", "site: add the links page")
    page_on_branch(learner, "add-contact", CONTACT, "# Contact\n", "site: add the contact page")
    git(learner, "switch", "-q", "main")
    merge(learner, "add-links")
    merge(learner, "add-contact")
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "but add-contact didn't start from main" in r.stdout, r.stdout
    assert "git switch -c update-contact" in r.stdout, r.stdout


def test_links_branch_started_after_contact_was_merged_passes(learner):
    """Not parallel, but each branch starts from main and has its own merge: that's fine."""
    start(learner, "git-branches")
    git_branches.task1(learner)
    git_branches.task2(learner)
    page_on_branch(learner, "add-contact", CONTACT, "# Contact\n", "site: add the contact page")
    git(learner, "switch", "-q", "main")
    merge(learner, "add-contact")
    page_on_branch(learner, "add-links", LINKS, "# Links\n", "site: add the links page")
    git(learner, "switch", "-q", "main")
    merge(learner, "add-links")
    git(learner, "branch", "-q", "-d", "add-about", "add-contact", "add-links")
    r = check(learner)
    assert r.returncode == 0, r.stdout


def test_both_pages_in_one_commit_is_explained(learner):
    start(learner, "git-branches")
    git_branches.task1(learner)
    git_branches.task2(learner)
    git(learner, "switch", "-q", "-c", "add-contact")
    (learner / CONTACT).write_text("# Contact\n")
    (learner / LINKS).write_text("# Links\n")
    commit_all(learner, "site: add the contact and links pages")  # `git add work/git-branches`
    git(learner, "switch", "-q", "main")
    merge(learner, "add-contact")
    git(learner, "branch", "-q", "-d", "add-about", "add-contact")
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "both came into main through the same merge" in r.stdout, r.stdout
    assert "committed together, in one commit" in r.stdout, r.stdout
    assert "site: add the contact and links pages" in r.stdout, r.stdout
    assert "while you're still on" not in r.stdout and "didn't start from main" not in r.stdout, r.stdout
    assert "git switch -c update-links" in r.stdout, r.stdout

    give_links_its_own_merge(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout


def test_both_pages_on_one_branch_is_not_blamed_on_add_links(learner):
    start(learner, "git-branches")
    git_branches.task1(learner)
    git_branches.task2(learner)
    page_on_branch(learner, "add-contact", CONTACT, "# Contact\n", "site: add the contact page")
    (learner / LINKS).write_text("# Links\n")  # still on add-contact: no add-links ever made
    git(learner, "add", LINKS)
    git(learner, "commit", "-q", "-m", "site: add the links page")
    git(learner, "switch", "-q", "main")
    merge(learner, "add-contact")
    git(learner, "branch", "-q", "-d", "add-about", "add-contact")
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "both came into main through the same merge" in r.stdout, r.stdout
    assert "Both pages were committed on add-contact, one after the other" in r.stdout, r.stdout
    assert "while you're still on" not in r.stdout and "didn't start from main" not in r.stdout, r.stdout
    assert "git switch -c update-links" in r.stdout, r.stdout

    give_links_its_own_merge(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout


def test_both_pages_on_a_differently_named_branch_are_not_blamed_on_add_links(learner):
    start(learner, "git-branches")
    git_branches.task1(learner)
    git_branches.task2(learner)
    page_on_branch(learner, "add-pages", CONTACT, "# Contact\n", "site: add the contact page")
    (learner / LINKS).write_text("# Links\n")
    git(learner, "add", LINKS)
    git(learner, "commit", "-q", "-m", "site: add the links page")
    git(learner, "switch", "-q", "main")
    merge(learner, "add-pages")
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "Both pages were committed on add-pages, one after the other" in r.stdout, r.stdout
    assert "while you're still on" not in r.stdout and "didn't start from main" not in r.stdout, r.stdout


def test_branches_left_behind_are_named(learner):
    start(learner, "git-branches")
    git_branches.solve(learner)
    for name in ("add-about", "add-links"):
        git(learner, "branch", "-q", name)  # as if they were never deleted
    git(learner, "switch", "-q", "add-links")
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "These merged branches still exist: add-about, add-links" in r.stdout, r.stdout
    assert "git branch -d add-about" in r.stdout and "Git won't delete the branch you're on" in r.stdout, r.stdout
    git(learner, "switch", "-q", "main")
    git(learner, "branch", "-q", "-d", "add-about", "add-links")
    assert check(learner).returncode == 0


def test_graph_task_can_be_done(learner, tmp_path):
    start(learner, "git-branches")
    git_branches.solve(learner)
    git_branches.solve_graph(learner)
    r = check(learner)
    assert r.returncode == 0 and ticked(r.stdout, 4), r.stdout


def test_graph_accepts_a_pasted_graph_line(learner):
    start(learner, "git-branches")
    git_branches.solve(learner)
    line = next(l for l in git(learner, "log", "--oneline", "--graph", "--all").splitlines()
                if "'add-contact'" in l)
    (learner / GRAPH).write_text(line + "\n")
    commit_all(learner, "git-branches: read the graph")
    assert ticked(check(learner).stdout, 4)


def test_wrong_graph_hash_is_explained_and_does_not_block(learner):
    start(learner, "git-branches")
    git_branches.solve(learner)
    branch_commit = git(learner, "log", "-1", "--format=%h", "--grep", "add the contact page", "main").strip()
    (learner / GRAPH).write_text(branch_commit + "\n")
    r = check(learner)
    assert r.returncode == 0 and "saved but not committed on main" in r.stdout, r.stdout
    commit_all(learner, "git-branches: read the graph")
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "That's the commit that added contact.md on your add-contact branch" in r.stdout, r.stdout
    links_merge = git(learner, "log", "-1", "--format=%h", "--merges", "--grep", "'add-links'", "main").strip()
    (learner / GRAPH).write_text(links_merge + "\n")
    commit_all(learner, "git-branches: read the graph again")
    assert "didn't bring in contact.md" in check(learner).stdout
    (learner / GRAPH).write_text("no idea\n")
    commit_all(learner, "git-branches: read the graph once more")
    assert "should contain a commit hash" in check(learner).stdout
