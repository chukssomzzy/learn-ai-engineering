"""Seed the database with sample books"""

from _checks import SEEDING, TASK5, books, check_seed, live, work_folder

from course.testing import expect, fail

OPTIONAL = True


def test_seed_files_are_mounted():
    """db mounts ./seed at /docker-entrypoint-initdb.d, and a seed file adds books"""
    check_seed(work_folder())


def test_a_new_database_starts_with_the_sample_books():
    """A brand-new database already has at least 3 books in it"""
    result = live(5)
    if result.seed_problem:
        fail(result.seed_problem, see=SEEDING)
    if result.first_list is None:
        fail(result.problem("config", "build", "up", "db", "app", "time") or "The app didn't answer.",
             see=TASK5)
    count = books(result.first_list)
    if count == 0 and result.initdb_files == "":
        fail("Postgres found no files in /docker-entrypoint-initdb.d, although your seed folder has "
             "some. Docker can't see your project folder: in Docker Desktop, Colima or Rancher, "
             "share the folder your course is in (Docker Desktop: Settings, Resources, File "
             "sharing), or move the course into your home folder.", see=TASK5)
    expect(count >= 3,
           f"A brand-new database started with {count} book{'s' if count != 1 else ''}, but your "
           f"seed should add at least 3. The app listed:\n{result.first_list.strip()}", see=TASK5)
