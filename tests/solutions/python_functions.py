from pathlib import Path

SOLUTION = '''
def greet(name):
    return f"Hello, {name}!"
def rectangle_area(width, height):
    return width * height
def is_even(n):
    return n % 2 == 0
def initials(full_name):
    return "".join(w[0].upper() + "." for w in full_name.split())
def count_vowels(text):
    return sum(1 for ch in text.lower() if ch in "aeiou")
def grade(score):
    if score >= 90:
        return "A"
    elif score >= 80:
        return "B"
    elif score >= 70:
        return "C"
    else:
        return "F"
'''


def solve(learner: Path) -> None:
    (learner / "work/python-functions/solution.py").write_text(SOLUTION)


def break_it(learner: Path) -> None:
    """A wrong solution: every function exists but one returns the wrong value."""
    (learner / "work/python-functions/solution.py").write_text(SOLUTION.replace('f"Hello, {name}!"', '"hi"'))
