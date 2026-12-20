"""Clean and deduplicate"""

import copy

from _checks import (DUPLICATES, LEAKAGE, ON_THEIR_OWN, REASONS, TASK2, counts, held_out_rows, pair, raw_rows,
                     ref_clean, ref_drop_reason, ref_normalise, ref_reasons, run, short, solution)

from course.testing import expect, fail

NORMALISE = [
    "  What IS a   Tuple?? ",
    "Don't stage it!",
    "git reset --hard HEAD~1",
    "What does a green check mark (✓) mean?",
    "Where does\tthe @ go?",
    "Is my_var or snake_case better?",
    "",
]

ROW = {"id": "t1", "question": "How do I undo my last commit?", "lesson": "git-undo"}
DROP = [
    ({"question": "", "lesson": "git-undo"}, "an empty question"),
    ({"question": "what is git", "lesson": "git-commits"}, "a question of 3 words"),
    ({"question": "<p>hi</p>", "lesson": "git-commits"}, "a 1-word question with HTML in it"),
    ({"question": "help", "lesson": "Git-Undo"}, "a 1-word question and a label in capitals"),
    ({"question": "How do I undo a commit?", "lesson": "git-undo "}, "a label with a space after it"),
    ({"question": "How do I undo a commit?", "lesson": None}, "no label (None)"),
    ({"question": "How do I undo a commit?", "lesson": "Git-Undo"}, "a label in capitals"),
    ({"question": "<p>How do I undo a commit?</p>", "lesson": "git-undo"}, "HTML tags"),
    ({"question": "How do I **undo** a commit?", "lesson": "git-undo"}, "Markdown bold"),
    ({"question": "How do I undo a commit &amp; keep it?", "lesson": "git-undo"}, "an HTML entity"),
    ({"question": "Email me at sam@example.com: how do I undo a commit?", "lesson": "git-undo"},
     "an email address"),
    ({"question": "How do I undo a commit? Call +44 7700 900123", "lesson": "git-undo"},
     "a phone number"),
    ({"question": "<b>Mail</b> sam@example.com how to undo", "lesson": "git-undo"},
     "HTML and an email address"),
    ({"question": "<p>How do I undo a commit?</p>", "lesson": "Git-Undo"},
     "HTML tags and a label in capitals"),
]
FINE = [
    "What is a tuple?",
    "What does the HEAD@{5} notation mean in the reflog?",
    "What are those weird symbols like <<<<<<< HEAD in my file?",
    "what does a line starting with >>> mean",
    "What does price_with_tax(1000) return according to the spec?",
    "How can I quickly create a .gitignore file containing *.tmp from the terminal?",
    "What does a green check mark (✓) mean when running course check?",
]

HELD_OUT = [{"id": "h1", "question": "What is a merge conflict?", "lesson": "git-conflicts",
             "split": "held_out"}]
SMALL = [
    {"id": "a1", "question": "How do I make a new branch?", "lesson": "git-branches"},
    {"id": "a2", "question": "How do I make a new branch?", "lesson": "git-branches"},
    {"id": "a3", "question": "how do i make a NEW branch", "lesson": "git-branches"},
    {"id": "a4", "question": "what is a merge conflict", "lesson": "git-conflicts"},
    {"id": "a5", "question": "What is a merge conflict?", "lesson": "git-conflicts"},
    {"id": "a6", "question": "Why does my test fail?", "lesson": "python-testing"},
    {"id": "a7", "question": "Why does my test fail?", "lesson": "testing"},
    {"id": "a8", "question": "Why  does my test   fail?", "lesson": "python-testing"},
    {"id": "a9", "question": "help", "lesson": "python-testing"},
    {"id": "a10", "question": "What is a KeyError in a dictionary?", "lesson": "python-dicts"},
]


def test_normalise():
    """normalise() lower-cases, removes punctuation and makes every run of spaces one space"""
    s = solution()
    for text in NORMALISE:
        got = run(s, "normalise", text, task="Task 2", see=TASK2)
        want = ref_normalise(text)
        if got == want:
            continue
        if not isinstance(got, str):
            fail(f"normalise({text!r}) should give back a string, but gave back {short(got)}.",
                 see=DUPLICATES)
        if got == " ".join(text.lower().split()):
            fail(f"normalise({text!r}) gave {got!r}: the punctuation is still there. Keep only "
                 "the characters where `ch.isalnum() or ch.isspace()` is True.", see=DUPLICATES)
        if " ".join(got.split()) == want:
            fail(f"normalise({text!r}) gave {got!r}, with spaces left at the ends or two in a "
                 f"row. Finish with `\" \".join(text.split())`: it gives {want!r}.", see=DUPLICATES)
        if "_" in got and got.replace("_", "") == want:
            fail(f"normalise({text!r}) gave {got!r}, but should give {want!r}: the underscore "
                 "`_` isn't a letter or a digit, so it goes too. (A regex `\\w` counts `_` as a "
                 "word character: use `ch.isalnum() or ch.isspace()`.)", see=DUPLICATES)
        if got.replace(" ", "") == want.replace(" ", ""):
            fail(f"normalise({text!r}) gave {got!r}, but should give {want!r}. Remove each "
                 "punctuation character: don't put a space in its place (\"Don't\" becomes "
                 "\"dont\", not \"don t\").", see=DUPLICATES)
        fail(f"normalise({text!r}) gave {got!r}, but should give {want!r}: lower case, only "
             "letters, digits and spaces, single spaces.", see=DUPLICATES)


def test_drop_reason():
    """drop_reason() finds short questions, unknown labels, markup and personal data, in that order"""
    s = solution()
    for row, what in DROP:
        got = run(s, "drop_reason", dict(ROW, **row), task="Task 2", see=TASK2)
        want = ref_drop_reason(dict(ROW, **row))
        if got != want:
            order = (" A row can have two problems: give the first that applies, in the order "
                     f"{', '.join(REASONS[:4])}." if got in REASONS[:4] else "")
            fail(f"drop_reason() gave {got!r} for a row with {what}, {short(row['question'])} "
                 f"labelled {row['lesson']!r}, but it should give {want!r}.{order}",
                 see=ON_THEIR_OWN)
    for question in FINE:
        row = dict(ROW, question=question)
        got = run(s, "drop_reason", row, task="Task 2", see=TASK2)
        if got is not None:
            hint = (" A question of exactly MIN_WORDS words is long enough: drop it only when "
                    "`len(question.split()) < MIN_WORDS`." if got == "too_short" else
                    " Use the starter's MARKUP and PERSONAL patterns, with .search(question): "
                    "Git's <<<<<<< markers, Python's >>> and HEAD@{5} are real questions."
                    if got in ("markup", "personal_data") else "")
            fail(f"drop_reason() gave {got!r} for {question!r}, which is a good question and "
                 f"should give None.{hint}", see=ON_THEIR_OWN)


def check_clean(s, rows, held_out, label):
    original = copy.deepcopy(rows)
    call = f"clean({label}, held_out)"
    got = run(s, "clean", rows, held_out, task="Task 2", see=TASK2)
    kept, dropped = pair(got, "clean", call, TASK2)
    dropped = counts(dropped, call, TASK2)
    expect(rows == original, f"{call} changed the rows it was given. Build a new list of the "
           "rows you keep, and leave the caller's list as it is.", see=TASK2)
    want_kept, want_dropped = ref_clean(rows, held_out)
    reasons = ref_reasons(rows, held_out)
    if not isinstance(kept, list):
        fail(f"{call}'s first value should be the list of rows kept, but it was {short(kept)}.",
             see=TASK2)
    if dropped == want_dropped and kept != want_kept:
        fail(f"{call} counted every reason right, but kept other rows: of each group of "
             "duplicates, keep the FIRST row, in file order, and keep each row exactly as it was "
             "(the whole dictionary, not its normalised question).", see=DUPLICATES)
    for reason in ("exact_duplicate", "normalised_duplicate"):
        if dropped.get(reason, 0) != want_dropped.get(reason, 0):
            other = ("normalised_duplicate" if reason == "exact_duplicate" else "exact_duplicate")
            if dropped.get(reason, 0) + dropped.get(other, 0) == (
                    want_dropped.get(reason, 0) + want_dropped.get(other, 0)):
                fail(f"{call} found the right number of duplicates, but split them wrongly between "
                     "exact_duplicate and normalised_duplicate. Look for an exact copy first "
                     "(the very same question as one already kept), and only then for the same "
                     "normalised text.", see=DUPLICATES)
    if dropped.get("held_out", 0) != want_dropped.get("held_out", 0):
        fail(f"{call} dropped {dropped.get('held_out', 0)} row(s) as held_out, but "
             f"{want_dropped.get('held_out', 0)} of these rows copy a held-out question, once "
             "normalised. Make a set of the held-out questions' normalised text, and check each "
             "row's normalised question against it BEFORE looking for duplicates: a copy of a "
             "test question is leakage, even the first time it appears.", see=LEAKAGE)
    if dropped != want_dropped:
        wrong = [r for r in REASONS if dropped.get(r, 0) != want_dropped.get(r, 0)]
        extra = sorted(set(dropped) - set(REASONS))
        fail(f"{call} counted {dropped}, but it should count {want_dropped}. "
             + (f"Use only the reasons in REASONS, not {extra}. " if extra else
                f"Look at {wrong[0] if wrong else 'the counts'}. ")
             + "Drop each row for one reason only: its drop_reason() first, then held_out, then "
             "exact_duplicate, then normalised_duplicate, and only rows you KEEP count as seen.",
             see=TASK2)
    expect(kept == want_kept,
           f"{call} kept {len(kept)} rows, but should keep {len(want_kept)}. Keep every row "
           "that has no reason to drop, in order.", see=TASK2)
    return reasons


def test_clean_small():
    """clean() drops each kind of bad row and counts it, keeping the first of each duplicate"""
    s = solution()
    check_clean(s, SMALL, HELD_OUT, "10 rows")


def test_clean_raw():
    """clean() turns the 593 rows of raw.jsonl into 348 good ones"""
    s = solution()
    check_clean(s, raw_rows(), held_out_rows(), "raw rows")
