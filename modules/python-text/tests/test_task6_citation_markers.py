"""Find and remove citation markers"""

from _checks import check, fn, run

from course.testing import expect, fail

OPTIONAL = True
SEE = "lesson.md#regular-expressions"
STEPS = "lesson.md#task-6-find-and-remove-citation-markers"

NOTE = "Water boils at 100 C [1]. Ice melts at 0 C [2]. Both facts [1][12]."
# What to say when int() is given something that isn't just digits.
NOT_DIGITS = [("invalid literal for int()",
               "int() was given text that isn't just digits, like '[1]' or a long piece of text. "
               "Put the digits in a group and say only digits belong in it, so findall gives back "
               "just the digits: r\"\\[(\\d+)\\]\". (.+ is greedy: it runs on to the last ].)",
               SEE)]

NOT_MARKERS = "Not markers: [a] [] [ 7 ] [4x] (5) [1,2] [-3]."

# (text, the numbers a correct find_citations() gives back)
FIND_CASES = [
    (NOTE, [1, 2, 1, 12]),
    ("One source [3].", [3]),
    ("Long numbers [123] and [007] and [10][20].", [123, 7, 10, 20]),
    ("Again [2] and again [2].", [2, 2]),
    ("[5] at the very start, and at the end [6]", [5, 6]),
    ("Line one [1]\nline two [2]\n", [1, 2]),
]
# (text, what a correct strip_citations() gives back)
STRIP_CASES = [
    (NOTE, "Water boils at 100 C. Ice melts at 0 C. Both facts."),
    ("One source [3].", "One source."),
    ("Spaces   [4] before it, and [5] gone too.", "Spaces before it, and gone too."),
    ("Keep  the   spaces [1] around everything else.", "Keep  the   spaces around everything else."),
    ("Line one [1]\nline two [2]\n", "Line one\nline two\n"),
]
# Text with no markers in it: both functions must leave it alone.
NO_MARKERS = ["", "Just a sentence.", NOT_MARKERS, "Costs $5 (about 4 euros) [", "] 8 ["]


def explain_numbers(got, text):
    """Explain the likely mistakes in a list of numbers from find_citations()."""
    what = f"find_citations({text!r}) gave back {got!r}"
    expect(isinstance(got, list), f"{what}, which isn't a list. It should give back a list of "
                                  "integers, like [1, 2]. re.findall() gives you a list: loop over "
                                  "it and append int(digits) for each one.", see=STEPS)
    if any(isinstance(item, str) and item.startswith("[") for item in got):
        fail(f"{what}: the whole markers, brackets and all. Put the digits in a group, with "
             "brackets around \\d+, so findall gives back just the digits: r\"\\[(\\d+)\\]\".", see=SEE)
    if any(isinstance(item, str) for item in got):
        fail(f"{what}: the numbers are still text. findall always gives back strings: turn each "
             "one into an integer with int(digits).", see=SEE)
    if any(isinstance(item, tuple) for item in got):
        fail(f"{what}: tuples. A pattern with two or more groups gives a tuple for each match. "
             "Only the digits need a group: r\"\\[(\\d+)\\]\".", see=SEE)


def test_find_citations_finds_the_numbers():
    """find_citations() gives back the numbers in the [n] markers"""
    find_citations = fn("find_citations")
    for text, expected in FIND_CASES:
        got = run(find_citations, text, crashes=NOT_DIGITS)
        explain_numbers(got, text)
        if got != expected and all(isinstance(n, int) for n in got):
            if got == expected[:1] and len(expected) > 1:
                fail(f"find_citations({text!r}) gave back {got!r}, but should give back "
                     f"{expected!r}: only the first marker was found. re.search() stops at the "
                     "first match; re.findall() gives back all of them.", see=SEE)
            if got == [n for n in expected if n <= 9] and any(n > 9 for n in expected):
                fail(f"find_citations({text!r}) gave back {got!r}, but should give back "
                     f"{expected!r}: a marker like [12] has two digits and was missed. "
                     "\\d is ONE digit; \\d+ is one or more.", see=SEE)
            if len(got) > len(expected) and any(n not in expected for n in got):
                fail(f"find_citations({text!r}) gave back {got!r}, but should give back "
                     f"{expected!r}: numbers outside brackets, like 100, were found too. Only a "
                     "number inside [ ] is a marker: r\"\\[(\\d+)\\]\".", see=SEE)
            if len(got) < len(expected) and got == sorted(set(expected), key=expected.index)[:len(got)]:
                fail(f"find_citations({text!r}) gave back {got!r}, but should give back "
                     f"{expected!r}: a number that appears twice is listed twice. Don't remove "
                     "repeats.", see=STEPS)
        check(find_citations, (text,), expected, SEE)


def test_find_citations_ignores_other_brackets():
    """find_citations() ignores things that aren't markers"""
    find_citations = fn("find_citations")
    for text in NO_MARKERS:
        got = run(find_citations, text, crashes=NOT_DIGITS)
        explain_numbers(got, text)
        expect(got == [], f"find_citations({text!r}) gave back {got!r}, but there are no markers "
                          "in that text, so it should give back []. A marker is a [, one or more "
                          "digits and a ]: nothing else, so [a], [] and [ 7 ] don't count.",
               see=SEE)
    check(find_citations, ("See [4] and [a] and [ 7 ] and [5].",), [4, 5], SEE)


def explain_text(got, text, expected):
    """Explain the likely mistakes in the text from strip_citations()."""
    what = f"strip_citations({text!r}) gave back {got!r}"
    if got is None:
        fail(f"{what}, which means no `return` line ran. Return the result of re.sub(...): "
             "re.sub gives back a new string, it doesn't change the old one.", see=SEE)
    expect(isinstance(got, str), f"{what}, which isn't text. It should give back the text with the "
                                 "markers removed.", see=STEPS)
    if got == text and text != expected:
        fail(f"{what}: the text wasn't changed. A string method or re.sub gives back a NEW string "
             "and leaves the old one alone: return re.sub(pattern, \"\", text).", see=SEE)
    if got.replace(" ", "") == expected.replace(" ", "") and got != expected:
        fail(f"{what}, but should give back {expected!r}: the spaces aren't right. Take the spaces "
             "just before each marker with it, and leave all other spaces alone: put \" *\" in "
             "front of the marker in the pattern, r\" *\\[\\d+\\]\".", see=SEE)
    if len(got) < len(expected) and "[" not in got and len(got.split()) < len(expected.split()):
        fail(f"{what}, but should give back {expected!r}: too much was removed. A greedy "
             "pattern like \\[.+\\] swallows everything from the first [ to the last ]. Say what "
             "is inside a marker, digits: \\[\\d+\\]. (A ? after the + makes it take as little "
             "as possible, too.)", see=SEE)
    if "[" in got and "[" not in expected or "]" in got and "]" not in expected:
        fail(f"{what}, but should give back {expected!r}: bits of the markers are left, like a "
             "bracket. Remove the whole marker: \\[\\d+\\] is the [, the digits and the ].", see=SEE)


def test_strip_citations_removes_markers_and_spaces_before_them():
    """strip_citations() removes each marker and the spaces before it"""
    strip_citations = fn("strip_citations")
    for text, expected in STRIP_CASES:
        got = run(strip_citations, text)
        explain_text(got, text, expected)
        check(strip_citations, (text,), expected, SEE)


def test_strip_citations_leaves_everything_else_alone():
    """strip_citations() leaves other text alone"""
    strip_citations = fn("strip_citations")
    for text in NO_MARKERS:
        got = run(strip_citations, text)
        what = f"strip_citations({text!r}) gave back {got!r}"
        expect(got == text, f"{what}, but there are no markers in that text, so it should give "
                            f"back the text unchanged: {text!r}. A marker is a [, one or more "
                            "digits and a ]: [a], [] and [ 7 ] are not markers, and neither is "
                            "(5).", see=SEE)
    # Markers right next to letters: the letters stay, and so does their case.
    check(strip_citations, ("Ab [1]C [22]d",), "AbCd", SEE)
