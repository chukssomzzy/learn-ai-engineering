"""Save the entries as CSV"""

import csv

from _checks import (CSV, ENCODING, WHERE, closes_files, journal, needs, run, says_encoding, watch,
                     watch_failed)

from course.testing import expect, fail, get_function, load_solution

STEPS = "lesson.md#task-4-save-the-entries-as-csv"

SIMPLE = "# Journal\n\n## Monday\nCoffee.\n\n## Café day\nA flat white at the café, then a long walk.\n"
SIMPLE_ROWS = [["title", "words"], ["Monday", "1"], ["Café day", "10"]]

TRICKY = """# Journal

## Day 2, evening
Merged "add-smoothie" into main.

## The "big" merge
Lots of conflicts, all fixed.
"""
TRICKY_ROWS = [["title", "words"], ["Day 2, evening", "4"], ['The "big" merge', "5"]]


def ready(tmp_path):
    """write_csv() relies on entries(): make sure it works first."""
    module = load_solution("solution.py")
    path = journal(tmp_path / "check", "simple.md", SIMPLE)
    expected = [("Monday", "Coffee."), ("Café day", "A flat white at the café, then a long walk.")]
    needs(module, "entries", 2, "lesson.md#task-2-split-the-journal-into-entries",
          lambda entries: [tuple(e) for e in entries(path)] == expected)
    return module


def rows_of(out):
    try:
        with open(out, newline="", encoding="utf-8") as f:
            return list(csv.reader(f))
    except UnicodeDecodeError:
        fail("The CSV file isn't saved as UTF-8, so the é in \"Café day\" can't be read back. "
             "Open it with encoding=\"utf-8\".", see=ENCODING)


def written(write_csv, tmp_path, name="simple.md", text=SIMPLE, out_name="entries.csv"):
    """Run write_csv() and give back the rows of the file it wrote."""
    path = journal(tmp_path, name, text)
    out = tmp_path / "out" / out_name
    out.parent.mkdir(exist_ok=True)
    got = run(write_csv, path, out)
    if path.read_text(encoding="utf-8", errors="replace") != text:
        fail("write_csv() wrote over the journal it was given (path), so the journal is gone. path "
             "is the journal to READ; open out_path, the second thing in the brackets, with \"w\". "
             "If you tried it on SAMPLE, get the sample journal back: see CSV in the lesson.", see=CSV)
    if not out.is_file():
        if got is not None:
            fail(f"write_csv() gave back {got!r}, but didn't write anything to out_path. It should "
                 "WRITE the rows to the file, with csv.writer.", see=CSV)
        fail("write_csv() didn't create the file it was given (out_path). Write to out_path, the "
             "second thing in the brackets of the def line, not to a name you typed in.", see=WHERE)
    rows = rows_of(out)
    if not rows:
        # Only a file left open explains an empty file; otherwise the message below says what to do.
        closes_files(watch("write_csv", path, tmp_path / "watched.csv") | {"error": None}, ["write_csv"])
        fail("write_csv() created out_path, but it's empty. Write the rows with "
             "writer.writerow([...]), inside the with block.", see=CSV)
    if [] in rows:
        fail(f"The CSV file has blank rows in it: {rows!r}. That's what happens when the file isn't "
             "opened with newline=\"\": the csv module writes its own line endings, and Python adds "
             "more. Open it with open(out_path, \"w\", newline=\"\", encoding=\"utf-8\").", see=CSV)
    return rows


def explain_rows(rows, expected, text):
    if rows == expected:
        return
    shown_rows = "\n".join(f"    {row!r}" for row in rows)
    want = "\n".join(f"    {row!r}" for row in expected)
    intro = f"The CSV file's rows are:\n{shown_rows}\nbut for this journal:\n{text}\nthey should be:\n{want}\n"
    if rows[0] == list("title"):
        fail(intro + "The header row was written one letter per column: writer.writerows() (with an "
             "s) writes MANY rows, and treats each letter of \"title\" as a row. Write one row with "
             "writer.writerow([\"title\", \"words\"]).", see=CSV)
    if rows[0] != ["title", "words"]:
        if rows == expected[1:]:
            fail(intro + "The header row is missing. Write it first, before the loop: "
                 "writer.writerow([\"title\", \"words\"]).", see=CSV)
        fail(intro + "The first row should be the header, exactly [\"title\", \"words\"].", see=CSV)
    for row, want_row in zip(rows[1:], expected[1:]):
        if row == want_row:
            continue
        if len(row) > 2 and ",".join(row) == ",".join(want_row):
            fail(intro + f"The title {want_row[0]!r} has a comma in it, so it was split across two "
                 "columns. Write the rows with csv.writer: it puts quotes around a value with a "
                 "comma in it, so it stays in one column. Don't join the values with \",\" yourself.",
                 see=CSV)
        if row[0] != want_row[0] and '"' in want_row[0]:
            fail(intro + f"The title {want_row[0]!r} has quotes in it, and they didn't survive. Write "
                 "the rows with csv.writer, which knows how to store quotes. Don't build the lines "
                 "yourself.", see=CSV)
        if len(row) == 2 and row[0] == want_row[0] and not row[1].isdigit():
            fail(intro + f"The second column should be the NUMBER of words in the body, "
                 "len(body.split()), not the body itself.", see=STEPS)
        if len(row) == 2 and row[0] == want_row[0]:
            fail(intro + f"The word count for {row[0]!r} should be {want_row[1]}: len(body.split()).",
                 see=STEPS)
    fail(intro + "Write one row per entry, in order: writer.writerow([title, len(body.split())]).",
         see=CSV)


def test_write_csv_writes_a_row_per_entry(tmp_path):
    """write_csv() writes a header row and one row per entry"""
    write_csv = get_function(ready(tmp_path), "write_csv")
    rows = written(write_csv, tmp_path)
    explain_rows(rows, SIMPLE_ROWS, SIMPLE)
    rows = written(write_csv, tmp_path, "empty.md", "# Nothing yet\n", "empty.csv")
    expect(rows == [["title", "words"]],
           f"For a journal with no entries the CSV should hold just the header row, "
           f"[\"title\", \"words\"], but its rows are {rows!r}.", see=CSV)


def test_write_csv_keeps_commas_and_quotes(tmp_path):
    """write_csv() keeps titles with commas and quotes in one column"""
    write_csv = get_function(ready(tmp_path), "write_csv")
    explain_rows(written(write_csv, tmp_path), SIMPLE_ROWS, SIMPLE)
    explain_rows(written(write_csv, tmp_path, "tricky.md", TRICKY, "tricky.csv"), TRICKY_ROWS, TRICKY)


def test_write_csv_replaces_the_file(tmp_path):
    """write_csv() replaces the file each time, not adds to it"""
    write_csv = get_function(ready(tmp_path), "write_csv")
    explain_rows(written(write_csv, tmp_path), SIMPLE_ROWS, SIMPLE)
    rows = written(write_csv, tmp_path)  # the same file again
    if rows != SIMPLE_ROWS and rows[:len(SIMPLE_ROWS)] == SIMPLE_ROWS:
        fail("Running write_csv() twice with the same out_path left the rows in the file twice. "
             "Open the file with \"w\", which starts it again from empty, not \"a\", which adds to "
             "the end of what's already there.", see=CSV)
    explain_rows(rows, SIMPLE_ROWS, SIMPLE)


def test_write_csv_has_no_blank_lines_on_windows(tmp_path):
    """write_csv() opens the file with newline="" (no blank lines on Windows)"""
    write_csv = get_function(ready(tmp_path), "write_csv")
    explain_rows(written(write_csv, tmp_path), SIMPLE_ROWS, SIMPLE)
    path = journal(tmp_path, "simple.md", SIMPLE)
    out = tmp_path / "windows.csv"
    found = watch("write_csv", path, out, windows=True)
    if out.is_file() and b"\r\r\n" in out.read_bytes():
        fail("Opened without newline=\"\", this CSV gets a blank line after every row on Windows. "
             "(You can't see it on a Mac or Linux, but the checks act like Windows here.) The csv "
             "module writes its own line endings, so open the file with newline=\"\" to stop Python "
             "adding more: open(out_path, \"w\", newline=\"\", encoding=\"utf-8\").", see=CSV)
    watch_failed(found)


def test_write_csv_uses_entries(tmp_path):
    """write_csv() uses entries()"""
    module = ready(tmp_path)
    write_csv = get_function(module, "write_csv")
    if written(write_csv, tmp_path) != SIMPLE_ROWS:
        fail("write_csv() isn't writing the right rows yet: see the checks above.", see=CSV)
    module.entries = lambda path: [("STAND-IN", "from entries")]
    expect(written(write_csv, tmp_path, out_name="stand-in.csv") == [["title", "words"], ["STAND-IN", "2"]],
           "write_csv() writes the right rows, but doesn't call your entries() function. Loop over "
           "entries(path) instead of splitting the journal again.", see=STEPS)


def test_write_csv_writes_utf8_and_closes_the_file(tmp_path):
    """write_csv() writes UTF-8 and closes the file"""
    write_csv = get_function(ready(tmp_path), "write_csv")
    written(write_csv, tmp_path)
    path = journal(tmp_path, "simple.md", SIMPLE)
    found = watch("write_csv", path, tmp_path / "watched.csv")
    says_encoding(found, ["write_csv"], "open(out_path, \"w\", newline=\"\", encoding=\"utf-8\").")
    closes_files(found, ["write_csv"])
