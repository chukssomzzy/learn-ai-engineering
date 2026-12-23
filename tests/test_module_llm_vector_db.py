"""llm-vector-db: the module's checks, driven through the CLI, and the lesson's examples.

Every check run starts the learner's compose.yaml (pgvector/pgvector:pg17) through Docker, so
these tests need Docker running, as the checks themselves do. Each mistake variant keeps every
other part right (via the solution's build helpers), so the check for the mistaken task is the
one that fails and explains itself.
"""

import ast
import os
import re
import secrets
import subprocess
import sys
import textwrap

import pytest
from helpers import ROOT, commit_all, course, git, load_checks, start
from solutions import llm_vector_db as sol

from course.fake_llm import load_script
from course.testing import fake_llm

SLUG = "llm-vector-db"
MODULE = ROOT / "modules" / SLUG
SCRIPT = MODULE / "fake_llm.json"
LESSON = (MODULE / "lesson.md").read_text()
KEY = "course-test-key"


def check(learner):
    return course(learner, "check", SLUG)


def swap(code, old, new):
    """code with old replaced by new; fails loudly if old isn't there, so a mistake can't go stale."""
    assert old in code, old
    return code.replace(old, new)


@pytest.fixture(scope="module")
def checks():
    return load_checks(MODULE)


# ---------------------------------------------------------------------------------------------
# Structure


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", LESSON, re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 5
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"
    optional = [f.name for f in files if "OPTIONAL = True" in f.read_text()]
    assert optional == ["test_task5_update_an_edited_lesson_in_place.py"]


def test_module_tests_never_skip():
    """Skipped checks count as passed, so a module check must never skip."""
    for f in (MODULE / "tests").glob("*.py"):
        assert "skip" not in f.read_text(), f.name


def test_starters_have_every_stub():
    for name, stub in sol.SEARCH_STUBS.items():
        assert sol.SEARCH_STARTER.count(stub) == 1, name
    for name, stub in sol.ASK_STUBS.items():
        assert sol.ASK_STARTER.count(stub) == 1, name
    tree = ast.parse(sol.SEARCH_STARTER)
    assert [n.name for n in tree.body if isinstance(n, ast.FunctionDef)] == [
        "load_lessons", "chunk_lesson", "embed", "database_url", "connect", "create_table",
        "index_chunks", "search", "update_lesson", "main"]
    assert "class SearchPlan" not in sol.ASK_STARTER


def test_no_real_looking_keys_in_the_module():
    from course.testing import KEY_PATTERNS
    for f in MODULE.rglob("*"):
        if f.is_file() and "__pycache__" not in f.parts:  # .pyc files aren't text
            if f.suffix in (".webp", ".png", ".jpg", ".wav"):  # pictures and sound aren't text
                continue
            text = f.read_text()
            for what, pattern in KEY_PATTERNS:
                assert not pattern.search(text), f"{f}: looks like {what}"
    assert "LLM_API_KEY=course-test-key" in (MODULE / "starter/.env.example").read_text()


def test_check_links_point_at_real_lesson_headings(checks):
    from test_quizzes import anchors
    known = anchors(MODULE / "lesson.md")
    for name, value in vars(checks).items():
        if isinstance(value, str) and value.startswith("lesson.md#"):
            assert value.split("#", 1)[1] in known, name
    for heading in ("## Functions", "## Try your function", "## Reading an error"):
        assert re.search(rf"^{heading}$", LESSON, re.MULTILINE), heading


def test_given_chunker_is_the_contracts(checks):
    """The starter's chunk_lesson (module 31's) gives the contract's 256 chunks, as the checks'
    own copy does."""
    namespace = {"__name__": "given", "__file__": str(MODULE / "starter" / "search.py")}
    exec(compile(sol.SEARCH_STARTER, "search.py", "exec"), namespace)  # noqa: S102
    from course.embeddings import load_corpus
    corpus = load_corpus()
    given = [c for lesson in corpus for c in namespace["chunk_lesson"](lesson)]
    ours = [c for lesson in corpus for c in checks.chunk_lesson(lesson)]
    assert given == ours and len(given) == 256
    assert {c["track"] for c in given} == set(checks.TRACKS)
    assert given[0] == {**given[0], "id": "git-commits#0", "lesson": "git-commits"}


def test_script_loads_and_every_rule_is_reached(checks):
    import httpx
    script = load_script(SCRIPT)
    used = set()
    with fake_llm(SCRIPT) as server, httpx.Client(base_url=server.base_url,
                                                   headers={"Authorization": f"Bearer {KEY}"}) as c:
        rf = {"type": "json_schema", "json_schema": {"name": "SearchPlan", "strict": True, "schema": {
            "type": "object", "properties": {"query": {"type": "string"}},
            "required": ["query"], "additionalProperties": False}}}
        for request in [checks.CATCH, checks.CONFLICT, checks.UNDO, "Hello?"]:
            c.post("/chat/completions", json={"model": "course-model", "response_format": rf,
                                              "messages": [{"role": "user", "content": request}]})
        c.post("/chat/completions", json={"model": "course-model",
                                          "messages": [{"role": "user", "content": checks.CATCH}]})
        used |= {r["rule"] for r in server.model_requests}
    names = {rule["name"] for rule in script["rules"]} | {"default"}
    assert names - used == set(), names - used


# ---------------------------------------------------------------------------------------------
# The reference solution, end to end, through `course check`


def test_reference_solution_passes_every_task(learner):
    start(learner, SLUG)
    sol.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
    assert "Task 4: Run it on a real model" in r.stdout
    assert "Task 5 (optional): Update an edited lesson in place" in r.stdout


def test_optional_task_does_not_block_completion(learner):
    start(learner, SLUG)
    sol.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "4/4 tasks done" in r.stdout, r.stdout
    assert "✗ Task 5 (optional)" in r.stdout and "update_lesson" in r.stdout, r.stdout


def test_unwritten_starter_is_explained(learner):
    start(learner, SLUG)
    r = check(learner)
    assert r.returncode == 1
    assert "compose.yaml has no services yet (it's only comments)" in r.stdout, r.stdout
    assert "Not tried yet" in r.stdout, r.stdout
    assert "✗ Task 1: Start it with Compose" in r.stdout, r.stdout


def test_each_task_version_passes_its_own_task(learner):
    """The project grows task by task: each version passes the tasks so far, and the next one
    explains what's missing."""
    start(learner, SLUG)
    titles = ["Start it with Compose", "Index the lesson chunks", "Query with a metadata filter",
              "Run it on a real model"]
    # (search.py parts, ask.py parts, the first task that fails, a message it shows)
    versions = [({}, {}, 2, "isn't written yet"), (sol.SEARCH_TASK2, {}, 3, "isn't written yet"),
                (sol.SEARCH_TASK3, {}, 4, "I can't find SearchPlan in ask.py"),
                (sol.SEARCH_TASK3, sol.ASK_PARTS, 4,
                 "There's no work/llm-vector-db/live_run.json yet")]
    for search, ask, failing, message in versions:
        sol.write(learner, search=search, ask=ask)
        r = check(learner)
        for done in range(1, failing):
            assert f"✓ Task {done}: {titles[done - 1]}" in r.stdout, (failing, r.stdout)
        assert f"✗ Task {failing}: {titles[failing - 1]}" in r.stdout, (failing, r.stdout)
        assert message in r.stdout, (failing, r.stdout)


def test_a_tracked_env_file_fails_task_1(learner):
    start(learner, SLUG)
    sol.solve(learner)
    env = learner / "work" / SLUG / ".env"
    env.write_text((MODULE / "starter/.env.example").read_text())
    git(learner, "add", "-f", str(env))
    commit_all(learner, "oops")
    r = check(learner)
    assert r.returncode == 1
    assert f"Git is tracking work/{SLUG}/.env" in r.stdout, r.stdout


def test_a_real_password_in_env_example_fails_task_1(learner):
    start(learner, SLUG)
    sol.solve(learner)
    example = learner / "work" / SLUG / ".env.example"
    example.write_text(example.read_text().replace("POSTGRES_PASSWORD=change-me",
                                                   "POSTGRES_PASSWORD=" + secrets.token_hex(16)))
    r = check(learner)
    assert r.returncode == 1
    assert "it should still say POSTGRES_PASSWORD=change-me" in r.stdout, r.stdout


# ---------------------------------------------------------------------------------------------
# Task 1's compose.yaml mistakes: found before Docker starts anything, so tried directly


C = sol.COMPOSE
COMPOSE_MISTAKES = {
    "plain_postgres": (swap(C, "pgvector/pgvector:pg17", "postgres:17"),
                       "plain Postgres, which has no vector extension"),
    "no_tag": (swap(C, "pgvector/pgvector:pg17", "pgvector/pgvector"), "Pin the tag"),
    "password_written": (swap(C, "${POSTGRES_PASSWORD}", "hunter2hunter2"),
                         "is written in compose.yaml itself"),
    "password_default": (swap(C, "${POSTGRES_PASSWORD}", "${POSTGRES_PASSWORD:-postgres}"),
                         "has a default password after :-"),
    "trust": (swap(C, "      POSTGRES_PASSWORD:",
                   "      POSTGRES_HOST_AUTH_METHOD: trust\n      POSTGRES_PASSWORD:"),
              "Delete POSTGRES_HOST_AUTH_METHOD: trust"),
    "env_file": (swap(C, "    environment:", "    env_file: .env\n    environment:"),
                 "Delete env_file:"),
    "no_ports": (swap(C, '    ports:\n      - "127.0.0.1:${DB_PORT}:5432"\n', ""), "has no ports:"),
    "port_fixed": (swap(C, "${DB_PORT}:5432", "5433:5432"), "is written in compose.yaml (5433)"),
    "port_reversed": (swap(C, "${DB_PORT}:5432", "5432:${DB_PORT}"), "the wrong way round"),
    "port_everywhere": (swap(C, "127.0.0.1:${DB_PORT}", "${DB_PORT}"),
                        "open on every network your computer is on"),
    "port_variable": (swap(C, "${DB_PORT}", "${PORT}"), "but .env calls it DB_PORT"),
    "no_volume": (swap(C, "    volumes:\n      - pgdata:/var/lib/postgresql/data\n", ""),
                  "doesn't keep its data in a named volume"),
    "bind_mount": (swap(C, "- pgdata:", "- ./pgdata:"), "(a bind mount)"),
    "old_data_dir": (swap(C, "/var/lib/postgresql/data", "/var/lib/postgresql"),
                     "Postgres 17 keeps its data in /var/lib/postgresql/data"),
    "undeclared_volume": (swap(C, "\nvolumes:\n  pgdata:\n", ""), "isn't declared"),
    "external_volume": (swap(C, "\n  pgdata:\n", "\n  pgdata:\n    external: true\n"),
                        "Delete the external:/name: settings"),
    "no_healthcheck": (C.split("    healthcheck:")[0] + "\nvolumes:\n  pgdata:\n", "has no healthcheck:"),
    "cmd_one_item": (swap(C, '["CMD", "pg_isready", "-h", "localhost", "-U", "postgres"]',
                          '["CMD", "pg_isready -h localhost -U postgres"]'),
                     "as ONE item after \"CMD\""),
    "container_name": (swap(C, "    image:", "    container_name: vectors\n    image:"),
                       "Delete container_name:"),
    "tab": (swap(C, "    image:", "\timage:"), "has a tab on line 3"),
    "wrong_service": (swap(C, "  db:", "  postgres:"), "has no service called db"),
}


def test_reference_compose_has_no_problem(checks, tmp_path):
    (tmp_path / "compose.yaml").write_text(sol.COMPOSE)
    assert checks.compose_problem(tmp_path) is None


@pytest.mark.parametrize("name", COMPOSE_MISTAKES)
def test_compose_mistake_is_explained(checks, tmp_path, name):
    compose, message = COMPOSE_MISTAKES[name]
    (tmp_path / "compose.yaml").write_text(compose)
    problem = checks.compose_problem(tmp_path)
    assert problem and message in problem, problem


# ---------------------------------------------------------------------------------------------
# Code mistakes, through `course check` (each starts the learner's database)


CN, CT, IC, SE, UP = sol.CONNECT, sol.CREATE_TABLE, sol.INDEX_CHUNKS, sol.SEARCH, sol.UPDATE_LESSON
PL, PS, AS = sol.SEARCH_PLAN, sol.PLAN_SEARCH, sol.ASK
EMBED_EACH = '''def index_chunks(conn, chunks):
    with conn.cursor() as cur:
        for chunk in chunks:
            cur.execute(
                "INSERT INTO chunks (id, lesson, title, track, text, embedding) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (chunk["id"], chunk["lesson"], chunk["title"], chunk["track"], chunk["text"],
                 embed(chunk["text"])),
            )


'''
ONE_INSERT_AT_A_TIME = swap(IC, '''    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO chunks (id, lesson, title, track, text, embedding) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            rows,
        )''', '''    for row in rows:
        conn.execute("INSERT INTO chunks (id, lesson, title, track, text, embedding) "
                     "VALUES (%s, %s, %s, %s, %s, %s)", row)''')
NO_TRANSACTION = swap(UP, '''    with conn.transaction():
        conn.execute("DELETE FROM chunks WHERE lesson = %s", (lesson["slug"],))
        index_chunks(conn, chunks)''', '''    conn.execute("DELETE FROM chunks WHERE lesson = %s", (lesson["slug"],))
    index_chunks(conn, chunks)''')
TRACKS = '"Git essentials", "Git, going deeper", "Python"'
RANK_IN_PYTHON = '''def search(conn, query, k=5, track=None):
    # Every row's vector fetched, and ranked in Python.
    vector = embed(query)
    sql = "SELECT id, lesson, title, track, text, embedding FROM chunks"
    if track is not None:
        sql += " WHERE track = %(track)s"
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, {"track": track})
        rows = cur.fetchall()
    for row in rows:
        row["similarity"] = float(row.pop("embedding").to_numpy() @ vector)
    rows.sort(key=lambda row: row["similarity"], reverse=True)
    return rows[:k]


'''
FILTER_IN_PYTHON = '''def search(conn, query, k=5, track=None):
    # The nearest 1000 from every track, then filtered in Python.
    vector = embed(query)
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute("SELECT id, lesson, title, track, text, 1 - (embedding <=> %(vector)s) AS similarity "
                    "FROM chunks ORDER BY embedding <=> %(vector)s LIMIT 1000", {"vector": vector})
        rows = cur.fetchall()
    return [row for row in rows if track is None or row["track"] == track][:k]


'''

# Each entry: (search.py parts that differ from the solution, ask.py parts, the failing task,
# message(s) that must be shown).
MISTAKES = {
    # Task 2
    "register_first": (dict(connect=swap(CN, '''    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    register_vector(conn)''', '''    register_vector(conn)
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")''')), {}, 2,
        ("register_vector(conn) looks up the vector type",)),
    "no_register": (dict(connect=swap(CN, "    register_vector(conn)\n", "")), {}, 2,
                    ("doesn't know about vectors yet",)),
    "no_return": (dict(connect=swap(CN, "    return conn\n", "")), {}, 2,
                  ("connect() gave back None",)),
    "no_autocommit": (dict(connect=swap(CN, ", autocommit=True", "")), {}, 2,
                      ("the database has no vector extension", "autocommit=True")),
    "l2_index": (dict(create_table=swap(CT, "vector_cosine_ops", "vector_l2_ops")), {}, 2,
                 ("but your search sorts by cosine",)),
    "no_index": (dict(create_table=CT.split('    conn.execute("CREATE INDEX')[0] + "\n\n"), {}, 2,
                 ("has no index on embedding",)),
    "no_size": (dict(create_table=swap(CT, "vector(384)", "vector")), {}, 2,
                ("is vector, with no size",)),
    "embed_each": (dict(index_chunks=EMBED_EACH), {}, 2,
                   ("Embedding one text at a time is slow",)),
    "one_insert_at_a_time": (dict(index_chunks=ONE_INSERT_AT_A_TIME), {}, 2,
                             ("inserts the rows one INSERT at a time",)),
    # Task 3
    "desc": (dict(search=swap(SE, "%(vector)s LIMIT", "%(vector)s DESC LIMIT")), {}, 3,
             ("the LEAST similar chunks",)),
    "fixed_limit": (dict(search=swap(SE, "LIMIT %(k)s", "LIMIT 5")), {}, 3, ("but k is",)),
    "always_filter": (dict(search=swap(SE, "    if track is not None:\n        sql +=", "    sql +=")),
                      {}, 3, ("gave back no rows at all", "track = NULL")),
    "f_string": (dict(search=swap(SE, '''" WHERE track = %(track)s"''',
                                  '''f" WHERE track = '{track}'"''')),
                 {}, 3, ("The track was pasted into the SQL text",)),
    "distance": (dict(search=swap(SE, "1 - (embedding <=> %(vector)s) AS", "embedding <=> %(vector)s AS")),
                 {}, 3, ("that's the cosine DISTANCE",)),
    "l2_operator": (dict(search=SE.replace("<=>", "<->")), {}, 3, ("Your search uses <->",)),
    "embed_list": (dict(search=swap(SE, "embed(query)", "embed([query])")), {}, 3,
                   ("embed([query]) gives a table with ONE row",)),
    "tuples": (dict(search=swap(SE, "conn.cursor(row_factory=dict_row)", "conn.cursor()")), {}, 3,
               ("tuples, so the caller can't ask for",)),
    # Task 3: the right chunks, but ranked, limited or filtered outside SQL
    "rank_in_python": (dict(search=RANK_IN_PYTHON), {}, 3, ("Its SQL has no ORDER BY",)),
    "similarity_desc": (dict(search=swap(SE, "ORDER BY embedding <=> %(vector)s", "ORDER BY similarity DESC")),
                        {}, 3, ("Its SQL sorts with ORDER BY similarity DESC",)),
    "slice_in_python": (dict(search=swap(swap(SE, " LIMIT %(k)s", ""), "return cur.fetchall()",
                                         "return cur.fetchall()[:k]")),
                        {}, 3, ("Its SQL has no LIMIT",)),
    "filter_in_python": (dict(search=FILTER_IN_PYTHON), {}, 3, ("Its SQL has no WHERE track = %(track)s",)),
    # Task 4
    "track_str": ({}, dict(model=swap(PL, f"Literal[{TRACKS}]", "str")), 4,
                  ("lets the model write any text",)),
    "track_default": ({}, dict(model=swap(PL, '"Python"] | None', '"Python"] | None = None')), 4,
                      ('Strict mode needs every field in "required"',)),
    "short_names": ({}, dict(model=swap(PL, TRACKS, '"Git", "Python"')), 4,
                    ("No chunk has the track 'Git'",)),
    "no_strict": ({}, dict(plan_search=swap(PS, '                "strict": True,\n', "")), 4,
                  ('without "strict": True',)),
    "no_system": ({}, dict(plan_search=swap(PS, '            {"role": "system", "content": SYSTEM},\n', "")),
                  4, ("didn't send SYSTEM as the system message",)),
    "ask_no_track": ({}, dict(ask=swap(AS, ", track=plan.track", "")), 4,
                     ("searched with track=None, but the plan says 'Python'",)),
    "ask_fixed_k": ({}, dict(ask=swap(AS, "k=k", "k=5")), 4, ("searched with k=5",)),
}

TITLES = {2: "Index the lesson chunks", 3: "Query with a metadata filter", 4: "Run it on a real model"}


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(learner, name):
    search, ask, task, messages = MISTAKES[name]
    start(learner, SLUG)
    sol.write(learner, search={**sol.SEARCH_PARTS, **search}, ask={**sol.ASK_PARTS, **ask})
    sol.write_live_run(learner)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert f"✗ Task {task}: {TITLES[task]}" in r.stdout, r.stdout
    for message in messages:
        assert message in r.stdout, r.stdout


OPTIONAL_MISTAKES = {
    "no_delete": (swap(UP, '        conn.execute("DELETE FROM chunks WHERE lesson = %s", (lesson["slug"],))\n', ""),
                  "crashed with UniqueViolation"),
    "no_transaction": (NO_TRANSACTION, "failed half-way"),
}


@pytest.mark.parametrize("name", OPTIONAL_MISTAKES)
def test_optional_task_mistakes_are_explained_without_failing_the_module(learner, name):
    update, message = OPTIONAL_MISTAKES[name]
    start(learner, SLUG)
    sol.write(learner, search={**sol.SEARCH_PARTS, "update_lesson": update})
    sol.write_live_run(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗ Task 5 (optional)" in r.stdout and message in r.stdout, r.stdout


UPSERT_AND_TIDY = '''def update_lesson(conn, lesson):
    # Another correct way: one transaction, an upsert, then delete what's left over.
    chunks = chunk_lesson(lesson)
    vectors = embed([c["text"] for c in chunks])
    with conn.transaction():
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO chunks (id, lesson, title, track, text, embedding) "
                "VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT (id) DO UPDATE SET "
                "lesson = EXCLUDED.lesson, title = EXCLUDED.title, track = EXCLUDED.track, "
                "text = EXCLUDED.text, embedding = EXCLUDED.embedding",
                [(c["id"], c["lesson"], c["title"], c["track"], c["text"], v)
                 for c, v in zip(chunks, vectors)],
            )
        conn.execute("DELETE FROM chunks WHERE lesson = %s AND NOT (id = ANY(%s))",
                     (lesson["slug"], [c["id"] for c in chunks]))
    return len(chunks)


'''
POSITIONAL_SEARCH = '''def search(conn, query, k=5, track=None):
    # Positional placeholders, and a list of values built to match.
    vector = embed(query)
    where, values = "", [vector]
    if track is not None:
        where, values = "WHERE track = %s", [vector, track]
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "SELECT id, lesson, title, track, text, 1 - (embedding <=> %s) AS similarity "
            f"FROM chunks {where} ORDER BY embedding <=> %s LIMIT %s",
            [*values, vector, k],
        )
        rows = cur.fetchall()
    return rows


'''


CASTS_AND_ALIAS_SEARCH = '''def search(conn, query, k=5, track=None):
    # Lower case, other names, casts, conn.execute, and the distance sorted by its alias.
    values = {"q": embed(query), "n": k, "t": track}
    where = "where c.track = %(t)s::text" if track is not None else ""
    sql = f"""
        select c.id, c.lesson, c.title, c.track, c.text,
               1 - (c.embedding <=> %(q)s::vector) as similarity,
               c.embedding <=> %(q)s::vector as distance
        from chunks c
        {where}
        order by distance
        limit %(n)s
    """
    with conn.cursor(row_factory=dict_row) as cur:
        return cur.execute(sql, values).fetchall()


'''
OTHER_SOLUTIONS = {
    "positional_and_upsert": dict(search=POSITIONAL_SEARCH, update_lesson=UPSERT_AND_TIDY),
    "casts_and_alias": dict(search=CASTS_AND_ALIAS_SEARCH),
}


@pytest.mark.parametrize("name", OTHER_SOLUTIONS)
def test_other_correct_solutions_pass(learner, name):
    start(learner, SLUG)
    sol.write(learner, search={**sol.SEARCH_PARTS, **OTHER_SOLUTIONS[name]})
    sol.write_live_run(learner)
    r = check(learner)
    assert r.returncode == 0 and "✗" not in r.stdout, r.stdout


# search()'s SQL, judged on its own (no database): what the HNSW index can use passes. Each
# accepted shape was checked with EXPLAIN on pgvector 1.0 (SET enable_seqscan = off): it gives
# "Index Scan using chunks_embedding_idx".
S = "SELECT id, lesson, title, track, text, 1 - (embedding <=> %(vector)s) AS similarity FROM chunks"
GOOD_SQL = {
    "lesson": (S + " WHERE track = %(track)s ORDER BY embedding <=> %(vector)s LIMIT %(k)s", "Python"),
    "no_track": (S + " ORDER BY embedding <=> %(vector)s LIMIT %(k)s", None),
    "positional": ("SELECT id, title, track, 1 - (embedding <=> %s) AS similarity FROM chunks  "
                   "WHERE track = %s ORDER BY embedding <=> %s LIMIT %s", "Python"),
    "lower_case_casts_alias": ("select c.id, c.title, c.track,\n  c.embedding <=> %(q)s::vector as d\n"
                               "from chunks c\nwhere c.track = %(t)s::text\norder by d\nlimit %(n)s",
                               "Python"),
    "brackets_and_asc": (S + " ORDER BY (embedding <=> %(vector)s::vector(384)) ASC LIMIT %(k)s", None),
    "swapped": (S + " ORDER BY %(vector)s <=> embedding LIMIT %(k)s", None),
    "column_number": ("SELECT id, embedding <=> %s AS d, title, track FROM chunks ORDER BY 2 LIMIT %s",
                      None),
    "optional_filter": (S + " WHERE (%(track)s::text IS NULL OR track = %(track)s) "
                        "ORDER BY embedding <=> %(vector)s LIMIT %(k)s", "Python"),
    "fetch_first": (S + " ORDER BY embedding <=> %(vector)s FETCH FIRST %(k)s ROWS ONLY", None),
    "tie_break": (S + " ORDER BY embedding <=> %(vector)s, id LIMIT %(k)s", None),
}
BAD_SQL = {
    "no_order": ("SELECT id, title, track, embedding FROM chunks", None, "has no ORDER BY"),
    "similarity_desc": (S + " ORDER BY similarity DESC LIMIT %(k)s", None,
                        "sorts with ORDER BY similarity DESC"),
    "expression": (S + " ORDER BY 1 - (embedding <=> %(vector)s) DESC LIMIT %(k)s", None,
                   "sorts with ORDER BY 1 - (embedding <=> %(vector)s) DESC"),
    "no_limit": (S + " ORDER BY embedding <=> %(vector)s", None, "has no LIMIT"),
    "no_where": (S + " ORDER BY embedding <=> %(vector)s LIMIT 1000", "Python",
                 "has no WHERE track = %(track)s"),
    "pasted": (S + " WHERE track = 'Python' ORDER BY embedding <=> %(vector)s LIMIT %(k)s", "Python",
               "the track pasted into it"),
}


@pytest.mark.parametrize("name", GOOD_SQL)
def test_search_sql_the_index_can_use_passes(checks, name):
    sql, track = GOOD_SQL[name]
    assert checks.search_sql_problem(["SET search_path = public", sql], track) is None


@pytest.mark.parametrize("name", BAD_SQL)
def test_search_sql_outside_the_database_is_explained(checks, name):
    sql, track, message = BAD_SQL[name]
    problem = checks.search_sql_problem([sql], track)
    assert problem and message in problem, problem


# Task 4: the live run's record, as `uv run course live` writes it (built here, never run).
call = sol.live_call
LIVE_MISTAKES = {
    "no_record": (None, {}, "There's no work/llm-vector-db/live_run.json yet"),
    "not_committed": (sol.LIVE_CALLS, {"commit": False}, "isn't committed yet"),
    "fake_model": ([call(c["reply_preview"], model="course-model") for c in sol.LIVE_CALLS], {},
                   "from a run on the course's fake model"),
    "rate_limited": ([sol.LIVE_CALLS[0]] + [call("error: quota exceeded", status=429)] * 2, {},
                     "429 is a free-tier rate limit"),
    "not_plans": ([call("Sure! Here are the lessons about errors.")] * 3, {},
                  "0 of the model's replies were search plans"),
}


@pytest.mark.parametrize("name", LIVE_MISTAKES)
def test_live_run_problems_are_explained(learner, name):
    """Tasks run in order, so Tasks 1-3 must pass (with the database) for Task 4's to run."""
    calls, kwargs, message = LIVE_MISTAKES[name]
    start(learner, SLUG)
    sol.write(learner)
    if calls is not None:
        sol.write_live_run(learner, calls, **kwargs)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "✗ Task 4: Run it on a real model" in r.stdout, r.stdout
    assert message in r.stdout, r.stdout


def test_live_command_in_curriculum():
    import shlex
    import tomllib
    entry = next(m for m in tomllib.loads((ROOT / "curriculum.toml").read_text())["module"]
                 if m["slug"] == SLUG)
    assert shlex.split(entry["live"]) == ["uv", "run", "python", f"work/{SLUG}/ask.py", "--demo"]
    assert entry["needs_models"] is True and entry["check_timeout"] >= 600
    assert f"uv run course live {SLUG}" in LESSON
    assert f"`{entry['live']}`" in LESSON


# ---------------------------------------------------------------------------------------------
# The lesson's settings, banner and Git output


def test_fake_llm_banner_in_the_lesson():
    r = subprocess.Popen([sys.executable, "-m", "course", "fake-llm", SLUG, "--port", "0"], cwd=ROOT,
                         stdout=subprocess.PIPE, text=True,
                         env={**os.environ, "PYTHONPATH": str(ROOT / "src")})
    try:
        lines = []
        for line in r.stdout:
            lines.append(line)
            if line.startswith("Ready:"):
                break
    finally:
        r.terminate()
        r.wait(timeout=10)
    port = re.search(r":(\d+)/v1", lines[-1]).group(1)
    banner = "".join(lines).replace(f":{port}", ":8100")
    assert "\n".join("   " + line if line.strip() else line for line in banner.splitlines()) in LESSON


def test_root_gitignore_covers_both_env_files(learner):
    """The module's .env (the fake, and the database's password) and the root .env (the real
    key): the lesson shows both."""
    start(learner, SLUG)
    (learner / "work" / SLUG / ".env").write_text((MODULE / "starter/.env.example").read_text())
    (learner / ".env").write_text("LLM_API_KEY=paste-your-key-here\n")
    for path in (f"work/{SLUG}/.env", ".env"):
        r = subprocess.run(["git", "check-ignore", "-v", path], cwd=learner,
                           capture_output=True, text=True)
        assert r.returncode == 0, path
        shown = "\n".join("   " + line for line in r.stdout.strip().splitlines())
        assert f"\n{r.stdout.strip()}\n" in LESSON or f"\n{shown}\n" in LESSON, r.stdout
    git(learner, "add", "-A")
    tracked = git(learner, "ls-files")
    assert f"work/{SLUG}/.env.example" in tracked
    assert f"work/{SLUG}/.env\n" not in tracked and not tracked.startswith(".env\n")
    assert "\n.env\n" not in tracked
    assert f"cp work/{SLUG}/.env.example work/{SLUG}/.env" in LESSON


def test_env_example_is_the_lessons_and_fills_in_the_url(tmp_path):
    """python-dotenv fills ${...} in, so DATABASE_URL follows the password and the port."""
    example = (MODULE / "starter/.env.example").read_text()
    settings = [line for line in example.splitlines() if line and not line.startswith("#")]
    shown = block_after("cp work/llm-vector-db/.env.example work/llm-vector-db/.env")
    assert [line for line in shown.splitlines() if line] == settings
    folder = tmp_path / "work" / SLUG
    folder.mkdir(parents=True)
    (folder / "search.py").write_text(sol.SEARCH_SOLUTION)
    (folder / ".env").write_text(example.replace("change-me", "abc123"))
    env = {k: v for k, v in os.environ.items()
           if k not in ("DATABASE_URL", "POSTGRES_PASSWORD", "DB_PORT")}
    r = subprocess.run([sys.executable, "-c", "import search; print(search.database_url())"],
                       cwd=folder, env=env, capture_output=True, text=True, timeout=120)
    assert r.stdout.strip() == "postgresql://postgres:abc123@127.0.0.1:5433/postgres", r.stderr


def test_lesson_shows_the_reference_code():
    assert sol.COMPOSE in LESSON
    assert sol.CONNECT.strip() in LESSON
    assert sol.SEARCH_PLAN.strip() in LESSON
    assert ("CREATE INDEX IF NOT EXISTS chunks_embedding_idx\n"
            "    ON chunks USING hnsw (embedding vector_cosine_ops);") in LESSON


def test_ask_stops_before_any_model_call_when_the_database_is_down(tmp_path):
    folder = tmp_path / "work" / SLUG
    folder.mkdir(parents=True)
    (folder / "search.py").write_text(sol.SEARCH_SOLUTION)
    (folder / "ask.py").write_text(sol.ASK_SOLUTION)
    with fake_llm(SCRIPT) as server:
        env = {**os.environ, "LLM_BASE_URL": server.base_url, "LLM_API_KEY": KEY,
               "LLM_MODEL": "course-model",
               "DATABASE_URL": "postgresql://postgres:x@127.0.0.1:9/postgres"}
        r = subprocess.run([sys.executable, str(folder / "ask.py"), "--demo"], env=env,
                           capture_output=True, text=True, timeout=120)
        assert r.returncode == 1
        assert "I can't reach your database" in r.stderr, r.stderr
        assert "docker compose -f work/llm-vector-db/compose.yaml up -d" in r.stderr
        assert server.model_requests == []


# ---------------------------------------------------------------------------------------------
# The lesson's examples, run against a real pgvector


SCORE_LINE = re.compile(r"^(\s*)(\d\.\d\d)  (\S+)\s+(.+)$")


def block_after(marker: str, text: str = LESSON) -> str:
    """The first ``` block after `marker` in the lesson, dedented."""
    start_at = text.index(marker) + len(marker)
    closing = re.match(r"\n *```\n", text[start_at:])  # the marker ends the command's own block
    start_at += closing.end() if closing else 0
    m = re.compile(r"^( *)```[a-z]*\n(.*?)^\1```$", re.MULTILINE | re.DOTALL).search(text, start_at)
    return textwrap.dedent(m.group(2))


def same_output(got: str, shown: str) -> None:
    """Output lines match, except scores may differ by 0.01 (another computer's floats), and
    chunks with equal scores may swap places."""
    got_lines = got.strip("\n").splitlines()
    shown_lines = shown.strip("\n").splitlines()
    assert len(got_lines) == len(shown_lines), (got, shown)
    got_rows, shown_rows = [], []
    for g, s in zip(got_lines, shown_lines):
        mg, ms = SCORE_LINE.match(g), SCORE_LINE.match(s)
        if ms is None:
            assert g.rstrip() == s.rstrip(), (g, s)
            continue
        assert mg is not None, (g, s)
        got_rows.append((mg.group(3), float(mg.group(2)), mg.group(4)))
        shown_rows.append((ms.group(3), float(ms.group(2)), ms.group(4)))
    assert sorted(r[0] for r in got_rows) == sorted(r[0] for r in shown_rows), (got, shown)
    shown_by_id = {r[0]: r for r in shown_rows}
    for chunk_id, score, title in got_rows:
        assert abs(score - shown_by_id[chunk_id][1]) <= 0.011, (chunk_id, score, shown)
        assert title == shown_by_id[chunk_id][2]


def close_pairs(got, shown):
    assert [g[0] for g in got] == [s[0] for s in shown], (got, shown)
    assert all(abs(g[1] - s[1]) <= 0.011 for g, s in zip(got, shown)), (got, shown)


PROMPT = '''
import sys, psycopg
sys.path.insert(0, "work/llm-vector-db")
from search import *
conn = connect()
print(repr(conn.execute("SELECT '[1,2,3]'::vector").fetchone()[0]))
with psycopg.connect(database_url()) as plain:
    print(repr(plain.execute("SELECT '[1,2,3]'::vector").fetchone()[0]))
rows = search(conn, "How do I undo a commit?", k=3)
print(repr((rows[0]["id"], rows[0]["title"], round(rows[0]["similarity"], 2))))
print([line[0] for line in conn.execute(
    "EXPLAIN SELECT id FROM chunks ORDER BY embedding <=> %s LIMIT 5", (embed("x"),)).fetchall()])
lesson = load_lessons()[2]
print(repr((lesson["slug"], len(chunk_lesson(lesson)))))
lesson["text"] += ("\\n\\nOne more thing: `git restore --staged <file>` takes a file back out "
                   "of the staging area.")
print(update_lesson(conn, lesson))
print([(row["id"], round(row["similarity"], 2))
       for row in search(conn, "take a file out of the staging area", k=3)])
'''


def test_lesson_examples_on_a_real_database(learner):
    """Every psql, search.py, ask.py and >>> example in the lesson, on the reference solution."""
    from course.testing import compose_project
    start(learner, SLUG)
    sol.write(learner)
    work = learner / "work" / SLUG
    password = secrets.token_hex(16)
    with compose_project(work, publish={"db": 5432}, prefix="lvdb-lesson-",
                         env={"POSTGRES_PASSWORD": password, "DB_PORT": "5433"}) as project:
        url = f"postgresql://postgres:{password}@127.0.0.1:{project.port('db', 5432)}/postgres"

        def psql(sql):
            r = project.run("exec", "-T", "db", "psql", "-U", "postgres", "-c", sql)
            assert r.returncode == 0, r.stderr
            return r.stdout

        commands = re.findall(r'exec db psql -U postgres -c "(.+?)"\n```\n\n```\n(.*?)```',
                              LESSON, re.DOTALL)
        # CREATE EXTENSION, extversion, the operators; then the two EXPLAINs, once there's a table
        assert len(commands) == 5, commands
        explains = [(sql, shown) for sql, shown in commands if "FROM chunks" in sql]
        assert len(explains) == 2, explains
        for sql, shown in commands:
            if (sql, shown) not in explains:
                assert psql(sql).strip("\n") == shown.strip("\n"), sql

        env = {k: v for k, v in os.environ.items() if not k.startswith("LLM_")}
        env["DATABASE_URL"] = url

        def run(*args, **extra):
            return subprocess.run([sys.executable, *args], cwd=learner, env={**env, **extra},
                                  capture_output=True, text=True, timeout=300)

        # ask.py before the table exists, then the index and the lesson's searches
        r = run(f"work/{SLUG}/ask.py", "--demo")
        assert r.returncode == 1 and "Fill it first" in r.stderr, r.stderr
        r = run(f"work/{SLUG}/search.py", "index")
        assert r.returncode == 0, r.stderr
        assert f"\n{r.stdout}```" in LESSON, r.stdout
        assert "Loading weights" not in r.stderr, r.stderr
        searches = [
            (["How do I undo a commit?", "--track", "Python"], "search.py \"How do I undo a commit?\" --track Python\n```"),
            (["How do I undo a commit?"], "finds `git-undo`:"),
            (["How do I undo a commit?", "--track", "Git, going deeper"],
             'search.py "How do I undo a commit?" --track "Git, going deeper"\n   ```'),
            (["How do I catch an error?"], 'search.py "How do I catch an error?"\n```'),
        ]
        for args, marker in searches:
            r = run(f"work/{SLUG}/search.py", *args)
            assert r.returncode == 0, r.stderr
            same_output(r.stdout, block_after(marker))
        sql = "SELECT track, count(*) FROM chunks GROUP BY track ORDER BY track;"
        assert psql(sql).strip("\n") == block_after(sql + '"\n   ```').strip("\n")
        for sql, shown in explains:  # COSTS OFF: no estimates, so the plan's text is the same
            assert psql(sql).strip("\n") == shown.strip("\n"), sql

        # ask.py --demo on the fake model: the top of the lesson and Task 4
        with fake_llm(SCRIPT) as server:
            r = run(f"work/{SLUG}/ask.py", "--demo", LLM_BASE_URL=server.base_url,
                    LLM_API_KEY=KEY, LLM_MODEL="course-model")
        assert r.returncode == 0, r.stderr
        same_output(r.stdout, block_after("ask.py --demo\n   ```"))
        same_output("\n".join(r.stdout.strip().splitlines()[:5]),
                    block_after("and a model turns a request in plain words"))

        # The Python prompt examples, and the plan EXPLAIN shows at 256 rows
        r = run("-c", PROMPT)
        assert r.returncode == 0, r.stderr
        out = r.stdout.splitlines()
        assert out[0] == "Vector([1.0, 2.0, 3.0])" and out[0] in LESSON
        assert out[1] == "'[1,2,3]'" and "the same line gives back the text\n`'[1,2,3]'`" in LESSON
        top = ast.literal_eval(out[2])
        shown = ast.literal_eval(re.search(r"\n(\('git-undo#8'.*\))\n", LESSON).group(1))
        assert top[:2] == shown[:2] and abs(top[2] - shown[2]) <= 0.011
        plan = ast.literal_eval(out[3])
        assert plan[0].startswith("Limit") and any("Seq Scan on chunks" in line for line in plan), plan
        assert "->  Seq Scan on chunks" in LESSON
        assert out[4] == "('git-undo', 21)" and out[4] in LESSON
        assert out[5] == "22" and ">>> update_lesson(conn, lesson)\n   22\n" in LESSON
        shown = ast.literal_eval(re.search(r"\n   (\[\('git-undo#21'.*\])\n", LESSON).group(1))
        close_pairs(ast.literal_eval(out[6]), shown)
