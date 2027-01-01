"""Clarify"""

import re

from _checks import CATEGORIES, TASK1, category_lines, numbers_in, require

from course.testing import expect, fail

MIN_QUESTIONS = 8
MIN_QUESTION_CHARS = 25
MIN_ASSUMPTION_NUMBERS = 3

_TAGGED = re.compile(r"^\s*[-*]\s*\[[^\]]+\]\s*(.+)$")


def test_at_least_eight_clarifying_questions_across_every_category():
    """questions.md has at least 8 "- [category] ..." lines, covering all 8 categories"""
    text = require("questions.md", TASK1)
    found = category_lines(text)
    total = sum(len(lines) for lines in found.values())
    if total == 0:
        fail("questions.md has no \"- [category] ...\" lines yet. Write at least 8 clarifying "
             "questions, each tagged like `- [users] How many people use this a day?`.", see=TASK1)
    expect(total >= MIN_QUESTIONS,
           f"questions.md has {total} clarifying question(s), and this task asks for at least "
           f"{MIN_QUESTIONS}.", see=TASK1)
    missing = [c for c in CATEGORIES if not found[c]]
    if missing:
        fail(f"questions.md has no question tagged [{missing[0]}]. Cover every category: "
             f"{', '.join(CATEGORIES)}.", see=TASK1)


def test_each_tagged_question_is_a_real_question():
    """Each "- [category] ..." line is a real question, not a one-word placeholder"""
    text = require("questions.md", TASK1)
    for lines in category_lines(text).values():
        for line in lines:
            m = _TAGGED.match(line)
            question = m.group(1).strip() if m else line.strip()
            if "?" not in question and len(question) < MIN_QUESTION_CHARS:
                fail(f"This clarifying question looks like a placeholder, not something you'd "
                     f"actually ask Priya: {line.strip()!r}. Each one needs either a question "
                     f"mark or at least {MIN_QUESTION_CHARS} characters.", see=TASK1)


def test_assumptions_section_states_numbers():
    """questions.md's ## Assumptions section states at least 3 separate numeric assumptions"""
    text = require("questions.md", TASK1)
    if "## Assumptions" not in text and "## assumptions" not in text.lower():
        fail("questions.md has no \"## Assumptions\" section. Add one, under your questions, "
             "stating what you're assuming in the absence of an answer.", see=TASK1)
    body = text.lower().split("## assumptions", 1)[1]
    expect(len(numbers_in(body)) >= MIN_ASSUMPTION_NUMBERS,
           "questions.md's Assumptions section doesn't say much with numbers. Each assumption "
           "needs its own number, and this task asks for at least 3 of them, like \"12,000 site "
           "visitors a day\" and \"~18,000 requests a day\", not \"a reasonable number of "
           "visitors\".", see=TASK1)
