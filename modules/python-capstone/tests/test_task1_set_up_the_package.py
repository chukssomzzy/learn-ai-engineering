"""Set up the package"""

from _checks import (
    PKG,
    TASK1,
    check_imports_quietly,
    check_pyproject,
    check_task1_files,
    check_usage,
    no_argument_runs,
    run_module,
)

from course.testing import fail

OPTIONAL = False


def test_pyproject_describes_the_package():
    """pyproject.toml names studytrack, needs pydantic, and makes the study command"""
    check_pyproject()


def test_package_files():
    """studytrack/ has __init__.py, and __main__.py with def main"""
    check_task1_files()


def test_imports_run_nothing():
    """importing studytrack and studytrack.__main__ prints nothing"""
    check_imports_quietly()


def test_main_with_no_arguments_prints_usage():
    """main([]) prints a usage line and returns 1"""
    check_imports_quietly()
    check_usage(no_argument_runs()["main"], "main([])")


def test_study_command_prints_usage():
    """the study command, with no arguments, prints the usage line too"""
    check_imports_quietly()
    check_usage(no_argument_runs()["entry"], "The study command (with no arguments)")


def test_python_m_prints_usage():
    """python -m studytrack, with no arguments, prints the usage line"""
    check_imports_quietly()
    r = run_module()
    text = (r.stdout + r.stderr).strip()
    if "Traceback" in r.stderr:
        last = [ln for ln in r.stderr.strip().splitlines() if ln.strip()][-1]
        fail(f"python -m {PKG} crashed: {last}\nRun it yourself, in the project folder, to see "
             f"the whole error: (cd work/python-capstone && uv run python -m {PKG})", see=TASK1)
    if not text.lower().startswith("usage:"):
        fail(f"python -m {PKG} printed {text[:200]!r}. It runs {PKG}/__main__.py: at its bottom, "
             "write\n\nif __name__ == \"__main__\":\n    sys.exit(main())", see=TASK1)
    if r.returncode != 1:
        fail(f"python -m {PKG} printed the usage line, but ended with exit code {r.returncode}, "
             "not 1. The last line of __main__.py hands main's answer to the terminal: "
             "sys.exit(main())", see=TASK1)
