"""Shared helpers for this module's task checks (not a test file itself).

Two layers:

* STATIC checks read compose.yaml with pyyaml and explain most mistakes without starting
  anything. Each `check_*` function takes the learner's work folder and raises a
  FriendlyFailure for the first problem it finds.
* ONE LIVE run (`live()`, done once per check and shared by every task) starts the learner's
  services for real under a unique project name, asks the app questions with
  `docker compose exec`, and always removes everything it made with `down -v`.

The grader supplies its own random POSTGRES_PASSWORD in the environment. That beats .env, so
the live run works on GitHub too, where .env never exists (it isn't committed).
"""

from __future__ import annotations

import difflib
import functools
import json
import os
import re
import subprocess
import tempfile
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from course.testing import FriendlyFailure, expect, fail

SKIP = "lesson.md#skip-this-module"
BEFORE = "lesson.md#before-you-start-is-docker-running"
FIRST = "lesson.md#your-first-composeyaml"
YAML = "lesson.md#yaml-indentation-matters"
RUNNING = "lesson.md#running-it-up-ps-logs-exec-and-down"
IMAGES = "lesson.md#images-and-build"
ENVIRONMENT = "lesson.md#environment-variables"
SECRETS = "lesson.md#secrets-env-and-gitignore"
PORTS = "lesson.md#ports"
HOSTNAMES = "lesson.md#service-names-are-hostnames"
ORDER = "lesson.md#start-order-depends_on-and-health-checks"
VOLUMES = "lesson.md#named-volumes-keeping-the-data"
SEEDING = "lesson.md#seeding-a-database"
READING = "lesson.md#reading-an-error"

TASK1 = "lesson.md#task-1-run-postgres-with-compose"
TASK2 = "lesson.md#task-2-add-the-app-service"
TASK3 = "lesson.md#task-3-wait-for-a-healthy-database"
TASK4 = "lesson.md#task-4-keep-the-data-in-a-named-volume"
TASK5 = "lesson.md#task-5-seed-the-database-with-sample-books"
TASKS = {1: TASK1, 2: TASK2, 3: TASK3, 4: TASK4, 5: TASK5}

IMAGE = "postgres:16-alpine"
DATA_DIR = "/var/lib/postgresql/data"
INITDB = "/docker-entrypoint-initdb.d"
PLACEHOLDER = "change-me"
APP_PORT = "8000"
TEST_BOOK = ("Kindred", "Octavia E. Butler", "1979")
SEED_FAILED = "Postgres couldn't run your seed file"

# Every setting a service may have (the Compose specification). Anything else is a typo.
SERVICE_KEYS = {
    "annotations", "attach", "blkio_config", "build", "cap_add", "cap_drop", "cgroup", "cgroup_parent",
    "command", "configs", "container_name", "cpu_count", "cpu_percent", "cpu_period", "cpu_quota",
    "cpu_rt_period", "cpu_rt_runtime", "cpu_shares", "cpus", "cpuset", "credential_spec", "depends_on",
    "deploy", "develop", "device_cgroup_rules", "devices", "dns", "dns_opt", "dns_search", "domainname",
    "entrypoint", "env_file", "environment", "expose", "extends", "external_links", "extra_hosts",
    "gpus", "group_add", "healthcheck", "hostname", "image", "init", "ipc", "isolation", "label_file",
    "labels", "links", "logging", "mac_address", "mem_limit", "mem_reservation", "mem_swappiness",
    "memswap_limit", "models", "network_mode", "networks", "oom_kill_disable", "oom_score_adj", "pid",
    "pids_limit", "platform", "ports", "post_start", "pre_stop", "privileged", "profiles", "provider",
    "pull_policy", "read_only", "restart", "runtime", "scale", "secrets", "security_opt", "shm_size",
    "stdin_open", "stop_grace_period", "stop_signal", "storage_opt", "sysctls", "tmpfs", "tty",
    "ulimits", "use_api_socket", "user", "userns_mode", "uts", "volumes", "volumes_from", "working_dir",
}
TOP_KEYS = {"version", "name", "services", "networks", "volumes", "configs", "secrets", "include", "models"}
VARIABLE = re.compile(r"\$\{(\w+)(?:(:?[-?+])(.*))?\}|\$(\w+)", re.DOTALL)


# ---------------------------------------------------------------------------------------------
# Reading compose.yaml
# ---------------------------------------------------------------------------------------------

def compose_file(work: Path) -> Path:
    path = work / "compose.yaml"
    others = [n for n in ("compose.yml", "docker-compose.yml", "docker-compose.yaml") if (work / n).is_file()]
    if others and (not path.is_file() or not _meaningful(path)):
        fail(f"I found {others[0]}, but this module's file is called compose.yaml. Rename it: "
             f"mv {others[0]} compose.yaml (and delete the empty compose.yaml first, if there is one).",
             see=FIRST)
    if others:
        fail(f"You have both compose.yaml and {others[0]}. Docker Compose reads compose.yaml and the "
             f"checks do too, so delete {others[0]} to avoid confusion.", see=FIRST)
    if not path.is_file():
        fail("I can't find work/docker-compose/compose.yaml. Did you run "
             "`uv run course start docker-compose`? If you deleted it, create it again.", see=TASK1)
    return path


def _meaningful(path: Path) -> bool:
    return any(line.strip() and not line.lstrip().startswith("#") for line in path.read_text().splitlines())


def load(work: Path) -> dict:
    """compose.yaml as a dictionary, or a friendly failure explaining why it can't be read."""
    path = compose_file(work)
    text = path.read_text(encoding="utf-8", errors="replace")
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        fail(yaml_problem(exc, text), see=YAML)
    if data is None:
        fail("compose.yaml has no services yet (it's empty, or only comments). Task 1: write a "
             "services: section with a db service in it.", see=TASK1)
    if not isinstance(data, dict):
        fail("compose.yaml should start with services: at the very left edge of the first line, "
             "with your services indented under it. Yours starts with something else.", see=FIRST)
    return data


def yaml_problem(exc: yaml.YAMLError, text: str) -> str:
    mark = getattr(exc, "problem_mark", None)
    problem = getattr(exc, "problem", None) or str(exc)
    if mark is None:
        return f"compose.yaml isn't valid YAML: {problem}."
    lines = text.splitlines()
    number = mark.line + 1
    shown = lines[mark.line] if mark.line < len(lines) else ""
    where = f"line {number}: {shown.strip()!r}" if shown.strip() else f"line {number}"
    if "\t" in shown or "'\\t'" in problem:
        return (f"compose.yaml has a tab on {where}. YAML only allows spaces for indenting. "
                "Replace the tab with spaces (2 per level).")
    hint = ("Usually that's indentation: each setting is indented 2 spaces more than the line it "
            "belongs to, and settings that belong together start in exactly the same column.")
    above = next((lines[i] for i in range(min(mark.line, len(lines)) - 1, -1, -1)
                  if lines[i].strip() and not lines[i].lstrip().startswith("#")), "")
    indent = len(shown) - len(shown.lstrip())
    if above and indent > len(above) - len(above.lstrip()) and not above.rstrip().endswith(":"):
        return (f"compose.yaml isn't valid YAML: line {number} ({shown.strip()!r}) is indented further "
                f"than the line above it ({above.strip()!r}), but that line already has its value, so "
                "nothing can go under it. Line the two up, starting in the same column.")
    if "mapping values are not allowed" in problem:
        hint = ("Check the colons on that line and the one above: a setting is written name: value, "
                "with a space after the colon, and a line ending in a colon has its settings "
                "indented under it, 2 spaces further in.")
    return f"compose.yaml isn't valid YAML: {problem} (on {where}). {hint}"


def services(work: Path) -> dict:
    data = load(work)
    stray = [k for k in data if k not in TOP_KEYS and not str(k).startswith("x-")]
    for key in stray:
        if key in SERVICE_KEYS:
            fail(f"{key}: is at the left edge of compose.yaml, so Compose thinks it's a top-level "
                 f"section. It's a service setting: indent it under its service (db: or app:), which "
                 "is itself indented under services:.", see=YAML)
        if isinstance(data[key], dict) or key in ("db", "app") or data[key] is None:
            fail(f"{key}: is at the left edge of compose.yaml, so it isn't inside services:. Indent "
                 f"{key}: by 2 spaces, under services:, and its settings by 4.", see=YAML)
        close = difflib.get_close_matches(str(key), TOP_KEYS, n=1)
        fail(f"compose.yaml has a top-level section called {key}:, which Compose doesn't know."
             + (f" Did you mean {close[0]}:?" if close else ""), see=FIRST)
    found = data.get("services")
    if not found:
        fail("compose.yaml has no services: section with anything in it. It needs services: at the "
             "left edge, with your db service indented under it.", see=FIRST)
    if not isinstance(found, dict):
        fail("Under services:, each service is a name followed by a colon, like db:, with its "
             "settings indented under it. Yours is a list or a single value instead. (No - in front "
             "of service names.)", see=FIRST)
    for name, svc in found.items():
        if name in SERVICE_KEYS:
            fail(f"{name}: is directly under services:, so Compose thinks it's a service called "
                 f"{name}. It's a setting: indent it 2 more spaces, under the service it belongs to "
                 "(db: or app:).", see=YAML)
        if svc is None:
            fail(f"The {name} service has nothing under it. Its settings (image:, environment: ...) "
                 f"must be indented 2 spaces more than {name}:.", see=YAML)
        if not isinstance(svc, dict):
            fail(f"The {name} service should have its settings on the lines under it (image: ..., "
                 f"environment: ...), indented 2 spaces more than {name}:. Instead it has the "
                 f"single value {svc!r}.", see=YAML)
    return found


def service(work: Path, name: str) -> dict | None:
    return services(work).get(name)


def environment(svc: dict, owner: str) -> dict[str, str | None]:
    """A service's environment, from either the mapping form or the list form."""
    env = svc.get("environment")
    if env is None:
        return {}
    if isinstance(env, dict):
        return {str(k): None if v is None else str(v) for k, v in env.items()}
    if isinstance(env, list):
        out = {}
        for item in env:
            if isinstance(item, dict):
                fail(f"Under {owner}'s environment:, write each variable as NAME: value, with no - "
                     "in front (or as - NAME=value, with = and no space). Yours mixes the two.",
                     see=ENVIRONMENT)
            key, sep, value = str(item).partition("=")
            out[key.strip()] = value if sep else None
        return out
    fail(f"{owner}'s environment: should have its variables on the lines under it, each indented 2 "
         "more spaces, like POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}.", see=ENVIRONMENT)


def ports(svc: dict) -> list[tuple[str | None, str]]:
    """(port on your computer, port in the container) for each entry under ports:."""
    out = []
    for p in svc.get("ports") or []:
        if isinstance(p, dict):
            host = p.get("published")
            out.append((None if host is None else str(host), str(p.get("target"))))
            continue
        parts = str(p).split("/")[0].split(":")
        if len(parts) == 1:
            out.append((None, parts[0]))
        else:
            out.append((parts[-2] or None, parts[-1]))
    return out


def mounts(svc: dict) -> list[tuple[str | None, str, str]]:
    """(source, target, kind) for each entry under volumes:. kind: named, bind or anonymous."""
    out = []
    for v in svc.get("volumes") or []:
        if isinstance(v, dict):
            source, target = v.get("source"), str(v.get("target") or "")
            kind = {"bind": "bind", "volume": "named"}.get(v.get("type"), "named" if source else "anonymous")
            out.append((source, target.rstrip("/") or "/", kind))
            continue
        parts = str(v).split(":")
        if len(parts) == 1:
            out.append((None, parts[0].rstrip("/") or "/", "anonymous"))
            continue
        source, target = parts[0], parts[1]
        kind = "bind" if source.startswith((".", "/", "~")) else "named"
        out.append((source, target.rstrip("/") or "/", kind))
    return out


def depends(svc: dict) -> dict[str, str | None]:
    """The services this one depends on, each with its condition (None in the short form)."""
    dep = svc.get("depends_on")
    if dep is None:
        return {}
    if isinstance(dep, list):
        return {str(d): None for d in dep}
    if isinstance(dep, dict):
        return {str(k): (v or {}).get("condition") if isinstance(v, dict) else None for k, v in dep.items()}
    return {str(dep): None}


def health_command(svc: dict) -> str | None:
    hc = svc.get("healthcheck")
    if not isinstance(hc, dict) or hc.get("disable"):
        return None
    test = hc.get("test")
    if isinstance(test, str):
        return test
    if isinstance(test, list) and test:
        if test[0] == "NONE":
            return None
        return " ".join(str(t) for t in (test[1:] if test[0] in ("CMD", "CMD-SHELL") else test))
    return None


def seconds(duration) -> float | None:
    """'2s', '1m30s', '500ms' (Go durations, as Compose writes them) in seconds."""
    if duration is None:
        return None
    if isinstance(duration, (int, float)):
        return float(duration) / 1e9  # a bare number means nanoseconds to Compose
    total, found = 0.0, False
    for number, unit in re.findall(r"(\d+(?:\.\d+)?)(ms|us|ns|h|m|s)", str(duration)):
        found = True
        total += float(number) * {"h": 3600, "m": 60, "s": 1, "ms": 1e-3, "us": 1e-6, "ns": 1e-9}[unit]
    return total if found else None


def variable(value: str | None):
    """If `value` is exactly one ${NAME...} reference: (name, operator, default). Else None."""
    if value is None:
        return None
    m = VARIABLE.fullmatch(value.strip())
    if not m:
        return None
    return (m.group(1) or m.group(4), m.group(2), m.group(3))


def env_file_lines(path: Path) -> dict[str, str]:
    out = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, value = line.partition("=")
                out[key.strip()] = value.strip().strip("'\"")
    return out


# ---------------------------------------------------------------------------------------------
# Task 1: the db service, and secrets
# ---------------------------------------------------------------------------------------------

def check_file(work: Path) -> None:
    """compose.yaml reads as YAML, has services:, and nothing in it would clash with other copies."""
    for name, svc in services(work).items():
        for key in svc:
            if key in SERVICE_KEYS or str(key).startswith("x-"):
                continue
            close = difflib.get_close_matches(str(key), SERVICE_KEYS, n=1, cutoff=0.7)
            if key in ("POSTGRES_PASSWORD", "DB_HOST", "DB_PASSWORD"):
                fail(f"{key} is directly under {name}:, but it's an environment variable: put it "
                     f"under {name}'s environment:, indented 2 more spaces.", see=ENVIRONMENT)
            fail(f"The {name} service has a setting called {key}:, which Compose doesn't know."
                 + (f" Did you mean {close[0]}:?" if close else " Check its spelling and indentation."),
                 see=FIRST)
        if "container_name" in svc:
            fail(f"Delete container_name: from the {name} service. With a fixed name, only one copy "
                 "of your project can run at a time: the checks start their own copy next to yours, "
                 "and the two would clash. Compose names containers for you (like docker-compose-db-1).",
                 see=RUNNING)


def check_db_image(work: Path) -> None:
    found = services(work)
    db = found.get("db")
    if db is None:
        postgres = [n for n, s in found.items() if "postgres" in str(s.get("image", ""))]
        if postgres:
            fail(f"Your Postgres service is called {postgres[0]}, but the checks (and the app) "
                 "look for a service called db. Rename it to db:.", see=TASK1)
        fail(f"compose.yaml has no service called db. Under services:, add db: with image: {IMAGE}. "
             f"Services found: {', '.join(found)}.", see=TASK1)
    image = db.get("image")
    if image is None:
        fail(f"The db service has no image:. Add image: {IMAGE} under db:, indented like its other "
             "settings.", see=IMAGES)
    image = str(image).strip()
    name, _, tag = image.partition(":")
    if name not in ("postgres", "library/postgres", "docker.io/library/postgres"):
        fail(f"The db service runs the image {image}, but it should run Postgres: image: {IMAGE}.",
             see=IMAGES)
    if not tag or tag == "latest":
        fail(f"The db service's image is {image}, with no version (tag), so you get whatever "
             f"version is newest on the day you pull it. Pin it: image: {IMAGE}.", see=IMAGES)
    expect(tag.startswith("16"),
           f"The db service runs {image}. This course uses Postgres 16: write image: {IMAGE}. "
           "(Other versions keep their data in a different folder, which breaks Task 4.)", see=IMAGES)


def check_db_password(work: Path) -> None:
    db = service(work, "db") or {}
    env = environment(db, "db")
    files = db.get("env_file")
    if files:
        fail("Delete env_file: from the db service. It makes Compose stop with an error whenever "
             ".env doesn't exist, and .env never exists on GitHub (it isn't committed). You don't "
             "need it: Compose reads .env by itself to fill in ${POSTGRES_PASSWORD}.", see=SECRETS)
    if str(env.get("POSTGRES_HOST_AUTH_METHOD", "")).lower() == "trust":
        fail("Delete POSTGRES_HOST_AUTH_METHOD: trust. It turns off Postgres's passwords, so anyone "
             "who can reach the database gets in. Use POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}.",
             see=SECRETS)
    if "POSTGRES_PASSWORD" not in env:
        close = [k for k in env if difflib.get_close_matches(k, ["POSTGRES_PASSWORD"], cutoff=0.7)]
        if close:
            fail(f"The db service sets {close[0]}, which Postgres doesn't read. The name must be "
                 "exactly POSTGRES_PASSWORD.", see=ENVIRONMENT)
        fail("The db service has no POSTGRES_PASSWORD, and Postgres refuses to start without one. "
             "Under db:, add environment: and, indented under it, POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}.",
             see=ENVIRONMENT)
    expect_variable(env["POSTGRES_PASSWORD"], "db", "POSTGRES_PASSWORD")


def expect_variable(value: str | None, owner: str, key: str) -> None:
    """`key` must be ${POSTGRES_PASSWORD}: the password itself lives in .env, never in compose.yaml."""
    if value is None or not value.strip():
        fail(f"{owner}'s {key} has no value. Write {key}: ${{POSTGRES_PASSWORD}}.", see=SECRETS)
    ref = variable(value)
    if ref is None:
        if "$" in value:
            fail(f"{owner}'s {key} should be exactly ${{POSTGRES_PASSWORD}}: a dollar sign, a curly "
                 "bracket, the name, a closing curly bracket, and nothing else around it.", see=SECRETS)
        fail(f"{owner}'s {key} is the password itself, written in compose.yaml. compose.yaml is "
             "committed to git, so anyone who can see your repository could read it. Write "
             f"{key}: ${{POSTGRES_PASSWORD}} instead, and keep the real password in .env.", see=SECRETS)
    name, op, default = ref
    if name != "POSTGRES_PASSWORD":
        fail(f"{owner}'s {key} uses the variable {name}, but .env and .env.example call it "
             f"POSTGRES_PASSWORD. Write {key}: ${{POSTGRES_PASSWORD}}, so Compose fills in the "
             "password from .env.", see=SECRETS)
    if op in ("-", ":-") and default:
        fail(f"{owner}'s {key} has a default password after {op}, in compose.yaml, which is "
             "committed to git. Delete the default: write just ${POSTGRES_PASSWORD}, and keep the "
             "real password in .env.", see=SECRETS)


def git_here(work: Path, *args: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(["git", *args], cwd=work, capture_output=True, text=True,
                              stdin=subprocess.DEVNULL, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as exc:
        fail(f"I couldn't run git to check your .gitignore ({exc}).", see=SECRETS)


def check_secrets(work: Path) -> None:
    example = work / ".env.example"
    if not example.is_file():
        fail(".env.example is missing from work/docker-compose. It shows others which variables to "
             "set, so it's committed. Get it back (run this in work/docker-compose): "
             "cp ../../modules/docker-compose/starter/.env.example .", see=SECRETS)
    shown = env_file_lines(example).get("POSTGRES_PASSWORD")
    expect(shown == PLACEHOLDER,
           f".env.example says POSTGRES_PASSWORD={shown or ''}, but it should still say "
           f"POSTGRES_PASSWORD={PLACEHOLDER}. .env.example is committed to git, so it only ever holds a "
           "placeholder. Put it back, and keep your real password in .env.", see=SECRETS)
    tracked = git_here(work, "ls-files", "--error-unmatch", "--", ".env")
    if tracked.returncode == 0:
        fail(".env is committed to git, so your password is in your repository's history. Stop "
             "tracking it (the file stays on your computer): in work/docker-compose, run "
             "`git rm --cached .env`. Then make sure .gitignore lists .env, commit, and choose a "
             "new password.", see=SECRETS)
    ignored = git_here(work, "check-ignore", "-q", "--", ".env")
    if ignored.returncode == 128:
        fail(f"I couldn't ask git whether .env is ignored: {ignored.stderr.strip()}", see=SECRETS)
    expect(ignored.returncode == 0,
           "git doesn't ignore .env yet, so `git add -A` would commit your password. Create "
           "work/docker-compose/.gitignore with one line in it: .env", see=SECRETS)
    expect(git_here(work, "check-ignore", "-q", "--no-index", "--", ".env.example").returncode != 0,
           "Your .gitignore ignores .env.example too (a pattern like .env* matches both). "
           ".env.example must be committed: write the line as just .env", see=SECRETS)
    real = env_file_lines(work / ".env").get("POSTGRES_PASSWORD", "")
    path = work / "compose.yaml"
    if real and real != PLACEHOLDER and path.is_file():
        line = password_written_in(path.read_text(encoding="utf-8", errors="replace"), real)
        if line:
            fail(f"Your real password (the one in .env) is written in compose.yaml, on the line "
                 f"{line.strip()!r}. compose.yaml is committed to git. Take it out of there: only "
                 ".env holds it. In compose.yaml, write ${POSTGRES_PASSWORD} where the password "
                 "goes.", see=SECRETS)


def password_written_in(text: str, password: str) -> str | None:
    """The first line of `text` that gives a password setting (POSTGRES_PASSWORD or DB_PASSWORD,
    as `NAME: value` or `- NAME=value`, with or without quotes, even in a comment) the value
    `password`. A password that merely appears as a word somewhere else (postgres:16-alpine, a
    comment) is not a leak, so only the value of such a setting counts."""
    pattern = re.compile(
        r"""(?:POSTGRES|DB)_PASSWORD["']?\s*[:=]\s*["']?(?:\$\{\w+:?-)?""" + re.escape(password)
        + r"""(?=["'}\s]|$)""")
    return next((line for line in text.splitlines() if pattern.search(line)), None)


# ---------------------------------------------------------------------------------------------
# Task 2: the app service
# ---------------------------------------------------------------------------------------------

def app_service(work: Path) -> dict:
    found = services(work)
    app = found.get("app")
    if app is None:
        built = [n for n, s in found.items() if s.get("build") and n != "db"]
        if built:
            fail(f"Your app's service is called {built[0]}, but the checks look for a service called "
                 "app. Rename it to app:.", see=TASK2)
        fail("compose.yaml has no service called app yet. Under services:, next to db:, add app: "
             "with build: ./app.", see=TASK2)
    return app


def check_app_build(work: Path) -> None:
    app = app_service(work)
    build = app.get("build")
    if build is None:
        image = app.get("image")
        fail(f"The app service has {'image: ' + str(image) if image else 'no build:'}. The app's "
             "image doesn't exist anywhere yet: Compose must build it from the app folder. Write "
             "build: ./app (and no image: line).", see=IMAGES)
    context = build.get("context", ".") if isinstance(build, dict) else str(build)
    folder = (work / str(context)).resolve()
    if folder != (work / "app").resolve():
        fail(f"The app service builds from {context}, but the app's Dockerfile is in the app "
             "folder. Write build: ./app.", see=IMAGES)
    expect((work / "app" / "Dockerfile").is_file(),
           "app/Dockerfile is missing from work/docker-compose. Get the app back from the starter "
           "(run this in work/docker-compose): cp -r ../../modules/docker-compose/starter/app .",
           see=IMAGES)


def check_app_host(work: Path) -> None:
    env = environment(app_service(work), "app")
    host = env.get("DB_HOST")
    if host is None:
        fail("The app doesn't know where Postgres is. Under app:, add environment: with "
             "DB_HOST: db in it.", see=HOSTNAMES)
    host = host.strip()
    if host in ("localhost", "127.0.0.1", "0.0.0.0", "::1"):
        fail(f"The app's DB_HOST is {host}. Inside the app's container, {host} means the app's own "
             "container, and Postgres isn't in there. Each service is its own computer on the "
             "Compose network, called by its service name: write DB_HOST: db.", see=HOSTNAMES)
    if host != "db":
        names = ", ".join(services(work))
        fail(f"The app's DB_HOST is {host}, but there's no service called {host}. On the Compose "
             f"network each service is reached by its name under services: ({names}). Write DB_HOST: db.",
             see=HOSTNAMES)
    if env.get("DB_PORT") not in (None, "5432"):
        fail(f"The app's DB_PORT is {env['DB_PORT']}. Between containers, Postgres is always on its "
             "own port, 5432 (ports: only changes the port on your computer). Delete DB_PORT.",
             see=HOSTNAMES)
    db_env = environment(service(work, "db") or {}, "db")
    user = db_env.get("POSTGRES_USER") or "postgres"
    if env.get("DB_USER") not in (None, user):
        fail(f"The app's DB_USER is {env['DB_USER']}, but the database's user is {user}. Delete "
             "DB_USER: the app uses postgres, like the db service.", see=ENVIRONMENT)
    name = db_env.get("POSTGRES_DB") or user
    if env.get("DB_NAME") not in (None, name):
        fail(f"The app's DB_NAME is {env['DB_NAME']}, but the db service only makes a database "
             f"called {name}. Delete DB_NAME: the app uses postgres, like the db service.", see=ENVIRONMENT)


def check_app_password(work: Path) -> None:
    app = app_service(work)
    if app.get("env_file"):
        fail("Delete env_file: from the app service. It makes Compose stop with an error whenever "
             ".env doesn't exist, and .env never exists on GitHub. Write DB_PASSWORD: "
             "${POSTGRES_PASSWORD} under environment: instead.", see=SECRETS)
    env = environment(app, "app")
    if "DB_PASSWORD" not in env:
        fail("The app has no DB_PASSWORD, so it can't log in to Postgres. Under the app's "
             "environment:, add DB_PASSWORD: ${POSTGRES_PASSWORD}: the same variable as db's "
             "POSTGRES_PASSWORD, so the two always match.", see=ENVIRONMENT)
    expect_variable(env["DB_PASSWORD"], "app", "DB_PASSWORD")


def check_app_ports(work: Path) -> None:
    found = services(work)
    app_ports = ports(app_service(work))
    if not app_ports:
        fail(f"The app service has no ports:, so you can't open it from your computer. Add ports: "
             f"with \"{APP_PORT}:{APP_PORT}\" under it.", see=PORTS)
    hosts, containers = [h for h, _ in app_ports], [c for _, c in app_ports]
    if APP_PORT not in containers:
        fail(f"The app's ports: say {', '.join(str(p) for p in found['app']['ports'])}, but the app "
             f"listens on port {APP_PORT} inside its container. The number on the RIGHT of the colon "
             f"is the container's port: write \"{APP_PORT}:{APP_PORT}\".", see=PORTS)
    host = hosts[containers.index(APP_PORT)]
    if host is None:
        fail(f"The app's ports: only says {APP_PORT}, so Docker picks a random port on your "
             f"computer. Give both sides: \"{APP_PORT}:{APP_PORT}\" (your computer's port on the left, "
             "the container's on the right).", see=PORTS)
    seen = {}
    for name, svc in found.items():
        for h, _ in ports(svc):
            if h is not None and h in seen:
                fail(f"Both {seen[h]} and {name} publish port {h} on your computer, but only one "
                     "program can use a port. Give one of them a different number on the left of "
                     "the colon.", see=PORTS)
            if h is not None:
                seen[h] = name


# ---------------------------------------------------------------------------------------------
# Task 3: health check and start order
# ---------------------------------------------------------------------------------------------

# What names the host in a pg_isready or psql command: -h X, -hX, --host X, --host=X, host=X in a
# connection string, a postgresql://user@X/db address, or PGHOST=X in front.
HOST_PATTERNS = (
    re.compile(r"(?:^|\s)(?:-h\s*|--host[=\s]\s*)['\"]?(?P<host>[^\s'\"-][^\s'\"]*)"),
    re.compile(r"(?:^|[\s'\"])host=['\"]?(?P<host>[^\s'\"]+)"),
    re.compile(r"postgres(?:ql)?://(?:[^@/\s]*@)?(?P<host>[^/:?\s]*)"),
    re.compile(r"\bPGHOST=['\"]?(?P<host>[^\s'\"]+)"),
)
HEALTH_EXAMPLES = {
    "pg_isready": '["CMD", "pg_isready", "-h", "localhost", "-U", "postgres"]',
    "psql": '["CMD", "psql", "-h", "localhost", "-U", "postgres", "-c", "SELECT 1"]',
}


def health_hosts(command: str) -> list[str]:
    """Every host a health command names (an empty one means the socket file)."""
    return [m.group("host") for pattern in HOST_PATTERNS for m in pattern.finditer(command)]


def host_problem(tool: str, command: str) -> None:
    """Fail unless `tool` (pg_isready or psql) asks over the network, as the app will.

    Without a host, both talk to Postgres through a socket file inside the container. During its
    first start Postgres runs a private copy that only answers on that file, so the health check
    passes before the real server is up and the app starts too early."""
    hosts = health_hosts(command)
    if any(h and not h.startswith("/") for h in hosts):
        return
    example = HEALTH_EXAMPLES[tool]
    if any(h.startswith("/") for h in hosts):
        fail(f"db's health check runs {tool} with a host that is a folder ({next(h for h in hosts if h.startswith('/'))}). "
             f"That still means \"through a file inside the container\", so it answers while Postgres is "
             f"still setting itself up. Use a network name: {example}.", see=ORDER)
    fail(f"db's health check runs {tool} without -h. Without it, {tool} asks Postgres "
         "through a file inside the container, and Postgres answers that while it's still "
         "setting itself up (and before it accepts the app's connections). Add -h localhost: "
         f"{example}.", see=ORDER)


def check_healthcheck(work: Path) -> None:
    db = service(work, "db") or {}
    app = service(work, "app") or {}
    hc = db.get("healthcheck")
    if hc is None:
        if app.get("healthcheck"):
            fail("The healthcheck: is on app, but it's the database the app must wait for. Move "
                 "it under db:.", see=ORDER)
        fail("The db service has no healthcheck:, so Docker can't tell when Postgres is ready. "
             "Under db:, add healthcheck: with test: [\"CMD\", \"pg_isready\", \"-h\", \"localhost\", "
             "\"-U\", \"postgres\"] and interval: 2s.", see=ORDER)
    if not isinstance(hc, dict):
        fail("db's healthcheck: needs its settings (test:, interval: ...) on the lines under it, "
             "indented 2 more spaces.", see=YAML)
    command = health_command(db)
    if command is None:
        fail("db's healthcheck: has no test: (or it's turned off). Write test: [\"CMD\", "
             "\"pg_isready\", \"-h\", \"localhost\", \"-U\", \"postgres\"].", see=ORDER)
    test = hc.get("test")
    if isinstance(test, list) and len(test) > 1 and test[0] == "CMD" and len(str(test[1]).split()) > 1:
        fail(f"db's health check has the whole command, {str(test[1])!r}, as ONE item after \"CMD\". "
             "Docker then looks for a program with that long name and can't find it, so the check "
             "never passes. In a CMD list, write one word per item, each in double quotes: "
             "[\"CMD\", \"pg_isready\", \"-h\", \"localhost\", \"-U\", \"postgres\"]. "
             "(Or use CMD-SHELL with the whole command as one string.)", see=ORDER)
    for tool in ("pg_isready", "psql"):
        if re.search(rf"(?<![\w-]){tool}\b", command):
            host_problem(tool, command)
    if "pg_isready" not in command and "psql" not in command:
        fail(f"db's health check runs {command!r}, which doesn't ask Postgres anything. Use "
             "[\"CMD\", \"pg_isready\", \"-h\", \"localhost\", \"-U\", \"postgres\"].", see=ORDER)
    interval = seconds(hc.get("interval"))
    if interval is None:
        fail("db's healthcheck: has no interval:, and then Docker waits 30 seconds between checks, "
             "so everything starts half a minute late. Add interval: 2s.", see=ORDER)
    expect(interval <= 10,
           f"db's health check runs only every {hc.get('interval')}, so the app waits that long "
           "before it may start. Use interval: 2s.", see=ORDER)


def check_depends_on(work: Path) -> None:
    db = service(work, "db") or {}
    app = app_service(work)
    if "app" in depends(db):
        fail("depends_on: is under db, so the database waits for the app: the wrong way round. "
             "Move it under app:, pointing at db.", see=ORDER)
    deps = depends(app)
    if "db" not in deps:
        fail("The app doesn't wait for the database. Under app:, add depends_on: with db: under it, "
             "and condition: service_healthy under that.", see=ORDER)
    condition = deps["db"]
    if condition is None:
        fail("depends_on: [db] (or - db) only waits for the db container to START, not for Postgres "
             "inside it to be ready. Use the long form:\n"
             "    depends_on:\n      db:\n        condition: service_healthy", see=ORDER)
    expect(condition == "service_healthy",
           f"The app's depends_on has condition: {condition}. That doesn't wait for Postgres to be "
           "ready: write condition: service_healthy.", see=ORDER)


# ---------------------------------------------------------------------------------------------
# Task 4: a named volume
# ---------------------------------------------------------------------------------------------

def check_volume(work: Path) -> None:
    data = load(work)
    db = service(work, "db") or {}
    app = service(work, "app") or {}
    declared = data.get("volumes") or {}
    if not isinstance(declared, dict):
        fail("The volumes: at the bottom of compose.yaml lists names with a colon after each, like "
             "pgdata:, with no - in front.", see=VOLUMES)
    mine = {target: (source, kind) for source, target, kind in mounts(db)}
    if not declared and DATA_DIR not in mine and not any(k == "named" for _, _, k in mounts(db)):
        on_app = [s for s, _, k in mounts(app) if k == "named"]
        if on_app:
            fail(f"The volume {on_app[0]} is on app, but the data lives in the db container. Move "
                 f"the line under db: as - {on_app[0]}:{DATA_DIR}.", see=VOLUMES)
        fail(f"There's no named volume yet. Add volumes: with - pgdata:{DATA_DIR} under db:, and "
             "volumes: with pgdata: at the bottom of compose.yaml (at the left edge).", see=VOLUMES)
    for name, options in declared.items():
        if isinstance(options, dict) and (options.get("external") or options.get("name")):
            fail(f"Delete the external:/name: settings under the {name} volume. Compose then names "
                 "the volume after your project, so the checks' own copy can't touch your data.",
                 see=VOLUMES)
    used = {s for s, _, k in mounts(db) + mounts(app) if k == "named"}
    unused = [n for n in declared if n not in used]
    if DATA_DIR not in mine:
        elsewhere = [(s, t) for s, t, k in mounts(db) if k == "named"]
        if elsewhere:
            fail(f"db mounts the volume {elsewhere[0][0]} at {elsewhere[0][1]}, but Postgres 16 keeps "
                 f"its data in {DATA_DIR}. Write - {elsewhere[0][0]}:{DATA_DIR}.", see=VOLUMES)
        if unused:
            fail(f"The volume {unused[0]} is declared at the bottom of compose.yaml but no service "
                 f"uses it. Under db:, add volumes: with - {unused[0]}:{DATA_DIR}.", see=VOLUMES)
        fail(f"db doesn't keep {DATA_DIR} in a named volume. Under db:, add volumes: with "
             f"- pgdata:{DATA_DIR}.", see=VOLUMES)
    source, kind = mine[DATA_DIR]
    if kind == "bind":
        fail(f"db keeps its data in the folder {source} on your computer (a bind mount). Postgres's "
             "files would then sit in your project, where git sees them, and they belong to another "
             f"user so you can't easily delete them. Use a named volume: - pgdata:{DATA_DIR}.",
             see=VOLUMES)
    if kind == "anonymous" or source is None:
        fail(f"- {DATA_DIR} on its own makes a volume with no name, and down forgets it. Give it a "
             f"name: - pgdata:{DATA_DIR}, and declare pgdata: at the bottom.", see=VOLUMES)
    expect(source in declared,
           f"db uses the volume {source}, but it isn't declared. At the bottom of compose.yaml, at "
           f"the left edge, add:\nvolumes:\n  {source}:", see=VOLUMES)


# ---------------------------------------------------------------------------------------------
# Task 5: seed files
# ---------------------------------------------------------------------------------------------

# The books table may be written books, public.books or "books" (all the same table).
BOOKS_TABLE = r'(?:"?public"?\s*\.\s*)?"?books"?(?!\w)'
INSERT_BOOKS = re.compile(rf"insert\s+into\s+(?:only\s+)?{BOOKS_TABLE}", re.I)
CREATE_BOOKS = re.compile(rf"create\s+(?:unlogged\s+)?table\s+(?:if\s+not\s+exists\s+)?{BOOKS_TABLE}", re.I)


def check_seed(work: Path) -> None:
    db = service(work, "db") or {}
    app = service(work, "app") or {}
    seed = work / "seed"
    here = [(s, k) for s, t, k in mounts(db) if t == INITDB]
    if not here:
        if any(t == INITDB for _, t, _ in mounts(app)):
            fail(f"The seed folder is mounted into app, but it's Postgres (in db) that runs the "
                 f"files in {INITDB}. Move the line under db:'s volumes:.", see=SEEDING)
        near = [t for s, t, _ in mounts(db) if s and "seed" in str(s)]
        if near:
            fail(f"db mounts the seed folder at {near[0]}, but Postgres only looks in {INITDB}. "
                 f"Write - ./seed:{INITDB}:ro.", see=SEEDING)
        fail(f"db doesn't see your seed files yet. Under db:'s volumes:, add - ./seed:{INITDB}:ro",
             see=SEEDING)
    source, kind = here[0]
    if kind != "bind":
        fail(f"- {source}:{INITDB} mounts a named volume called {source}, not your folder: a folder "
             f"must start with ./ (write - ./seed:{INITDB}:ro).", see=SEEDING)
    folder = (work / str(source)).resolve()
    if folder != seed.resolve():
        fail(f"db mounts {source} at {INITDB}, but your seed files are in the seed folder. Write "
             f"- ./seed:{INITDB}:ro.", see=SEEDING)
    files = sorted(p for p in seed.iterdir() if p.is_file()) if seed.is_dir() else []
    wrong = [p.name for p in files if p.suffix.lower() in (".txt", ".psql", ".pgsql") or p.suffix == ".SQL"]
    if wrong:
        fail(f"Postgres only runs seed files whose names end in .sql (or .sh). Rename {wrong[0]}.",
             see=SEEDING)
    sql = [p for p in files if p.name.endswith(".sql")]
    inserts = [p for p in sql if INSERT_BOOKS.search(p.read_text(errors="replace"))]
    if not inserts:
        fail("Your seed folder has no file that adds books. Create seed/02-books.sql with an "
             "INSERT INTO books (title, author, year) VALUES ... adding at least 3 books.", see=TASK5)
    creates = [p for p in sql if CREATE_BOOKS.search(p.read_text(errors="replace"))]
    if not creates:
        fail("Nothing in seed/ creates the books table any more (seed/01-tables.sql did). Get it "
             "back (run this in work/docker-compose): "
             "cp ../../modules/docker-compose/starter/seed/01-tables.sql seed/", see=SEEDING)
    first_insert, first_create = inserts[0], creates[0]
    if first_insert.name < first_create.name and first_insert not in creates:
        fail(f"Postgres runs seed files in name order, so {first_insert.name} runs before "
             f"{first_create.name} has made the books table. Rename it so it sorts after, like "
             "02-books.sql.", see=SEEDING)


STATIC = {
    1: [check_file, check_db_image, check_db_password, check_secrets],
    2: [check_app_build, check_app_host, check_app_password, check_app_ports],
    3: [check_healthcheck, check_depends_on],
    4: [check_volume],
    5: [check_seed],
}


def static_problem(work: Path, task: int) -> tuple[int, str] | None:
    """The first static problem in tasks 1..task, as (task, message), or None."""
    for number in range(1, task + 1):
        for check in STATIC[number]:
            try:
                check(work)
            except FriendlyFailure as exc:
                return number, exc.friendly
    return None


def passes(work: Path, task: int) -> bool:
    return all(_ok(check, work) for check in STATIC[task])


def _ok(check, work) -> bool:
    try:
        check(work)
    except FriendlyFailure:
        return False
    return True


# ---------------------------------------------------------------------------------------------
# Docker
# ---------------------------------------------------------------------------------------------

DOCKER_HELP = (
    "In a Codespace: Docker starts with the Codespace. Wait a minute, then run docker info in the "
    "terminal. If it still fails, your Codespace may be older than the course's Docker support: run "
    "uv run course upgrade, then press Ctrl+Shift+P (Cmd+Shift+P on a Mac) and choose "
    "\"Codespaces: Rebuild Container\". Your files stay.\n"
    "On your own computer: start Docker Desktop (or Colima, or the docker service), wait until it "
    "says it's running, then check that docker info and docker compose version both work."
)


def _short(text: str) -> str:
    lines = [line.strip() for line in text.strip().splitlines() if line.strip()]
    return lines[-1][:300] if lines else "no output"


@functools.cache
def docker_problem() -> str | None:
    """None if Docker and Compose are ready; otherwise the one message every Docker check shows."""
    try:
        server = subprocess.run(["docker", "version", "--format", "{{.Server.Version}}"],
                                capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30)
    except FileNotFoundError:
        return "These checks start your services with Docker, but the docker command isn't installed.\n" + DOCKER_HELP
    except subprocess.TimeoutExpired:
        return "These checks need Docker, but docker didn't answer within 30 seconds.\n" + DOCKER_HELP
    if server.returncode != 0:
        return ("These checks start your services with Docker, but I can't reach the Docker engine "
                f"(docker version said: {_short(server.stderr or server.stdout)}).\n" + DOCKER_HELP)
    try:
        compose = subprocess.run(["docker", "compose", "version", "--short"], capture_output=True,
                                 text=True, stdin=subprocess.DEVNULL, timeout=30)
    except subprocess.TimeoutExpired:
        return "docker compose version didn't answer within 30 seconds.\n" + DOCKER_HELP
    if compose.returncode != 0:
        return ("Docker is running, but Docker Compose isn't installed: docker compose version "
                f"said: {_short(compose.stderr or compose.stdout)}. Install the Docker Compose plugin "
                "(Docker Desktop includes it).\n" + DOCKER_HELP)
    version = tuple(int(n) for n in re.findall(r"\d+", compose.stdout)[:2]) or (0, 0)
    if version < (2, 24):
        return (f"Your Docker Compose is version {compose.stdout.strip()}, too old for these checks. "
                "Update Docker (Docker Desktop, or the docker-compose-plugin package) to get "
                "Compose 2.24 or newer.")
    return None


# ---------------------------------------------------------------------------------------------
# The live run
# ---------------------------------------------------------------------------------------------

# The whole check gets 900 seconds (check_timeout). Worst case: Docker's own checks (60), the
# sweep of an interrupted run (2 x 65), the live run(s) (BUDGET), and up to two clean-ups
# (2 x (CLEANUP + 30)) stay under that: 60 + 130 + 500 + 180 = 870.
BUDGET = 500
CLEANUP = 60


class OutOfTime(Exception):
    pass


@dataclass
class Live:
    """What the live run saw. Each task's live check reads the part it needs."""
    project: str = ""
    ordered: bool = False          # started everything at once (Task 3 in place)
    persisted: bool = False        # tried down / up (Task 4 in place)
    db_answer: str | None = None   # SELECT version(), from psql in the db container
    first_list: str | None = None  # `python -m library list` before anything was added
    added_list: str | None = None  # ... after adding TEST_BOOK
    later_list: str | None = None  # ... after down (no -v) and up again
    initdb_files: str | None = None
    seed_problem: str | None = None  # the seed files broke the database: the rest ran without them
    problems: dict = field(default_factory=dict)  # stage -> friendly message

    def problem(self, *stages: str) -> str | None:
        for stage in stages:
            if stage in self.problems:
                return self.problems[stage]
        return None


class Compose:
    """docker compose, always with our own project name and a time limit."""

    def __init__(self, work: Path, override: Path, deadline: float):
        self.work = work
        self.project = f"{PREFIX}{uuid.uuid4().hex[:8]}"
        self.files = ["-f", str(compose_file(work)), "-f", str(override)]
        self.deadline = deadline
        self.env = {k: v for k, v in os.environ.items()
                    if k not in ("COMPOSE_PROJECT_NAME", "COMPOSE_FILE", "COMPOSE_PROFILES")}
        self.env["POSTGRES_PASSWORD"] = f"grader-{uuid.uuid4().hex}"
        self.env["COMPOSE_PROGRESS"] = "plain"
        self.env["NO_COLOR"] = "1"

    def __call__(self, *args: str, timeout: float = 60, budgeted: bool = True) -> tuple[int, str]:
        if budgeted:
            left = self.deadline - time.monotonic()
            if left < 5:
                raise OutOfTime()
            timeout = min(timeout, left)
        cmd = ["docker", "compose", "-p", self.project, "--project-directory", str(self.work),
               *self.files, *args]
        try:
            p = subprocess.run(cmd, cwd=self.work, env=self.env, capture_output=True, text=True,
                               stdin=subprocess.DEVNULL, timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            out = (exc.stdout or b"") + (exc.stderr or b"")
            out = out.decode(errors="replace") if isinstance(out, bytes) else out
            if budgeted and self.deadline - time.monotonic() < 5:
                raise OutOfTime() from None
            return 124, f"(stopped after {int(timeout)} seconds)\n{out}"
        return p.returncode, (p.stdout or "") + (p.stderr or "")

    def logs(self, name: str) -> str:
        try:
            return self("logs", "--no-color", "--no-log-prefix", "--tail", "60", name, timeout=30)[1]
        except (OSError, OutOfTime):
            return ""

    def health(self, name: str) -> str:
        """What the health check said lately: each different answer once, one per line, the last 2."""
        try:
            rc, ids = self("ps", "-aq", name, timeout=30)
        except (OSError, OutOfTime):
            return ""
        if rc or not ids.strip():
            return ""
        try:
            p = subprocess.run(["docker", "inspect", "--format", "{{json .State.Health.Log}}",
                                ids.split()[0]],
                               capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30)
            entries = json.loads(p.stdout.strip() or "null") or []
        except (OSError, subprocess.TimeoutExpired, ValueError):
            return ""
        return distinct_answers(e.get("Output", "") for e in entries if isinstance(e, dict))


def distinct_answers(outputs, keep: int = 2) -> str:
    """Each different non-empty answer once (in order), whitespace tidied, the last `keep` of them,
    one per line, none cut off in the middle (very long ones lose their middle instead)."""
    seen: list[str] = []
    for output in outputs:
        text = " ".join(str(output).split())
        if text and text not in seen:
            seen.append(text)
    return "\n".join(t if len(t) <= 600 else t[:300] + " ... " + t[-290:] for t in seen[-keep:])


def override_file(work: Path, folder: Path, skip_seed: bool = False) -> Path:
    """Unpublish every port: the checks talk to the app with exec, so they never clash with
    your own copy (or anything else) already using port 8000 on this computer.
    With skip_seed, also leave out db's seed folder (to check the other tasks without it)."""
    lines = ["services:"]
    for name, svc in services(work).items():
        settings = []
        if svc.get("ports"):
            settings.append("    ports: !reset []")
        if skip_seed and name == "db":
            kept = [v for v, (_, target, _) in zip(svc.get("volumes") or [], mounts(svc)) if target != INITDB]
            settings.append(f"    volumes: !override {json.dumps(kept)}" if kept else "    volumes: !reset []")
        if settings:
            lines += [f"  {name}:", *settings]
    path = folder / "checks-override.yaml"
    path.write_text("\n".join(lines if len(lines) > 1 else ["services: {}"]) + "\n")
    return path


def explain(output: str, compose: Compose | None = None, stage: str = "",
            app_logs: str | None = None, db_logs: str | None = None) -> str:
    """Turn what docker compose printed (plus the services' logs) into one friendly message."""
    if app_logs is None:
        app_logs = compose.logs("app") if compose else ""
    if db_logs is None:
        db_logs = compose.logs("db") if compose else ""
    everything = "\n".join([output, app_logs, db_logs])
    for line in app_logs.splitlines() + output.splitlines():
        if "Library app error:" in line:
            return ("The app stopped with this error:\n"
                    + line.split("Library app error:", 1)[1].strip())
    if any(t in everything.lower() for t in ("port is already allocated", "address already in use",
                                              "ports are not available")):
        return ("A port in compose.yaml is already in use on this computer (\"port is already "
                "allocated\" or \"address already in use\"). Is another copy still running? Stop it with docker compose down, or "
                "use a different number on the left of the colon in ports:.")
    if "superuser password is not specified" in db_logs or "Database is uninitialized" in db_logs:
        return ("Postgres stopped because it got no password. Its POSTGRES_PASSWORD must be "
                "${POSTGRES_PASSWORD}, and the variable must be set (in .env on your computer).")
    seed = re.search(r"psql:(/docker-entrypoint-initdb\.d/[^:]+):(\d+): ERROR:\s*(.+)", db_logs)
    if seed:
        name, error = seed.group(1).rsplit("/", 1)[-1], seed.group(3).strip()
        message = (f"{SEED_FAILED} seed/{name}. The statement that ends on line {seed.group(2)} "
                   f"failed with: ERROR: {error}. Postgres stops at the first error, so a database "
                   "with this seed file never starts.")
        if re.match(r'column ".*" does not exist', error):
            message += (" In SQL, text goes in single quotes, like 'Dune'. Double quotes mean the "
                        "name of a column.")
        elif "relation" in error and "does not exist" in error:
            message += " The table isn't there yet: does a file that sorts earlier (01-tables.sql) create it?"
        return message
    if "has no healthcheck configured" in everything:
        return ("The app waits for db to be healthy (condition: service_healthy), but db has no "
                "healthcheck:, so it never becomes healthy. Add a healthcheck: under db:.")
    if "is unhealthy" in everything or "dependency failed to start" in everything:
        said = compose.health("db") if compose else ""
        try:
            command = health_command(service(compose.work, "db") or {}) if compose else None
        except FriendlyFailure:
            command = None
        message = "The db service never became healthy, so the app was never started."
        if "executable file not found" in said or "not found in $PATH" in said:
            return (message + " Docker can't find the program its health check tries to run. "
                    "Usually the whole command is ONE item in the test: list. In a CMD list, write "
                    "one word per item, each in double quotes: [\"CMD\", \"pg_isready\", \"-h\", "
                    "\"localhost\", \"-U\", \"postgres\"]. The health check said:\n" + said)
        message += " Its health check keeps failing"
        if said:
            message += ". It said:\n" + said + "\n"
        else:
            message += ". "
        return (message + "Run the same command yourself to see why: docker compose exec db "
                + (command or "pg_isready -h localhost -U postgres"))
    if "failed to solve" in everything or "failed to read dockerfile" in everything.lower():
        return ("Docker couldn't build the app's image: " + _short(output)
                + "\nIf you changed anything in app/, get the original back (run this in "
                "work/docker-compose): cp -r ../../modules/docker-compose/starter/app .")
    if "pull access denied" in everything or "manifest unknown" in everything or "not found: manifest" in everything:
        return f"Docker couldn't download an image: {_short(output)}. Check the image: names in compose.yaml."
    if "toomanyrequests" in everything or "dial tcp" in everything or "TLS handshake" in everything:
        return f"Docker couldn't download an image (a network problem): {_short(output)}. Try again in a minute."
    if output.startswith("(stopped after"):
        return (f"docker compose {stage} took too long and was stopped. Run docker compose up -d "
                "yourself and look at docker compose logs.")
    tail = "\n".join(everything.strip().splitlines()[-8:])
    return f"Starting your services failed. The last lines Docker printed:\n{tail}"


def _list(compose: Compose, live: Live, key: str) -> str | None:
    rc, out = compose("exec", "-T", "app", "python", "-m", "library", "list", timeout=60)
    if rc != 0:
        live.problems.setdefault(key, explain(out, compose, "exec"))
        return None
    return out


def _start(compose: Compose, live: Live, has_app: bool, key: str | None = None) -> bool:
    """Start the services: all at once when Task 3 is in place (what Task 3 checks), else one by
    one: db, then (once Postgres answers) app. If starting all at once fails, the one-by-one start
    still runs, so that a Task 3 mistake doesn't hide whether Tasks 1 and 2 work.
    Problems go in live.problems under their stage, or all under `key` if it's given."""
    if live.ordered and has_app:
        rc, out = compose("up", "-d", "--wait", "--wait-timeout", "120", timeout=420)
        if rc == 0:
            return True
        live.problems[key or "up"] = explain(out, compose, "up")
        if key or live.problems[key or "up"].startswith(SEED_FAILED):
            return False  # (a broken seed file gets a run of its own without it: see _live)
    rc, out = compose("up", "-d", "--no-deps", "db", timeout=420)
    if rc != 0:
        live.problems.setdefault(key or "db", explain(out, compose, "up"))
        return False
    stop = time.monotonic() + 60
    for _ in range(60):  # wait (at most a minute) for Postgres to accept connections, as Task 3 will
        rc, out = compose("exec", "-T", "db", "pg_isready", "-h", "localhost", "-U", "postgres", timeout=15)
        if rc == 0 or time.monotonic() > stop or "is not running" in out:
            break
        time.sleep(1)
    if rc != 0:
        live.problems.setdefault(key or "db", explain(out, compose, "up") if "is not running" in out else
                                 "Postgres started, but still wasn't ready after a minute. Look at "
                                 "docker compose logs db.")
        return False
    if has_app:
        rc, out = compose("up", "-d", "--no-deps", "app", timeout=420)
        if rc != 0:
            live.problems.setdefault(key or "app", explain(out, compose, "up"))
            return False
    return True


@functools.cache
def _live(work: Path) -> Live:
    """One live run. If the seed files (optional Task 5) stop Postgres from starting, run again
    without them, so that mistake only fails Task 5 and the other tasks are still checked."""
    deadline = time.monotonic() + BUDGET
    sweep(work)
    live = _run(work, False, deadline)
    seed = next((p for p in live.problems.values() if p and p.startswith(SEED_FAILED)), None)
    if seed is None:
        return live
    again = _run(work, True, deadline)
    again.seed_problem = seed
    return again


def _run(work: Path, skip_seed: bool, deadline: float) -> Live:
    live = Live()
    with tempfile.TemporaryDirectory() as tmp:
        compose = Compose(work, override_file(work, Path(tmp), skip_seed), deadline)
        live.project = compose.project
        has_app = built = "app" in services(work)
        live.ordered = has_app and passes(work, 2) and passes(work, 3)
        try:
            rc, out = compose("config", "-q", timeout=60)
            if rc != 0:
                live.problems["config"] = ("docker compose can't read compose.yaml: "
                                           + _short(out) + "\nRun docker compose config to see it too.")
                return live
            if has_app:
                rc, out = compose("build", "app", timeout=480)
                if rc != 0:
                    live.problems["build"] = explain(out, None, "build")
            if "build" in live.problems:
                has_app = live.ordered = False  # still start db, so Task 1 can be checked
            started = _start(compose, live, has_app)
            rc, out = compose("exec", "-T", "db", "psql", "-U", "postgres", "-tAc", "SELECT version()", timeout=30)
            if rc == 0:
                live.db_answer = out.strip()
            elif not live.problems:
                live.problems["db"] = explain(out, compose, "exec")
            if not (started and has_app):
                return live
            live.first_list = _list(compose, live, "app")
            if live.first_list is None:
                return live
            rc, out = compose("exec", "-T", "app", "python", "-m", "library", "add", *TEST_BOOK, timeout=60)
            if rc != 0:
                live.problems["app"] = explain(out, compose, "exec")
                return live
            live.added_list = _list(compose, live, "app")
            if books(live.first_list) < 3 and passes(work, 5):
                rc, out = compose("exec", "-T", "db", "ls", INITDB, timeout=30)
                live.initdb_files = out.strip() if rc == 0 else None
            if live.added_list is None or not passes(work, 4):
                return live
            live.persisted = True
            rc, out = compose("down", timeout=120)
            if rc != 0:
                live.problems["persist"] = explain(out, compose, "down")
                return live
            if _start(compose, live, has_app, key="persist"):
                live.later_list = _list(compose, live, "persist")
        except OutOfTime:
            live.problems["time"] = (f"Starting and checking your services took more than {BUDGET // 60} "
                                     "minutes, so I stopped. Try docker compose up -d yourself and "
                                     "watch docker compose logs. (The very first run downloads images: "
                                     "try the check again.)")
        finally:
            cleanup(compose, built)
    return live


def books(listing: str | None) -> int:
    return len(re.findall(r"^\d+\. ", listing or "", re.MULTILINE))


PREFIX = "course-check-docker-compose-"


def sweep(work: Path) -> None:
    """Remove what an interrupted earlier check left behind (Ctrl+C, or a time-out, can stop a
    check before it cleans up). Only projects the checks made for THIS work folder: their names
    start with PREFIX, and Compose labels their containers with the folder they came from."""
    try:
        p = subprocess.run(
            ["docker", "ps", "-a", "--filter", f"name={PREFIX}", "--format",
             '{{.Label "com.docker.compose.project"}}\t{{.Label "com.docker.compose.project.working_dir"}}'],
            capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return
    here = work.resolve()
    stale = set()
    for line in p.stdout.splitlines():
        project, _, folder = line.partition("\t")
        if project.startswith(PREFIX) and folder and Path(folder).resolve() == here:
            stale.add(project)
    for project in sorted(stale)[:2]:
        try:
            with tempfile.TemporaryDirectory() as empty:  # no compose.yaml here: Compose goes by labels
                subprocess.run(["docker", "compose", "-p", project, "down", "-v", "--remove-orphans",
                                "--timeout", "5"], cwd=empty, capture_output=True,
                               stdin=subprocess.DEVNULL, timeout=45)
            subprocess.run(["docker", "image", "rm", f"{project}-app"], capture_output=True,
                           stdin=subprocess.DEVNULL, timeout=20)
        except (OSError, subprocess.TimeoutExpired):
            pass


def cleanup(compose: Compose, has_app: bool) -> None:
    """Remove everything this run made, and nothing else: its containers, network, volumes and
    the app image it built (named after its own project)."""
    try:
        compose("down", "-v", "--remove-orphans", "--timeout", "5", timeout=CLEANUP, budgeted=False)
    except OSError:
        pass
    if has_app:
        try:
            subprocess.run(["docker", "image", "rm", f"{compose.project}-app"], capture_output=True,
                           stdin=subprocess.DEVNULL, timeout=30)
        except (OSError, subprocess.TimeoutExpired):
            pass


def work_folder() -> Path:
    from course.testing import work_dir
    return work_dir()


def live(task: int) -> Live:
    """Run (once) the services for real, after Task `task`'s other checks pass and Docker is up."""
    work = work_folder()
    problem = static_problem(work, task)
    if problem:
        number, _ = problem
        fail(f"Not tried yet: this check starts your services for real once every other check in "
             f"Task {number} passes. Fix those first (they don't need Docker).", see=TASKS[number])
    trouble = docker_problem()
    if trouble:
        fail(trouble, see=BEFORE)
    return _live(work)
