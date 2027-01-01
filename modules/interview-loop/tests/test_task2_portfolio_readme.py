"""Portfolio README"""

import json

from _checks import (
    CAPSTONE_SLUGS, LINK_CONVENTION, PARTS, PORTFOLIO, PORTFOLIO_WORD_LIMIT, TASK2, broken_links,
    committed_text, labelled_parts, number_in_text, numbers_in_json, quotes_a_committed_number,
    require, require_sections, word_count,
)

from course.testing import expect, fail

BASELINE = "work/llm-capstone/baseline.json"

CAPSTONE_NAMES = tuple(CAPSTONE_SLUGS)


def portfolio_sections():
    text = require("portfolio.md", TASK2)
    found = require_sections(text, CAPSTONE_NAMES, "portfolio.md", PORTFOLIO)
    return text, found


def test_every_capstone_section_has_its_five_parts():
    """each capstone section has Problem, What I built, a number, a trade-off and what's next"""
    _, found = portfolio_sections()
    for heading in CAPSTONE_NAMES:
        parts = labelled_parts(found[heading], PARTS, heading)
        for part in PARTS:
            expect(len(parts[part].split()) >= 3,
                   f"\"## {heading}\"'s **{part}:** part is only {parts[part]!r}. Write a real "
                   "sentence -- that's fine even for a capstone you didn't get to, as long as "
                   "you say so and what you did instead.", see=PORTFOLIO)


def test_each_section_keeps_to_its_word_limit():
    """each capstone section is at most 150 words"""
    _, found = portfolio_sections()
    for heading in CAPSTONE_NAMES:
        n = word_count(found[heading])
        expect(n <= PORTFOLIO_WORD_LIMIT,
               f"\"## {heading}\" is {n} words, over the {PORTFOLIO_WORD_LIMIT}-word limit. An "
               "interviewer reads this in two minutes: keep each section tight.", see=PORTFOLIO)


def test_links_resolve():
    """every link in portfolio.md points at a file that's really there"""
    text, _ = portfolio_sections()
    broken = broken_links(text)
    if broken:
        fail(f"portfolio.md links to {broken[0]!r}, which I can't find in your committed repo, "
             f"written the way GitHub itself would read it. Use {LINK_CONVENTION}, or a public "
             "https:// link, and commit the file it points at.", see=PORTFOLIO)


def test_llm_section_quotes_a_real_number():
    """the LLM capstone section quotes a number that's really in your committed work"""
    _, found = portfolio_sections()
    llm_text = "\n".join(found["LLM capstone"])
    if committed_text(BASELINE) is not None:
        data = json.loads(committed_text(BASELINE))
        expect(any(number_in_text(llm_text, n) for n in numbers_in_json(data)),
               f"\"## LLM capstone\" doesn't quote any number from your committed {BASELINE}. "
               "Copy one of its values into this section, as you measured it (for example 0.92 "
               "or 92%; a perfect score needs the percentage form, 100%, not the bare decimal "
               "1.0).", see=PORTFOLIO)
        return
    # The fallback (owner decision 11's "what's not here" exception): no committed baseline.json,
    # so a public URL or another committed file is accepted instead, as long as SOME committed
    # JSON under work/ still backs a number in this section.
    found_number, path = quotes_a_committed_number(llm_text)
    expect(found_number,
           f"There's no committed {BASELINE}, and \"## LLM capstone\" quotes no number from any "
           "other committed JSON file in work/ either. A public URL or another committed file is "
           "fine instead of the capstone's own baseline.json (it can't be verified by this check, "
           "so it's accepted on trust), but at least one number must come from something you "
           "actually committed.", see=PORTFOLIO)
