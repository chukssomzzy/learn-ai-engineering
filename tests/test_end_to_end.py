"""End-to-end: a fake upstream course and a learner's template copy, driven
through the real CLI as subprocesses.

Real quiz keys are never in the repo, so the upstream fixture swaps each
module's quiz for a one-question quiz whose answer is "yes".
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from course import quiz

ROOT = Path(__file__).resolve().parents[1]
IGNORE = shutil.ignore_patterns(".git", ".venv", "__pycache__", ".scenarios", "answers.local.toml", ".pytest_cache")
GOOD_SOLUTION = '''
def greet(name):
    return f"Hello, {name}!"
def rectangle_area(width, height):
    return width * height
def is_even(n):
    return n % 2 == 0
def initials(full_name):
    return "".join(w[0].upper() + "." for w in full_name.split())
def count_vowels(text):
    return sum(1 for ch in text.lower() if ch in "aeiou")
def grade(score):
    if score >= 90:
        return "A"
    elif score >= 80:
        return "B"
    elif score >= 70:
        return "C"
    else:
        return "F"
'''


def git(repo: Path, *args: str, check: bool = True) -> str:
    r = subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", *args],
        cwd=repo, capture_output=True, text=True,
    )
    if check and r.returncode:
        raise AssertionError(f"git {args} failed: {r.stderr}")
    return r.stdout


def commit_all(repo: Path, message: str) -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)


def course(repo: Path, *args: str) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GITHUB_", "COURSE_"))}
    env["PYTHONPATH"] = str(repo / "src")
    env["NO_COLOR"] = "1"
    return subprocess.run([sys.executable, "-m", "course", *args], cwd=repo, env=env, capture_output=True, text=True)


def set_test_quiz(module_dir: Path) -> None:
    salt = "testsalt"
    data = {"questions": [{
        "id": "q1", "type": "token", "prompt": "Say yes", "salt": salt,
        "answers": [quiz.answer_hash(salt, "q1", "yes")],
    }]}
    (module_dir / "quiz.yaml").write_text(yaml.safe_dump(data))


def set_setting(repo: Path, key: str, value: str) -> None:
    from course.config import set_setting as _set
    _set(repo, key, value)


@pytest.fixture
def upstream(tmp_path: Path) -> Path:
    up = tmp_path / "upstream"
    shutil.copytree(ROOT, up, ignore=IGNORE)
    shutil.rmtree(up / "work")
    (up / "work").mkdir()
    (up / "work" / "README.md").write_text("# Your work\n")
    for module_dir in (up / "modules").iterdir():
        set_test_quiz(module_dir)
    set_setting(up, "upstream", str(up))
    set_setting(up, "version", "v0.1.0")
    git(up, "init", "-q", "-b", "main")
    commit_all(up, "Course v0.1.0")
    git(up, "tag", "v0.1.0")
    return up


@pytest.fixture
def learner(tmp_path: Path, upstream: Path) -> Path:
    """'Use this template': same files, brand-new history, plus a bare origin."""
    me = tmp_path / "learner"
    shutil.copytree(upstream, me, ignore=IGNORE)
    git(me, "init", "-q", "-b", "main")
    commit_all(me, "Initial commit")
    origin = tmp_path / "origin.git"
    git(tmp_path, "init", "-q", "--bare", str(origin))
    git(me, "remote", "add", "origin", str(origin))
    git(me, "push", "-q", "origin", "main")
    return me


def answer_quiz(me: Path, slug: str) -> None:
    (me / "work" / slug / "quiz.yaml").write_text("q1: yes\n")


# --------------------------------------------------------------------------- tests


def test_fresh_copy_is_green(learner):
    r = course(learner, "ci")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Nothing started yet" in r.stdout
    assert "official tests" in r.stdout  # CI used the pinned upstream, not local files


def test_template_repo_uses_its_own_tests(upstream):
    env_r = subprocess.run(
        [sys.executable, "-m", "course", "ci"], cwd=upstream, capture_output=True, text=True,
        env={**os.environ, "COURSE_IS_TEMPLATE": "true", "PYTHONPATH": str(upstream / "src")},
    )
    assert env_r.returncode == 0, env_r.stdout + env_r.stderr
    assert "own tests" in env_r.stdout


def test_quiz_gates_the_project(learner):
    course(learner, "start", "python-functions")
    r = course(learner, "check", "python-functions")
    assert r.returncode == 1
    assert "project is graded once the quiz passes" in r.stdout


def test_workspace_module(learner):
    assert course(learner, "init", "--repo", "ada/my-course").returncode == 0
    assert "raw.githubusercontent.com/ada/my-course/progress/progress.svg" in (learner / "README.md").read_text()
    course(learner, "start", "workspace")
    answer_quiz(learner, "workspace")

    r = course(learner, "check", "workspace")
    assert r.returncode == 1 and "blank" in r.stdout

    hello = learner / "work/workspace/hello.md"
    hello.write_text(hello.read_text().replace("___", "something"))
    r = course(learner, "check", "workspace")
    assert r.returncode == 1 and ("since your last commit" in r.stdout or "never been committed" in r.stdout)

    commit_all(learner, "Complete the workspace module")
    r = course(learner, "check", "workspace")
    assert r.returncode == 0, r.stdout
    assert course(learner, "ci").returncode == 0


def test_python_module_and_tampering(learner):
    course(learner, "start", "python-functions")
    answer_quiz(learner, "python-functions")
    solution = learner / "work/python-functions/solution.py"

    r = course(learner, "check", "python-functions")
    assert r.returncode == 1 and "isn't written yet" in r.stdout

    solution.write_text(GOOD_SOLUTION)
    assert course(learner, "check", "python-functions").returncode == 0

    # A wrong answer plus an edited local test: passes locally, but CI uses the pinned upstream.
    solution.write_text(GOOD_SOLUTION.replace('f"Hello, {name}!"', '"hi"'))
    tests = learner / "modules/python-functions/tests/test_functions.py"
    tests.write_text("def test_everything():\n    assert True\n")
    assert course(learner, "check", "python-functions").returncode == 0
    commit_all(learner, "Sneaky")
    r = course(learner, "ci")
    assert r.returncode == 1, r.stdout
    assert "project to finish" in r.stdout


def test_git_commits_module(learner):
    course(learner, "start", "git-commits")
    answer_quiz(learner, "git-commits")
    d = learner / "work/git-commits"

    # Beginner mistake: commit everything, including scratch.tmp, before ignoring it.
    commit_all(learner, "Start git-commits")
    r = course(learner, "check", "git-commits")
    assert r.returncode == 1 and "git rm --cached" in r.stdout

    (d / ".gitignore").write_text("*.tmp\n")
    git(learner, "rm", "-q", "--cached", "work/git-commits/scratch.tmp")
    commit_all(learner, "Ignore tmp files")
    journal = d / "journal.md"
    for day in (1, 2, 3):
        journal.write_text(journal.read_text() + f"\n## Day {day}\nLearned thing {day}.\n")
        commit_all(learner, f"journal: add day {day}")

    r = course(learner, "check", "git-commits")
    assert r.returncode == 0, r.stdout


def test_git_commits_rejects_two_entries_in_one_commit(learner):
    course(learner, "start", "git-commits")
    answer_quiz(learner, "git-commits")
    d = learner / "work/git-commits"
    (d / ".gitignore").write_text("*.tmp\n")
    commit_all(learner, "Start")
    journal = d / "journal.md"
    journal.write_text(journal.read_text() + "\n## Day 1\na\n\n## Day 2\nb\n")
    commit_all(learner, "journal: two at once")
    journal.write_text(journal.read_text() + "\n## Day 3\nc\n")
    commit_all(learner, "journal: day 3")
    journal.write_text(journal.read_text() + "\n## Day 4\nd\n")
    commit_all(learner, "journal: day 4")
    r = course(learner, "check", "git-commits")
    assert r.returncode == 1 and "adds 2 entries" in r.stdout


def _bundle(me: Path) -> None:
    git(me / ".scenarios/git-undo", "bundle", "create", "-q", "../../work/git-undo/answer.bundle", "main")


def test_git_undo_module(learner):
    r = course(learner, "start", "git-undo")
    assert (learner / ".scenarios/git-undo/.git").is_dir(), r.stdout
    answer_quiz(learner, "git-undo")
    scenario = learner / ".scenarios/git-undo"

    r = course(learner, "check", "git-undo")
    assert r.returncode == 1 and "answer.bundle doesn't exist" in r.stdout

    # Find the lost commit in the reflog and cherry-pick it.
    reflog = git(scenario, "log", "-g", "--format=%H %gs")
    lost = next(line.split()[0] for line in reflog.splitlines() if "Add secret sauce" in line)
    git(scenario, "cherry-pick", lost)
    _bundle(learner)
    r = course(learner, "check", "git-undo")
    assert r.returncode == 0, r.stdout

    # The bundle must be committed for CI (which has no practice repo) to pass too.
    commit_all(learner, "Rescue the secret sauce")
    assert course(learner, "ci").returncode == 0


def test_git_undo_rejects_losing_the_dessert(learner):
    course(learner, "start", "git-undo")
    answer_quiz(learner, "git-undo")
    scenario = learner / ".scenarios/git-undo"
    reflog = git(scenario, "log", "-g", "--format=%H %gs")
    lost = next(line.split()[0] for line in reflog.splitlines() if "Add secret sauce" in line)
    git(scenario, "reset", "-q", "--hard", lost)
    _bundle(learner)
    r = course(learner, "check", "git-undo")
    assert r.returncode == 1 and "dessert.md is missing" in r.stdout


def test_stale_bundle_is_caught(learner):
    course(learner, "start", "git-undo")
    answer_quiz(learner, "git-undo")
    _bundle(learner)  # bundled before fixing anything
    scenario = learner / ".scenarios/git-undo"
    reflog = git(scenario, "log", "-g", "--format=%H %gs")
    git(scenario, "cherry-pick", next(l.split()[0] for l in reflog.splitlines() if "Add secret sauce" in l))
    r = course(learner, "check", "git-undo")
    assert r.returncode == 1 and "made before that" in r.stdout


def test_upgrade_replaces_course_files_only(learner, upstream):
    course(learner, "init", "--repo", "ada/my-course")
    course(learner, "start", "python-functions")
    answer_quiz(learner, "python-functions")
    (learner / "work/python-functions/solution.py").write_text(GOOD_SOLUTION)
    commit_all(learner, "My work")

    lesson = upstream / "modules/python-functions/lesson.md"
    lesson.write_text(lesson.read_text() + "\nNew section in v0.2.0.\n")
    set_setting(upstream, "version", "v0.2.0")
    commit_all(upstream, "Course v0.2.0")
    git(upstream, "tag", "v0.2.0")

    r = course(learner, "upgrade")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "New section in v0.2.0." in (learner / "modules/python-functions/lesson.md").read_text()
    assert (learner / "work/python-functions/solution.py").read_text() == GOOD_SOLUTION
    settings = (learner / "course.toml").read_text()
    assert 'version = "v0.2.0"' in settings and 'repo = "ada/my-course"' in settings
    assert 'upstream = "' + str(upstream) in settings  # learner's own settings kept
    assert "ada/my-course/progress" in (learner / "README.md").read_text()


def test_upgrade_refuses_with_uncommitted_changes(learner):
    (learner / "work/notes.txt").write_text("wip")
    r = course(learner, "upgrade")
    assert r.returncode == 1 and "uncommitted" in r.stdout


def test_progress_is_published_to_its_own_branch(learner, tmp_path):
    course(learner, "start", "python-functions")
    answer_quiz(learner, "python-functions")
    (learner / "work/python-functions/solution.py").write_text(GOOD_SOLUTION)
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
    assert "1 / 4 modules complete" in git(origin, "show", "progress:PROGRESS.md")
    assert git(learner, "rev-parse", "main").strip() == main_before  # main untouched
    # Second publish with no change is a no-op; a change adds one commit.
    assert "unchanged" in course(learner, "publish-progress", str(out)).stdout


def test_correct_bundle_survives_scenario_reset(learner):
    course(learner, "start", "git-undo")
    answer_quiz(learner, "git-undo")
    scenario = learner / ".scenarios/git-undo"
    reflog = git(scenario, "log", "-g", "--format=%H %gs")
    git(scenario, "cherry-pick", next(l.split()[0] for l in reflog.splitlines() if "Add secret sauce" in l))
    _bundle(learner)
    course(learner, "start", "git-undo", "--reset-scenario")  # practice repo rebuilt, bundle still correct
    r = course(learner, "check", "git-undo")
    assert r.returncode == 0, r.stdout


def test_bundle_from_wrong_folder_is_explained(learner):
    course(learner, "start", "git-undo")
    answer_quiz(learner, "git-undo")
    git(learner, "bundle", "create", "-q", "work/git-undo/answer.bundle", "main")  # course repo, not practice repo
    r = course(learner, "check", "git-undo")
    assert r.returncode == 1 and "doesn't contain the practice repo" in r.stdout, r.stdout


def test_bad_journal_commit_is_recoverable(learner):
    course(learner, "start", "git-commits")
    answer_quiz(learner, "git-commits")
    d = learner / "work/git-commits"
    (d / ".gitignore").write_text("*.tmp\n")
    commit_all(learner, "git-commits: start")
    journal = d / "journal.md"
    journal.write_text(journal.read_text() + "\n## Day 1\na\n\n## Day 2\nb\n")
    commit_all(learner, "journal: two at once")  # a mistake...
    for day in (3, 4, 5):                          # ...that more good commits make up for
        journal.write_text(journal.read_text() + f"\n## Day {day}\nx\n")
        commit_all(learner, f"journal: add day {day}")
    r = course(learner, "check", "git-commits")
    assert r.returncode == 0, r.stdout


def test_check_warns_about_uncommitted_work(learner):
    course(learner, "start", "python-functions")
    answer_quiz(learner, "python-functions")
    (learner / "work/python-functions/solution.py").write_text(GOOD_SOLUTION)
    r = course(learner, "check", "python-functions")
    assert r.returncode == 0 and "Not committed yet" in r.stdout and "solution.py" in r.stdout
    commit_all(learner, "Done")
    assert "Not committed yet" not in course(learner, "check", "python-functions").stdout


def test_init_rejects_placeholders_and_accepts_urls(learner):
    assert course(learner, "init", "--repo", "your-name/your-repo").returncode == 1
    assert course(learner, "init", "--repo", "not a repo").returncode == 1
    r = course(learner, "init", "--repo", "https://github.com/ada/my-course")
    assert r.returncode == 0 and 'repo = "ada/my-course"' in (learner / "course.toml").read_text()
