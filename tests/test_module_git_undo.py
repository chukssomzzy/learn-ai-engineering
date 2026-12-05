"""git-undo: the module's checks, driven through the CLI."""

from helpers import commit_all, course, git, start
from solutions import git_undo


def test_reference_solution_passes_locally_and_in_ci(learner):
    start(learner, "git-undo")
    assert (learner / ".scenarios/git-undo/.git").is_dir()
    r = course(learner, "check", "git-undo")
    assert r.returncode == 1 and "answer.bundle doesn't exist" in r.stdout
    git_undo.solve(learner)
    r = course(learner, "check", "git-undo")
    assert r.returncode == 0, r.stdout
    commit_all(learner, "Rescue the secret sauce")  # CI has no practice repo: the committed bundle must pass
    assert course(learner, "ci").returncode == 0


def test_losing_the_dessert_is_caught(learner):
    start(learner, "git-undo")
    scenario = learner / ".scenarios/git-undo"
    git(scenario, "reset", "-q", "--hard", git_undo.lost_commit(scenario))
    git_undo.bundle(learner)
    r = course(learner, "check", "git-undo")
    assert r.returncode == 1 and "dessert.md is missing" in r.stdout


def test_stale_bundle_is_explained(learner):
    start(learner, "git-undo")
    git_undo.bundle(learner)  # bundled before fixing anything
    scenario = learner / ".scenarios/git-undo"
    git(scenario, "cherry-pick", git_undo.lost_commit(scenario))
    r = course(learner, "check", "git-undo")
    assert r.returncode == 1 and "made before that" in r.stdout


def test_correct_bundle_survives_scenario_reset(learner):
    start(learner, "git-undo")
    git_undo.solve(learner)
    course(learner, "start", "git-undo", "--reset-scenario")
    r = course(learner, "check", "git-undo")
    assert r.returncode == 0, r.stdout


def test_bundle_from_wrong_folder_is_explained(learner):
    start(learner, "git-undo")
    git(learner, "bundle", "create", "-q", "work/git-undo/answer.bundle", "main")
    r = course(learner, "check", "git-undo")
    assert r.returncode == 1 and "doesn't contain the practice repo" in r.stdout, r.stdout
