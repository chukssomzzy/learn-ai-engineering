"""Practice code for the lesson's examples. Write test_grades.py next to it as you read.

Run your practice tests:  uv run pytest work/python-testing/test_grades.py
"""


def average(scores):
    """Return the mean of the scores, rounded to 1 decimal place. An empty list gives 0."""
    if len(scores) == 0:
        return 0
    return round(sum(scores) / len(scores), 1)


def letter_grade(score):
    """Return "A" for 90 or more, "B" for 80 or more, "C" for 70 or more, and "F" below 70.

    A score below 0 or above 100 raises ValueError.
    """
    if score < 0 or score > 100:
        raise ValueError(f"score must be from 0 to 100, not {score}")
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    return "F"
