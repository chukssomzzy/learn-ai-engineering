"""Shared helpers for this module's task checks (not a test file itself)."""

import inspect

from course.testing import call, expect, fail, get_function, load_solution

# The sample class from the top of solution.py, kept as tuples so no learner function
# can change them. Every call gets fresh list copies (see `fresh`).
NAMES = ("Linus", "Ada", "Grace", "Cy", "Bo")
SCORES = (72, 91, 98, 60, 85)
RANKED = ["Grace", "Ada", "Bo", "Linus", "Cy"]

# Classes where a ranking can go wrong even though the sample class works. Each comes with
# every right answer: Ada and Cy tie on 80, so they can be in either order; in the second
# class two different students are both called Ada, and both must come back.
TIED = (("Ada", "Bo", "Cy"), (80, 90, 80))
TIED_RANKED = (["Bo", "Ada", "Cy"], ["Bo", "Cy", "Ada"])
SAME_NAME = (("Ada", "Bo", "Ada"), (70, 90, 85))
SAME_NAME_RANKED = (["Bo", "Ada", "Ada"],)
TRICKY_CLASSES = ((TIED, TIED_RANKED), (SAME_NAME, SAME_NAME_RANKED))


def fn(name):
    """Load solution.py fresh and fetch one function from it."""
    return get_function(load_solution("solution.py"), name)


def fresh(args):
    """New list copies of any list arguments, so each call starts from the same class."""
    return [list(a) if isinstance(a, (list, tuple)) else a for a in args]


def shown(func, args):
    """How a call looks to a learner: average([90, 85])."""
    return f"{func.__name__}({', '.join(repr(a) for a in fresh(args))})"


def source(func):
    try:
        return inspect.getsource(func)
    except (OSError, TypeError):
        return ""


def attempt(func, *args):
    """Call func(*args) and return (result, error), so a check can explain a crash itself.

    "Not written yet" still goes through call(), which explains it.
    """
    try:
        return func(*args), None
    except NotImplementedError:
        call(func, *args)
    except Exception as exc:  # noqa: BLE001 - the caller decides what to say about it
        return None, exc


def crashed(func, args):
    """Report a crash nobody explained more specifically (call() words it for beginners)."""
    call(func, *fresh(args))
    fail(f"{shown(func, args)} crashed. Try the same call yourself with "
         "`python -i work/python-lists/solution.py` to see the full error.",
         see="lesson.md#reading-an-error")


def no_return(func, args):
    expect(
        False,
        f"{shown(func, args)} gave back None, which means no `return` line ran for this input. "
        "Check that your function ends with a return (lined up with for, after the loop), and "
        "that you used return, not print().",
        see="lesson.md#functions",
    )


def check(func, args, expected, see):
    """Call func(*args) and compare with expected, explaining a missing return first."""
    got = call(func, *fresh(args))
    if got is None and expected is not None:
        no_return(func, args)
    expect(
        got == expected,
        f"{shown(func, args)} should return {expected!r}, but it returned {got!r}.",
        see=see,
    )
    return got


def ranks_tricky_classes(ranked):
    """True if ranked() gets every right answer for the tied and same-name classes."""
    for cls, right in TRICKY_CLASSES:
        try:
            got = ranked(*fresh(cls))
        except Exception:  # noqa: BLE001 - Task 3's own check explains the crash
            return False
        if got not in right:
            return False
    return True


def needs(module, caller, name, task, args, expected, see):
    """`caller` relies on an earlier task's function: make sure it works first."""
    func = get_function(module, name)
    try:
        got = func(*fresh(args))
    except NotImplementedError:
        fail(f"{caller}() uses {name}() from Task {task}, which isn't written yet. "
             f"Finish Task {task} first.", see=see)
    except Exception:  # noqa: BLE001 - that task's own check explains the crash
        got = None
    if got != expected:
        fail(f"{caller}() uses {name}() from Task {task}, which isn't working yet. "
             f"Get Task {task} passing first.", see=see)
