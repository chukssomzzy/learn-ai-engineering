"""A second posting"""

import re

from _checks import SLUG, TASK7, curriculum_slugs, require, table_data_rows

from course.testing import expect, fail

OPTIONAL = True

MIN_WORDS = 30
MIN_GAPS = 3
MIN_MAP_ROWS = 5
_RULE = re.compile(r"^(-{3,}|\*{3,}|_{3,})$")


def gap_lines(text: str) -> list[str]:
    """Each non-empty line in gaps.md that's a real gap entry: a `-` or `*` bullet, or plain
    text, in any mix -- anything but a blank line or a Markdown horizontal rule (---, ***, ___,
    which isn't a gap)."""
    return [line.strip() for line in text.splitlines()
           if line.strip() and not _RULE.match(line.strip())]


def test_a_second_posting_is_pasted_in():
    """work/interview-loop/posting2.md holds a second, different kind of posting"""
    text = require("posting2.md", TASK7)
    n = len(text.split())
    expect(n >= MIN_WORDS,
           f"work/{SLUG}/posting2.md has only {n} word(s). Paste a second posting, from a "
           "different kind of company (a forward-deployed-engineer role, or a platform team), "
           "not the same one as Task 1.", see=TASK7)


def test_second_posting_is_mapped_too():
    """map2.md has a table of at least 5 rows mapping the second posting, with real module slugs"""
    text = require("map2.md", TASK7)
    data = table_data_rows(text)
    if not data:
        fail("map2.md has no Markdown table yet. Map the second posting the same way Task 1 "
             "mapped the first: `| requirement | module slug | evidence path |`.", see=TASK7)
    expect(len(data) >= MIN_MAP_ROWS,
           f"map2.md's table has {len(data)} row(s), and this task asks for at least "
           f"{MIN_MAP_ROWS}.", see=TASK7)
    slugs = curriculum_slugs()
    for row in data:
        if len(row) < 2:
            continue
        slug = row[1].strip("`")
        expect(slug in slugs,
               f"map2.md's row {row!r} names the module slug {slug!r}, which isn't in "
               "curriculum.toml. Use a real slug, like `llm-rag` or `python-pydantic`.", see=TASK7)


def test_gaps_are_listed():
    """gaps.md lists at least 3 gaps, one per line"""
    gaps = gap_lines(require("gaps.md", TASK7))
    expect(len(gaps) >= MIN_GAPS,
           f"gaps.md lists {len(gaps)} gap(s), one per line. List at least {MIN_GAPS}: "
           "requirements in the second posting that nothing in the course, or your own work, "
           "covers yet.", see=TASK7)
