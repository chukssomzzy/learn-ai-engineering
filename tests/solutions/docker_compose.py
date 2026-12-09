"""Reference solution for docker-compose: the library app on Postgres, built in 5 tasks.

compose.yaml is assembled from PARTS, so a test can swap one part for a mistaken version with
`write(learner, db_health="...")`. Each part is indented exactly as it sits in the file.
"""

from pathlib import Path

SLUG = "docker-compose"
PASSWORD = "learner-real-password-42"  # lives only in the learner's .env, which git ignores

PARTS = {
    "top": "services:\n",
    "db": """\
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
""",
    "db_health": """\
    healthcheck:
      test: ["CMD", "pg_isready", "-h", "localhost", "-U", "postgres"]
      interval: 2s
      timeout: 5s
      retries: 15
""",
    "db_volumes": """\
    volumes:
      - pgdata:/var/lib/postgresql/data
      - ./seed:/docker-entrypoint-initdb.d:ro
""",
    "app": """\

  app:
    build: ./app
    environment:
      DB_HOST: db
      DB_PASSWORD: ${POSTGRES_PASSWORD}
    ports:
      - "8000:8000"
""",
    "app_depends": """\
    depends_on:
      db:
        condition: service_healthy
""",
    "bottom": """\

volumes:
  pgdata:
""",
}

SEED = """\
INSERT INTO books (title, author, year) VALUES
    ('Dune', 'Frank Herbert', 1965),
    ('Emma', 'Jane Austen', 1815),
    ('The Hobbit', 'J.R.R. Tolkien', 1937);
"""

# Only Tasks 1-3: no volume, no seed.
REQUIRED = dict(db_volumes="", bottom="")


def work(learner: Path) -> Path:
    return learner / "work" / SLUG


def compose(**replace: str) -> str:
    parts = {**PARTS, **replace}
    return "".join(parts.values())


def write(learner: Path, seed: str | None = SEED, gitignore: str = ".env\n", **replace: str) -> None:
    """Everything a learner does: compose.yaml, .env (never committed), .gitignore, a seed file."""
    w = work(learner)
    (w / "compose.yaml").write_text(compose(**replace))
    (w / ".env").write_text(f"POSTGRES_PASSWORD={PASSWORD}\n")
    (w / ".gitignore").write_text(gitignore)
    if seed is not None:
        (w / "seed" / "02-books.sql").write_text(seed)


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    write(learner)


def solve_required(learner: Path) -> None:
    """Tasks 1-3 only."""
    write(learner, seed=None, **REQUIRED)
