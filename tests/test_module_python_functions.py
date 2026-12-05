"""python-functions: the module's checks, driven through the CLI."""

from helpers import course, start
from solutions import python_functions


def test_unwritten_functions_are_explained(learner):
    start(learner, "python-functions")
    r = course(learner, "check", "python-functions")
    assert r.returncode == 1 and "isn't written yet" in r.stdout


def test_reference_solution_passes(learner):
    start(learner, "python-functions")
    python_functions.solve(learner)
    r = course(learner, "check", "python-functions")
    assert r.returncode == 0, r.stdout
