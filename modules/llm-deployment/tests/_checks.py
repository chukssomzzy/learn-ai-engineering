"""Shared helpers for this module's task checks (not a test file itself).

* Task 1, 3 and 4 checks READ files: pyproject.toml, uv.lock, Dockerfile, .dockerignore,
  render.yaml and the workflow. Nothing is built: building is the learner's job (and the
  workflow's), as in the Docker modules.
* Task 2 starts ONE database per check run, the `db` service of the learner's compose.yaml
  (copied alone into a temporary folder, so the api image is never built), under a unique project
  name, on a free port, with a password the checks make up. It's always removed (`down -v`) when
  the run ends. Each check works in a database of its own inside that Postgres.
* The model is the course's fake (this module's fake_llm.json), with real bge vectors.
* Task 5 and 6 run the learner's smoke test against a tiny stand-in server the checks control,
  with time.sleep made instant; the real deployment is graded from deploy_run.json.
"""

from __future__ import annotations

import atexit
import contextlib
import inspect
import io
import json
import os
import re
import secrets
import shutil
import sys
import tempfile
import threading
import time
import tomllib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import yaml

from course.testing import (FriendlyFailure, compose_project, expect, fail, fake_llm, git, git_ok,
                            work_dir, work_root)

# pytest prints each traceback frame's arguments, and os.environ's own frame (a KeyError on
# os.environ["MISSING"], in a check or in learner code) would show `self = environ({...})`: every
# variable, a Codespace's GITHUB_TOKEN and the learner's keys included. Never show the values.
os._Environ.__repr__ = lambda self: f"environ(<{len(self)} variables, values hidden>)"

SLUG = "llm-deployment"
WORK = f"work/{SLUG}"
KEY = "course-test-key"
MODEL = "course-model"
EMBED_MODEL = "course-embed"
PG_IMAGE = "pgvector/pgvector:pg17"
PYTHON_IMAGE = "python:3.12.16-slim"
UV_IMAGE = "ghcr.io/astral-sh/uv:0.14.0"
NEEDED = {"fastapi", "uvicorn", "httpx", "psycopg", "python-dotenv"}
HEAVY = {"torch", "sentence-transformers", "transformers", "numpy", "course", "pandas", "scipy"}
WORKFLOW_FILE = ".github/workflows/deploy.yml"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
SECRETS = ("LLM_API_KEY", "DATABASE_URL", "ASSISTANT_API_KEYS")
REAL_DIMENSIONS = 768

# Lesson anchors
FAKE = "lesson.md#start-the-fake-model"
ENV = "lesson.md#your-env-file"
IMAGE = "lesson.md#a-production-image"
STAGES = "lesson.md#two-stages"
SLIM = "lesson.md#small-and-slim"
ROOT_USER = "lesson.md#not-as-root"
PORT = "lesson.md#the-port-render-gives-you"
STOPPING = "lesson.md#stopping-cleanly"
HEALTHCHECK = "lesson.md#a-health-check-in-the-image"
IGNORE = "lesson.md#what-stays-out-dockerignore"
PROJECT_FILE = "lesson.md#the-services-own-project"
CONFIG = "lesson.md#configuration-from-the-environment"
SECRET = "lesson.md#secrets"
COMPOSE = "lesson.md#the-full-stack-in-compose"
LOCALHOST = "lesson.md#inside-a-container-localhost-is-the-container"
WHICH_MODEL = "lesson.md#which-model-the-container-talks-to"
PGVECTOR = "lesson.md#pgvector-sized-by-configuration"
DIMENSIONS = "lesson.md#why-768-numbers"
CAST = "lesson.md#a-list-is-not-a-vector"
IDEMPOTENT = "lesson.md#loading-once-idempotent"
NEON = "lesson.md#managed-postgres-neon"
RENDER = "lesson.md#renders-free-tier"
BLUEPRINT = "lesson.md#blueprints-infrastructure-as-code"
COMMIT = "lesson.md#which-commit-is-running"
CICD = "lesson.md#cicd"
GH_SECRETS = "lesson.md#secrets-on-github"
HOOK = "lesson.md#the-deploy-hook"
PINNING = "lesson.md#pinning-actions"
WORKFLOW = "lesson.md#the-workflow"
SMOKE = "lesson.md#smoke-tests-and-evals"
COLD = "lesson.md#waiting-out-a-cold-start"
FUNCTIONS = "lesson.md#functions"
TRY = "lesson.md#try-your-functions"
READING = "lesson.md#reading-an-error"
PROJECT = "lesson.md#your-project"

TASK1 = "lesson.md#task-1-a-production-image"
TASK2 = "lesson.md#task-2-the-full-stack-in-compose"
TASK3 = "lesson.md#task-3-deploy-to-render"
TASK4 = "lesson.md#task-4-a-deploy-workflow"
TASK5 = "lesson.md#task-5-the-real-deployment-and-its-smoke-test"
TASK6 = "lesson.md#task-6-run-your-evals-after-a-deploy"

OWNER = {"create_table": ("Task 2", TASK2), "add_chunks": ("Task 2", TASK2),
         "search": ("Task 2", TASK2), "index": ("Task 2", TASK2),
         "wait_until_up": ("Task 5", TASK5), "check_refused": ("Task 5", TASK5),
         "check_answer": ("Task 5", TASK5), "run_evals": ("Task 6", TASK6)}
GIVEN = {"store.py": ("database_url", "connect", "stored_dimensions"),
         "index.py": ("main", "REAL_DIMENSIONS"),
         "app.py": ("app", "version", "answer_from_store", "require_key"),
         "smoke.py": ("Service", "SmokeError", "main", "EVALS", "WAIT", "FIRST_PAUSE",
                      "LONGEST_PAUSE")}


# ---------------------------------------------------------------------------------------------
# Reading files


def path(name: str) -> Path:
    return work_dir() / name


def read(name: str, task: str) -> str:
    p = path(name)
    if not p.is_file():
        fail(f"There's no {WORK}/{name} yet. {task}", see=PROJECT)
    return p.read_text(encoding="utf-8", errors="replace")


def committed(rel: str, see: str, what: str) -> str:
    """A file as committed (what GitHub and Render see), with a kind message if it isn't."""
    if not git_ok("cat-file", "-e", f"HEAD:{rel}"):
        if (work_root() / rel).is_file():
            fail(f"{rel} isn't committed yet, and {what} only sees what you commit and push: "
                 f"git add {rel}, then git commit.", see=see)
        fail(f"There's no {rel} yet. Write it as the lesson shows, then commit it.", see=see)
    return git("show", f"HEAD:{rel}")


def load_yaml(text: str, name: str, see: str):
    if "\t" in text:
        line = next(n for n, row in enumerate(text.splitlines(), 1) if "\t" in row)
        fail(f"{name} has a tab on line {line}. YAML only allows spaces for indenting: replace "
             "the tab with spaces (2 per level).", see=see)
    try:
        return yaml.safe_load(text)
    except yaml.YAMLError as err:
        mark = getattr(err, "problem_mark", None)
        where = f" (around line {mark.line + 1})" if mark is not None else ""
        fail(f"{name} isn't valid YAML{where}: {getattr(err, 'problem', None) or err}. Usually "
             "that's indentation: 2 spaces per level, a space after every colon, and `- ` "
             "before each item of a list.", see=see)


# ---------------------------------------------------------------------------------------------
# Task 1: pyproject.toml and uv.lock


def requirement_name(text: str) -> tuple[str, set[str]]:
    """("psycopg", {"binary"}) for "psycopg[binary]>=3.3"."""
    m = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:\[([^\]]*)\])?", text)
    if not m:
        return "", set()
    name = re.sub(r"[-_.]+", "-", m.group(1)).lower()
    return name, {e.strip().lower() for e in (m.group(2) or "").split(",") if e.strip()}


def pyproject() -> dict:
    text = read("pyproject.toml", "Task 1: write the service's own pyproject.toml, as the lesson "
                "shows, in that folder.")
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as err:
        fail(f"{WORK}/pyproject.toml isn't valid TOML: {err}. Check the quotes around each "
             "dependency, and the commas between them.", see=PROJECT_FILE)
    project = data.get("project")
    if not isinstance(project, dict):
        fail(f"{WORK}/pyproject.toml has no [project] table. Start it with [project], then name, "
             "version, requires-python and dependencies.", see=PROJECT_FILE)
    return data


def dependencies(data: dict) -> dict[str, set[str]]:
    deps = data["project"].get("dependencies")
    if not isinstance(deps, list) or not deps:
        fail(f"{WORK}/pyproject.toml lists no dependencies. Under [project], add dependencies = "
             "[...] with the five packages the service needs.", see=PROJECT_FILE)
    return dict(requirement_name(str(d)) for d in deps)


def check_pyproject() -> dict[str, set[str]]:
    data = pyproject()
    deps = dependencies(data)
    heavy = sorted(set(deps) & HEAVY)
    if heavy:
        fail(f"pyproject.toml lists {', '.join(heavy)}. The service doesn't need it: embeddings "
             "come from the provider over HTTP, so leave it out and keep the image small.",
             see=SLIM)
    if "psycopg-binary" in deps:
        deps["psycopg"] = deps.get("psycopg", set()) | {"binary"}
    missing = sorted(NEEDED - set(deps))
    if missing:
        fail(f"pyproject.toml's dependencies are missing {', '.join(missing)}. The service "
             "imports all five: fastapi, uvicorn, httpx, psycopg[binary] and python-dotenv.",
             see=PROJECT_FILE)
    if "binary" not in deps["psycopg"]:
        fail("pyproject.toml lists plain psycopg. Write \"psycopg[binary]\": plain psycopg needs "
             "the libpq library installed in the image, and python:3.12-slim doesn't have it, so "
             "`import psycopg` would fail there.", see=PROJECT_FILE)
    needs = str(data["project"].get("requires-python", ""))
    expect("3.12" in needs,
           f"pyproject.toml's requires-python is {needs!r}. Write requires-python = \">=3.12\": "
           "the image runs Python 3.12.", see=PROJECT_FILE)
    return deps


def check_lock(deps: dict[str, set[str]]) -> None:
    text = read("uv.lock", "Task 1: in that folder, run `uv lock` to make it.")
    try:
        lock = tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        fail(f"{WORK}/uv.lock isn't a lock file uv wrote. Delete it and run `uv lock` in "
             f"{WORK}/.", see=PROJECT_FILE)
    names = {str(p.get("name", "")).lower() for p in lock.get("package", []) if isinstance(p, dict)}
    missing = sorted(d for d in deps if d not in names)
    if missing:
        fail(f"uv.lock doesn't have {', '.join(missing)}, which pyproject.toml lists: it's from "
             f"before your last change. Run `uv lock` again in {WORK}/ (cd there first).",
             see=PROJECT_FILE)
    if names & {"torch", "sentence-transformers"}:
        fail("uv.lock has torch in it. Did you run `uv lock` in the course folder instead of in "
             f"{WORK}/? cd {WORK} first, then run `uv lock`.", see=PROJECT_FILE)


# ---------------------------------------------------------------------------------------------
# Task 1: the Dockerfile


def dockerfile_lines(text: str) -> list[tuple[str, str]]:
    """(INSTRUCTION, arguments) for each instruction, continuation lines joined."""
    joined = re.sub(r"\\[ \t]*\n", " ", text)
    out = []
    for line in joined.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        word, _, rest = line.partition(" ")
        out.append((word.upper(), rest.strip()))
    return out


def stages(lines):
    """The instructions split at each FROM: [[(INSTR, args), ...], ...], FROM first in each."""
    out = []
    for instr, args in lines:
        if instr == "FROM":
            out.append([])
        if out:
            out[-1].append((instr, args))
    return out


def image_of(from_args: str) -> tuple[str, str | None]:
    """("python:3.12.16-slim", "build") for "--platform=x python:3.12.16-slim AS build"."""
    words = [w for w in from_args.split() if not w.startswith("--")]
    image = words[0] if words else ""
    alias = words[2] if len(words) >= 3 and words[1].lower() == "as" else None
    return image, alias


def same_image(image: str, wanted: str) -> bool:
    image = image.split("@")[0]
    for prefix in ("docker.io/library/", "docker.io/", "library/"):
        if image.startswith(prefix) and not wanted.startswith(prefix):
            image = image[len(prefix):]
    return image == wanted


def command_words(args: str) -> list[str]:
    """A CMD/RUN's command as words: JSON form parsed, shell form split on spaces."""
    if args.startswith("["):
        try:
            return [str(w) for w in json.loads(args)]
        except ValueError:
            return args.strip("[]").replace('"', " ").replace(",", " ").split()
    return args.split()


def check_dockerfile() -> None:
    text = read("Dockerfile", "Task 1: write it as the lesson shows.")
    lines = dockerfile_lines(text)
    found = stages(lines)
    if not found:
        fail("The Dockerfile has no FROM line. It starts with FROM, the image it builds on.",
             see=STAGES)
    if len(found) < 2:
        fail("The Dockerfile has one stage. Use two: a build stage that installs the packages "
             "with uv, then a second FROM that copies only the installed packages and your code, "
             "so uv itself and its cache stay out of the image that runs.", see=STAGES)
    final = found[-1]
    image, _ = image_of(final[0][1])
    if not same_image(image, PYTHON_IMAGE):
        name, _, tag = image.split("@")[0].partition(":")
        if name.endswith("python") and tag in ("", "latest"):
            fail(f"The last stage runs FROM {image}. Pin the exact version: FROM {PYTHON_IMAGE} "
                 "(without one, every build can get a different Python).", see=SLIM)
        if name.endswith("python") and "slim" not in tag:
            fail(f"The last stage runs FROM {image}, the full image of about 400 MB. Use "
                 f"FROM {PYTHON_IMAGE}: the same Python, a few hundred MB lighter.", see=SLIM)
        if "astral-sh/uv" in name:
            fail("The last stage runs FROM uv's image, which has no Python. Run FROM "
                 f"{PYTHON_IMAGE}, and COPY --from the build stage.", see=STAGES)
        fail(f"The last stage runs FROM {image}. This module's image runs FROM {PYTHON_IMAGE}.",
             see=SLIM)
    everything = " ".join(f"{i} {a}" for i, a in lines)
    if "astral-sh/uv" not in everything:
        fail("The Dockerfile never gets uv. In the build stage, add: COPY --from="
             f"{UV_IMAGE} /uv /bin/uv", see=STAGES)
    for m in re.finditer(r"ghcr\.io/astral-sh/uv(?::([\w.\-]+))?", everything):
        if m.group(1) in (None, "latest"):
            fail(f"The Dockerfile takes uv from {m.group(0)}. Pin the version: {UV_IMAGE}.",
                 see=STAGES)
    if re.search(r"\bpip install\b[^\n]*\buv\b", everything):
        pass  # pip-installed uv works too
    syncs = [a for i, a in lines if i == "RUN" and "uv sync" in a]
    if not syncs:
        if any(i == "RUN" and "uv pip install" in a for i, a in lines):
            fail("The Dockerfile installs with `uv pip install`, which ignores uv.lock. Use "
                 "`uv sync --locked --no-dev`: exactly the versions in the lock file.", see=STAGES)
        fail("The Dockerfile never runs `uv sync`. In the build stage: COPY pyproject.toml "
             "uv.lock ./ then RUN uv sync --locked --no-dev --no-install-project.", see=STAGES)
    if not any("--locked" in s or "--frozen" in s for s in syncs):
        fail("`uv sync` in the Dockerfile has no --locked. Without it uv may resolve new "
             "versions during the build, so the image isn't what you tested. Write uv sync "
             "--locked --no-dev --no-install-project.", see=STAGES)
    copies = [a for i, a in final if i == "COPY"]
    def copy_from(args):  # ("build", ["/app/.venv", "/app/.venv"]) for COPY --chown=x --from=build ...
        words = args.split()
        flags = [w for w in words if w.startswith("--")]
        source = next((f.split("=", 1)[1] for f in flags if f.startswith("--from=")), None)
        return source, [w for w in words if not w.startswith("--")]
    from_build = [paths for source, paths in map(copy_from, copies)
                  if source and "astral-sh" not in source]
    if not any(any(".venv" in p or p.rstrip("/") == "/app" for p in paths[:-1])
               for paths in from_build):
        fail("The last stage doesn't copy the installed packages from the build stage. Add: "
             "COPY --from=build /app/.venv /app/.venv", see=STAGES)
    if any(i == "RUN" and "uv sync" in a for i, a in final):
        fail("The last stage runs `uv sync` again, so uv and its downloads end up in the image "
             "that runs. Install in the build stage only, then COPY --from=build /app/.venv.",
             see=STAGES)
    code = " ".join(a for a in copies if copy_from(a)[0] is None)
    if not code:
        fail("The last stage never copies your code. Add: COPY app.py assistant.py store.py ./",
             see=STAGES)
    if not (re.search(r"(^|\s)\.(\s|$)", code) or "*.py" in code):
        missing = [f for f in ("app.py", "assistant.py", "store.py") if f not in code]
        if missing:
            fail(f"The last stage doesn't copy {', '.join(missing)}: the service imports it. "
                 "Write COPY app.py assistant.py store.py ./", see=STAGES)
    users = [a.strip() for i, a in final if i == "USER"]
    if not users:
        fail("The last stage never switches away from root, so the server runs as root. Make a "
             "user (RUN useradd --create-home --uid 10001 app) and switch to it (USER app) "
             "before CMD.", see=ROOT_USER)
    if users[-1].split(":")[0] in ("root", "0"):
        fail(f"The last stage's USER is {users[-1]}, which is root. Switch to the user you made: "
             "USER app.", see=ROOT_USER)
    secret_env = [a for i, a in lines if i in ("ENV", "ARG")
                  and re.search(r"\b(LLM_API_KEY|DATABASE_URL|ASSISTANT_API_KEYS?|POSTGRES_PASSWORD)\b", a)]
    if secret_env:
        fail(f"The Dockerfile sets a secret ({secret_env[0]}). Anything in a Dockerfile is in the "
             "image, for anyone who pulls it. Secrets come from the environment when the "
             "container starts: delete that line.", see=SECRET)
    if any(i in ("COPY", "ADD") and re.search(r"(^|\s)\.env(\s|$)", a) for i, a in lines):
        fail("The Dockerfile copies .env into the image, and .env holds your keys. Delete that "
             "COPY: the settings come from the environment.", see=SECRET)
    check_healthcheck(final)
    check_cmd(final)


def check_healthcheck(final) -> None:
    checks = [a for i, a in final if i == "HEALTHCHECK"]
    if not checks or checks[-1].upper().startswith("NONE"):
        fail("The last stage has no HEALTHCHECK, so Docker can't tell a running server from a "
             "stuck one. Add the lesson's HEALTHCHECK, which asks /health.", see=HEALTHCHECK)
    command = checks[-1]
    if re.search(r"\b(curl|wget)\b", command):
        fail("The HEALTHCHECK uses curl or wget, and python:3.12-slim has neither, so it would "
             "always fail. Use Python, which is there: the lesson's line with urllib.request.",
             see=HEALTHCHECK)
    if "/health" not in command:
        fail("The HEALTHCHECK doesn't ask /health. Make it open http://127.0.0.1:<port>/health.",
             see=HEALTHCHECK)


def check_cmd(final) -> None:
    starts = [(i, a) for i, a in final if i in ("CMD", "ENTRYPOINT")]
    if not starts:
        fail("The last stage has no CMD, so the container wouldn't start the server. Add the "
             "lesson's CMD with uvicorn.", see=PORT)
    instr, args = starts[-1]
    words = command_words(args)
    line = " ".join(words)
    if "uvicorn" not in line:
        fail(f"The {instr} doesn't start uvicorn: {args}. Write: CMD [\"sh\", \"-c\", \"exec "
             "uvicorn app:app --host 0.0.0.0 --port ${PORT:-10000}\"]", see=PORT)
    if "app:app" not in line:
        fail(f"The {instr} starts uvicorn without app:app (the file app.py, the object app).",
             see=PORT)
    host = re.search(r"--host[= ]+(\S+)", line)
    if not host or host.group(1) != "0.0.0.0":
        fail("uvicorn listens on 127.0.0.1 unless told otherwise, and inside a container that "
             "means only the container itself can reach it: Render's traffic never gets in. Add "
             "--host 0.0.0.0.", see=PORT)
    port = re.search(r"--port[= ]+(\S+)", line)
    port = port.group(1) if port else ""
    if "PORT" not in port:
        fail(f"uvicorn listens on port {port or '8000 (its default)'}, but Render tells the "
             "server which port to use in the PORT variable (10000 unless you change it). Write "
             "--port ${PORT:-10000}.", see=PORT)
    shell = args.startswith("[") and words[:2] in (["sh", "-c"], ["/bin/sh", "-c"], ["bash", "-c"])
    if args.startswith("[") and not shell:
        fail(f"The {instr} is in JSON form, which runs no shell, so ${{PORT}} reaches uvicorn as "
             "those very characters, not a number. Run it through a shell: "
             "CMD [\"sh\", \"-c\", \"exec uvicorn app:app --host 0.0.0.0 --port ${PORT:-10000}\"]",
             see=PORT)
    if not re.search(r"\$\{PORT:-\d+\}", port) and not any(
            i == "ENV" and re.search(r"\bPORT[= ]", a) for i, a in final):
        fail("--port uses $PORT with no default, so `docker run` without PORT set gives uvicorn "
             "an empty port. Write ${PORT:-10000}: Render's PORT when it's set, else 10000.",
             see=PORT)
    if not re.search(r"(^|[\s\"'])exec\s+(\S*/)?uvicorn\b", line):
        fail("Start uvicorn with exec in front (\"exec uvicorn ...\"). Without it the shell "
             "stays in charge and never passes on the signal to stop, so every deploy waits for "
             "the container to be killed.", see=STOPPING)


def check_dockerignore() -> None:
    text = read(".dockerignore", "Task 1: write it as the lesson shows, in the same folder as "
                "the Dockerfile.")
    patterns = [line.strip().lstrip("/") for line in text.splitlines()
                if line.strip() and not line.strip().startswith("#")]
    def covers(name: str) -> bool:
        return any(p.rstrip("/") in (name, f"**/{name}", f"{name}*") or
                   (p.endswith("*") and name.startswith(p.rstrip("*").lstrip("*/")))
                   for p in patterns if not p.startswith("!"))
    if not covers(".env"):
        fail(".dockerignore doesn't keep .env out. Docker sends the whole folder to the build, "
             "and one COPY . . would put your keys in the image. Add a line: .env", see=IGNORE)
    if any(p in ("!.env", "!**/.env") for p in patterns):
        fail(".dockerignore has !.env, which lets .env back in. Delete that line.", see=IGNORE)
    if not covers(".git"):
        fail(".dockerignore doesn't keep .git out. Add a line: .git", see=IGNORE)
    if not covers(".venv"):
        fail(".dockerignore doesn't keep .venv out: your computer's virtual environment would "
             "overwrite the one the image builds, and it's for another system. Add: .venv",
             see=IGNORE)


# ---------------------------------------------------------------------------------------------
# Loading the learner's Python files (with the given ones beside them)


def load(filename: str):
    """work/<slug>/<filename>, imported fresh under its plain name, so app.py's `import store`
    gets the learner's store.py. The folder goes first on sys.path while it loads."""
    from course.testing import load_solution

    folder = str(work_dir())
    for name in ("assistant", "store", "index", "app", "smoke"):
        sys.modules.pop(name, None)
    sys.path.insert(0, folder)
    try:
        try:
            module = load_solution(filename)
        except FriendlyFailure as failure:
            m = re.search(r"No module named '(\w+)'", failure.friendly)
            if m and m.group(1) in ("assistant", "store"):
                fail(f"Your {filename} crashed while loading: there's no {m.group(1)}.py beside "
                     f"it. Get it back: cp modules/{SLUG}/starter/{m.group(1)}.py {WORK}/",
                     see=PROJECT)
            raise
        sys.modules[Path(filename).stem] = module
        if filename == "app.py":  # app.py imported store and assistant: keep the same ones
            pass
    finally:
        with contextlib.suppress(ValueError):
            sys.path.remove(folder)
    for name in GIVEN.get(filename, ()):
        if not hasattr(module, name):
            fail(f"Your {filename} has no {name}. It came with the starter file: keep it as it "
                 f"was. (The starter's copy is in modules/{SLUG}/starter/{filename}.)",
                 see=PROJECT)
    return module


def get_function(module, name, filename):
    func = getattr(module, name, None)
    if func is None:
        source = source_of(module)
        if re.search(rf"^[ \t]+def {name}\(", source, re.MULTILINE):
            fail(f"Your {filename} has `def {name}(` but it's indented, so Python treats it as "
                 f"part of the code above it. Move `def {name}(` to the left edge.", see=FUNCTIONS)
        fail(f"I can't find a function called {name} in your {filename}. Keep the "
             f"`def {name}(...)` line from the starter, spelled exactly like that.", see=FUNCTIONS)
    return func


def source_of(module) -> str:
    try:
        return Path(module.__file__).read_text()
    except (OSError, TypeError, AttributeError):
        return ""


def function_source(func) -> str:
    try:
        return inspect.getsource(func)
    except (OSError, TypeError):
        return ""


def function_code(func) -> str:
    """The function's code without its docstring and comments: what it runs. (The starter's
    docstring for search() mentions <=>, which proves nothing.)"""
    import ast
    import textwrap

    try:
        tree = ast.parse(textwrap.dedent(function_source(func)))
    except SyntaxError:
        return function_source(func)
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if (isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and body
                and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant)
                and isinstance(body[0].value.value, str)):
            node.body = body[1:] or [ast.Pass()]
    return ast.unparse(tree)


def raised_in(exc) -> str | None:
    tb, name = exc.__traceback__, None
    while tb is not None:
        name = tb.tb_frame.f_code.co_name
        tb = tb.tb_next
    return name


def call_learner(what, func, *args, **kwargs):
    """func(*args, **kwargs) -> (value, error, printed). An unwritten function is explained."""
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            value = func(*args, **kwargs)
    except NotImplementedError as exc:
        where = raised_in(exc) or ""
        task, see = OWNER.get(where, ("", PROJECT))
        start = (f"{where}() isn't written yet" if what.startswith(f"{where}(")
                 else f"{what} uses {where}(), which isn't written yet")
        fail(f"{start}. Replace its `raise NotImplementedError` line with your "
             f"code{' (' + task + ')' if task else ''}.", see=see)
    except FriendlyFailure:
        raise
    except Exception as exc:  # noqa: BLE001 - the learner's error, judged by the caller
        return None, exc, out.getvalue().strip()
    return value, None, out.getvalue().strip()


def first_line(exc) -> str:
    return f"{type(exc).__name__}: {str(exc).strip().splitlines()[0] if str(exc).strip() else ''}"


# ---------------------------------------------------------------------------------------------
# The environment the checks run the learner's code in


@contextlib.contextmanager
def settings_env(llm=None, dimensions=384, database_url=None, corpus=None, **extra):
    """LLM_*, DATABASE_URL and the rest set for one check (they win over any .env), then put
    back. A cache folder of its own, so nothing is shared with the learner's own runs."""
    values = {
        "LLM_BASE_URL": llm.base_url if llm else "http://127.0.0.1:9/v1",
        "LLM_API_KEY": KEY, "LLM_MODEL": MODEL, "LLM_EMBED_MODEL": EMBED_MODEL,
        "LLM_EMBED_DIMENSIONS": str(dimensions), "ASSISTANT_MIN_SCORE": "0.70",
        "DATABASE_URL": database_url or "postgresql://postgres@127.0.0.1:1/not-started-yet",
        "ASSISTANT_API_KEYS": "check-key-1,check-key-2",
    }
    values.update(extra)
    saved = {name: os.environ.get(name) for name in [*values, "ASSISTANT_CORPUS", "ASSISTANT_CACHE",
                                                     "APP_VERSION", "RENDER_GIT_COMMIT"]}
    with tempfile.TemporaryDirectory() as cache:
        os.environ.update(values)
        os.environ["ASSISTANT_CACHE"] = cache
        for name in ("APP_VERSION", "RENDER_GIT_COMMIT"):
            if name not in values:
                os.environ.pop(name, None)
        if corpus:
            os.environ["ASSISTANT_CORPUS"] = str(corpus)
        else:
            os.environ.pop("ASSISTANT_CORPUS", None)
        try:
            yield values
        finally:
            for name, value in saved.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value


def fake():
    return fake_llm(api_key=KEY)


# ---------------------------------------------------------------------------------------------
# Task 2: compose.yaml, read without starting anything


def load_compose() -> dict:
    p = path("compose.yaml")
    others = [n for n in ("compose.yml", "docker-compose.yml", "docker-compose.yaml") if path(n).is_file()]
    if others and not p.is_file():
        fail(f"I found {others[0]} in {WORK}/. This module's file is called compose.yaml: "
             f"rename it.", see=COMPOSE)
    if not p.is_file():
        fail(f"There's no {WORK}/compose.yaml yet. Task 2: write it as the lesson shows.",
             see=TASK2)
    data = load_yaml(p.read_text(), "compose.yaml", COMPOSE)
    if not isinstance(data, dict) or not isinstance(data.get("services"), dict):
        fail("compose.yaml should start with services: at the left edge, with api and db "
             "indented under it.", see=COMPOSE)
    for name in ("api", "db"):
        if not isinstance(data["services"].get(name), dict):
            have = ", ".join(map(str, data["services"])) or "none"
            fail(f"compose.yaml has no service called {name} (it has: {have}). Name the two "
                 "services exactly api and db.", see=COMPOSE)
    return data


def env_of(service: dict) -> dict:
    env = service.get("environment") or {}
    if isinstance(env, list):
        out = {}
        for item in env:
            key, sep, value = str(item).partition("=")
            out[key.strip()] = value if sep else None
        return out
    if isinstance(env, dict):
        return {str(k): None if v is None else str(v) for k, v in env.items()}
    return {}


def is_variable(value: str | None, name: str | None = None) -> bool:
    m = re.fullmatch(r"\$\{(\w+)(?::?-[^}]*)?\}|\$(\w+)", (value or "").strip())
    return bool(m) and (name is None or (m.group(1) or m.group(2)) == name)


def check_db_service(db: dict) -> None:
    image = str(db.get("image") or "")
    if image.split("@")[0] not in (PG_IMAGE, f"docker.io/{PG_IMAGE}"):
        if image.startswith(("postgres:", "postgres", "library/postgres")) and "pgvector" not in image:
            fail(f"db runs {image}, plain Postgres, which has no vector extension. Use {PG_IMAGE}.",
                 see=PGVECTOR)
        fail(f"db runs {image or 'no image'}. Use the pinned pgvector image: image: {PG_IMAGE}.",
             see=COMPOSE)
    env = env_of(db)
    if "POSTGRES_PASSWORD" not in env:
        fail("db has no POSTGRES_PASSWORD, and Postgres refuses to start without one. Add "
             "environment: with POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}.", see=COMPOSE)
    if not is_variable(env["POSTGRES_PASSWORD"], "POSTGRES_PASSWORD"):
        fail("db's POSTGRES_PASSWORD is written in compose.yaml, which is committed. Write "
             "POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}: Compose fills it in from .env.", see=SECRET)
    if str(env.get("POSTGRES_HOST_AUTH_METHOD", "")).lower() == "trust":
        fail("Delete POSTGRES_HOST_AUTH_METHOD: trust. It turns passwords off.", see=SECRET)
    hc = db.get("healthcheck")
    test = hc.get("test") if isinstance(hc, dict) else None
    command = " ".join(map(str, test)) if isinstance(test, list) else str(test or "")
    if "pg_isready" not in command and "psql" not in command:
        fail("db has no health check that asks Postgres, so `depends_on` can't wait for it. "
             "Under db:, add healthcheck: with test: [\"CMD\", \"pg_isready\", \"-h\", "
             "\"localhost\", \"-U\", \"postgres\"] and interval: 2s.", see=COMPOSE)
    mounts = [str(v.get("target", "")) if isinstance(v, dict) else str(v).split(":")[1]
              if ":" in str(v) else str(v) for v in db.get("volumes") or []]
    if not any(m.rstrip("/") == "/var/lib/postgresql/data" for m in mounts):
        fail("db keeps its data in no named volume, so `docker compose down` throws the table "
             "away. Add volumes: with - pgdata:/var/lib/postgresql/data under db, and "
             "volumes: with pgdata: at the bottom of the file.", see=COMPOSE)


def check_api_service(api: dict, dockerfile_port: str = "10000") -> None:
    build = api.get("build")
    context = build.get("context") if isinstance(build, dict) else build
    if not build or str(context).rstrip("/") not in (".", "./"):
        if api.get("image") and not build:
            fail("api uses a ready-made image:, so Compose never builds your Dockerfile. Write "
                 "build: . instead: build the image from the Dockerfile in this folder.",
                 see=COMPOSE)
        fail("api has no build: . line, so Compose doesn't build your Dockerfile. Under api:, "
             "add build: .", see=COMPOSE)
    depends = api.get("depends_on")
    if not depends:
        fail("api doesn't wait for db. Add depends_on: with db: and, under it, condition: "
             "service_healthy, so the API starts once Postgres answers.", see=COMPOSE)
    if isinstance(depends, list) or not isinstance((depends or {}).get("db"), dict) or \
            depends["db"].get("condition") != "service_healthy":
        fail("api's depends_on only waits for db's container to START, not for Postgres to be "
             "ready. Use the long form: depends_on: / db: / condition: service_healthy.",
             see=COMPOSE)
    env = env_of(api)
    url = env.get("DATABASE_URL")
    if not url:
        fail("api's environment has no DATABASE_URL, so the service can't find the database. "
             "Add DATABASE_URL: postgresql://postgres:${POSTGRES_PASSWORD}@db:5432/postgres.",
             see=COMPOSE)
    host = re.search(r"@([^:/?]+)", url)
    host = host.group(1) if host else ""
    if host in ("localhost", "127.0.0.1"):
        fail(f"api's DATABASE_URL points at {host}. Inside a container, {host} is the container "
             "itself, where no Postgres runs. Use the service's name: @db:5432.", see=LOCALHOST)
    if host != "db":
        fail(f"api's DATABASE_URL points at {host or 'no host'}. In Compose, a service reaches "
             "another by its name: @db:5432.", see=LOCALHOST)
    port = re.search(r"@db:(\d+)", url)
    if port and port.group(1) != "5432":
        fail(f"api's DATABASE_URL uses port {port.group(1)}. Between containers it's Postgres's "
             "own port, 5432: DB_PORT is only the port on your computer.", see=LOCALHOST)
    if "${POSTGRES_PASSWORD}" not in url:
        fail("api's DATABASE_URL has the password written in compose.yaml, which is committed. "
             "Write it with ${POSTGRES_PASSWORD} in its place.", see=SECRET)
    for name in ("ASSISTANT_API_KEYS", "LLM_API_KEY"):
        value = env.get(name)
        if value and not is_variable(value):
            fail(f"api's {name} is written in compose.yaml, which is committed. Write "
                 f"{name}: ${{{name}}}, or leave it to env_file.", see=SECRET)
    published = [str(p.get("target", "")) if isinstance(p, dict) else str(p).split(":")[-1]
                 for p in api.get("ports") or []]
    if not published:
        fail("api publishes no port, so you can't reach it from your computer. Add ports: with "
             "- \"127.0.0.1:8000:10000\".", see=COMPOSE)
    port_in = env.get("PORT") or dockerfile_port
    if not any(p.split("/")[0] == str(port_in) for p in published):
        fail(f"api publishes {', '.join(published)} inside the container, but the server "
             f"listens on {port_in} there (${{PORT:-10000}}). Use - \"127.0.0.1:8000:{port_in}\".",
             see=PORT)
    if not env.get("LLM_EMBED_DIMENSIONS"):
        fail("api's environment has no LLM_EMBED_DIMENSIONS. The service must embed questions at "
             "the size the table was made with: add LLM_EMBED_DIMENSIONS: \"768\".",
             see=WHICH_MODEL)
    if str(env["LLM_EMBED_DIMENSIONS"]).strip() != str(REAL_DIMENSIONS):
        fail(f"api's LLM_EMBED_DIMENSIONS is {env['LLM_EMBED_DIMENSIONS']}. The container talks "
             f"to your real provider, so it reads a table index.py --real made, at "
             f"{REAL_DIMENSIONS} numbers: write LLM_EMBED_DIMENSIONS: \"{REAL_DIMENSIONS}\".",
             see=WHICH_MODEL)
    files = api.get("env_file") or []
    files = [files] if isinstance(files, (str, dict)) else files
    paths = [str(f.get("path", "")) if isinstance(f, dict) else str(f) for f in files]
    if not any(p.rstrip("/").endswith("../../.env") for p in paths) and not (
            env.get("LLM_BASE_URL") and env.get("LLM_API_KEY")):
        fail("api never gets your real provider's settings, so it can't reach a model: the fake "
             "on your computer only answers on 127.0.0.1, which inside the container is the "
             "container. Add env_file: with - path: ../../.env and required: false (the .env "
             "at the top of the course folder).", see=WHICH_MODEL)


def check_compose() -> dict:
    data = load_compose()
    check_db_service(data["services"]["db"])
    check_api_service(data["services"]["api"])
    return data


def compose_problem() -> str | None:
    try:
        check_compose()
    except FriendlyFailure as failure:
        return failure.friendly
    return None


# ---------------------------------------------------------------------------------------------
# Task 2: the database, started once per check run (only db), removed at the end


class _Database:
    def __init__(self):
        self.stack = contextlib.ExitStack()
        self.project = None
        self.failure: FriendlyFailure | None = None
        self.password = secrets.token_hex(16)
        self.port = 0
        self.folder = None

    def url(self, name: str = "postgres") -> str:
        return f"postgresql://postgres:{self.password}@127.0.0.1:{self.port}/{name}"


_DB = _Database()


def close() -> None:
    """Remove the database (down -v) and its folder. Safe to call again; a later check starts a
    new one."""
    _DB.stack.close()
    _DB.stack = contextlib.ExitStack()
    _DB.project = None
    _DB.failure = None
    if _DB.folder:
        shutil.rmtree(_DB.folder, ignore_errors=True)
        _DB.folder = None


atexit.register(close)


def db_only_project(data: dict) -> Path:
    """A folder with a compose.yaml holding only the learner's db service (and its volumes), so
    the checks start Postgres without building the api image."""
    db = dict(data["services"]["db"])
    db.pop("env_file", None)
    db.pop("container_name", None)
    out = {"services": {"db": db}}
    volumes = data.get("volumes")
    if isinstance(volumes, dict):
        out["volumes"] = volumes
    folder = Path(tempfile.mkdtemp(prefix="course-llm-deployment-db-"))
    (folder / "compose.yaml").write_text(yaml.safe_dump(out, sort_keys=False))
    _DB.folder = folder
    return folder


def database() -> _Database:
    if _DB.project is not None:
        return _DB
    if _DB.failure is not None:
        raise _DB.failure
    problem = compose_problem()
    if problem:
        fail("Not tried yet: this check starts your db service from compose.yaml once "
             "compose.yaml passes its own check. Fix that first.", see=TASK2)
    try:
        folder = db_only_project(load_compose())
        project = _DB.stack.enter_context(compose_project(
            folder, publish={"db": 5432}, see=TASK2,
            env={"POSTGRES_PASSWORD": _DB.password, "DB_PORT": "5433"}))
        _DB.port = project.port("db", 5432)
        _wait_for_postgres(project)
    except FriendlyFailure as failure:
        _DB.failure = failure
        raise
    _DB.project = project
    return _DB


def _wait_for_postgres(project) -> None:
    import psycopg

    deadline = time.monotonic() + 60
    while True:
        try:
            with psycopg.connect(_DB.url(), connect_timeout=5):
                return
        except psycopg.OperationalError as err:
            if time.monotonic() > deadline:
                fail(f"Your db service started, but Postgres doesn't accept connections: "
                     f"{str(err).strip().splitlines()[0]}\nIts last log lines:\n"
                     f"{project.logs('db')[-1500:]}", see=TASK2)
            time.sleep(1)


def fresh_database(name: str) -> str:
    """An empty database called `name` (made again if it's there). Gives back its URL."""
    import psycopg

    db = database()
    with psycopg.connect(db.url(), autocommit=True) as conn:
        conn.execute(f"DROP DATABASE IF EXISTS {name} WITH (FORCE)")
        conn.execute(f"CREATE DATABASE {name}")
    return db.url(name)


def checks_conn(url: str):
    import psycopg

    return psycopg.connect(url, autocommit=True)


def small_corpus(folder: Path, slugs=("git-undo", "python-errors", "git-conflicts")) -> Path:
    """Three lessons of the corpus, so a check embeds about 100 chunks, not 256."""
    from course.embeddings import load_corpus

    out = folder / "lessons.jsonl"
    out.write_text("".join(json.dumps(lesson) + "\n" for lesson in load_corpus()
                           if lesson["slug"] in slugs))
    return out


def chunk_lesson(lesson, size=800):
    """The course's chunker (the shared assistant's): the checks' own copy."""
    texts, current = [], ""
    for paragraph in lesson["text"].split("\n\n"):
        if current and len(current) + 2 + len(paragraph) > size:
            texts.append(current)
            current = paragraph
        else:
            current = current + "\n\n" + paragraph if current else paragraph
    if current:
        texts.append(current)
    return [{"id": f"{lesson['slug']}#{n}", "lesson": lesson["slug"], "title": lesson["title"],
             "track": lesson["track"], "text": text} for n, text in enumerate(texts)]


def corpus_chunks(corpus: Path) -> list[dict]:
    lessons = [json.loads(line) for line in corpus.read_text().splitlines() if line.strip()]
    return [chunk for lesson in lessons for chunk in chunk_lesson(lesson)]


def column_type(conn) -> str | None:
    row = conn.execute("SELECT format_type(atttypid, atttypmod) FROM pg_attribute "
                       "WHERE attrelid = to_regclass('chunks') AND attname = 'embedding'").fetchone()
    return row[0] if row else None


def bge(texts: list[str], dimensions: int | None = None) -> list[list[float]]:
    """The fake's vectors (bge-small), shortened and renormalised as the fake does."""
    from course.embeddings import embed

    out = []
    for row in embed(list(texts)):
        row = [float(x) for x in row]
        if dimensions and dimensions < len(row):
            row = row[:dimensions]
            norm = sum(x * x for x in row) ** 0.5 or 1.0
            row = [x / norm for x in row]
        out.append(row)
    return out


def vector_text(vector) -> str:
    return "[" + ",".join(f"{x:.7g}" for x in vector) + "]"


# ---------------------------------------------------------------------------------------------
# Task 3: render.yaml


def render_service() -> dict:
    text = committed(f"{WORK}/render.yaml", TASK3, "Render")
    data = load_yaml(text, "render.yaml", BLUEPRINT)
    services = data.get("services") if isinstance(data, dict) else None
    if not isinstance(services, list) or not services or not isinstance(services[0], dict):
        fail("render.yaml should start with services: and, under it, one service that starts "
             "with `- type: web`.", see=BLUEPRINT)
    webs = [s for s in services if isinstance(s, dict) and s.get("type") == "web"]
    if not webs:
        fail("render.yaml has no web service. The service starts with `- type: web`.",
             see=BLUEPRINT)
    return webs[0]


def env_vars(service: dict) -> dict[str, dict]:
    found = service.get("envVars") or []
    if not isinstance(found, list):
        fail("render.yaml's envVars: is a list: each variable starts with `- key: NAME`.",
             see=BLUEPRINT)
    return {str(v.get("key")): v for v in found if isinstance(v, dict) and v.get("key")}


# ---------------------------------------------------------------------------------------------
# Task 4: the workflow


def read_workflow():
    text = committed(WORKFLOW_FILE, WORKFLOW, "GitHub")
    data = load_yaml(text, WORKFLOW_FILE, WORKFLOW)
    if not isinstance(data, dict):
        fail(f"{WORKFLOW_FILE} should be a workflow: name, on and jobs.", see=WORKFLOW)
    return text, data


def run_lines(step: dict) -> list[str]:
    """A step's `run:` lines, comments and blank lines out, backslash line breaks joined."""
    text = str(step.get("run") or "").replace("\\\n", " ")
    lines = (re.sub(r"(^|\s)#.*$", "", line).strip() for line in text.splitlines())
    return [line for line in lines if line]


def step_text(step: dict) -> str:
    return " ".join(run_lines(step)) + " " + " ".join(map(str, (step.get("env") or {}).values()))


def steps_of(job: dict, name: str) -> list[dict]:
    steps = job.get("steps") if isinstance(job, dict) else None
    if not isinstance(steps, list) or not all(isinstance(s, dict) for s in steps):
        fail(f"The {name} job in {WORKFLOW_FILE} has no list of steps. Each step starts with "
             "`- ` under `steps:`.", see=WORKFLOW)
    return steps


def find_step(steps, test) -> int | None:
    return next((i for i, step in enumerate(steps) if test(step)), None)


def job_env(data: dict, job: dict, step: dict | None = None) -> dict:
    env = {}
    for scope in (data.get("env"), job.get("env"), (step or {}).get("env")):
        if isinstance(scope, dict):
            env.update({str(k): str(v) for k, v in scope.items()})
    return env


SECRET_USE = re.compile(r"\$\{\{\s*secrets\.([A-Za-z_][A-Za-z0-9_]*)\s*\}\}")


# ---------------------------------------------------------------------------------------------
# Tasks 5 and 6: a stand-in service and an instant clock


class StandIn:
    """A tiny HTTP server the checks script: /health answers `health` in turn (the last one
    again and again), /ask answers by whether a key came and which question was asked."""

    def __init__(self, health=None, refused=None, answers=None, key="smoke-key"):
        self.health = list(health or [(200, {"status": "ok", "version": "abc1234"})])
        self.refused = refused or (401, {"detail": "Missing or invalid API key."})
        self.answers = answers or {}
        self.key = key
        self.seen = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _send(self, status, body):
                data = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("content-type", "application/json")
                if status == 401:
                    self.send_header("www-authenticate", "Bearer")
                self.send_header("content-length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self):
                outer.seen.append(("GET", self.path, None, self.headers.get("authorization")))
                if self.path.rstrip("/") != "/health":
                    return self._send(404, {"detail": "Not Found"})
                status, body = outer.health.pop(0) if len(outer.health) > 1 else outer.health[0]
                self._send(status, body)

            def do_POST(self):
                length = int(self.headers.get("content-length") or 0)
                try:
                    body = json.loads(self.rfile.read(length) or b"null")
                except ValueError:
                    body = None
                auth = self.headers.get("authorization")
                outer.seen.append(("POST", self.path, body, auth))
                if self.path.rstrip("/") != "/ask":
                    return self._send(404, {"detail": "Not Found"})
                if auth != f"Bearer {outer.key}":
                    return self._send(*outer.refused)
                question = (body or {}).get("question") if isinstance(body, dict) else None
                status, reply = outer.answers.get(question, outer.answers.get(None, (200, {
                    "answer": "I don't know: nothing in the lessons matches that question.",
                    "citations": [], "model": None, "usage": None})))
                self._send(status, reply)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()


class FakeClock:
    """time.sleep made instant: it moves this clock on instead. monotonic(), time() and
    perf_counter() read it. A run that sleeps longer than `limit` is stopped."""

    def __init__(self, limit=3600):
        self.now = 1000.0
        self.sleeps = []
        self.limit = limit

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += max(0.0, float(seconds))
        if self.now - 1000.0 > self.limit:
            raise TimeoutError("still waiting after an hour")

    def monotonic(self):
        return self.now

    perf_counter = monotonic

    def time(self):
        return 1_800_000_000.0 + self.now

    def __getattr__(self, name):  # anything else from the time module
        return getattr(time, name)


@contextlib.contextmanager
def instant_time(module, clock: FakeClock):
    saved = {}
    for name in ("time", "sleep", "monotonic", "perf_counter"):
        if name in vars(module):
            saved[name] = vars(module)[name]
    module.time = clock
    for name in ("sleep", "monotonic", "perf_counter"):
        if name in saved:
            setattr(module, name, getattr(clock, name))
    try:
        yield clock
    finally:
        for name, value in saved.items():
            setattr(module, name, value)


GOOD_ANSWER = {"answer": "Run `git reset --soft HEAD~1` [git-undo#8].",
               "citations": ["git-undo#8", "git-undo#9"], "model": "course-model",
               "usage": {"prompt_tokens": 1180, "completion_tokens": 62, "total_tokens": 1242}}
