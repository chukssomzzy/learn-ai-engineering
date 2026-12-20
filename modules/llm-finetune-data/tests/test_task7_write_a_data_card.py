"""Write a data card"""

import json
import re

from _checks import CARDS, LESSONS, REASONS, TASK7, committed, reference, work_dir

from course.testing import expect, fail

OPTIONAL = True

SECTIONS = {"source": "Source", "size": "Size", "cleaning": "Cleaning",
            "synthetic data": "Synthetic data", "known issues": "Known issues",
            "licence": "Licence", "intended use": "Intended use"}
PROSE = ("source", "synthetic data", "known issues", "licence", "intended use")


def card_sections() -> dict:
    text = committed("DATA_CARD.md")
    if text is None:
        on_disk = (work_dir() / "DATA_CARD.md").is_file()
        fail("work/llm-finetune-data/DATA_CARD.md isn't committed yet. "
             + ("It's on your disk: git add it, commit and push." if on_disk else
                "Write it from the template in Task 7, then git add it, commit and push."),
             see=TASK7)
    sections, name = {}, None
    for line in text.splitlines():
        heading = re.match(r"^##\s+(.+?)\s*$", line)
        if heading:
            name = heading.group(1).strip().lower().replace("license", "licence")
            sections[name] = []
        elif name is not None:
            sections[name].append(line)
    return sections


def table(lines) -> dict:
    """{first cell: [the numbers in the other cells]} for each table row with numbers."""
    rows = {}
    for line in lines:
        cells = [cell.strip().strip("`*") for cell in line.strip().strip("|").split("|")]
        if line.strip().startswith("|") and len(cells) >= 2:
            numbers = [int(c.replace(",", "")) for c in cells[1:] if re.fullmatch(r"[\d,]+", c)]
            if numbers:
                rows[cells[0].lower()] = numbers
    return rows


def file_counts(name) -> dict:
    text = committed(name)
    if text is None:
        fail(f"work/llm-finetune-data/{name} isn't committed: the data card describes the files, "
             "so finish Task 5 first.", see=TASK7)
    tally = {lesson: 0 for lesson in LESSONS}
    for line in text.splitlines():
        if line.strip():
            completion = json.loads(line)["completion"]
            lesson = json.loads(completion)["lesson"]
            tally[lesson] = tally.get(lesson, 0) + 1
    return tally


def test_the_card_has_every_section():
    """DATA_CARD.md is committed, with every section of the template"""
    sections = card_sections()
    missing = [title for key, title in SECTIONS.items() if key not in sections]
    expect(not missing, f"DATA_CARD.md has no \"## {missing[0] if missing else ''}\" section. Keep "
           f"every heading of the template: {', '.join(SECTIONS.values())}.", see=TASK7)
    for key in PROSE:
        words = " ".join(line for line in sections[key] if not line.strip().startswith("|")).split()
        expect(len(words) >= 8,
               f"The \"## {SECTIONS[key]}\" section of DATA_CARD.md has {len(words)} word(s). Write "
               "a few sentences: a reader who never saw your code should understand it.",
               see=CARDS)


def test_the_sizes_match_the_files():
    """the card's size table matches train.jsonl and validation.jsonl, lesson by lesson"""
    sections = card_sections()
    if "size" not in sections:
        fail("DATA_CARD.md has no \"## Size\" section.", see=TASK7)
    rows = table(sections["size"])
    train, validation = file_counts("train.jsonl"), file_counts("validation.jsonl")
    for lesson in LESSONS + ("all",):
        want = ([sum(train.values()), sum(validation.values())] if lesson == "all"
                else [train[lesson], validation[lesson]])
        got = rows.get(lesson)
        expect(got is not None,
               f"The size table in DATA_CARD.md has no row for {lesson}. Keep a row "
               f"`| {lesson} | <train rows> | <validation rows> |` for each lesson, and one for "
               "All.", see=TASK7)
        expect(got[:2] == want,
               f"The size table says {lesson} has {got[:2]} (train, validation), but your "
               f"committed files have {want}. Copy the numbers prepare.py prints after "
               "\"Saved\".", see=CARDS)


def test_the_cleaning_and_synthetic_numbers_are_right():
    """the card's cleaning counts and synthetic share are what the pipeline did"""
    sections = card_sections()
    ref = reference()
    for key in ("cleaning", "synthetic data"):
        if key not in sections:
            fail(f"DATA_CARD.md has no \"## {SECTIONS[key]}\" section.", see=TASK7)
    rows = table(sections["cleaning"])
    for reason in REASONS + ("kept",):
        want = len(ref["kept"]) if reason == "kept" else ref["dropped"].get(reason, 0)
        got = rows.get(reason)
        expect(got is not None and got[0] == want,
               f"The cleaning table in DATA_CARD.md should say `| {reason} | {want} |`, as "
               f"prepare.py prints it, but it says {got}.", see=CARDS)
    text = " ".join(sections["synthetic data"])
    match = re.search(r"(\d+) of the (\d+) train rows", text)
    want = (len(ref["generated"]), len(ref["train"]) + len(ref["generated"]))
    expect(match is not None,
           f"The \"## Synthetic data\" section should say how many train rows a model wrote, in "
           f"the template's words: \"{want[0]} of the {want[1]} train rows\".", see=TASK7)
    expect((int(match.group(1)), int(match.group(2))) == want,
           f"The synthetic data section says \"{match.group(0)}\", but your train.jsonl has "
           f"{want[0]} generated rows out of {want[1]}.", see=CARDS)
