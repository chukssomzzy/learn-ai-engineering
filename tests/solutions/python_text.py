"""Reference solution for python-text: a contact-list cleaner built in 6 tasks.

Written the way the lesson teaches, so tests can swap in a single mistaken
function with `write(learner, name=code)`.
"""

from pathlib import Path

HEADER = '''
import re

SAMPLE = """  ada LOVELACE ,ADA@Example.COM , +44 20 7946 0000

grace hopper, grace@navy.mil, 555-0100
Linus Torvalds, linus at example dot com, 555-0199
alan turing  alan@example.com  555-0142
   KATHERINE johnson,Katherine@NASA.gov,555-0161
"""
'''

FUNCTIONS = {
    "clean_name": '''
def clean_name(raw):
    return raw.strip().title()
''',
    "parse_line": '''
def parse_line(line):
    parts = line.split(",")
    name = clean_name(parts[0])
    email = parts[1].strip().lower()
    phone = parts[2].strip()
    return {"name": name, "email": email, "phone": phone}
''',
    "format_row": '''
def format_row(name, email, phone):
    return f"{name:<20} {email:<25} {phone:>16}"
''',
    "format_table": '''
def format_table(contacts):
    lines = [format_row("Name", "Email", "Phone"), "-" * 63]
    for contact in contacts:
        lines.append(format_row(contact["name"], contact["email"], contact["phone"]))
    return "\\n".join(lines)
''',
    "valid_email": '''
def valid_email(email):
    if email.count("@") != 1 or " " in email:
        return False
    before, after = email.split("@")
    return before != "" and "." in after and not after.startswith(".") and not after.endswith(".")
''',
    "parse_all": '''
def parse_all(text):
    contacts = []
    skipped = []
    for number, line in enumerate(text.splitlines(), start=1):
        if line.strip() == "":
            continue
        elif line.count(",") != 2:
            skipped.append(number)
        else:
            contact = parse_line(line)
            if valid_email(contact["email"]):
                contacts.append(contact)
            else:
                skipped.append(number)
    return contacts, skipped
''',
    "find_duplicates": '''
def find_duplicates(contacts):
    seen = set()
    duplicates = set()
    for contact in contacts:
        email = contact["email"]
        if email in seen:
            duplicates.add(email)
        else:
            seen.add(email)
    return sorted(duplicates)
''',
    "find_citations": '''
def find_citations(text):
    numbers = []
    for digits in re.findall(r"\\[(\\d+)\\]", text):
        numbers.append(int(digits))
    return numbers
''',
    "strip_citations": '''
def strip_citations(text):
    return re.sub(r" *\\[\\d+\\]", "", text)
''',
}

# What the optional tasks look like before they're written (as in the starter).
STUBS = {
    "find_duplicates": '''
def find_duplicates(contacts):
    """Return the emails that appear more than once."""
    raise NotImplementedError
''',
    "find_citations": '''
def find_citations(text):
    """Return the numbers in the [n] markers as a list of integers."""
    raise NotImplementedError
''',
    "strip_citations": '''
def strip_citations(text):
    """Return the text with every [n] marker, and the spaces before it, removed."""
    raise NotImplementedError
''',
}

SOLUTION = HEADER + "".join(FUNCTIONS.values())


def write(learner: Path, **replace: str) -> None:
    """Write solution.py: the reference solution with some functions replaced."""
    parts = {**FUNCTIONS, **replace}
    (learner / "work/python-text/solution.py").write_text(HEADER + "".join(parts.values()))


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write(learner)


def solve_required(learner: Path) -> None:
    """Only the required tasks; the optional ones are still the starter stubs."""
    write(learner, **STUBS)


def break_it(learner: Path) -> None:
    """A wrong solution: every function exists but one (required) returns the wrong value."""
    write(learner, clean_name="\ndef clean_name(raw):\n    return raw\n")
