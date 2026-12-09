"""One line of the report: report_line()."""

from .grades import grade
from .names import initials


def report_line(name, score):
    """report_line("Ada Lovelace", 91) is "Ada Lovelace (A.L.): 91, grade A"."""
    return f"{name} ({initials(name)}): {score}, grade {grade(score)}"
