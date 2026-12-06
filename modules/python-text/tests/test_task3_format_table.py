"""Line the contacts up in a table"""

from _checks import check, earlier_task_done, explain_none, fn, run

from course.testing import expect, fail, get_function, load_solution

SEE = "lesson.md#lining-things-up-with-f-strings"
STEPS = "lesson.md#task-3-line-the-contacts-up-in-a-table"
JOIN = "lesson.md#splitting-and-joining"


def contact(name, email, phone):
    return {"name": name, "email": email, "phone": phone}


ADA = contact("Ada Lovelace", "ada@example.com", "+44 20 7946 0000")
GRACE = contact("Grace Hopper", "grace@navy.mil", "555-0100")
KATHERINE = contact("Katherine Johnson", "katherine@nasa.gov", "555-0161")

HEADER = "Name                 Email                                Phone"
DASHES = "-" * 63
ROWS = {
    "Ada Lovelace": "Ada Lovelace         ada@example.com           +44 20 7946 0000",
    "Grace Hopper": "Grace Hopper         grace@navy.mil                    555-0100",
    "Katherine Johnson": "Katherine Johnson    katherine@nasa.gov                555-0161",
}


def row_for(c):
    return ROWS[c["name"]]


def table_for(contacts):
    return "\n".join([HEADER, DASHES, *(row_for(c) for c in contacts)])


# ---- format_row ------------------------------------------------------------

def checked_row(format_row):
    """Explain the likely f-string mistakes first, so every check reports the same problem."""
    args = ("Grace Hopper", "grace@navy.mil", "555-0100")
    expected = ROWS["Grace Hopper"]
    got = run(format_row, *args)
    explain_none(format_row, args, got, expected)
    call_text = f"format_row{args!r}"
    if not isinstance(got, str) or got == expected:
        return
    expect(
        "{" not in got,
        f"{call_text} returned {got!r}: the {{}} weren't filled in. Put an f right before the "
        "opening quote of your string, so Python swaps each {...} for its value.",
        see=SEE,
    )
    email_at = got.find("grace@navy.mil")
    expect(
        not got.startswith(" "),
        f"{call_text} returned {got!r}: the name should be LEFT-aligned, at the very start of "
        "the row: {name:<20}",
        see=SEE,
    )
    if email_at == 20:
        # Either the space between the columns is missing, or the name is 19 wide. A name
        # that fills its 20 characters tells them apart.
        long_name = run(format_row, "Ada Augusta Lovelace", "ada@example.com", "1")
        expect(
            not (isinstance(long_name, str) and "Lovelaceada@" in long_name),
            f"{call_text} returned {got!r}: there's no space between the name column and the "
            "email. Put one space between each {} in your f-string.",
            see=SEE,
        )
    expect(
        email_at in (-1, 21),
        f"{call_text} returned {got!r}: the email starts after {email_at} characters, but it "
        "should start after 21: the name padded to 20 characters ({name:<20}), then one space.",
        see=SEE,
    )
    expect(
        not got.endswith(" "),
        f"{call_text} returned {got!r}: the phone should be RIGHT-aligned, so it ends exactly at "
        "the end of the row: {phone:>16}",
        see=SEE,
    )
    expect(
        len(got) == 63,
        f"{call_text} returned {got!r}, which is {len(got)} characters long, but every row "
        "should be 63 (20 + 1 + 25 + 1 + 16). Check the widths, {email:<25} and {phone:>16}, "
        "and that there's exactly one space between the columns.",
        see=SEE,
    )


def test_format_row_pads_each_column():
    """format_row() pads each column to its width"""
    format_row = fn("format_row")
    checked_row(format_row)
    for c in [GRACE, ADA, KATHERINE]:
        check(format_row, (c["name"], c["email"], c["phone"]), row_for(c), SEE)
    check(format_row, ("Name", "Email", "Phone"), HEADER, SEE)


# ---- format_table ----------------------------------------------------------

def module_ready():
    """format_table() relies on format_row(): make sure it works first."""
    module = load_solution("solution.py")
    earlier_task_done(module, "format_row", 3, ("Grace Hopper", "grace@navy.mil", "555-0100"),
                      ROWS["Grace Hopper"], STEPS)
    return module


def show(text):
    return "\n".join(f"    {line}" for line in text.split("\n"))


def checked_table(format_table, contacts):
    """Call format_table(contacts) and explain the likely mistakes."""
    expected = table_for(contacts)
    names = ", ".join(c["name"].split()[0].upper() for c in contacts) or "no contacts"
    what = f"format_table() with {len(contacts)} contacts ({names})"
    got = run(format_table, contacts, label=what)
    if got is None:
        fail(f"{what} gave back None, which means no `return` line ran. Return the table "
             "(don't print it), after the loop.", see="lesson.md#functions")
    if isinstance(got, list):
        fail(f"{what} gave back a list of lines. Join them into one string, with a newline "
             "between each: return \"\\n\".join(lines)", see=JOIN)
    if not isinstance(got, str) or got == expected:
        return got
    expect(
        got != expected + "\n",
        f"{what} ends with a newline after the last row. Build a list of lines and return "
        "\"\\n\".join(lines): join puts a newline only BETWEEN the lines.",
        see=JOIN,
    )
    expect(
        got != "\n" + expected,
        f"{what} starts with an empty line. Build a list of lines and return "
        "\"\\n\".join(lines): join puts a newline only BETWEEN the lines.",
        see=JOIN,
    )
    expect(
        "\n" in got,
        f"{what} is all on one line:\n{show(got)}\nJoin the lines with a newline between them: "
        "\"\\n\".join(lines).",
        see=JOIN,
    )
    lines = got.split("\n")
    expect(
        lines[0] == HEADER,
        f"The first line of the table should be the header, format_row(\"Name\", \"Email\", "
        f"\"Phone\"), which is:\n{show(HEADER)}\nbut it is:\n{show(lines[0])}",
        see=STEPS,
    )
    expect(
        len(lines) > 1 and lines[1] == DASHES,
        "The second line of the table should be 63 dashes, \"-\" * 63, but it is:\n"
        f"{show(lines[1] if len(lines) > 1 else '(missing)')}"
        + (f"\n({len(lines[1])} characters)" if len(lines) > 1 else ""),
        see=STEPS,
    )
    rows = lines[2:]
    wanted = [row_for(c) for c in contacts]
    if len(contacts) > 1 and rows == wanted[:1]:
        fail(f"{what} only has a row for the first contact: the function stopped after one pass "
             "of the loop. Is your return indented inside the loop? It belongs after the loop, "
             "lined up with for.", see=STEPS)
    if len(contacts) > 1 and rows == wanted[-1:]:
        fail(f"{what} only has a row for the LAST contact. Is lines = [...] indented inside the "
             "loop? Then the list starts again for every contact. Move it above the for, lined "
             "up with it, so it runs once.", see=STEPS)
    expect(
        len(rows) == len(wanted),
        f"{what} should have {len(wanted) + 2} lines (the header, the dashes, and one row per "
        f"contact), but it has {len(lines)}:\n{show(got)}",
        see=STEPS,
    )
    for number, (row, want) in enumerate(zip(rows, wanted), start=3):
        expect(
            row == want,
            f"Line {number} of the table should be:\n{show(want)}\nbut it is:\n{show(row)}",
            see=STEPS,
        )
    return got


def test_format_table_one_row_per_contact():
    """format_table() shows a header, dashes and one row per contact"""
    format_table = get_function(module_ready(), "format_table")
    checked_table(format_table, [ADA, GRACE])
    checked_table(format_table, [GRACE, KATHERINE, ADA])


def test_format_table_with_no_contacts():
    """format_table([]) shows just the header and the dashes"""
    format_table = get_function(module_ready(), "format_table")
    checked_table(format_table, [ADA, GRACE])  # a return inside the loop is explained here first
    checked_table(format_table, [])


def test_format_table_uses_format_row():
    """format_table() uses format_row()"""
    module = module_ready()
    format_table = get_function(module, "format_table")
    checked_table(format_table, [ADA, GRACE])  # a wrong table shows as "same problem as above"
    module.format_row = lambda name, email, phone: f"ROW({name})"
    got = run(format_table, [ADA, GRACE], label="format_table() with 2 contacts (ADA, GRACE)")
    expect(
        isinstance(got, str) and "ROW(Ada Lovelace)" in got,
        "format_table() makes the right table, but doesn't call your format_row() function for "
        "the rows. Use format_row(contact[\"name\"], contact[\"email\"], contact[\"phone\"]) "
        "instead of repeating the f-string.",
        see=STEPS,
    )
