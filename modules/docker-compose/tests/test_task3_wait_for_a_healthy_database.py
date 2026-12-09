"""Wait for a healthy database"""

from _checks import TASK3, TEST_BOOK, check_depends_on, check_healthcheck, live, work_folder

from course.testing import expect, fail


def test_db_has_a_health_check():
    """db has a healthcheck that asks Postgres with pg_isready -h localhost"""
    check_healthcheck(work_folder())


def test_app_waits_for_a_healthy_db():
    """The app depends on db with condition: service_healthy"""
    check_depends_on(work_folder())


def test_everything_starts_with_one_up():
    """One docker compose up starts db, waits until it's healthy, then starts the app"""
    result = live(3)
    expect(result.ordered, "The checks didn't start everything at once.", see=TASK3)
    if result.problem("up"):
        fail(result.problem("up"), see=TASK3)
    if result.added_list is None:
        fail(result.problem("config", "build", "up", "app", "time") or "The app didn't answer.",
             see=TASK3)
    expect(TEST_BOOK[0] in result.added_list,
           f"Everything started, but the book I added isn't listed. The list was:\n"
           f"{result.added_list.strip()}", see=TASK3)
