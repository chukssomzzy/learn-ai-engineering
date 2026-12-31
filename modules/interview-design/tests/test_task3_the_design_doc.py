"""The design doc"""

import re

from _checks import (
    DESIGN_SECTIONS, METRIC_WORDS, MIN_FAILURE_ROWS, SECTION_WORD_LIMIT, TASK3, column_index,
    find_table, first_number, has_fence, latency_budget_table, rendered_estimates_table, require,
    require_sections, slo_ms, strip_metric_tokens, tables_equal, tables_in, word_count,
)

from course.testing import expect, fail

MIN_CELL_CHARS = 3


def design_doc():
    return require("design.md", TASK3)


def test_design_has_every_required_section():
    """design.md has all eleven sections, in the rubric's own names"""
    require_sections(design_doc(), DESIGN_SECTIONS, "design.md", TASK3)


def test_every_section_is_under_the_word_limit():
    """every section is under 300 words (a diagram's own lines don't count)"""
    canon = require_sections(design_doc(), DESIGN_SECTIONS, "design.md", TASK3)
    for name, lines in canon.items():
        n = word_count(lines)
        expect(n <= SECTION_WORD_LIMIT,
               f"design.md's \"## {name}\" section is {n} words, over the {SECTION_WORD_LIMIT}-"
               "word limit. Cut it down to the decisions and numbers that matter.", see=TASK3)


def test_requirements_states_a_latency_slo():
    """Requirements states **Latency SLO (p95):** <N> s (or ms), the form the checks read"""
    canon = require_sections(design_doc(), DESIGN_SECTIONS, "design.md", TASK3)
    text = "\n".join(canon["Requirements"])
    if slo_ms(text) is None:
        fail("design.md's Requirements section doesn't state a latency SLO in the form the "
             "check reads: **Latency SLO (p95):** 4 s. Add that line, with your own number.",
             see=TASK3)


def test_estimates_section_matches_the_renderer():
    """Estimates holds the same table render_estimates.py prints from your estimates.py"""
    canon = require_sections(design_doc(), DESIGN_SECTIONS, "design.md", TASK3)
    section = "\n".join(canon["Estimates"])
    expected = rendered_estimates_table()
    got = tables_in(section)
    if not got or not tables_equal(expected, got[0]):
        fail("design.md's Estimates section doesn't hold the same table `uv run python "
             "work/interview-design/render_estimates.py` prints from your estimates.py (label "
             "and value, cell by cell -- whitespace aside). A plain Markdown table or one "
             "inside a fenced code block both count; just paste the renderer's own output, "
             "don't retype the numbers by hand.", see=TASK3)


def test_architecture_has_a_diagram():
    """Architecture includes a diagram: ASCII art or a fenced code block"""
    canon = require_sections(design_doc(), DESIGN_SECTIONS, "design.md", TASK3)
    lines = canon["Architecture"]
    expect(has_fence(lines),
           "design.md's Architecture section has no diagram. Add one, in a fenced code block "
           "(```mermaid ... ``` or plain ASCII art, either way it needs the fence), showing the "
           "request's path.", see=TASK3)


def test_architecture_has_a_latency_budget_table_that_fits_the_slo():
    """Architecture's latency-budget table has a p95 column summing to <= the stated SLO"""
    text = design_doc()
    canon = require_sections(text, DESIGN_SECTIONS, "design.md", TASK3)
    slo = slo_ms("\n".join(canon["Requirements"]))
    latency_budget_table(text, slo, "design.md", TASK3)


def test_failure_modes_table_has_five_rows_with_detection_and_mitigation():
    """Failure modes holds a table of >= 5 rows, with real detection and mitigation cells"""
    canon = require_sections(design_doc(), DESIGN_SECTIONS, "design.md", TASK3)
    section = "\n".join(canon["Failure modes"])
    table = find_table(section, r"detection")
    if table is None or not any(re.search(r"mitigation", c, re.IGNORECASE)
                                for c in table["header"]):
        fail("design.md's Failure modes section has no table with detection and mitigation "
             "columns. Add one: failure | detection | mitigation.", see=TASK3)
    expect(len(table["rows"]) >= MIN_FAILURE_ROWS,
           f"design.md's failure-mode table has {len(table['rows'])} row(s), and this task asks "
           f"for at least {MIN_FAILURE_ROWS}.", see=TASK3)
    d_idx = column_index(table, r"detection")
    m_idx = column_index(table, r"mitigation")
    for row in table["rows"]:
        detection = row[d_idx].strip() if d_idx < len(row) else ""
        mitigation = row[m_idx].strip() if m_idx < len(row) else ""
        if len(detection) < MIN_CELL_CHARS or len(mitigation) < MIN_CELL_CHARS:
            fail(f"design.md's failure-mode table has a row with no real detection or "
                 f"mitigation ({row!r}). Give each one a few words, not a blank cell.", see=TASK3)


def test_evals_names_a_metric_and_a_dataset_size():
    """Evals names a real metric and a dataset size, as a number"""
    canon = require_sections(design_doc(), DESIGN_SECTIONS, "design.md", TASK3)
    text = "\n".join(canon["Evals"])
    has_metric = any(m.lower() in text.lower() for m in METRIC_WORDS)
    expect(has_metric,
           "design.md's Evals section doesn't name a real metric. Use one like recall@5, "
           "precision, faithfulness or pass^k.", see=TASK3)
    expect(first_number(strip_metric_tokens(text)) is not None,
           "design.md's Evals section doesn't name a dataset size. State how many questions or "
           "cases are in your eval set, as a number (not just a metric's own subscript, like "
           "the 5 in recall@5).", see=TASK3)
