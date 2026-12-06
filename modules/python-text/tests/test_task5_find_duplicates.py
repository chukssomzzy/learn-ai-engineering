"""Flag duplicate emails"""

from _checks import fn, run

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


def checked(find_duplicates, contacts, expected):
    got = run(find_duplicates, contacts)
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


def test_find_duplicates_with_none():
    """find_duplicates() gives [] when every email is different"""
    find_duplicates = fn("find_duplicates")
    checked(find_duplicates, MIXED, [ADA, GRACE])  # same problem as above, if any
    checked(find_duplicates, MIXED[:3], [])
    checked(find_duplicates, [], [])
