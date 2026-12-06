"""Find the top words"""

from _checks import check, earlier_tasks_done, expect_type, run, shown

from course.testing import expect, fail, get_function, load_solution

SEE = "lesson.md#sorting-by-value"
COUNT_WORDS = [
    ("count_words", "Tasks 1 and 2", ("The cat. the",), {"the": 2, "cat": 1},
     "lesson.md#task-2-ignore-case-and-punctuation"),
]
CRASHES = [
    # sorted(counts, key=get_count): looping over a dictionary gives its keys, so get_count('b')
    # runs 'b'[1]. ("list index out of range" is a different mistake, so match strings only.)
    (IndexError, "string index out of range",
     "get_count was handed a word, not a (word, count) pair. Sort counts.items(), not counts. "
     "Looping over a dictionary (and sorting it) gives only its keys, the words, so pair[1] "
     "looks for a second letter in a word instead of the count in a pair.",
     SEE),
]
# b: 3, c: 2, a: 1. Every way of sorting these gives a different answer.
ARGS = ("b a c b c b", 2)
EXPECTED = [("b", 3), ("c", 2)]
WRONG_ORDERS = {
    (("a", 1), ("c", 2)): "the LEAST common words came first. Add reverse=True to the sort by "
                          "count, so the biggest counts come first.",
    (("a", 1), ("b", 3)): "the pairs are sorted by word, not by count. Sort by count with "
                          "key=get_count. If you sort twice, the sort by count must come LAST: "
                          "the last sort decides the final order.",
    (("c", 2), ("b", 3)): "the pairs are sorted by word, backwards, not by count. Sort by count "
                          "with key=get_count and reverse=True.",
}
# apple, fig, pear all have 2, kiwi has 1. First seen: pear, apple, fig. A to Z: apple, fig, pear.
TIES = ("pear apple fig apple pear fig kiwi", 3)
TIES_EXPECTED = [("apple", 2), ("fig", 2), ("pear", 2)]


def checked_shape(top_words, args, example):
    """The answer must be a list of (word, count) pairs: explain anything else first."""
    got = run(top_words, *args, crashes=CRASHES)
    if got is None:
        fail(
            f"top_words({shown(args)}) gave back None. If you used .sort(), it sorts a list in "
            "place and gives back None, so return my_list.sort() returns None. Use sorted(...), "
            "which gives back the new list, and return that (sliced).",
            see=SEE,
        )
    expect(
        not isinstance(got, dict),
        f"top_words({shown(args)}) returned a dictionary: {got!r}. It should return a list of "
        f"(word, count) pairs, like {example}, which is what sorted(counts.items(), ...) gives "
        "you. Return that list (sliced), without turning it back into a dictionary.",
        see=SEE,
    )
    expect_type(top_words, args, got, list, example, SEE)
    expect(
        not any(isinstance(p, str) for p in got),
        f"top_words({shown(args)}) returned {got!r}: each item should be a (word, count) pair, "
        "not just the word. Sort counts.items(), the pairs, rather than counts itself (looping "
        "over a dictionary gives only its keys).",
        see=SEE,
    )
    if not all(isinstance(p, tuple) for p in got):
        lists = all(isinstance(p, list) and len(p) == 2 for p in got)
        fail(
            f"top_words({shown(args)}) returned {got!r}: "
            + ("the pairs should be tuples in round brackets, as counts.items() gives them, "
               "not lists." if lists else f"each item should be a (word, count) pair, like {example}."),
            see=SEE,
        )
    return got


def checked_top(top_words):
    """Catch the sorting mistakes first, so every check below reports the same problem."""
    got = checked_shape(top_words, ARGS, "[('b', 3), ('c', 2)]")
    expect(
        len(got) <= ARGS[1],
        f"top_words({shown(ARGS)}) returned {len(got)} pairs: {got!r}. It should return only "
        "the top n. Slice the sorted list: pairs[:n].",
        see=SEE,
    )
    why = WRONG_ORDERS.get(tuple(got))
    if why:
        fail(f"top_words({shown(ARGS)}) returned {got!r}: {why}", see=SEE)


def test_top_words_most_common_first():
    """top_words() returns (word, count) pairs, most common first"""
    top_words = fn_after_count_words()
    checked_top(top_words)
    check(top_words, ARGS, EXPECTED, SEE, CRASHES)
    check(top_words, ("x y y z z z z", 3), [("z", 4), ("y", 2), ("x", 1)], SEE, CRASHES)


def test_top_words_ties():
    """top_words() puts words with the same count in alphabetical order"""
    top_words = fn_after_count_words()
    checked_top(top_words)
    got = checked_shape(top_words, TIES, "[('apple', 2), ('fig', 2), ('pear', 2)]")
    expect(
        got != [("pear", 2), ("apple", 2), ("fig", 2)],
        f"top_words({shown(TIES)}) returned {got!r}: words with the same count are in the order "
        "they first appeared in the text, not alphabetical. Sort the pairs by word first, "
        "sorted(counts.items()), then sort that list by count. The second sort keeps tied words "
        "in the order the first one left them.",
        see=SEE,
    )
    expect(
        got != [("pear", 2), ("fig", 2), ("apple", 2)],
        f"top_words({shown(TIES)}) returned {got!r}: words with the same count are in reverse "
        "alphabetical order (Z to A). reverse=True flips the words as well as the counts, so use "
        "it only on the sort by count: sort by word first WITHOUT reverse, then sort that list "
        "with key=get_count, reverse=True.",
        see=SEE,
    )
    check(top_words, TIES, TIES_EXPECTED, SEE, CRASHES)


def test_top_words_at_most_n():
    """top_words() returns at most n pairs"""
    top_words = fn_after_count_words()
    checked_top(top_words)
    check(top_words, ("b a c b c b", 1), [("b", 3)], SEE, CRASHES)
    check(top_words, ("hi hi yo", 5), [("hi", 2), ("yo", 1)], SEE, CRASHES)
    check(top_words, ("", 3), [], SEE, CRASHES)


def test_top_words_uses_count_words():
    """top_words() ignores case and punctuation by using count_words()"""
    module = load_solution("solution.py")
    earlier_tasks_done(module, COUNT_WORDS)
    top_words = get_function(module, "top_words")
    checked_top(top_words)
    args = ("The cat. THE dog! the", 1)
    got = checked_shape(top_words, args, "[('the', 3)]")
    expect(
        not (len(got) == 1 and len(got[0]) == 2 and (got[0][1] == 1 or got[0][0] != str(got[0][0]).lower())),
        f"top_words({shown(args)}) returned {got!r}: 'The', 'THE' and 'the' were counted as "
        "different words. Get the counts from count_words(text), which already cleans the words, "
        "instead of from text.split().",
        see="lesson.md#task-3-find-the-top-words",
    )
    check(top_words, args, [("the", 3)], SEE, CRASHES)
    # Swap in a stand-in: if top_words() really calls count_words(), its counts show up.
    module.count_words = lambda text: {"zz": 5, "yy": 7}
    got = run(top_words, "anything", 1, crashes=CRASHES)
    expect(
        got == [("yy", 7)],
        "top_words() gets the right answer, but doesn't call your count_words() function. Get "
        "the counts with counts = count_words(text) instead of counting again inside top_words.",
        see="lesson.md#functions",
    )


def fn_after_count_words():
    module = load_solution("solution.py")
    earlier_tasks_done(module, COUNT_WORDS)
    return get_function(module, "top_words")
