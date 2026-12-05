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
