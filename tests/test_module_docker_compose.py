"""docker-compose: the module's checks.

Most mistakes are static (compose.yaml, .gitignore, seed files): those are checked straight
through the module's _checks.py, on a throwaway repo, with no Docker needed. A few cases go
through the CLI and start real containers; they skip when Docker isn't available here.
"""

import ast
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
from helpers import ROOT, course, git, load_checks, start
from solutions import docker_compose
from solutions.docker_compose import PARTS, compose, write

MODULE = ROOT / "modules/docker-compose"
SLUG = "docker-compose"
checks = load_checks(MODULE)


def docker_works() -> bool:
    try:
        return subprocess.run(["docker", "info"], capture_output=True, stdin=subprocess.DEVNULL,
                              timeout=30).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


needs_docker = pytest.mark.skipif(not docker_works(), reason="Docker isn't available here")


@pytest.fixture
def tmp_path(tmp_path):
    """On a Mac, Docker (Colima, by default) can only bind-mount folders in your home folder,
    and the seed folder is bind-mounted. So live tests there work under ~/.cache instead."""
    if sys.platform != "darwin":
        yield tmp_path
        return
    base = Path.home() / ".cache" / "course-platform-tests"
    base.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(dir=base))
    yield folder
    shutil.rmtree(folder, ignore_errors=True)


def check(learner):
    return course(learner, "check", SLUG)


# ---------------------------------------------------------------------------------------------
# The module's files
# ---------------------------------------------------------------------------------------------

def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", (MODULE / "lesson.md").read_text(), re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 5
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"


def test_no_check_skips():
    """A skipped check counts as passed, so the module's checks must never skip."""
    for f in (MODULE / "tests").glob("*.py"):
        assert not re.search(r"pytest\.skip|mark\.skip|skipif", f.read_text()), f.name


def test_starter_is_the_ready_made_app():
    starter = MODULE / "starter"
    assert not checks._meaningful(starter / "compose.yaml")
    assert checks.env_file_lines(starter / ".env.example") == {"POSTGRES_PASSWORD": checks.PLACEHOLDER}
    assert "FROM python:3.12-slim" in (starter / "app/Dockerfile").read_text()
    assert re.fullmatch(r"psycopg\[binary\]==[\d.]+\n", (starter / "app/requirements.txt").read_text())
    # The seed's table is the app's table, so the app can use what the seed made.
    app_table = re.search(r'TABLES = """(.*?)"""', (starter / "app/library/db.py").read_text(), re.S).group(1)
    seed = (starter / "seed/01-tables.sql").read_text()
    assert " ".join(app_table.split()) + ";" in " ".join(seed.split())


def test_lesson_shows_the_reference_compose_file():
    """The lesson's compose.yaml snippets are the reference solution's, word for word."""
    lesson = (MODULE / "lesson.md").read_text()
    for name in ("db", "db_health", "app_depends", "bottom"):
        assert PARTS[name].strip("\n") in lesson, name
    task5 = lesson.split("### Task 5:")[1]
    whole = re.search(r"```yaml\n(.*?)```", task5, re.S).group(1)
    assert textwrap.dedent(whole) == compose(), "the whole file, in Task 5"


# ---------------------------------------------------------------------------------------------
# Static mistakes: one message each, no Docker
# ---------------------------------------------------------------------------------------------

def make_repo(tmp_path: Path) -> Path:
    """A learner's repo with the module started and the reference solution written."""
    repo = tmp_path / "repo"
    (repo / "work").mkdir(parents=True)
    shutil.copytree(MODULE / "starter", repo / "work" / SLUG)
    git(repo, "init", "-q", "-b", "main")
    write(repo)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "Docker Compose")
    return repo


def first_problem(repo: Path) -> str:
    found = checks.static_problem(repo / "work" / SLUG, 5)
    assert found, "expected a problem, but every static check passed"
    return found[1]


def test_reference_passes_every_static_check(tmp_path):
    assert checks.static_problem(make_repo(tmp_path) / "work" / SLUG, 5) is None


def swap(part: str, old: str, new: str) -> dict:
    assert old in PARTS[part], (part, old)
    return {part: PARTS[part].replace(old, new)}


DB_NO_ENV = PARTS["db"].replace("    environment:\n      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}\n", "")

COMPOSE_MISTAKES = {
    # Task 1: the file, the image, the password
    "starter_still_empty": (dict(top="# nothing yet\n", db="", db_health="", db_volumes="", app="",
                                 app_depends="", bottom=""), "has no services yet"),
    "tab": (swap("db", "    image:", "\timage:"), "has a tab on line"),
    "bad_indent": (swap("db", "    environment:", "     environment:"), "isn't valid YAML"),
    "missing_space_after_colon": (swap("db", "image: postgres", "image:postgres:"), "isn't valid YAML"),
    "db_at_left_edge": (dict(top="services:\n  app:\n    build: ./app\n",
                             db="db:\n  image: postgres:16-alpine\n", db_health="", db_volumes="",
                             app="", app_depends="", bottom=""),
                        "db: is at the left edge of compose.yaml, so it isn't inside services:"),
    "settings_not_indented": (dict(db=PARTS["db"].replace("\n  ", "\n")), "nothing under it"),
    "one_line_too_far_in": (swap("db", "    image:", "  image:"),
                            "is indented further than the line above it ('image: postgres:16-alpine')"),
    "typo": (swap("db", "environment:", "enviroment:"), "Did you mean environment:?"),
    "variable_as_setting": (dict(db=DB_NO_ENV + "    POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}\n"),
                            "it's an environment variable"),
    "container_name": (swap("db", "  db:\n", "  db:\n    container_name: library-db\n"),
                       "Delete container_name:"),
    "service_called_postgres": (swap("db", "  db:", "  postgres:"), "Your Postgres service is called postgres"),
    "no_image": (swap("db", "    image: postgres:16-alpine\n", ""), "The db service has no image:"),
    "unpinned": (swap("db", "postgres:16-alpine", "postgres"), "with no version (tag)"),
    "latest": (swap("db", "postgres:16-alpine", "postgres:latest"), "with no version (tag)"),
    "postgres_18": (swap("db", "postgres:16-alpine", "postgres:18-alpine"), "This course uses Postgres 16"),
    "mysql": (swap("db", "postgres:16-alpine", "mysql:8"), "it should run Postgres"),
    "no_password": (dict(db=DB_NO_ENV), "Postgres refuses to start without one"),
    "password_typo": (swap("db", "POSTGRES_PASSWORD:", "POSTGRES_PASWORD:"), "which Postgres doesn't read"),
    "password_hard_coded": (swap("db", "${POSTGRES_PASSWORD}", "s3cret-pw"), "is the password itself"),
    "password_default": (swap("db", "${POSTGRES_PASSWORD}", "${POSTGRES_PASSWORD:-postgres}"),
                         "has a default password after :-"),
    "password_other_variable": (swap("db", "${POSTGRES_PASSWORD}", "${DB_PASS}"), "uses the variable DB_PASS"),
    "password_quoted_wrong": (swap("db", "${POSTGRES_PASSWORD}", "$(POSTGRES_PASSWORD)"),
                              "should be exactly ${POSTGRES_PASSWORD}"),
    "env_file": (swap("db", "    environment:", "    env_file: .env\n    environment:"), "Delete env_file:"),
    "trust": (swap("db", "      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}\n",
                   "      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}\n      POSTGRES_HOST_AUTH_METHOD: trust\n"),
              "POSTGRES_HOST_AUTH_METHOD: trust"),
    # Task 2: the app
    "no_app": (dict(app="", app_depends=""), "no service called app yet"),
    "app_image_not_build": (swap("app", "build: ./app", "image: python:3.12-slim"), "Compose must build it"),
    "build_wrong_folder": (swap("app", "build: ./app", "build: ."), "builds from ., but"),
    "localhost": (swap("app", "DB_HOST: db", "DB_HOST: localhost"), "Inside the app's container, localhost"),
    "loopback": (swap("app", "DB_HOST: db", "DB_HOST: 127.0.0.1"), "Inside the app's container, 127.0.0.1"),
    "host_not_a_service": (swap("app", "DB_HOST: db", "DB_HOST: postgres"), "there's no service called postgres"),
    "no_host": (swap("app", "      DB_HOST: db\n", ""), "doesn't know where Postgres is"),
    "host_port": (swap("app", "DB_HOST: db\n", "DB_HOST: db\n      DB_PORT: 5433\n"), "Between containers"),
    "app_password_hard_coded": (swap("app", "DB_PASSWORD: ${POSTGRES_PASSWORD}", "DB_PASSWORD: s3cret-pw"),
                                "app's DB_PASSWORD is the password itself"),
    "no_app_password": (swap("app", "      DB_PASSWORD: ${POSTGRES_PASSWORD}\n", ""), "has no DB_PASSWORD"),
    "no_ports": (swap("app", '    ports:\n      - "8000:8000"\n', ""), "has no ports:"),
    "wrong_container_port": (swap("app", '"8000:8000"', '"8000:80"'), "listens on port 8000 inside its container"),
    "one_sided_port": (swap("app", '"8000:8000"', '"8000"'), "Docker picks a random port"),
    "port_clash": (swap("db", "    environment:", '    ports:\n      - "8000:5432"\n    environment:'),
                   "Both db and app publish port 8000"),
    # Task 3: health check and start order
    "healthcheck_one_string_after_cmd": (
        swap("db_health", '["CMD", "pg_isready", "-h", "localhost", "-U", "postgres"]',
             '["CMD", "pg_isready -h localhost -U postgres"]'),
        "write one word per item"),
    "healthcheck_command_and_args_in_one_item": (
        swap("db_health", '"pg_isready", "-h", "localhost", "-U", "postgres"]',
             '"pg_isready -h localhost", "-U", "postgres"]'),
        "write one word per item"),
    "no_healthcheck": (dict(db_health=""), "The db service has no healthcheck:"),
    "healthcheck_on_app": (dict(db_health="", app=PARTS["app"] + PARTS["db_health"]), "The healthcheck: is on app"),
    "pg_isready_without_host": (swap("db_health", '"pg_isready", "-h", "localhost",', '"pg_isready",'),
                                "runs pg_isready without -h"),
    "psql_without_host": (swap("db_health", '["CMD", "pg_isready", "-h", "localhost", "-U", "postgres"]',
                               '["CMD", "psql", "-U", "postgres", "-c", "SELECT 1"]'),
                          "runs psql without -h"),
    "psql_in_a_shell_without_host": (swap("db_health", '["CMD", "pg_isready", "-h", "localhost", "-U", "postgres"]',
                                          '["CMD-SHELL", "psql -U postgres -c \'SELECT 1\'"]'),
                                     "runs psql without -h"),
    "host_is_the_socket_folder": (swap("db_health", '"-h", "localhost"', '"-h", "/var/run/postgresql"'),
                                  "a host that is a folder (/var/run/postgresql)"),
    "host_flag_without_a_value": (swap("db_health", '"-h", "localhost", "-U"', '"-h", "-U"'),
                                  "runs pg_isready without -h"),
    "healthcheck_echo": (swap("db_health", '["CMD", "pg_isready", "-h", "localhost", "-U", "postgres"]', "echo ok"),
                         "doesn't ask Postgres anything"),
    "no_interval": (swap("db_health", "      interval: 2s\n", ""), "has no interval:"),
    "slow_interval": (swap("db_health", "interval: 2s", "interval: 30s"), "runs only every 30s"),
    "depends_short_form": (dict(app_depends="    depends_on: [db]\n"), "only waits for the db container to START"),
    "depends_started": (swap("app_depends", "service_healthy", "service_started"), "condition: service_started"),
    "no_depends_on": (dict(app_depends=""), "The app doesn't wait for the database"),
    "depends_reversed": (dict(app_depends="", db_health=PARTS["db_health"] + "    depends_on:\n      - app\n"),
                         "the wrong way round"),
    # Task 4: the named volume
    "volume_not_declared": (dict(bottom=""), "isn't declared"),
    "volume_declared_not_used": (swap("db_volumes", "      - pgdata:/var/lib/postgresql/data\n", ""),
                                 "declared at the bottom of compose.yaml but no service uses it"),
    "volume_wrong_path": (swap("db_volumes", "pgdata:/var/lib/postgresql/data", "pgdata:/var/lib/postgresql"),
                          "Postgres 16 keeps its data in"),
    "bind_mount_for_data": (swap("db_volumes", "pgdata:/var/lib/postgresql/data", "./data:/var/lib/postgresql/data"),
                            "(a bind mount)"),
    "anonymous_volume": (swap("db_volumes", "pgdata:/var/lib/postgresql/data", "/var/lib/postgresql/data"),
                         "makes a volume with no name"),
    "external_volume": (dict(bottom="\nvolumes:\n  pgdata:\n    external: true\n"), "Delete the external:"),
    "no_volume_at_all": (dict(db_volumes="    volumes:\n      - ./seed:/docker-entrypoint-initdb.d:ro\n", bottom=""),
                         "There's no named volume yet"),
    # Task 5: seeding
    "seed_not_mounted": (swap("db_volumes", "      - ./seed:/docker-entrypoint-initdb.d:ro\n", ""),
                         "db doesn't see your seed files yet"),
    "seed_without_dot_slash": (swap("db_volumes", "./seed:", "seed:"), "mounts a named volume called seed"),
    "seed_wrong_target": (swap("db_volumes", "./seed:/docker-entrypoint-initdb.d", "./seed:/seed"),
                          "Postgres only looks in /docker-entrypoint-initdb.d"),
}


def file_mistake(name):
    """Mistakes in files other than compose.yaml: (setup(repo), expected message)."""
    w = lambda repo: repo / "work" / SLUG  # noqa: E731
    return {
        "no_gitignore": (lambda repo: (w(repo) / ".gitignore").unlink(), "git doesn't ignore .env yet"),
        "gitignore_star": (lambda repo: (w(repo) / ".gitignore").write_text(".env*\n"),
                           "ignores .env.example too"),
        "env_committed": (lambda repo: (git(repo, "add", "-f", f"work/{SLUG}/.env"),
                                        git(repo, "commit", "-q", "-m", "oops")),
                          ".env is committed to git"),
        "real_password_in_example": (lambda repo: (w(repo) / ".env.example").write_text(
            f"POSTGRES_PASSWORD={docker_compose.PASSWORD}\n"), "should still say POSTGRES_PASSWORD=change-me"),
        "example_deleted": (lambda repo: (w(repo) / ".env.example").unlink(), ".env.example is missing"),
        "real_password_in_a_comment": (lambda repo: (w(repo) / "compose.yaml").write_text(
            f"# POSTGRES_PASSWORD: {docker_compose.PASSWORD}\n" + compose()),
            "Your real password (the one in .env) is written in compose.yaml, on the line"),
        "docker_compose_yml": (lambda repo: (w(repo) / "compose.yaml").rename(w(repo) / "docker-compose.yml"),
                               "this module's file is called compose.yaml"),
        "both_files": (lambda repo: shutil.copy(w(repo) / "compose.yaml", w(repo) / "docker-compose.yml"),
                       "You have both compose.yaml and docker-compose.yml"),
        "dockerfile_deleted": (lambda repo: (w(repo) / "app" / "Dockerfile").unlink(), "app/Dockerfile is missing"),
        "seed_without_inserts": (lambda repo: (w(repo) / "seed" / "02-books.sql").write_text("-- todo\n"),
                                 "no file that adds books"),
        "seed_runs_before_the_table": (lambda repo: (w(repo) / "seed" / "02-books.sql").rename(
            w(repo) / "seed" / "00-books.sql"), "runs before 01-tables.sql has made the books table"),
        "seed_txt": (lambda repo: (w(repo) / "seed" / "02-books.sql").rename(w(repo) / "seed" / "books.txt"),
                     "Rename books.txt"),
        "seed_tables_deleted": (lambda repo: (w(repo) / "seed" / "01-tables.sql").unlink(),
                                "Nothing in seed/ creates the books table"),
    }[name]


FILE_MISTAKES = ["no_gitignore", "gitignore_star", "env_committed", "real_password_in_example",
                 "example_deleted", "real_password_in_a_comment", "docker_compose_yml", "both_files",
                 "dockerfile_deleted", "seed_without_inserts", "seed_runs_before_the_table", "seed_txt",
                 "seed_tables_deleted"]


@pytest.mark.parametrize("name", COMPOSE_MISTAKES)
def test_compose_mistake_is_explained(tmp_path, name):
    replace, expected = COMPOSE_MISTAKES[name]
    repo = make_repo(tmp_path)
    (repo / "work" / SLUG / "compose.yaml").write_text(compose(**replace))
    message = first_problem(repo)
    assert expected in message, message


@pytest.mark.parametrize("name", FILE_MISTAKES)
def test_file_mistake_is_explained(tmp_path, name):
    setup, expected = file_mistake(name)
    repo = make_repo(tmp_path)
    setup(repo)
    message = first_problem(repo)
    assert expected in message, message


# ---------------------------------------------------------------------------------------------
# The .env password must only be flagged where it is the VALUE of a password setting
# ---------------------------------------------------------------------------------------------

# Words that appear in compose.yaml and .env.example themselves.
COMMON_PASSWORDS = ["postgres", "password", "alpine", "library", "healthy", "build", "localhost", "seed",
                    "pgdata", "services", "change", "real", "your", "db", "app"]


@pytest.mark.parametrize("password", COMMON_PASSWORDS)
def test_a_password_that_is_also_a_word_in_the_files_is_fine(tmp_path, password):
    repo = make_repo(tmp_path)
    work = repo / "work" / SLUG
    (work / ".env").write_text(f"POSTGRES_PASSWORD={password}\n")
    (work / "compose.yaml").write_text("# the db password comes from .env\n" + compose())
    assert checks.static_problem(work, 5) is None


@pytest.mark.parametrize("line", [
    "      POSTGRES_PASSWORD: {pw}",
    '      POSTGRES_PASSWORD: "{pw}"',
    "      POSTGRES_PASSWORD: '{pw}'",
    "      - POSTGRES_PASSWORD={pw}",
    '      - "POSTGRES_PASSWORD={pw}"',
    "      DB_PASSWORD: {pw}",
    "      POSTGRES_PASSWORD: ${{POSTGRES_PASSWORD:-{pw}}}",
    "      # POSTGRES_PASSWORD={pw}",
])
def test_a_real_password_written_as_a_setting_is_found(tmp_path, line):
    repo = make_repo(tmp_path)
    work = repo / "work" / SLUG
    pw = "postgres"
    (work / ".env").write_text(f"POSTGRES_PASSWORD={pw}\n")
    (work / "compose.yaml").write_text(compose() + line.format(pw=pw) + "\n")
    with pytest.raises(checks.FriendlyFailure) as caught:
        checks.check_secrets(work)
    assert "Your real password (the one in .env) is written in compose.yaml" in caught.value.friendly


def test_a_longer_value_that_starts_with_the_password_is_not_a_leak(tmp_path):
    repo = make_repo(tmp_path)
    work = repo / "work" / SLUG
    (work / ".env").write_text("POSTGRES_PASSWORD=post\n")
    (work / "compose.yaml").write_text(compose() + "      DB_PASSWORD: postgres\n")
    checks.check_secrets(work)


# ---------------------------------------------------------------------------------------------
# The recovery commands in the messages work where the learner is: in work/docker-compose
# ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name, command", [
    ("dockerfile_deleted", "cp -r ../../modules/docker-compose/starter/app ."),
    ("example_deleted", "cp ../../modules/docker-compose/starter/.env.example ."),
    ("seed_tables_deleted", "cp ../../modules/docker-compose/starter/seed/01-tables.sql seed/"),
    ("env_committed", "git rm --cached .env"),
])
def test_recovery_commands_work_from_the_work_folder(tmp_path, name, command):
    setup, expected = file_mistake(name)
    repo = make_repo(tmp_path)
    (repo / "modules").mkdir()
    (repo / "modules" / SLUG).symlink_to(MODULE)
    setup(repo)
    message = first_problem(repo)
    assert command in message and "work/docker-compose" in message, message
    subprocess.run(command, shell=True, cwd=repo / "work" / SLUG, check=True, capture_output=True)
    assert checks.static_problem(repo / "work" / SLUG, 5) is None


def test_build_failure_recovery_command_is_for_the_work_folder():
    message = checks.explain(**{"app_logs": "", "db_logs": "", **EXPLAINED["build"][0]})
    assert "cp -r ../../modules/docker-compose/starter/app ." in message and "work/docker-compose" in message


ALSO_RIGHT = {
    "list_environment": swap("db", "      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}", "      - POSTGRES_PASSWORD=${POSTGRES_PASSWORD}"),
    "bare_dollar": swap("db", "${POSTGRES_PASSWORD}", "$POSTGRES_PASSWORD"),
    "required_variable": swap("db", "${POSTGRES_PASSWORD}", "${POSTGRES_PASSWORD:?set it in .env}"),
    "pinned_patch_version": swap("db", "postgres:16-alpine", "postgres:16.4-alpine"),
    "string_healthcheck": swap("db_health", '["CMD", "pg_isready", "-h", "localhost", "-U", "postgres"]',
                               "pg_isready -h localhost -U postgres"),
    "cmd_shell_healthcheck": swap("db_health", '["CMD", "pg_isready", "-h", "localhost", "-U", "postgres"]',
                                  '["CMD-SHELL", "pg_isready --host=localhost -U postgres"]'),
    "psql_with_host": swap("db_health", '["CMD", "pg_isready", "-h", "localhost", "-U", "postgres"]',
                           '["CMD", "psql", "-h", "localhost", "-U", "postgres", "-c", "SELECT 1"]'),
    "psql_joined_host_flag": swap("db_health", '["CMD", "pg_isready", "-h", "localhost", "-U", "postgres"]',
                                  '["CMD-SHELL", "psql -hlocalhost -U postgres -c \'SELECT 1\'"]'),
    "pg_isready_joined_host_flag": swap("db_health", '["CMD", "pg_isready", "-h", "localhost", "-U", "postgres"]',
                                        '["CMD-SHELL", "pg_isready -hlocalhost -U postgres"]'),
    "psql_long_host_flag": swap("db_health", '["CMD", "pg_isready", "-h", "localhost", "-U", "postgres"]',
                                '["CMD-SHELL", "psql --host localhost -U postgres -c \'SELECT 1\'"]'),
    "psql_connection_string": swap("db_health", '["CMD", "pg_isready", "-h", "localhost", "-U", "postgres"]',
                                   '["CMD-SHELL", "psql \'host=localhost user=postgres\' -c \'SELECT 1\'"]'),
    "psql_address": swap("db_health", '["CMD", "pg_isready", "-h", "localhost", "-U", "postgres"]',
                         '["CMD-SHELL", "psql postgresql://postgres@localhost/postgres -c \'SELECT 1\'"]'),
    "pghost_in_front": swap("db_health", '["CMD", "pg_isready", "-h", "localhost", "-U", "postgres"]',
                            '["CMD-SHELL", "PGHOST=localhost pg_isready -U postgres"]'),
    "other_host_port": swap("app", '"8000:8000"', '"8080:8000"'),
    "long_ports": swap("app", '      - "8000:8000"\n', "      - target: 8000\n        published: 8000\n"),
    "build_mapping": swap("app", "build: ./app", "build:\n      context: ./app"),
    "build_without_dot": swap("app", "build: ./app", "build: app"),
    "other_volume_name": dict(db_volumes=PARTS["db_volumes"].replace("pgdata:", "library-data:"),
                              bottom=PARTS["bottom"].replace("pgdata:", "library-data:")),
    "seed_without_ro": swap("db_volumes", ":/docker-entrypoint-initdb.d:ro", ":/docker-entrypoint-initdb.d"),
    "restart_policy": swap("app", "    build: ./app\n", "    build: ./app\n    restart: unless-stopped\n"),
}


@pytest.mark.parametrize("name", ALSO_RIGHT)
def test_other_right_answers_pass(tmp_path, name):
    repo = make_repo(tmp_path)
    (repo / "work" / SLUG / "compose.yaml").write_text(compose(**ALSO_RIGHT[name]))
    assert checks.static_problem(repo / "work" / SLUG, 5) is None


@pytest.mark.parametrize("insert", [
    "INSERT INTO public.books (title, author, year) VALUES ('Dune', 'Frank Herbert', 1965);",
    'INSERT INTO "books" (title, author, year) VALUES (\'Dune\', \'Frank Herbert\', 1965);',
    'INSERT INTO "public"."books" (title, author, year) VALUES (\'Dune\', \'Frank Herbert\', 1965);',
    "insert into public . books(title, author, year) values ('Dune', 'Frank Herbert', 1965);",
    "INSERT INTO books\n    (title, author, year) VALUES ('Dune', 'Frank Herbert', 1965);",
])
def test_the_books_table_may_be_written_with_its_schema_or_quotes(tmp_path, insert):
    repo = make_repo(tmp_path)
    work = repo / "work" / SLUG
    (work / "seed" / "02-books.sql").write_text(insert + "\n")
    assert checks.static_problem(work, 5) is None


@pytest.mark.parametrize("create", [
    "CREATE TABLE public.books (id SERIAL PRIMARY KEY, title TEXT, author TEXT, year INTEGER);",
    'CREATE TABLE IF NOT EXISTS "books" (id SERIAL PRIMARY KEY, title TEXT, author TEXT, year INTEGER);',
])
def test_the_create_table_may_name_the_table_with_its_schema_or_quotes(tmp_path, create):
    repo = make_repo(tmp_path)
    work = repo / "work" / SLUG
    (work / "seed" / "01-tables.sql").write_text(create + "\n")
    assert checks.static_problem(work, 5) is None


@pytest.mark.parametrize("insert", [
    "INSERT INTO books_archive (title) VALUES ('Dune');",
    "INSERT INTO public.books_old (title) VALUES ('Dune');",
    "INSERT INTO other.bookshelf (title) VALUES ('Dune');",
    "-- INSERT INTO nothing\nSELECT 1;",
])
def test_inserts_into_another_table_are_still_not_books(tmp_path, insert):
    repo = make_repo(tmp_path)
    work = repo / "work" / SLUG
    (work / "seed" / "02-books.sql").write_text(insert + "\n")
    found = checks.static_problem(work, 5)
    assert found and "no file that adds books" in found[1], found


# ---------------------------------------------------------------------------------------------
# The lesson, quiz and hints agree with what the checks need
# ---------------------------------------------------------------------------------------------

def test_the_lesson_and_hints_say_compose_needs_to_be_2_24_or_newer():
    lesson = (MODULE / "lesson.md").read_text()
    before = lesson.split("## Before you start: is Docker running?")[1].split("\n## ")[0]
    assert "2.24 or newer" in before
    hints = (MODULE / "hints.md").read_text()
    assert 'Before any task: "too old for these checks"' in hints and "2.24" in hints
    assert "too old for these checks" in (MODULE / "tests" / "_checks.py").read_text()


def test_quiz_q5_asks_for_the_whole_command_without_options():
    quiz = (MODULE / "quiz.yaml").read_text()
    q5 = quiz.split("- id: q5")[1].split("- id: q6")[0]
    assert "whole command" in q5 and "docker compose" in q5 and "no options" in q5


# ---------------------------------------------------------------------------------------------
# Reading Docker's output: canned text, no Docker
# ---------------------------------------------------------------------------------------------

EXPLAINED = {
    "app_error": (dict(output="container x-app-1 exited (1)",
                       app_logs="Library app error: can't reach Postgres at localhost:5432. Inside"),
                  "The app stopped with this error:\ncan't reach Postgres at localhost:5432"),
    "port_clash": (dict(output="Error response from daemon: Bind for 0.0.0.0:8000 failed: port is already allocated"),
                   "already in use on this computer"),
    "no_password": (dict(output="container x-db-1 exited (1)",
                         db_logs="Error: Database is uninitialized and superuser password is not specified."),
                    "Postgres stopped because it got no password"),
    "seed_error": (dict(output="container x-db-1 exited (3)",
                        db_logs='psql:/docker-entrypoint-initdb.d/02-books.sql:2: ERROR:  syntax error at or near "VALUE"'),
                   'seed/02-books.sql. The statement that ends on line 2 failed with: ERROR: syntax error'),
    "seed_double_quotes": (dict(output="container x-db-1 exited (3)",
                                db_logs='psql:/docker-entrypoint-initdb.d/02-books.sql:4: ERROR:  column "Dune" does not exist'),
                           "text goes in single quotes, like 'Dune'"),
    "seed_before_table": (dict(output="container x-db-1 exited (3)",
                               db_logs='psql:/docker-entrypoint-initdb.d/00-books.sql:1: ERROR:  relation "books" does not exist'),
                          "does a file that sorts earlier (01-tables.sql) create it?"),
    "no_healthcheck": (dict(output="dependency failed to start: container x-db-1 has no healthcheck configured"),
                       "db has no healthcheck:"),
    "unhealthy": (dict(output="dependency failed to start: container x-db-1 is unhealthy"),
                  "The db service never became healthy"),
    "build": (dict(output="failed to solve: process \"/bin/sh -c pip install\" did not complete successfully"),
              "Docker couldn't build the app's image"),
    "pull": (dict(output="Error response from daemon: manifest unknown"), "Docker couldn't download an image"),
    "timeout": (dict(output="(stopped after 480 seconds)\n", stage="up"), "took too long"),
    "unknown": (dict(output="something odd\nreally odd"), "The last lines Docker printed:\nsomething odd"),
}


@pytest.mark.parametrize("name", EXPLAINED)
def test_docker_output_is_explained(name):
    given, expected = EXPLAINED[name]
    given = {"app_logs": "", "db_logs": "", **given}
    assert expected in checks.explain(**given)


def test_unhealthy_db_with_an_unrunnable_health_check_is_explained(tmp_path):
    """The health log is shown once, tidily, and points at the real mistake (not at a command that works)."""
    repo = make_repo(tmp_path)
    oci = ('OCI runtime exec failed: exec failed: unable to start container process: exec: '
           '"pg_isready -h localhost -U postgres": executable file not found in $PATH')
    said = checks.distinct_answers([oci + "\n", oci + "\n", oci + "\n"])
    assert said == oci
    fake = SimpleNamespace(work=repo / "work" / SLUG, health=lambda name: said)
    message = checks.explain("dependency failed to start: container x-db-1 is unhealthy", fake,
                             app_logs="", db_logs="")
    assert message.count("OCI runtime exec failed") == 1 and "$PATH" in message
    assert "one word per item" in message
    assert "docker compose exec db" not in message


def test_the_health_log_is_tidy():
    assert checks.distinct_answers(["", "a  b\n", "a b", "c\nd", "e"]) == "c d\ne"
    assert checks.distinct_answers(["x" * 2000]).count("x") < 700


def test_checks_unpublish_ports(tmp_path):
    """The live run never publishes a port, so it can't clash with the learner's own copy."""
    repo = make_repo(tmp_path)
    override = checks.override_file(repo / "work" / SLUG, tmp_path)
    assert override.read_text() == "services:\n  app:\n    ports: !reset []\n"
    # Without the seed folder (when it stopped Postgres), but with everything else db mounts.
    override = checks.override_file(repo / "work" / SLUG, tmp_path, skip_seed=True)
    assert override.read_text() == ('services:\n  db:\n    volumes: !override ["pgdata:/var/lib/postgresql/data"]\n'
                                    "  app:\n    ports: !reset []\n")


# ---------------------------------------------------------------------------------------------
# Through the CLI
# ---------------------------------------------------------------------------------------------

def test_starter_is_explained(learner):
    start(learner, SLUG)
    r = check(learner)
    assert r.returncode == 1
    assert "compose.yaml has no services yet (it's empty, or only comments)" in r.stdout
    assert "Not tried yet" in r.stdout and "skipped" not in r.stdout


def test_no_docker_gives_one_friendly_message(learner, monkeypatch):
    start(learner, SLUG)
    docker_compose.solve(learner)
    monkeypatch.setenv("DOCKER_HOST", "unix:///nonexistent/docker.sock")
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "These checks start your services with Docker" in r.stdout  # engine down, or not installed
    assert "In a Codespace" in r.stdout and "On your own computer" in r.stdout
    # The static checks still pass; only the one live check of Task 1 fails.
    assert "✓ compose.yaml is valid YAML" in r.stdout
    assert r.stdout.count("✗") == 2  # the task, and its live check


@needs_docker
def test_reference_solution_passes_every_task(learner):
    start(learner, SLUG)
    docker_compose.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout and "Task 5 (optional): Seed the database with sample books" in r.stdout
    assert not leftovers(learner)


@needs_docker
def test_optional_tasks_do_not_block_completion(learner):
    start(learner, SLUG)
    docker_compose.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "3/3 tasks done" in r.stdout
    assert "✗ Task 4 (optional)" in r.stdout and "There's no named volume yet" in r.stdout


@needs_docker
def test_broken_seed_file_is_explained(learner):
    start(learner, SLUG)
    docker_compose.write(learner, seed="INSERT INTO books (title, author, year) VALUE ('Dune', 'Frank Herbert', 1965);\n")
    r = check(learner)
    # Only the optional Task 5 fails: the other tasks are checked again without the seed files.
    assert r.returncode == 0, r.stdout
    assert "3/3 tasks done" in r.stdout and "✓ Task 4 (optional)" in r.stdout
    assert ("Postgres couldn't run your seed file seed/02-books.sql. The statement that ends on "
            "line 1 failed with: ERROR: syntax error at or near \"VALUE\"") in r.stdout
    assert not leftovers(learner)


@needs_docker
def test_broken_healthcheck_only_fails_task_3(learner):
    """A health check that never passes stops `up` from starting the app, but Tasks 1 and 2 are
    still checked (one service at a time), so only Task 3 is red."""
    start(learner, SLUG)
    docker_compose.write(learner, seed=None, **docker_compose.REQUIRED,
                         db_health=PARTS["db_health"].replace('"localhost"', '"localhst"').replace("15", "3"))
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "✓ Task 1" in r.stdout and "✓ Task 2" in r.stdout and "✗ Task 3" in r.stdout
    assert "The db service never became healthy" in r.stdout
    assert not leftovers(learner)


@needs_docker
def test_double_quoted_seed_text_is_explained(learner):
    start(learner, SLUG)
    docker_compose.write(learner, seed=docker_compose.SEED.replace("'", '"'))
    r = check(learner)
    assert "column \"Dune\" does not exist" in r.stdout and "text goes in single quotes" in r.stdout


@needs_docker
def test_next_check_removes_what_an_interrupted_check_left(tmp_path):
    repo = make_repo(tmp_path)
    work = repo / "work" / SLUG
    project = f"{checks.PREFIX}left{uuid.uuid4().hex[:6]}"
    other = f"{checks.PREFIX}other{uuid.uuid4().hex[:6]}"
    elsewhere = tmp_path / "elsewhere"
    shutil.copytree(work, elsewhere)
    env = {**os.environ, "POSTGRES_PASSWORD": "x"}
    try:
        for name, folder in ((project, work), (other, elsewhere)):
            subprocess.run(["docker", "compose", "-p", name, "create", "db"], cwd=folder, env=env,
                           capture_output=True, stdin=subprocess.DEVNULL, timeout=120, check=True)
        checks.sweep(work)
        names = subprocess.run(["docker", "ps", "-a", "--format", "{{.Names}}"], capture_output=True,
                               text=True, stdin=subprocess.DEVNULL, timeout=30).stdout.split()
        assert f"{project}-db-1" not in names  # this folder's leftover: removed
        assert f"{other}-db-1" in names  # another folder's check: left alone
    finally:
        for name in (project, other):
            subprocess.run(["docker", "compose", "-p", name, "down", "-v"], cwd=tmp_path, capture_output=True,
                           stdin=subprocess.DEVNULL, timeout=60)


def leftovers(learner: Path) -> list[str]:
    """Containers the checks left behind for THIS learner's folder (other tests may be running
    their own checks at the same time, so only containers made from this folder count)."""
    work = (learner / "work" / SLUG).resolve()
    found = subprocess.run(
        ["docker", "ps", "-a", "--filter", "name=course-check-docker-compose-", "--format",
         '{{.Names}}\t{{.Label "com.docker.compose.project.working_dir"}}'],
        capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30).stdout
    return [line for line in found.splitlines()
            if "\t" in line and Path(line.split("\t", 1)[1]).resolve() == work]
