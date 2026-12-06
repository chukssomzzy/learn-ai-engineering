"""Ignore case and punctuation"""

from _checks import CLEAN_EXPECTED, CLEAN_SEE, CLEAN_TEXT, check, checked_clean, earlier_tasks_done, run

from course.testing import expect, get_function, load_solution

SEE = CLEAN_SEE
TEXT = CLEAN_TEXT
EXPECTED = CLEAN_EXPECTED


def test_clean_words_lower_case():
    """clean_words() makes every word lower case"""
    module = load_solution("solution.py")
    clean_words = get_function(module, "clean_words")
    checked_clean(clean_words)
    check(clean_words, (TEXT,), EXPECTED, SEE)
    check(clean_words, ("THE Cat",), ["the", "cat"], SEE)


def test_clean_words_punctuation():
    """clean_words() strips . , ! ? from the ends of each word"""
    clean_words = get_function(load_solution("solution.py"), "clean_words")
    checked_clean(clean_words)
    check(clean_words, ("Wow!! Really?! Yes, yes.",), ["wow", "really", "yes", "yes"], SEE)
    check(clean_words, ("don't stop.",), ["don't", "stop"], SEE)
    check(clean_words, ("",), [], SEE)


def test_clean_words_skips_empty_words():
    """clean_words() leaves out words that were only punctuation"""
    clean_words = get_function(load_solution("solution.py"), "clean_words")
    checked_clean(clean_words)
    text = "Wait ... what?"
    got = run(clean_words, text)
    expect(
        not (isinstance(got, list) and "" in got),
        f"clean_words({text!r}) returned {got!r}: the '...' became an empty word, ''. A word "
        "made only of punctuation is '' once it's stripped. Store the cleaned word first, then "
        "append it only if it isn't empty: if word != \"\": result.append(word)",
        see=SEE,
    )
    check(clean_words, (text,), ["wait", "what"], SEE)
    check(clean_words, ("hi ! there ?!",), ["hi", "there"], SEE)


def test_count_words_uses_clean_words():
    """count_words() ignores case and punctuation"""
    module = load_solution("solution.py")
    clean_words = get_function(module, "clean_words")
    checked_clean(clean_words)
    earlier_tasks_done(module, [
        ("count_words", "Task 1", ("the cat and the hat",), {"the": 2, "cat": 1, "and": 1, "hat": 1},
         "lesson.md#task-1-count-the-words"),
    ])
    count_words = get_function(module, "count_words")
    text = "The cat saw the CAT."
    got = run(count_words, text)
    expect(
        not (isinstance(got, dict) and ("The" in got or "CAT." in got)),
        f"count_words({text!r}) returned {got!r}: it still counts the raw words. In count_words, "
        "change text.split() to clean_words(text), so it counts the cleaned words.",
        see="lesson.md#task-2-ignore-case-and-punctuation",
    )
    check(count_words, (text,), {"the": 2, "cat": 2, "saw": 1}, SEE)
    # Swap in a stand-in: if count_words() really calls clean_words(), its words get counted.
    module.clean_words = lambda text: ["zz", "zz"]
    got = run(count_words, "anything")
    expect(
        got == {"zz": 2},
        "count_words() gets the right answer, but doesn't call your clean_words() function. "
        "Count the words from clean_words(text) instead of cleaning them again inside "
        "count_words.",
        see="lesson.md#functions",
    )
