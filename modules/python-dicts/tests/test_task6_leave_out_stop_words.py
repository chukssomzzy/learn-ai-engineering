"""Leave out stop words"""

from _checks import check, explain_none, expect_type, fn, run, shown

from course.testing import expect

OPTIONAL = True
SEE = "lesson.md#changing-a-dictionary-you-were-given"
CRASHES = [
    (KeyError, "",
     "del counts[word] crashed for a stop word that isn't in counts. And del changes the "
     "dictionary you were given, which this function mustn't do. Build a new dictionary instead: "
     "start with result = {}, loop over counts.items(), and copy each pair whose word is not in "
     "stop_words.",
     SEE),
]


def counts():
    """A fresh dictionary for every call, so a function that changes it can't spoil the next one."""
    return {"the": 3, "cat": 2, "a": 1}


STOP = {"the", "a", "an"}


def checked_remove(remove):
    """Catch the usual mistakes first, so every check below reports the same problem."""
    given = counts()
    args = (given, STOP)
    got = run(remove, *args, crashes=CRASHES)
    shown_args = shown((counts(), STOP))
    if got is None:
        expect(
            given == counts(),
            f"remove_stop_words({shown_args}) gave back None and changed the counts it was given. "
            "Don't change counts: build a new dictionary, add the pairs you want to keep to it, "
            "and return it.",
            see=SEE,
        )
    explain_none(remove, args, got, {"cat": 2})
    expect_type(remove, (counts(), STOP), got, dict, "{'cat': 2}", SEE)
    expect(
        got != {"the": 3, "a": 1},
        f"remove_stop_words({shown_args}) returned {got!r}: it kept ONLY the stop words. Turn the "
        "condition round: keep a word when it is not in stop_words (if word not in stop_words:).",
        see=SEE,
    )
    expect(
        given == counts(),
        f"remove_stop_words({shown_args}) changed the counts dictionary it was given: afterwards "
        f"it was {given!r}. The caller's dictionary must stay as it was. (result = counts doesn't "
        "make a copy: it's a second name for the same dictionary.) Start a NEW dictionary, "
        "result = {}, and copy over the pairs you want to keep.",
        see=SEE,
    )


def test_remove_stop_words_leaves_them_out():
    """remove_stop_words() leaves out the stop words"""
    remove = fn("remove_stop_words")
    checked_remove(remove)
    check(remove, (counts(), STOP), {"cat": 2}, SEE, CRASHES)
    check(remove, ({"big": 1, "dog": 4}, {"the"}), {"big": 1, "dog": 4}, SEE, CRASHES)
    check(remove, ({"the": 1}, ["the", "a"]), {}, SEE, CRASHES)


def test_remove_stop_words_keeps_counts():
    """remove_stop_words() doesn't change the counts it was given"""
    remove = fn("remove_stop_words")
    checked_remove(remove)
    given = {"of": 5, "mice": 2, "and": 4, "men": 2}
    got = run(remove, given, {"of", "and"}, crashes=CRASHES)
    expect(
        given == {"of": 5, "mice": 2, "and": 4, "men": 2},
        f"remove_stop_words() changed the counts dictionary it was given: afterwards it was "
        f"{given!r}. Build a new dictionary instead, and leave counts alone.",
        see=SEE,
    )
    expect(
        got == {"mice": 2, "men": 2},
        f"remove_stop_words({{'of': 5, 'mice': 2, 'and': 4, 'men': 2}}, {{'of', 'and'}}) should "
        f"return {{'mice': 2, 'men': 2}}, but it returned {got!r}.",
        see=SEE,
    )
