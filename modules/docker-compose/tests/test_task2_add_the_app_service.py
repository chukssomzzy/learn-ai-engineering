"""Add the app service"""

from _checks import (TASK2, TEST_BOOK, check_app_build, check_app_host, check_app_password,
                     check_app_ports, live, work_folder)

from course.testing import expect, fail


def test_app_is_built_from_its_folder():
    """The app service builds its image from the app folder"""
    check_app_build(work_folder())


def test_app_finds_db_by_its_service_name():
    """The app's DB_HOST is db, the database's service name"""
    check_app_host(work_folder())


def test_app_uses_the_same_password_variable():
    """The app's DB_PASSWORD is ${POSTGRES_PASSWORD}, like db's"""
    check_app_password(work_folder())


def test_app_is_published_on_port_8000():
    """The app is published on port 8000"""
    check_app_ports(work_folder())


def test_app_adds_and_lists_books():
    """The app starts, adds a book to Postgres and lists it"""
    result = live(2)
    if result.added_list is None:
        fail(result.problem("config", "build", "db", "app", "up", "time")
             or "The app didn't answer.", see=TASK2)
    title = TEST_BOOK[0]
    expect(title in result.added_list,
           f"I added {title} with python -m library add, but python -m library list doesn't show "
           f"it. It printed:\n{result.added_list.strip()}", see=TASK2)
