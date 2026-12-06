"""Count the words"""

from _checks import check, checked_clean, explain_none, expect_type, fn, run

from course.testing import FriendlyFailure, expect, fail

SEE = "lesson.md#counting-with-a-dictionary"
CRASHES = [
    (KeyError, "",
     "The first time a word comes along it isn't in counts yet, so counts[word] has nothing to "
     "read (that's what counts[word] += 1 and counts[word] + 1 both try first). Use "
     "counts[word] = counts.get(word, 0) + 1: .get() gives 0 for a word you haven't seen yet.",
     "lesson.md#keyerror-and-get"),
    (UnboundLocalError, "counts",
     "The loop never ran (the text has no words), so counts was never made. Is counts = {} "
     "indented inside the loop? Move it above the for, lined up with it, so it runs once.",
     SEE),
]
TEXT = "the cat and the hat"
BROKEN = ("count_words() uses clean_words() from Task 2, which isn't working yet, so fix that "
          "first and this task will pass again.")
EXPECTED = {"the": 2, "cat": 1, "and": 1, "hat": 1}


def clean_words_working(count_words):
    """Once count_words() uses clean_words() (Task 2), a broken clean_words() breaks this task too."""
    clean_words = count_words.__globals__.get("clean_words")
    if clean_words is None or "clean_words" not in count_words.__code__.co_names:
        return
    try:
        clean_words(TEXT)
    except NotImplementedError:
        return  # run() below explains that clean_words() isn't written yet
    except Exception:  # noqa: BLE001 - checked_clean() explains the crash
        pass
    try:
        checked_clean(clean_words)  # Task 2's own explanation of what's wrong
        got = run(clean_words, TEXT)
    except FriendlyFailure as problem:
        fail(f"{BROKEN} {problem.friendly}", see=problem.see)
    expect(
        got == TEXT.split(),
        f"{BROKEN} clean_words({TEXT!r}) should return {TEXT.split()!r}, but it returned {got!r}.",
        see="lesson.md#task-2-ignore-case-and-punctuation",
    )


def checked_count(count_words):
    """Catch the usual counting mistakes first, so every check below reports the same problem."""
    clean_words_working(count_words)
    got = run(count_words, TEXT, crashes=CRASHES)
    explain_none(count_words, (TEXT,), got, EXPECTED)
    expect_type(count_words, (TEXT,), got, dict, "{'the': 2, 'cat': 1, ...}", SEE)
    expect(
        got != {},
        f"count_words({TEXT!r}) returned {{}}: nothing was stored. counts.get(word, 0) + 1 only "
        "works out the new count; store it with counts[word] = counts.get(word, 0) + 1.",
        see=SEE,
    )
    expect(
        got != {"the": 1},
        f"count_words({TEXT!r}) returned {got!r}: only the first word was counted, so the "
        "function stopped after one pass of the loop. Is your return indented inside the loop? "
        "It belongs after the loop, lined up with for.",
        see=SEE,
    )
    expect(
        got != {"hat": 1},
        f"count_words({TEXT!r}) returned {got!r}: only the LAST word was counted. Is counts = {{}} "
        "indented inside the loop? Then the dictionary is emptied for every word. Move it above "
        "the for, lined up with it, so it runs once.",
        see=SEE,
    )
    expect(
        got != {"the": 1, "cat": 1, "and": 1, "hat": 1},
        f"count_words({TEXT!r}) returned {got!r}: every word has a count of 1, but 'the' appears "
        "twice. counts[word] = 1 sets the count back to 1 each time. Add one to the count so far "
        "instead: counts[word] = counts.get(word, 0) + 1.",
        see=SEE,
    )


def test_count_words_returns_counts():
    """count_words() returns a dictionary of word counts"""
    count_words = fn("count_words")
    checked_count(count_words)
    check(count_words, (TEXT,), EXPECTED, SEE, CRASHES)


def test_count_words_repeats():
    """count_words() counts every repeat of a word"""
    count_words = fn("count_words")
    checked_count(count_words)
    check(count_words, ("a b a b a",), {"a": 3, "b": 2}, SEE, CRASHES)
    check(count_words, ("hello",), {"hello": 1}, SEE, CRASHES)
    check(count_words, ("to be or not to be",), {"to": 2, "be": 2, "or": 1, "not": 1}, SEE, CRASHES)


def test_count_words_empty_text():
    """count_words('') is {}"""
    count_words = fn("count_words")
    checked_count(count_words)
    check(count_words, ("",), {}, SEE, CRASHES)
