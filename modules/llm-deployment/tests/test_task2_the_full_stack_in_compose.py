"""The full stack in Compose"""

import re
import sys
import tempfile
from pathlib import Path

import pytest
from _checks import (CAST, COMPOSE, DIMENSIONS, IDEMPOTENT, PGVECTOR, READING, TASK2, bge,
                     call_learner, check_compose, checks_conn, close, column_type, corpus_chunks,
                     fake, first_line, fresh_database, function_code, function_source,
                     get_function, load, settings_env, small_corpus, vector_text)

from course.testing import expect, fail

TABLE = """CREATE TABLE chunks (
    id text PRIMARY KEY, lesson text NOT NULL, title text NOT NULL, track text NOT NULL,
    text text NOT NULL, embedding vector({n}) NOT NULL)"""


@pytest.fixture(scope="module", autouse=True)
def _remove_the_checks_database():
    try:
        yield
    finally:
        close()


def explain(err, what):
    """A database error from the learner's code, explained."""
    text = str(err)
    if 'type "vector" does not exist' in text:
        fail(f"{what} failed: the vector type doesn't exist yet. Make the extension first: "
             "conn.execute(\"CREATE EXTENSION IF NOT EXISTS vector\").", see=PGVECTOR)
    if "duplicate key value" in text:
        fail(f"{what} failed: {first_line(err)}. A chunk whose id is already in the table must "
             "be left as it is: end the INSERT with ON CONFLICT (id) DO NOTHING.", see=IDEMPOTENT)
    if "already exists" in text:
        fail(f"{what} failed the second time: {first_line(err)}. Write CREATE TABLE IF NOT "
             "EXISTS (and CREATE INDEX IF NOT EXISTS), so running it again changes nothing.",
             see=IDEMPOTENT)
    if re.search(r"operator does not exist: vector <=> (double precision|numeric|real)\[\]", text):
        fail(f"{what} failed: operator does not exist: vector <=> double precision[]. psycopg "
             "sends a Python list as a Postgres array, not a vector. Turn it into one in the "
             "SQL: embedding <=> %s::vector.", see=CAST)
    if "$1" in text or re.search(r"vector\(\s*%", text):
        fail(f"{what} failed: {first_line(err)}. The size in vector(N) can't be a %s "
             "placeholder: placeholders are for values, and N is part of the table's shape. "
             "Put the number in the SQL with an f-string, made safe with int(): "
             "vector({int(dimensions)}).", see=DIMENSIONS)
    m = re.search(r"expected (\d+) dimensions, not (\d+)", text)
    if m:
        fail(f"{what} failed: the table holds vectors of {m.group(1)} numbers, and it was given "
             f"{m.group(2)}. The size comes from the settings, in two places: make the table with "
             "store.create_table(conn, settings[\"embed_dimensions\"]), and pass "
             "settings[\"embed_dimensions\"] as assistant.embed()'s 4th argument (embed() asks "
             "the model for that size only when you pass it).", see=DIMENSIONS)
    fail(f"{what} crashed with {first_line(err)}", see=READING)


def test_compose_file():
    """compose.yaml runs api and db, and api waits for a healthy db"""
    check_compose()


def test_create_table():
    """create_table() makes the extension and a vector(N) table, N from the settings"""
    url = fresh_database("check_table")
    store = load("store.py")
    create_table = get_function(store, "create_table", "store.py")
    with checks_conn(url) as conn:
        _, err, _ = call_learner("create_table(conn, 256)", create_table, conn, 256)
        if err:
            explain(err, "create_table(conn, 256)")
        kind = column_type(conn)
        expect(kind is not None,
               "After create_table(conn, 256) there's no chunks table with an embedding column. "
               "Make it with CREATE TABLE IF NOT EXISTS chunks (..., embedding vector(N) NOT "
               "NULL).", see=PGVECTOR)
        if kind != "vector(256)":
            fail(f"create_table(conn, 256) made the embedding column {kind}, but it should be "
                 "vector(256): the size comes from the dimensions argument, not from your code. "
                 "Write vector({int(dimensions)}) in an f-string.", see=DIMENSIONS)
        columns = {row[0] for row in conn.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_name = 'chunks'")}
        missing = sorted({"id", "lesson", "title", "track", "text", "embedding"} - columns)
        expect(not missing,
               f"The chunks table has no {', '.join(missing)} column. It needs id, lesson, title, "
               "track, text and embedding, as in the lesson.", see=PGVECTOR)
        primary = conn.execute(
            "SELECT a.attname FROM pg_index i JOIN pg_attribute a ON a.attrelid = i.indrelid "
            "AND a.attnum = ANY(i.indkey) WHERE i.indrelid = 'chunks'::regclass AND i.indisprimary"
        ).fetchall()
        expect([row[0] for row in primary] == ["id"],
               "The chunks table's id isn't its PRIMARY KEY. Write id text PRIMARY KEY: it keeps "
               "each chunk once, and ON CONFLICT (id) needs it.", see=IDEMPOTENT)
        _, err, _ = call_learner("create_table(conn, 256)", create_table, conn, 256)
        if err:
            explain(err, "create_table(conn, 256), run a second time,")


def test_add_chunks():
    """add_chunks() inserts each chunk with its vector, and leaves one already there alone"""
    url = fresh_database("check_add")
    store = load("store.py")
    add_chunks = get_function(store, "add_chunks", "store.py")
    with tempfile.TemporaryDirectory() as tmp:
        chunks = corpus_chunks(small_corpus(Path(tmp)))[:8]
    vectors = bge([c["text"] for c in chunks])
    with checks_conn(url) as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        conn.execute(TABLE.format(n=384))
        _, err, _ = call_learner("add_chunks(conn, chunks, vectors)", add_chunks, conn,
                                 chunks[:5], vectors[:5])
        if err:
            explain(err, "add_chunks(conn, five chunks, their vectors)")
        rows = conn.execute("SELECT id, lesson, title, track, text FROM chunks").fetchall()
        expect(len(rows) == 5,
               f"add_chunks() with 5 chunks left {len(rows)} row(s) in the table. Insert one row "
               "per chunk (cur.executemany).", see=PGVECTOR)
        by_id = {row[0]: row for row in rows}
        for chunk, vector in zip(chunks[:5], vectors[:5]):
            row = by_id.get(chunk["id"])
            expect(row == (chunk["id"], chunk["lesson"], chunk["title"], chunk["track"], chunk["text"]),
                   f"The row for {chunk['id']} isn't that chunk: each column comes from the "
                   "chunk's key of the same name (id, lesson, title, track, text).", see=PGVECTOR)
            distance = conn.execute("SELECT embedding <=> %s::vector FROM chunks WHERE id = %s",
                                    (vector_text(vector), chunk["id"])).fetchone()[0]
            expect(distance < 0.001,
                   f"{chunk['id']} was stored with another chunk's vector. Pair them in order: "
                   "zip(chunks, vectors).", see=PGVECTOR)
        _, err, _ = call_learner("add_chunks(conn, chunks, vectors)", add_chunks, conn,
                                 chunks, vectors)
        if err:
            explain(err, "add_chunks() with 8 chunks, 5 of them already in the table,")
        count = conn.execute("SELECT count(*) FROM chunks").fetchone()[0]
        expect(count == 8,
               f"After adding 8 chunks, 5 of them already there, the table has {count} rows. It "
               "should have 8: each chunk once.", see=IDEMPOTENT)


def test_search():
    """search() ranks the chunks by cosine distance, in SQL, best first"""
    store = load("store.py")
    search = get_function(store, "search", "store.py")
    if "raise NotImplementedError" in function_source(search):
        call_learner("search(conn, vector)", search, None, [0.0])  # explains it isn't written
    source = function_code(search)
    if "<=>" not in source:
        if "<->" in source:
            fail("search() ranks with <->, the straight-line (Euclidean) distance. Rank with <=>, "
                 "the cosine distance, which the score (1 - distance) is made from.", see=PGVECTOR)
        if "<#>" in source:
            fail("search() ranks with <#>, the negative inner product. Rank with <=>, the cosine "
                 "distance: ORDER BY embedding <=> %s::vector LIMIT %s.", see=PGVECTOR)
        fail("search() doesn't use <=>, so it isn't ranking in SQL. Let Postgres do it: ORDER BY "
             "embedding <=> %s::vector LIMIT %s, and the score is 1 - (embedding <=> ...). "
             "Fetching every vector to rank in Python reads the whole table for each question.",
             see=PGVECTOR)
    url = fresh_database("check_search")
    with tempfile.TemporaryDirectory() as tmp:
        chunks = corpus_chunks(small_corpus(Path(tmp)))
    vectors = bge([c["text"] for c in chunks])
    questions = ["How do I undo my last commit?", "What does a KeyError mean?"]
    with checks_conn(url) as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        conn.execute(TABLE.format(n=384))
        with conn.cursor() as cur:
            cur.executemany("INSERT INTO chunks VALUES (%s, %s, %s, %s, %s, %s::vector)",
                            [(c["id"], c["lesson"], c["title"], c["track"], c["text"],
                              vector_text(v)) for c, v in zip(chunks, vectors)])
        for question, vector in zip(questions, bge(questions)):
            for k in (3, 5):
                what = f"search(conn, <the vector of {question!r}>, k={k})"
                got, err, _ = call_learner(what, search, conn, vector, k)
                if err:
                    explain(err, what)
                want, worst = (conn.execute(
                    "SELECT id, 1 - (embedding <=> %s::vector) FROM chunks "
                    f"ORDER BY embedding <=> %s::vector {order} LIMIT %s",
                    (vector_text(vector), vector_text(vector), k)).fetchall()
                    for order in ("", "DESC"))
                check_results(got, want, what, k, [i for i, _ in worst])


def check_results(got, want, what, k, worst=()):
    expect(isinstance(got, list) and all(isinstance(row, dict) for row in got),
           f"{what} gave back {type(got).__name__}, but it should be a list of dictionaries, "
           "one per chunk. Use conn.cursor(row_factory=dict_row) and fetchall().", see=PGVECTOR)
    expect(len(got) == k,
           f"{what} gave back {len(got)} chunk(s), not {k}. End the SQL with LIMIT %s and pass k.",
           see=PGVECTOR)
    keys = {"id", "lesson", "title", "track", "text", "score"}
    missing = sorted(keys - set(got[0]))
    if missing:
        hint = (" Name the similarity column with AS score." if "score" in missing else "")
        fail(f"Each chunk search() gives back needs the keys {', '.join(sorted(keys))}; it has no "
             f"{', '.join(missing)}.{hint} app.py reads them.", see=PGVECTOR)
    ids = [row["id"] for row in got]
    if ids and ids == list(worst):
        fail(f"{what} gave back the LEAST similar chunks: {ids}. ORDER BY embedding <=> "
             "%s::vector sorts by distance, smallest (closest) first, so leave out DESC.",
             see=PGVECTOR)
    if sorted(ids) == sorted(i for i, _ in want) and ids != [i for i, _ in want]:
        fail(f"{what} found the right chunks but not best first: {ids}. ORDER BY embedding <=> "
             "%s::vector, smallest distance first (no DESC).", see=PGVECTOR)
    expect(ids == [i for i, _ in want],
           f"{what} gave {ids}, but the {k} closest chunks are {[i for i, _ in want]}. Rank by "
           "the cosine distance to the vector it's given: ORDER BY embedding <=> %s::vector.",
           see=PGVECTOR)
    for row, (_, score) in zip(got, want):
        value = row["score"]
        if isinstance(value, (int, float)) and abs(value - (1 - score)) < 0.005 and abs(score - 0.5) > 0.01:
            fail(f"search()'s score for {row['id']} is {value:.3f}, the distance. The score is "
                 f"the similarity: 1 - (embedding <=> %s::vector), here {score:.3f}.", see=PGVECTOR)
        expect(isinstance(value, (int, float)) and abs(value - score) < 0.005,
               f"search()'s score for {row['id']} is {value!r}, but its cosine similarity is "
               f"{score:.3f}: 1 - (embedding <=> %s::vector).", see=PGVECTOR)


def embedded_texts(llm) -> int:
    count = 0
    for request in llm.embedding_requests:
        given = (request.get("body") or {}).get("input")
        count += len(given) if isinstance(given, list) else 1
    return count


def test_index():
    """index() loads every chunk once: a second run embeds nothing"""
    url = fresh_database("check_index")
    with tempfile.TemporaryDirectory() as tmp:
        corpus = small_corpus(Path(tmp))
        expected = corpus_chunks(corpus)
        with fake() as llm, settings_env(llm, dimensions=256, database_url=url, corpus=corpus):
            module = load("index.py")
            index = get_function(module, "index", "index.py")
            assistant = sys.modules["assistant"]
            settings = assistant.load_settings()
            with checks_conn(url) as conn, assistant.connect(settings) as client:
                added, err, _ = call_learner("index(conn, client, settings)", index, conn, client,
                                             settings)
                if err:
                    explain(err, "index(conn, client, settings)")
                kind = column_type(conn)
                if kind and kind != "vector(256)":
                    fail(f"With LLM_EMBED_DIMENSIONS=256, index() made the embedding column {kind}. "
                         "Make the table with store.create_table(conn, "
                         "settings[\"embed_dimensions\"]).", see=DIMENSIONS)
                ids = {row[0] for row in conn.execute("SELECT id FROM chunks")} if kind else set()
                expect(ids == {c["id"] for c in expected},
                       f"After index(), the table has {len(ids)} chunk(s), but the lessons have "
                       f"{len(expected)}. Add every chunk: assistant.load_lessons(), then "
                       "assistant.chunk_lesson() on each.", see=IDEMPOTENT)
                expect(added == len(expected),
                       f"index() gave back {added!r}, but it added {len(expected)} chunks: give "
                       "back how many it added.", see=IDEMPOTENT)
                llm.clear()
                again, err, _ = call_learner("index(conn, client, settings)", index, conn, client,
                                             settings)
                if err:
                    explain(err, "index(), run a second time,")
                sent = embedded_texts(llm)
                expect(sent == 0,
                       f"Run a second time, index() embedded {sent} text(s) again, though every "
                       "chunk was already in the table. On a free tier that's a waste of your "
                       "quota: read the ids already there (SELECT id FROM chunks) and embed only "
                       "the chunks that are missing.", see=IDEMPOTENT)
                count = conn.execute("SELECT count(*) FROM chunks").fetchone()[0]
                expect(count == len(expected) and again == 0,
                       f"Run a second time, index() gave back {again!r} and left {count} rows: it "
                       f"should add nothing (0) and leave the {len(expected)} rows.",
                       see=IDEMPOTENT)


def test_the_api_answers_from_postgres():
    """the API answers from Postgres, with citations"""
    from fastapi.testclient import TestClient

    url = fresh_database("check_app")
    with tempfile.TemporaryDirectory() as tmp:
        chunks = corpus_chunks(small_corpus(Path(tmp)))
    vectors = bge([c["text"] for c in chunks])
    with checks_conn(url) as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        conn.execute(TABLE.format(n=384))
        with conn.cursor() as cur:
            cur.executemany("INSERT INTO chunks VALUES (%s, %s, %s, %s, %s, %s::vector)",
                            [(c["id"], c["lesson"], c["title"], c["track"], c["text"],
                              vector_text(v)) for c, v in zip(chunks, vectors)])
    with fake() as llm, settings_env(llm, dimensions=384, database_url=url):
        app = load("app.py")

        def ask_twice():
            with TestClient(app.app) as client:
                headers = {"Authorization": "Bearer check-key-2"}
                return (client.post("/ask", json={"question": "How do I undo my last commit?"},
                                    headers=headers),
                        client.post("/ask", json={"question": "What is the capital of France?"},
                                    headers=headers))

        replies, err, _ = call_learner("POST /ask", ask_twice)
        if err:
            if isinstance(err, KeyError):
                fail(f"app.py crashed reading {err} from a chunk that search() gave back. Each "
                     "chunk needs id, lesson, title, track, text and score.", see=PGVECTOR)
            explain(err, "POST /ask (app.py, with your store.search())")
        good, off = replies
        expect(good.status_code == 200,
               f"POST /ask answered {good.status_code}: {good.text[:300]}", see=COMPOSE)
        citations = good.json().get("citations") or []
        expect("git-undo#8" in citations,
               f"POST /ask \"How do I undo my last commit?\" cited {citations}, not git-undo#8. "
               "The model only cites the chunks it's given: check search() gives back the "
               "closest chunks with their text.", see=TASK2)
        expect(off.status_code == 200 and off.json().get("citations") == [],
               "POST /ask \"What is the capital of France?\" should get \"I don't know\" with no "
               f"citations (no chunk is close enough), but got {off.status_code}: "
               f"{off.text[:300]}. Check search()'s score is the similarity, 1 - distance.",
               see=PGVECTOR)
