"""Group words by first letter"""

from _checks import check, earlier_tasks_done, explain_none, expect_type, run, shown

from course.testing import expect, get_function, load_solution

SEE = "lesson.md#grouping-into-lists"
CRASHES = [
    (KeyError, "",
     "The first word with a new first letter has no list in the dictionary yet, so "
     "groups[letter].append(word) has nothing to append to. Before appending, start a list for "
     "a new letter: if letter not in groups: groups[letter] = []",
     SEE),
    (IndexError, "string index out of range",
     "word[0] was run on an empty word, '', and an empty string has no first letter. A word "
     "made only of punctuation, like '!' or '...', is '' once it's stripped. Fix it in "
     "clean_words() (Task 2): append a cleaned word only if it isn't empty, "
     "if word != \"\": result.append(word).",
     "lesson.md#cleaning-text-before-counting"),
    (UnboundLocalError, "groups",
     "The loop never ran (the text has no words), so groups was never made. Is groups = {} "
     "indented inside the loop? Move it above the for, lined up with it, so it runs once.",
     SEE),
]
TEXT = "cats chase cute mice"
EXPECTED = {"c": ["cats", "chase", "cute"], "m": ["mice"]}


def group_fn():
    module = load_solution("solution.py")
    earlier_tasks_done(module, [
        ("count_words", "Tasks 1 and 2", ("The cat. the",), {"the": 2, "cat": 1},
         "lesson.md#task-2-ignore-case-and-punctuation"),
    ])
    return get_function(module, "words_by_first_letter")


def checked_groups(group):
    """Catch the usual grouping mistakes first, so every check below reports the same problem."""
    got = run(group, TEXT, crashes=CRASHES)
    explain_none(group, (TEXT,), got, EXPECTED)
    expect_type(group, (TEXT,), got, dict, "{'c': ['cats', 'chase', 'cute'], 'm': ['mice']}", SEE)
    expect(
        got != {},
        f"words_by_first_letter({TEXT!r}) returned {{}}: no words were stored. If you wrote "
        "groups.get(letter, []).append(word), the new empty list .get() gives you is never put "
        "in groups, so the word is thrown away with it. Start the list in the dictionary first: "
        "if letter not in groups: groups[letter] = [], then groups[letter].append(word).",
        see=SEE,
    )
    expect(
        not all(isinstance(v, str) for v in got.values()),
        f"words_by_first_letter({TEXT!r}) returned {got!r}: each letter should lead to a LIST of "
        "words, like {'m': ['mice']}, not a single word. Start a list for each new letter and "
        "append every word to it.",
        see=SEE,
    )
    expect(
        got != {"c": ["cute"], "m": ["mice"]},
        f"words_by_first_letter({TEXT!r}) returned {got!r}: only the LAST word for each letter "
        "was kept. groups[letter] = [word] replaces the list every time. Only start a new list "
        "when the letter isn't in groups yet, then append: groups[letter].append(word).",
        see=SEE,
    )
    expect(
        got != {"c": ["cats"]},
        f"words_by_first_letter({TEXT!r}) returned {got!r}: only the first word was used, so the "
        "function stopped after one pass of the loop. Is your return indented inside the loop? "
        "It belongs after the loop (and after sorting), lined up with for.",
        see=SEE,
    )
    expect(
        got != {"m": ["mice"]},
        f"words_by_first_letter({TEXT!r}) returned {got!r}: only the LAST word was kept. Is "
        "groups = {} indented inside the loop? Move it above the for, lined up with it, so it "
        "runs once.",
        see=SEE,
    )


def test_groups_every_word():
    """words_by_first_letter() puts every word under its first letter"""
    group = group_fn()
    checked_groups(group)
    check(group, (TEXT,), EXPECTED, SEE, CRASHES)
    check(group, ("",), {}, SEE, CRASHES)


def test_groups_are_sorted():
    """each letter's words are in alphabetical order"""
    group = group_fn()
    checked_groups(group)
    text = "dog cat dig cow"
    got = run(group, text, crashes=CRASHES)
    expect(
        got != {"d": ["dog", "dig"], "c": ["cat", "cow"]},
        f"words_by_first_letter({text!r}) returned {got!r}: the words are in the order they came "
        "in, not alphabetical. After the loop, sort each list in place: for letter in groups: "
        "groups[letter].sort(). (sorted(groups[letter]) on its own line does nothing: it gives "
        "back a new list that isn't stored.)",
        see=SEE,
    )
    check(group, (text,), {"d": ["dig", "dog"], "c": ["cat", "cow"]}, SEE, CRASHES)


def test_groups_each_word_once_cleaned():
    """each word appears once, in small letters without punctuation"""
    group = group_fn()
    checked_groups(group)
    text = "Bob bakes big buns. Bob!"
    got = run(group, text, crashes=CRASHES)
    expected = {"b": ["bakes", "big", "bob", "buns"]}
    if isinstance(got, dict):
        words = [w for v in got.values() if isinstance(v, list) for w in v]
        expect(
            "B" not in got and "buns." not in words and "Bob" not in words,
            f"words_by_first_letter({text!r}) returned {got!r}: the words weren't cleaned, so "
            "'Bob' and 'bob' count as different words. Loop over count_words(text) (or "
            "clean_words(text)) instead of text.split().",
            see="lesson.md#task-4-group-words-by-first-letter",
        )
        expect(
            words.count("bob") <= 1,
            f"words_by_first_letter({text!r}) returned {got!r}: 'bob' appears twice, but each word "
            "should appear once. Loop over count_words(text): it's a dictionary, and looping over "
            "it gives each word once (its keys).",
            see="lesson.md#looping-over-a-dictionary",
        )
    check(group, (text,), expected, SEE, CRASHES)
    check(group, ("The cat saw the cow",), {"t": ["the"], "c": ["cat", "cow"], "s": ["saw"]}, SEE, CRASHES)
    check(group, ("hi ! there ...",), {"h": ["hi"], "t": ["there"]}, SEE, CRASHES)
