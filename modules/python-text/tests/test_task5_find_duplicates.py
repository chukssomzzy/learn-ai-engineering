"""Flag duplicate emails"""

from _checks import fn, run, source

from course.testing import expect, fail

OPTIONAL = True
SEE = "lesson.md#task-5-flag-duplicate-emails"


def contact(name, email, phone="555-0100"):
    return {"name": name, "email": email, "phone": phone}


ADA = "ada@example.com"
GRACE = "grace@navy.mil"
KATHERINE = "katherine@nasa.gov"

# Ada three times, Grace twice, Katherine once: the order is mixed up on purpose.
MIXED = [contact("Grace Hopper", GRACE), contact("Ada Lovelace", ADA),
         contact("Katherine Johnson", KATHERINE), contact("A. Lovelace", ADA),
         contact("G. Hopper", GRACE), contact("Ada L.", ADA)]

# Six emails repeat, and neither the order they first appear in nor the order they repeat in
# is A to Z, so only a sorted result passes. Six values are also too many for a set's own
# order to come out A to Z by luck more than about once in 700 runs.
SHUFFLED = ["zoe@x.org", "max@x.org", "ada@x.org", "zoe@x.org", "lin@x.org", "max@x.org",
            "hal@x.org", "ada@x.org", "bea@x.org", "lin@x.org", "hal@x.org", "kim@x.org",
            "bea@x.org", "sam@x.org"]
SHUFFLED_CONTACTS = [contact(f"Person {n}", email) for n, email in enumerate(SHUFFLED, start=1)]

# Starting the sets with [] or {} instead of set().
WRONG_START = "Start seen and duplicates with set(), not [] or {}."
EMPTY_SET_CRASHES = [
    ("'list' object has no attribute 'add'",
     "[] makes an empty LIST, and a list has append(), not add(). " + WRONG_START, SEE),
    ("'dict' object has no attribute 'add'",
     "{} makes an empty DICTIONARY, not an empty set, and a dictionary has no add(). "
     + WRONG_START, SEE),
]


def checked(find_duplicates, contacts, expected):
    got = run(find_duplicates, contacts, crashes=EMPTY_SET_CRASHES)
    emails = [c["email"] for c in contacts]
    what = f"For contacts with the emails {emails}, find_duplicates()"
    if got is None:
        fail(f"{what} gave back None, which means no `return` line ran. Return the list after "
             "the loop: return sorted(duplicates)", see="lesson.md#functions")
    if isinstance(got, (set, dict)):
        fail(f"{what} gave back a {type(got).__name__}, {got!r}. Return a sorted list: "
             "return sorted(duplicates)", see=SEE)
    if not isinstance(got, list):
        fail(f"{what} should give back {expected!r}, but gave back {got!r}.", see=SEE)
    if any(isinstance(item, dict) for item in got):
        fail(f"{what} gave back whole contacts. Give back just their emails: add "
             "contact[\"email\"] to your sets, not contact.", see=SEE)
    expect(len(got) == len(set(got)),
           f"{what} gave back {got!r}: an email is listed more than once. Collect the duplicates "
           "in a set (duplicates.add(email)), which keeps each value only once.", see=SEE)
    expect(not (set(got) == set(emails) and set(got) != set(expected)),
           f"{what} gave back {got!r}: every email, not just the ones that appear more than once. "
           "Only add an email to duplicates when it's already in seen; otherwise add it to seen.",
           see=SEE)
    expect(not (set(got) == set(expected) and got != expected),
           f"{what} gave back {got!r}: the right emails, but not sorted A to Z. "
           "Return sorted(duplicates).", see=SEE)
    expect(got == expected,
           f"{what} should give back {expected!r}, but gave back {got!r}.", see=SEE)


def test_find_duplicates_lists_each_once():
    """find_duplicates() lists each repeated email once, sorted"""
    find_duplicates = fn("find_duplicates")
    checked(find_duplicates, MIXED, [ADA, GRACE])
    checked(find_duplicates, MIXED[:4], [ADA])
    checked(find_duplicates, SHUFFLED_CONTACTS,
            ["ada@x.org", "bea@x.org", "hal@x.org", "lin@x.org", "max@x.org", "zoe@x.org"])
    code = source(find_duplicates)
    expect(not code or "sort" in code,
           "find_duplicates() gave the right answers, but it never sorts. A set keeps no order "
           "of its own, so the emails only came out A to Z by luck, and another run can give a "
           "different order. Return sorted(duplicates).", see=SEE)


def test_find_duplicates_with_none():
    """find_duplicates() gives [] when every email is different"""
    find_duplicates = fn("find_duplicates")
    checked(find_duplicates, MIXED, [ADA, GRACE])  # same problem as above, if any
    checked(find_duplicates, MIXED[:3], [])
    checked(find_duplicates, [], [])
