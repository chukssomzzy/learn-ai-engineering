"""Summarise the journal as JSON"""

import json

from _checks import (ENCODING, JSON, WHERE, closes_files, explain_none, journal, needs, run, says_encoding,
                     show, watch)

from course.testing import expect, fail, get_function, load_solution

STEPS = "lesson.md#task-3-summarise-the-journal-as-json"

# Day 2, 3 and 4 tie for the most words (6): the first of them, Day 2, is the longest.
TIED = """# Notes

These words before the first entry don't count.

## Day 1
One two three.

## Day 2
Four five six seven
eight nine.

## Day 3
Ten eleven twelve thirteen fourteen fifteen.

## Day 4
a b c d e f
"""
TIED_SUMMARY = {"entries": 4, "words": 21, "longest": "Day 2"}

CAFE = "## Monday\nCoffee.\n\n## Café day\nA flat white at the café, then a long walk.\n\n## Friday\nRest.\n"
CAFE_SUMMARY = {"entries": 3, "words": 12, "longest": "Café day"}

EMPTY = "# My Git journal\n\nNothing yet.\n"
EMPTY_SUMMARY = {"entries": 0, "words": 0, "longest": None}

KEYS = ["entries", "words", "longest"]


def bodies(text):
    """The entries a correct entries() finds: used to explain wrong counts."""
    found, title, lines = [], None, []
    for line in text.splitlines():
        if line.startswith("## "):
            if title is not None:
                found.append((title, "\n".join(lines).strip()))
            title, lines = line[3:].strip(), []
        elif title is not None:
            lines.append(line)
    if title is not None:
        found.append((title, "\n".join(lines).strip()))
    return found


def ready(tmp_path):
    """summary() relies on entries(): make sure it works first."""
    module = load_solution("solution.py")
    path = journal(tmp_path / "check", "week.md", CAFE)
    needs(module, "entries", 2, "lesson.md#task-2-split-the-journal-into-entries",
          lambda entries: [tuple(e) for e in entries(path)] == bodies(CAFE))
    return module


def summed(summary, path, text, expected):
    """Call summary(path) and explain the likely mistakes."""
    got = run(summary, path)
    what = f"summary({show(path)}) gave back"
    explain_none(summary, (path,), got)
    expect(isinstance(got, dict), f"{what} {got!r}. It should give back a dictionary with the keys "
                                  f"{KEYS!r}.", see=STEPS)
    expect(sorted(got) == sorted(KEYS),
           f"{what} a dictionary with the keys {list(got)!r}, but the keys should be exactly "
           f"{KEYS!r} (all small letters).", see=STEPS)
    found = bodies(text)
    if got["entries"] != expected["entries"]:
        fail(f"For this journal:\n{text}\n{what} {got!r}, but \"entries\" should be "
             f"{expected['entries']}: the number of entries, len(entries(path)).", see=STEPS)
    if got["words"] != expected["words"]:
        if got["words"] == sum(len(body) for _, body in found):
            fail(f"{what} {got!r}: \"words\" is {got['words']}, which is the number of "
                 "CHARACTERS. len(body) counts characters; count words with len(body.split()).",
                 see=STEPS)
        if got["words"] == len(text.split()):
            fail(f"{what} {got!r}: \"words\" counts every word in the file, headings and the text "
                 "before the first entry too. Only count the words in each entry's body: "
                 "len(body.split()), added up over the entries.", see=STEPS)
        if found and got["words"] == len(found[-1][1].split()):
            fail(f"{what} {got!r}: \"words\" is only the last entry's word count. Add each "
                 "entry's count to a running total: words = words + count.", see=STEPS)
        fail(f"For this journal:\n{text}\n{what} {got!r}, but \"words\" should be "
             f"{expected['words']}: len(body.split()) for each entry, added up.", see=STEPS)
    return got


def explain_longest(got, text, expected):
    if got["longest"] == expected["longest"]:
        return
    found = bodies(text)
    longest = got["longest"]
    if expected["longest"] is None:
        fail(f"For a journal with no entries, \"longest\" should be None, but it was {longest!r}. "
             "Start with longest = None and only change it inside the loop.", see=STEPS)
    if isinstance(longest, int):
        fail(f"\"longest\" is {longest!r}, a number. It should be the TITLE of the entry with the "
             "most words: keep the title (longest = title) as well as its count.", see=STEPS)
    if longest in [body for _, body in found]:
        fail(f"\"longest\" is {longest!r}, an entry's body. It should be the entry's TITLE.",
             see=STEPS)
    counts = [len(body.split()) for _, body in found]
    tied = [title for title, body in found if len(body.split()) == max(counts)]
    if longest in tied:
        fail(f"For this journal:\n{text}\n\"longest\" is {longest!r}, but {', '.join(tied)} all "
             f"have {max(counts)} words, and when entries tie the FIRST one wins: "
             f"{expected['longest']!r}. Only change longest when an entry has MORE words than the "
             "best so far (count > most), not the same number (>=).", see=STEPS)
    fail(f"For this journal:\n{text}\n\"longest\" should be {expected['longest']!r}, the title of "
         f"the entry with the most words, but it was {longest!r}.", see=STEPS)


def test_summary_counts_entries_and_words(tmp_path):
    """summary() counts the entries and the words"""
    summary = get_function(ready(tmp_path), "summary")
    for name, text, expected in [("tied.md", TIED, TIED_SUMMARY), ("cafe.md", CAFE, CAFE_SUMMARY),
                                 ("empty.md", EMPTY, EMPTY_SUMMARY)]:
        summed(summary, journal(tmp_path, name, text), text, expected)


def test_summary_names_the_longest_entry(tmp_path):
    """summary() names the longest entry"""
    summary = get_function(ready(tmp_path), "summary")
    for name, text, expected in [("cafe.md", CAFE, CAFE_SUMMARY), ("tied.md", TIED, TIED_SUMMARY),
                                 ("empty.md", EMPTY, EMPTY_SUMMARY)]:
        got = summed(summary, journal(tmp_path, name, text), text, expected)
        explain_longest(got, text, expected)


def test_summary_uses_entries(tmp_path):
    """summary() uses entries()"""
    module = ready(tmp_path)
    summary = get_function(module, "summary")
    path = journal(tmp_path, "tied.md", TIED)
    if run(summary, path) != TIED_SUMMARY:
        fail("summary() isn't giving the right answer yet: see the checks above.", see=STEPS)
    module.entries = lambda path: [("STAND-IN", "from entries")]
    got = run(summary, path)
    expect(got == {"entries": 1, "words": 2, "longest": "STAND-IN"},
           "summary() gives the right answer, but doesn't call your entries() function. Use "
           "entries(path) instead of splitting the journal again.", see=STEPS)


# ---- write_summary -----------------------------------------------------------------

def summary_ready(tmp_path):
    """write_summary() relies on summary(): make sure it works first."""
    module = ready(tmp_path)
    path = journal(tmp_path / "check", "tied.md", TIED)
    needs(module, "summary", 3, STEPS, lambda summary: summary(path) == TIED_SUMMARY)
    return module


def written(write_summary, tmp_path, name="cafe.md", text=CAFE):
    """Run write_summary() and give back what it wrote to the file, as text."""
    path = journal(tmp_path, name, text)
    out = tmp_path / "out" / "summary.json"
    out.parent.mkdir(exist_ok=True)
    got = run(write_summary, path, out)
    if path.read_text(encoding="utf-8", errors="replace") != text:
        fail("write_summary() wrote over the journal it was given (path), so the journal is gone. "
             "path is the journal to READ; open out_path, the second thing in the brackets, with "
             "\"w\". If you tried it on SAMPLE, get the sample journal back: see JSON in the lesson.",
             see=JSON)
    if not out.is_file():
        if isinstance(got, (str, dict)):
            fail(f"write_summary() gave back {got!r}, but didn't write anything to out_path. "
                 "It should WRITE the JSON to the file: open out_path with \"w\" and "
                 "json.dump(summary(path), f, indent=2).", see=JSON)
        fail("write_summary() didn't create the file it was given (out_path). Write to out_path, "
             "the second thing in the brackets of the def line, not to a name you typed in.",
             see=WHERE)
    try:
        content = out.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        fail("The JSON file isn't saved as UTF-8. Open it with encoding=\"utf-8\".", see=ENCODING)
    if not content.strip():
        # Only a file left open explains an empty file; otherwise the message below says what to do.
        closes_files(watch("write_summary", path, tmp_path / "watched.json") | {"error": None},
                     ["write_summary"])
        fail("write_summary() created out_path, but it's empty. Write the summary into it with "
             "json.dump(summary(path), f, indent=2), inside the with block.", see=JSON)
    return content


def parsed(content):
    try:
        return json.loads(content)
    except ValueError:
        pass
    if "'" in content or "None" in content or "True" in content:
        fail(f"The file holds:\n{content}\nwhich isn't JSON: it's what str() or print() shows for a "
             "Python dictionary (JSON uses \" quotes and null, never ' quotes or None). Let the json "
             "module write it: json.dump(summary(path), f, indent=2).", see=JSON)
    fail(f"The file holds:\n{content}\nwhich isn't JSON. Write it with json.dump(summary(path), f, "
         "indent=2), and nothing else.", see=JSON)


def test_write_summary_writes_json(tmp_path):
    """write_summary() writes the summary to a JSON file"""
    write_summary = get_function(summary_ready(tmp_path), "write_summary")
    for name, text, expected in [("cafe.md", CAFE, CAFE_SUMMARY), ("empty.md", EMPTY, EMPTY_SUMMARY)]:
        data = parsed(written(write_summary, tmp_path, name, text))
        expect(data == expected,
               f"The JSON file should hold {json.dumps(expected)}, but it holds "
               f"{json.dumps(data)}. Write summary(path), nothing else.", see=JSON)


def test_write_summary_indents_by_2(tmp_path):
    """write_summary() indents the JSON by 2 spaces"""
    write_summary = get_function(summary_ready(tmp_path), "write_summary")
    content = written(write_summary, tmp_path)
    data = parsed(content)
    if content == json.dumps(data, indent=2, ensure_ascii=False) or content.rstrip("\n") == json.dumps(
            data, indent=2) or content.rstrip("\n") == json.dumps(data, indent=2, ensure_ascii=False):
        return
    if "\n" not in content.strip():
        fail(f"The JSON is all on one line:\n{content}\nAdd indent=2 to put each key on its own "
             "line, indented by 2 spaces: json.dump(summary(path), f, indent=2).", see=JSON)
    if '\n    "entries"' in content:
        fail(f"The JSON is indented by 4 spaces (or more):\n{content}\nUse indent=2.", see=JSON)
    fail(f"The JSON should be written with indent=2, like this:\n{json.dumps(data, indent=2)}\n"
         f"but the file holds:\n{content}", see=JSON)


def test_write_summary_uses_summary(tmp_path):
    """write_summary() uses summary()"""
    module = summary_ready(tmp_path)
    write_summary = get_function(module, "write_summary")
    if parsed(written(write_summary, tmp_path)) != CAFE_SUMMARY:
        fail("write_summary() isn't writing the right summary yet: see the checks above.", see=JSON)
    module.summary = lambda path: {"entries": 99, "words": 0, "longest": "STAND-IN"}
    expect(parsed(written(write_summary, tmp_path)) == {"entries": 99, "words": 0, "longest": "STAND-IN"},
           "write_summary() writes the right JSON, but doesn't call your summary() function. "
           "Write summary(path) instead of working the numbers out again.", see=JSON)


def test_write_summary_writes_utf8_and_closes_the_file(tmp_path):
    """write_summary() writes UTF-8 and closes the file"""
    write_summary = get_function(summary_ready(tmp_path), "write_summary")
    written(write_summary, tmp_path)
    path = journal(tmp_path, "cafe.md", CAFE)
    found = watch("write_summary", path, tmp_path / "watched.json")
    says_encoding(found, ["write_summary"], "open(out_path, \"w\", encoding=\"utf-8\").")
    closes_files(found, ["write_summary"])
