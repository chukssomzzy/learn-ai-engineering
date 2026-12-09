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
    own_workflow = learner / ".github/workflows/package-ci.yml"
    own_workflow.parent.mkdir(parents=True, exist_ok=True)
    own_workflow.write_text("name: My package\n")
    commit_all(learner, "My workflow")

    lesson = upstream / "modules/python-functions/lesson.md"
    lesson.write_text(lesson.read_text() + "\nNew section in v0.2.0.\n")
    set_setting(upstream, "version", "v0.2.0")
    commit_all(upstream, "Course v0.2.0")
    git(upstream, "tag", "v0.2.0")

    r = course(learner, "upgrade")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "New section in v0.2.0." in (learner / "modules/python-functions/lesson.md").read_text()
    assert (learner / "work/python-functions/solution.py").read_text() == solution
    assert own_workflow.read_text() == "name: My package\n"  # a learner's own workflow survives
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
    assert "1 / 24 modules complete" in git(origin, "show", "progress:PROGRESS.md")
    assert git(learner, "rev-parse", "main").strip() == main_before  # main untouched
    assert "unchanged" in course(learner, "publish-progress", str(out)).stdout


def test_check_warns_about_uncommitted_work(learner):
    start(learner, "python-functions")
    python_functions.solve(learner)
    r = course(learner, "check", "python-functions")
    assert r.returncode == 0 and "Not committed yet" in r.stdout and "solution.py" in r.stdout
    commit_all(learner, "Done")
    assert "Not committed yet" not in course(learner, "check", "python-functions").stdout


def test_complete_line_asks_to_commit_and_push_only_while_something_is_left(learner):
    start(learner, "python-functions")
    python_functions.solve(learner)
    ask = "Commit and push to make it official"
    done = "Your work is committed and pushed"

    r = course(learner, "check", "python-functions")  # saved, not committed
    assert "Module complete" in r.stdout and ask in r.stdout and done not in r.stdout, r.stdout

    commit_all(learner, "Done")  # committed, not pushed
    r = course(learner, "check", "python-functions")
    assert "Module complete" in r.stdout and ask in r.stdout and done not in r.stdout, r.stdout
    assert "Not committed yet" not in r.stdout

    git(learner, "push", "-q", "origin", "main")  # nothing left
    r = course(learner, "check", "python-functions")
    assert "Module complete" in r.stdout and done in r.stdout and ask not in r.stdout, r.stdout

    (learner / "work/python-functions/notes.txt").write_text("one more thing\n")  # new change
    r = course(learner, "check", "python-functions")
    assert ask in r.stdout and done not in r.stdout, r.stdout


def test_complete_line_asks_for_a_push_of_course_toml_too(learner):
    start(learner, "python-functions")
    python_functions.solve(learner)
    commit_all(learner, "Done")
    git(learner, "push", "-q", "origin", "main")
    course(learner, "init", "--repo", "ada/my-course")
    commit_all(learner, "Name my repo")  # committed, but only course.toml / README.md changed
    r = course(learner, "check", "python-functions")
    assert "Commit and push to make it official" in r.stdout, r.stdout


def test_complete_line_still_asks_when_the_repo_has_no_remote(learner):
    start(learner, "python-functions")
    python_functions.solve(learner)
    commit_all(learner, "Done")
    git(learner, "remote", "remove", "origin")
    r = course(learner, "check", "python-functions")
    assert "Commit and push to make it official" in r.stdout, r.stdout


def test_init_rejects_placeholders_and_accepts_urls(learner):
    assert course(learner, "init", "--repo", "your-name/your-repo").returncode == 1
    assert course(learner, "init", "--repo", "not a repo").returncode == 1
    r = course(learner, "init", "--repo", "https://github.com/ada/my-course")
    assert r.returncode == 0 and 'repo = "ada/my-course"' in (learner / "course.toml").read_text()


def test_every_module_solution_passes_and_ci_is_green(learner):
    """Each module's reference solution completes it, and CI agrees once committed."""
    from solutions import (
        git_branches, git_capstone, git_commits, git_conflicts, git_pull_requests, git_remotes, git_undo,
        git_bisect, git_rebase, python_classes, python_dicts, python_errors, python_files, python_lists,
        git_releases, python_async, python_capstone, python_http, python_packages, python_pydantic,
        python_sql, python_testing, python_text, workspace,
    )

    for slug, sol in [("workspace", workspace), ("git-commits", git_commits),
                      ("git-branches", git_branches), ("git-pull-requests", git_pull_requests),
                      ("git-conflicts", git_conflicts), ("git-remotes", git_remotes),
                      ("git-capstone", git_capstone),
                      ("python-functions", python_functions), ("python-lists", python_lists),
                      ("git-undo", git_undo), ("python-dicts", python_dicts), ("python-text", python_text),
                      ("python-files", python_files), ("python-errors", python_errors),
                      ("python-testing", python_testing), ("git-rebase", git_rebase),
                      ("python-packages", python_packages), ("python-classes", python_classes),
                      ("python-sql", python_sql), ("git-bisect", git_bisect),
                      ("python-http", python_http), ("python-pydantic", python_pydantic),
                      ("python-async", python_async), ("git-releases", git_releases),
                      ("python-capstone", python_capstone)]:
        # The Docker modules are in test_platform_docker.py: they need Docker and, on a Mac,
        # a folder Docker can see.
        start(learner, slug)
        sol.solve(learner)
        commit_all(learner, f"{slug}: done") if git(learner, "status", "--porcelain").strip() else None
        r = course(learner, "check", slug)
        assert r.returncode == 0, f"{slug}:\n{r.stdout}"
    assert course(learner, "ci").returncode == 0


def test_optional_module_is_labelled_and_skipped_by_next(learner):
    """An optional module shows '(optional)' and 'Next' passes over it."""
    cur = learner / "curriculum.toml"
    text = cur.read_text()
    first = text.index('slug = "workspace"')
    cur.write_text(text[:first] + 'optional = true\n' + text[first:])
    r = course(learner, "status")
    assert "Your workspace (optional)" in r.stdout, r.stdout
    assert "Next:  uv run course start git-commits" in r.stdout, r.stdout


def test_progress_counts_only_required_modules_and_stars_optional_ones():
    from course.progress import render_markdown, render_svg

    def mod(slug, passed, optional=False):
        return {"slug": slug, "title": slug.title(), "status": "passed" if passed else "not started",
                "passed": passed, "optional_module": optional, "quiz": None,
                "tests": {"passed": 0, "total": 0}, "optional": {"done": 0, "total": 0}}

    report = {"course_version": "test", "modules": [
        mod("a", True), mod("sql", True, optional=True), mod("docker", False, optional=True), mod("b", False)]}
    md = render_markdown(report)
    assert "**1 / 2 modules complete.**" in md  # optional modules don't count
    assert "Next up: **B**" in md               # the skipped optional one isn't 'next'
    assert "Sql *(optional)*" in md and "⭐" in md.split("Sql *(optional)*")[1].split("\n")[0]
    assert "1 / 2 modules" in render_svg(report)


def test_check_timeout_defaults_and_can_be_raised(tmp_path):
    """Modules that build Docker images need longer than the default 120 seconds."""
    from course.config import load_curriculum

    (tmp_path / "curriculum.toml").write_text(
        '[[module]]\nslug = "a"\ntitle = "A"\n\n[[module]]\nslug = "b"\ntitle = "B"\ncheck_timeout = 600\n'
    )
    a, b = load_curriculum(tmp_path)
    assert (a.check_timeout, b.check_timeout) == (120, 600)
