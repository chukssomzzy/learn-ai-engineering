"""CI on every push"""

from _studytrack_release import TESTS_WF, check_pytest_dependency, ci_workflow, graded

OPTIONAL = False


def test_pytest_is_a_dev_dependency():
    """studytrack's pyproject.toml lists pytest as a dev dependency"""
    check_pytest_dependency()


def test_tests_workflow_is_readable():
    """.github/workflows/studytrack-tests.yml is there, and GitHub can read it"""
    graded(ci_workflow(), "file", TESTS_WF)


def test_tests_workflow_runs_on_push():
    """it runs on push, only when work/python-capstone changes"""
    graded(ci_workflow(), "trigger", TESTS_WF)


def test_tests_workflow_runs_the_tests():
    """its job checks out the code, sets up uv, and runs uv run pytest in work/python-capstone"""
    graded(ci_workflow(), "job", TESTS_WF)
