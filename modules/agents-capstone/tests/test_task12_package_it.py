"""Package it"""

import contextlib
import os
import re
import sys
import tomllib
import types
from urllib.parse import urlparse

from _checks import (
    PACKAGE, TASK12, FriendlyFailure, call, clean_env, committed_text, course, explain, function,
    loaded, rel,
)

from course.testing import expect, expect_no_keys_committed, fail, work_root

OPTIONAL = True

MAKE = "Write it as the lesson shows, then commit it."
HEAVY = ("torch", "transformers", "sentence-transformers", "sentence_transformers")
NEEDED = ("fastapi", "uvicorn", "httpx", "python-dotenv", "pydantic", "langgraph",
          "langgraph-checkpoint-sqlite", "langgraph-checkpoint-postgres", "psycopg",
          "opentelemetry-api")
SECRETS = ("POSTGRES_PASSWORD", "DESK_KEYS", "LLM_API_KEY")
URL = "postgresql://desk:check-password@postgres:5432/desk"


def text_of(name):
    return committed_text(rel(name), MAKE, TASK12)


# ---------------------------------------------------------------------------------------------
# open_checkpointer's Postgres branch, on stand-ins for psycopg and PostgresSaver


class Recorder:
    """Stand-ins for psycopg, psycopg_pool and langgraph.checkpoint.postgres that record what
    they're asked to do (the real ones need a Postgres server)."""

    def __init__(self):
        self.connections, self.savers = [], []
        self.dict_row = object()

    def modules(self):
        record = self

        class Connection:
            def __init__(self, conninfo, kwargs):
                self.conninfo, self.kwargs = conninfo, kwargs

            @classmethod
            def connect(cls, conninfo="", **kwargs):
                connection = cls(conninfo, kwargs)
                record.connections.append(connection)
                return connection

            def close(self):
                pass

        class ConnectionPool:
            def __init__(self, conninfo="", *args, kwargs=None, **rest):
                self.conninfo, self.kwargs = conninfo, dict(kwargs or {})
                record.connections.append(self)

            def open(self, *args, **kwargs):
                pass

        class PostgresSaver:
            def __init__(self, conn, *args, **kwargs):
                self.conn, self.set_up = conn, 0
                record.savers.append(self)

            def setup(self):
                self.set_up += 1

            @classmethod
            @contextlib.contextmanager
            def from_conn_string(cls, conn_string, **kwargs):
                yield cls(Connection.connect(conn_string, autocommit=True, prepare_threshold=0,
                                             row_factory=record.dict_row))

        psycopg = types.ModuleType("psycopg")
        psycopg.Connection, psycopg.connect = Connection, Connection.connect
        rows = types.ModuleType("psycopg.rows")
        rows.dict_row = self.dict_row
        psycopg.rows = rows
        pool = types.ModuleType("psycopg_pool")
        pool.ConnectionPool = ConnectionPool
        postgres = types.ModuleType("langgraph.checkpoint.postgres")
        postgres.PostgresSaver = PostgresSaver
        return {"psycopg": psycopg, "psycopg.rows": rows, "psycopg_pool": pool,
                "langgraph.checkpoint.postgres": postgres}


@contextlib.contextmanager
def stand_ins(recorder):
    names = recorder.modules()
    saved = {name: sys.modules.get(name) for name in names}
    sys.modules.update(names)
    try:
        yield
    finally:
        for name, module in saved.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module


def test_postgres_checkpointer():
    """open_checkpointer gives a PostgresSaver for a postgresql:// URL: autocommit, dict rows, set up"""
    recorder = Recorder()
    outside = clean_env()
    with stand_ins(recorder), course() as c, loaded(c) as m:
        os.environ.update(outside)
        open_checkpointer = function(m.pipeline, "open_checkpointer")
        for url in (URL, URL.replace("postgresql://", "postgres://", 1)):
            recorder.connections.clear()
            recorder.savers.clear()
            what = f"open_checkpointer({url!r})"
            try:
                saver = open_checkpointer(url)
            except FriendlyFailure:
                raise
            except Exception as exc:  # noqa: BLE001 - the learner's error, explained
                if recorder.connections:
                    explain(what, exc)
                saver = None
            expect(recorder.connections,
                   f"{what} didn't connect to Postgres. From Task 12, a path that starts "
                   "postgres:// or postgresql:// is a Postgres URL: connect to it with psycopg "
                   "and give back a PostgresSaver on that connection.", see=PACKAGE)
            connection = recorder.connections[-1]
            expect(connection.conninfo == url, f"{what} connected to {connection.conninfo!r}, not "
                   "the URL it was given.", see=TASK12)
            expect(connection.kwargs.get("autocommit") is True,
                   f"{what} connected without autocommit=True. PostgresSaver commits as it goes: "
                   "without autocommit its setup() and writes sit in a transaction that's never "
                   "committed.", see=PACKAGE)
            expect(connection.kwargs.get("row_factory") is recorder.dict_row,
                   f"{what} connected without row_factory=dict_row (from psycopg.rows): "
                   "PostgresSaver reads each row by column name.", see=PACKAGE)
            expect(recorder.savers and saver is recorder.savers[-1],
                   f"{what} gave back {type(saver).__name__}, not the PostgresSaver it made.",
                   see=TASK12)
            expect(saver.set_up == 1, f"{what} called setup() {saver.set_up} times: call it once, "
                   "so the checkpoint tables exist before the first ticket.", see=PACKAGE)
        saver = call("open_checkpointer(a file path)", open_checkpointer,
                     str(c.folder / "checkpoints.db"))
        expect(type(saver).__name__ == "SqliteSaver",
               f"open_checkpointer(a file path) gave back {type(saver).__name__}: a path that "
               "isn't a Postgres URL still gets a SqliteSaver, as in Task 1.", see=TASK12)


# ---------------------------------------------------------------------------------------------
# The four files


def instructions(dockerfile):
    """The Dockerfile's instructions, (KEYWORD, rest), with continuation lines joined."""
    joined = re.sub(r"\\\n", " ", dockerfile)
    out = []
    for line in joined.splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            word, _, rest = line.partition(" ")
            out.append((word.upper(), rest.strip()))
    return out


def test_dockerfile():
    """the Dockerfile builds a small image: pinned slim Python, the code and tickets, a user that isn't root"""
    steps = instructions(text_of("Dockerfile"))
    froms = [rest for word, rest in steps if word == "FROM"]
    expect(froms and re.match(r"python:3\.12\.\d+-slim(\b|@)", froms[-1].split()[0]),
           f"The Dockerfile's image starts FROM {froms[-1] if froms else '(nothing)'}. Use a slim "
           "Python pinned to the patch version: FROM python:3.12.16-slim.", see=PACKAGE)
    runs = " ".join(rest for word, rest in steps if word == "RUN")
    expect(re.search(r"pip install[^&;]*-r\s+\S*requirements\.txt", runs),
           "The Dockerfile never installs requirements.txt: RUN pip install --no-cache-dir -r "
           "requirements.txt.", see=PACKAGE)
    copied = " ".join(rest for word, rest in steps if word in ("COPY", "ADD"))
    for name in ("app.py", "pipeline.py", "agent.py", "desk.py", "tools.py"):
        expect(name in copied or re.search(r"\*\.py\b|(^|\s)\.(\s|/|$)", copied),
               f"The Dockerfile never copies {name} into the image: the API imports it.",
               see=PACKAGE)
    expect(re.search(r"support-tickets|(^|\s|=)data\b", copied),
           "The Dockerfile never copies the tickets (data/support-tickets.jsonl and "
           "support-attacks.jsonl): desk.py reads them from ../../data when it makes the desk. "
           "Give the build the data folder as a second context, as the lesson shows.",
           see=PACKAGE)
    expect(not re.search(r"(^|[\s/])\.env\b", copied), "The Dockerfile copies a .env into the "
           "image. Settings come from the environment at run time, never baked in.", see=PACKAGE)
    baked = " ".join(rest for word, rest in steps if word in ("ENV", "ARG"))
    named = [s for s in SECRETS if re.search(rf"\b{s}\b", baked)]
    expect(not named, f"The Dockerfile sets {', '.join(named)}: anyone with the image could read "
           "it. Pass secrets at run time (compose.yaml's environment), never in the image.",
           see=PACKAGE)
    users = [rest for word, rest in steps if word == "USER"]
    expect(users and users[-1].split(":")[0] not in ("root", "0"),
           "The Dockerfile never switches away from root. Make a user (RUN useradd ...) and add "
           "USER app before the CMD, so a bug in the app can't change the image's files.",
           see=PACKAGE)
    run_cmd = " ".join(rest for word, rest in steps if word in ("CMD", "ENTRYPOINT"))
    expect("uvicorn" in run_cmd and "app:app" in run_cmd and "0.0.0.0" in run_cmd,
           "The Dockerfile's CMD should start uvicorn app:app --host 0.0.0.0: inside a "
           "container, 127.0.0.1 can't be reached from outside it.", see=PACKAGE)


def requirement_names(text):
    """{name: (extras, version or None)} from requirements.txt."""
    out = {}
    for line in text.splitlines():
        line = line.split("#")[0].strip()
        if not line:
            continue
        match = re.match(r"([A-Za-z0-9_.-]+)(\[[^\]]*\])?\s*(==\s*([^\s;]+))?", line)
        if match:
            name = re.sub(r"[-_.]+", "-", match.group(1)).lower()
            out[name] = (match.group(2) or "", match.group(4))
    return out


def locked_versions():
    path = work_root() / "uv.lock"
    if not path.is_file():
        return {}
    try:
        lock = tomllib.loads(path.read_text())
    except tomllib.TOMLDecodeError:
        return {}
    return {re.sub(r"[-_.]+", "-", p["name"]).lower(): p.get("version")
            for p in lock.get("package", []) if "name" in p}


def test_requirements_and_dockerignore():
    """requirements.txt pins what the API imports, at the versions you tested; .dockerignore keeps out .env and the databases"""
    text = text_of("requirements.txt")
    names = requirement_names(text)
    heavy = sorted(n for n in names if n in HEAVY)
    expect(not heavy, f"requirements.txt installs {', '.join(heavy)}: the desk never needs it, and "
           "it's hundreds of MB.", see=PACKAGE)
    missing = [n for n in NEEDED if n not in names]
    expect(not missing, f"requirements.txt has no {', '.join(missing)}: the desk imports it in the "
           "container (langgraph-checkpoint-postgres and psycopg for Postgres).", see=PACKAGE)
    unpinned = [n for n, (_, version) in names.items() if not version]
    expect(not unpinned, f"requirements.txt doesn't pin {', '.join(unpinned[:3])}: write each as "
           "name==version, so every build installs the same thing.", see=PACKAGE)
    extras = names["psycopg"][0]
    expect("binary" in extras or "c" in extras.strip("[]").split(",") or "psycopg-binary" in names,
           "requirements.txt installs psycopg without a driver: the slim image has no libpq. Use "
           "psycopg[binary]==<version>.", see=PACKAGE)
    locked = locked_versions()
    for name, (_, version) in names.items():
        if locked.get(name) and version and locked[name] != version:
            fail(f"requirements.txt pins {name}=={version}, but the course folder's uv.lock has "
                 f"{locked[name]}, the version your checks ran against. Pin the same one, so the "
                 "image runs what you tested.", see=PACKAGE)
    ignored = {line.strip().rstrip("/") for line in text_of(".dockerignore").splitlines()}
    expect(".env" in ignored, ".dockerignore doesn't list .env: it would send your settings, "
           "with any real key, into the build.", see=PACKAGE)
    expect("*.db" in ignored or {"desk.db", "checkpoints.db"} <= ignored,
           ".dockerignore doesn't keep out the databases (*.db): your desk.db and checkpoints.db "
           "hold customers' tickets, and would be baked into the image.", see=PACKAGE)


def environment_of(service):
    env = service.get("environment") or {}
    if isinstance(env, list):
        env = dict((str(item).split("=", 1) + [""])[:2] for item in env)
    return {str(k): ("" if v is None else str(v)) for k, v in env.items()}


def target(volume):
    """Where a volume is mounted in the container (short or long syntax)."""
    if isinstance(volume, dict):
        return str(volume.get("target", ""))
    parts = str(volume).split(":")
    return parts[1] if len(parts) > 1 else parts[0]


def a_variable(value):
    return bool(re.fullmatch(r"\$\{[A-Za-z_][A-Za-z0-9_]*(:?[-?][^}]*)?\}", value.strip()))


def test_compose():
    """compose.yaml runs the API and a pinned Postgres, with secrets from the environment and ports on 127.0.0.1 only"""
    import yaml

    text = text_of("compose.yaml")
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as err:
        fail(f"compose.yaml isn't valid YAML: {err}. Check the indentation: two spaces per level.",
             see=PACKAGE)
    services = data.get("services") if isinstance(data, dict) else None
    if not isinstance(services, dict) or not services:
        fail("compose.yaml has no services: write two, api (build: .) and postgres.", see=PACKAGE)
    api = next((s for s in services.values() if isinstance(s, dict) and s.get("build")), None)
    if api is None:
        fail("No service in compose.yaml builds the image: give the api service build: .",
             see=PACKAGE)
    pg_name, pg = next(((n, s) for n, s in services.items() if isinstance(s, dict)
                        and str(s.get("image", "")).startswith("postgres")), (None, None))
    if pg is None:
        fail("compose.yaml has no Postgres service: add one, postgres, with image: "
             "postgres:<version>.", see=PACKAGE)
    tag = str(pg["image"]).partition(":")[2]
    expect(re.match(r"\d+(\.\d+)?", tag), f"The Postgres image is {pg['image']}: pin its version "
           "(postgres:18.7-alpine), so a new release never changes your database under you.",
           see=PACKAGE)
    for name, service in services.items():
        ports = [str(p.get("host_ip", "") + ":" if isinstance(p, dict) else p)
                 for p in (service or {}).get("ports") or []]
        expect(all(p.startswith("127.0.0.1:") for p in ports),
               f"The {name} service publishes {ports}: publish on your computer only, "
               "\"127.0.0.1:8000:10000\" (and Postgres needs no port at all).", see=PACKAGE)
    test = pg.get("healthcheck", {}).get("test") if isinstance(pg.get("healthcheck"), dict) else None
    expect(test and "pg_isready" in str(test),
           "The Postgres service has no health check: add one that runs pg_isready, so the API "
           "starts only once the database answers.", see=PACKAGE)
    depends = api.get("depends_on") or {}
    condition = depends.get(pg_name, {}).get("condition") if isinstance(depends, dict) else None
    expect(condition == "service_healthy",
           f"The api service should wait for {pg_name} to be healthy: depends_on: {pg_name}: "
           "condition: service_healthy. Without it, the API starts first and can't connect.",
           see=PACKAGE)
    env = environment_of(api)
    url = env.get("CHECKPOINTS_DB", "")
    parsed = urlparse(url)
    expect(parsed.scheme in ("postgresql", "postgres"),
           f"The api service's CHECKPOINTS_DB is {url or 'not set'}: set it to the Postgres URL, "
           f"postgresql://desk:${{POSTGRES_PASSWORD}}@{pg_name}:5432/desk, so every replica "
           "shares one set of threads.", see=PACKAGE)
    expect(url.split("@")[-1].split(":")[0].split("/")[0] == pg_name,
           f"CHECKPOINTS_DB points at {url.split('@')[-1]}: inside Compose, reach Postgres by its "
           f"service name, {pg_name}.", see=PACKAGE)
    password = url.split("://", 1)[-1].split("@")[0].partition(":")[2]
    expect(a_variable(password),
           "The password in CHECKPOINTS_DB is written into compose.yaml. Take it from the "
           "environment: ${POSTGRES_PASSWORD}.", see=PACKAGE)
    pg_password = environment_of(pg).get("POSTGRES_PASSWORD", "")
    expect(a_variable(pg_password),
           f"The Postgres service's POSTGRES_PASSWORD is {'written into the file' if pg_password else 'not set'}: "
           "set it to ${POSTGRES_PASSWORD}, from the environment, never a literal.", see=PACKAGE)
    keys = env.get("DESK_KEYS")
    expect(keys is not None or api.get("env_file"),
           "The api service has no DESK_KEYS: without staff keys, every request gets a 401. "
           "Pass it from the environment: DESK_KEYS: ${DESK_KEYS}.", see=PACKAGE)
    expect(keys is None or a_variable(keys),
           "compose.yaml writes the staff keys into DESK_KEYS: take them from the environment, "
           "${DESK_KEYS}.", see=PACKAGE)
    volumes = [target(v) for v in pg.get("volumes") or []]
    expect(any(v.rstrip("/").startswith("/var/lib/postgresql") for v in volumes),
           "The Postgres service keeps its data inside the container: give it a named volume at "
           "/var/lib/postgresql, so `docker compose down` and a rebuild keep the threads.",
           see=PACKAGE)
    desk_db = env.get("DESK_DB", "")
    api_targets = [target(v) for v in api.get("volumes") or []]
    expect(desk_db and any(desk_db.startswith(t.rstrip("/") + "/") for t in api_targets),
           f"The api service's desk database ({desk_db or 'DESK_DB not set'}) isn't on a volume: "
           "set DESK_DB to a path in a named volume (DESK_DB: /var/lib/desk/desk.db, with "
           "desk-data:/var/lib/desk), or every rebuild starts a new desk.", see=PACKAGE)
    expect_no_keys_committed(see=PACKAGE)
