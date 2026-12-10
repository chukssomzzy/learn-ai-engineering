"""Run the tests on every push"""

from _checks import (
    JOBS,
    NO_TESTS,
    PATHS,
    TASK1,
    TRIGGERS,
    USES_RUN,
    WORKFLOW_SEE,
    YAML_SEE,
    ci_workflow,
    pytest_requirement,
    require_package,
    require_tests,
    run_package_tests,
    see_for,
    uses_with_pytest,
)

from course.testing import fail

OPTIONAL = False

FIRST = "Fix the check above first: there's no workflow file I can read yet."


def test_package_is_ready():
    """the reportcard package from python-packages is in work/python-packages, with tests"""
    require_package()
    require_tests()


def test_package_tests_pass():
    """the package's tests pass (as they must on GitHub)"""
    require_package()
    require_tests()
    run = run_package_tests()
    if run.code is None:
        fail("The package's tests were still running after 60 seconds, so I stopped them. Is a "
             "test waiting for input, or stuck in a loop?", see=TASK1)
    if run.code == 5:
        fail("pytest found no tests in work/python-packages/tests. Test functions need names "
             "starting with test_, in files whose names start with test_.", see=NO_TESTS)
    if run.code != 0:
        problems = [ln for ln in run.output.splitlines() if ln.startswith(("FAILED ", "ERROR "))]
        shown = "\n".join(problems[:3]) or run.output.strip()[-800:]
        fail("Some of the package's tests fail, so the workflow would go red on GitHub. Run "
             "them yourself: (cd work/python-packages && uv run pytest)\n" + shown,
             see=TASK1)


def test_pytest_is_a_dev_dependency():
    """pyproject.toml lists pytest as a dev dependency"""
    data = require_package()
    where = pytest_requirement(data)
    if where == "dev" or uses_with_pytest():
        return
    if where == "dependencies":
        fail("pytest is in [project] dependencies, so everyone who installs reportcard would get "
             "pytest too. It's only for working on the package: move it to the dev group, from "
             "the course folder:\n  (cd work/python-packages && uv remove pytest && uv add --dev "
             "pytest)", see=TASK1)
    fail("work/python-packages/pyproject.toml doesn't list pytest. On GitHub, `uv run pytest` "
         "runs in your package's own environment, which only has what pyproject.toml asks for, "
         "so it would stop with \"Failed to spawn: `pytest`\". Add it as a dev dependency, from "
         "the course folder:\n  (cd work/python-packages && uv add --dev pytest)\nthen commit "
         "pyproject.toml and the new uv.lock.", see=TASK1)


def test_workflow_file_is_readable():
    """there's a workflow file of yours in .github/workflows that GitHub can read"""
    g = ci_workflow()
    if g.wf is None:
        fail(g.missing, see=WORKFLOW_SEE)
    if g.problem("file"):
        fail(g.problem("file"), see=YAML_SEE if g.wf.error else see_for(g.problem("file"), JOBS))


def test_workflow_runs_on_push_when_the_package_changes():
    """it runs on push, only when work/python-packages changes"""
    g = ci_workflow()
    if g.wf is None or g.problem("trigger") == "first":
        fail(FIRST, see=WORKFLOW_SEE)
    problem = g.problem("trigger")
    if problem:
        # A filter in the wrong place is about triggers; the rest of the "paths" problems are about patterns.
        about_paths = ("paths" in problem or "path " in problem) and "directly under" not in problem
        fail(problem, see=PATHS if about_paths else TRIGGERS)


def test_workflow_runs_the_tests():
    """its job checks out the code, sets up uv, and runs uv run pytest in work/python-packages"""
    g = ci_workflow()
    if g.wf is None or g.problem("job") == "first":
        fail(FIRST, see=WORKFLOW_SEE)
    problem = g.problem("job")
    if problem:
        fail(problem, see=see_for(problem, USES_RUN))
