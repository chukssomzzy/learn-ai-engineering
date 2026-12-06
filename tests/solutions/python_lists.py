"""Reference solution for python-lists: gradebook stats built in 5 tasks.

Written the way the lesson teaches (loops, zip, sorted pairs), so tests can swap in
a single mistaken function with `write(learner, average=...)`.
"""

from pathlib import Path

HEADER = '''
NAMES = ["Linus", "Ada", "Grace", "Cy", "Bo"]
SCORES = [72, 91, 98, 60, 85]
'''

FUNCTIONS = {
    "average": '''
def average(scores):
    if len(scores) == 0:
        return 0
    return sum(scores) / len(scores)
''',
    "above_average": '''
def above_average(names, scores):
    middle = average(scores)
    result = []
    for name, score in zip(names, scores):
        if score > middle:
            result.append(name)
    return result
''',
    "ranked": '''
def ranked(names, scores):
    pairs = []
    for name, score in zip(names, scores):
        pairs.append([score, name])
    in_order = sorted(pairs, reverse=True)
    return [pair[1] for pair in in_order]
''',
    "top_n": '''
def top_n(names, scores, n):
    lines = []
    for place, name in enumerate(ranked(names, scores)[:n], start=1):
        lines.append(f"{place}. {name}")
    return lines
''',
    "standings": '''
def standings(names, scores):
    pairs = []
    for name, score in zip(names, scores):
        pairs.append([score, name])
    sorted_pairs = sorted(pairs, reverse=True)
    lines = []
    place = 0
    previous = None
    for position, pair in enumerate(sorted_pairs, start=1):
        score = pair[0]
        if score != previous:
            place = position
        lines.append(f"{place}. {pair[1]} ({score})")
        previous = score
    return lines
''',
}

# What the optional task looks like before it's written (as in the starter).
STANDINGS_STUB = '''
def standings(names, scores):
    """Return a line for every student, highest first."""
    raise NotImplementedError
'''

SOLUTION = HEADER + "".join(FUNCTIONS.values())


def write(learner: Path, **replace: str) -> None:
    """Write solution.py: the reference solution with some functions replaced."""
    parts = {**FUNCTIONS, **replace}
    (learner / "work/python-lists/solution.py").write_text(HEADER + "".join(parts.values()))


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write(learner)


def solve_required(learner: Path) -> None:
    """Only the required tasks; the optional standings is still the starter stub."""
    write(learner, standings=STANDINGS_STUB)


def break_it(learner: Path) -> None:
    """A wrong solution: every function exists but one (required) returns the wrong value."""
    broken = FUNCTIONS["average"].replace("sum(scores) / len(scores)", "sum(scores) // len(scores)")
    assert broken != FUNCTIONS["average"]
    write(learner, average=broken)
