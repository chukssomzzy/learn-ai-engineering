"""Helpers that module tests use. Tests never hard-code paths: they ask here.

    from course.testing import expect, work_dir, load_solution, git

`expect()` is the important one: it turns a failed check into a plain-English
message plus a link to the lesson, which is all a beginner sees by default.
"""

from __future__ import annotations

import contextlib
import importlib.util
import os
import re
import subprocess
import sys
import uuid
from pathlib import Path
from types import ModuleType


class FriendlyFailure(AssertionError):
    """A test failure written for a learner, not for a programmer."""

    def __init__(self, message: str, see: str | None = None):
        super().__init__(message)
        self.friendly = message
        self.see = see


def expect(condition: object, message: str, see: str | None = None) -> None:
    """Fail with `message` (shown to the learner) unless `condition` is true.

    `see` is a lesson anchor such as "lesson.md#return", printed as a link.
    """
    if not condition:
        raise FriendlyFailure(message, see)


def fail(message: str, see: str | None = None) -> None:
    raise FriendlyFailure(message, see)


def work_root() -> Path:
    """The learner's repository root."""
    return Path(os.environ["COURSE_WORK_ROOT"])


def work_dir() -> Path:
    """The learner's folder for the module under test: work/<slug>/."""
    return Path(os.environ["COURSE_WORK_DIR"])


def module_dir() -> Path:
    """The course folder for the module under test: modules/<slug>/."""
    return Path(os.environ["COURSE_MODULE_DIR"])


def slug() -> str:
    return work_dir().name


# What Python says when async-only code sits outside an `async def` (the words differ a little
# between versions): "'await' outside async function", "'async with' outside async function",
# "'await' outside function" (at the top of a file), "asynchronous comprehension outside of ...".
_ASYNC_OUTSIDE = re.compile(r"^'(await|async with|async for)' outside|^asynchronous comprehension outside")


def _async_keyword(exc: SyntaxError) -> str | None:
    """The async-only keyword a SyntaxError complains about, or None for any other syntax error."""
    match = _ASYNC_OUTSIDE.match(exc.msg or "")
    if not match:
        return None
    return match.group(1) or "async for"


def load_solution(filename: str = "solution.py") -> ModuleType:
    """Import the learner's file, turning crashes into friendly failures."""
    path = work_dir() / filename
    rel = f"work/{slug()}/{filename}"
    if not path.is_file():
        fail(f"I can't find {rel}. Did you run `uv run course start {slug()}`?")
    name = f"learner_{path.stem}_{uuid.uuid4().hex[:8]}"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except IndentationError as exc:  # must come before SyntaxError: it's a subclass
        fail(
            f"Python couldn't read {rel}: the indentation is wrong on line {exc.lineno} ({exc.msg}). "
            "Lines inside a def, if or for must be indented by exactly 4 spaces more than the line "
            "that opens them. Don't mix tabs and spaces.",
            see="lesson.md#functions",
        )
    except SyntaxError as exc:
        keyword = _async_keyword(exc)
        if keyword:
            fail(
                f"Python couldn't read {rel}: on line {exc.lineno}, `{keyword}` can only be used inside "
                "an `async def` function. Did you write `def` instead of `async def`?",
                see="lesson.md#reading-an-error",
            )
        fail(
            f"Python couldn't read {rel}: there's a syntax error on line {exc.lineno}"
            f" ({exc.msg}). Look for a missing colon, bracket or quote on or just before that line.",
            see="lesson.md#reading-an-error",
        )
    except Exception as exc:  # noqa: BLE001 - any crash on import is the learner's to fix
        fail(
            f"{rel} crashed while loading: {type(exc).__name__}: {exc}\n"
            "Code outside your functions runs as soon as the file loads. If you left a test call "
            "such as print(greet(\"Ada\")) at the bottom of the file, delete it.",
            see="lesson.md#try-your-function",
        )
    return module


def get_function(module: ModuleType, name: str):
    """Fetch a learner function by name, with a friendly message if it's missing."""
    func = getattr(module, name, None)
    if func is None:
        found = [n for n, v in vars(module).items() if callable(v) and not n.startswith("_")]
        source = Path(module.__file__).read_text() if getattr(module, "__file__", None) else ""
        if f"def {name}(" in source:
            fail(
                f"Your file has `def {name}(` but it's indented, so Python treats it as part of the "
                f"function above it. Move `def {name}(` to the very left edge of the line.",
                see="lesson.md#functions",
            )
        fail(
            f"I can't find a function called {name} in your file. Check the spelling of the "
            f"`def {name}(...)` line. Functions I found: {', '.join(found) or 'none'}.",
            see="lesson.md#functions",
        )
    return func


def call(func, *args, **kwargs):
    """Call a learner function; a crash becomes a friendly failure naming the call."""
    shown = ", ".join([repr(a) for a in args] + [f"{k}={v!r}" for k, v in kwargs.items()])
    name = getattr(func, "__name__", "function")
    try:
        return func(*args, **kwargs)
    except NotImplementedError:
        fail(f"{name}() isn't written yet. Replace the `raise NotImplementedError` line with your code.")
    except Exception as exc:  # noqa: BLE001
        fail(
            f"{name}({shown}) crashed with {type(exc).__name__}: {exc}\n"
            f"Try the same call yourself with `python -i work/{slug()}/solution.py` to see the full error.",
            see="lesson.md#reading-an-error",
        )


def git(*args: str, cwd: Path | None = None, check: bool = True) -> str:
    """Run git in the learner's repo (or `cwd`) and return its output."""
    result = subprocess.run(
        ["git", *args],
        cwd=cwd or work_root(),
        capture_output=True,
        text=True,
    )
    if check and result.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


def git_ok(*args: str, cwd: Path | None = None) -> bool:
    """True if the git command succeeds (exit code 0), e.g. git_ok("check-ignore", "-q", path)."""
    return subprocess.run(["git", *args], cwd=cwd or work_root(), capture_output=True).returncode == 0


# ---------------------------------------------------------------------------------------------
# LLM modules: the fake model server, and keeping API keys out of Git


@contextlib.contextmanager
def fake_llm(script: str | Path | dict | None = None, *, api_key: str | None = None):
    """Run the course's fake model server on a free port for one check; always stop it after.

        with fake_llm() as llm:                  # this module's modules/<slug>/fake_llm.json
            answer = solution.ask(llm.base_url, "course-test-key", "Hi")
            body = llm.model_requests[-1]["body"]

    `script` is a module slug (its fake_llm.json), a path to a script file, or the script as a
    dict. `api_key`, if given, is the only key the server accepts: a check can prove the
    learner's code sent the key it was given (or read from .env) because any other gets a 401.
    The server (course.fake_llm.FakeLLMServer) has `base_url` (ends in /v1), `url`, `requests`,
    `model_requests`, `last_request` and `clear()`.
    """
    from course.fake_llm import ScriptError, load_script, start_in_thread

    if script is None:
        path: Path | dict = module_dir() / "fake_llm.json"
    elif isinstance(script, str) and not script.endswith(".json"):
        here = os.environ.get("COURSE_MODULE_DIR")
        modules = Path(here).parent if here else Path(__file__).resolve().parents[2] / "modules"
        path = modules / script / "fake_llm.json"
    else:
        path = script if isinstance(script, dict) else Path(script)
    try:
        loaded = load_script(path)
    except ScriptError as err:  # the course's mistake, not the learner's: fail loudly
        raise RuntimeError(f"Bad fake model script: {err}") from None
    server = start_in_thread(loaded, api_keys=[api_key] if api_key is not None else None)
    try:
        # With embedding_models in the script, the embedding model loads before the check's
        # code runs, and a model that can't load fails the check kindly, naming the fix.
        server.preload()
        if server.model_error:
            raise server.model_error
        try:
            yield server
        except BaseException:
            if server.model_error:  # the real cause, not the learner's code
                raise server.model_error from None
            raise
        if server.model_error:
            raise server.model_error
    finally:
        server.stop()
        server.thread.join(timeout=5)


def _tracked_files(root: Path) -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, text=True)
    return [f for f in out.stdout.split("\0") if f] if out.returncode == 0 else []


ENV_EXAMPLES = (".env.example", ".env.sample", ".env.template")


def _under(f: str, paths: list[str]) -> bool:
    return any(f == p or f.startswith(p.rstrip("/") + "/") for p in paths)


def tracked_env_files(root: Path | None = None, paths: list[str] | None = None) -> list[str]:
    """Tracked files called .env or .env.<something> (but not .env.example): anywhere, or only
    under `paths` (e.g. ["work/llm-first-call"])."""
    found = []
    for f in _tracked_files(root or work_root()):
        name = f.rsplit("/", 1)[-1]
        if paths is not None and not _under(f, paths):
            continue
        if (name == ".env" or name.startswith(".env.")) and name not in ENV_EXAMPLES:
            found.append(f)
    return found


def expect_env_not_tracked(see: str | None = None, root: Path | None = None,
                           paths: list[str] | None = None) -> None:
    """Fail kindly if a .env file is tracked by Git (anywhere in the learner's repo, or only
    under `paths`)."""
    found = tracked_env_files(root, paths)
    if found:
        first = found[0]
        fail(f"Git is tracking {', '.join(found)}, so your API key would go to GitHub with your "
             "next push, where anyone can read it. Your code is fine; this is a quick fix:\n"
             f"  1. git rm --cached {first}   (stops tracking it; the file stays on your disk)\n"
             "  2. add a line .env to your .gitignore\n"
             "  3. commit both changes.\n"
             "Its key stays in your Git history, so treat it as leaked, pushed or not: delete it "
             "on your provider's website and make a new one.", see=see)


# Patterns for real provider keys. Built from pieces so that this file never looks like a key
# itself. Course test keys (course-test-key) match none of them, so GitHub's push protection
# never trips on the course's own files.
KEY_PATTERNS = [
    ("an Anthropic key", re.compile(r"\bsk-" + r"ant-[A-Za-z0-9_-]{20,}")),
    ("an OpenRouter key", re.compile(r"\bsk-" + r"or-v1-[0-9a-f]{32,}")),
    ("an OpenAI key", re.compile(r"\bsk-" + r"(?:proj-|svcacct-|admin-)?[A-Za-z0-9_-]{20,}")),
    ("a Google (Gemini) key", re.compile(r"\bAI" + r"za[0-9A-Za-z_-]{35}")),
    ("a Hugging Face token", re.compile(r"\bhf" + r"_[A-Za-z0-9]{30,}")),
    ("a Groq key", re.compile(r"\bgs" + r"k_[A-Za-z0-9]{40,}")),
    ("a GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{40,})")),
]
# Course-owned paths: lessons, tests and docs may describe what a key looks like.
COURSE_PATHS = ("modules/", "src/", "tests/", "docs/", "scripts/", "data/", "uv.lock",
                "CHANGELOG.md")
MAX_SCAN_BYTES = 2_000_000


def find_keys(root: Path | None = None, paths: list[str] | None = None) -> list[tuple[str, int, str]]:
    """(file, line number, what) for each thing in tracked files that looks like a real key.

    Scans every tracked file outside the course's own folders, or only those under `paths`.
    """
    root = root or work_root()
    found = []
    for f in _tracked_files(root):
        if paths is not None:
            if not _under(f, paths):
                continue
        elif f.startswith(COURSE_PATHS):
            continue
        file = root / f
        try:
            if not file.is_file() or file.stat().st_size > MAX_SCAN_BYTES:
                continue
            text = file.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for number, line in enumerate(text.splitlines(), start=1):
            for what, pattern in KEY_PATTERNS:
                if pattern.search(line):
                    found.append((f, number, what))
                    break
    return found


def expect_no_keys_committed(see: str | None = None, root: Path | None = None,
                             paths: list[str] | None = None) -> None:
    """Fail kindly if a tracked file holds something that looks like a real API key."""
    found = find_keys(root, paths)
    if found:
        f, line, what = found[0]
        more = f" (and {len(found) - 1} more)" if len(found) > 1 else ""
        fail(f"{f}, line {line}, holds what looks like {what}{more}. Keys belong in your .env "
             "file, which Git ignores, never in code or any file Git tracks. Delete it from the "
             "file, read it from the environment instead (os.environ[...] after load_dotenv()), "
             "and commit. That commit doesn't remove it from your Git history, so treat the key "
             "as leaked, pushed or not: delete it on your provider's website, make a new one and "
             "put the new one only in .env.", see=see)


# ---------------------------------------------------------------------------------------------
# LLM modules: the live run (`uv run course live <slug>`)


def fake_model_names() -> set[str]:
    """Model names the course's fake answers as: every module script's, plus course-model."""
    import json

    from course.fake_llm import DEFAULT_MODEL

    names = {DEFAULT_MODEL}
    here = os.environ.get("COURSE_MODULE_DIR")
    modules = Path(here).parent if here else Path(__file__).resolve().parents[2] / "modules"
    for path in modules.glob("*/fake_llm.json"):
        try:
            script = json.loads(path.read_text())
        except ValueError:
            continue
        if isinstance(script, dict):
            names.update(m for m in [script.get("model"), *(script.get("models") or []),
                                     *(script.get("embedding_models") or [])]
                         if isinstance(m, str))
    return names


def live_needs(slug: str) -> tuple[str, ...]:
    """The variables a module's live run needs besides the usual three: its `live_needs` in the
    course's curriculum.toml. Empty if the module (or the file) isn't there."""
    from course.config import load_curriculum

    try:
        modules = load_curriculum(module_dir().parents[1])
    except (KeyError, OSError, ValueError):  # no COURSE_MODULE_DIR, no file, or not TOML
        return ()
    return next((m.live_needs for m in modules if m.slug == slug), ())


def expect_live_run(slug: str | None = None, *, min_calls: int = 1, see: str | None = None) -> dict:
    """The learner's committed work/<slug>/live_run.json, checked; fails kindly otherwise.

    It must be committed, be a record that `uv run course live <slug>` wrote, have at least
    `min_calls` calls that got status 200, and come from a real model: not marked fake, and no
    call answered by one of the fake's models (course-model and the like). Returns the record,
    so a module can check more (how many calls, which finish reasons...).
    """
    import json

    slug = slug or work_dir().name
    rel = f"work/{slug}/live_run.json"
    run_it = f"uv run course live {slug}"
    committed = git_ok("cat-file", "-e", f"HEAD:{rel}")
    if not committed and not (work_root() / rel).is_file():
        from course.live import VARIABLES, needs_hint

        needs = live_needs(slug)
        names = [*VARIABLES, *(n for n in needs if n not in VARIABLES)]
        fail(f"There's no {rel} yet. Fill in the .env at the top of the course folder (next "
             f"to curriculum.toml, not the one in work/) with your provider's "
             f"{', '.join(names[:-1])} and {names[-1]}, run `{run_it}`, then commit the {rel} "
             "it writes." + needs_hint(needs), see=see)
    if not committed:
        fail(f"{rel} isn't committed yet, and the check reads what you committed (GitHub never "
             f"sees your disk). Run: git add {rel} && git commit -m \"Live run of {slug}\"",
             see=see)
    try:
        record = json.loads(git("show", f"HEAD:{rel}"))
    except ValueError:
        record = None
    calls = record.get("calls") if isinstance(record, dict) else None
    if (not isinstance(calls, list) or not all(isinstance(c, dict) for c in calls)
            or not all(k in record for k in ("slug", "when", "upstream_host"))):
        fail(f"The committed {rel} isn't a record that `{run_it}` wrote (was it edited by hand?). "
             f"Run `{run_it}` again and commit the new file.", see=see)
    if record["slug"] != slug:
        fail(f"The committed {rel} records a run of {record['slug']!r}, not {slug}. Run "
             f"`{run_it}` and commit the file it writes.", see=see)
    fakes = fake_model_names()
    faked = sorted({str(c.get("model")) for c in calls if c.get("model") in fakes
                    or str(c.get("model") or "").startswith("course-")})
    if record.get("fake") or faked:
        by = f" (it was answered by {', '.join(faked)})" if faked else ""
        fail(f"The committed {rel} is from a run on the course's fake model{by}, not a real one. "
             "Point LLM_BASE_URL in the course folder's .env (next to curriculum.toml) at your "
             f"provider (or at Ollama), run `{run_it}`, and commit the new file.", see=see)
    ok = [c for c in calls if c.get("status") == 200]
    if len(ok) < min_calls:
        others = sorted({c.get("status") for c in calls if c.get("status") != 200}, key=str)
        why = (f" The others failed with status {', '.join(map(str, others))}: 429 is a free-tier "
               "rate limit (wait a minute, then run it again), 401 a wrong key." if others else "")
        fail(f"The committed {rel} has {len(ok)} successful call(s) to the model, and this task "
             f"needs at least {min_calls}.{why} Run `{run_it}` again and commit the new file.",
             see=see)
    return record


# ---------------------------------------------------------------------------------------------
# Docker Compose in checks (module 32's pgvector): one project, cleaned up whatever happens


COMPOSE_FILES = ("compose.yaml", "compose.yml", "docker-compose.yml", "docker-compose.yaml")


class ComposeProject:
    """A Compose project that `compose_project()` started. `run()` runs docker compose in it;
    `port()` says which host port a published container port landed on."""

    def __init__(self, folder: Path, name: str, files: list[str], env: dict[str, str]):
        self.folder, self.name, self.files, self.env = folder, name, files, env

    def run(self, *args: str, timeout: float = 60) -> subprocess.CompletedProcess:
        """`docker compose <args>` in this project. Never raises for a non-zero exit."""
        cmd = ["docker", "compose", "-p", self.name, "--project-directory", str(self.folder),
               *self.files, *args]
        try:
            return subprocess.run(cmd, cwd=self.folder, env=self.env, capture_output=True,
                                  text=True, stdin=subprocess.DEVNULL, timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            out = exc.stdout or ""
            out = out.decode(errors="replace") if isinstance(out, bytes) else out
            return subprocess.CompletedProcess(cmd, 124, out, f"(stopped after {timeout:g} seconds)")

    def port(self, service: str, container_port: int) -> int:
        """The port on 127.0.0.1 that reaches `container_port` of `service`."""
        r = self.run("port", service, str(container_port), timeout=30)
        try:
            return int(r.stdout.strip().splitlines()[0].rsplit(":", 1)[1])
        except (IndexError, ValueError):
            raise RuntimeError(f"docker compose port {service} {container_port} said: "
                               f"{r.stdout.strip()} {r.stderr.strip()}") from None

    def logs(self, service: str, tail: int = 40) -> str:
        r = self.run("logs", "--no-color", "--no-log-prefix", "--tail", str(tail), service, timeout=30)
        return (r.stdout + r.stderr).strip()


def _docker_problem() -> str | None:
    try:
        r = subprocess.run(["docker", "info"], capture_output=True, text=True,
                           stdin=subprocess.DEVNULL, timeout=30)
    except FileNotFoundError:
        return ("This check starts a database with Docker, and the docker command isn't installed "
                "here. Work in your Codespace, where Docker is ready, or install Docker Desktop.")
    except subprocess.TimeoutExpired:
        r = None
    if r is None or r.returncode != 0:
        return ("This check starts a database with Docker, and Docker isn't answering. In a "
                "Codespace it starts with the Codespace: wait a minute and run `docker info`. On "
                "your own computer, start Docker Desktop, then check again.")
    return None


def _override(folder: Path, compose: Path, publish: dict[str, int]) -> str:
    """An override file: each service in `publish` gets its port on a free 127.0.0.1 port (the
    operating system picks it), and every other published port is removed, so a check never
    clashes with the learner's own copy, or anything else, on this computer."""
    import yaml

    try:
        services = (yaml.safe_load(compose.read_text()) or {}).get("services") or {}
    except (yaml.YAMLError, AttributeError, OSError):
        services = {}
    lines = ["services:"]
    for name in sorted(set(services) | set(publish)):
        if name in publish:
            lines += [f"  {name}:", "    ports: !override",
                      f"      - target: {int(publish[name])}", "        host_ip: 127.0.0.1"]
        elif isinstance(services.get(name), dict) and services[name].get("ports"):
            lines += [f"  {name}:", "    ports: !reset []"]
    return "\n".join(lines if len(lines) > 1 else ["services: {}"]) + "\n"


@contextlib.contextmanager
def compose_project(folder: Path, *, publish: dict[str, int] | None = None,
                    env: dict[str, str] | None = None, wait: float = 180,
                    prefix: str = "course-check-", see: str | None = None):
    """Start the Compose project in `folder` for one check, and always remove it afterwards
    (`down -v`: its containers, network and volumes), even when the check fails.

        with compose_project(work_dir(), publish={"db": 5432}) as project:
            url = f"postgresql://postgres:{pw}@127.0.0.1:{project.port('db', 5432)}/postgres"

    - A unique project name (`prefix` + random), so it never touches the learner's own copy.
    - `publish`: service -> container port, each put on a free port on 127.0.0.1 (read it with
      `project.port()`); every other published port is dropped.
    - `env`: extra variables for Compose, e.g. a password the grader chooses (they beat .env).
    - It waits up to `wait` seconds for every service to be running (and healthy, where it has
      a health check), and fails kindly, with the logs, if one doesn't start.
    """
    import tempfile

    folder = Path(folder)
    compose = next((folder / n for n in COMPOSE_FILES if (folder / n).is_file()), None)
    if compose is None:
        fail(f"I can't find compose.yaml in {folder.name}/.", see=see)
    problem = _docker_problem()
    if problem:
        fail(problem, see=see)
    run_env = {k: v for k, v in os.environ.items()
               if k not in ("COMPOSE_PROJECT_NAME", "COMPOSE_FILE", "COMPOSE_PROFILES")}
    run_env.update(COMPOSE_PROGRESS="plain", NO_COLOR="1", **(env or {}))
    with tempfile.TemporaryDirectory() as tmp:
        override = Path(tmp) / "course-override.yaml"
        override.write_text(_override(folder, compose, publish or {}))
        project = ComposeProject(folder, f"{prefix}{uuid.uuid4().hex[:8]}",
                                 ["-f", str(compose), "-f", str(override)], run_env)
        try:
            r = project.run("up", "-d", "--wait", "--wait-timeout", str(int(wait)),
                            timeout=wait + 120)
            if r.returncode != 0:
                logs = "\n".join(f"--- {name} ---\n{project.logs(name)}" for name in
                                 project.run("config", "--services").stdout.split())
                tail = "\n".join((r.stdout + r.stderr).strip().splitlines()[-15:])
                fail(f"docker compose up didn't get every service running:\n{tail}\n\n"
                     f"The services' last log lines:\n{logs[-3000:]}", see=see)
            yield project
        finally:
            project.run("down", "-v", "--remove-orphans", "--timeout", "5", timeout=120)
