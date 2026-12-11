"""Stream the entries one at a time"""

import inspect

from _checks import journal, needs, run, sample_texts, show

from course.testing import expect, fail, get_function, load_solution

OPTIONAL = True
STEPS = "lesson.md#task-6-stream-the-entries-one-at-a-time"
GENERATORS = "lesson.md#generators-one-item-at-a-time"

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
    """iter_entries() usually relies on read_journal(): make sure it works first."""
    module = load_solution("solution.py")
    week = journal(tmp_path / "check", "week.md", NO_INTRO)
    needs(module, "read_journal", 1, "lesson.md#task-1-read-the-journal",
          lambda read_journal: read_journal(week) == NO_INTRO)
    return module


def start(iter_entries, path):
    """Call iter_entries(path) and check it gives back a generator."""
    got = run(iter_entries, path)
    what = f"iter_entries({show(path)}) gave back"
    expect(got is not None,
           f"{what} None. A generator function gives its items out with `yield`, and has no "
           "return line: yield each (title, body) pair.", see=STEPS)
    if isinstance(got, (list, tuple, dict, str)):
        fail(f"{what} {type(got).__name__} ({got!r}). A generator hands its items out one at a "
             "time with `yield`, instead of building a list and returning it. Where entries() "
             "does found.append((title, body)), write yield (title, body), and delete found = [] "
             "and return found.", see=GENERATORS)
    expect(inspect.isgenerator(got),
           f"{what} {got!r}, which isn't a generator. A function is a generator when it has "
           "`yield` in it: yield each (title, body) pair.", see=GENERATORS)
    return got


def drain(iter_entries, path, how):
    """Run how(generator), explaining a crash that happens while the pairs come out."""
    def go(path):
        return how(iter_entries(path))
    go.__name__ = "iter_entries"
    return run(go, path)


def all_pairs(iter_entries, path):
    """Every pair iter_entries(path) gives out, as a list."""
    start(iter_entries, path)
    return drain(iter_entries, path, list)


def same_pairs(got, expected, text):
    """Explain the likely mistakes when the pairs differ from the right ones."""
    got = [tuple(item) if isinstance(item, list) else item for item in got]
    if got == expected:
        return
    shape = [item for item in got if not (isinstance(item, (list, tuple)) and len(item) == 2)]
    if shape:
        fail(f"iter_entries() gave out {shape[0]!r}, which isn't a (title, body) pair. Yield the "
             "two together, with brackets: yield (title, body).", see=STEPS)
    if any(text != s and [t for t, _ in got] == [line[3:].strip() for line in s.splitlines()
                          if line.startswith("## ")] for s in sample_texts()):
        fail("iter_entries() gave out the sample journal's entries, not the entries of the file "
             "it's given. Pass the path on: read_journal(path), not read_journal(SAMPLE).",
             see="lesson.md#relative-and-absolute-paths")
    titles = [t for t, _ in got]
    want = [t for t, _ in expected]
    if titles == want[:-1]:
        fail(f"The titles came out as {titles!r}: the LAST entry is missing. The last entry is "
             "still being built when the loop ends, so yield it after the loop too (if title is "
             "not None:).", see=STEPS)
    if titles[1:] == want:
        fail(f"The titles came out as {titles!r}: an empty entry came first. Only yield the entry "
             "you were building when there is one (if title is not None:).", see=STEPS)
    if titles == want:
        fail(f"The titles are right, but the bodies aren't: they came out as "
             f"{[b for _, b in got]!r}, and should be {[b for _, b in expected]!r}. Join the "
             "body's lines and strip them: \"\\n\".join(body).strip()", see=STEPS)
    fail(f"For this journal:\n{text}\niter_entries() should give out the same pairs as entries(): "
         f"{expected!r}, but it gave out {got!r}.", see=STEPS)


def test_iter_entries_is_a_generator(tmp_path):
    """iter_entries() is a generator"""
    iter_entries = get_function(ready(tmp_path), "iter_entries")
    start(iter_entries, journal(tmp_path, "journal.md", JOURNAL))


def test_iter_entries_gives_the_same_pairs_as_entries(tmp_path):
    """iter_entries() gives out the same pairs as entries()"""
    iter_entries = get_function(ready(tmp_path), "iter_entries")
    for name, text, expected in [("journal.md", JOURNAL, ENTRIES), ("week.md", NO_INTRO, NO_INTRO_ENTRIES)]:
        got = all_pairs(iter_entries, journal(tmp_path, name, text))
        same_pairs(got, expected, text)
    got = all_pairs(iter_entries, journal(tmp_path, "empty.md", NO_ENTRIES))
    expect(got == [], f"A journal with no \"## \" lines has no entries, so iter_entries() should "
                      f"give out nothing, but it gave out {got!r}.", see=STEPS)


def pull(gen):
    """Take the first pair with next(), the rest with list(), then ask again."""
    first = next(gen)
    rest = list(gen)
    again = list(gen)
    return first, rest, again


def test_iter_entries_gives_one_pair_at_a_time(tmp_path):
    """iter_entries() gives its pairs one at a time, and is used up after one pass"""
    iter_entries = get_function(ready(tmp_path), "iter_entries")
    path = journal(tmp_path, "journal.md", JOURNAL)
    same_pairs(all_pairs(iter_entries, path), ENTRIES, JOURNAL)  # explains a wrong answer first
    first, rest, again = drain(iter_entries, path, pull)
    expect(tuple(first) == ENTRIES[0],
           f"The first thing next() gave out was {first!r}, but it should be {ENTRIES[0]!r}.",
           see=GENERATORS)
    expect([tuple(item) for item in rest] == ENTRIES[1:],
           f"After next() took the first pair, list() should give the rest, {ENTRIES[1:]!r}, "
           f"but it gave {rest!r}.", see=GENERATORS)
    expect(again == [], "A generator is used up after one pass, so asking for its pairs a second "
                        f"time should give [], but it gave {again!r}.", see=GENERATORS)
    fresh = all_pairs(iter_entries, path)
    expect(len(fresh) == len(ENTRIES),
           "Calling iter_entries(path) again should start again from the first entry and give "
           f"all {len(ENTRIES)} pairs, but it gave {fresh!r}.", see=GENERATORS)
