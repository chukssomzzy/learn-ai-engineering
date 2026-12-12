"""Count tokens"""

from _checks import check_count, solution


def test_hello_world():
    """count("Hello, world!") is 4 tokens"""
    check_count(solution(), "Hello, world!")


def test_other_texts():
    """count() agrees with the course's tokenizer on words, French, code and an empty text"""
    module = solution()
    for text in ("unbelievably", "The capital of France is Paris.", "Bonjour, je m'appelle Ada.",
                 "def add(a, b):\n    return a + b", ""):
        check_count(module, text)
