"""git-remotes: the module's checks, driven through the CLI."""

import json
import os
import shutil
import subprocess
import sys

from helpers import commit_all, course, git, start
from solutions import git_remotes
from solutions.git_remotes import me

SLUG = "git-remotes"


def task_status(learner, tmp_path) -> dict[int, bool]:
    report = tmp_path / "report.json"
    course(learner, "check", SLUG, "--json", str(report))
    module = json.loads(report.read_text())["modules"][0]
    return {t["number"]: t["passed"] for t in module["tasks"]}


def check(learner) -> str:
    return course(learner, "check", SLUG).stdout


def test_setup_builds_the_practice_area(learner):
    start(learner, SLUG)
    area = learner / ".scenarios/git-remotes"
    assert (area / "shared.git/HEAD").is_file()
    assert (area / "teammate/.git").is_dir()
    assert (area / "teammate.py").is_file()
    assert not (area / "me").exists()  # the learner clones it in Task 1
    # Sam's first commit is the same for every learner (the lesson shows its hash).
    log = git(area / "shared.git", "log", "--format=%h %s %ae", "main")
    assert log.strip() == "49a9649 Start the team notes sam@example.com", log


def test_reference_solution_passes_locally_and_in_ci(learner, tmp_path):
    start(learner, SLUG)
    r = course(learner, "check", SLUG)
    assert r.returncode == 1 and "git clone shared.git me" in r.stdout, r.stdout

    git_remotes.clone_and_push(learner)  # task 1 alone is a quick win
    assert task_status(learner, tmp_path) == {1: True, 2: False, 3: False, 4: False}

    git_remotes.pull_snacks(learner)
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: False, 4: False}

    git_remotes.push_after_rejection(learner)
    r = course(learner, "check", SLUG)
    assert r.returncode == 0, r.stdout
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: True, 4: False}  # optional not needed

    commit_all(learner, "Keep up with a teammate")
    shutil.rmtree(learner / ".scenarios")  # CI has no practice area: the committed bundle must pass
    assert course(learner, "ci").returncode == 0


def test_solve_completes_the_required_tasks(learner, tmp_path):
    start(learner, SLUG)
    git_remotes.solve(learner)
    assert course(learner, "check", SLUG).returncode == 0
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: True, 4: False}


def test_optional_task_can_be_completed(learner, tmp_path):
    start(learner, SLUG)
    git_remotes.solve(learner)
    git_remotes.share_branch(learner)
    assert course(learner, "check", SLUG).returncode == 0
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: True, 4: True}
    commit_all(learner, "Share a branch")
    shutil.rmtree(learner / ".scenarios")
    assert course(learner, "ci", "--progress-dir", str(tmp_path / "ci")).returncode == 0


def test_a_merge_pull_works_too(learner, tmp_path):
    start(learner, SLUG)
    git_remotes.clone_and_push(learner)
    git_remotes.pull_snacks(learner)
    git_remotes.commit_idea_and_get_rejected(learner)
    git(me(learner), "pull", "-q", "--no-rebase", "--no-edit")
    git(me(learner), "push", "-q")
    git_remotes.bundle(learner)
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: True, 4: False}


def test_missing_bundle_is_explained(learner):
    start(learner, SLUG)
    git(learner / ".scenarios/git-remotes", "clone", "-q", "shared.git", "me")
    r = course(learner, "check", SLUG)
    assert r.returncode == 1 and "answer.bundle doesn't exist yet" in r.stdout, r.stdout
    assert "git bundle create ../../../work/git-remotes/answer.bundle --all" in r.stdout, r.stdout


def test_committed_but_not_pushed_is_explained_in_ci_too(learner):
    start(learner, SLUG)
    git(learner / ".scenarios/git-remotes", "clone", "-q", "shared.git", "me")
    with (me(learner) / "team.md").open("a") as fh:
        fh.write("- Ada\n")
    git(me(learner), "commit", "-qam", "Add me to the team")
    git_remotes.bundle(learner)  # forgot to push
    assert "it hasn't been pushed yet" in check(learner)
    commit_all(learner, "Forgot to push")
    shutil.rmtree(learner / ".scenarios")
    assert "it hasn't been pushed yet" in check(learner)


def test_uncommitted_name_is_explained(learner):
    start(learner, SLUG)
    git(learner / ".scenarios/git-remotes", "clone", "-q", "shared.git", "me")
    git_remotes.bundle(learner)
    with (me(learner) / "team.md").open("a") as fh:
        fh.write("- Ada\n")
    out = check(learner)
    assert "you haven't committed it yet" in out, out


def test_fetch_without_pull_is_explained(learner):
    start(learner, SLUG)
    git_remotes.clone_and_push(learner)
    git_remotes.teammate(learner, "task2")
    git(me(learner), "fetch", "-q")
    git_remotes.bundle(learner)
    out = check(learner)
    assert "`git fetch` only downloads" in out and "git pull" in out, out


def test_teammate_script_is_idempotent_and_ordered(learner):
    start(learner, SLUG)
    git_remotes.clone_and_push(learner)
    shared = learner / ".scenarios/git-remotes/shared.git"
    r = subprocess.run([sys.executable, "../teammate.py", "task3"], cwd=me(learner), capture_output=True, text=True)
    assert r.returncode != 0 and "task2" in r.stderr, r.stdout + r.stderr  # task3 before task2
    git_remotes.teammate(learner, "task2")
    assert "already pushed" in git_remotes.teammate(learner, "task2")
    assert git(shared, "log", "--format=%s", "main").splitlines()[:2] == ["Add the snack rota", "Add me to the team"]


def test_rejected_push_not_resolved_is_explained_in_ci_too(learner):
    start(learner, SLUG)
    git_remotes.clone_and_push(learner)
    git_remotes.pull_snacks(learner)
    git_remotes.commit_idea_and_get_rejected(learner)
    git(me(learner), "fetch", "-q")  # e.g. a plain `git pull` that refused to reconcile
    git_remotes.bundle(learner)
    out = check(learner)
    assert "your push was rejected" in out and "git pull --rebase" in out, out
    assert "made before that" not in out, out
    commit_all(learner, "Rejected")
    shutil.rmtree(learner / ".scenarios")
    out = check(learner)
    assert "your push was rejected" in out and "git pull --rebase" in out, out


def test_pulled_but_not_pushed_again_is_explained(learner):
    start(learner, SLUG)
    git_remotes.clone_and_push(learner)
    git_remotes.pull_snacks(learner)
    git_remotes.commit_idea_and_get_rejected(learner)
    git(me(learner), "pull", "-q", "--rebase")
    git_remotes.bundle(learner)
    out = check(learner)
    assert "you haven't pushed since" in out, out


def test_force_push_that_drops_sams_commit_is_caught(learner, tmp_path):
    start(learner, SLUG)
    git_remotes.clone_and_push(learner)
    git_remotes.pull_snacks(learner)
    git_remotes.commit_idea_and_get_rejected(learner)
    git(me(learner), "push", "-q", "--force")
    git_remotes.bundle(learner)
    out = check(learner)
    assert "git push --force" in out and "python ../teammate.py task3" in out, out
    # Tasks 1 and 2 are still done; Task 3 isn't, so the module isn't complete.
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: False, 4: False}

    # following the advice repairs it: Sam pushes again, you pull
    git_remotes.teammate(learner, "task3")
    git(me(learner), "pull", "-q")
    git_remotes.bundle(learner)
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: True, 4: False}


def test_force_push_message_in_ci(learner):
    start(learner, SLUG)
    git_remotes.clone_and_push(learner)
    git_remotes.pull_snacks(learner)
    git_remotes.commit_idea_and_get_rejected(learner)
    git(me(learner), "push", "-q", "--force")
    git_remotes.bundle(learner)
    commit_all(learner, "Force-pushed")
    shutil.rmtree(learner / ".scenarios")
    out = check(learner)
    assert "git push --force" in out and "Add the meeting schedule" in out, out


def test_stale_bundle_is_explained(learner):
    start(learner, SLUG)
    git_remotes.clone_and_push(learner)
    git_remotes.teammate(learner, "task2")
    git(me(learner), "pull", "-q")  # pulled, but bundled before that
    out = check(learner)
    assert "made before that" in out, out


def test_bundle_from_shared_is_explained(learner):
    start(learner, SLUG)
    git_remotes.solve(learner)
    git(learner / ".scenarios/git-remotes/shared.git", "bundle", "create", "-q",
        "../../../work/git-remotes/answer.bundle", "--all")
    out = check(learner)
    assert "made from shared.git" in out, out


def test_bundle_from_course_folder_is_explained(learner):
    start(learner, SLUG)
    git_remotes.solve(learner)
    git(learner, "bundle", "create", "-q", "work/git-remotes/answer.bundle", "--all")
    out = check(learner)
    assert "doesn't contain the team notes repo" in out, out


def test_branch_not_pushed_doesnt_block_the_module(learner, tmp_path):
    start(learner, SLUG)
    git_remotes.solve(learner)
    git(me(learner), "switch", "-q", "-c", "party-plan")
    (me(learner) / "party.md").write_text("# Party plan\n")
    git(me(learner), "add", "party.md")
    git(me(learner), "commit", "-qm", "Start the party plan")
    git_remotes.bundle(learner)  # forgot `git push -u origin party-plan`
    r = course(learner, "check", SLUG)
    assert r.returncode == 0, r.stdout  # optional task: the module is still complete
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: True, 4: False}
    assert "git push -u origin party-plan" in r.stdout, r.stdout


def test_wrong_branch_name_is_named(learner):
    start(learner, SLUG)
    git_remotes.solve(learner)
    git(me(learner), "switch", "-q", "-c", "party")
    (me(learner) / "party.md").write_text("# Party plan\n")
    git(me(learner), "add", "party.md")
    git(me(learner), "commit", "-qm", "Start the party plan")
    git(me(learner), "push", "-q", "-u", "origin", "party")
    git_remotes.bundle(learner)
    out = check(learner)
    assert "I found: party." in out, out


def test_correct_bundle_survives_scenario_reset(learner, tmp_path):
    start(learner, SLUG)
    git_remotes.solve(learner)
    git_remotes.share_branch(learner)
    course(learner, "start", SLUG, "--reset-scenario")
    assert not me(learner).exists()
    assert course(learner, "check", SLUG).returncode == 0
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: True, 4: True}


def test_module_can_be_redone_after_reset(learner, tmp_path):
    start(learner, SLUG)
    git_remotes.clone_and_push(learner)
    course(learner, "start", SLUG, "--reset-scenario")
    git_remotes.solve(learner)
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: True, 4: False}


def test_teammate_branch_step_is_idempotent_and_leaves_main_alone(learner):
    start(learner, SLUG)
    git_remotes.solve(learner)
    shared = learner / ".scenarios/git-remotes/shared.git"
    main_before = git(shared, "rev-parse", "main")
    assert "party-games" in git_remotes.teammate(learner, "task4")
    assert "already pushed" in git_remotes.teammate(learner, "task4")
    assert git(shared, "rev-parse", "main") == main_before
    log = git(shared, "log", "--format=%s %ae", "party-games")
    assert log.splitlines()[0] == "Start the party games sam@example.com", log
    # Sam's later steps still work after he has been on his own branch
    assert "already pushed" in git_remotes.teammate(learner, "task3")


def test_switching_to_sams_branch_creates_a_tracking_branch(learner, tmp_path):
    start(learner, SLUG)
    git_remotes.solve(learner)
    git_remotes.switch_to_sams_branch(learner)  # asserts origin/ fails and the new branch tracks
    assert (me(learner) / "games.md").is_file()
    git_remotes.bundle(learner)
    assert task_status(learner, tmp_path) == {1: True, 2: True, 3: True, 4: False}


def test_sams_branch_isnt_mistaken_for_a_misnamed_party_plan(learner):
    start(learner, SLUG)
    git_remotes.solve(learner)
    git_remotes.switch_to_sams_branch(learner)  # did steps 4-5 but never made party-plan
    git_remotes.bundle(learner)
    out = check(learner)
    assert "There's no party-plan branch" in out, out
    assert "party-games" not in out and "git branch -m" not in out, out


def test_rebase_conflict_advice_warns_that_sides_are_swapped(learner):
    start(learner, SLUG)
    git_remotes.clone_and_push(learner)
    git_remotes.pull_snacks(learner)
    git_remotes.commit_idea_and_get_rejected(learner)
    # Sam also adds a line to ideas.md, so the learner's rebase stops on a conflict
    sam = learner / ".scenarios/git-remotes/teammate"
    git(sam, "pull", "-q", "--ff-only")
    with (sam / "ideas.md").open("a") as fh:
        fh.write("- A quiz night on Fridays\n")
    sam_env = {**os.environ, "GIT_AUTHOR_NAME": "Sam Teammate", "GIT_AUTHOR_EMAIL": "sam@example.com",
               "GIT_COMMITTER_NAME": "Sam Teammate", "GIT_COMMITTER_EMAIL": "sam@example.com"}
    subprocess.run(["git", "-c", "commit.gpgsign=false", "commit", "-qam", "Add Sam's idea"],
                   cwd=sam, env=sam_env, check=True)
    git(sam, "push", "-q")
    r = subprocess.run(["git", "pull", "--rebase"], cwd=me(learner), capture_output=True, text=True)
    assert r.returncode != 0 and "CONFLICT" in r.stdout + r.stderr, r.stdout + r.stderr
    text = (me(learner) / "ideas.md").read_text()
    assert text.index("- A quiz night on Fridays") < text.index("- A rota for watering the plant bot"), text
    git_remotes.bundle(learner)
    out = check(learner)
    assert "rebase in progress" in out and "the sides are swapped" in out, out
    assert "`<<<<<<< HEAD` are Sam's" in out, out
