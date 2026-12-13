"""Index the lesson chunks"""

import os

from _checks import (
    COLUMNS, CONNECTING, DIMENSIONS, EMBED_CALLS, INDEXES, INSERTING, REFERENCE_TABLE, TABLE,
    TASK2, call_learner, explain_crash, fresh_database, function_source, get_function,
    open_db, sample_chunks, search_module,
)

from course.testing import expect, fail


def test_connect():
    """connect() reads DATABASE_URL, creates the vector extension and teaches psycopg about vectors"""
    from pgvector import Vector
    import psycopg
    from psycopg.rows import tuple_row

    module = search_module()
    connect = get_function(module, "connect")
    url = fresh_database("task2_connect")
    os.environ["DATABASE_URL"] = url
    conn, error, _ = call_learner("connect()", connect)
    if isinstance(error, psycopg.OperationalError):
        fail("connect() couldn't reach the checks' database. The checks start their own copy of "
             "your database, on a port of their own, and give its address in DATABASE_URL. Read "
             "it from there: psycopg.connect(database_url(), autocommit=True), never a written-out "
             f"address. ({str(error).strip().splitlines()[0]})", see=CONNECTING)
    if error is not None:
        explain_crash("connect()", error, TASK2)
    if conn is None:
        fail("connect() gave back None. After it sets the connection up, give it back: return conn.",
             see=CONNECTING)
    if not isinstance(conn, psycopg.Connection):
        fail(f"connect() gave back a {type(conn).__name__}, but it should give back the connection "
             "that psycopg.connect(...) made.", see=CONNECTING)
    if conn.closed:
        fail("connect() gave back a connection that's already closed. If you wrote `with "
             "psycopg.connect(...) as conn:` inside connect(), the connection closes when that "
             "block ends: write conn = psycopg.connect(...) instead.", see=CONNECTING)
    try:
        with psycopg.connect(url) as other:
            there = other.execute("SELECT 1 FROM pg_extension WHERE extname = 'vector'").fetchone()
        if there is None:
            fail("After connect(), the database has no vector extension (another connection can't "
                 "see it). In connect(), run conn.execute(\"CREATE EXTENSION IF NOT EXISTS "
                 "vector\"), on a connection made with autocommit=True, so it's saved at once.",
                 see=CONNECTING)
        with conn.cursor(row_factory=tuple_row) as cur:
            value = cur.execute("SELECT '[1,2,3]'::vector").fetchone()[0]
        expect(isinstance(value, Vector),
               f"A vector read through your connection comes back as {value!r}, text, so psycopg "
               "doesn't know about vectors yet. In connect(), after CREATE EXTENSION, call "
               "register_vector(conn).", see=CONNECTING)
    finally:
        conn.close()


def table_columns(conn) -> dict:
    rows = conn.execute(
        "SELECT a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull FROM pg_attribute a "
        "WHERE a.attrelid = 'chunks'::regclass AND a.attnum > 0 AND NOT a.attisdropped "
        "ORDER BY a.attnum").fetchall()
    return {name: (kind, notnull) for name, kind, notnull in rows}


def test_create_table():
    """create_table() makes the chunks table, with an HNSW index for cosine distance"""
    module = search_module()
    create_table = get_function(module, "create_table")
    url = fresh_database("task2_table")
    with open_db(url) as conn:
        _, error, _ = call_learner("create_table(conn)", create_table, conn)
    if error is not None:
        explain_crash("create_table(conn)", error, TASK2)
    with open_db(url) as conn:
        tables = [r[0] for r in conn.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'")]
        if "chunks" not in tables:
            found = f" (it made: {', '.join(tables)})" if tables else ""
            fail(f"After create_table(conn), the database has no table called chunks{found}. "
                 "CREATE TABLE IF NOT EXISTS chunks (...), as in the lesson.", see=TABLE)
        columns = table_columns(conn)
        missing = [c for c in COLUMNS if c not in columns]
        if missing:
            fail(f"The chunks table has no column {', '.join(missing)}. It needs exactly: "
                 f"{', '.join(COLUMNS)}.", see=TABLE)
        extra = [c for c in columns if c not in COLUMNS]
        if extra:
            fail(f"The chunks table has the column(s) {', '.join(extra)}, which the chunks don't "
                 f"have. Keep exactly these columns: {', '.join(COLUMNS)}.", see=TABLE)
        for name in COLUMNS[:-1]:
            kind = columns[name][0]
            expect(kind == "text", f"The chunks table's {name} column is {kind}. Make it text.",
                   see=TABLE)
        kind = columns["embedding"][0]
        if kind == "vector":
            fail("The embedding column is vector, with no size. Give it the model's size: "
                 f"vector({DIMENSIONS}), so a vector of any other length is refused.", see=TABLE)
        expect(kind == f"vector({DIMENSIONS})",
               f"The embedding column is {kind}, but the model gives {DIMENSIONS} numbers per text: "
               f"vector({DIMENSIONS}).", see=TABLE)
        loose = [c for c in COLUMNS if not columns[c][1]]
        expect(not loose, f"The column(s) {', '.join(loose)} may be empty (NULL). Add NOT NULL to "
               "each, so a chunk with a missing piece is refused.", see=TABLE)
        key = conn.execute(
            "SELECT a.attname FROM pg_index i JOIN pg_attribute a ON a.attrelid = i.indrelid "
            "AND a.attnum = ANY(i.indkey) WHERE i.indrelid = 'chunks'::regclass "
            "AND i.indisprimary").fetchall()
        expect([r[0] for r in key] == ["id"],
               "The chunks table has no PRIMARY KEY on id. Write id text PRIMARY KEY, so each "
               "chunk id can appear only once.", see=TABLE)
        indexes = [r[0] for r in conn.execute(
            "SELECT indexdef FROM pg_indexes WHERE tablename = 'chunks'")]
    vector_indexes = [d for d in indexes if "(embedding" in d]
    if not vector_indexes:
        fail("The chunks table has no index on embedding. Add one: CREATE INDEX IF NOT EXISTS "
             "chunks_embedding_idx ON chunks USING hnsw (embedding vector_cosine_ops).",
             see=INDEXES)
    if not any("USING hnsw" in d for d in vector_indexes):
        fail(f"Your index on embedding isn't an HNSW index ({vector_indexes[0]}). This module uses "
             "HNSW: ... USING hnsw (embedding vector_cosine_ops).", see=INDEXES)
    if not any("USING hnsw (embedding vector_cosine_ops)" in d for d in vector_indexes):
        ops = next(d for d in vector_indexes if "USING hnsw" in d)
        fail(f"Your HNSW index is {ops.split('USING ')[-1]}, but your search sorts by cosine "
             "distance, <=>. An index only speeds up the distance it was built for: use "
             "vector_cosine_ops.", see=INDEXES)


def test_index_chunks():
    """index_chunks() embeds the chunks in one batch, and inserts one row for each, all at once"""
    module = search_module()
    index_chunks = get_function(module, "index_chunks")
    chunks = sample_chunks()
    url = fresh_database("task2_index")
    with open_db(url) as conn:
        conn.execute(REFERENCE_TABLE)
        EMBED_CALLS.clear()
        what = f"index_chunks(conn, chunks) (with {len(chunks)} chunks)"
        _, error, _ = call_learner(what, index_chunks, conn, [dict(c) for c in chunks])
    if error is not None:
        explain_crash(what, error, TASK2)
    calls = len(EMBED_CALLS)
    if calls == 0:
        fail(f"{what} never called embed(), so there were no vectors to store. Embed the chunks' "
             "texts: vectors = embed([chunk[\"text\"] for chunk in chunks]).", see=INSERTING)
    if calls > 1:
        fail(f"{what} called embed() {calls} times. Embedding one text at a time is slow: give "
             "embed() the whole list at once, embed([chunk[\"text\"] for chunk in chunks]), and "
             "it works through them in batches.", see=INSERTING)
    code = function_source(index_chunks)
    if "executemany" not in code and "copy" not in code.lower():
        fail(f"{what} inserts the rows one INSERT at a time. Send them all in one go: build a list "
             "of rows, then cur.executemany(\"INSERT INTO chunks ... VALUES (%s, ...)\", rows).",
             see=INSERTING)
    from course.embeddings import embed

    with open_db(url) as conn:
        rows = conn.execute("SELECT id, lesson, title, track, text, embedding FROM chunks").fetchall()
    got = {r[0]: r for r in rows}
    if not rows:
        fail(f"After {what}, the chunks table is empty. Did the INSERT run? "
             "cur.executemany(sql, rows), with the list of rows.", see=INSERTING)
    want = {c["id"]: c for c in chunks}
    if len(rows) != len(chunks) or set(got) != set(want):
        absent = [i for i in want if i not in got][:3]
        fail(f"After {what}, the table has {len(rows)} rows, but it should have one per chunk, "
             f"{len(chunks)}." + (f" Missing: {', '.join(absent)}." if absent else "")
             + " Make one row for every chunk you were given.", see=INSERTING)
    for c in chunks:
        row = got[c["id"]]
        for n, name in enumerate(COLUMNS[1:5], start=1):
            if row[n] != c[name]:
                fail(f"The row for {c['id']} has {name} = {str(row[n])[:80]!r}, but the chunk's "
                     f"{name} is {str(c[name])[:80]!r}. Check the order of the values in each row: "
                     "it must match the order of the columns in your INSERT.", see=INSERTING)
    vectors = embed([c["text"] for c in chunks])
    for c, vector in zip(chunks, vectors):
        similarity = float(got[c["id"]][5].to_numpy() @ vector)
        if similarity < 0.999:
            fail(f"The embedding stored for {c['id']} isn't the embedding of its text. Pair each "
                 "chunk with its own vector: for chunk, vector in zip(chunks, vectors).",
                 see=INSERTING)
