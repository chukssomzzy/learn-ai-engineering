"""Map a posting"""

from _checks import (
    SLUG, TASK1, committed_path, curriculum_slugs, is_public_url, require, table_data_rows,
)

from course.testing import expect, fail

MIN_ROWS = 8


def test_posting_has_something_pasted_into_it():
    """work/interview-loop/posting.md holds a real posting's requirements"""
    text = require("posting.md", TASK1)
    words = len(text.split())
    expect(words >= 30,
           f"work/{SLUG}/posting.md has only {words} word(s). Paste a real 2026 posting's "
           "requirements into it (the whole posting, or just its requirements section).",
           see=TASK1)


def test_map_has_at_least_eight_rows():
    """map.md has a table of at least 8 rows: requirement | module slug | evidence path"""
    text = require("map.md", TASK1)
    data = table_data_rows(text)
    if not data:
        fail("map.md has no Markdown table yet. Write one row per posting requirement: "
             "`| requirement | module slug | evidence path |`.", see=TASK1)
    for row in data:
        expect(len(row) >= 3,
               f"The row {row!r} in map.md has only {len(row)} cell(s). Each row needs three: "
               "requirement, module slug, evidence path.", see=TASK1)
    expect(len(data) >= MIN_ROWS,
           f"map.md's table has {len(data)} row(s), and this task asks for at least {MIN_ROWS}: "
           "one per requirement in the posting you mapped.", see=TASK1)


def test_every_slug_in_the_map_is_a_real_module():
    """every module slug in map.md's table exists in curriculum.toml"""
    text = require("map.md", TASK1)
    data = table_data_rows(text)
    slugs = curriculum_slugs()
    for row in data:
        if len(row) < 2:
            continue
        slug = row[1].strip("`")
        expect(slug in slugs,
               f"map.md's row {row!r} names the module slug {slug!r}, which isn't in "
               "curriculum.toml. Use a real slug, like `llm-rag` or `python-pydantic` (the folder "
               "name under modules/, not the title).", see=TASK1)


def test_every_evidence_path_is_committed():
    """every evidence path in map.md's table is committed, or a public link"""
    text = require("map.md", TASK1)
    data = table_data_rows(text)
    for row in data:
        if len(row) < 3:
            continue
        path = row[2].strip("`")
        if not path:
            fail(f"map.md's row {row!r} has an empty evidence cell. Point it at a real file "
                 "you've committed (or a public https:// link, if the work isn't in this repo).",
                 see=TASK1)
        if is_public_url(path):
            continue
        expect(committed_path(path),
               f"map.md's row {row!r} points at {path!r}, which isn't a file in your committed "
               "repo (git show HEAD:... can't find it, or it's a directory, not a file). "
               "Evidence is real, already-shipped work: commit and push the file first, point "
               "at one you already have, or use a public https:// link.", see=TASK1)
