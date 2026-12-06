"""Split the journal into entries"""

from _checks import WHERE, explain_none, journal, needs, run, sample_texts, show

from course.testing import expect, fail, get_function, load_solution

STEPS = "lesson.md#task-2-split-the-journal-into-entries"
LINES = "lesson.md#reading-line-by-line"

JOURNAL = """# My Git journal

Write your entries below this line, one commit per entry.

## Day 1
Today I learned what the staging area is for.

## Day 2
Branches are cheap.
I made one called add-smoothie and merged it.

## Day 3: conflicts
Two people changed the same line.
My notes have ## in them now and then.
"""
ENTRIES = [
    ("Day 1", "Today I learned what the staging area is for."),
    ("Day 2", "Branches are cheap.\nI made one called add-smoothie and merged it."),
    ("Day 3: conflicts", "Two people changed the same line.\nMy notes have ## in them now and then."),
]

NO_INTRO = "## Monday\nCafé and commits.\n\n\n## Tuesday\n\nMore commits.\n\nAnd a push.\n"
NO_INTRO_ENTRIES = [("Monday", "Café and commits."), ("Tuesday", "More commits.\n\nAnd a push.")]

NO_ENTRIES = "# My Git journal\n\nNothing yet.\n"


def ready(tmp_path):
    """entries() relies on read_journal(): make sure it works first."""
    module = load_solution("solution.py")
    week = journal(tmp_path / "check", "week.md", NO_INTRO)
    needs(module, "read_journal", 1, "lesson.md#task-1-read-the-journal",
          lambda read_journal: read_journal(week) == NO_INTRO)
    return module


def pairs(entries, path):
    """Call entries(path) and check the shape: a list of (title, body) pairs."""
    got = run(entries, path)
    what = f"entries({show(path)}) gave back"
    explain_none(entries, (path,), got)
    if isinstance(got, dict):
        fail(f"{what} a dictionary. Give back a LIST of (title, body) pairs instead: "
             "found.append((title, body)). (A dictionary would lose an entry if two had the same "
             "title.)", see=STEPS)
    expect(isinstance(got, (list, tuple)),
           f"{what} {got!r}. It should give back a list of (title, body) pairs.", see=STEPS)
    for item in got:
        expect(isinstance(item, (list, tuple)) and len(item) == 2,
               f"{what} a list holding {item!r}. Each item should be a pair, (title, body): "
               "found.append((title, body)), with two pairs of brackets.", see=STEPS)
        if isinstance(item[1], list):
            fail(f"{what} a body that's a list of lines: {item[1]!r}. Join the lines into one "
                 "string first: \"\\n\".join(body).strip()", see=STEPS)
    return [tuple(item) for item in got]


def explain(got, expected, text):
    """Explain the likely splitting mistakes, comparing what came back with what should have."""
    titles = [t for t, _ in got]
    want = [t for t, _ in expected]
    if titles == want:
        return
    if any(isinstance(t, str) and t.startswith("#") for t in titles):
        fail(f"The titles came back as {titles!r}: they still have the #s at the start. The title "
             "is the rest of the line after \"## \": line[3:].strip()", see=STEPS)
    if titles and titles[0] in (None, "") and titles[1:] == want:
        fail(f"The titles came back as {titles!r}: there's an empty entry before the first one. "
             "When you meet a \"## \" line, only save the entry you were building if there is one "
             "(if title is not None:).", see=STEPS)
    if titles and titles[1:] == want:
        fail(f"The titles came back as {titles!r}: the text before the first \"## \" line was "
             "counted as an entry. Only lines that START with \"## \" begin an entry, and lines "
             "before the first one are skipped (elif title is not None:).", see=STEPS)
    if titles == want[:-1]:
        fail(f"The titles came back as {titles!r}: the LAST entry is missing. An entry is only "
             "saved when the next \"## \" line comes along, and nothing comes after the last one. "
             "After the loop, save the entry you were still building.", see=STEPS)
    if len(titles) > len(want) and all(t in titles for t in want):
        fail(f"The titles came back as {titles!r}: a line that only has ## somewhere in the "
             "middle, or a single #, started an entry. Only lines that START with \"## \" (two #s "
             "and a space) are headings: line.startswith(\"## \").", see=STEPS)
    fail(f"For this journal:\n{text}\nthe titles should be {want!r}, but they were {titles!r}.",
         see=STEPS)


def checked(entries, path, expected, text):
    got = pairs(entries, path)
    if [t for t, _ in got] != [t for t, _ in expected] and any(
            text != s and [t for t, _ in got] == titles_in(s) for s in sample_texts()):
        fail("entries() gave back the sample journal's entries, not the entries of the file "
             "it's given. Pass the path on: read_journal(path), not read_journal(SAMPLE).",
             see=WHERE)
    explain(got, expected, text)
    return got


def titles_in(text):
    """The titles a correct entries() finds in text (to spot the sample being read by mistake)."""
    return [line[3:].strip() for line in text.splitlines() if line.startswith("## ")]


def test_entries_finds_every_entry(tmp_path):
    """entries() finds every entry's title"""
    entries = get_function(ready(tmp_path), "entries")
    for name, text, expected in [("journal.md", JOURNAL, ENTRIES), ("week.md", NO_INTRO, NO_INTRO_ENTRIES)]:
        checked(entries, journal(tmp_path, name, text), expected, text)
    empty = journal(tmp_path, "empty.md", NO_ENTRIES)
    got = pairs(entries, empty)
    expect(got == [], f"A journal with no \"## \" lines has no entries, so entries() should give "
                      f"back [], but it gave back {got!r}. Text before the first \"## \" line isn't "
                      "part of any entry.", see=STEPS)


def test_entries_keeps_each_body(tmp_path):
    """entries() keeps each entry's body"""
    entries = get_function(ready(tmp_path), "entries")
    for name, text, expected in [("journal.md", JOURNAL, ENTRIES), ("week.md", NO_INTRO, NO_INTRO_ENTRIES)]:
        got = checked(entries, journal(tmp_path, name, text), expected, text)
        for (title, body), (_, want) in zip(got, expected):
            if body == want:
                continue
            if isinstance(body, str) and body.strip() == want:
                fail(f"The body of {title!r} is {body!r}: it still has the blank lines around it. "
                     "Strip the joined body: \"\\n\".join(body).strip()", see=STEPS)
            if isinstance(body, str) and body.replace("\n", " ") == want.replace("\n", " "):
                fail(f"The body of {title!r} is {body!r}, but it should be {want!r}: join the "
                     "body's lines with a newline, \"\\n\".join(body).", see=STEPS)
            if isinstance(body, str) and body.replace("\n", "") == want.replace("\n", ""):
                fail(f"The body of {title!r} is {body!r}, but it should be {want!r}: join the "
                     "body's lines with a newline between them, \"\\n\".join(body), not \"\".join(body).",
                     see=LINES)
            fail(f"The body of {title!r} should be {want!r}, but it was {body!r}. The body is "
                 "every line after the heading, up to the next \"## \" line.", see=STEPS)


def test_entries_uses_read_journal(tmp_path):
    """entries() uses read_journal()"""
    module = ready(tmp_path)
    entries = get_function(module, "entries")
    path = journal(tmp_path, "journal.md", JOURNAL)
    if pairs(entries, path) != ENTRIES:
        fail("entries() isn't giving the right answer yet: see the checks above.", see=STEPS)
    # Swap in a stand-in: if entries() really calls read_journal(), its text shows up.
    module.read_journal = lambda path: "## STAND-IN\nfrom read_journal\n"
    got = pairs(entries, path)
    expect(got == [("STAND-IN", "from read_journal")],
           "entries() finds the right entries, but doesn't call your read_journal() function. "
           "Get the text with read_journal(path) instead of opening the file again.", see=STEPS)
