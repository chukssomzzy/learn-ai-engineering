"""The pull-request test scope (.github/scripts/test_scope.py): module-only changes run that
module's tests plus the platform tests; anything shared runs the whole suite."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("test_scope", ROOT / ".github/scripts/test_scope.py")
test_scope = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(test_scope)


def _scope(*paths):
    return test_scope.scope(list(paths), ROOT)


def test_a_picture_pr_runs_its_module_and_the_platform_tests():
    tests = _scope(
        "modules/llm-rag/lesson.md",
        "modules/llm-rag/images/what-you-built.webp",
        "modules/llm-rag/images/PROMPTS.md",
        "tests/test_module_llm_rag.py",
    ).split()
    assert "tests/test_module_llm_rag.py" in tests
    assert "tests/test_lesson_images.py" in tests and "tests/test_platform.py" in tests
    assert "tests/test_ci_scope.py" in tests
    assert [t for t in tests if t.startswith("tests/test_module_")] == ["tests/test_module_llm_rag.py"]


def test_a_solution_file_belongs_to_its_module():
    tests = _scope("tests/solutions/docker.py").split()
    assert "tests/test_module_docker.py" in tests


def test_two_modules_run_both_their_tests():
    tests = _scope("modules/llm-rag/hints.md", "modules/git-branches/lesson.md").split()
    assert {"tests/test_module_llm_rag.py", "tests/test_module_git_branches.py"} <= set(tests)


def test_a_new_module_without_its_test_file_yet_runs_the_platform_tests():
    tests = _scope("modules/not-built-yet/starter/x.py", "tests/solutions/not_built_yet.py").split()
    assert tests and not [t for t in tests if t.startswith("tests/test_module_")]


def test_shared_changes_run_everything():
    for shared in ("src/course/check.py", "curriculum.toml", "data/course-lessons.jsonl",
                   "tests/conftest.py", "tests/assistant_base/assistant.py",
                   "tests/solutions/__init__.py",
                   ".github/workflows/platform.yml", "pyproject.toml", "docs/AUTHORING.md",
                   "modules/llm-rag"):
        assert _scope("modules/llm-rag/lesson.md", shared) == "full", shared


def test_no_changes_run_everything():
    assert _scope() == "full"
    assert _scope("", "  ") == "full"
