"""A second prompt"""

import re
from difflib import SequenceMatcher

from _checks import (
    DESIGN_SECTIONS, METRIC_WORDS, MIN_FAILURE_ROWS, SECTION_WORD_LIMIT, TASK6, column_index,
    find_table, first_number, has_fence, latency_budget_table, require, require_sections,
    slo_ms, strip_metric_tokens, word_count,
)

from course.testing import expect, fail

OPTIONAL = True

MIN_CELL_CHARS = 3
MAX_SIMILARITY = 0.8
_DP_ID = re.compile(r"\bdp-0[2-8]\b", re.IGNORECASE)


def design2_doc():
    return require("design2.md", TASK6)


def test_design2_names_a_different_prompt_and_is_a_real_second_design():
    """design2.md names a dp-0N prompt other than dp-01, and isn't a near-copy of design.md"""
    text = design2_doc()
    if not _DP_ID.search(text):
        fail("design2.md doesn't name a prompt from data/interview/design-prompts.jsonl other "
             "than dp-01 (your own brief). Say which one you picked, like \"dp-04\".", see=TASK6)
    design_text = require("design.md", TASK6)
    ratio = SequenceMatcher(None, design_text, text).ratio()
    expect(ratio < MAX_SIMILARITY,
           f"design2.md reads {ratio:.0%} the same as design.md -- pick a prompt with a "
           "genuinely different shape and write a real second design, not a copy of your main "
           "one with a few words changed.", see=TASK6)


def test_design2_has_every_required_section_under_the_word_limit():
    """design2.md has all eleven sections, each under 300 words"""
    canon = require_sections(design2_doc(), DESIGN_SECTIONS, "design2.md", TASK6)
    for name, lines in canon.items():
        n = word_count(lines)
        expect(n <= SECTION_WORD_LIMIT,
               f"design2.md's \"## {name}\" section is {n} words, over the "
               f"{SECTION_WORD_LIMIT}-word limit.", see=TASK6)


def test_design2_architecture_has_a_diagram_and_a_fitting_latency_table():
    """design2.md's Architecture has a diagram, and a latency table summing to its own SLO"""
    text = design2_doc()
    canon = require_sections(text, DESIGN_SECTIONS, "design2.md", TASK6)
    expect(has_fence(canon["Architecture"]),
           "design2.md's Architecture section has no diagram (a fenced code block, or ASCII "
           "art -- either way it needs the fence).", see=TASK6)
    slo = slo_ms("\n".join(canon["Requirements"]))
    if slo is None:
        fail("design2.md's Requirements section doesn't state a latency SLO in the form the "
             "check reads: **Latency SLO (p95):** 4 s.", see=TASK6)
    latency_budget_table(text, slo, "design2.md", TASK6)


def test_design2_failure_modes_and_evals():
    """design2.md's Failure modes and Evals sections meet Task 3's own structural checks"""
    canon = require_sections(design2_doc(), DESIGN_SECTIONS, "design2.md", TASK6)
    section = "\n".join(canon["Failure modes"])
    table = find_table(section, r"detection")
    if table is None or not any(re.search(r"mitigation", c, re.IGNORECASE)
                                for c in table["header"]):
        fail("design2.md's Failure modes section has no table with detection and mitigation "
             "columns.", see=TASK6)
    expect(len(table["rows"]) >= MIN_FAILURE_ROWS,
           f"design2.md's failure-mode table has {len(table['rows'])} row(s), and this task "
           f"asks for at least {MIN_FAILURE_ROWS}.", see=TASK6)
    d_idx = column_index(table, r"detection")
    m_idx = column_index(table, r"mitigation")
    for row in table["rows"]:
        detection = row[d_idx].strip() if d_idx < len(row) else ""
        mitigation = row[m_idx].strip() if m_idx < len(row) else ""
        if len(detection) < MIN_CELL_CHARS or len(mitigation) < MIN_CELL_CHARS:
            fail(f"design2.md's failure-mode table has a row with no real detection or "
                 f"mitigation ({row!r}).", see=TASK6)
    evals_text = "\n".join(canon["Evals"])
    expect(any(m.lower() in evals_text.lower() for m in METRIC_WORDS),
           "design2.md's Evals section doesn't name a real metric.", see=TASK6)
    expect(first_number(strip_metric_tokens(evals_text)) is not None,
           "design2.md's Evals section doesn't name a dataset size, as a number.", see=TASK6)
