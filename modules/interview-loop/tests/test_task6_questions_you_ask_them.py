"""Questions you ask them"""

import re

from _checks import CATEGORIES, CATEGORY_LABEL, TASK6, require

from course.testing import expect, fail

OPTIONAL = True

MIN_QUESTIONS = 5
_LINE = re.compile(r"^-\s*\[(\w[\w -]*)\]\s*(.+?)\s*$")


def questions():
    text = require("questions.md", TASK6)
    found = []
    for line in text.splitlines():
        m = _LINE.match(line.strip())
        if m:
            found.append((m.group(1).strip().lower(), m.group(2)))
    if not found:
        fail("questions.md has no questions yet. Write each one as its own line: "
             "`- [team] <your question>?`", see=TASK6)
    return found


def test_at_least_five_questions():
    """questions.md has at least 5 questions"""
    found = questions()
    expect(len(found) >= MIN_QUESTIONS,
           f"questions.md has {len(found)} question(s), tagged with a category. This task asks "
           f"for at least {MIN_QUESTIONS}.", see=TASK6)


def test_every_category_is_covered():
    """team, evals, on-call and how success is measured are each covered at least once"""
    found = questions()
    have = {category for category, _ in found}
    missing = [c for c in CATEGORIES if c not in have]
    if missing:
        fail(f"questions.md has no question tagged [{missing[0]}] "
             f"({CATEGORY_LABEL[missing[0]]}). Cover every category: "
             f"{', '.join(f'[{c}]' for c in CATEGORIES)}.", see=TASK6)
