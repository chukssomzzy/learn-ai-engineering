"""Split a line into fields"""

from _checks import earlier_task_done, explain_none, leftover_spaces, run, shown

from course.testing import expect, fail, get_function, load_solution

SEE = "lesson.md#splitting-and-joining"
STEPS = "lesson.md#task-2-split-a-line-into-fields"
KEYS = ("name", "email", "phone")


def contact(name, email, phone):
    return {"name": name, "email": email, "phone": phone}


ADA = contact("Ada Lovelace", "ada@example.com", "+44 20 7946 0000")
GRACE = contact("Grace Hopper", "grace@navy.mil", "555-0100")
KATHERINE = contact("Katherine Johnson", "katherine@nasa.gov", "555-0161")

TIDY = ("Ada Lovelace,ada@example.com,+44 20 7946 0000", ADA)          # no spaces after commas
SPACED = ("Grace Hopper, grace@navy.mil, 555-0100", GRACE)             # a space after each comma
MESSY = ("  ada LOVELACE ,ADA@Example.COM , +44 20 7946 0000 ", ADA)
SHOUTY = ("KATHERINE johnson,Katherine@NASA.gov,555-0161", KATHERINE)

WRONG_SEPARATOR = (
    "list index out of range",
    "The line split into fewer than 3 pieces, so there's no parts[1] or parts[2]. Split at the "
    "comma alone, line.split(\",\"), then strip each piece. Not split(\", \"): a messy line may "
    "have no space after a comma.",
    SEE,
)


def module_ready():
    """parse_line() relies on clean_name() from Task 1: make sure it works first."""
    module = load_solution("solution.py")
    earlier_task_done(module, "clean_name", 1, ("  ada LOVELACE ",), "Ada Lovelace",
                      "lesson.md#task-1-tidy-up-a-name")
    return module


def parsed(parse_line, line):
    """Call parse_line(line); explain a crash, a missing return, or something not a dictionary."""
    got = run(parse_line, line, crashes=[WRONG_SEPARATOR])
    explain_none(parse_line, (line,), got, ADA)
    if not isinstance(got, dict):
        fail(
            f"parse_line({line!r}) gave back {got!r}, but it should give back a dictionary with "
            "the keys \"name\", \"email\" and \"phone\": "
            "return {\"name\": name, \"email\": email, \"phone\": phone}",
            see=STEPS,
        )
    expect(
        sorted(got) == sorted(KEYS),
        f"parse_line({line!r}) gave back a dictionary with the keys {sorted(got)}, but the keys "
        "should be exactly \"name\", \"email\" and \"phone\" (small letters, spelled like that).",
        see=STEPS,
    )
    return got


def checked_split(parse_line):
    """Catch splitting at whitespace first, so every check reports the same problem."""
    line, expected = TIDY
    got = parsed(parse_line, line)
    expect(
        got["name"] not in ("Ada", "ada"),
        f"parse_line({line!r}) gave the name {got['name']!r}: the line was split at the spaces, "
        "not at the commas. split() with nothing in the brackets splits at whitespace; split "
        "at the comma: line.split(\",\").",
        see=SEE,
    )
    line, expected = SPACED
    parsed(parse_line, line)


def compare(parse_line, line, expected, see=STEPS):
    got = parsed(parse_line, line)
    for key in KEYS:
        expect(
            got[key] == expected[key],
            f"parse_line({line!r}) should give back {expected!r}, but it gave back {got!r}. "
            f"The {key} is {got[key]!r}, but should be {expected[key]!r}.",
            see=see,
        )


def test_parse_line_splits_at_the_commas():
    """parse_line() splits a line at the commas"""
    parse_line = get_function(module_ready(), "parse_line")
    checked_split(parse_line)
    for line, expected in [TIDY, SPACED]:
        got = parsed(parse_line, line)
        leftover_spaces(f"In parse_line({line!r}), the email", got["email"], SEE)
        leftover_spaces(f"In parse_line({line!r}), the phone", got["phone"], SEE)
        compare(parse_line, line, expected, SEE)


def test_parse_line_trims_every_field():
    """parse_line() trims the spaces around every field"""
    parse_line = get_function(module_ready(), "parse_line")
    checked_split(parse_line)
    line, expected = MESSY
    got = parsed(parse_line, line)
    for key in KEYS:
        value = got[key]
        what = f"In parse_line({line!r}), the {key}"
        if key == "name":
            expect(
                not isinstance(value, str) or value == value.strip(),
                f"{what} is {value!r}: it still has spaces around it. Tidy the name with your "
                "function from Task 1, which strips it: name = clean_name(parts[0])",
                see=STEPS,
            )
        leftover_spaces(what, value, SEE)
        expect(
            not isinstance(value, str) or value == value.strip(),
            f"{what} is {value!r}: it still has spaces around it. Strip each piece after "
            f"splitting: parts[{KEYS.index(key)}].strip()",
            see=SEE,
        )
    expect(
        got["phone"] != "+442079460000",
        f"In parse_line({line!r}), the phone is {got['phone']!r}: the spaces inside it were "
        "removed too. Keep the phone as it is, apart from the spaces at its ends: strip(), not "
        "replace().",
        see=STEPS,
    )
    compare(parse_line, line, expected)


def test_parse_line_lowercases_the_email():
    """parse_line() makes the email lower case"""
    parse_line = get_function(module_ready(), "parse_line")
    checked_split(parse_line)
    for line, expected in [SHOUTY, MESSY]:
        got = parsed(parse_line, line)
        email = got["email"]
        leftover_spaces(f"In parse_line({line!r}), the email", email, SEE)
        if isinstance(email, str) and email.strip() == email:
            expect(
                email != line.split(",")[1].strip(),
                f"In parse_line({line!r}), the email is {email!r}: it should be all small "
                "letters. Use lower() on it, and keep the result: parts[1].strip().lower()",
                see="lesson.md#changing-case",
            )
        compare(parse_line, line, expected)


def test_parse_line_uses_clean_name():
    """parse_line() tidies the name with clean_name()"""
    module = module_ready()
    parse_line = get_function(module, "parse_line")
    checked_split(parse_line)
    for line, expected in [SHOUTY, MESSY]:
        got = parsed(parse_line, line)
        expect(
            got["name"] == expected["name"],
            f"In parse_line({line!r}), the name is {got['name']!r}, but should be "
            f"{expected['name']!r}. Tidy it with your function from Task 1: "
            "name = clean_name(parts[0])",
            see=STEPS,
        )
    # Swap in a stand-in: if parse_line really calls clean_name(), its answer shows up.
    module.clean_name = lambda raw: "STAND-IN NAME"
    got = parsed(parse_line, MESSY[0])
    expect(
        got["name"] == "STAND-IN NAME",
        f"parse_line({shown((MESSY[0],))}) gets the right name, but doesn't call your "
        "clean_name() function. Use name = clean_name(parts[0]) instead of repeating its code.",
        see=STEPS,
    )
