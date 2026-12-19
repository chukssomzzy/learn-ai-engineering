"""Split them"""

import copy

from _checks import (LEAKAGE, SPLITS, TASK3, get_function, held_out_rows, pair, raw_rows, ref_clean, ref_split, run, short,
                     solution)

from course.testing import expect, fail


def ids(rows):
    return [row["id"] for row in rows]


def small_rows():
    """Three lessons of 7, 10 and 13 rows, mixed up the way a file would be."""
    rows = []
    for n in range(30):
        lesson = ("python-errors", "git-undo", "python-dicts")[n % 3 if n < 21 else 2 - (n % 2)]
        rows.append({"id": f"s{n:02d}", "question": f"Question number {n} about {lesson}?",
                     "lesson": lesson})
    return rows


def check_split(s, rows, label, **kwargs):
    original = copy.deepcopy(rows)
    shown = ", ".join(f"{k}={v}" for k, v in kwargs.items())
    call = f"split({label}{', ' + shown if shown else ''})"
    train, validation = pair(run(s, "split", rows, task="Task 3", see=TASK3, **kwargs),
                             "split", call, TASK3)
    if not (isinstance(train, list) and isinstance(validation, list)):
        fail(f"{call} should give back two lists, (train, validation), but gave back "
             f"{short(train)} and {short(validation)}.", see=SPLITS)
    expect(rows == original, f"{call} changed the list it was given. Shuffle a new list for each "
           "lesson, `group = [row for row in rows if row[\"lesson\"] == lesson]`, never `rows` "
           "itself.", see=SPLITS)
    want_train, want_validation = ref_split(original, **kwargs)
    expect(sorted(ids(train) + ids(validation)) == sorted(ids(original)),
           f"{call}: train and validation together should hold every row exactly once, but they "
           f"hold {len(train)} + {len(validation)} rows for {len(original)}.", see=SPLITS)
    lessons = sorted({row["lesson"] for row in original})
    per_lesson = {lesson: sum(r["lesson"] == lesson for r in validation) for lesson in lessons}
    want_per_lesson = {lesson: sum(r["lesson"] == lesson for r in want_validation)
                       for lesson in lessons}
    if per_lesson != want_per_lesson:
        fail(f"{call} put {per_lesson} rows of each lesson in validation, but it should put "
             f"{want_per_lesson}: round(len(group) * validation_share) of EACH lesson's rows "
             "(that's what stratified means). Use the parameter validation_share, not a number.",
             see=SPLITS)
    if ids(validation) != ids(want_validation):
        firsts = [row["lesson"] for row in validation[:1]]
        hint = ("Go through the lessons in sorted order, `sorted({row[\"lesson\"] for row in "
                "rows})`. " if firsts and firsts[0] != lessons[0] else "")
        fail(f"{call} picked other rows for validation: {', '.join(ids(validation)[:4])}... where "
             f"the seed gives {', '.join(ids(want_validation)[:4])}... {hint}Make ONE random "
             "generator from the seed parameter, `rng = random.Random(seed)`, before the loop, "
             "and shuffle each lesson's group with it. A new generator for each lesson, or "
             "plain random.shuffle(), gives other rows.", see=SPLITS)
    expect(ids(train) == ids(want_train),
           f"{call}'s train set should be the rest of each lesson's shuffled rows, lesson by "
           f"lesson: {', '.join(ids(want_train)[:4])}...", see=SPLITS)


def test_split_small():
    """split() takes the same share of each lesson for validation, the same every time"""
    s = solution()
    check_split(s, small_rows(), "30 rows")
    check_split(s, small_rows(), "30 rows", seed=7, validation_share=0.25)


def test_split_the_clean_rows():
    """split() gives 316 train rows and 32 validation rows from the 348 clean ones"""
    s = solution()
    kept, _ = ref_clean(raw_rows(), held_out_rows())
    check_split(s, kept, "clean rows")


LEAKY_EXACT = {"id": "x1", "question": "What is a merge conflict?", "lesson": "git-conflicts"}
LEAKY_NORMALISED = {"id": "x2", "question": "  WHAT is a merge   conflict", "lesson": "git-conflicts"}
OTHERS = [{"id": "h1", "question": "What is a merge conflict?", "lesson": "git-conflicts"},
          {"id": "h2", "question": "How do I read a traceback?", "lesson": "python-errors"}]
SAFE = [{"id": "x3", "question": "How do I start a merge?", "lesson": "git-branches"},
        {"id": "x4", "question": "What is a KeyError?", "lesson": "python-dicts"}]


def leak_call(s, rows, label):
    """None if check_leakage(rows, OTHERS) returned, or the exception it raised."""
    func = get_function(s, "check_leakage")
    try:
        got = func(rows, OTHERS)
    except NotImplementedError:
        fail("check_leakage() isn't written yet. Task 3 asks you to replace its "
             "`raise NotImplementedError` line with your code.", see=TASK3)
    except ValueError as err:
        return err
    except Exception as err:  # noqa: BLE001 - explained to the learner
        fail(f"check_leakage({label}, others) raised {type(err).__name__}: {err}. Raise "
             "ValueError for leakage, `raise ValueError(...)`, with a message that names a "
             "question; and for rows with no leakage, raise nothing.", see=LEAKAGE)
    if got is not None:
        fail(f"check_leakage({label}, others) gave back {short(got)}. It gives back nothing "
             "(None) when there's no leakage, and RAISES ValueError when there is, so a pipeline "
             "can't carry on by mistake.", see=LEAKAGE)
    return None


def test_check_leakage():
    """check_leakage() raises ValueError for a copy of another set's question, exact or normalised"""
    s = solution()
    expect(leak_call(s, SAFE, "two new questions") is None,
           "check_leakage() should do nothing for rows whose questions aren't in the other set.",
           see=LEAKAGE)
    for row, what in ((LEAKY_EXACT, "an exact copy"), (LEAKY_NORMALISED, "a normalised copy")):
        err = leak_call(s, SAFE + [row], f"rows with {what}")
        if err is None:
            fail(f"check_leakage() didn't raise for {what} of a question in the other set: "
                 f"{row['question']!r} is {OTHERS[0]['question']!r} once normalised. Compare "
                 "normalise(question) of each row with a set of the other rows' normalised "
                 "questions, and `raise ValueError(...)` if any is in it.", see=LEAKAGE)
        expect(row["question"] in str(err) or OTHERS[0]["question"] in str(err)
               or "merge conflict" in str(err).lower(),
               f"check_leakage() raised ValueError({str(err)!r}). Name a leaked question in the "
               "message, so whoever reads it can find the row: "
               "`raise ValueError(f\"leakage: {question!r} is in both sets\")`.", see=LEAKAGE)
    expect(leak_call(s, [], "no rows") is None,
           "check_leakage([], others) should do nothing: no rows, no leakage.", see=LEAKAGE)
