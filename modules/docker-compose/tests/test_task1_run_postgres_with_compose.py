"""Run Postgres with Compose"""

from _checks import (TASK1, check_db_image, check_db_password, check_file, check_secrets, live,
                     work_folder)

from course.testing import expect, fail


def test_compose_file_reads():
    """compose.yaml is valid YAML, with your services under services:"""
    check_file(work_folder())


def test_db_runs_postgres_16():
    """The db service runs the postgres:16-alpine image"""
    check_db_image(work_folder())


def test_password_comes_from_a_variable():
    """db's password is ${POSTGRES_PASSWORD}, not written in compose.yaml"""
    check_db_password(work_folder())


def test_env_file_stays_out_of_git():
    """git ignores .env, and .env.example only holds the placeholder"""
    check_secrets(work_folder())


def test_postgres_answers():
    """docker compose starts the db service, and psql inside it answers"""
    result = live(1)
    if not result.db_answer:
        fail(result.problem("config", "db", "up", "time") or "The db service didn't start.", see=TASK1)
    expect("PostgreSQL 16" in result.db_answer,
           f"psql answered, but with {result.db_answer[:80]!r} instead of a PostgreSQL 16 version.",
           see=TASK1)
