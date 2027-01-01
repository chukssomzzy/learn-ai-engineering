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
                   ".github/workflows/platform.yml", "pyproject.toml", "README.md",
                   "modules/llm-rag"):
        assert _scope("modules/llm-rag/lesson.md", shared) == "full", shared


def test_no_changes_run_everything():
    assert _scope() == "full"
    assert _scope("", "  ") == "full"


CURRICULUM = (ROOT / "curriculum.toml").read_text()


def _without_entry(slug):
    """curriculum.toml as it was before the entry for `slug` was added."""
    blocks = CURRICULUM.split("[[module]]")
    kept = [b for b in blocks if f'slug = "{slug}"' not in b]
    assert len(kept) == len(blocks) - 1, slug
    return "[[module]]".join(kept)


def test_adding_a_modules_entry_runs_that_module_not_everything():
    tests = test_scope.scope(["curriculum.toml", "modules/llm-rag/lesson.md"], ROOT,
                             old_curriculum=_without_entry("llm-capstone")).split()
    assert "tests/test_module_llm_capstone.py" in tests and "tests/test_module_llm_rag.py" in tests
    assert "tests/test_platform.py" in tests and "tests/test_quizzes.py" in tests
    assert len([t for t in tests if t.startswith("tests/test_module_")]) == 2


def test_editing_one_entry_runs_that_module():
    old = CURRICULUM.replace('slug = "llm-rag"\ntitle = "', 'slug = "llm-rag"\ntitle = "Old ', 1)
    assert old != CURRICULUM
    tests = test_scope.scope(["curriculum.toml"], ROOT, old_curriculum=old).split()
    assert [t for t in tests if t.startswith("tests/test_module_")] == ["tests/test_module_llm_rag.py"]


def test_other_curriculum_changes_run_everything():
    blocks = CURRICULUM.split("[[module]]")
    moved = "[[module]]".join([blocks[0], blocks[2], blocks[1], *blocks[3:]])
    assert test_scope.scope(["curriculum.toml"], ROOT, old_curriculum=moved) == "full"
    assert test_scope.scope(["curriculum.toml"], ROOT, old_curriculum="not = [toml") == "full"
    assert test_scope.scope(["curriculum.toml"], ROOT, old_curriculum=None) == "full"
    assert test_scope.scope(["curriculum.toml"], ROOT,
                            old_curriculum='extra = 1\n' + CURRICULUM) == "full"


def test_a_doc_runs_the_platform_tests_and_the_module_tests_that_read_it():
    tests = _scope("docs/AUTHORING.md").split()
    assert "tests/test_platform.py" in tests and "tests/test_ci_scope.py" in tests
    assert "tests/test_module_llm_finetune.py" in tests  # it checks a pin in AUTHORING.md
    assert "tests/test_module_python_async.py" not in tests
