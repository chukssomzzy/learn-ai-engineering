"""Reference solution for python-dicts: a word-frequency counter built in 6 tasks.

Written the way the lesson teaches (loops and named functions, no one-liners), so tests can
swap in a single mistaken function with `write(learner, task=...)`.
"""

from pathlib import Path

FUNCTIONS = {
    "count_words": '''
def count_words(text):
    counts = {}
    for word in clean_words(text):
        counts[word] = counts.get(word, 0) + 1
    return counts
''',
    "clean_words": '''
def clean_words(text):
    result = []
    for word in text.split():
        word = word.lower().strip(".,!?")
        if word != "":
            result.append(word)
    return result
''',
    "top_words": '''
def get_count(pair):
    return pair[1]


def top_words(text, n):
    counts = count_words(text)
    by_word = sorted(counts.items())
    by_count = sorted(by_word, key=get_count, reverse=True)
    return by_count[:n]
''',
    "words_by_first_letter": '''
def words_by_first_letter(text):
    groups = {}
    for word in count_words(text):
        letter = word[0]
        if letter not in groups:
            groups[letter] = []
        groups[letter].append(word)
    for letter in groups:
        groups[letter].sort()
    return groups
''',
    "shared_words": '''
def shared_words(text_a, text_b):
    words_a = set(clean_words(text_a))
    words_b = set(clean_words(text_b))
    return sorted(words_a & words_b)
''',
    "remove_stop_words": '''
def remove_stop_words(counts, stop_words):
    result = {}
    for word, count in counts.items():
        if word not in stop_words:
            result[word] = count
    return result
''',
}

# Task 1 as written before Task 2 changes it to use clean_words().
COUNT_WORDS_TASK1 = FUNCTIONS["count_words"].replace("clean_words(text)", "text.split()")

# What the optional tasks look like before they're written (as in the starter).
STUBS = {
    "shared_words": '''
def shared_words(text_a, text_b):
    """Return a sorted list of the cleaned words that appear in both texts."""
    raise NotImplementedError
''',
    "remove_stop_words": '''
def remove_stop_words(counts, stop_words):
    """Return a NEW dictionary like `counts`, without the words in `stop_words`."""
    raise NotImplementedError
''',
}

SOLUTION = "".join(FUNCTIONS.values())


def write(learner: Path, **replace: str) -> None:
    """Write solution.py: the reference solution with some functions replaced."""
    parts = {**FUNCTIONS, **replace}
    (learner / "work/python-dicts/solution.py").write_text("".join(parts.values()))


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write(learner)


def solve_required(learner: Path) -> None:
    """Only the required tasks; the optional ones are still the starter stubs."""
    write(learner, **STUBS)


def break_it(learner: Path) -> None:
    """A wrong solution: every function exists but one (required) returns the wrong value."""
    broken = FUNCTIONS["count_words"].replace("counts.get(word, 0) + 1", "1")
    assert broken != FUNCTIONS["count_words"]
    write(learner, count_words=broken)
