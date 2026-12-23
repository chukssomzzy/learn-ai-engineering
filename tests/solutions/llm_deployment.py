"""Reference solution for llm-deployment: ship the course assistant, in 6 tasks (Tasks 1-5
required, 6 optional). Task 5 is the real deployment: its record is deploy_run.json, which the
learner's smoke.py writes after testing their service on Render (made up here, never deployed).

The learner writes pyproject.toml, uv.lock, Dockerfile and .dockerignore (Task 1), compose.yaml
and three functions in store.py plus one in index.py (Task 2), render.yaml and one line of
app.py (Task 3), .github/workflows/deploy.yml (Task 4), three functions in smoke.py (Task 5) and
one more (Task 6). `build_*(**parts)` swap a part for other code, and `files(task, **changes)`
gives every file as it is after a task, so a module test can plant one mistake and keep
everything else right.
"""

import json
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SLUG = "llm-deployment"
STARTER = ROOT / f"modules/{SLUG}/starter"
WORK = f"work/{SLUG}"
WORKFLOW = ".github/workflows/deploy.yml"
URL = "https://course-assistant-x1y2.onrender.com"


def starter(name: str) -> str:
    return (STARTER / name).read_text()


def _between(text: str, start: str, end: str) -> str:
    begin = text.index(start)
    return text[begin:text.index(end, begin)]


SECTION = "# ---------------------------------------------------------------------------------------------\n"

# ---------------------------------------------------------------------------------------------
# Task 1: the image

PYPROJECT = """[project]
name = "course-assistant"
version = "1.0.0"
description = "The course assistant's API, as a service"
requires-python = ">=3.12"
dependencies = [
    "fastapi>=0.168.3",
    "uvicorn>=0.58.0",
    "httpx>=0.29.0",
    "psycopg[binary]>=3.3.10",
    "python-dotenv>=1.2.4",
]
"""

# What `uv lock` writes, cut down to what the checks read: each package's name and version.
# (A module test makes a real one with `uv lock` before it builds the image.)
LOCKED = {"annotated-doc": "0.0.7", "annotated-types": "0.8.0", "anyio": "4.16.0",
          "certifi": "2026.11.20", "click": "8.5.1", "course-assistant": "1.0.0",
          "fastapi": "0.168.3", "h11": "0.16.0", "httpcore": "1.0.9", "httpx": "0.29.0",
          "idna": "3.22", "opentelemetry-api": "1.46.2", "psycopg": "3.3.10",
          "psycopg-binary": "3.3.10", "pydantic": "2.14.4", "pydantic-core": "2.50.5",
          "python-dotenv": "1.2.4", "starlette": "1.11.2", "typing-extensions": "4.16.0",
          "typing-inspection": "0.4.5", "tzdata": "2026.6", "uvicorn": "0.58.0"}


def uv_lock(packages: dict | None = None) -> str:
    lines = ["version = 1", "revision = 3", 'requires-python = ">=3.12"', ""]
    for name, version in sorted((packages or LOCKED).items()):
        lines += ["[[package]]", f'name = "{name}"', f'version = "{version}"', ""]
    return "\n".join(lines)


DOCKERFILE = """# Stage 1: install the dependencies, with uv
FROM python:3.12.16-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=0
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

# Stage 2: what runs. Python, the installed packages and the code, nothing else
FROM python:3.12.16-slim
RUN useradd --create-home --uid 10001 app
WORKDIR /app
COPY --from=build /app/.venv /app/.venv
COPY app.py assistant.py store.py ./
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
USER app
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \\
  CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/health' % os.environ.get('PORT', '10000'), timeout=4)"
CMD ["sh", "-c", "exec uvicorn app:app --host 0.0.0.0 --port ${PORT:-10000}"]
"""

DOCKERIGNORE = """.env
.env.*
.git
.venv
__pycache__/
deploy_run.json
"""

# ---------------------------------------------------------------------------------------------
# Task 2: Compose, store.py and index.py

COMPOSE = """services:
  api:
    build: .
    ports:
      - "127.0.0.1:8000:10000"
    env_file:
      - path: ../../.env
        required: false
    environment:
      DATABASE_URL: postgresql://postgres:${POSTGRES_PASSWORD}@db:5432/postgres
      LLM_EMBED_DIMENSIONS: "768"
      ASSISTANT_API_KEYS: ${ASSISTANT_API_KEYS}
    depends_on:
      db:
        condition: service_healthy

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

STORE_STARTER = starter("store.py")
INDEX_STARTER = starter("index.py")
SMOKE_STARTER = starter("smoke.py")
APP_STARTER = starter("app.py")

STORE_STUBS = {
    "create_table": _between(STORE_STARTER, "def create_table(", "def add_chunks("),
    "add_chunks": _between(STORE_STARTER, "def add_chunks(", "def search("),
    "search": STORE_STARTER[STORE_STARTER.index("def search("):],
}

CREATE_TABLE = '''def create_table(conn, dimensions):
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    conn.execute(f"""
        CREATE TABLE IF NOT EXISTS chunks (
            id        text PRIMARY KEY,
            lesson    text NOT NULL,
            title     text NOT NULL,
            track     text NOT NULL,
            text      text NOT NULL,
            embedding vector({int(dimensions)}) NOT NULL
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS chunks_embedding_idx "
                 "ON chunks USING hnsw (embedding vector_cosine_ops)")


'''

ADD_CHUNKS = '''def add_chunks(conn, chunks, vectors):
    rows = [(chunk["id"], chunk["lesson"], chunk["title"], chunk["track"], chunk["text"], vector)
            for chunk, vector in zip(chunks, vectors)]
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO chunks (id, lesson, title, track, text, embedding) "
            "VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT (id) DO NOTHING",
            rows,
        )


'''

SEARCH = '''def search(conn, vector, k=4):
    with conn.cursor(row_factory=dict_row) as cur:
        cur.execute(
            "SELECT id, lesson, title, track, text, 1 - (embedding <=> %(v)s::vector) AS score "
            "FROM chunks ORDER BY embedding <=> %(v)s::vector LIMIT %(k)s",
            {"v": vector, "k": k},
        )
        return cur.fetchall()
'''

STORE_PARTS = {"create_table": CREATE_TABLE, "add_chunks": ADD_CHUNKS, "search": SEARCH}

INDEX_STUB = _between(INDEX_STARTER, "def index(", SECTION + "# Running it")

INDEX = '''def index(conn, client, settings):
    store.create_table(conn, settings["embed_dimensions"])
    chunks = [chunk for lesson in assistant.load_lessons() for chunk in assistant.chunk_lesson(lesson)]
    have = {row[0] for row in conn.execute("SELECT id FROM chunks")}
    new = [chunk for chunk in chunks if chunk["id"] not in have]
    if not new:
        return 0
    vectors = assistant.embed(client, settings["embed_model"], [chunk["text"] for chunk in new],
                              settings["embed_dimensions"])
    store.add_chunks(conn, new, vectors)
    return len(new)


'''


def build_store(**parts) -> str:
    code = STORE_STARTER
    for name, stub in STORE_STUBS.items():
        if name in parts:
            code = code.replace(stub, parts[name])
    return code


def build_index(code: str | None = INDEX) -> str:
    return INDEX_STARTER if code is None else INDEX_STARTER.replace(INDEX_STUB, code)


# ---------------------------------------------------------------------------------------------
# Task 3: render.yaml and /health's version

RENDER_YAML = """services:
  - type: web
    name: course-assistant
    runtime: docker
    plan: free
    rootDir: work/llm-deployment
    healthCheckPath: /health
    autoDeployTrigger: "off"
    envVars:
      - key: LLM_BASE_URL
        value: https://generativelanguage.googleapis.com/v1beta/openai/
      - key: LLM_MODEL
        value: gemini-3.5-flash-lite
      - key: LLM_EMBED_MODEL
        value: gemini-embedding-001
      - key: LLM_EMBED_DIMENSIONS
        value: "768"
      - key: ASSISTANT_MIN_SCORE
        sync: false
      - key: LLM_API_KEY
        sync: false
      - key: DATABASE_URL
        sync: false
      - key: ASSISTANT_API_KEYS
        sync: false
"""

VERSION_STUB = '    return os.environ.get("APP_VERSION", "dev")\n'
VERSION = '    return os.environ.get("APP_VERSION") or os.environ.get("RENDER_GIT_COMMIT") or "dev"\n'


def build_app(version: str | None = VERSION) -> str:
    return APP_STARTER if version is None else APP_STARTER.replace(VERSION_STUB, version)


# ---------------------------------------------------------------------------------------------
# Task 4: the deploy workflow

DEPLOY_YML = """name: Deploy

on:
  push:
    branches: [main]
    paths:
      - "work/llm-deployment/**"
      - "!work/llm-deployment/deploy_run.json"
      - ".github/workflows/deploy.yml"
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: deploy
  cancel-in-progress: true

env:
  HF_HOME: ~/.cache/huggingface

jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    env:
      LLM_BASE_URL: http://127.0.0.1:8100/v1
      LLM_API_KEY: course-test-key
      LLM_MODEL: course-model
      LLM_EMBED_MODEL: course-embed
      LLM_EMBED_DIMENSIONS: "384"
      POSTGRES_PASSWORD: ci-only-password
      DB_PORT: "5433"
      DATABASE_URL: postgresql://postgres:ci-only-password@127.0.0.1:5433/postgres
      ASSISTANT_API_KEYS: ci-only-key
      ASSISTANT_API_KEY: ci-only-key
    steps:
      - uses: actions/checkout@v7

      - uses: astral-sh/setup-uv@v7
        with:
          enable-cache: true
          python-version: "3.12"

      - name: Install, with the fake model's embedding model
        run: uv sync --frozen --group retrieval
        env:
          UV_HTTP_TIMEOUT: "300"

      - name: Restore the embedding model
        uses: actions/cache@v6
        with:
          path: ${{ env.HF_HOME }}
          key: course-models-llm-deployment

      - name: Download the embedding model (if it wasn't restored)
        run: uv run --no-sync course models llm-deployment

      - name: Build the image
        run: docker build -t course-assistant work/llm-deployment

      - name: Keep the image under its size budget
        run: |
          size=$(docker image inspect course-assistant --format '{{.Size}}')
          echo "The image is $((size / 1000000)) MB; the budget is 300 MB"
          test "$size" -lt 300000000

      - name: Start the database
        run: docker compose up -d --wait db
        working-directory: work/llm-deployment

      - name: Start the fake model
        run: uv run --no-sync course fake-llm llm-deployment --background

      - name: Index the lessons
        run: uv run --no-sync python work/llm-deployment/index.py

      - name: Start the service, from the image
        run: >-
          docker run -d --name api --network host -e PORT=8000
          -e DATABASE_URL -e LLM_BASE_URL -e LLM_API_KEY -e LLM_MODEL
          -e LLM_EMBED_MODEL -e LLM_EMBED_DIMENSIONS -e ASSISTANT_API_KEYS
          course-assistant

      - name: Smoke test
        run: uv run --no-sync python work/llm-deployment/smoke.py http://127.0.0.1:8000

      - name: The service's logs
        if: always()
        run: docker logs api || true

  deploy:
    needs: test
    runs-on: ubuntu-latest
    timeout-minutes: 15
    env:
      SERVICE_URL: https://<your service>.onrender.com
    steps:
      - uses: actions/checkout@v7

      - uses: astral-sh/setup-uv@v7
        with:
          enable-cache: true
          python-version: "3.12"

      - name: Install
        run: uv sync --frozen

      - name: Ask Render to deploy this commit
        run: curl -fsS -X POST "${RENDER_DEPLOY_HOOK_URL}&ref=${GITHUB_SHA}" > /dev/null
        env:
          RENDER_DEPLOY_HOOK_URL: ${{ secrets.RENDER_DEPLOY_HOOK_URL }}

      - name: Wait until Render serves this commit
        run: |
          for attempt in $(seq 60); do
            version=$(curl -s --max-time 60 "$SERVICE_URL/health" | python3 -c 'import json, sys; print(json.load(sys.stdin).get("version", ""))' 2>/dev/null || true)
            if [ "$version" = "$GITHUB_SHA" ]; then echo "Render serves $version"; exit 0; fi
            echo "Not yet (version: ${version:-no answer}). Trying again in 10 s."
            sleep 10
          done
          echo "Render didn't serve $GITHUB_SHA in time: read the deploy's logs on Render."
          exit 1

      - name: Smoke test
        run: uv run --no-sync python work/llm-deployment/smoke.py "$SERVICE_URL"
        env:
          ASSISTANT_API_KEY: ${{ secrets.ASSISTANT_API_KEY }}
"""

# Task 6: both smoke tests run the evals too.
SMOKE_LOCAL = "work/llm-deployment/smoke.py http://127.0.0.1:8000"
SMOKE_RENDER = 'work/llm-deployment/smoke.py "$SERVICE_URL"'
# The lesson's workflow says <your service>; the learner's (and the reference's) has a real name.
EXAMPLE_URL = "https://<your service>.onrender.com"
DEPLOY_YML_REAL = DEPLOY_YML.replace(EXAMPLE_URL, URL)

DEPLOY_YML_EVALS = (DEPLOY_YML_REAL.replace(SMOKE_LOCAL, SMOKE_LOCAL + " --evals")
                    .replace(SMOKE_RENDER, SMOKE_RENDER + " --evals"))

# ---------------------------------------------------------------------------------------------
# Tasks 5 and 6: smoke.py

SMOKE_STUBS = {
    "wait_until_up": _between(SMOKE_STARTER, "def wait_until_up(", "def check_refused("),
    "check_refused": _between(SMOKE_STARTER, "def check_refused(", "def check_answer("),
    "check_answer": _between(SMOKE_STARTER, "def check_answer(", SECTION + "# Task 6"),
    "run_evals": _between(SMOKE_STARTER, "def run_evals(", SECTION + "# Running it"),
}

WAIT_UNTIL_UP = '''def wait_until_up(service, wait=WAIT):
    started = time.monotonic()
    pause = FIRST_PAUSE
    while True:
        response = service.call("GET", "/health")
        if response is not None and response.status_code == 200:
            try:
                health = response.json()
            except ValueError:
                health = {}
            if health.get("status") == "ok":
                return time.monotonic() - started, health
        if time.monotonic() - started + pause > wait:
            got = response.status_code if response is not None else "no answer"
            raise SmokeError(f"GET /health didn't answer 200 within {wait} seconds (last: {got}).")
        time.sleep(pause)
        pause = min(pause * 2, LONGEST_PAUSE)


'''

CHECK_REFUSED = '''def check_refused(service):
    response = service.call("POST", "/ask", body={"question": QUESTION})
    status = response.status_code if response is not None else 0
    if status != 401:
        raise SmokeError(f"POST /ask without a key got {status or 'no answer'}, not 401.")
    return {"status": 401, "detail": response.json().get("detail")}


'''

CHECK_ANSWER = '''def check_answer(service, question=QUESTION):
    response = service.call("POST", "/ask", auth=True, body={"question": question})
    if response is None or response.status_code != 200:
        got = f"{response.status_code}: {response.text[:200]}" if response is not None else "no answer"
        raise SmokeError(f"POST /ask with the key got {got}")
    reply = response.json()
    if not reply.get("citations"):
        raise SmokeError(f"POST /ask answered with no citations: {reply.get('answer', '')[:200]!r}")
    return {"question": question, "status": 200, "answer_preview": reply["answer"][:200],
            "citations": reply["citations"], "model": reply.get("model"),
            "usage": reply.get("usage")}


'''

RUN_EVALS = '''def run_evals(service, cases=EVALS, threshold=EVAL_THRESHOLD):
    passed = 0
    for question, lesson in cases:
        response = service.call("POST", "/ask", auth=True, body={"question": question})
        ok_reply = response is not None and response.status_code == 200
        citations = response.json().get("citations", []) if ok_reply else []
        ok = any(citation.split("#")[0] == lesson for citation in citations)
        passed += ok
        print(f"  {'pass' if ok else 'FAIL'}  {question}  ({', '.join(citations) or 'no citations'})")
    score = passed / len(cases)
    print(f"Evals: {passed} of {len(cases)} passed ({score:.0%}).")
    if score < threshold:
        raise SmokeError(f"the evals scored {score:.0%}, under the threshold of {threshold:.0%}.")
    return score


'''

SMOKE_PARTS = {"wait_until_up": WAIT_UNTIL_UP, "check_refused": CHECK_REFUSED,
               "check_answer": CHECK_ANSWER, "run_evals": RUN_EVALS}
SMOKE_TASK5 = {k: v for k, v in SMOKE_PARTS.items() if k != "run_evals"}


def build_smoke(**parts) -> str:
    code = SMOKE_STARTER
    for name, stub in SMOKE_STUBS.items():
        if name in parts:
            code = code.replace(stub, parts[name])
    return code


# ---------------------------------------------------------------------------------------------
# The files after each task

def files(task: int, **changes) -> dict:
    """{path from the repo root: text} for every file the learner has written by the end of
    `task` (1-6). `changes` replaces one: a key is a short name (pyproject, lock, dockerfile,
    dockerignore, compose, store, index, render, app, workflow, smoke) and None deletes it."""
    out = {"pyproject": PYPROJECT, "lock": uv_lock(), "dockerfile": DOCKERFILE,
           "dockerignore": DOCKERIGNORE}
    if task >= 2:
        out.update(compose=COMPOSE, store=build_store(**STORE_PARTS), index=build_index())
    if task >= 3:
        out.update(render=RENDER_YAML, app=build_app())
    if task >= 4:
        out["workflow"] = DEPLOY_YML_REAL
    if task >= 5:
        out["smoke"] = build_smoke(**SMOKE_TASK5)
    if task >= 6:
        out.update(smoke=build_smoke(**SMOKE_PARTS), workflow=DEPLOY_YML_EVALS)
    out.update(changes)
    return {PATHS[k]: v for k, v in out.items()}


PATHS = {"pyproject": f"{WORK}/pyproject.toml", "lock": f"{WORK}/uv.lock",
         "dockerfile": f"{WORK}/Dockerfile", "dockerignore": f"{WORK}/.dockerignore",
         "compose": f"{WORK}/compose.yaml", "store": f"{WORK}/store.py",
         "index": f"{WORK}/index.py", "render": f"{WORK}/render.yaml", "app": f"{WORK}/app.py",
         "workflow": WORKFLOW, "smoke": f"{WORK}/smoke.py"}


def write(repo: Path, written: dict) -> None:
    for rel, text in written.items():
        path = repo / rel
        if text is None:
            path.unlink(missing_ok=True)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com",
                           *args], cwd=repo, capture_output=True, text=True, check=True).stdout


def deploy_record(sha: str, **changes) -> dict:
    """What smoke.py writes after testing the service deployed from commit `sha`."""
    when = (datetime.now(timezone.utc) + timedelta(seconds=5)).replace(microsecond=0)
    headers = {"content-type": "application/json", "x-request-id": "4f1c2b9a0d3e"}
    record = {
        "url": URL,
        "when": when.isoformat().replace("+00:00", "Z"),
        "cold_start_seconds": 53.4,
        "version": sha,
        "health": {"status": "ok", "version": sha},
        "unauthenticated": {"status": 401, "detail": "Missing or invalid API key."},
        "ask": {"question": "How do I undo my last commit?", "status": 200,
                "answer_preview": "Run `git reset --soft HEAD~1`: it undoes your last commit [git-undo#8].",
                "citations": ["git-undo#8", "git-undo#9"], "model": "gemini-3.5-flash-lite",
                "usage": {"prompt_tokens": 1214, "completion_tokens": 71, "total_tokens": 1285}},
        "requests": [
            {"method": "GET", "path": "/health", "status": 0, "seconds": 30.0, "auth": False,
             "headers": {}},
            {"method": "GET", "path": "/health", "status": 200, "seconds": 21.4, "auth": False,
             "headers": headers},
            {"method": "POST", "path": "/ask", "status": 401, "seconds": 0.09, "auth": False,
             "headers": {**headers, "www-authenticate": "Bearer"}},
            {"method": "POST", "path": "/ask", "status": 200, "seconds": 2.7, "auth": True,
             "headers": headers},
        ],
    }
    record.update(changes)
    return record


def write_deploy_run(repo: Path, record: dict | None = None, commit: bool = True) -> dict:
    """Commit the work so far, then a deploy_run.json for that commit (as a learner would:
    push, let Render deploy it, run the smoke test, commit the record)."""
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "--allow-empty", "-m", "Deploy the assistant")
    sha = _git(repo, "rev-parse", "HEAD").strip()
    record = record if record is not None else deploy_record(sha)
    (repo / WORK / "deploy_run.json").write_text(json.dumps(record, indent=2) + "\n")
    if commit:
        _git(repo, "add", "-A")
        _git(repo, "commit", "-q", "-m", "Deploy run")
    return record


def solve(learner: Path, task: int = 5) -> None:
    """Complete every task up to `task` (5: all required ones) in a started module."""
    write(learner, files(task))
    if task >= 5:
        write_deploy_run(learner)


def dockerfile_lines(text: str) -> list[str]:
    """The Dockerfile's instructions, one per item, continuation lines joined."""
    joined = re.sub(r"\\\n", " ", text)
    return [line.strip() for line in joined.splitlines() if line.strip() and not line.lstrip().startswith("#")]
