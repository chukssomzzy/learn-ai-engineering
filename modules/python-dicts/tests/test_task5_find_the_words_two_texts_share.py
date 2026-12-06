"""Find the words two texts share"""

from _checks import check, earlier_tasks_done, explain_none, fn, run, shown

from course.testing import expect, get_function, load_solution

OPTIONAL = True
SEE = "lesson.md#sets"
ARGS = ("The cat sat on the mat.", "A cat? On a hat!")
EXPECTED = ["cat", "on"]
WRONG_OPERATOR = {
    ("a", "cat", "hat", "mat", "on", "sat", "the"):
        "that's every word in EITHER text, which is what | gives. Use &, which keeps only the "
        "words in both sets.",
    ("mat", "sat", "the"):
        "those are the words only in the FIRST text, which is what - gives. Use &, which keeps "
        "only the words in both sets.",
    ("a", "hat"):
        "those are the words only in the SECOND text. Use &, which keeps only the words in both "
        "sets.",
}


def shared_fn():
    module = load_solution("solution.py")
    earlier_tasks_done(module, [
        ("clean_words", "Task 2", ("Hello, hello world!",), ["hello", "hello", "world"],
         "lesson.md#task-2-ignore-case-and-punctuation"),
    ])
    return get_function(module, "shared_words")


def checked_shared(shared):
    """Catch the usual set mistakes first, so every check below reports the same problem."""
    got = run(shared, *ARGS)
    explain_none(shared, ARGS, got, EXPECTED)
    if isinstance(got, (set, list)) and all(isinstance(w, str) for w in got):
        why = WRONG_OPERATOR.get(tuple(sorted(got)))
        expect(not why, f"shared_words({shown(ARGS)}) returned {got!r}: {why}", see=SEE)
        expect(
            len(got) > 0,
            f"shared_words({shown(ARGS)}) returned {got!r}: nothing in common was found, but both "
            "texts have 'cat' and 'on'. Clean both texts with clean_words() before making the "
            "sets, so 'On' matches 'on' and 'cat?' matches 'cat'.",
            see="lesson.md#task-5-find-the-words-two-texts-share",
        )
    expect(
        not isinstance(got, set),
        f"shared_words({shown(ARGS)}) returned a set: {got!r}. Return a sorted list instead: "
        "sorted(...) turns a set into a list in alphabetical order.",
        see=SEE,
    )


def test_shared_words_in_both():
    """shared_words() finds the words that are in both texts"""
    shared = shared_fn()
    checked_shared(shared)
    check(shared, ARGS, EXPECTED, SEE)
    check(shared, ("one two", "three four"), [], SEE)


def test_shared_words_sorted_once():
    """shared_words() returns each shared word once, sorted"""
    shared = shared_fn()
    checked_shared(shared)
    args = ("zebra the apple the mango", "mango apple the zebra zebra")
    got = run(shared, *args)
    if isinstance(got, list) and sorted(set(got)) == ["apple", "mango", "the", "zebra"]:
        expect(
            len(got) == len(set(got)),
            f"shared_words({shown(args)}) returned {got!r}: some words appear more than once. "
            "Turn each text's words into a set first: a set keeps each word once.",
            see=SEE,
        )
        expect(
            got == sorted(got),
            f"shared_words({shown(args)}) returned {got!r}: the words aren't in alphabetical "
            "order. Return sorted(...) of the shared set.",
            see=SEE,
        )
    check(shared, args, ["apple", "mango", "the", "zebra"], SEE)
