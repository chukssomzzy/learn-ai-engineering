"""Update an edited lesson in place"""

from _checks import (
    TASK5, TRANSACTIONS, call_learner, chunk_lesson, explain_crash, fill_reference,
    fresh_database, get_function, lessons, open_db, sample_chunks, search_module,
)

from course.testing import expect, fail

OPTIONAL = True

SLUG = "git-undo"
NEW = "One more thing: `git restore --staged <file>` takes a file back out of the staging area."


def edited_lesson() -> dict:
    """git-undo, edited: its first 40 paragraphs and one new one, so it has fewer chunks now."""
    lesson = dict(lessons()[SLUG])
    paragraphs = lesson["text"].split("\n\n")
    lesson["text"] = "\n\n".join(paragraphs[:40] + [NEW])
    return lesson


def rows_of_lesson(conn, slug):
    return conn.execute("SELECT id, text, embedding FROM chunks WHERE lesson = %s ORDER BY id",
                        (slug,)).fetchall()


def test_update_replaces_the_lessons_rows():
    """update_lesson() replaces one lesson's rows with its new chunks, and leaves the others alone"""
    from course.embeddings import embed

    module = search_module()
    update_lesson = get_function(module, "update_lesson")
    url = fresh_database("task5_update")
    old = sample_chunks()
    with open_db(url) as conn:
        fill_reference(conn, old)
    lesson = edited_lesson()
    new = chunk_lesson(lesson)
    what = "update_lesson(conn, lesson) (git-undo, edited)"
    with open_db(url) as conn:
        count, error, _ = call_learner(what, update_lesson, conn, dict(lesson))
    if error is not None and type(error).__name__ == "UniqueViolation":
        fail(f"{what} crashed with UniqueViolation: {str(error)[:200]}\nThe lesson's old rows are "
             "still there, so its ids are taken. Delete them first, in the same transaction: "
             "DELETE FROM chunks WHERE lesson = %s.", see=TRANSACTIONS)
    if error is not None:
        explain_crash(what, error, TASK5)
    with open_db(url) as conn:
        rows = rows_of_lesson(conn, SLUG)
        others = conn.execute("SELECT id FROM chunks WHERE lesson <> %s", (SLUG,)).fetchall()
    ids = {r[0] for r in rows}
    want = {c["id"] for c in new}
    stale = sorted(ids - want, key=lambda i: int(i.split("#")[1]))
    if stale:
        fail(f"After {what}, git-undo still has the old chunks {', '.join(stale[:4])}: the edited "
             f"lesson has only {len(new)} chunks now. Delete the lesson's old rows before you "
             "insert the new ones: DELETE FROM chunks WHERE lesson = %s.", see=TRANSACTIONS)
    if ids != want:
        fail(f"After {what}, git-undo has {len(ids)} rows, but its new chunks are {len(new)}. "
             "Chunk the edited lesson, chunk_lesson(lesson), and index every chunk.",
             see=TRANSACTIONS)
    others_want = {c["id"] for c in old if c["lesson"] != SLUG}
    if {r[0] for r in others} != others_want:
        fail(f"After {what}, the other lessons lost rows: {len(others)} left of "
             f"{len(others_want)}. Delete only this lesson's rows: "
             "DELETE FROM chunks WHERE lesson = %s, with lesson[\"slug\"].", see=TRANSACTIONS)
    texts = {r[0]: r for r in rows}
    last = new[-1]
    if texts[last["id"]][1] != last["text"]:
        fail(f"After {what}, {last['id']} still has the old text. Insert the NEW chunks, from "
             "chunk_lesson(lesson) with the lesson you were given.", see=TRANSACTIONS)
    vector = embed([last["text"]])[0]
    expect(float(texts[last["id"]][2].to_numpy() @ vector) > 0.999,
           f"After {what}, {last['id']} has its new text but an old embedding. Embed the new chunks "
           "(index_chunks does it).", see=TRANSACTIONS)
    expect(count == len(new),
           f"{what} gave back {count!r}, but the edited lesson has {len(new)} chunks. Give back "
           "how many: return len(chunks).", see=TASK5)


def test_a_failed_update_changes_nothing():
    """when inserting the new chunks fails, the lesson keeps its old rows: one transaction"""
    module = search_module()
    update_lesson = get_function(module, "update_lesson")
    url = fresh_database("task5_atomic")
    old = sample_chunks()
    with open_db(url) as conn:
        fill_reference(conn, old)
    broken = dict(edited_lesson(), title=None)  # title is NOT NULL: the inserts must fail
    what = "update_lesson(conn, lesson) (with a lesson whose title is None)"
    with open_db(url) as conn:
        _, error, _ = call_learner(what, update_lesson, conn, broken)
    with open_db(url) as conn:
        left = {r[0] for r in rows_of_lesson(conn, SLUG)}
    before = {c["id"] for c in old if c["lesson"] == SLUG}
    if left != before:
        happened = ("the old rows were deleted and the new ones were never inserted, so git-undo "
                    "has no chunks at all" if not left else
                    f"git-undo has {len(left)} rows now instead of its {len(before)} old ones")
        fail(f"{what} failed half-way: {happened}. Put the DELETE and the inserts in ONE "
             "transaction, so either both happen or neither does: with conn.transaction(): and "
             "both inside it.", see=TRANSACTIONS)
