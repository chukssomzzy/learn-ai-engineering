"""git-capstone: the module's checks, driven through the CLI."""

import importlib.util
import json
import shutil
import subprocess
import sys

from helpers import ROOT, commit_all, course, git, start
from solutions import git_capstone as sol
from solutions.git_capstone import PANCAKES_LINE, SOUP_LINE, me

SLUG = "git-capstone"
AREA = ".scenarios/git-capstone"
NOT_DONE = {1: False, 2: False, 3: False, 4: False, 5: False}
REQUIRED = {1: True, 2: True, 3: True, 4: True, 5: False}
ALL = {1: True, 2: True, 3: True, 4: True, 5: True}


def task_status(learner, tmp_path) -> dict[int, bool]:
    report = tmp_path / "report.json"
    course(learner, "check", SLUG, "--json", str(report))
    module = json.loads(report.read_text())["modules"][0]
    return {t["number"]: t["passed"] for t in module["tasks"]}


def check(learner) -> str:
    return course(learner, "check", SLUG).stdout


def ci_check(learner, message: str) -> str:
    """Commit the work folder and delete the practice area, as in CI, then check."""
    commit_all(learner, message)
    shutil.rmtree(learner / ".scenarios")
    return check(learner)


def commit_on_branch(learner, branch, path, text, message) -> None:
    repo = me(learner)
    git(repo, "switch", "-q", "-c", branch)
    (repo / path).write_text(text)
    git(repo, "add", path)
    git(repo, "commit", "-qm", message)


# --------------------------------------------------------------------------- the practice area


def test_setup_is_deterministic(tmp_path):
    spec = importlib.util.spec_from_file_location("capstone_setup", ROOT / "modules" / SLUG / "setup.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.setup(tmp_path / "a", tmp_path / "w")
    mod.setup(tmp_path / "b", tmp_path / "w")
    heads = [git(tmp_path / x / "shared.git", "rev-parse", "main").strip() for x in "ab"]
    assert heads[0] == heads[1]
    log = git(tmp_path / "a" / "shared.git", "log", "--format=%s|%ae", "main").splitlines()
    assert log == [
        "Merge branch 'add-priya'|priya@example.com",
        "Add Priya to the team|priya@example.com",
        "Start the team cookbook|sam@example.com",
    ]
    assert (tmp_path / "a" / "team.py").is_file() and not (tmp_path / "a" / "me").exists()


def test_teammate_script_is_ordered_and_idempotent(learner):
    start(learner, SLUG)
    git(learner / AREA, "clone", "-q", "shared.git", "me")
    shared = learner / AREA / "shared.git"
    r = sol.team(learner, "task2", check=False)
    assert r.returncode != 0 and "Task 1" in r.stderr, r.stdout + r.stderr  # before you joined
    for step, needs in (("task3", "task2"), ("task4", "task3")):
        r = sol.team(learner, step, check=False)
        assert r.returncode != 0 and f"python ../team.py {needs}" in r.stderr, r.stdout + r.stderr
    shutil.rmtree(me(learner))
    sol.task1(learner)
    sol.team(learner, "task2")
    before = git(shared, "rev-parse", "main")
    assert "already happened" in sol.team(learner, "task2").stdout
    assert git(shared, "rev-parse", "main") == before
    r = sol.team(learner, "task3", check=False)  # your pancakes aren't pushed yet
    assert r.returncode != 0 and "Task 2" in r.stderr, r.stdout + r.stderr
    # (not log order: commits made in the same second can be listed either way)
    assert git(shared, "log", "-1", "--format=%s", "main").strip() == "Merge branch 'add-lemonade'"
    assert "Add the lemonade recipe" in git(shared, "log", "--format=%s", "main").splitlines()


# --------------------------------------------------------------------------- the happy paths


def test_reference_solution_passes_locally_and_in_ci(learner, tmp_path):
    start(learner, SLUG)
    r = course(learner, "check", SLUG)
    assert r.returncode == 1 and "git clone shared.git me" in r.stdout, r.stdout

    sol.task1(learner)  # task 1 alone is a quick win
    assert task_status(learner, tmp_path) == {**NOT_DONE, 1: True}
    sol.task2(learner)
    assert task_status(learner, tmp_path) == {**NOT_DONE, 1: True, 2: True}
    sol.task3(learner)
    assert task_status(learner, tmp_path) == {**REQUIRED, 4: False}
    sol.task4(learner)
    r = course(learner, "check", SLUG)
    assert r.returncode == 0, r.stdout
    assert task_status(learner, tmp_path) == REQUIRED  # the optional task isn't needed

    commit_all(learner, "Ship three features with a team")
    shutil.rmtree(learner / ".scenarios")  # CI has no practice area: the committed bundle must pass
    assert course(learner, "ci").returncode == 0


def test_solve_completes_the_required_tasks(learner, tmp_path):
    start(learner, SLUG)
    sol.solve(learner)
    assert course(learner, "check", SLUG).returncode == 0
    assert task_status(learner, tmp_path) == REQUIRED


def test_optional_release_can_be_completed(learner, tmp_path):
    start(learner, SLUG)
    sol.solve(learner)
    sol.task5(learner)
    assert task_status(learner, tmp_path) == ALL
    commit_all(learner, "Release v1.0")
    shutil.rmtree(learner / ".scenarios")
    assert course(learner, "ci", "--progress-dir", str(tmp_path / "ci")).returncode == 0


def test_conflict_during_the_pull_works_too(learner, tmp_path):
    """Merge your branch first, get rejected, and meet the conflict in the merge pull instead:
    here HEAD is your side, so a plain "keep both" puts the lines in the wrong order."""
    start(learner, SLUG)
    sol.task1(learner)
    sol.task2(learner)
    repo = me(learner)
    git(repo, "switch", "-q", "-c", "list-pancakes")
    sol.edit(repo / "index.md", SOUP_LINE, f"{PANCAKES_LINE}\n{SOUP_LINE}")
    git(repo, "commit", "-qam", "List the pancakes on the home page")
    sol.merge_branch(learner, "list-pancakes")
    sol.team(learner, "task3")
    sol.push_rejected(learner)
    git(repo, "-c", "merge.conflictStyle=merge", "pull", "--no-rebase", "--no-edit", check=False)
    sol.resolve(repo / "index.md", lambda ours, theirs: ours + theirs)  # pancakes first: wrong order
    git(repo, "add", "index.md")
    git(repo, "commit", "-q", "--no-edit")
    git(repo, "push", "-q")
    sol.bundle(learner)
    out = check(learner)
    assert "alphabetical order" in out and "git switch -c fix-recipe-list" in out, out

    # following the advice: a fix on a branch, merged with --no-ff
    git(repo, "switch", "-q", "-c", "fix-recipe-list")
    text = (repo / "index.md").read_text()
    lemonade = "- [Lemonade](recipes/lemonade.md)\n"
    (repo / "index.md").write_text(text.replace(lemonade, "").replace(PANCAKES_LINE, lemonade + PANCAKES_LINE))
    git(repo, "commit", "-qam", "Fix the recipe list")
    sol.merge_branch(learner, "fix-recipe-list")
    git(repo, "push", "-q")
    sol.bundle(learner)
    assert task_status(learner, tmp_path) == {**NOT_DONE, 1: True, 2: True, 3: True}


# --------------------------------------------------------------------------- the bundle


def test_missing_bundle_is_explained(learner):
    start(learner, SLUG)
    git(learner / AREA, "clone", "-q", "shared.git", "me")
    out = check(learner)
    assert "answer.bundle doesn't exist yet" in out, out
    assert "git bundle create ../../../work/git-capstone/answer.bundle --all" in out, out


def test_stale_bundle_is_explained(learner):
    start(learner, SLUG)
    sol.task1(learner)
    sol.task2_until_rejected(learner)
    git(me(learner), "pull", "-q", "--no-rebase", "--no-edit")
    git(me(learner), "push", "-q")  # done, but bundled before that
    out = check(learner)
    assert "made before that" in out, out


def test_bundle_from_shared_is_explained(learner):
    start(learner, SLUG)
    sol.solve(learner)
    git(learner / AREA / "shared.git", "bundle", "create", "-q", "../../../work/git-capstone/answer.bundle", "--all")
    assert "you ran the command in shared.git" in " ".join(check(learner).split())


def test_lessons_printf_route_writes_the_pancakes_recipe(learner):
    """The terminal alternative in Task 2 step 2 runs as shown and gives exactly the file the lesson lists."""
    start(learner, SLUG)
    sol.task1(learner)
    command = next(line.strip() for line in (ROOT / "modules" / SLUG / "lesson.md").read_text().splitlines()
                   if line.strip().startswith("printf '# Pancakes"))
    repo = me(learner)
    git(repo, "switch", "-q", "-c", "add-pancakes")
    subprocess.run(command, shell=True, cwd=repo, check=True)
    assert (repo / "recipes" / "pancakes.md").read_text() == sol.PANCAKES


def test_bundle_without_all_is_explained(learner):
    """A bundle of just `main` has no origin/main: the message names the missing --all, not only shared.git."""
    start(learner, SLUG)
    sol.solve(learner)
    git(me(learner), "bundle", "create", "-q", "../../../work/git-capstone/answer.bundle", "main")
    out = " ".join(check(learner).split())
    assert "you left out `--all`" in out and "cd .scenarios/git-capstone/me" in out, out


def test_bundle_from_course_folder_is_explained(learner):
    start(learner, SLUG)
    sol.solve(learner)
    git(learner, "bundle", "create", "-q", "work/git-capstone/answer.bundle", "--all")
    assert "doesn't contain the team cookbook" in check(learner)


def test_correct_bundle_survives_scenario_reset(learner, tmp_path):
    start(learner, SLUG)
    sol.solve(learner)
    sol.task5(learner)
    course(learner, "start", SLUG, "--reset-scenario")
    assert not me(learner).exists()
    assert (learner / AREA / "shared.git").is_dir()
    assert task_status(learner, tmp_path) == ALL


def test_module_can_be_redone_after_reset(learner, tmp_path):
    start(learner, SLUG)
    sol.task1(learner)
    sol.task2(learner)
    course(learner, "start", SLUG, "--reset-scenario")
    sol.solve(learner)
    assert task_status(learner, tmp_path) == REQUIRED


# --------------------------------------------------------------------------- Task 1: a missing merge commit


def test_fast_forward_is_caught_and_repaired(learner, tmp_path):
    start(learner, SLUG)
    git(learner / AREA, "clone", "-q", "shared.git", "me")
    repo = me(learner)
    git(repo, "switch", "-q", "-c", "join-the-team")
    sol.append(repo / "TEAM.md", "- Ada: new cook")
    git(repo, "commit", "-qam", "Add me to the team")
    git(repo, "switch", "-q", "main")
    git(repo, "merge", "-q", "join-the-team")  # forgot --no-ff: a fast-forward
    git(repo, "push", "-q")
    sol.bundle(learner)
    out = check(learner)
    assert "fast-forward" in out and "--no-ff" in out and "git switch -c update-my-entry" in out, out
    assert task_status(learner, tmp_path)[1] is False

    # the advice: a follow-up change on a branch, merged with --no-ff (no history rewriting)
    git(repo, "switch", "-q", "-c", "update-my-entry")
    sol.edit(repo / "TEAM.md", "- Ada: new cook", "- Ada: pancakes")
    git(repo, "commit", "-qam", "Say what I like to cook")
    sol.merge_branch(learner, "update-my-entry")
    git(repo, "push", "-q")
    sol.bundle(learner)
    assert task_status(learner, tmp_path) == {**NOT_DONE, 1: True}


def test_commit_straight_on_main_is_caught_in_ci_too(learner):
    start(learner, SLUG)
    git(learner / AREA, "clone", "-q", "shared.git", "me")
    sol.append(me(learner) / "TEAM.md", "- Ada: new cook")
    git(me(learner), "commit", "-qam", "Add me to the team")
    git(me(learner), "push", "-q")
    sol.bundle(learner)
    assert "made straight on main" in check(learner)
    assert "made straight on main" in ci_check(learner, "Straight to main")


def test_merged_but_not_pushed_is_explained(learner):
    start(learner, SLUG)
    git(learner / AREA, "clone", "-q", "shared.git", "me")
    repo = me(learner)
    git(repo, "switch", "-q", "-c", "join-the-team")
    sol.append(repo / "TEAM.md", "- Ada: new cook")
    git(repo, "commit", "-qam", "Add me to the team")
    sol.merge_branch(learner, "join-the-team")
    sol.bundle(learner)
    assert "it hasn't been pushed" in check(learner)


# --------------------------------------------------------------------------- Task 2: the rejected push


def test_rejected_push_not_resolved_is_explained_in_ci_too(learner, tmp_path):
    start(learner, SLUG)
    sol.task1(learner)
    sol.task2_until_rejected(learner)
    sol.bundle(learner)
    out = check(learner)
    assert "Sam has pushed meanwhile" in out and "git pull --no-rebase --no-edit" in out, out
    git(me(learner), "fetch", "-q")  # e.g. a plain `git pull` that refused to reconcile
    sol.bundle(learner)
    out = check(learner)
    assert "your push was rejected" in out and "git pull --no-rebase --no-edit" in out, out
    assert task_status(learner, tmp_path) == {**NOT_DONE, 1: True}
    out = ci_check(learner, "Rejected")
    assert "your push was rejected" in out, out


def test_pull_rebase_that_flattens_the_merge_is_caught_and_repaired(learner, tmp_path):
    start(learner, SLUG)
    sol.task1(learner)
    sol.task2_until_rejected(learner)
    git(me(learner), "pull", "-q", "--rebase")
    git(me(learner), "push", "-q")
    sol.bundle(learner)
    out = check(learner)
    assert "git pull --rebase" in out and "git merge --no-ff --no-edit add-pancakes" in out, out
    assert task_status(learner, tmp_path) == {**NOT_DONE, 1: True}

    # the advice: merge the branch again (it still has the original commit)
    sol.merge_branch(learner, "add-pancakes")
    git(me(learner), "push", "-q")
    sol.bundle(learner)
    assert task_status(learner, tmp_path) == {**NOT_DONE, 1: True, 2: True}


def test_pull_rebase_with_the_branch_deleted_is_explained_in_ci(learner, tmp_path):
    start(learner, SLUG)
    sol.task1(learner)
    sol.task2_until_rejected(learner)
    git(me(learner), "pull", "-q", "--rebase")
    git(me(learner), "push", "-q")
    git(me(learner), "branch", "-q", "-D", "add-pancakes")
    sol.bundle(learner)
    out = ci_check(learner, "Rebased")
    assert "git pull --rebase" in out and "git switch -c pancakes-tip" in out, out


def test_force_push_that_drops_sams_work_is_caught_and_repaired(learner, tmp_path):
    start(learner, SLUG)
    sol.task1(learner)
    sol.task2_until_rejected(learner)
    git(me(learner), "push", "-q", "--force")
    sol.bundle(learner)
    out = check(learner)
    assert "git push --force" in out and "python ../team.py task2" in out, out
    assert task_status(learner, tmp_path) == {**NOT_DONE, 1: True}

    # following the advice repairs it: Sam pushes again, you pull and push
    sol.team(learner, "task2")
    git(me(learner), "pull", "-q", "--no-rebase", "--no-edit")
    git(me(learner), "push", "-q")
    sol.bundle(learner)
    assert task_status(learner, tmp_path) == {**NOT_DONE, 1: True, 2: True}


def test_force_push_message_in_ci(learner):
    start(learner, SLUG)
    sol.task1(learner)
    sol.task2_until_rejected(learner)
    git(me(learner), "push", "-q", "--force")
    sol.bundle(learner)
    out = ci_check(learner, "Force-pushed")
    assert "git push --force" in out and "Add the lemonade recipe" in out, out


# --------------------------------------------------------------------------- Task 3: the conflict


def test_merge_in_progress_is_explained(learner):
    start(learner, SLUG)
    sol.task1(learner)
    sol.task2(learner)
    sol.task3_until_conflict(learner)
    sol.bundle(learner)
    out = check(learner)
    assert "in the middle of a merge" in out and "index.md still has a conflict" in out, out


def test_committed_markers_are_caught_and_repaired(learner, tmp_path):
    start(learner, SLUG)
    sol.task1(learner)
    sol.task2(learner)
    sol.task3_until_conflict(learner)
    repo = me(learner)
    git(repo, "add", "index.md")
    git(repo, "commit", "-q", "--no-edit")  # markers and all
    git(repo, "push", "-q")
    sol.bundle(learner)
    out = check(learner)
    assert "conflict marker lines" in out and "git switch -c fix-recipe-list" in out, out
    assert task_status(learner, tmp_path) == {**NOT_DONE, 1: True, 2: True}

    # the advice: a fix on a branch, merged with --no-ff
    git(repo, "switch", "-q", "-c", "fix-recipe-list")
    sol.resolve(repo / "index.md", sol.alphabetical)
    git(repo, "commit", "-qam", "Fix the recipe list")
    sol.merge_branch(learner, "fix-recipe-list")
    git(repo, "push", "-q")
    sol.bundle(learner)
    assert task_status(learner, tmp_path) == {**NOT_DONE, 1: True, 2: True, 3: True}


def test_keeping_only_one_side_is_explained(learner):
    start(learner, SLUG)
    sol.task1(learner)
    sol.task2(learner)
    sol.task3_until_conflict(learner)
    repo = me(learner)
    sol.resolve(repo / "index.md", lambda ours, theirs: theirs)  # only your line
    git(repo, "add", "index.md")
    git(repo, "commit", "-q", "--no-edit")
    sol.bundle(learner)
    out = check(learner)
    assert "lost Priya's" in out and "keep both" in out, out


# --------------------------------------------------------------------------- Task 4: the review


def test_merged_without_fixing_is_explained_and_repaired(learner, tmp_path):
    start(learner, SLUG)
    sol.task1(learner)
    sol.task2(learner)
    sol.task3(learner)
    repo = me(learner)
    sol.team(learner, "task4")
    git(repo, "fetch", "-q")
    git(repo, "switch", "-q", "add-smoothie")
    sol.merge_branch(learner, "add-smoothie")  # merged as Sam wrote it
    git(repo, "push", "-q")
    sol.bundle(learner)
    out = check(learner)
    assert "30 minutes" in out and "git switch add-smoothie" in out, out
    assert task_status(learner, tmp_path) == {**REQUIRED, 4: False}

    # the advice: fix it on the branch, merge again
    git(repo, "switch", "-q", "add-smoothie")
    sol.edit(repo / "recipes" / "smoothie.md", "blend for 30 minutes", "blend for 30 seconds")
    git(repo, "commit", "-qam", "Blend the smoothie for 30 seconds")
    sol.merge_branch(learner, "add-smoothie")
    git(repo, "push", "-q")
    sol.bundle(learner)
    assert task_status(learner, tmp_path) == REQUIRED


def test_fix_straight_on_main_is_caught_and_repaired(learner, tmp_path):
    start(learner, SLUG)
    sol.task1(learner)
    sol.task2(learner)
    sol.task3(learner)
    repo = me(learner)
    sol.team(learner, "task4")
    git(repo, "fetch", "-q")
    git(repo, "merge", "-q", "--no-ff", "--no-edit", "origin/add-smoothie")
    sol.edit(repo / "recipes" / "smoothie.md", "blend for 30 minutes", "blend for 30 seconds")
    git(repo, "commit", "-qam", "Blend the smoothie for 30 seconds")  # on main
    git(repo, "push", "-q")
    sol.bundle(learner)
    out = check(learner)
    assert "made straight on main" in out and "git switch -c smoothie-tip" in out, out

    git(repo, "switch", "-q", "-c", "smoothie-tip")
    sol.append(repo / "recipes" / "smoothie.md", "Serve it cold.")
    git(repo, "commit", "-qam", "Say how to serve the smoothie")
    sol.merge_branch(learner, "smoothie-tip")
    git(repo, "push", "-q")
    sol.bundle(learner)
    assert task_status(learner, tmp_path) == REQUIRED


def test_a_fix_may_mention_a_minute_somewhere_else_in_the_method(learner, tmp_path):
    """Only the wrong value (30 minutes) is rejected, not every use of the word."""
    start(learner, SLUG)
    sol.task1(learner)
    sol.task2(learner)
    sol.task3(learner)
    repo = me(learner)
    sol.team(learner, "task4")
    git(repo, "fetch", "-q")
    git(repo, "switch", "-q", "add-smoothie")
    sol.edit(repo / "recipes" / "smoothie.md", "blend for 30 minutes", "blend for 30 seconds, then rest it for a minute")
    git(repo, "commit", "-qam", "Blend the smoothie for 30 seconds")
    git(repo, "push", "-q")
    sol.merge_branch(learner, "add-smoothie")
    git(repo, "push", "-q")
    sol.bundle(learner)
    assert task_status(learner, tmp_path) == REQUIRED


def test_writing_your_own_smoothie_warns_about_the_add_add_conflict(learner):
    start(learner, SLUG)
    sol.task1(learner)
    sol.task2(learner)
    sol.task3(learner)
    repo = me(learner)
    git(repo, "switch", "-q", "-c", "my-smoothie")
    (repo / "recipes" / "smoothie.md").write_text("# Smoothie\n\n## Method\n\nBlend it.\n")
    git(repo, "add", "recipes/smoothie.md")
    git(repo, "commit", "-qm", "Add my own smoothie")
    sol.merge_branch(learner, "my-smoothie")  # merged on main, never pushed
    sol.team(learner, "task4")
    git(repo, "fetch", "-q")
    sol.bundle(learner)
    out = " ".join(check(learner).split())
    assert "rather than writing your own" in out and "conflict in recipes/smoothie.md" in out, out
    # ...and the warning is true: merging Sam's branch really does conflict in that file.
    git(repo, "merge", "--no-ff", "--no-edit", "origin/add-smoothie", check=False)
    assert git(repo, "status", "--porcelain").count("AA recipes/smoothie.md") == 1


# --------------------------------------------------------------------------- Task 5: optional


def test_unpushed_tag_doesnt_block_the_module(learner, tmp_path):
    start(learner, SLUG)
    sol.solve(learner)
    git(me(learner), "tag", "v1.0")
    sol.bundle(learner)  # forgot `git push origin v1.0`
    r = course(learner, "check", SLUG)
    assert r.returncode == 0, r.stdout  # optional task: the module is still complete
    assert task_status(learner, tmp_path) == REQUIRED
    assert "git push origin v1.0" in r.stdout, r.stdout


def test_tag_too_early_is_explained(learner, tmp_path):
    start(learner, SLUG)
    sol.task1(learner)
    sol.task2(learner)
    git(me(learner), "tag", "v1.0")
    git(me(learner), "push", "-q", "origin", "v1.0")
    sol.task3(learner)
    sol.task4(learner)
    out = check(learner)
    assert "doesn't have everything yet" in out and "git tag -d v1.0" in out, out
    assert task_status(learner, tmp_path) == REQUIRED

    # The advice, in the order it's printed: the tag was pushed, so delete it on the server first.
    flat = " ".join(out.split())
    assert flat.index("git push origin --delete v1.0") < flat.rindex("git push origin v1.0"), out
    repo = me(learner)
    git(repo, "switch", "-q", "main")
    git(repo, "pull", "-q", "--no-rebase", "--no-edit")
    git(repo, "tag", "-d", "v1.0")
    git(repo, "tag", "v1.0")
    git(repo, "push", "-q", "origin", "--delete", "v1.0")
    git(repo, "push", "-q", "origin", "v1.0")
    sol.bundle(learner)
    assert task_status(learner, tmp_path) == ALL
