"""Ship it with CI and a tag"""

from _studytrack_release import (
    RELEASE_COMMIT,
    RELEASE_WF,
    TESTS_WF,
    annotated_problem,
    check_changelog,
    check_lock,
    check_pytest_dependency,
    check_version,
    need_tag,
    release_workflow,
    tag_commit_problem,
    tag_push_problem,
    ci_workflow,
)

from course.testing import fail

OPTIONAL = False

FIRST = "Fix the check above first: there's no workflow file I can read yet."


def graded(g, stage: str, see: str) -> None:
    if g.wf is None:
        fail(g.missing, see=see)
    problem = g.problem(stage)
    if problem == "first":
        fail(FIRST, see=see)
    if problem:
        fail(problem, see=see)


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


def test_release_workflow_runs_on_tags():
    """.github/workflows/studytrack-release.yml runs when a studytrack-v tag is pushed"""
    g = release_workflow()
    graded(g, "file", RELEASE_WF)
    graded(g, "trigger", RELEASE_WF)


def test_release_workflow_builds_and_releases():
    """it builds studytrack with uv build and makes a GitHub release with the files"""
    graded(release_workflow(), "job", RELEASE_WF)


def test_version_is_1_0_0():
    """pyproject.toml says version = "1.0.0", committed"""
    check_version()


def test_changelog_has_the_release():
    """work/python-capstone/CHANGELOG.md has a dated 1.0.0 section, committed"""
    check_changelog()


def test_lock_is_up_to_date():
    """uv.lock is up to date with pyproject.toml (studytrack 1.0.0), committed"""
    check_lock()


def test_there_is_an_annotated_tag():
    """there's an annotated tag studytrack-v1.0.0"""
    problem = annotated_problem(need_tag())
    if problem:
        fail(problem, see=RELEASE_COMMIT)


def test_tag_is_on_the_release_commit():
    """it's on the commit with version 1.0.0, its changelog, its uv.lock and both workflows"""
    problem = tag_commit_problem(need_tag())
    if problem:
        fail(problem, see=RELEASE_COMMIT)


def test_tag_and_main_are_pushed():
    """the tag, and main with its commit, are on GitHub"""
    problem = tag_push_problem(need_tag())
    if problem:
        fail(problem, see=RELEASE_COMMIT)
