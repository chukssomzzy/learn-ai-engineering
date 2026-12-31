"""Run a learner's my_tests/ against several versions of desk/, in one process (not a test
file) -- python-testing's _runner.py pattern, generalised from one test file + many mutants of
one module to a whole my_tests/ directory + many mutants of a two-file desk/ package.

    python _runner.py <folder> [<folder> ...]

Each folder holds a copy of the learner's my_tests/ directory and one version of desk/ (either a
single-bug "mutant" of the fully-fixed reference, or the learner's own). pytest collects the
whole my_tests/ directory in each folder in turn -- so parametrize, fixtures, classes and helper
modules beside a test all work the normal way -- and writes report.xml (JUnit XML) and exitcode
there. Starting Python and pytest once, instead of once per version, keeps `course check` fast.
Between runs, every module loaded from the folder is forgotten, so the next run imports its own
desk/ and my_tests/, not a cached one from the folder before it.

TEST_TIMEOUT bounds any ONE test function (pytest-timeout, already a course dependency), not the
whole batch: a learner test that loops forever gets reported as a failed test ("Timeout (>Ns)
from pytest-timeout"), same as any other red test, and the rest of that folder -- and every
other folder -- still runs. Without this, one hang in a copy of my_tests/ shared by all ten
folders would starve _checks.py's own outer RUN_TIMEOUT, and every bug's check would wrongly
blame a timeout instead of the one bug whose test actually hangs. The real bound this gives the
WHOLE batch is TEST_TIMEOUT seconds per hanging test, per folder: one hang anywhere is contained
(10 folders worst case is 30s); several hanging at once in the same shared file multiply that,
and can still run past _checks.py's own RUN_TIMEOUT -- which then reports a batch-level failure
instead of blaming one bug for it.
"""

import os
import socket
import sys

import pytest

TEST_TIMEOUT = 3  # seconds, per hanging test, per folder -- see the module docstring above


def no_network(*args, **kwargs):
    raise OSError("the course runs your tests without network access")


def run(folder: str) -> int:
    folder = os.path.realpath(folder)  # /tmp is a link to /private/tmp on a Mac
    path, cwd = list(sys.path), os.getcwd()
    os.chdir(folder)
    sys.path.insert(0, folder)
    try:
        args = [os.path.join(folder, "my_tests"), "-q", "-p", "no:cacheprovider",
                "--rootdir", folder, "--junitxml", os.path.join(folder, "report.xml"),
                "-o", "junit_family=xunit2", "--continue-on-collection-errors",
                "--timeout", str(TEST_TIMEOUT)]
        return int(pytest.main(args))
    finally:
        os.chdir(cwd)
        sys.path[:] = path
        inside = folder + os.sep
        for name, module in list(sys.modules.items()):
            file = getattr(module, "__file__", None)
            if file and os.path.realpath(file).startswith(inside):
                del sys.modules[name]


def main() -> None:
    socket.socket.connect = socket.socket.connect_ex = no_network  # desk/ tests never need it
    for folder in sys.argv[1:]:
        code = run(folder)
        with open(os.path.join(folder, "exitcode"), "w") as fh:
            fh.write(str(code))


if __name__ == "__main__":
    main()
