"""Reference solution for python-functions: a report-card toolkit built in 6 tasks.

Written the way the lesson teaches (loops, not one-liners), so tests can swap in
a single mistaken function with `write(learner, task=...)`.
"""

from pathlib import Path

FUNCTIONS = {
    "greet": '''
def greet(name):
    return f"Hello, {name}!"
''',
    "grade": '''
def grade(score):
    if score >= 90:
        return "A"
    elif score >= 80:
        return "B"
    elif score >= 70:
        return "C"
    else:
        return "F"
''',
    "initials": '''
def initials(full_name):
    result = ""
    for word in full_name.split():
        result = result + word[0].upper() + "."
    return result
''',
    "report_line": '''
def report_line(full_name, score):
    return f"{initials(full_name)} scored {score}: {grade(score)}"
''',
    "count_passes": '''
def count_passes(scores):
    count = 0
    for score in scores:
        if score >= 70:
            count = count + 1
    return count
''',
    "best_score": '''
def best_score(scores):
    best = scores[0]
    for score in scores:
        if score > best:
            best = score
    return best
''',
}

# What the optional task looks like before it's written (as in the starter).
BEST_SCORE_STUB = '''
def best_score(scores):
    """Return the highest score in the list, without using max()."""
    raise NotImplementedError
'''

SOLUTION = "".join(FUNCTIONS.values())


def write(learner: Path, **replace: str) -> None:
    """Write solution.py: the reference solution with some functions replaced."""
    parts = {**FUNCTIONS, **replace}
    (learner / "work/python-functions/solution.py").write_text("".join(parts.values()))


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write(learner)


def solve_required(learner: Path) -> None:
    """Only the required tasks; the optional best_score is still the starter stub."""
    write(learner, best_score=BEST_SCORE_STUB)


def break_it(learner: Path) -> None:
    """A wrong solution: every function exists but one (required) returns the wrong value."""
    broken = FUNCTIONS["greet"].replace('f"Hello, {name}!"', '"hi"')
    assert broken != FUNCTIONS["greet"]
    write(learner, greet=broken)
