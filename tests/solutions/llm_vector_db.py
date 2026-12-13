"""Reference solution for llm-vector-db: search the course lessons in pgvector, built in 5 tasks
(Tasks 1-4 required, 5 optional). Task 4 runs it on a real model: its record is live_run.json.

The learner writes compose.yaml (Task 1), five functions in search.py (Tasks 2, 3 and 5) and,
in ask.py, the SearchPlan model and two functions (Task 4). `build_search(**parts)` and
`build_ask(**parts)` swap a part for other code, so a module test can plant one mistake and keep
everything else right.
"""

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STARTER = ROOT / "modules/llm-vector-db/starter"
SEARCH_STARTER = (STARTER / "search.py").read_text()
ASK_STARTER = (STARTER / "ask.py").read_text()
WORK = "work/llm-vector-db"


def _between(text: str, start: str, end: str) -> str:
    return text[text.index(start):text.index(end)]


# ---------------------------------------------------------------------------------------------
# Task 1: compose.yaml

COMPOSE = """services:
  db:
    image: pgvector/pgvector:pg17
    environment:
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
    ports:
      - "127.0.0.1:${DB_PORT}:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD", "pg_isready", "-h", "localhost", "-U", "postgres"]
      interval: 2s
      timeout: 5s
      retries: 15

volumes:
  pgdata:
"""

# ---------------------------------------------------------------------------------------------
# search.py

SEP = "# " + "-" * 93  # the line above each part of the starter files

SEARCH_STUBS = {
    "connect": _between(SEARCH_STARTER, "def connect():", "def create_table("),
    "create_table": _between(SEARCH_STARTER, "def create_table(", "def index_chunks("),
    "index_chunks": _between(SEARCH_STARTER, "def index_chunks(", "def search("),
    "search": _between(SEARCH_STARTER, "def search(", "def update_lesson("),
    "update_lesson": _between(SEARCH_STARTER, "def update_lesson(", SEP + "\n# Running it"),
}

CONNECT = '''def connect():
    conn = psycopg.connect(database_url(), autocommit=True)
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    register_vector(conn)
    return conn


'''

CREATE_TABLE = '''def create_table(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS chunks (
            id        text PRIMARY KEY,
            lesson    text NOT NULL,
            title     text NOT NULL,
            track     text NOT NULL,
            text      text NOT NULL,
            embedding vector(384) NOT NULL
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS chunks_embedding_idx "
                 "ON chunks USING hnsw (embedding vector_cosine_ops)")


'''

INDEX_CHUNKS = '''def index_chunks(conn, chunks):
    vectors = embed([chunk["text"] for chunk in chunks])
    rows = [(chunk["id"], chunk["lesson"], chunk["title"], chunk["track"], chunk["text"], vector)
            for chunk, vector in zip(chunks, vectors)]
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO chunks (id, lesson, title, track, text, embedding) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            rows,
        )


'''

SEARCH = '''def search(conn, query, k=5, track=None):
    vector = embed(query)
    sql = ("SELECT id, lesson, title, track, text, 1 - (embedding <=> %(vector)s) AS similarity "
           "FROM chunks")
    if track is not None:
        sql += " WHERE track = %(track)s"
    sql += " ORDER BY embedding <=> %(vector)s LIMIT %(k)s"
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(sql, {"vector": vector, "track": track, "k": k})
        return cur.fetchall()


'''

UPDATE_LESSON = '''def update_lesson(conn, lesson):
    chunks = chunk_lesson(lesson)
    with conn.transaction():
        conn.execute("DELETE FROM chunks WHERE lesson = %s", (lesson["slug"],))
        index_chunks(conn, chunks)
    return len(chunks)


'''

SEARCH_PARTS = {"connect": CONNECT, "create_table": CREATE_TABLE, "index_chunks": INDEX_CHUNKS,
                "search": SEARCH, "update_lesson": UPDATE_LESSON}
SEARCH_TASK2 = dict(connect=CONNECT, create_table=CREATE_TABLE, index_chunks=INDEX_CHUNKS)
SEARCH_TASK3 = dict(SEARCH_TASK2, search=SEARCH)

# ---------------------------------------------------------------------------------------------
# ask.py

ASK_STUBS = {
    "model": "# Task 4: write the SearchPlan model here.\n",
    "plan_search": _between(ASK_STARTER, "def plan_search(", "def ask("),
    "ask": _between(ASK_STARTER, "def ask(", SEP + "\n# Running it"),
}

SEARCH_PLAN = '''class SearchPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str
    track: Literal["Git essentials", "Git, going deeper", "Python"] | None
'''

PLAN_SEARCH = '''def plan_search(client, model, request):
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": request},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "SearchPlan",
                "strict": True,
                "schema": SearchPlan.model_json_schema(),
            },
        },
    }
    reply = post_chat(client, body)
    return SearchPlan.model_validate_json(reply["choices"][0]["message"]["content"])


'''

ASK = '''def ask(conn, client, model, request, k=3):
    plan = plan_search(client, model, request)
    rows = search(conn, plan.query, k=k, track=plan.track)
    return plan, rows


'''

ASK_PARTS = {"model": SEARCH_PLAN, "plan_search": PLAN_SEARCH, "ask": ASK}


def _build(starter: str, stubs: dict, parts: dict) -> str:
    unknown = set(parts) - set(stubs) - {"extra"}
    assert not unknown, unknown
    text = starter
    for name, stub in stubs.items():
        if name in parts:
            assert stub in text, name
            text = text.replace(stub, parts[name], 1)
    return text + parts.get("extra", "")


def build_search(**parts: str) -> str:
    """search.py: the starter, with these parts filled in (stubs for the rest)."""
    return _build(SEARCH_STARTER, SEARCH_STUBS, parts)


def build_ask(**parts: str) -> str:
    """ask.py: the starter, with these parts filled in (stubs for the rest)."""
    return _build(ASK_STARTER, ASK_STUBS, parts)


SEARCH_SOLUTION = build_search(**SEARCH_PARTS)
ASK_SOLUTION = build_ask(**ASK_PARTS)


def write(learner: Path, compose: str = COMPOSE, search: dict | None = None,
          ask: dict | None = None) -> None:
    """Write compose.yaml, search.py and ask.py: the full solution unless parts are given (a
    dict given for search or ask holds the ONLY parts filled in; the rest stay stubs)."""
    work = learner / WORK
    (work / "compose.yaml").write_text(compose)
    (work / "search.py").write_text(build_search(**(SEARCH_PARTS if search is None else search)))
    (work / "ask.py").write_text(build_ask(**(ASK_PARTS if ask is None else ask)))


LIVE = f"{WORK}/live_run.json"


def live_call(preview: str, *, status: int = 200, model: str = "gemini-3.5-flash-lite") -> dict:
    """One call, as `uv run course live` records it."""
    return {"path": "/v1beta/openai/chat/completions", "status": status, "model": model,
            "response_id": "resp-1", "finish_reason": "stop",
            "usage": {"prompt_tokens": 260, "completion_tokens": 18, "total_tokens": 278},
            "reply_preview": preview, "seconds": 0.9, "message_count": 2}


LIVE_CALLS = [
    live_call('{"query": "catch an error", "track": "Python"}'),
    live_call('{"query": "resolve a merge conflict", "track": "Git essentials"}'),
    live_call('{"query": "undo a commit", "track": null}'),
]


def write_live_run(learner: Path, calls: list | None = None, commit: bool = True, **top) -> None:
    """Write live_run.json as `uv run course live` would, and commit it."""
    record = {"slug": "llm-vector-db", "when": "2026-12-12T10:00:00+00:00",
              "upstream_host": "generativelanguage.googleapis.com",
              "calls": LIVE_CALLS if calls is None else calls, **top}
    (learner / LIVE).write_text(json.dumps(record, indent=2) + "\n")
    if commit:
        git = ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com"]
        subprocess.run([*git, "add", LIVE], cwd=learner, check=True)
        subprocess.run([*git, "commit", "-q", "-m", "Live run"], cwd=learner, check=True)


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write(learner)
    write_live_run(learner)


def solve_required(learner: Path) -> None:
    """Tasks 1-4: Task 5 isn't done."""
    write(learner, search=SEARCH_TASK3)
    write_live_run(learner)
