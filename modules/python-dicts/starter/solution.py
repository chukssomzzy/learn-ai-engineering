"""A word-frequency counter: dictionaries and sets.

Each task in the lesson's "Your project" section adds one function to this file.
Replace each `raise NotImplementedError` with your own code.
Try your functions with:  python -i work/python-dicts/solution.py
Check your work with:     uv run course check python-dicts
"""


# Task 1
def count_words(text):
    """Return a dictionary of how many times each word appears in `text`.

    Split the text into words with text.split().

    count_words("the cat and the hat") -> {"the": 2, "cat": 1, "and": 1, "hat": 1}
    count_words("") -> {}
    """
    raise NotImplementedError


# Task 2
def clean_words(text):
    """Return the words of `text` in small letters, with . , ! ? stripped from each word.

    A word that was only punctuation is "" once stripped: leave it out.

    clean_words("Hello, hello world!") -> ["hello", "hello", "world"]
    clean_words("Wait ... what?") -> ["wait", "what"]
    clean_words("") -> []

    Then change count_words() to count clean_words(text) instead of text.split().
    """
    raise NotImplementedError


# Task 3
def top_words(text, n):
    """Return the n most common words as (word, count) pairs, most common first.

    Words with the same count go in alphabetical order. Use count_words().

    top_words("b a c b c b", 2) -> [("b", 3), ("c", 2)]
    top_words("pear apple fig apple pear fig kiwi", 3) -> [("apple", 2), ("fig", 2), ("pear", 2)]
    """
    raise NotImplementedError


# Task 4
def words_by_first_letter(text):
    """Group the cleaned words of `text` by their first letter.

    Each word appears once, and each letter's list is in alphabetical order.

    words_by_first_letter("dog cat dig cow Cat!") -> {"d": ["dig", "dog"], "c": ["cat", "cow"]}
    """
    raise NotImplementedError


# Task 5 (optional)
def shared_words(text_a, text_b):
    """Return a sorted list of the cleaned words that appear in both texts.

    shared_words("The cat sat.", "A cat? The end!") -> ["cat", "the"]
    """
    raise NotImplementedError


# Task 6 (optional)
def remove_stop_words(counts, stop_words):
    """Return a NEW dictionary like `counts`, without the words in `stop_words`.

    Don't change `counts` itself.

    remove_stop_words({"the": 3, "cat": 2, "a": 1}, {"the", "a"}) -> {"cat": 2}
    """
    raise NotImplementedError
