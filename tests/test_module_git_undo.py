"""git-undo: the module's checks, driven through the CLI."""

import json
import shutil

from helpers import commit_all, course, git, start
from solutions import git_undo


def task_status(learner, tmp_path) -> dict[int, bool]:
    report = tmp_path / "report.json"
    course(learner, "check", "git-undo", "--json", str(report))
    module = json.loads(report.read_text())["modules"][0]
    return {t["number"]: t["passed"] for t in module["tasks"]}


def test_reference_solution_passes_locally_and_in_ci(learner, tmp_path):
    start(learner, "git-undo")
    assert (learner / ".scenarios/git-undo/.git").is_dir()
    r = course(learner, "check", "git-undo")
    assert r.returncode == 1 and "lost.txt doesn't contain a commit hash" in r.stdout, r.stdout
    assert "(after the task above)" in r.stdout  # Task 2 folded until Task 1 passes

    git_undo.find_lost(learner)  # task 1 alone is a quick win
    assert task_status(learner, tmp_path) == {1: True, 2: False, 3: False}

    git_undo.solve(learner)
    r = course(learner, "check", "git-undo")
    assert r.returncode == 0, r.stdout
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: False}  # optional task not needed

    commit_all(learner, "Rescue the secret sauce")
    shutil.rmtree(learner / ".scenarios")  # CI has no practice repo: the committed files must pass
    assert course(learner, "ci").returncode == 0


def test_optional_task_can_be_completed(learner, tmp_path):
    start(learner, "git-undo")
    git_undo.solve(learner)
    git_undo.rescue_garnish(learner)
    r = course(learner, "check", "git-undo")
    assert r.returncode == 0, r.stdout
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: True}
    commit_all(learner, "Rescue the garnish")
    shutil.rmtree(learner / ".scenarios")
    report = tmp_path / "ci"
    assert course(learner, "ci", "--progress-dir", str(report)).returncode == 0


def test_unresolved_conflict_is_caught(learner):
    start(learner, "git-undo")
    git_undo.solve(learner)
    scenario = learner / ".scenarios/git-undo"
    git(scenario, "cherry-pick", git_undo.lost_commit(scenario, "Add a basil garnish"), check=False)
    git(scenario, "add", "recipe.md")  # markers still in the file
    git(scenario, "cherry-pick", "--continue", "--no-edit")
    git_undo.bundle(learner)
    r = course(learner, "check", "git-undo")
    assert "conflict marker lines" in r.stdout, r.stdout


def test_wrong_hash_in_lost_txt_is_explained(learner):
    start(learner, "git-undo")
    git_undo.solve(learner)
    scenario = learner / ".scenarios/git-undo"
    dessert = git(scenario, "rev-parse", "--short=7", "HEAD~1").strip()
    (learner / "work/git-undo/lost.txt").write_text(dessert + "\n")
    r = course(learner, "check", "git-undo")
    assert r.returncode == 1 and 'is the "Add dessert" commit' in r.stdout, r.stdout
    copy = git(scenario, "rev-parse", "--short=7", "HEAD").strip()
    (learner / "work/git-undo/lost.txt").write_text(copy + "\n")
    r = course(learner, "check", "git-undo")
    assert r.returncode == 1 and "copy of the sauce commit" in r.stdout, r.stdout


def test_losing_the_dessert_is_caught(learner):
    start(learner, "git-undo")
    scenario = learner / ".scenarios/git-undo"
    git_undo.find_lost(learner)
    git(scenario, "reset", "-q", "--hard", git_undo.lost_commit(scenario))
    git_undo.bundle(learner)
    r = course(learner, "check", "git-undo")
    assert r.returncode == 1 and "dessert.md is missing" in r.stdout


def test_stale_bundle_is_explained(learner):
    start(learner, "git-undo")
    git_undo.find_lost(learner)
    git_undo.bundle(learner)  # bundled before fixing anything
    scenario = learner / ".scenarios/git-undo"
    git(scenario, "cherry-pick", git_undo.lost_commit(scenario))
    r = course(learner, "check", "git-undo")
    assert r.returncode == 1 and "made before that" in r.stdout


def test_correct_bundle_survives_scenario_reset(learner, tmp_path):
    start(learner, "git-undo")
    git_undo.solve(learner)
    git_undo.rescue_garnish(learner)
    course(learner, "start", "git-undo", "--reset-scenario")
    r = course(learner, "check", "git-undo")
    assert r.returncode == 0, r.stdout
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: True}


def test_bundle_from_wrong_folder_is_explained(learner):
    start(learner, "git-undo")
    git_undo.find_lost(learner)  # Task 1 done, so Task 2's checks are shown
    git(learner, "bundle", "create", "-q", "work/git-undo/answer.bundle", "main")
    r = course(learner, "check", "git-undo")
    assert r.returncode == 1 and "doesn't contain the practice repo" in r.stdout, r.stdout


def start_garnish_conflict(learner):
    """After solve(): cherry-pick the garnish and stop at the conflict, markers in recipe.md."""
    scenario = learner / ".scenarios/git-undo"
    git(scenario, "cherry-pick", git_undo.lost_commit(scenario, "Add a basil garnish"), check=False)
    assert "<<<<<<<" in (scenario / "recipe.md").read_text()
    return scenario


def test_committed_markers_get_the_remove_markers_fix(learner, tmp_path):
    start(learner, "git-undo")
    git_undo.solve(learner)
    scenario = start_garnish_conflict(learner)
    git(scenario, "add", "-A")
    git(scenario, "commit", "-q", "-m", "wip")  # markers committed, the cherry-pick is over
    git_undo.bundle(learner)
    r = course(learner, "check", "git-undo")
    assert "conflict marker lines" in r.stdout, r.stdout
    assert "--continue --no-edit" not in r.stdout, r.stdout
    assert "won't work now" in r.stdout, r.stdout
    # the newest commit has the markers and the wrong name: one amend fixes both
    assert 'git commit -a --amend -m "Add a basil garnish"' in r.stdout, r.stdout
    # a slip in optional Task 3 leaves required Task 2 passed and the module complete
    assert r.returncode == 0, r.stdout
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: False}

    # following the advice fixes it
    (scenario / "recipe.md").write_text(git_undo.RECIPE_WITH_BOTH)
    git(scenario, "commit", "-q", "-a", "--amend", "-m", "Add a basil garnish")
    git_undo.bundle(learner)
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: True}


def test_markers_after_continue_get_a_plain_commit_fix_in_ci_too(learner, tmp_path):
    start(learner, "git-undo")
    git_undo.solve(learner)
    scenario = start_garnish_conflict(learner)
    git(scenario, "add", "recipe.md")  # markers still in the file
    git(scenario, "cherry-pick", "--continue", "--no-edit")
    git_undo.bundle(learner)
    r = course(learner, "check", "git-undo")
    assert r.returncode == 0 and "1/2" not in r.stdout, r.stdout  # Task 2 still done
    assert 'git commit -am "Remove conflict markers"' in r.stdout, r.stdout
    assert "--continue --no-edit" not in r.stdout, r.stdout

    commit_all(learner, "Rescue the garnish, markers and all")
    shutil.rmtree(learner / ".scenarios")  # CI: no practice repo, same advice
    r = course(learner, "check", "git-undo")
    assert 'git commit -am "Remove conflict markers"' in r.stdout, r.stdout
    assert "--continue --no-edit" not in r.stdout, r.stdout
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: False}


def test_markers_during_a_cherry_pick_get_the_continue_fix(learner):
    start(learner, "git-undo")
    git_undo.solve(learner)
    scenario = start_garnish_conflict(learner)
    git(scenario, "add", "recipe.md")
    git(scenario, "cherry-pick", "--continue", "--no-edit")  # markers committed
    git_undo.bundle(learner)
    git(scenario, "cherry-pick", git_undo.lost_commit(scenario, "Add a basil garnish"), check=False)
    assert git(scenario, "rev-parse", "--verify", "-q", "CHERRY_PICK_HEAD", check=False).strip()
    r = course(learner, "check", "git-undo")
    assert "still in the middle of a cherry-pick" in r.stdout, r.stdout
    assert "git cherry-pick --continue --no-edit" in r.stdout, r.stdout


def test_wrong_commit_message_is_named_without_a_stale_note(learner):
    start(learner, "git-undo")
    git_undo.find_lost(learner)
    scenario = learner / ".scenarios/git-undo"
    with (scenario / "recipe.md").open("a") as f:
        f.write("- 1 spoon of secret sauce (smoked paprika)\n")
    git(scenario, "commit", "-q", "-am", "Bring back the sauce")
    git_undo.bundle(learner)  # the bundle is current
    r = course(learner, "check", "git-undo")
    assert r.returncode == 1, r.stdout
    assert "made before that" not in r.stdout, r.stdout
    assert 'git commit --amend -m "Add secret sauce"' in r.stdout, r.stdout

    git(scenario, "commit", "-q", "--amend", "-m", "Add secret sauce")  # renamed, bundle now old
    r = course(learner, "check", "git-undo")
    assert r.returncode == 1 and "made before that" in r.stdout, r.stdout
    git_undo.bundle(learner)
    assert course(learner, "check", "git-undo").returncode == 0


def test_wrong_garnish_message_suggests_amend_not_continue(learner, tmp_path):
    start(learner, "git-undo")
    git_undo.solve(learner)
    scenario = start_garnish_conflict(learner)
    (scenario / "recipe.md").write_text(git_undo.RECIPE_WITH_BOTH)
    git(scenario, "commit", "-q", "-am", "Fix conflict")
    git_undo.bundle(learner)
    r = course(learner, "check", "git-undo")
    assert "made before that" not in r.stdout, r.stdout
    assert 'git commit --amend -m "Add a basil garnish"' in r.stdout, r.stdout
    assert "--continue" not in r.stdout, r.stdout
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: False}
