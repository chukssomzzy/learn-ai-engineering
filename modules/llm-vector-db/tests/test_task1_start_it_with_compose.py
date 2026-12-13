"""Start it with Compose"""

from _checks import ENV, IMAGE, PGVECTOR, SLUG, admin, check_compose, check_env_example

from course.testing import expect_env_not_tracked, expect_no_keys_committed, fail, work_dir


def test_compose_file():
    """compose.yaml runs pgvector as db, with the password and port from .env, a named volume and a health check"""
    check_compose(work_dir())


def test_env_stays_out_of_git():
    """your .env file (and any real key or password) stays out of Git"""
    check_env_example(work_dir())
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(see=ENV, paths=[f"work/{SLUG}"])


def test_database_starts_with_pgvector():
    """your compose.yaml starts a healthy Postgres that has the vector extension"""
    import psycopg

    with admin() as conn:
        try:
            conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        except psycopg.Error as err:
            fail(f"Your database started, but CREATE EXTENSION vector failed: {err}. Is the image "
                 f"{IMAGE}?", see=PGVECTOR)
