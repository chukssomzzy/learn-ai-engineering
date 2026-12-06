"""Shared helpers for this module's task checks (not a test file itself)."""

from course.testing import expect, fail, get_function, load_solution, slug

# Crashes that mean the same thing in every task: (error type, text in the error, why, lesson link).
COMMON_CRASHES = [
    (AttributeError, "'dict_items' object has no attribute 'sort'",
     "counts.items() isn't a list, so it has no .sort(). Use sorted(counts.items(), ...), which "
     "gives back a new sorted list.",
     "lesson.md#sorting-by-value"),
    (TypeError, "missing 1 required positional argument: 'pair'",
     "Write key=get_count, without brackets. With brackets, Python calls get_count() straight "
     "away with no pair, instead of handing the function to sorted() to call on each item.",
     "lesson.md#sorting-by-value"),
    (RuntimeError, "changed size during iteration",
     "A key was added or deleted in a dictionary while a loop was going over that same "
     "dictionary. Leave the dictionary you loop over alone: build a new one and add the pairs "
     "you want to keep to it.",
     "lesson.md#changing-a-dictionary-you-were-given"),
    (TypeError, "'NoneType' and 'int'",
     "Something was None where a number was expected. If you wrote counts.get(word) + 1, give "
     ".get() a default: counts.get(word, 0) + 1. Without one, .get() gives None for a word it "
     "hasn't seen yet.",
     "lesson.md#keyerror-and-get"),
]


def fn(name):
    """Load solution.py fresh and fetch one function from it."""
    return get_function(load_solution("solution.py"), name)


def shown(args):
    return ", ".join(repr(a) for a in args)


def raised_in(exc):
    """The name of the function an error actually came from (the innermost one)."""
    tb, name = exc.__traceback__, None
    while tb is not None:
        name = tb.tb_frame.f_code.co_name
        tb = tb.tb_next
    return name


def run(func, *args, crashes=()):
    """Call func(*args) like course.testing.call(), explaining this module's usual crashes.

    `crashes` adds task-specific explanations, in the same shape as COMMON_CRASHES. It also
    names the right function when one function calls another that isn't written yet.
    """
    name = getattr(func, "__name__", "function")
    before = shown(args)  # now, in case the function changes its arguments before crashing
    try:
        return func(*args)
    except NotImplementedError as exc:
        where = raised_in(exc)
        if where and where != name:
            fail(f"{name}() uses {where}(), which isn't written yet. Write {where}() first: "
                 "replace its `raise NotImplementedError` line with your code.")
        fail(f"{name}() isn't written yet. Replace the `raise NotImplementedError` line with your code.")
    except Exception as exc:  # noqa: BLE001 - any crash is the learner's to fix
        for kind, needle, why, see in [*crashes, *COMMON_CRASHES]:
            if isinstance(exc, kind) and needle in str(exc):
                fail(f"{name}({before}) crashed with {type(exc).__name__}: {exc}\n{why}", see=see)
        fail(
            f"{name}({before}) crashed with {type(exc).__name__}: {exc}\n"
            f"Try the same call yourself with `python -i work/{slug()}/solution.py` to see the full error.",
            see="lesson.md#reading-an-error",
        )


def explain_none(func, args, got, expected):
    if got is None and expected is not None:
        fail(
            f"{func.__name__}({shown(args)}) gave back None, which means no `return` line ran. "
            "Check that your function ends with a return (after the loop, not inside it), and "
            "that you used return, not print().",
            see="lesson.md#functions",
        )


def check(func, args, expected, see, crashes=()):
    """Call func(*args) and compare with expected, explaining a missing return first."""
    got = run(func, *args, crashes=crashes)
    explain_none(func, args, got, expected)
    expect(
        got == expected,
        f"{func.__name__}({shown(args)}) should return {expected!r}, but it returned {got!r}.",
        see=see,
    )
    return got


def expect_type(func, args, got, kind, example, see):
    """A clear message when the answer is the wrong kind of thing (a list instead of a dict...)."""
    names = {dict: "a dictionary", list: "a list", set: "a set", tuple: "a tuple", str: "a string"}
    if got is None or isinstance(got, kind):
        return
    fail(
        f"{func.__name__}({shown(args)}) should return {names[kind]}, like {example}, but it "
        f"returned {names.get(type(got), type(got).__name__)}: {got!r}.",
        see=see,
    )


def earlier_tasks_done(module, needed):
    """Make sure the functions this task builds on work, and point back at their task if not."""
    for name, tasks, args, expected, see in needed:
        func = get_function(module, name)
        try:
            got = func(*args)
        except NotImplementedError:
            fail(f"This task uses {name}() from {tasks}, which isn't written yet. "
                 f"Finish {tasks} first.", see=see)
        except Exception:  # noqa: BLE001 - that task's own check explains the crash
            got = None
        if got != expected:
            fail(f"This task uses {name}() from {tasks}, which isn't working yet: "
                 f"{name}({shown(args)}) should return {expected!r}. Get {tasks} passing first.",
                 see=see)


# Task 2's cleaning checks live here, because Task 1 needs them too once count_words() uses
# clean_words().
CLEAN_SEE = "lesson.md#cleaning-text-before-counting"
CLEAN_TEXT = "Hello, hello world!"
CLEAN_EXPECTED = ["hello", "hello", "world"]


def checked_clean(clean_words):
    """Catch the usual cleaning mistakes first, so every check below reports the same problem."""
    got = run(clean_words, CLEAN_TEXT)
    explain_none(clean_words, (CLEAN_TEXT,), got, CLEAN_EXPECTED)
    expect_type(clean_words, (CLEAN_TEXT,), got, list, "['hello', 'hello', 'world']", CLEAN_SEE)
    expect(
        got != ["Hello,", "hello", "world!"],
        f"clean_words({CLEAN_TEXT!r}) returned {got!r}: the words came back unchanged. Two usual "
        "causes: a line like word.lower() on its own (a string method gives back a NEW string and "
        "never changes word), or word = word.lower() inside the loop followed by returning the "
        "original list (changing the name word doesn't change the list). Build a new list: "
        "result = [] before the loop, result.append(word.lower().strip(\".,!?\")) inside it, and "
        "return result after it.",
        see=CLEAN_SEE,
    )
    expect(
        len(got) != 1,
        f"clean_words({CLEAN_TEXT!r}) returned {got!r}: only one word came back, so the function "
        "stopped after one pass of the loop, or result = [] is inside the loop. return result "
        "goes after the loop and result = [] before it, both lined up with for.",
        see=CLEAN_SEE,
    )
    expect(
        got != ["hello,", "hello", "world"],
        f"clean_words({CLEAN_TEXT!r}) returned {got!r}: only the very end of the text lost its "
        "punctuation, so the comma after 'hello' stayed. .strip() only looks at the start and end "
        "of a string, so stripping the whole text misses the words in the middle. Strip each "
        "word inside the loop instead.",
        see=CLEAN_SEE,
    )
    expect(
        got != ["hello,", "hello", "world!"],
        f"clean_words({CLEAN_TEXT!r}) returned {got!r}: the words are lower case, but the punctuation is "
        "still there. Strip it from each word with word.strip(\".,!?\") and store the result. "
        "(.strip() with nothing in the brackets only removes spaces.)",
        see=CLEAN_SEE,
    )
    expect(
        got != ["Hello", "hello", "world"],
        f"clean_words({CLEAN_TEXT!r}) returned {got!r}: the punctuation is gone, but 'Hello' still has a "
        "capital. Make each word lower case too, with .lower(), and store the result.",
        see=CLEAN_SEE,
    )
