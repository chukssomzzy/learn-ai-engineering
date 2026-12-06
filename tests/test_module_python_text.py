"""python-text: the module's checks, driven through the CLI.

Each mistake variant keeps every other function correct (via python_text.write),
so the check for the mistaken task is the one that fails and explains itself.
"""

import ast
import re

import pytest
from helpers import ROOT, course, start
from solutions import python_text
from solutions.python_text import FUNCTIONS

MODULE = ROOT / "modules/python-text"

CLEAN = FUNCTIONS["clean_name"]
PARSE = FUNCTIONS["parse_line"]
ROW = FUNCTIONS["format_row"]
TABLE = FUNCTIONS["format_table"]
VALID = FUNCTIONS["valid_email"]
ALL = FUNCTIONS["parse_all"]
DUPS = FUNCTIONS["find_duplicates"]
DIGITS = FUNCTIONS["phone_digits"]


def check(learner):
    return course(learner, "check", "python-text")


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", (MODULE / "lesson.md").read_text(), re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 6
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"


def test_starter_functions_match_the_reference():
    starter = ast.parse((MODULE / "starter/solution.py").read_text())
    names = [n.name for n in starter.body if isinstance(n, ast.FunctionDef)]
    assert names == list(FUNCTIONS)


def test_unwritten_functions_are_explained(learner):
    start(learner, "python-text")
    r = check(learner)
    assert r.returncode == 1 and "isn't written yet" in r.stdout
    assert "Task 1: Tidy up a name" in r.stdout


def test_reference_solution_passes_every_task(learner):
    start(learner, "python-text")
    python_text.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout and "Task 6 (optional): Keep only the phone digits" in r.stdout


def test_optional_tasks_do_not_block_completion(learner):
    start(learner, "python-text")
    python_text.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "4/4 tasks done" in r.stdout
    assert "✗ Task 5 (optional)" in r.stdout and "find_duplicates() isn't written yet" in r.stdout


def test_wrong_required_task_blocks_completion(learner):
    start(learner, "python-text")
    python_text.break_it(learner)
    r = check(learner)
    assert r.returncode == 1 and "the spaces at both ends are still there" in r.stdout


def test_the_lesson_sample_gives_the_lesson_answer():
    """The lesson promises skipped == [4, 5] and a 3-contact table for SAMPLE."""
    namespace = {}
    exec(python_text.SOLUTION, namespace)  # noqa: S102 - our own reference code
    contacts, skipped = namespace["parse_all"](namespace["SAMPLE"])
    assert skipped == [4, 5] and len(contacts) == 3
    assert namespace["format_table"](contacts) in (MODULE / "lesson.md").read_text()


def fn(name, body):
    return f"\ndef {name}:\n" + "".join(f"    {line}\n" for line in body.strip("\n").split("\n"))


MISTAKES = {
    # Task 1
    "clean_no_strip": (
        dict(clean_name=fn("clean_name(raw)", "return raw.title()")),
        "Remove them with strip()",
        "calls strip()",
    ),
    "clean_strip_not_kept": (
        dict(clean_name=fn("clean_name(raw)", "raw.strip()\nreturn raw.title()")),
        "strip() gives back a NEW string",
    ),
    "clean_lstrip": (
        dict(clean_name=CLEAN.replace(".strip()", ".lstrip()")),
        "still has spaces at the END",
    ),
    "clean_rstrip": (
        dict(clean_name=CLEAN.replace(".strip()", ".rstrip()")),
        "still has spaces at the START",
    ),
    "clean_strip_spaces_only": (
        dict(clean_name=CLEAN.replace(".strip()", '.strip(" ")')),
        "the tab (\\t) or newline (\\n)",
    ),
    "clean_capitalize": (
        dict(clean_name=CLEAN.replace(".title()", ".capitalize()")),
        "capitalize() only gives the FIRST word",
    ),
    "clean_upper": (
        dict(clean_name=CLEAN.replace(".title()", ".upper()")),
        "upper() makes every letter a capital",
    ),
    "clean_title_not_kept": (
        dict(clean_name=fn("clean_name(raw)", "name = raw.strip()\nname.title()\nreturn name")),
        "title() gives back a NEW string",
    ),
    "clean_print": (
        dict(clean_name=fn("clean_name(raw)", "print(raw.strip().title())")),
        "gave back None",
    ),
    # Task 2
    "parse_split_no_separator": (
        dict(parse_line=PARSE.replace('line.split(",")', "line.split()")),
        "split at the spaces, not at the commas",
    ),
    "parse_split_comma_space": (
        dict(parse_line=PARSE.replace('line.split(",")', 'line.split(", ")')),
        "Not split(\", \")",
    ),
    "parse_strip_the_list": (
        dict(parse_line=PARSE.replace('line.split(",")', 'line.split(",").strip()')),
        "a list doesn't have string methods",
    ),
    "parse_no_strip_email": (
        dict(parse_line=PARSE.replace("parts[1].strip().lower()", "parts[1].lower()")),
        "the email is ' grace@navy.mil': it still has spaces at the START",
    ),
    "parse_no_strip_phone": (
        dict(parse_line=PARSE.replace("parts[2].strip()", "parts[2]")),
        "the phone is ' 555-0100': it still has spaces at the START",
    ),
    "parse_phone_spaces_removed": (
        dict(parse_line=PARSE.replace("parts[2].strip()", 'parts[2].replace(" ", "")')),
        "the spaces inside it were removed too",
    ),
    "parse_no_lower": (
        dict(parse_line=PARSE.replace("parts[1].strip().lower()", "parts[1].strip()")),
        "it should be all small letters",
    ),
    "parse_name_not_cleaned": (
        dict(parse_line=PARSE.replace("clean_name(parts[0])", "parts[0].strip()")),
        "Tidy it with your function from Task 1",
    ),
    "parse_name_title_only": (
        dict(parse_line=PARSE.replace("clean_name(parts[0])", "parts[0].title()")),
        "Tidy the name with your function from Task 1",
    ),
    "parse_repeats_clean_name": (
        dict(parse_line=PARSE.replace("clean_name(parts[0])", "parts[0].strip().title()")),
        "doesn't call your clean_name() function",
    ),
    "parse_returns_tuple": (
        dict(parse_line=PARSE.replace('return {"name": name, "email": email, "phone": phone}',
                                      "return name, email, phone")),
        "it should give back a dictionary",
    ),
    "parse_wrong_keys": (
        dict(parse_line=PARSE.replace('"name": name', '"Name": name')),
        "the keys should be exactly",
    ),
    "parse_line_misspelled": (
        dict(parse_line=PARSE.replace("def parse_line(", "def parse_lines(")),
        "Check the spelling",
    ),
    "parse_all_indented": (  # the def is indented, so it's part of valid_email
        dict(parse_all=ALL.replace("\n", "\n    ").rstrip() + "\n"),
        "it's indented",
    ),
    "table_misspelled": (
        dict(format_table=TABLE.replace("def format_table(", "def format_tabel(")),
        "Check the spelling",
    ),
    "parse_before_clean_name_written": (
        dict(clean_name=fn("clean_name(raw)", "raise NotImplementedError")),
        "clean_name() isn't written yet",
    ),
    # Task 3
    "row_missing_f": (
        dict(format_row=ROW.replace('f"{name', '"{name')),
        "Put an f right before",
    ),
    "row_name_too_narrow": (
        dict(format_row=ROW.replace("<20", "<19")),
        "the email starts after 20 characters",
    ),
    "row_no_space_between": (
        dict(format_row=ROW.replace("{name:<20} {email", "{name:<20}{email")),
        "there's no space between the name column",
    ),
    "row_name_too_wide": (
        dict(format_row=ROW.replace("<20", "<21")),
        "the email starts after 22 characters",
    ),
    "row_phone_left_aligned": (
        dict(format_row=ROW.replace(">16", "<16")),
        "the phone should be RIGHT-aligned",
    ),
    "row_name_right_aligned": (
        dict(format_row=ROW.replace("<20", ">20")),
        "the name should be LEFT-aligned",
    ),
    "row_email_off_by_one": (
        dict(format_row=ROW.replace("<25", "<24")),
        "which is 62 characters long",
    ),
    "table_join_on_list": (
        dict(format_table=TABLE.replace('"\\n".join(lines)', 'lines.join("\\n")')),
        "join belongs to the separator string",
    ),
    "table_join_nothing": (
        dict(format_table=TABLE.replace('"\\n".join(lines)', '"".join(lines)')),
        "is all on one line",
    ),
    "table_trailing_newline": (
        dict(format_table=fn("format_table(contacts)", '''
table = format_row("Name", "Email", "Phone") + "\\n" + "-" * 63 + "\\n"
for contact in contacts:
    table = table + format_row(contact["name"], contact["email"], contact["phone"]) + "\\n"
return table''')),
        "ends with a newline after the last row",
    ),
    "table_returns_list": (
        dict(format_table=TABLE.replace('return "\\n".join(lines)', "return lines")),
        "gave back a list of lines",
    ),
    "table_print": (
        dict(format_table=TABLE.replace('return "\\n".join(lines)', 'print("\\n".join(lines))')),
        "Return the table",
    ),
    "table_short_dashes": (
        dict(format_table=TABLE.replace('"-" * 63', '"-" * 62')),
        "should be 63 dashes",
    ),
    "table_no_header": (
        dict(format_table=TABLE.replace('format_row("Name", "Email", "Phone"), ', "")),
        "The first line of the table should be the header",
    ),
    "table_return_in_loop": (
        dict(format_table=TABLE.replace('    return "\\n".join(lines)', '        return "\\n".join(lines)')),
        "Is your return indented inside the loop?",
    ),
    "table_reset_in_loop": (
        dict(format_table=fn("format_table(contacts)", '''
for contact in contacts:
    lines = [format_row("Name", "Email", "Phone"), "-" * 63]
    lines.append(format_row(contact["name"], contact["email"], contact["phone"]))
return "\\n".join(lines)''')),
        "only has a row for the LAST contact",
        "Is your return",
    ),
    "table_add_on_list": (  # a list crash that has nothing to do with split()
        dict(format_table=TABLE.replace("lines.append(", "lines.add(")),
        "'list' object has no attribute 'add'",
        "split() gives back a LIST",
    ),
    "table_repeats_the_f_string": (
        dict(format_table=TABLE.replace(
            'format_row(contact["name"], contact["email"], contact["phone"])',
            'f"{contact[\'name\']:<20} {contact[\'email\']:<25} {contact[\'phone\']:>16}"')),
        "doesn't call your format_row() function",
    ),
    # Task 4
    "valid_at_in_not_count": (
        dict(valid_email=fn("valid_email(email)", '''
if "@" not in email or " " in email:
    return False
at = email.find("@")
before = email[:at]
after = email[at + 1:]
return before != "" and "." in after and not after.startswith(".") and not after.endswith(".")''')),
        "should return False, because it has two @",
    ),
    "valid_dot_anywhere": (
        dict(valid_email=VALID.replace('"." in after', '"." in email')),
        "its only dot is BEFORE the @",
    ),
    "valid_no_space_rule": (
        dict(valid_email=VALID.replace(' or " " in email', "")),
        "because it has a space",
    ),
    "valid_unpack_first": (
        dict(valid_email=fn("valid_email(email)", '''
before, after = email.split("@")
if email.count("@") != 1 or " " in email:
    return False
return before != "" and "." in after and not after.startswith(".") and not after.endswith(".")''')),
        "BEFORE you split",
    ),
    "valid_one_dot_only": (
        dict(valid_email=VALID.replace('"." in after', 'after.count(".") == 1')),
        "Dots before the @ are allowed, and so is more than one dot",
    ),
    "valid_no_final_return": (
        dict(valid_email=fn("valid_email(email)", '''
if email.count("@") != 1 or " " in email:
    return False
before, after = email.split("@")
if before != "" and "." in after and not after.startswith(".") and not after.endswith("."):
    return True''')),
        "gave back None",
    ),
    "all_zero_based": (
        dict(parse_all=ALL.replace(", start=1", "")),
        "they count from 0",
    ),
    "all_blank_reported": (
        dict(parse_all=ALL.replace("            continue", "            skipped.append(number)")),
        "Blank lines should be ignored, not reported",
    ),
    "all_blank_not_stripped": (
        dict(parse_all=ALL.replace('line.strip() == ""', 'line == ""')),
        "Compare the STRIPPED line",
    ),
    "all_numbers_skip_blanks": (
        dict(parse_all=fn("parse_all(text)", '''
contacts = []
skipped = []
number = 0
for line in text.splitlines():
    if line.strip() == "":
        continue
    number = number + 1
    if line.count(",") != 2:
        skipped.append(number)
    else:
        contact = parse_line(line)
        if valid_email(contact["email"]):
            contacts.append(contact)
        else:
            skipped.append(number)
return contacts, skipped''')),
        "skip blank lines inside the loop, so they still use up their number",
    ),
    "all_no_field_count": (
        dict(parse_all=ALL.replace('line.count(",") != 2', "False")),
        "parse_all() called parse_line() on a line that doesn't have 3 fields",
    ),
    "all_field_count_only_too_few": (
        dict(parse_all=ALL.replace('line.count(",") != 2', 'line.count(",") < 2')),
        "Line 8 has 4 fields",
    ),
    "all_no_email_check": (
        dict(parse_all=ALL.replace('if valid_email(contact["email"]):', "if True:")),
        "kept Linus Torvalds",
    ),
    "all_returns_only_contacts": (
        dict(parse_all=ALL.replace("return contacts, skipped", "return contacts")),
        "gave back only the list of contacts",
    ),
    "all_returns_swapped": (
        dict(parse_all=ALL.replace("return contacts, skipped", "return skipped, contacts")),
        "the wrong way round",
    ),
    "all_return_in_loop": (
        dict(parse_all=ALL.replace("    return contacts, skipped", "        return contacts, skipped")),
        "Is your return indented inside the loop?",
    ),
    "all_reset_in_loop": (
        dict(parse_all=ALL.replace(
            "    contacts = []\n    skipped = []\n    for number, line in enumerate(text.splitlines(), start=1):\n",
            "    for number, line in enumerate(text.splitlines(), start=1):\n        contacts = []\n        skipped = []\n")),
        "Are contacts = [] and skipped = [] indented inside the loop?",
    ),
    "all_repeats_email_rules": (
        dict(parse_all=ALL.replace('valid_email(contact["email"])', '"." in contact["email"] and " " not in contact["email"]')),
        "doesn't call your valid_email() function",
    ),
    "all_before_valid_email_written": (
        dict(valid_email=fn("valid_email(email)", "raise NotImplementedError")),
        "valid_email() isn't written yet",
    ),
}


def not_shown(wrong):
    return (wrong,) if isinstance(wrong, str) else wrong


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(learner, name):
    replace, message, *wrong = MISTAKES[name]
    start(learner, "python-text")
    python_text.write(learner, **replace)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert message in r.stdout, r.stdout
    for w in not_shown(wrong[0]) if wrong else ():
        assert w not in r.stdout, r.stdout


def test_valid_email_gets_its_tick_before_parse_all_is_written(learner):
    start(learner, "python-text")
    python_text.write(learner, parse_all=fn("parse_all(text)", "raise NotImplementedError"))
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "✓ valid_email() accepts good emails" in r.stdout
    assert "✓ valid_email() rejects broken emails" in r.stdout
    assert "parse_all() isn't written yet" in r.stdout


@pytest.mark.parametrize("code", [
    # Other correct ways to write the functions must pass too.
    dict(clean_name=fn("clean_name(raw)", 'words = raw.split()\nreturn " ".join(w.capitalize() for w in words)')),
    dict(parse_line=fn("parse_line(line)", '''
name, email, phone = line.split(",")
return {"name": clean_name(name), "email": email.lower().strip(), "phone": phone.strip()}''')),
    dict(format_table=fn("format_table(contacts)", '''
table = format_row("Name", "Email", "Phone") + "\\n" + "-" * 63
for contact in contacts:
    table = table + "\\n" + format_row(contact["name"], contact["email"], contact["phone"])
return table''')),
    dict(valid_email=fn("valid_email(email)", '''
if email.count("@") != 1:
    return False
if " " in email:
    return False
at = email.find("@")
after = email[at + 1:]
if at == 0:
    return False
if "." not in after:
    return False
if after.startswith(".") or after.endswith("."):
    return False
return True''')),
    dict(parse_all=fn("parse_all(text)", '''
contacts = []
skipped = []
number = 0
for line in text.splitlines():
    number = number + 1
    if line.strip() != "":
        if len(line.split(",")) == 3 and valid_email(parse_line(line)["email"]):
            contacts.append(parse_line(line))
        else:
            skipped.append(number)
return contacts, skipped''')),
    dict(find_duplicates=fn("find_duplicates(contacts)", '''
counts = {}
for contact in contacts:
    counts[contact["email"]] = counts.get(contact["email"], 0) + 1
return sorted([email for email in counts if counts[email] > 1])''')),
    dict(phone_digits=fn("phone_digits(phone)", '''
result = ""
for ch in phone:
    if ch.isdigit():
        result = result + ch
return result''')),
], ids=["clean_name", "parse_line", "format_table", "valid_email", "parse_all", "find_duplicates", "phone_digits"])
def test_other_correct_solutions_pass(learner, code):
    start(learner, "python-text")
    python_text.write(learner, **code)
    r = check(learner)
    assert r.returncode == 0 and "✗" not in r.stdout, r.stdout


OPTIONAL_MISTAKES = {
    "dups_listed_repeatedly": (
        DUPS.replace("duplicates = set()", "duplicates = []").replace("duplicates.add(email)", "duplicates.append(email)"),
        "an email is listed more than once"),
    "dups_every_email": (
        DUPS.replace("        if email in seen:\n            duplicates.add(email)\n        else:\n            seen.add(email)",
                     "        duplicates.add(email)"),
        "every email, not just the ones"),
    "dups_not_sorted": (
        DUPS.replace("return sorted(duplicates)", "return sorted(duplicates, reverse=True)"),
        "not sorted A to Z"),
    "dups_returns_set": (DUPS.replace("return sorted(duplicates)", "return duplicates"), "Return a sorted list"),
    "dups_list_add": (
        DUPS.replace("seen = set()", "seen = []").replace("duplicates = set()", "duplicates = []"),
        "[] makes an empty LIST, and a list has append(), not add()",
        "split() gives back a LIST"),
    "dups_dict_add": (
        DUPS.replace("seen = set()", "seen = {}").replace("duplicates = set()", "duplicates = {}"),
        "{} makes an empty DICTIONARY, not an empty set",
        "Try the same call yourself"),
    "dups_in_repeat_order": (  # no sorted(): the emails come back in the order they repeat
        fn("find_duplicates(contacts)", '''
seen = []
duplicates = []
for contact in contacts:
    email = contact["email"]
    if email in seen and email not in duplicates:
        duplicates.append(email)
    seen.append(email)
return duplicates'''),
        "not sorted A to Z"),
    "dups_list_of_set": (  # passes or fails with the hash seed unless the check looks for a sort
        DUPS.replace("return sorted(duplicates)", "return list(duplicates)"),
        "Return sorted(duplicates)"),
    "digits_keeps_symbols": (
        DIGITS.replace("if ch.isdigit():", 'if ch != " ":'),
        "+, (, ) and - must go too"),
    "digits_isalnum": (DIGITS.replace("ch.isdigit()", "ch.isalnum()"), "it still has letters in it"),
    "digits_replace_chain": (
        fn("phone_digits(phone)", '''
for symbol in ["+", " ", "-", "(", ")"]:
    phone = phone.replace(symbol, "")
return phone'''),
        "dots and slashes must go too"),
    "digits_list": (DIGITS.replace('return "".join(kept)', "return kept"), "a list. Join the kept characters"),
    "digits_space_join": (DIGITS.replace('return "".join(kept)', 'return " ".join(kept)'), "spaces between the digits"),
    "digits_int": (DIGITS.replace('return "".join(kept)', 'return int("".join(kept) or 0)'), "Keep it a string"),
    "digits_return_in_loop": (
        DIGITS.replace('    return "".join(kept)', '        return "".join(kept)'), "only one character (or none) was kept"),
}


@pytest.mark.parametrize("name", OPTIONAL_MISTAKES)
def test_optional_task_mistakes_are_explained_without_failing_the_module(learner, name):
    code, message, *wrong = OPTIONAL_MISTAKES[name]
    func = "find_duplicates" if name.startswith("dups") else "phone_digits"
    start(learner, "python-text")
    python_text.write(learner, **{func: code})
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert message in r.stdout, r.stdout
    assert f"✗ Task {5 if func == 'find_duplicates' else 6} (optional)" in r.stdout, r.stdout
    for w in wrong:
        assert w not in r.stdout, r.stdout


def test_unsorted_set_that_comes_out_sorted_by_luck_is_still_caught(learner, monkeypatch):
    """With this hash seed, list(duplicates) happens to come out A to Z for every check's data."""
    monkeypatch.setenv("PYTHONHASHSEED", "125")
    start(learner, "python-text")
    python_text.write(learner, find_duplicates=DUPS.replace("return sorted(duplicates)", "return list(duplicates)"))
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "only came out A to Z by luck" in r.stdout, r.stdout
