"""Read the journal"""

from _checks import (ENCODING, PATHS, WHERE, WITH, closes_files, explain_none, fn, journal, run,
                     sample_texts, says_encoding, show, watch)

from course.testing import expect, fail

STEPS = "lesson.md#task-1-read-the-journal"

WEEK1 = "# Week one\n\n## Day 1\nCoffee at the café, then my first commit.\n"
WEEK2 = "## Monday\nA naïve question: what is HEAD?\n\n## Tuesday\nThe commit you're on.\n"


def checked_text(read_journal, path, expected, other):
    """Explain the likely mistakes for one file. `other` is what another file gave back."""
    got = run(read_journal, path)
    what = f"read_journal({show(path)}) gave back"
    explain_none(read_journal, (path,), got)
    if isinstance(got, list):
        fail(f"{what} a list of lines. Give back the whole text as one string: "
             "path.read_text(encoding=\"utf-8\"), or f.read() inside a with block.", see=PATHS)
    expect(isinstance(got, str), f"{what} {got!r}. It should give back the file's text, a string.",
           see=STEPS)
    if got == expected:
        return
    if got == other or got in sample_texts():
        fail(f"{what} the same text for two different files, so it isn't reading the file it's "
             "given. Use the path in the brackets of the def line, not SAMPLE or a path you typed "
             "in: return path.read_text(encoding=\"utf-8\")", see=WHERE)
    for wrong in ("latin-1", "cp1252"):
        if got == expected.encode("utf-8").decode(wrong, errors="replace"):
            fail(f"{what} {got!r}: the accented letters came out garbled, because the file was "
                 f"read as {wrong} instead of UTF-8. Read it with encoding=\"utf-8\".", see=ENCODING)
    if got == expected.strip() or got.strip() == expected.strip():
        fail(f"{what} {got!r}, but the file holds {expected!r}. Give back the text exactly as it "
             "is in the file: don't strip() it or add to it.", see=STEPS)
    if got and expected.startswith(got) and got.count("\n") <= 1:
        fail(f"{what} {got!r}, only the first line. readline() reads one line; read the whole "
             "file with path.read_text(encoding=\"utf-8\") (or f.read()).", see=WITH)
    fail(f"{what} {got!r}, but the file holds {expected!r}.", see=STEPS)


def test_read_journal_gives_back_the_text(tmp_path):
    """read_journal() gives back the text of the file it's given"""
    read_journal = fn("read_journal")
    week1 = journal(tmp_path, "week1.md", WEEK1)
    week2 = journal(tmp_path, "week2.md", WEEK2)
    first = run(read_journal, week1)
    checked_text(read_journal, week2, WEEK2, first)
    checked_text(read_journal, week1, WEEK1, WEEK2)


def test_read_journal_reads_utf8(tmp_path):
    """read_journal() says the file is UTF-8"""
    read_journal = fn("read_journal")
    week1 = journal(tmp_path, "week1.md", WEEK1)
    checked_text(read_journal, week1, WEEK1, None)
    says_encoding(watch("read_journal", week1), ["read_journal"],
                  "path.read_text(encoding=\"utf-8\"), or open(path, encoding=\"utf-8\").")


def test_read_journal_closes_the_file(tmp_path):
    """read_journal() closes the file it opens"""
    read_journal = fn("read_journal")
    week1 = journal(tmp_path, "week1.md", WEEK1)
    checked_text(read_journal, week1, WEEK1, None)
    closes_files(watch("read_journal", week1), ["read_journal"])
