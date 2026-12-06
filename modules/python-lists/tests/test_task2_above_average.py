"""List the students above average"""

import re

from _checks import attempt, check, crashed, fresh, needs, no_return, shown, source

from course.testing import call, expect, fail, get_function, load_solution

SEE = "lesson.md#two-lists-side-by-side-zip"
LOOP = "lesson.md#building-a-list-in-a-loop"
FUNCTIONS = "lesson.md#functions"
CHANGING = "lesson.md#changing-a-list-changes-it-everywhere"

# Mean 81: Bo, Cy and Di are above it. Ada (first) is below, Di (last) is above.
CLASS_A = (("Ada", "Bo", "Cy", "Di"), (60, 91, 85, 88))
# Mean 78.7: Bo and Cy are above it. Bo (first) is above, Ada is below.
CLASS_B = (("Bo", "Ada", "Cy"), (91, 60, 85))

APPEND_NONE = (
    "{call} lost its list: .append() changes the list itself and gives back None, so "
    "result = result.append(name) replaces your list with None. Write result.append(name) on "
    "a line of its own."
)


def checked_above(above_average):
    """Explain the likely mistakes first, so every check below reports the same problem.

    For CLASS_A / CLASS_B: a return inside the loop gives [] / ['Bo'] (or ['Bo'] / ['Bo']
    when it's inside the if); a result = [] inside the loop keeps only the last student,
    ['Di'] / ['Cy']; never adding to result gives [] / []; a < comparison gives ['Ada'].
    """
    got, exc = attempt(above_average, *fresh(CLASS_A))
    src = source(above_average)
    if isinstance(exc, AttributeError) and "NoneType" in str(exc) and "append" in str(exc):
        fail(APPEND_NONE.format(call=shown(above_average, CLASS_A)), see=CHANGING)
    if isinstance(exc, TypeError) and "function" in str(exc):
        fail(
            f"{shown(above_average, CLASS_A)} crashed with TypeError: {exc}. You compared a "
            "score with the average() function itself, not with its answer. Call it once, "
            "before the loop, and store the answer: middle = average(scores). Then compare "
            "each score with middle.",
            see=FUNCTIONS,
        )
    if isinstance(exc, UnboundLocalError) and "average" in str(exc):
        fail(
            f"{shown(above_average, CLASS_A)} crashed with UnboundLocalError: {exc}. You named a "
            "variable average, the same name as your average() function, so Python can't call "
            "the function any more. Give the variable another name: middle = average(scores).",
            see=FUNCTIONS,
        )
    if exc is not None:
        crashed(above_average, CLASS_A)
    if got is None and re.search(r"=\s*\w+\.append\(", src):
        fail(APPEND_NONE.format(call=shown(above_average, CLASS_A)), see=CHANGING)
    if got is None:
        no_return(above_average, CLASS_A)
    if isinstance(got, list) and any(isinstance(x, (int, float)) for x in got):
        fail(
            f"{shown(above_average, CLASS_A)} returned {got!r}: those are scores, but the "
            "teacher wants names. Check each score, but append the name: result.append(name).",
            see=SEE,
        )
    other = call(above_average, *fresh(CLASS_B))
    expect(
        not (got in ([], ["Bo"]) and other == ["Bo"]),
        f"{shown(above_average, CLASS_A)} returned {got!r} and "
        f"{shown(above_average, CLASS_B)} returned {other!r}: the function stopped after the "
        "first student it looked at (or the first one it added). Is your return indented inside "
        "the loop? It belongs after the loop, lined up with for.",
        see=LOOP,
    )
    expect(
        not (got == ["Di"] and other == ["Cy"]),
        f"{shown(above_average, CLASS_A)} returned {got!r}: only the LAST student was kept, "
        "because each pass of the loop throws away the names from before. Is result = [] "
        "indented inside the loop? Move it above the for, lined up with it, so it runs once.",
        see=LOOP,
    )
    expect(
        not (got == [] and other == []),
        f"{shown(above_average, CLASS_A)} returned []: no name was ever added to your list. "
        "Inside the loop, when a score is more than the average, add the name with "
        "result.append(name) on its own line. (result + [name] on its own makes a new list and "
        "throws it away.)",
        see=LOOP,
    )
    expect(
        got != ["Ada"],
        f"{shown(above_average, CLASS_A)} returned ['Ada'], the student BELOW the average. Your "
        "comparison is the wrong way round: keep a name when its score is more than (>) the "
        "average.",
        see=SEE,
    )


def checked_function():
    module = load_solution("solution.py")
    needs(module, "above_average", "average", 1, ([90, 85],), 87.5,
          "lesson.md#task-1-find-the-class-average")
    return get_function(module, "above_average")


def test_above_average_names():
    """above_average() lists the students above the average"""
    above_average = checked_function()
    checked_above(above_average)
    check(above_average, CLASS_A, ["Bo", "Cy", "Di"], SEE)
    check(above_average, CLASS_B, ["Bo", "Cy"], SEE)
    check(above_average, (["Linus", "Ada", "Grace", "Cy", "Bo"], [72, 91, 98, 60, 85]),
          ["Ada", "Grace", "Bo"], SEE)


def test_above_average_is_strictly_above():
    """above_average() leaves out a student exactly on the average"""
    above_average = checked_function()
    checked_above(above_average)
    on_average = (("Ada", "Bo", "Cy"), (80, 70, 90))  # the mean is exactly 80
    got = call(above_average, *fresh(on_average))
    expect(
        got != ["Ada", "Cy"],
        f"{shown(above_average, on_average)} returned ['Ada', 'Cy'], but the average is 80 and "
        "Ada scored exactly 80: that's not above it. Use > (more than), not >=.",
        see=SEE,
    )
    check(above_average, on_average, ["Cy"], SEE)


def test_above_average_empty_class():
    """above_average([], []) is []"""
    above_average = checked_function()
    checked_above(above_average)
    check(above_average, ([], []), [], SEE)


def test_above_average_uses_your_average():
    """above_average() calls your average()"""
    module = load_solution("solution.py")
    needs(module, "above_average", "average", 1, ([90, 85],), 87.5,
          "lesson.md#task-1-find-the-class-average")
    above_average = get_function(module, "above_average")
    checked_above(above_average)  # a wrong answer shows as "same problem as above"
    check(above_average, CLASS_A, ["Bo", "Cy", "Di"], SEE)
    # Swap in a stand-in average of 0: if above_average() really calls average(),
    # every student is now above it.
    module.average = lambda scores: 0
    got = call(above_average, *fresh(CLASS_A))
    expect(
        got == ["Ada", "Bo", "Cy", "Di"],
        "above_average() gets the right answer, but doesn't call your average() function. "
        "Work the average out with middle = average(scores) instead of repeating that code.",
        see=FUNCTIONS,
    )
