"""Describe a book"""

from _checks import (
    COMPARING, DATACLASSES, DEFAULTS, METHODS, REPR, SELF, TASK1, explain_none, get_class, make,
    method_source, run_quietly, runtime, solution,
)

from course.testing import expect, fail


def book_class():
    return get_class(solution(), "Book")


def test_book_has_its_fields():
    """Book("Dune", "Frank Herbert", 1965) keeps its title, author and year"""
    Book = book_class()
    book = make(Book, "Dune", "Frank Herbert", 1965)
    got = {name: getattr(book, name, "(missing)") for name in ("title", "author", "year")}
    expected = {"title": "Dune", "author": "Frank Herbert", "year": 1965}
    missing = [name for name, value in got.items() if value == "(missing)"]
    expect(not missing,
           f"Book('Dune', 'Frank Herbert', 1965) has no {' or '.join(missing)}. The fields must be "
           "called exactly title, author, year and available, one per line under class Book:, "
           "like title: str", see=DATACLASSES)
    if sorted(map(str, got.values())) == sorted(map(str, expected.values())) and got != expected:
        fail(f"Book('Dune', 'Frank Herbert', 1965) gave title={got['title']!r}, "
             f"author={got['author']!r}, year={got['year']!r}: the values went into the wrong "
             "fields. A dataclass fills its fields in the order you list them, so list them in "
             "this order: title, author, year, available.", see=DATACLASSES)
    expect(got == expected,
           f"Book('Dune', 'Frank Herbert', 1965) should have title='Dune', author='Frank Herbert' "
           f"and year=1965, but it has {got}.", see=DATACLASSES)


def test_a_new_book_is_available():
    """a new book is available unless you say otherwise"""
    Book = book_class()
    book = make(Book, "Dune", "Frank Herbert", 1965)
    available = getattr(book, "available", "(missing)")
    expect(available != "(missing)",
           "Book('Dune', 'Frank Herbert', 1965) has no available field. Add it last, with a "
           "default: available: bool = True", see=DEFAULTS)
    expect(available is True,
           f"A new book should be available, but Book('Dune', 'Frank Herbert', 1965).available is "
           f"{available!r}. Give the field a default: available: bool = True", see=DEFAULTS)
    lent = make(Book, "Dune", "Frank Herbert", 1965, False)
    expect(lent.available is False,
           "Book('Dune', 'Frank Herbert', 1965, False).available should be False: a value you "
           f"pass in wins over the default. It was {lent.available!r}.", see=DEFAULTS)


def test_books_with_the_same_fields_are_equal():
    """two books with the same fields are equal, and print nicely"""
    Book = book_class()
    one = make(Book, "Dune", "Frank Herbert", 1965)
    two = make(Book, runtime("Dune"), runtime("Frank Herbert"), 1965)
    expect(one == two,
           "Book('Dune', 'Frank Herbert', 1965) == Book('Dune', 'Frank Herbert', 1965) is False. "
           "A plain class compares objects by identity (are they the very same object?), so two "
           "separate books are never equal. Put @dataclass on the line above class Book: and let "
           "it write __init__ for you: a dataclass compares the fields instead.", see=COMPARING)
    other = make(Book, "Dune", "Frank Herbert", 1966)
    expect(one != other,
           "Book('Dune', 'Frank Herbert', 1965) == Book('Dune', 'Frank Herbert', 1966) is True, "
           "but the years are different. If you wrote your own __eq__, delete it: @dataclass "
           "compares every field for you.", see=COMPARING)
    expected = "Book(title='Dune', author='Frank Herbert', year=1965, available=True)"
    expect(repr(one) == expected,
           f"A book should show itself as {expected}, but it shows {repr(one)}. Let @dataclass "
           "write it: delete any __repr__ you wrote, and check the field names and order.",
           see=REPR)


def test_label_describes_the_book():
    """book.label() gives back 'Dune by Frank Herbert (1965)'"""
    Book = book_class()
    for args, expected in [(("Dune", "Frank Herbert", 1965), "Dune by Frank Herbert (1965)"),
                           (("Emma", "Jane Austen", 1815), "Emma by Jane Austen (1815)")]:
        book = make(Book, *args)
        what = f"Book{args!r}.label()"
        label = getattr(book, "label", None)
        if label is None:
            fail("Book has no label() method. Write it inside the class, indented by 4 spaces "
                 "under class Book:, after the fields: def label(self):", see=METHODS)
        got, printed = run_quietly(what, label)
        explain_none(what, got, printed, f"the text {expected!r}")
        if got == "{self.title} by {self.author} ({self.year})" or "{" in str(got):
            fail(f"{what} gave back {got!r}: the curly brackets are still there. Put an f right "
                 "before the opening quote: f\"...\".", see=METHODS)
        if got != expected and "self.title" not in method_source(Book, "label"):
            fail(f"{what} gave back {got!r}. Inside a method, a book's own title is self.title.",
                 see=SELF)
        expect(got == expected, f"{what} should give back {expected!r}, but it gave back {got!r}.",
               see=TASK1)
