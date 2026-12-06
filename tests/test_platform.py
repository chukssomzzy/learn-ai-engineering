"""Platform behaviour (CI, tampering, upgrade, progress, init), independent of
any one module's content. Modules are solved via tests/solutions/."""

from __future__ import annotations

import os
import subprocess
import sys

from helpers import commit_all, course, git, set_setting, start
from solutions import python_functions


def test_fresh_copy_is_green(learner):
    r = course(learner, "ci")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Nothing started yet" in r.stdout
    assert "official tests" in r.stdout  # CI used the pinned upstream, not local files


def test_template_repo_uses_its_own_tests(upstream):
    r = subprocess.run(
        [sys.executable, "-m", "course", "ci"], cwd=upstream, capture_output=True, text=True,
        env={**os.environ, "COURSE_IS_TEMPLATE": "true", "PYTHONPATH": str(upstream / "src")},
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert "own tests" in r.stdout


def test_quiz_gates_the_project(learner):
    course(learner, "start", "python-functions")
    r = course(learner, "check", "python-functions")
    assert r.returncode == 1
    assert "project is graded once the quiz passes" in r.stdout


def test_tampered_local_tests_are_ignored_in_ci(learner):
    start(learner, "python-functions")
    python_functions.solve(learner)
    assert course(learner, "check", "python-functions").returncode == 0

    # A wrong answer plus gutted local tests: passes locally, but CI uses the pinned upstream.
    python_functions.break_it(learner)
    tests_dir = learner / "modules/python-functions/tests"
    for f in tests_dir.glob("test_*.py"):
        f.unlink()
    (tests_dir / "test_task1_everything.py").write_text('"""Everything"""\ndef test_everything():\n    assert True\n')
    assert course(learner, "check", "python-functions").returncode == 0
    commit_all(learner, "Sneaky")
    r = course(learner, "ci")
    assert r.returncode == 1, r.stdout
    assert "project to finish" in r.stdout


def test_upgrade_replaces_course_files_only(learner, upstream):
    course(learner, "init", "--repo", "ada/my-course")
    start(learner, "python-functions")
    python_functions.solve(learner)
    commit_all(learner, "My work")
    solution = (learner / "work/python-functions/solution.py").read_text()

    lesson = upstream / "modules/python-functions/lesson.md"
    lesson.write_text(lesson.read_text() + "\nNew section in v0.2.0.\n")
    set_setting(upstream, "version", "v0.2.0")
    commit_all(upstream, "Course v0.2.0")
    git(upstream, "tag", "v0.2.0")

    r = course(learner, "upgrade")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "New section in v0.2.0." in (learner / "modules/python-functions/lesson.md").read_text()
    assert (learner / "work/python-functions/solution.py").read_text() == solution
    settings = (learner / "course.toml").read_text()
    assert 'version = "v0.2.0"' in settings and 'repo = "ada/my-course"' in settings
    assert 'upstream = "' + str(upstream) in settings  # learner's own settings kept
    assert "ada/my-course/progress" in (learner / "README.md").read_text()


def test_upgrade_refuses_with_uncommitted_changes(learner):
    (learner / "work/notes.txt").write_text("wip")
    r = course(learner, "upgrade")
    assert r.returncode == 1 and "uncommitted" in r.stdout


def test_progress_is_published_to_its_own_branch(learner, tmp_path):
    start(learner, "python-functions")
    python_functions.solve(learner)
    commit_all(learner, "Done")
    main_before = git(learner, "rev-parse", "main").strip()

    out = tmp_path / "progress-out"
    course(learner, "ci", "--progress-dir", str(out))
    assert {"progress.svg", "PROGRESS.md", "progress.json"} <= {p.name for p in out.iterdir()}
    r = course(learner, "publish-progress", str(out))
    assert r.returncode == 0, r.stdout + r.stderr

    origin = tmp_path / "origin.git"
    files = git(origin, "ls-tree", "--name-only", "progress").split()
    assert "progress.svg" in files and "PROGRESS.md" in files
    assert "1 / 16 modules complete" in git(origin, "show", "progress:PROGRESS.md")
    assert git(learner, "rev-parse", "main").strip() == main_before  # main untouched
    assert "unchanged" in course(learner, "publish-progress", str(out)).stdout


def test_check_warns_about_uncommitted_work(learner):
    start(learner, "python-functions")
    python_functions.solve(learner)
    r = course(learner, "check", "python-functions")
    assert r.returncode == 0 and "Not committed yet" in r.stdout and "solution.py" in r.stdout
    commit_all(learner, "Done")
    assert "Not committed yet" not in course(learner, "check", "python-functions").stdout


def test_init_rejects_placeholders_and_accepts_urls(learner):
    assert course(learner, "init", "--repo", "your-name/your-repo").returncode == 1
    assert course(learner, "init", "--repo", "not a repo").returncode == 1
    r = course(learner, "init", "--repo", "https://github.com/ada/my-course")
    assert r.returncode == 0 and 'repo = "ada/my-course"' in (learner / "course.toml").read_text()


def test_every_module_solution_passes_and_ci_is_green(learner):
    """Each module's reference solution completes it, and CI agrees once committed."""
    from solutions import (
        git_branches, git_capstone, git_commits, git_conflicts, git_pull_requests, git_remotes, git_undo,
        git_rebase, python_dicts, python_errors, python_files, python_lists, python_testing, python_text,
        workspace,
    )

    for slug, sol in [("workspace", workspace), ("git-commits", git_commits),
                      ("git-branches", git_branches), ("git-pull-requests", git_pull_requests),
                      ("git-conflicts", git_conflicts), ("git-remotes", git_remotes),
                      ("git-capstone", git_capstone),
                      ("python-functions", python_functions), ("python-lists", python_lists),
                      ("git-undo", git_undo), ("python-dicts", python_dicts), ("python-text", python_text),
                      ("python-files", python_files), ("python-errors", python_errors),
                      ("python-testing", python_testing), ("git-rebase", git_rebase)]:
        start(learner, slug)
        sol.solve(learner)
        commit_all(learner, f"{slug}: done") if git(learner, "status", "--porcelain").strip() else None
        r = course(learner, "check", slug)
        assert r.returncode == 0, f"{slug}:\n{r.stdout}"
    assert course(learner, "ci").returncode == 0
