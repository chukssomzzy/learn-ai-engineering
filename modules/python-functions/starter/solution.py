"""A report-card toolkit: your first Python functions.

Each task in the lesson's "Your project" section adds one function to this file.
Replace each `raise NotImplementedError` with your own code.
Check your work with:  uv run course check python-functions
"""


# Task 1
def greet(name):
    """Return a greeting for `name`.

    greet("Ada") -> "Hello, Ada!"
    """
    raise NotImplementedError


# Task 2
def grade(score):
    """Return the letter grade for a score.

    90 or more is "A", 80 or more is "B", 70 or more is "C", anything lower is "F".

    grade(95) -> "A"
    grade(80) -> "B"
    grade(42) -> "F"
    """
    raise NotImplementedError


# Task 3
def initials(full_name):
    """Return the initials of a name, in capitals, each followed by a dot.

    initials("Ada Lovelace") -> "A.L."
    initials("grace brewster hopper") -> "G.B.H."
    """
    raise NotImplementedError


# Task 4
def report_line(full_name, score):
    """Return one line of the report card: initials, score and grade.

    Use your initials() and grade() functions inside this one.

    report_line("Ada Lovelace", 95) -> "A.L. scored 95: A"
    report_line("grace brewster hopper", 72) -> "G.B.H. scored 72: C"
    """
    raise NotImplementedError


# Task 5: count_passes(scores)
#
# Write this whole function yourself, including the def line, right under
# this comment. The def line goes at the very left edge (not indented).
# Return how many scores in the list are passes. A pass is 70 or more
# (any score that grade() doesn't turn into an "F").
#
#   count_passes([95, 40, 72]) -> 2
#   count_passes([80, 80, 80]) -> 3
#   count_passes([]) -> 0


# Task 6 (optional)
def best_score(scores):
    """Return the highest score in the list, without using max().

    The list always has at least one score.

    best_score([70, 95, 80]) -> 95
    best_score([55]) -> 55
    """
    raise NotImplementedError
