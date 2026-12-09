"""Keep the data in a named volume"""

from _checks import TASK4, TEST_BOOK, VOLUMES, check_volume, live, work_folder

from course.testing import expect, fail

OPTIONAL = True


def test_db_keeps_its_data_in_a_named_volume():
    """db keeps /var/lib/postgresql/data in a named volume, declared at the bottom"""
    check_volume(work_folder())


def test_books_survive_down_and_up():
    """A book added before docker compose down is still there after up"""
    result = live(4)
    if result.later_list is None:
        fail(result.problem("config", "build", "up", "db", "app", "persist", "time")
             or "The services didn't start again after down.", see=TASK4)
    expect(TEST_BOOK[0] in result.later_list,
           f"I added {TEST_BOOK[0]}, ran docker compose down (without -v) and up again, and the book "
           f"was gone. The list after up:\n{result.later_list.strip()}\n"
           "Is the named volume mounted at /var/lib/postgresql/data, under db?", see=VOLUMES)
