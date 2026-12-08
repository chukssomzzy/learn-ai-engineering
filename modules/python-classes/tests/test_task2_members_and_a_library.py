"""Members and a library"""

from _checks import (
    method_of,
    CHANGING, COMPARING, HOLDING, IS_COMPARE, LISTS, SELF, TASK2, compares_with_is, explain_none,
    get_class, make, method_source, run, run_quietly, runtime, solution,
)

from course.testing import expect, fail

AUSTEN = [("Emma", "Jane Austen", 1815), ("Dune", "Frank Herbert", 1965),
          ("Persuasion", "Jane Austen", 1817)]


def test_member_has_a_name_and_no_loans():
    """Member("Ada") has a name and an empty list of loans of its own"""
    module = solution()
    Member = get_class(module, "Member")
    ada = make(Member, "Ada")
    expect(getattr(ada, "name", None) == "Ada",
           f"Member('Ada').name should be 'Ada', but the member is {ada!r}. Member's fields are "
           "name, then loans.", see=TASK2)
    loans = getattr(ada, "loans", "(missing)")
    expect(loans != "(missing)",
           "Member('Ada') has no loans field. Add it after name: "
           "loans: list = field(default_factory=list)", see=LISTS)
    expect(loans is not None,
           "Member('Ada').loans is None, so there's no list to add loans to later. Make a new "
           "empty list for each member: loans: list = field(default_factory=list)", see=LISTS)
    expect(loans == [], f"Member('Ada').loans should start as an empty list, [], but it's "
           f"{loans!r}.", see=LISTS)
    grace = make(Member, "Grace")
    expect(ada.loans is not grace.loans,
           "Member('Ada') and Member('Grace') share ONE loans list: whatever Ada borrows, Grace "
           "would borrow too. A list default is made once, when Python reads the class, and every "
           "member gets that same list. Use loans: list = field(default_factory=list), which makes "
           "a new list for each member.", see=LISTS)
    expect(make(Member, "Ada") == make(Member, runtime("Ada")),
           "Member('Ada') == Member('Ada') is False: a plain class compares by identity. Write "
           "Member as a dataclass, with @dataclass on the line above class Member:.",
           see=COMPARING)


def new_libraries(Library):
    first = run("Library()", Library)
    expect(hasattr(first, "books") and hasattr(first, "members"),
           "A new Library() should have two lists, books and members. In __init__, write "
           "self.books = [] and self.members = [] (with self. in front: without it, they're "
           "variables that are thrown away when __init__ ends).", see=SELF)
    second = run("Library()", Library)
    return first, second


def test_a_new_library_is_empty():
    """Library() starts with no books and no members, each library its own"""
    module = solution()
    Book, Library = get_class(module, "Book"), get_class(module, "Library")
    first, second = new_libraries(Library)
    expect(first.books == [] and first.members == [],
           f"A new Library() should have books == [] and members == [], but it has "
           f"books={first.books!r} and members={first.members!r}.", see=TASK2)
    if "books" not in vars(first):
        fail("books belongs to the Library class itself, not to each library, so every library "
             "shares one list. Make the lists in __init__, with self.: self.books = [] and "
             "self.members = []. (A line like books = [] directly under class Library: makes a "
             "class attribute, shared by all.)", see=SELF)
    expect(first.books is not second.books and first.members is not second.members,
           "Two libraries share the same books (or members) list, so a book added to one shows up "
           "in the other. Did you write def __init__(self, books=[]): ? That [] is made ONCE, when "
           "Python reads the def, and every library gets it. Make a new list inside __init__: "
           "self.books = []", see=LISTS)
    dune = make(Book, "Dune", "Frank Herbert", 1965)
    run("library.add_book(...)", method_of(first, "add_book"), dune)
    expect(second.books == [],
           "After adding a book to one library, another library has it too: they share their "
           "books list. Make a new list in __init__: self.books = []", see=LISTS)


def test_add_books_and_members():
    """add_book() and add_member() keep every book and member, in order"""
    module = solution()
    Book, Member, Library = (get_class(module, n) for n in ("Book", "Member", "Library"))
    library, _ = new_libraries(Library)
    books = [make(Book, *args) for args in AUSTEN]
    for book in books:
        run(f"library.add_book({book!r})", method_of(library, "add_book"), book)
    expect(library.books != [books[-1]],
           f"After adding three books, library.books is {library.books!r}: only the last one. "
           "self.books = [book] replaces the whole list each time. Add to it instead: "
           "self.books.append(book)", see=CHANGING)
    expect(library.books == books,
           f"After adding three books, library.books should be {books!r}, but it's "
           f"{library.books!r}. Append the Book object itself: self.books.append(book)",
           see=HOLDING)
    expect(library.books[0] is books[0],
           "library.books should hold the Book objects you were given, not copies.", see=HOLDING)
    ada, grace = make(Member, "Ada"), make(Member, "Grace")
    for member in (ada, grace):
        run(f"library.add_member({member!r})", method_of(library, "add_member"), member)
    expect(library.members == [ada, grace],
           f"After adding Ada and Grace, library.members should be {[ada, grace]!r}, but it's "
           f"{library.members!r}. Append to self.members (not self.books).", see=TASK2)
    expect(library.books == books,
           "add_member() changed library.books. It should only add to self.members.", see=TASK2)


def test_find_books_by_author():
    """find_by_author() gives back a new list of that author's books"""
    module = solution()
    Book, Library = get_class(module, "Book"), get_class(module, "Library")
    library, _ = new_libraries(Library)
    books = [make(Book, *args) for args in AUSTEN]
    for book in books:
        run("library.add_book(...)", method_of(library, "add_book"), book)
    what = "library.find_by_author('Jane Austen')"
    expected = [books[0], books[2]]
    got, printed = run_quietly(what, method_of(library, "find_by_author"), runtime("Jane Austen"))
    explain_none(what, got, printed, f"a list of Book objects: {expected!r}")
    expect(isinstance(got, list),
           f"{what} gave back {got!r}, but it should give back a list of Book objects.",
           see=HOLDING)
    if got == [] and compares_with_is(method_source(Library, "find_by_author")):
        fail(f"{what} gave back []. {IS_COMPARE}", see=COMPARING)
    if got == ["Emma", "Persuasion"]:
        fail(f"{what} gave back {got!r}: the titles. Give back the Book objects themselves "
             "(found.append(book)), so the caller can use every field.", see=HOLDING)
    expect(got != [books[0]],
           f"{what} gave back only the first book: {got!r}. Is the return inside the loop? It "
           "goes after the loop, lined up with for, so every book is looked at.", see=CHANGING)
    expect(got == expected, f"{what} should give back {expected!r}, but it gave back {got!r}.",
           see=TASK2)
    expect(got is not library.books,
           f"{what} gave back the library's own books list. Build a new list (found = []) and "
           "append the matching books to it.", see=CHANGING)
    expect(library.books == books,
           f"{what} changed library.books to {library.books!r}. Finding books shouldn't change "
           "the library: build a NEW list of the matches, and leave self.books alone.",
           see=CHANGING)
    nobody, printed = run_quietly("library.find_by_author('Nobody')", method_of(library, "find_by_author"), "Nobody")
    expect(nobody == [],
           f"library.find_by_author('Nobody') should give back an empty list, [], but it gave back "
           f"{nobody!r}.", see=TASK2)
