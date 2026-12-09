"""Run the learner's tests against several versions of studytrack, in one process (not a test file).

    python _runner.py <stop_at_first: 0 or 1> <folder> [<folder> ...]

Each folder holds a copy of the learner's tests/ folder, one version of the studytrack package
and an empty pytest.ini. pytest runs in each folder in turn, writing report.xml (JUnit XML) and
exitcode there. The network is switched off. Starting Python, pytest and Pydantic once, instead
of once per version, keeps `course check` fast. Between runs, every module loaded from the folder
is forgotten, so the next run imports its own studytrack and its own copy of the tests.
"""

import os
import socket
import sys

import pytest


def no_network(*args, **kwargs):
    raise OSError("the course runs your tests without network access")


def run(folder: str, stop_at_first: bool) -> int:
    folder = os.path.realpath(folder)  # /tmp is a link to /private/tmp on a Mac
    path, cwd = list(sys.path), os.getcwd()
    os.chdir(folder)
    sys.path.insert(0, folder)
    try:
        args = [os.path.join(folder, "tests"), "-q", "-p", "no:cacheprovider",
                "--rootdir", folder, "-c", os.path.join(folder, "pytest.ini"),
                "--junitxml", os.path.join(folder, "report.xml"), "-o", "junit_family=xunit2"]
        if stop_at_first:
            args.append("-x")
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
    socket.socket.connect = socket.socket.connect_ex = no_network  # tests of studytrack never need it
    stop_at_first = sys.argv[1] == "1"
    for folder in sys.argv[2:]:
        code = run(folder, stop_at_first)
        with open(os.path.join(folder, "exitcode"), "w") as fh:
            fh.write(str(code))


if __name__ == "__main__":
    main()
