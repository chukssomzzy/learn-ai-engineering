"""Talk to the Postgres database: connect, create the table, add and list books.

The connection settings come from environment variables, which compose.yaml sets:

    DB_HOST      the computer Postgres runs on. In Compose: the db service's name.
    DB_PASSWORD  the password of the postgres user.
    DB_USER      optional, default postgres
    DB_NAME      optional, default postgres
    DB_PORT      optional, default 5432

This is the same books table as in "Databases and SQL", written for Postgres:
Postgres writes its placeholders as %s (SQLite used ?), and SERIAL numbers each row.
"""

import os

import psycopg

TABLES = """
CREATE TABLE IF NOT EXISTS books (
    id SERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    author TEXT NOT NULL,
    year INTEGER
)
"""


class SetupError(Exception):
    """Something in compose.yaml (or .env) needs fixing. The message says what."""


def settings():
    """Read the connection settings from the environment variables."""
    missing = [name for name in ("DB_HOST", "DB_PASSWORD") if not os.environ.get(name)]
    if missing:
        raise SetupError(
            f"{' and '.join(missing)} {'is' if len(missing) == 1 else 'are'} not set. "
            "Give the app service an environment: section in compose.yaml with "
            "DB_HOST: db and DB_PASSWORD: ${POSTGRES_PASSWORD}, then run docker compose up -d again."
        )
    return {
        "host": os.environ["DB_HOST"],
        "password": os.environ["DB_PASSWORD"],
        "user": os.environ.get("DB_USER", "postgres"),
        "dbname": os.environ.get("DB_NAME", "postgres"),
        "port": int(os.environ.get("DB_PORT", "5432")),
    }


def connect():
    """Open a connection to Postgres, or raise SetupError saying what to fix."""
    s = settings()
    where = f"{s['host']}:{s['port']}"
    try:
        return psycopg.connect(**s, connect_timeout=5)
    except psycopg.OperationalError as exc:
        text = str(exc)
        if s["host"] in ("localhost", "127.0.0.1", "::1"):
            raise SetupError(
                f"can't reach Postgres at {where}. Inside the app container, localhost means "
                "the app container itself, and Postgres isn't in there. Set DB_HOST to the "
                "database service's name: DB_HOST: db."
            ) from None
        if "resolve" in text or "translate host name" in text or "Name or service not known" in text:
            raise SetupError(
                f"there's no computer called '{s['host']}' on the Compose network. DB_HOST must be "
                "the database service's name exactly as it is written under services: in "
                "compose.yaml (db)."
            ) from None
        if "password authentication failed" in text:
            raise SetupError(
                f"Postgres at {where} said the password is wrong (password authentication failed "
                f"for user \"{s['user']}\"). Give both services the same variable: "
                "POSTGRES_PASSWORD: ${POSTGRES_PASSWORD} for db, and DB_PASSWORD: "
                "${POSTGRES_PASSWORD} for app. Postgres only reads its password the first time it "
                "sets up its data: if you changed the password since, run docker compose down -v "
                "(this deletes the database's data) and up -d again."
            ) from None
        if "does not exist" in text:
            raise SetupError(f"Postgres at {where} answered: {text.strip()}. Leave out DB_NAME and "
                             "DB_USER, so the app uses the defaults (postgres).") from None
        if "refused" in text or "timeout" in text.lower():
            raise SetupError(
                f"Postgres at {where} isn't accepting connections yet. It's probably still "
                "starting up: a new database takes a few seconds to set itself up. Make the app "
                "wait for it: a healthcheck on db, and depends_on with condition: "
                "service_healthy on app (Task 3)."
            ) from None
        first_line = text.strip().splitlines()[0] if text.strip() else type(exc).__name__
        raise SetupError(f"can't connect to Postgres at {where}: {first_line}") from None


def create_tables(conn):
    conn.execute(TABLES)
    conn.commit()


def add_book(conn, title, author, year):
    """Add a book and return its new id."""
    row = conn.execute(
        "INSERT INTO books (title, author, year) VALUES (%s, %s, %s) RETURNING id",
        (title, author, year),
    ).fetchone()
    conn.commit()
    return row[0]


def all_books(conn):
    """Every book, as a list of dictionaries, in the order they were added."""
    cur = conn.execute("SELECT id, title, author, year FROM books ORDER BY id")
    names = [column.name for column in cur.description]
    return [dict(zip(names, row)) for row in cur.fetchall()]
