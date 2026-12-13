"""Shared helpers for this module's task checks (not a test file itself).

Two layers, as in the Docker Compose module:

* STATIC checks read compose.yaml with pyyaml and explain most Task 1 mistakes without starting
  anything.
* ONE database per check run: the learner's own compose.yaml, started once (the first check that
  needs it) under a unique project name, on a free port, with a password the checks make up, and
  always removed with `down -v` when the run ends (conftest.py). Each check then works in a
  database of its own inside that Postgres, so checks never see each other's tables.

Vectors come from course.embeddings, the same model and revision as the starter's embed(), and
the checks put that function in place of the learner's embed() (it's given code), so the model
loads once per check run. Rankings are compared with the checks' own SQL on the same rows, and
scores with a margin, never as exact floats.
"""

from __future__ import annotations

import contextlib
import difflib
import inspect
import io
import json
import os
import re
import secrets
import sys
import time
from pathlib import Path

import yaml

from course.testing import FriendlyFailure, compose_project, expect, fail, load_solution, work_dir

SLUG = "llm-vector-db"
KEY = "course-test-key"
MODEL = "course-model"
IMAGE = "pgvector/pgvector:pg17"
DATA_DIR = "/var/lib/postgresql/data"
PLACEHOLDER = "change-me"
TRACKS = ["Git essentials", "Git, going deeper", "Python"]  # the corpus's tracks, exactly
DIMENSIONS = 384
COLUMNS = ["id", "lesson", "title", "track", "text", "embedding"]
# The chunks the checks index: three lessons, one per track (75 chunks, so a check run embeds
# them in seconds). None means every chunk of the lesson.
SAMPLE = {"git-undo": None, "git-conflicts": None, "python-errors": 24}

# Lesson anchors
WHAT = "lesson.md#what-a-vector-database-adds"
PGVECTOR = "lesson.md#pgvector-vectors-inside-postgres"
FAKE = "lesson.md#start-the-fake-model"
ENV = "lesson.md#your-env-file"
COMPOSE = "lesson.md#running-pgvector-with-compose"
PORT = "lesson.md#the-port-from-env"
VOLUME = "lesson.md#a-named-volume-for-the-data"
HEALTH = "lesson.md#a-health-check"
CONNECTING = "lesson.md#connecting-from-python"
TABLE = "lesson.md#the-chunks-table"
INDEXES = "lesson.md#indexes-exact-and-approximate-search"
INSERTING = "lesson.md#inserting-many-rows-at-once"
NEAREST = "lesson.md#nearest-neighbours-in-sql"
FILTERS = "lesson.md#filtering-by-metadata"
PLACEHOLDERS = "lesson.md#values-go-in-placeholders"
SELF_QUERY = "lesson.md#self-querying-the-model-writes-the-filter"
TRANSACTIONS = "lesson.md#updating-a-lesson-transactions"
FUNCTIONS_SECTION = "lesson.md#functions"
TRY = "lesson.md#try-your-function"
READING = "lesson.md#reading-an-error"
PROJECT = "lesson.md#your-project"

TASK1 = "lesson.md#task-1-start-it-with-compose"
TASK2 = "lesson.md#task-2-index-the-lesson-chunks"
TASK3 = "lesson.md#task-3-query-with-a-metadata-filter"
TASK4 = "lesson.md#task-4-run-it-on-a-real-model"
TASK5 = "lesson.md#task-5-update-an-edited-lesson-in-place"

# ask.py's DEMO requests, and what the fake model plans for each (modules/llm-vector-db/fake_llm.json).
CATCH = "Python only, please: how do I catch an error?"
CATCH_PLAN = ("catch an error", "Python")
CONFLICT = "I'm stuck on a merge conflict. Just the Git essentials lessons."
UNDO = "Where do the lessons explain how to undo a commit?"
UNDO_PLAN = ("undo a commit", None)

SEARCH_GIVEN = ("load_lessons", "chunk_lesson", "embed", "database_url", "HERE", "main")
ASK_GIVEN = ("SYSTEM", "DEMO", "AskError", "make_client", "post_chat", "main")
OWNER = {"connect": ("Task 2", TASK2), "create_table": ("Task 2", TASK2),
         "index_chunks": ("Task 2", TASK2), "search": ("Task 3", TASK3),
         "plan_search": ("Task 4", TASK4), "ask": ("Task 4", TASK4),
         "update_lesson": ("Task 5", TASK5)}


# ---------------------------------------------------------------------------------------------
# The embedding model: the course's copy, in place of the learner's given embed()

EMBED_CALLS: list = []  # what the learner's code passed to embed(), call by call


def checks_embed(texts):
    """What the starter's embed() gives (SentenceTransformer.encode with normalised rows): one
    row for a string, a table of rows for a list. It records each call."""
    from course.embeddings import embed

    EMBED_CALLS.append(texts)
    if isinstance(texts, str):
        return embed([texts])[0]
    return embed(list(texts))


def chunk_lesson(lesson, size=800):
    """The course's chunker (module 31's, given in the starter): the checks' own copy."""
    texts, current = [], ""
    for paragraph in lesson["text"].split("\n\n"):
        if current and len(current) + 2 + len(paragraph) > size:
            texts.append(current)
            current = paragraph
        else:
            current = current + "\n\n" + paragraph if current else paragraph
    if current:
        texts.append(current)
    return [{"id": f"{lesson['slug']}#{n}", "lesson": lesson["slug"], "title": lesson["title"],
             "track": lesson["track"], "text": text} for n, text in enumerate(texts)]


def lessons() -> dict:
    from course.embeddings import load_corpus

    return {lesson["slug"]: lesson for lesson in load_corpus()}


def sample_chunks() -> list[dict]:
    corpus = lessons()
    out = []
    for slug, count in SAMPLE.items():
        chunks = chunk_lesson(corpus[slug])
        out += chunks if count is None else chunks[:count]
    return out


# ---------------------------------------------------------------------------------------------
# Loading the learner's files


def _load(filename: str, given: tuple[str, ...]):
    try:
        module = load_solution(filename)
    except FriendlyFailure as failure:
        m = re.search(r"No module named '(\w+)'", failure.friendly)
        if m:
            fail(f"Your {filename} crashed while loading: No module named '{m.group(1)}'. In the "
                 "course folder run `uv sync --group retrieval`, and run your code with "
                 "`uv run python ...`.", see=TRY)
        raise
    for name in given:
        if not hasattr(module, name):
            fail(f"Your {filename} has no {name}. It came with the starter file: keep it as it was. "
                 f"(To get the starter back, copy it from modules/{SLUG}/starter/{filename}.)",
                 see=PROJECT)
    return module


def search_module():
    """search.py, loaded fresh, with the course's embed() in place of the given one."""
    os.environ.setdefault("DATABASE_URL", "postgresql://postgres@127.0.0.1:1/not-started-yet")
    module = _load("search.py", SEARCH_GIVEN)
    module.embed = checks_embed
    sys.modules["search"] = module  # ask.py's `from search import ...` gets this one
    return module


def ask_module():
    search_module()
    return _load("ask.py", ASK_GIVEN)


def get_function(module, name):
    func = getattr(module, name, None)
    if func is None:
        source = source_of(module)
        if re.search(rf"^[ \t]+def {name}\(", source, re.MULTILINE):
            fail(f"Your file has `def {name}(` but it's indented, so Python treats it as part of the "
                 f"code above it. Move `def {name}(` to the very left edge of the line.",
                 see=FUNCTIONS_SECTION)
        fail(f"I can't find a function called {name} in your file. Keep the `def {name}(...)` line "
             "from the starter file, spelled exactly like that.", see=FUNCTIONS_SECTION)
    return func


def source_of(module) -> str:
    try:
        return Path(module.__file__).read_text()
    except (OSError, TypeError, AttributeError):
        return ""


def function_source(func) -> str:
    try:
        return inspect.getsource(func)
    except (OSError, TypeError):
        return ""


def raised_in(exc) -> str | None:
    tb, name = exc.__traceback__, None
    while tb is not None:
        name = tb.tb_frame.f_code.co_name
        tb = tb.tb_next
    return name


def call_learner(what, func, *args, **kwargs):
    """func(*args, **kwargs) -> (value, error, printed). A NotImplementedError is explained."""
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            value = func(*args, **kwargs)
    except NotImplementedError as exc:
        where = raised_in(exc) or ""
        task, see = OWNER.get(where, ("", PROJECT))
        itself = what.startswith(f"{where}(")
        start = f"{where}() isn't written yet" if itself else \
            f"{what} uses {where}(), which isn't written yet"
        fail(f"{start}. Replace its `raise NotImplementedError` line with your "
             f"code{' (' + task + ')' if task else ''}.", see=see)
    except FriendlyFailure:
        raise
    except SystemExit as exc:
        return None, exc, out.getvalue().strip()
    except Exception as exc:  # noqa: BLE001 - the learner's error, judged by the caller
        return None, exc, out.getvalue().strip()
    return value, None, out.getvalue().strip()


# ---------------------------------------------------------------------------------------------
# Task 1: compose.yaml, read without starting anything


def compose_path(work: Path) -> Path:
    path = work / "compose.yaml"
    others = [n for n in ("compose.yml", "docker-compose.yml", "docker-compose.yaml")
              if (work / n).is_file()]
    if others:
        fail(f"I found {others[0]} in work/{SLUG}/. This module's file is called compose.yaml: put "
             f"your services there and delete {others[0]}.", see=COMPOSE)
    if not path.is_file():
        fail(f"I can't find work/{SLUG}/compose.yaml. Did you run `uv run course start {SLUG}`? If "
             "you deleted it, create it again.", see=TASK1)
    return path


def load_compose(work: Path) -> dict:
    path = compose_path(work)
    text = path.read_text(encoding="utf-8", errors="replace")
    if "\t" in text:
        line = next(n for n, row in enumerate(text.splitlines(), 1) if "\t" in row)
        fail(f"compose.yaml has a tab on line {line}. YAML only allows spaces for indenting: "
             "replace the tab with spaces (2 per level).", see=COMPOSE)
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f" (around line {mark.line + 1})" if mark is not None else ""
        fail(f"compose.yaml isn't valid YAML{where}: {getattr(exc, 'problem', None) or exc}. "
             "Usually that's indentation: each setting is indented 2 spaces more than the line "
             "it belongs to, and there's a space after every colon.", see=COMPOSE)
    if data is None:
        fail("compose.yaml has no services yet (it's only comments). Task 1: write the db "
             "service.", see=TASK1)
    if not isinstance(data, dict) or not isinstance(data.get("services"), dict):
        fail("compose.yaml should start with services: at the left edge, with the db service "
             "indented under it.", see=COMPOSE)
    return data


def db_service(data: dict) -> dict:
    found = data["services"]
    if "db" not in found:
        names = ", ".join(map(str, found)) or "none"
        fail(f"compose.yaml has no service called db (it has: {names}). Name the database service "
             "exactly db: the lesson's commands, and the checks, use that name.", see=COMPOSE)
    db = found["db"]
    if not isinstance(db, dict):
        fail("The db service has nothing under it. Its settings (image:, environment: ...) go on "
             "the lines under db:, indented 2 spaces more.", see=COMPOSE)
    return db


def environment(db: dict) -> dict:
    env = db.get("environment") or {}
    if isinstance(env, list):
        out = {}
        for item in env:
            key, sep, value = str(item).partition("=")
            out[key.strip()] = value if sep else None
        return out
    if isinstance(env, dict):
        return {str(k): None if v is None else str(v) for k, v in env.items()}
    fail("db's environment: should have its variables on the lines under it, like "
         "POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}.", see=COMPOSE)


VARIABLE = re.compile(r"^\$\{(\w+)(?:(:?[-?+])(.*))?\}$|^\$(\w+)$")


def check_image(db: dict) -> None:
    image = str(db.get("image") or "").strip()
    if not image:
        fail(f"The db service has no image:. Write image: {IMAGE}.", see=COMPOSE)
    if image == IMAGE:
        return
    name, _, tag = image.partition(":")
    if name in ("postgres", "library/postgres"):
        fail(f"db runs {image}, plain Postgres, which has no vector extension. Use {IMAGE}: "
             "Postgres 17 with pgvector already in it.", see=PGVECTOR)
    if name == "pgvector/pgvector":
        fail(f"db runs {image}. Pin the tag this module uses: image: {IMAGE} (without a tag you'd "
             "get whatever is newest, which can change under you).", see=COMPOSE)
    fail(f"db runs {image}. This module uses {IMAGE}: write image: {IMAGE}.", see=COMPOSE)


def check_password(db: dict) -> None:
    if db.get("env_file"):
        fail("Delete env_file: from the db service. Compose stops with an error when that file "
             "doesn't exist, and .env never exists on GitHub (it isn't committed). Compose reads "
             ".env by itself to fill in ${POSTGRES_PASSWORD}.", see=ENV)
    env = environment(db)
    if str(env.get("POSTGRES_HOST_AUTH_METHOD", "")).lower() == "trust":
        fail("Delete POSTGRES_HOST_AUTH_METHOD: trust. It turns passwords off, so anyone who can "
             "reach the database gets in.", see=ENV)
    if "POSTGRES_PASSWORD" not in env:
        fail("The db service has no POSTGRES_PASSWORD, and Postgres refuses to start without one. "
             "Under db:, add environment: and, indented under it, "
             "POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}.", see=COMPOSE)
    value = (env["POSTGRES_PASSWORD"] or "").strip()
    m = VARIABLE.match(value)
    if not value:
        fail("db's POSTGRES_PASSWORD has no value. Write POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}.",
             see=ENV)
    if not m:
        fail("db's POSTGRES_PASSWORD is written in compose.yaml itself, and compose.yaml is "
             "committed. Write POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}, so Compose fills it in "
             "from .env, which Git ignores.", see=ENV)
    name = m.group(1) or m.group(4)
    if name != "POSTGRES_PASSWORD":
        fail(f"db's POSTGRES_PASSWORD uses the variable {name}, but .env calls it "
             "POSTGRES_PASSWORD. Write POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}.", see=ENV)
    if m.group(2) in ("-", ":-") and m.group(3):
        fail("db's POSTGRES_PASSWORD has a default password after :-, in compose.yaml, which is "
             "committed. Write just ${POSTGRES_PASSWORD}.", see=ENV)


def port_entries(db: dict) -> list[tuple[str, str, str]]:
    """(address, port on your computer, port in the container) for each entry under ports:."""
    out = []
    raw = db.get("ports")
    if raw is None:
        return out
    if not isinstance(raw, list):
        fail("db's ports: is a list: each entry on its own line under it, starting with - , like "
             "- \"127.0.0.1:${DB_PORT}:5432\".", see=PORT)
    for p in raw:
        if isinstance(p, dict):
            out.append((str(p.get("host_ip") or ""), str(p.get("published") or ""),
                        str(p.get("target") or "")))
            continue
        text = str(p)
        if isinstance(p, int) or re.fullmatch(r"\d+", text):
            out.append(("", "", text))
            continue
        # "${DB_PORT}:5432" or "127.0.0.1:${DB_PORT}:5432": split on colons outside ${...}
        parts = re.findall(r"(?:\$\{[^}]*\}|[^:])+", text)
        if len(parts) == 3:
            out.append((parts[0], parts[1], parts[2]))
        elif len(parts) == 2:
            out.append(("", parts[0], parts[1]))
        else:
            out.append(("", "", text))
    return out


def check_port(db: dict) -> None:
    entries = port_entries(db)
    example = "- \"127.0.0.1:${DB_PORT}:5432\""
    if not entries:
        fail("The db service has no ports:, so your Python code on your computer can't reach the "
             f"database. Under db:, add ports: with {example}.", see=PORT)
    if len(entries) > 1:
        fail(f"db publishes {len(entries)} ports. Postgres needs one: {example}.", see=PORT)
    address, host, container = entries[0]
    container = container.split("/")[0]
    if container != "5432":
        if host.strip() == "5432" or "DB_PORT" in container:
            fail("db's port is the wrong way round: the port on your computer comes first, the "
                 f"one in the container (5432) last: {example}.", see=PORT)
        fail(f"Postgres listens on 5432 inside the container, so the part after the last colon "
             f"must be 5432: {example}.", see=PORT)
    if not host:
        fail("db's port has no port on your computer, so Docker picks a random one each time. Use "
             f"the one from .env: {example}.", see=PORT)
    m = VARIABLE.match(host.strip())
    if not m:
        fail(f"db's port on your computer is written in compose.yaml ({host}). Read it from .env, "
             f"where DB_PORT is: {example}.", see=PORT)
    if (m.group(1) or m.group(4)) != "DB_PORT":
        fail(f"db's port uses the variable {m.group(1) or m.group(4)}, but .env calls it DB_PORT: "
             f"{example}.", see=PORT)
    if address not in ("127.0.0.1", "localhost"):
        where = f"on {address}" if address else "on every network your computer is on"
        fail(f"db's port is open {where}. Put 127.0.0.1: in front, so only programs on your own "
             f"computer can reach the database: {example}.", see=PORT)


def volume_mounts(db: dict) -> list[tuple[str | None, str]]:
    out = []
    for v in db.get("volumes") or []:
        if isinstance(v, dict):
            out.append((v.get("source"), str(v.get("target") or "")))
            continue
        source, sep, rest = str(v).partition(":")
        out.append((source, rest.split(":")[0]) if sep else (None, source))
    return out


def check_volume(data: dict, db: dict) -> None:
    declared = data.get("volumes") or {}
    if not isinstance(declared, dict):
        fail("The volumes: at the bottom of compose.yaml lists names with a colon after each, like "
             "pgdata:, with no - in front.", see=VOLUME)
    mounts = dict((target.rstrip("/"), source) for source, target in volume_mounts(db))
    if DATA_DIR not in mounts:
        others = [t for t in mounts if t.startswith("/var/lib/postgresql")]
        if others:
            fail(f"db mounts its volume at {others[0]}, but Postgres 17 keeps its data in {DATA_DIR}. "
                 f"Write - pgdata:{DATA_DIR}.", see=VOLUME)
        fail(f"db doesn't keep its data in a named volume, so `docker compose down` would throw "
             f"your table away. Under db:, add volumes: with - pgdata:{DATA_DIR}, and at the "
             "bottom of compose.yaml, at the left edge, volumes: with pgdata: under it.", see=VOLUME)
    source = mounts[DATA_DIR]
    if not source:
        fail(f"- {DATA_DIR} on its own makes a volume with no name. Give it one: "
             f"- pgdata:{DATA_DIR}.", see=VOLUME)
    if source.startswith((".", "/", "~", "$")):
        fail(f"db keeps its data in the folder {source} on your computer (a bind mount), where Git "
             f"sees it. Use a named volume: - pgdata:{DATA_DIR}.", see=VOLUME)
    if source not in declared:
        fail(f"db uses the volume {source}, but it isn't declared. At the bottom of compose.yaml, "
             f"at the left edge, add:\nvolumes:\n  {source}:", see=VOLUME)
    options = declared.get(source)
    if isinstance(options, dict) and (options.get("external") or options.get("name")):
        fail(f"Delete the external:/name: settings under the {source} volume. Without them Compose "
             "names the volume after your project, so the checks' own copy never touches your data.",
             see=VOLUME)


def check_health(db: dict) -> None:
    example = "test: [\"CMD\", \"pg_isready\", \"-h\", \"localhost\", \"-U\", \"postgres\"]"
    hc = db.get("healthcheck")
    if not isinstance(hc, dict):
        fail("The db service has no healthcheck:, so nothing can tell when Postgres is ready. Under "
             f"db:, add healthcheck: with {example} and interval: 2s.", see=HEALTH)
    test = hc.get("test")
    command = " ".join(map(str, test)) if isinstance(test, list) else str(test or "")
    if hc.get("disable") or not command or command.strip() == "NONE":
        fail(f"db's healthcheck: has no test:. Write {example}.", see=HEALTH)
    if isinstance(test, list) and len(test) > 1 and test[0] == "CMD" and len(str(test[1]).split()) > 1:
        fail(f"db's health check has the whole command, {str(test[1])!r}, as ONE item after \"CMD\". "
             f"Write one word per item: {example}.", see=HEALTH)
    if "pg_isready" not in command and "psql" not in command:
        fail(f"db's health check runs {command!r}, which doesn't ask Postgres anything. Use "
             f"{example}.", see=HEALTH)


def check_compose(work: Path) -> None:
    """compose.yaml: every Task 1 rule, first problem first."""
    data = load_compose(work)
    db = db_service(data)
    check_image(db)
    if db.get("container_name"):
        fail("Delete container_name: from db. With a fixed name, a second copy of the project "
             "(like the checks' own) can't start next to yours.", see=COMPOSE)
    check_password(db)
    check_port(db)
    check_volume(data, db)
    check_health(db)


def check_env_example(work: Path) -> None:
    example = work / ".env.example"
    if not example.is_file():
        fail(f".env.example is missing from work/{SLUG}/. It shows which settings .env needs, so "
             f"it's committed. Get it back: cp modules/{SLUG}/starter/.env.example work/{SLUG}/",
             see=ENV)
    lines = dict(line.split("=", 1) for line in example.read_text().splitlines()
                 if "=" in line and not line.lstrip().startswith("#"))
    shown = lines.get("POSTGRES_PASSWORD", "").strip()
    expect(shown == PLACEHOLDER,
           f".env.example says POSTGRES_PASSWORD={shown}, but it should still say "
           f"POSTGRES_PASSWORD={PLACEHOLDER}. .env.example is committed, so it only ever holds a "
           "placeholder: put it back, and keep your own password in .env.", see=ENV)


def compose_problem(work: Path) -> str | None:
    try:
        check_compose(work)
    except FriendlyFailure as failure:
        return failure.friendly
    return None


# ---------------------------------------------------------------------------------------------
# The database: started once per check run, removed at the end (conftest.py calls close())


class _Database:
    def __init__(self):
        self.stack = contextlib.ExitStack()
        self.project = None
        self.failure: FriendlyFailure | None = None
        self.password = secrets.token_hex(16)
        self.port = 0
        self.made: set[str] = set()
        self.sample = None

    def url(self, name: str = "postgres") -> str:
        return f"postgresql://postgres:{self.password}@127.0.0.1:{self.port}/{name}"


_DB = _Database()


def close() -> None:
    _DB.stack.close()


def database() -> _Database:
    """The learner's compose.yaml, running (started on first use). Fails kindly if it can't."""
    if _DB.project is not None:
        return _DB
    if _DB.failure is not None:
        raise _DB.failure
    work = work_dir()
    problem = compose_problem(work)
    if problem:
        fail("Not tried yet: this check starts your database from compose.yaml, once every other "
             "check in Task 1 passes. Fix that first.", see=TASK1)
    try:
        project = _DB.stack.enter_context(compose_project(
            work, publish={"db": 5432}, see=TASK1,
            env={"POSTGRES_PASSWORD": _DB.password, "DB_PORT": "5433"}))
        _DB.port = project.port("db", 5432)
        _wait_for_postgres(project)
    except FriendlyFailure as failure:
        _DB.failure = failure
        raise
    _DB.project = project
    return _DB


def _wait_for_postgres(project) -> None:
    import psycopg

    deadline = time.monotonic() + 60
    while True:
        try:
            with psycopg.connect(_DB.url(), connect_timeout=5):
                return
        except psycopg.OperationalError as err:
            if time.monotonic() > deadline:
                fail(f"Your database started, but Postgres doesn't accept connections: "
                     f"{str(err).strip().splitlines()[0]}\nIts last log lines:\n"
                     f"{project.logs('db')[-1500:]}", see=TASK1)
            time.sleep(1)


def admin():
    """A connection to the checks' database server, as postgres, in autocommit mode."""
    import psycopg

    return psycopg.connect(database().url(), autocommit=True)


def fresh_database(name: str) -> str:
    """An empty database called `name` (made again if it's there). Gives back its URL."""
    db = database()
    with admin() as conn:
        conn.execute(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)")
        conn.execute(f"CREATE DATABASE {name}")
    return db.url(name)


def open_db(url: str, vector: bool = True):
    """The checks' own connection: autocommit, with the vector extension and type ready."""
    import psycopg
    from pgvector.psycopg import register_vector

    conn = psycopg.connect(url, autocommit=True)
    if vector:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        register_vector(conn)
    return conn


REFERENCE_TABLE = """CREATE TABLE chunks (
    id        text PRIMARY KEY,
    lesson    text NOT NULL,
    title     text NOT NULL,
    track     text NOT NULL,
    text      text NOT NULL,
    embedding vector(384) NOT NULL
)"""


def fill_reference(conn, chunks: list[dict]) -> None:
    """The contract's table, filled by the checks themselves (not the learner's code)."""
    conn.execute(REFERENCE_TABLE)
    conn.execute("CREATE INDEX ON chunks USING hnsw (embedding vector_cosine_ops)")
    from course.embeddings import embed

    vectors = embed([c["text"] for c in chunks])
    with conn.cursor() as cur:
        cur.executemany("INSERT INTO chunks VALUES (%s, %s, %s, %s, %s, %s)",
                        [(c["id"], c["lesson"], c["title"], c["track"], c["text"], v)
                         for c, v in zip(chunks, vectors)])


def sample_database() -> str:
    """A database holding the sample chunks in the contract's table, filled by the checks."""
    if _DB.sample is None:
        url = fresh_database("sample")
        with open_db(url) as conn:
            fill_reference(conn, sample_chunks())
        _DB.sample = url
    return _DB.sample


def reference_search(conn, query: str, k: int = 5, track: str | None = None,
                     farthest: bool = False) -> list[dict]:
    """The checks' own search over the same rows: [{"id", "track", "similarity"}, ...]."""
    from course.embeddings import embed

    vector = embed([query])[0]
    where = "WHERE track = %(track)s" if track is not None else ""
    order = "DESC" if farthest else ""
    rows = conn.execute(
        f"SELECT id, track, 1 - (embedding <=> %(v)s) FROM chunks {where} "
        f"ORDER BY embedding <=> %(v)s {order} LIMIT %(k)s",
        {"v": vector, "track": track, "k": k}).fetchall()
    return [{"id": r[0], "track": r[1], "similarity": float(r[2])} for r in rows]


# ---------------------------------------------------------------------------------------------
# Explaining errors


def db_error_hint(exc: BaseException, track: str | None = None) -> str | None:
    """The best explanation of a database error the learner's code raised, or None."""
    message = str(exc)
    name = type(exc).__name__
    if "does not have dimensions" in message:
        return ("The embedding column is vector, with no size, so pgvector can't index it. Give "
                f"it the model's size: embedding vector({DIMENSIONS}) NOT NULL.", TABLE)
    if "vector type not found" in message:
        return ("register_vector(conn) looks up the vector type, which only exists once the "
                "extension does. Run conn.execute(\"CREATE EXTENSION IF NOT EXISTS vector\") "
                "first, on the same connection.", CONNECTING)
    if "cannot adapt type 'ndarray'" in message or "cannot adapt type 'numpy" in message:
        return ("psycopg doesn't know how to send a numpy array. Call register_vector(conn) in "
                "connect(), after CREATE EXTENSION.", CONNECTING)
    if "expected ndim to be 1" in message:
        return ("embed([query]) gives a table with ONE row, and the query needs the row itself. "
                "Write embed(query) (one string in, one row out), or embed([query])[0].", NEAREST)
    if "operator does not exist: vector <=> " in message or "operator does not exist: vector <-> " in message:
        return ("The value you compared the embeddings with isn't a vector (it went as "
                f"{message.split('<=> ')[-1].split('<-> ')[-1].split()[0]}). Pass the numpy "
                "array from embed() itself, not .tolist() or str(...): register_vector sends it "
                "as a vector.", NEAREST)
    if name == "SyntaxError" and track and "'" in track:
        return ("The track was pasted into the SQL text (an f-string, or +), so its apostrophe "
                "broke the query. Never put values into SQL yourself: write a placeholder, "
                "WHERE track = %(track)s, and pass the value in the parameters.", PLACEHOLDERS)
    if "placeholders but" in message and "parameters were passed" in message:
        return ("Each placeholder in the SQL needs one value, in order. With named placeholders, "
                "%(vector)s, %(track)s and %(k)s, you pass one dictionary and each name can appear "
                "twice.", PLACEHOLDERS)
    if name == "UndefinedTable":
        return ("The table is called chunks, as in the lesson's CREATE TABLE.", TABLE)
    if name == "UndefinedColumn":
        return ("A column name in your SQL doesn't exist. The table has id, lesson, title, track, "
                "text and embedding.", TABLE)
    if name == "UniqueViolation":
        return ("A chunk id was inserted twice. Each id is the PRIMARY KEY, so it may appear only "
                "once: insert each chunk once.", TABLE)
    if "the connection is closed" in message:
        return ("The connection was already closed. If you wrote `with psycopg.connect(...) as "
                "conn:` inside connect(), the connection closes when that block ends: write "
                "conn = psycopg.connect(...) instead, and return conn.", CONNECTING)
    return None


def explain_crash(what: str, exc: BaseException, see: str, track: str | None = None) -> None:
    head = f"{what} crashed with {type(exc).__name__}: {str(exc).strip()[:500]}\n"
    hint = db_error_hint(exc, track)
    if hint:
        fail(head + hint[0], see=hint[1])
    if isinstance(exc, SystemExit):
        fail(f"{what} stopped the program: {exc}", see=see)
    if isinstance(exc, KeyError) and exc.args and exc.args[0] in ("id", "lesson", "title",
                                                                   "track", "text"):
        fail(head + "A chunk is a dict with the keys id, lesson, title, track and text.", see=TABLE)
    if isinstance(exc, NameError):
        m = re.search(r"name '(\w+)' is not defined", str(exc))
        if m and m.group(1) in ("psycopg", "register_vector", "dict_row", "BaseModel", "ConfigDict",
                                "Literal", "os", "httpx"):
            fail(head + f"Keep the import lines at the top of the file, as the starter has them: "
                 f"{m.group(1)} comes from there.", see=PROJECT)
    fail(head + "Try the same call yourself (see Try your function) and read the error from the "
         "bottom up.", see=READING)


# ---------------------------------------------------------------------------------------------
# Judging search results


def rows_of(what: str, rows, see: str) -> list[dict]:
    """rows must be a list of dicts with an id and a similarity."""
    if rows is None:
        fail(f"{what} gave back None, so no `return` line ran. Give back the rows: "
             "return cur.fetchall().", see=see)
    if hasattr(rows, "fetchall"):
        fail(f"{what} gave back the cursor itself. Give back its rows: return cur.fetchall().",
             see=see)
    if not isinstance(rows, list):
        fail(f"{what} gave back a {type(rows).__name__}, but it should give back a list of rows "
             "(cur.fetchall() gives one).", see=see)
    for row in rows:
        if isinstance(row, tuple):
            fail(f"{what} gave back rows like {str(row)[:120]}: tuples, so the caller can't ask for "
                 "row[\"id\"]. Open the cursor with dict_row: "
                 "with conn.cursor(row_factory=dict_row) as cur:.", see=NEAREST)
        if not isinstance(row, dict):
            fail(f"{what} gave back {str(row)[:120]} as a row, but each row should be a dict.",
                 see=NEAREST)
        missing = [k for k in ("id", "title", "track", "similarity") if k not in row]
        if missing:
            how = (" Give the score its name in the SELECT: 1 - (embedding <=> %(vector)s) AS "
                   "similarity." if "similarity" in missing else "")
            fail(f"{what} gave back rows without {', '.join(missing)} (a row has: "
                 f"{', '.join(map(str, row))}). SELECT id, lesson, title, track, text, and the "
                 f"similarity.{how}", see=NEAREST)
    return rows


def expect_results(module, what: str, rows, conn, query: str, k: int, track, see: str) -> None:
    """The learner's rows must be the checks' own nearest k, most similar first, with cosine
    similarity as the score."""
    rows = rows_of(what, rows, see)
    want = reference_search(conn, query, k, track)
    ids = [r["id"] for r in rows]
    want_ids = [r["id"] for r in want]
    if track is not None:
        others = sorted({str(r["track"]) for r in rows if r["track"] != track})
        if others:
            fail(f"{what} gave back chunks from {', '.join(others)}, but it asked for the track "
                 f"{track!r} only. Add a filter: WHERE track = %(track)s, when track isn't None.",
                 see=FILTERS)
    if len(rows) > k:
        fail(f"{what} gave back {len(rows)} rows, but k is {k}. End the query with "
             "LIMIT %(k)s, and pass k.", see=NEAREST)
    if not rows and want and track is None and "track" in function_source(getattr(module, "search", None)):
        fail(f"{what} gave back no rows at all. With no track, don't filter: `track = NULL` is "
             "never true in SQL, so it matches nothing. Add the WHERE only when track isn't None: "
             "if track is not None: sql += \" WHERE track = %(track)s\".", see=FILTERS)
    if len(rows) < len(want):
        fail(f"{what} gave back {len(rows)} rows, but there are {len(want)} to give "
             f"({', '.join(want_ids)}). Use LIMIT %(k)s with the k you were given.", see=NEAREST)
    try:
        sims = [float(r["similarity"]) for r in rows]
    except (TypeError, ValueError):
        fail(f"{what} gave back similarities like {rows[0]['similarity']!r}, but each should be a "
             "number.", see=NEAREST)
    want_sims = [r["similarity"] for r in want]
    if ids != want_ids:
        far = [r["id"] for r in reference_search(conn, query, k, track, farthest=True)]
        if ids == far:
            fail(f"{what} gave back the LEAST similar chunks ({', '.join(ids)}). The smallest "
                 "distance is the most similar, so sort small to large: "
                 "ORDER BY embedding <=> %(vector)s, with no DESC.", see=NEAREST)
        close = len(ids) == len(want_ids) and all(abs(a - b) < 0.005 for a, b in zip(sims, want_sims))
        if not close:
            fail(f"{what} gave back {', '.join(ids)}, but the {k} chunks nearest to {query!r} are "
                 f"{', '.join(want_ids)}, in that order. Embed the query with embed(query), and "
                 "sort by its cosine distance: ORDER BY embedding <=> %(vector)s LIMIT %(k)s.",
                 see=NEAREST)
    if all(abs(a - b) < 0.01 for a, b in zip(sims, want_sims)):
        return
    if all(abs(a - (1 - b)) < 0.01 for a, b in zip(sims, want_sims)):
        fail(f"{what} gave back {sims[0]:.2f} as the first similarity, but that's the cosine "
             f"DISTANCE (the right similarity is {want_sims[0]:.2f}). Similarity is 1 minus the "
             "distance: 1 - (embedding <=> %(vector)s) AS similarity.", see=NEAREST)
    code = function_source(getattr(module, "search", None))
    for op, what_op in (("<->", "Euclidean (L2) distance"), ("<#>", "negative inner product")):
        if op in code:
            fail(f"{what} gave back {sims[0]:.2f} as the first similarity, but its cosine "
                 f"similarity is {want_sims[0]:.2f}. Your search uses {op}, the {what_op}. For "
                 "cosine, use <=> (and its similarity is 1 - (embedding <=> %(vector)s)), which "
                 "is also what the HNSW index with vector_cosine_ops speeds up.", see=NEAREST)
    fail(f"{what} gave back the similarities {', '.join(f'{s:.2f}' for s in sims)}, but the "
         f"cosine similarities are {', '.join(f'{s:.2f}' for s in want_sims)}. Use "
         "1 - (embedding <=> %(vector)s) AS similarity.", see=NEAREST)


SEARCH_SQL: list[str] = []  # the SQL the learner's last search() ran, statement by statement


def _query_text(query, conn) -> str:
    if isinstance(query, bytes):
        return query.decode("utf-8", errors="replace")
    if hasattr(query, "as_string"):  # psycopg.sql.SQL / Composed
        try:
            return query.as_string(conn)
        except Exception:  # noqa: BLE001 - only used to judge the SQL's shape
            return str(query)
    return str(query)


@contextlib.contextmanager
def recording_sql(conn):
    """While it's open, every statement run on conn (conn.execute, or any cursor of conn) is
    added to SEARCH_SQL."""
    import psycopg

    SEARCH_SQL.clear()

    def note(query):
        SEARCH_SQL.append(_query_text(query, conn))

    class Recording(psycopg.Cursor):
        def execute(self, query, *args, **kwargs):
            note(query)
            return super().execute(query, *args, **kwargs)

        def executemany(self, query, *args, **kwargs):
            note(query)
            return super().executemany(query, *args, **kwargs)

        def stream(self, query, *args, **kwargs):
            note(query)
            return super().stream(query, *args, **kwargs)

    class RecordingServer(psycopg.ServerCursor):
        def execute(self, query, *args, **kwargs):
            note(query)
            return super().execute(query, *args, **kwargs)

    saved = conn.cursor_factory, conn.server_cursor_factory
    conn.cursor_factory, conn.server_cursor_factory = Recording, RecordingServer
    try:
        yield
    finally:
        conn.cursor_factory, conn.server_cursor_factory = saved


def run_search(module, conn, query: str, **kwargs):
    search = get_function(module, "search")
    shown = "".join(f", {k}={v!r}" for k, v in kwargs.items())
    what = f"search(conn, {query!r}{shown})"
    with recording_sql(conn):
        rows, error, _ = call_learner(what, search, conn, query, **kwargs)
    if error is not None:
        explain_crash(what, error, TASK3, kwargs.get("track"))
    return what, rows


# ---------------------------------------------------------------------------------------------
# Judging search's SQL: the database ranks, filters and limits, so an index can do the work


def _flat(sql: str) -> str:
    """sql without comments or double quotes, on one line, single-spaced."""
    sql = re.sub(r"--[^\n]*", " ", sql)
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.DOTALL)
    return re.sub(r"\s+", " ", sql.replace('"', "")).strip()


def _split_top(text: str, sep: str = ",") -> list[str]:
    """text split on sep, but not inside brackets."""
    parts, depth, start = [], 0, 0
    for i, c in enumerate(text):
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
        elif c == sep and depth == 0:
            parts.append(text[start:i].strip())
            start = i + 1
    parts.append(text[start:].strip())
    return parts


def _unwrap(text: str) -> str:
    """text without brackets around the whole of it."""
    text = text.strip()
    while text.startswith("(") and text.endswith(")"):
        depth = 0
        for i, c in enumerate(text):
            depth += c == "("
            depth -= c == ")"
            if depth == 0 and i < len(text) - 1:
                return text  # "(a) <=> (b)": the brackets aren't around all of it
        text = text[1:-1].strip()
    return text


def _order_clauses(sql: str) -> list[tuple[int, int, bool]]:
    """Each ORDER BY in sql (lower case): where its sort keys start and end, and whether a LIMIT
    or FETCH follows them."""
    out = []
    for m in re.finditer(r"\border by ", sql):
        i = j = m.end()
        depth = 0
        while j < len(sql):
            c = sql[j]
            if c == "(":
                depth += 1
            elif c == ")":
                if depth == 0:
                    break  # the end of a sub-query
                depth -= 1
            elif depth == 0 and (c == ";" or re.match(r" (limit|offset|fetch) ", sql[j:])):
                break
            j += 1
        out.append((i, j, bool(re.match(r" (limit|fetch) ", sql[j:]))))
    return out


def _select_items(sql: str) -> list[str]:
    m = re.match(r"(?:with .*? )?select (?:distinct )?(.*?) from (?:\w+\.)?chunks\b", sql)
    return _split_top(m.group(1)) if m else []


def _is_distance(expr: str, items: list[str]) -> bool:
    """expr sorts by the cosine distance, smallest first: embedding <=> ... (either way round,
    in brackets or not, ASC or not), or the name or number of a SELECT column that is that."""
    expr = re.sub(r" asc$| nulls (first|last)$", "", expr.strip()).strip()
    if expr.endswith(" desc"):
        return False
    expr = _unwrap(expr)
    if re.fullmatch(r"\d+", expr):
        n = int(expr)
        return 1 <= n <= len(items) and _is_distance(re.sub(r" as \w+$", "", items[n - 1]), [])
    if re.fullmatch(r"\w+", expr):
        for item in items:
            m = re.fullmatch(r"(.+?) (?:as )?(\w+)", item)
            if m and m.group(2) == expr and _is_distance(m.group(1), []):
                return True
        return False
    sides = expr.split("<=>")
    if len(sides) != 2:
        return False
    column = re.compile(r"(\w+\.)?embedding")
    return any(column.fullmatch(_unwrap(side)) for side in sides)


def search_sql_problem(statements: list[str], track) -> str | None:
    """None if one of the statements search() ran ranks, filters and limits in SQL, the way the
    HNSW index needs; otherwise what's wrong with the last SELECT ... FROM chunks it ran."""
    selects = [_flat(s) for s in statements]
    selects = [s for s in selects if re.match(r"(with|select)\b", s.lower())
               and re.search(r"\bfrom (\w+\.)?chunks\b", s.lower())]
    if not selects:
        return None  # nothing seen: a cursor the checks can't watch, so don't judge
    problem = None
    for sql in selects:
        problem = _one_select_problem(sql, track)
        if problem is None:
            return None
    return problem


PLACEHOLDER_RE = r"(%s|%\(\w+\)s)(::\w+)?"


def _one_select_problem(shown: str, track) -> str | None:
    sql = shown.lower()  # the same length, so a place in one is the same place in the other
    clauses = [(sql[i:j].strip(), shown[i:j].strip(), limited)
               for i, j, limited in _order_clauses(sql)]
    items = _select_items(sql)
    if not clauses:
        return ("Its SQL has no ORDER BY, so Postgres didn't rank the chunks: your Python code "
                "did. Let the database rank them, nearest first: ORDER BY embedding <=> "
                "%(vector)s LIMIT %(k)s. Only then can the HNSW index do the work on a big table.")
    ranked = [limited for keys, _, limited in clauses if _is_distance(_split_top(keys)[0], items)]
    if not ranked:
        keys = clauses[-1][1]
        return (f"Its SQL sorts with ORDER BY {keys}. That can give the same order, but the index "
                "only helps when you sort by the distance itself, smallest first: ORDER BY "
                "embedding <=> %(vector)s, with no DESC and nothing around it.")
    if not any(ranked):
        return ("Its SQL has no LIMIT, so Postgres sends back every row, and your Python code "
                "keeps the first k. Let the database stop after k: ORDER BY embedding <=> "
                "%(vector)s LIMIT %(k)s (and the index needs a LIMIT).")
    if track is not None:
        column = r"(\w+\.)?track"
        if re.search(rf"\b{column} ?= ?'", sql):
            return ("Its SQL has the track pasted into it, as text. Never put values into SQL "
                    "yourself: write a placeholder, WHERE track = %(track)s, and pass the value "
                    "in the parameters.")
        if not re.search(rf"\b{column} ?= ?{PLACEHOLDER_RE}|{PLACEHOLDER_RE} ?= ?{column}\b", sql):
            return ("Its SQL has no WHERE track = %(track)s, so Postgres ranked every track, and "
                    "the filter happened afterwards, in Python. Filter in SQL: add "
                    "WHERE track = %(track)s when track isn't None.")
    return None


def expect_search_sql(what: str, track=None) -> None:
    """search()'s last run ranked, filtered and limited in SQL (see search_sql_problem)."""
    problem = search_sql_problem(SEARCH_SQL, track)
    if problem:
        see = FILTERS if "WHERE track" in problem or "pasted" in problem else NEAREST
        fail(f"{what} gave back the right chunks, but not the way the lesson does it. {problem}",
             see=see)
