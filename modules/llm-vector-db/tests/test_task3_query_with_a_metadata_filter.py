"""Query with a metadata filter"""

from _checks import (
    PLACEHOLDERS, TASK3, expect_results, expect_search_sql, open_db, rows_of, run_search,
    sample_database, search_module,
)

from course.testing import expect


def test_search_ranks_by_cosine_similarity():
    """search() gives the k chunks nearest to the query, most similar first, with their cosine similarity, ranked and limited in SQL"""
    module = search_module()
    with open_db(sample_database()) as conn:
        query = "How do I catch an error?"
        what, rows = run_search(module, conn, query, k=3)
        expect_results(module, what, rows, conn, query, 3, None, TASK3)
        expect_search_sql(what)
        query = "How do I undo a commit?"
        what, rows = run_search(module, conn, query)
        expect_results(module, what, rows, conn, query, 5, None, TASK3)
        expect_search_sql(what)


def test_search_filters_by_track():
    """search() with a track gives only chunks from that track, filtered in SQL"""
    module = search_module()
    with open_db(sample_database()) as conn:
        query = "How do I undo a commit?"
        for track in ("Python", "Git essentials"):
            what, rows = run_search(module, conn, query, k=4, track=track)
            expect_results(module, what, rows, conn, query, 4, track, TASK3)
            expect_search_sql(what, track)


def test_track_goes_in_a_placeholder():
    """the track is sent as a value, never pasted into the SQL"""
    module = search_module()
    track = "Nobody's track"
    with open_db(sample_database()) as conn:
        what, rows = run_search(module, conn, "How do I catch an error?", k=3, track=track)
    rows = rows_of(what, rows, TASK3)
    expect(rows == [],
           f"{what} gave back {len(rows)} rows, but no chunk is in the track {track!r}. Filter "
           "with a placeholder, WHERE track = %(track)s, and pass the track as a value.",
           see=PLACEHOLDERS)
