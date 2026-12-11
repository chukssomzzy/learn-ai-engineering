"""A contact-list cleaner: tidy messy contact lines and show them as a table.

Each task in the lesson's "Your project" section adds to this file.
Replace each `raise NotImplementedError` with your own code.
Check your work with:  uv run course check python-text
"""

import re

# Some messy contact lines to try your functions on, for example:
#   >>> contacts, skipped = parse_all(SAMPLE)
#   >>> print(format_table(contacts))
SAMPLE = """  ada LOVELACE ,ADA@Example.COM , +44 20 7946 0000

grace hopper, grace@navy.mil, 555-0100
Linus Torvalds, linus at example dot com, 555-0199
alan turing  alan@example.com  555-0142
   KATHERINE johnson,Katherine@NASA.gov,555-0161
"""


# Task 1
def clean_name(raw):
    """Return the name with spaces trimmed from both ends and each word capitalised.

    clean_name("  ada LOVELACE ") -> "Ada Lovelace"
    clean_name("GRACE hopper") -> "Grace Hopper"
    """
    raise NotImplementedError


# Task 2
def parse_line(line):
    """Split one "name, email, phone" line into a dictionary of clean fields.

    The name is tidied with clean_name(), the email is lowercased, and every
    field has the spaces around it trimmed.

    parse_line("  ada LOVELACE ,ADA@Example.COM , +44 20 7946 0000 ")
      -> {"name": "Ada Lovelace", "email": "ada@example.com", "phone": "+44 20 7946 0000"}
    """
    raise NotImplementedError


# Task 3
def format_row(name, email, phone):
    """Return one table row: name left-aligned in 20 characters, a space,
    email left-aligned in 25 characters, a space, phone right-aligned in 16.

    format_row("Grace Hopper", "grace@navy.mil", "555-0100")
      -> "Grace Hopper         grace@navy.mil                    555-0100"
    """
    raise NotImplementedError


# Task 3
def format_table(contacts):
    """Return the contacts as a table: a header row, a line of 63 dashes,
    then one row per contact. Rows are joined with newlines, with no
    newline after the last row. Use format_row() for the header and the rows.

    print(format_table([parse_line("ada lovelace, ada@example.com, +44 20 7946 0000")])) shows:
    Name                 Email                                Phone
    ---------------------------------------------------------------
    Ada Lovelace         ada@example.com           +44 20 7946 0000
    """
    raise NotImplementedError


# Task 4
def valid_email(email):
    """Return True if the email follows all four rules, otherwise False.

    1. It has exactly one @.
    2. It has no spaces.
    3. There is at least one character before the @.
    4. The part after the @ has a dot in it, but doesn't start or end with a dot.

    valid_email("ada@example.com") -> True
    valid_email("linus at example dot com") -> False
    """
    raise NotImplementedError


# Task 4
def parse_all(text):
    """Parse every line of a multi-line text. Give back two values:
    the list of contacts, and the list of line numbers that were skipped.

    Lines are numbered from 1, counting every line. Blank lines (empty, or
    only spaces) are ignored and not reported. A line is skipped, and its
    number reported, if it doesn't have exactly 3 fields or its email isn't valid.

    contacts, skipped = parse_all(SAMPLE)
    skipped -> [4, 5]
    """
    raise NotImplementedError


# Task 5 (optional)
def find_duplicates(contacts):
    """Return the emails that appear more than once, each listed once, sorted A to Z.

    find_duplicates([{"name": "Ada Lovelace", "email": "ada@example.com", "phone": "1"},
                     {"name": "Grace Hopper", "email": "grace@navy.mil", "phone": "2"},
                     {"name": "A. Lovelace", "email": "ada@example.com", "phone": "3"}])
      -> ["ada@example.com"]
    """
    raise NotImplementedError


# Task 6 (optional)
def find_citations(text):
    """Return the numbers in the citation markers like [1], as a list of integers,
    in the order they appear. A marker is "[", one or more digits, then "]".
    A number that appears twice is listed twice. No markers: [].

    find_citations("Water boils at 100 C [1]. Both facts [1][12].") -> [1, 1, 12]
    """
    raise NotImplementedError


# Task 6 (optional)
def strip_citations(text):
    """Return the text with every citation marker like [1] removed, and the spaces
    just before it. Everything else stays exactly as it was.

    strip_citations("Water boils at 100 C [1]. Both facts [1][12].") -> "Water boils at 100 C. Both facts."
    """
    raise NotImplementedError
