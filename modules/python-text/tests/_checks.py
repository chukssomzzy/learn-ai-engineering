"""Shared helpers for this module's task checks (not a test file itself)."""

import copy
import inspect

from course.testing import call, expect, fail, get_function, load_solution

SPLIT_JOIN = "lesson.md#splitting-and-joining"

# Crashes a beginner is likely to cause in this module, and how to fix each one.
# (text in the error, what to say, lesson anchor)
CRASHES = [
    ("'list' object has no attribute 'join'",
     "join belongs to the separator string, not to the list. Put the separator first and the "
     "list in the brackets: \"\\n\".join(lines), not lines.join(\"\\n\").",
     SPLIT_JOIN),
    ("expected str instance",
     "join can only glue strings together, and one of the items in the list isn't a string.",
     SPLIT_JOIN),
]

# String methods a beginner might call on the list that split() gave back. Only these get the
# "split() gives back a list" advice: a list missing some other method (add, say) is a
# different mistake, which the task's own check explains.
STRING_METHODS = ("strip", "lstrip", "rstrip", "lower", "upper", "title", "capitalize",
                  "replace", "split", "startswith", "endswith", "find", "isdigit", "isalpha")
CRASHES += [
    (f"'list' object has no attribute '{method}'",
     "split() gives back a LIST of pieces, and a list doesn't have string methods like strip(), "
     "lower() or title(). Use them on each piece instead: parts[0].strip(), parts[1].strip(), ...",
     SPLIT_JOIN)
    for method in STRING_METHODS
]


def fn(name):
    """Load solution.py fresh and fetch one function from it."""
    return get_function(load_solution("solution.py"), name)


def source(func):
    """The learner's code for a function, or "" if it can't be read."""
    try:
        return inspect.getsource(func)
    except (OSError, TypeError):
        return ""


def shown(args):
    return ", ".join(repr(a) for a in args)


def run(func, *args, crashes=(), label=None):
    """Call func(*args) like call(), but explain the crashes this module's mistakes cause.

    Each call gets its own copy of the arguments, so a function that changes a list it
    was given can't spoil the next check. `label` replaces the call in messages, for
    arguments too long to show.
    """
    try:
        return func(*copy.deepcopy(args))
    except NotImplementedError:
        pass  # call() below explains it
    except Exception as exc:  # noqa: BLE001 - the learner's crash, explained below
        text = f"{type(exc).__name__}: {exc}"
        for pattern, message, see in [*crashes, *CRASHES]:
            if pattern in text:
                what = label or f"{func.__name__}({shown(args)})"
                fail(f"{what} crashed with {text}\n{message}", see=see)
        if label:
            fail(f"{label} crashed with {text}\nTry it yourself with "
                 "`python -i work/python-text/solution.py` to see the full error.",
                 see="lesson.md#reading-an-error")
    return call(func, *copy.deepcopy(args))


def explain_none(func, args, got, expected, label=None):
    if got is None and expected is not None:
        fail(
            f"{label or func.__name__ + '(' + shown(args) + ')'} gave back None, which means no `return` line ran. "
            "Check that your function ends with a return (not a print()), and that every path "
            "through it reaches one.",
            see="lesson.md#functions",
        )


def check(func, args, expected, see):
    """Call func(*args) and compare with expected, explaining a missing return first."""
    got = run(func, *args)
    explain_none(func, args, got, expected)
    expect(
        got == expected,
        f"{func.__name__}({shown(args)}) should return {expected!r}, but it returned {got!r}.",
        see=see,
    )
    return got


def leftover_spaces(what, got, see):
    """Explain whitespace left at one end of a string that should have been stripped."""
    if not isinstance(got, str) or got == got.strip():
        return
    start, end = got != got.lstrip(), got != got.rstrip()
    expect(
        not (start and not end),
        f"{what} is {got!r}: it still has spaces at the START. Use strip(), which trims both "
        "ends (rstrip() only trims the end).",
        see=see,
    )
    expect(
        not (end and not start),
        f"{what} is {got!r}: it still has spaces at the END. Use strip(), which trims both "
        "ends (lstrip() only trims the start).",
        see=see,
    )


def earlier_task_done(module, name, task, args, expected, see):
    """A later function relies on `name` from an earlier task: make sure it works first."""
    func = get_function(module, name)
    try:
        got = func(*copy.deepcopy(args))
    except NotImplementedError:
        fail(f"This uses {name}() from Task {task}, which isn't written yet. "
             f"Finish Task {task} first.", see=see)
    except Exception:  # noqa: BLE001 - that task's own check explains the crash
        got = None
    if got != expected:
        fail(f"This uses {name}() from Task {task}, which isn't working yet. "
             f"Get the {name}() checks passing first.", see=see)
