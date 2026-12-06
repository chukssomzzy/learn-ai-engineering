"""Clean a whole contact list"""

from _checks import earlier_task_done, explain_none, fn, run

from course.testing import expect, fail, get_function, load_solution

STEPS = "lesson.md#task-4-clean-a-whole-contact-list"
FIND = "lesson.md#finding-text"
LINES = "lesson.md#many-lines-of-text"
UNPACK = "lesson.md#giving-back-two-values"

# ---- valid_email -------------------------------------------------------------

GOOD = ["ada@example.com", "grace.hopper@navy.mil", "a@b.co", "linus+lists@mail.example.org"]

BAD = [
    # email, why it's broken, which rule (and how to check it)
    ("ada.example.com", "it has no @", "Rule 1: exactly one @. Check email.count(\"@\") != 1."),
    ("ada@@example.com", "it has two @", "Rule 1: exactly one @. Check email.count(\"@\") != 1, "
     "not just \"@\" in email."),
    ("ada lovelace@example.com", "it has a space", "Rule 2: no spaces. Check \" \" in email."),
    ("ada@example.com ", "it has a space at the end", "Rule 2: no spaces anywhere. "
     "Check \" \" in email."),
    ("@example.com", "there's nothing before the @", "Rule 3: at least one character before "
     "the @. After before, after = email.split(\"@\"), check before != \"\"."),
    ("ada@examplecom", "there's no dot after the @", "Rule 4: the part after the @ needs a "
     "dot. Check \".\" in after."),
    ("ada.lovelace@examplecom", "its only dot is BEFORE the @", "Rule 4 is about the part "
     "AFTER the @: look for the dot in after (from before, after = email.split(\"@\")), not "
     "in the whole email."),
    ("ada@example.", "the part after the @ ends with a dot", "Rule 4: the part after the @ "
     "must not end with a dot. Check after.endswith(\".\")."),
    ("ada@.example.com", "the part after the @ starts with a dot", "Rule 4: the part after "
     "the @ must not start with a dot. Check after.startswith(\".\")."),
    ("", "it's empty", "An empty string has no @, so rule 1 already catches it."),
]

UNPACK_CRASHES = [
    ("values to unpack",
     "With no @ or with two @, email.split(\"@\") doesn't give exactly two pieces, so they "
     "can't be unpacked into before, after. Check rule 1 (email.count(\"@\") != 1) first, and "
     "return False straight away, BEFORE you split.",
     UNPACK),
    ("list index out of range",
     "With no @, email.split(\"@\") gives just one piece, so there's no [1]. Check rule 1 "
     "(email.count(\"@\") != 1) first, and return False straight away, BEFORE you split.",
     FIND),
]


def answer(valid_email, email, expected):
    got = run(valid_email, email, crashes=UNPACK_CRASHES)
    explain_none(valid_email, (email,), got, expected)
    return got


def test_valid_email_accepts_good_emails():
    """valid_email() accepts good emails"""
    valid_email = fn("valid_email")
    for email in GOOD:
        got = answer(valid_email, email, True)
        if got is not True and email.count(".") > 1:
            fail(f"valid_email({email!r}) returned {got!r}, but it's a fine email. Dots before "
                 "the @ are allowed, and so is more than one dot after it: rule 4 only asks for "
                 "at least one dot in the part after the @ (\".\" in after).", see=STEPS)
        expect(got is True,
               f"valid_email({email!r}) should return True, but it returned {got!r}. It follows "
               "all four rules. Check that each of your conditions matches its rule, and that "
               "the last line returns True when every rule is met.", see=STEPS)


def test_valid_email_rejects_broken_emails():
    """valid_email() rejects broken emails"""
    valid_email = fn("valid_email")
    for email, why, how in BAD:
        got = answer(valid_email, email, False)
        expect(got is False,
               f"valid_email({email!r}) should return False, because {why}, but it returned "
               f"{got!r}. {how}", see=STEPS)


# ---- parse_all ---------------------------------------------------------------

def contact(name, email, phone):
    return {"name": name, "email": email, "phone": phone}


ADA = contact("Ada Lovelace", "ada@example.com", "+44 20 7946 0000")
GRACE = contact("Grace Hopper", "grace@navy.mil", "555-0100")
KATHERINE = contact("Katherine Johnson", "katherine@nasa.gov", "555-0161")
LINUS = contact("Linus Torvalds", "linus at example dot com", "555-0199")

TEXT = "\n".join([
    "  ada LOVELACE ,ADA@Example.COM , +44 20 7946 0000 ",            # 1  ok
    "",                                                                # 2  blank: ignored
    "grace hopper, grace@navy.mil, 555-0100",                          # 3  ok
    "   ",                                                             # 4  only spaces: ignored
    "Linus Torvalds, linus at example dot com, 555-0199",              # 5  bad email
    "alan turing  alan@example.com  555-0142",                         # 6  no commas
    "katherine JOHNSON,katherine@nasa.gov,555-0161",                   # 7  ok
    "Ada Lovelace, ada@example.com, +44 20 7946 0000, home",           # 8  4 fields
]) + "\n"
CONTACTS = [ADA, GRACE, KATHERINE]
SKIPPED = [5, 6, 8]

# What the likely numbering mistakes give for TEXT.
SKIP_MISTAKES = {
    (4, 5, 7): "The line numbers are one too small: they count from 0. Number the lines from 1, "
               "the way an editor does: enumerate(text.splitlines(), start=1).",
    (2, 4, 5, 6, 8): "Blank lines should be ignored, not reported. Check for them first: "
                     "if line.strip() == \"\": continue",
    (4, 5, 6, 8): "Line 4 holds only spaces, so it counts as blank and should be ignored. Compare "
                  "the STRIPPED line: line.strip() == \"\", not line == \"\".",
    (3, 4, 6): "Every line gets a number, blank ones too, so the numbers match what you see in "
               "an editor. Number the lines with enumerate(text.splitlines(), start=1) and skip "
               "blank lines inside the loop, so they still use up their number.",
    (2, 3, 5): "Every line gets a number, blank ones too, so the numbers match what you see in "
               "an editor. Number the lines with enumerate(text.splitlines(), start=1) and skip "
               "blank lines inside the loop, so they still use up their number.",
    (5, 6): "Line 8 has 4 fields (3 commas), so it should be skipped too. A line is only a "
            "contact if it has exactly 3 fields: check line.count(\",\") != 2.",
    (6, 8): "Line 5's email, 'linus at example dot com', isn't valid, so line 5 should be "
            "skipped. Check each contact's email with valid_email(contact[\"email\"]).",
}

TOO_FEW_FIELDS = (
    "list index out of range",
    "parse_all() called parse_line() on a line that doesn't have 3 fields (line 6 has no commas), "
    "so parse_line() crashed. Check the number of fields first: a line with "
    "line.count(\",\") != 2 is skipped, and only the other lines go to parse_line().",
    STEPS,
)


def module_ready():
    """parse_all() relies on parse_line() and valid_email(): make sure they work first."""
    module = load_solution("solution.py")
    earlier_task_done(module, "parse_line", 2, (" ada LOVELACE , ADA@x.COM , 1 ",),
                      contact("Ada Lovelace", "ada@x.com", "1"),
                      "lesson.md#task-2-split-a-line-into-fields")
    for email, expected in [("ada@example.com", True), ("ada.lovelace@examplecom", False),
                            ("linus at example dot com", False)]:
        earlier_task_done(module, "valid_email", 4, (email,), expected, STEPS)
    return module


def parsed(parse_all, text=TEXT):
    """Call parse_all(text) and check it gives back two values: contacts, then skipped."""
    label = "parse_all() with the test text" if text == TEXT else None
    got = run(parse_all, text, crashes=[TOO_FEW_FIELDS], label=label)
    explain_none(parse_all, (text,), got, (CONTACTS, SKIPPED), label=label)
    if isinstance(got, list) and all(isinstance(c, dict) for c in got):
        fail("parse_all() gave back only the list of contacts. It should give back two values, "
             "the contacts and the skipped line numbers: return contacts, skipped", see=UNPACK)
    if not isinstance(got, (tuple, list)) or len(got) != 2:
        fail(f"parse_all() gave back {got!r}. It should give back two values, the contacts and "
             "the skipped line numbers: return contacts, skipped", see=UNPACK)
    contacts, skipped = got
    if not isinstance(contacts, (list, tuple)) or not isinstance(skipped, (list, tuple)):
        fail(f"parse_all() gave back {got!r}. It should give back two lists, the contacts and "
             "the skipped line numbers: return contacts, skipped", see=UNPACK)
    if skipped and all(isinstance(c, dict) for c in skipped):
        fail("parse_all() gave back the two values the wrong way round. The contacts come "
             "first: return contacts, skipped", see=UNPACK)
    return list(contacts), list(skipped)


def checked_loop(parse_all):
    """Catch the loop mistakes first, so every check below reports the same problem."""
    contacts, skipped = parsed(parse_all)
    if contacts == [ADA] and skipped == []:
        fail("parse_all() stopped after the first line: it found one contact and no skipped "
             "lines. Is your return indented inside the loop? It belongs after the loop, lined "
             "up with for.", see="lesson.md#functions")
    if contacts == [KATHERINE] or (not contacts and skipped == [8]):
        fail("parse_all() only kept what it found on the LAST lines. Are contacts = [] and "
             "skipped = [] indented inside the loop? Then the lists start again for every line. "
             "Move them above the for, lined up with it, so they run once.", see=STEPS)


def test_parse_all_keeps_the_good_contacts():
    """parse_all() keeps the good contacts"""
    parse_all = get_function(module_ready(), "parse_all")
    checked_loop(parse_all)
    contacts, skipped = parsed(parse_all)
    expect(LINUS not in contacts,
           "parse_all() kept Linus Torvalds, whose email 'linus at example dot com' isn't valid. "
           "Only keep a contact when valid_email(contact[\"email\"]) is True.", see=STEPS)
    expect(contacts == CONTACTS,
           "parse_all() should keep these contacts, in order:\n"
           + "\n".join(f"    {c!r}" for c in CONTACTS)
           + "\nbut it kept:\n" + ("\n".join(f"    {c!r}" for c in contacts) or "    (none)"),
           see=STEPS)
    contacts, skipped = parsed(parse_all, "")
    expect((contacts, skipped) == ([], []),
           f"parse_all(\"\") should give back ([], []), but it gave back {(contacts, skipped)!r}.",
           see=STEPS)


def test_parse_all_reports_skipped_lines():
    """parse_all() reports the skipped lines by number"""
    parse_all = get_function(module_ready(), "parse_all")
    checked_loop(parse_all)
    contacts, skipped = parsed(parse_all)
    if skipped != SKIPPED:
        hint = SKIP_MISTAKES.get(tuple(skipped), "Lines 5 (a bad email), 6 (no commas) and 8 "
                                 "(4 fields) are skipped; lines 2 and 4 are blank, so they're "
                                 "ignored, not reported.")
        fail(f"For the test text below, parse_all() should report the skipped lines {SKIPPED}, "
             f"but it reported {skipped}. {hint}\n"
             + "\n".join(f"    {n}: {line!r}" for n, line in enumerate(TEXT.splitlines(), start=1)),
             see=LINES)


def test_parse_all_uses_your_functions():
    """parse_all() uses parse_line() and valid_email()"""
    module = module_ready()
    parse_all = get_function(module, "parse_all")
    checked_loop(parse_all)
    if parsed(parse_all) != (CONTACTS, SKIPPED):
        fail("parse_all() isn't giving the right answer yet: see the checks above.", see=STEPS)
    # Swap in stand-ins: if parse_all really calls them, their answers show up.
    module.valid_email = lambda email: True
    contacts, skipped = parsed(parse_all)
    expect(LINUS in contacts,
           "parse_all() skips the right lines, but doesn't call your valid_email() function. "
           "Use valid_email(contact[\"email\"]) instead of repeating its rules.", see=STEPS)
    module.parse_line = lambda line: contact("STAND-IN", "stand@in.org", "0")
    contacts, skipped = parsed(parse_all)
    expect(contacts and contacts[0]["name"] == "STAND-IN",
           "parse_all() makes the right contacts, but doesn't call your parse_line() function. "
           "Use contact = parse_line(line) instead of repeating its code.", see=STEPS)
