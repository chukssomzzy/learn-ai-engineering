"""git-conflicts: the module's checks, driven through the CLI."""

import json
import shutil

from helpers import commit_all, course, git, start
from solutions import git_conflicts as sol

SLUG = "git-conflicts"


def task_status(learner, tmp_path) -> dict[int, bool]:
    report = tmp_path / "report.json"
    course(learner, "check", SLUG, "--json", str(report))
    module = json.loads(report.read_text())["modules"][0]
    return {t["number"]: t["passed"] for t in module["tasks"]}


def check(learner):
    return course(learner, "check", SLUG)


def commit_markers(learner, branch, *files):
    """Merge `branch`, then add and commit with the conflict markers still in the files."""
    repo = sol.scenario(learner)
    sol.merge(learner, branch)
    git(repo, "add", *files)
    git(repo, "commit", "-q", "--no-edit")
    sol.bundle(learner)
    return repo


def test_reference_solution_passes_locally_and_in_ci(learner, tmp_path):
    start(learner, SLUG)
    repo = sol.scenario(learner)
    assert (repo / ".git").is_dir()
    assert git(repo, "branch", "--show-current").strip() == "main"
    r = check(learner)
    assert r.returncode == 1 and "answer.bundle doesn't exist yet" in r.stdout, r.stdout
    assert "(after the task above)" in r.stdout  # Task 2 folded until Task 1 passes

    sol.task1(learner)  # task 1 alone is a quick win
    assert task_status(learner, tmp_path) == {1: True, 2: False, 3: False, 4: False}
    r = check(learner)
    assert "hasn't merged the `sides` branch yet" in r.stdout, r.stdout

    sol.task2(learner)
    sol.task3(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: True, 4: False}  # optional not needed

    commit_all(learner, "Settle the recipe dispute")
    shutil.rmtree(learner / ".scenarios")  # CI has no practice repo: the committed files must pass
    assert course(learner, "ci").returncode == 0


def test_optional_task_can_be_completed(learner, tmp_path):
    start(learner, SLUG)
    sol.solve(learner)
    sol.task4(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: True, 4: True}
    commit_all(learner, "Combine the timings")
    shutil.rmtree(learner / ".scenarios")
    assert course(learner, "ci", "--progress-dir", str(tmp_path / "ci")).returncode == 0


def test_merges_in_any_order_pass(learner, tmp_path):
    start(learner, SLUG)
    sol.task3(learner)
    sol.task1(learner)
    sol.task2(learner)
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: True, 4: False}


def test_the_mild_side_is_accepted_too(learner, tmp_path):
    start(learner, SLUG)
    sol.merge(learner, "spicy")
    sol.resolve(sol.scenario(learner) / "chilli.md", lambda ours, theirs: ours)
    sol.finish(learner, "chilli.md")
    sol.bundle(learner)
    assert task_status(learner, tmp_path)[1] is True


def test_committed_markers_get_the_remove_markers_fix(learner, tmp_path):
    start(learner, SLUG)
    repo = commit_markers(learner, "spicy", "chilli.md")
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert '"## Ingredients" part of chilli.md' in r.stdout and "conflict marker lines" in r.stdout, r.stdout
    assert "won't work now" in r.stdout, r.stdout
    assert 'git commit -am "Remove conflict markers"' in r.stdout, r.stdout
    assert task_status(learner, tmp_path)[1] is False

    # following the advice fixes it
    sol.resolve(repo / "chilli.md", sol.keep_theirs)
    git(repo, "commit", "-q", "-am", "Remove conflict markers")
    sol.bundle(learner)
    assert task_status(learner, tmp_path)[1] is True


def test_merge_in_progress_is_explained(learner, tmp_path):
    start(learner, SLUG)
    repo = sol.scenario(learner)
    sol.merge(learner, "spicy")  # stopped at the conflict, no bundle yet
    r = check(learner)
    assert "answer.bundle doesn't exist yet" in r.stdout, r.stdout
    assert "middle of merging `spicy`" in r.stdout and "chilli.md still has a conflict" in r.stdout, r.stdout
    assert "git merge --abort" in r.stdout, r.stdout

    git(repo, "merge", "--abort")
    sol.task1(learner)
    sol.merge(learner, "sides")  # Task 2 stopped at its conflict, the bundle has Task 1
    r = check(learner)
    assert "hasn't merged the `sides` branch yet" in r.stdout, r.stdout
    assert "middle of merging `sides`" in r.stdout and "git commit --no-edit" in r.stdout, r.stdout
    assert task_status(learner, tmp_path) == {1: True, 2: False, 3: False, 4: False}

    git(repo, "add", "chilli.md")  # markers added, not yet committed
    r = check(learner)
    assert "still has marker lines" in r.stdout, r.stdout

    sol.resolve(repo / "chilli.md", sol.keep_both)
    git(repo, "add", "chilli.md")  # fixed, but not committed
    r = check(learner)
    assert "isn't committed yet" in r.stdout, r.stdout
    git(repo, "commit", "-q", "--no-edit")
    sol.bundle(learner)
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: False, 4: False}


def test_losing_one_side_in_task2_is_named(learner, tmp_path):
    start(learner, SLUG)
    sol.task1(learner)
    sol.merge(learner, "sides")
    sol.resolve(sol.scenario(learner) / "chilli.md", lambda ours, theirs: ours)  # rice only
    sol.finish(learner, "chilli.md")
    sol.bundle(learner)
    r = check(learner)
    assert "lost Bo's line `- tortilla chips`" in r.stdout, r.stdout
    assert 'git commit -am "Fix the sides merge"' in r.stdout, r.stdout
    assert task_status(learner, tmp_path) == {1: True, 2: False, 3: False, 4: False}


def test_keeping_both_chilli_lines_is_named(learner):
    start(learner, SLUG)
    sol.merge(learner, "spicy")
    sol.resolve(sol.scenario(learner) / "chilli.md", sol.keep_both)
    sol.finish(learner, "chilli.md")
    sol.bundle(learner)
    r = check(learner)
    assert "keep both chilli lines" in r.stdout, r.stdout


def test_task3_wrong_side_and_markers_in_shopping(learner, tmp_path):
    start(learner, SLUG)
    sol.task1(learner)
    sol.task2(learner)
    repo = sol.scenario(learner)
    sol.merge(learner, "party")
    sol.resolve(repo / "chilli.md", lambda ours, theirs: ours)  # kept "Serves 6."
    git(repo, "add", "chilli.md", "shopping.md")  # shopping.md still has markers
    git(repo, "commit", "-q", "--no-edit")
    sol.bundle(learner)
    r = check(learner)
    assert "still says `Serves 6.`" in r.stdout, r.stdout
    assert "shopping.md on main in your bundle still has conflict marker lines" in r.stdout, r.stdout
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: False, 4: False}


def test_squash_is_not_a_merge(learner):
    start(learner, SLUG)
    repo = sol.scenario(learner)
    git(repo, "-c", "merge.conflictStyle=merge", "merge", "--squash", "spicy", check=False)
    sol.resolve(repo / "chilli.md", sol.keep_theirs)
    git(repo, "add", "chilli.md")
    git(repo, "commit", "-q", "-m", "Spicy")
    sol.bundle(learner)
    r = check(learner)
    assert "no merge commit joining the `spicy` branch" in r.stdout, r.stdout
    assert "git merge spicy" in r.stdout, r.stdout


def test_wrong_branch_is_explained(learner):
    start(learner, SLUG)
    sol.bundle(learner)
    git(sol.scenario(learner), "switch", "-q", "spicy")
    r = check(learner)
    assert "on the `spicy` branch, not main" in r.stdout, r.stdout


def test_stale_bundle_is_explained(learner):
    start(learner, SLUG)
    sol.bundle(learner)  # bundled before merging anything
    repo = sol.scenario(learner)
    sol.merge(learner, "spicy")
    sol.resolve(repo / "chilli.md", sol.keep_theirs)
    sol.finish(learner, "chilli.md")
    r = check(learner)
    assert r.returncode == 1 and "made before that" in r.stdout, r.stdout


def test_untouched_repo_has_no_stale_note(learner):
    start(learner, SLUG)
    sol.bundle(learner)
    git(sol.scenario(learner), "commit", "-q", "--allow-empty", "-m", "Something else")
    r = check(learner)
    assert "hasn't merged the `spicy` branch yet" in r.stdout, r.stdout
    assert "made before that" not in r.stdout, r.stdout


def test_bundle_from_wrong_folder_is_explained(learner):
    start(learner, SLUG)
    git(learner, "bundle", "create", "-q", "work/git-conflicts/answer.bundle", "main")
    r = check(learner)
    assert r.returncode == 1 and "doesn't contain the practice repo" in r.stdout, r.stdout


def test_markers_in_the_optional_task_dont_block(learner, tmp_path):
    start(learner, SLUG)
    sol.solve(learner)
    commit_markers(learner, "timings", "chilli.md")
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert '"## Method" part of chilli.md' in r.stdout and "conflict marker lines" in r.stdout, r.stdout
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: True, 4: False}

    commit_all(learner, "Timings, markers and all")
    shutil.rmtree(learner / ".scenarios")  # CI: no practice repo, same result
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: True, 4: False}
    assert course(learner, "ci").returncode == 0


def test_keeping_one_sentence_in_task4_is_named(learner, tmp_path):
    start(learner, SLUG)
    sol.solve(learner)
    sol.merge(learner, "timings")
    sol.resolve(sol.scenario(learner) / "chilli.md", sol.keep_theirs)
    sol.finish(learner, "chilli.md")
    sol.bundle(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "kept one cook's sentence, so the 5-minute fry (Ada's edit) is lost" in r.stdout, r.stdout


def test_correct_bundle_survives_scenario_reset(learner, tmp_path):
    start(learner, SLUG)
    sol.solve(learner)
    sol.task4(learner)
    course(learner, "start", SLUG, "--reset-scenario")
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: True, 4: True}
