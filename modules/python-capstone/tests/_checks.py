"""Shared helpers for Tasks 1 to 6 of the capstone (not a test file itself).

The learner builds the `studytrack` package from scratch in work/python-capstone. The lesson's
"How it fits together" table is the contract: file names, function names, parameters and
return types. The checks only ever use what that table promises.

- The learner's code is never imported into the checker. Every check runs a fresh Python in a
  subprocess, with only work/python-capstone on its path, in a temporary folder, with STUDY_DB
  pointing into that folder (or unset, on purpose). So a check never touches the learner's own
  study.db, and a package that prints, loops or crashes while loading can't take the checker down.
- `probe(steps)` runs small snippets in one fresh Python, stopping at the first error, and
  reports what each printed, gave back or raised. `run_main()` inside a snippet calls
  studytrack.__main__.main(argv, today=...) with its own STUDY_DB and folder, catching
  everything.
- Task 6 runs the learner's tests (work/python-capstone/tests) with pytest against copies of the
  reference package in tests/_reference, each with one planted bug ("mutants"), the way
  python-testing does. Messages describe the behaviour that slipped through, never the code.

Tasks 7 to 9 have their own helpers: _studytrack_release.py (CI and the release) and
_studytrack_docker.py (the optional container).
"""

from __future__ import annotations

import ast
import datetime
import difflib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import tomllib
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

from course.testing import FriendlyFailure, expect, fail, work_dir

PKG = "studytrack"
REL = "work/python-capstone"
TIMEOUT = 20      # seconds for one fresh Python; generous because CI machines can be slow
RUN_TIMEOUT = 180  # seconds for all the runs of the learner's tests in Task 6 (23 planted bugs and the correct studytrack twice; busy machines)
HERE = Path(__file__).resolve().parent
REFERENCE = HERE / "_reference" / PKG
RUNNER = HERE / "_runner.py"

# Lesson anchors
BRIEF = "lesson.md#the-brief"
CONTRACT = "lesson.md#how-it-fits-together"
PACKAGE = "lesson.md#recap-a-package-with-a-command"
MODEL = "lesson.md#recap-a-pydantic-model"
FACTORY = "lesson.md#a-default-worked-out-each-time-default_factory"
SQL = "lesson.md#recap-sqlite-from-python"
SQL_DATES = "lesson.md#dates-in-the-database"
ARGV = "lesson.md#recap-reading-the-command-line"
TODAY = "lesson.md#recap-dates-and-today"
TABLE = "lesson.md#recap-lining-up-a-table"
TESTING = "lesson.md#recap-tests-that-catch-bugs"
MAIN_TESTS = "lesson.md#testing-the-command-main-monkeypatch-and-capsys"
PROMISES = "lesson.md#test-only-what-the-brief-promises"
TRY = "lesson.md#trying-it-out"
TASK1 = "lesson.md#task-1-set-up-the-package"
TASK2 = "lesson.md#task-2-the-session-model"
TASK3 = "lesson.md#task-3-save-and-log"
TASK4 = "lesson.md#task-4-totals-the-week-and-the-streak"
TASK5 = "lesson.md#task-5-the-report-and-streak-commands"
TASK6 = "lesson.md#task-6-test-it"

ENTRY = "studytrack.__main__:main"
USAGE_HINT = ("usage: study log <subject> <minutes> [--day YYYY-MM-DD] [--note TEXT] | "
              "study report [--week] | study streak")

# Files and folders tools make, which never count as the learner's work.
CLUTTER = {"__pycache__", ".pytest_cache", ".venv", "venv", ".ruff_cache", ".mypy_cache",
           ".DS_Store", "build", "dist", ".python-version"}

# The table every check that reads the database expects (the lesson's CREATE TABLE).
COLUMNS = ["id", "subject", "minutes", "day", "note"]
CREATE = """CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY,
    subject TEXT NOT NULL,
    minutes INTEGER NOT NULL,
    day TEXT NOT NULL,
    note TEXT
)"""

# Tasks 4 and 5's data: "today" is 2026-03-10 in every check.
CHECK_TODAY = datetime.date(2026, 3, 10)
EMPTY_WEEK_TODAY = "2026-04-30"  # every session in SESSIONS is older than the 7 days before this
# SQL is saved before Git on purpose: the tied rows (45 min each) are in reverse name order,
# so a sort with no name tie-break gets them wrong.
SESSIONS = [("Python", 60, "2026-03-10"), ("Python", 60, "2026-03-09"), ("SQL", 45, "2026-03-04"),
            ("Git", 45, "2026-03-08"), ("Docker", 30, "2026-03-03"), ("Python", 25, "2026-02-20")]
ALL_TOTALS = [("Python", 145), ("Git", 45), ("SQL", 45), ("Docker", 30)]
WEEK_TOTALS = [("Python", 120), ("Git", 45), ("SQL", 45)]


# ---------------------------------------------------------------- the right answers


def ref_week_start(today):
    return today - datetime.timedelta(days=6)


def ref_streak(days, today):
    one = datetime.timedelta(days=1)
    day = today if today in days else today - one
    count = 0
    while day in days:
        count += 1
        day -= one
    return count


def ref_report_lines(rows):
    total = sum(m for _, m in rows)
    width = max(len(name) for name in [s for s, _ in rows] + ["Total"])
    digits = len(str(total))
    return ([f"{s:<{width}}  {m:>{digits}} min" for s, m in rows]
            + [f"{'Total':<{width}}  {total:>{digits}} min"])


def ref_totals(sessions, since=None):
    sums: dict[str, int] = {}
    for subject, minutes, day in sessions:
        if since is None or day >= since.isoformat():
            sums[subject] = sums.get(subject, 0) + minutes
    return sorted(sums.items(), key=lambda kv: (-kv[1], kv[0]))


def streak_text(n):
    return "Streak: 1 day" if n == 1 else f"Streak: {n} days"


# ---------------------------------------------------------------- files and names


def rel(path: Path) -> str:
    try:
        return f"{REL}/{path.relative_to(work_dir()).as_posix()}"
    except ValueError:
        return str(path)


def listing(folder: Path) -> list[str]:
    if not folder.is_dir():
        return []
    return sorted(p.name for p in folder.iterdir()
                  if p.name not in CLUTTER and not p.name.endswith(".egg-info"))


def squash(name: str) -> str:
    return re.sub(r"[\s_\-.]", "", name.lower().removesuffix(".txt").removesuffix(".py"))


def lookalike(name: str, found: list[str], taken=()) -> str | None:
    others = [f for f in found if f != name and f not in taken]
    for f in others:
        if squash(f) == squash(name):
            return f
    close = difflib.get_close_matches(name.lower(), [f.lower() for f in others], n=1, cutoff=0.8)
    if close:
        return next(f for f in others if f.lower() == close[0])
    return None


def parse_file(path: Path) -> ast.Module:
    try:
        return ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
    except IndentationError as exc:
        fail(f"Python couldn't read {rel(path)}: the indentation is wrong on line {exc.lineno} "
             f"({exc.msg}). The lines inside a def, if or for are indented by exactly 4 spaces "
             "more than the line that opens them.", see=TRY)
    except SyntaxError as exc:
        fail(f"Python couldn't read {rel(path)}: there's a syntax error on line {exc.lineno} "
             f"({exc.msg}). Look for a missing colon, bracket or quote on or just before that "
             "line.", see=TRY)
    except UnicodeDecodeError:
        fail(f"{rel(path)} isn't saved as UTF-8 text. Save it again from the editor.", see=TRY)


def defined(tree: ast.Module) -> list[str]:
    return [n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))]


def pkg_dir() -> Path:
    return work_dir() / PKG


def check_package_folder() -> Path:
    folder = pkg_dir()
    if folder.is_dir():
        return folder
    root = work_dir()
    if (root / "src" / PKG).is_dir():
        fail(f"Your package is in {REL}/src/{PKG}: that's the src layout. This project uses the "
             f"flat layout, like reportcard: move the folder up one level, to {REL}/{PKG}, so "
             f"`python -m {PKG}` works from {REL} without installing anything.", see=PACKAGE)
    if (root / f"{PKG}.py").is_file():
        fail(f"There's a file {REL}/{PKG}.py, but a package is a folder. Make a folder called "
             f"{PKG}, with __init__.py and __main__.py in it.", see=PACKAGE)
    near = lookalike(PKG, [n for n in listing(root) if (root / n).is_dir()])
    if near:
        fail(f"I can't find the folder {REL}/{PKG}, but there's {REL}/{near}. Rename it to "
             f"exactly {PKG} (all lowercase, no space or underscore): the folder's name is the "
             "package's name, so it's what every import uses.", see=PACKAGE)
    fail(f"I can't find the folder {REL}/{PKG}. Task 1 starts by making it, next to "
         "pyproject.toml.", see=TASK1)


def need_module(name: str, task: str, see: str) -> Path:
    """studytrack/<name> must be a file; explain a misspelling or a missing file."""
    folder = check_package_folder()
    path = folder / name
    if path.is_file():
        parse_file(path)
        return path
    near = lookalike(name, listing(folder), taken=["__init__.py", "__main__.py", "models.py",
                                                   "db.py", "reports.py"])
    if near:
        fail(f"I can't find {rel(path)}, but there's {rel(folder / near)}. Rename it to exactly "
             f"{name}: Python finds a module by its exact file name.", see=CONTRACT)
    fail(f"I can't find {rel(path)}. {task} makes it (see How it fits together).", see=see)


# ---------------------------------------------------------------- pyproject.toml (Task 1)


def read_pyproject() -> dict:
    path = work_dir() / "pyproject.toml"
    if not path.is_file():
        near = lookalike("pyproject.toml", listing(work_dir()))
        if near:
            fail(f"I can't find {REL}/pyproject.toml, but there's {REL}/{near}. Rename it to "
                 "exactly pyproject.toml.", see=PACKAGE)
        if (pkg_dir() / "pyproject.toml").is_file():
            fail(f"pyproject.toml is inside the {PKG} folder. It goes one level up, in {REL}, "
                 "next to the package folder, not inside it.", see=PACKAGE)
        fail(f"I can't find {REL}/pyproject.toml. Task 1 starts by making it.", see=TASK1)
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        fail(f"Python can't read {REL}/pyproject.toml: {exc}. Fix that line: text needs double "
             "quotes, like name = \"studytrack\".", see=PACKAGE)


def entry_point(data: dict) -> str:
    scripts = (data.get("project") or {}).get("scripts")
    if not isinstance(scripts, dict):
        if isinstance(data.get("project.scripts"), dict) or isinstance(data.get("scripts"), dict):
            fail("The table of commands must be called exactly [project.scripts]. Check its "
                 "name in pyproject.toml.", see=PACKAGE)
        fail(f"pyproject.toml has no [project.scripts] table, so there's no study command. Add:\n"
             f"[project.scripts]\nstudy = \"{ENTRY}\"", see=PACKAGE)
    if "study" not in scripts:
        names = ", ".join(scripts) or "none"
        fail(f"[project.scripts] doesn't make a command called study (it has: {names}). The "
             f"name on the left is the command you type: study = \"{ENTRY}\"", see=PACKAGE)
    value = scripts["study"]
    if not isinstance(value, str) or ":" not in value:
        fail(f"In [project.scripts], study = {value!r} doesn't say which function to run. Write "
             f"the module, a colon, then the function: study = \"{ENTRY}\"", see=PACKAGE)
    module, _, func = value.partition(":")
    if "/" in module or module.endswith(".py") or "(" in func:
        fail(f"In [project.scripts], study = \"{value}\" is written like a file path. An entry "
             "point uses the module's name with dots, no .py, no slashes and no brackets: "
             f"study = \"{ENTRY}\"", see=PACKAGE)
    if module.split(".")[0] != PKG:
        fail(f"In [project.scripts], study = \"{value}\" points outside the {PKG} package. "
             f"Write study = \"{ENTRY}\"", see=PACKAGE)
    if value.replace(" ", "") != ENTRY:
        fail(f"In [project.scripts], study = \"{value}\" runs {func.strip()} in {module.strip()}, "
             f"but the brief's main is in {PKG}/__main__.py (see How it fits together). Write "
             f"study = \"{ENTRY}\"", see=PACKAGE)
    return ENTRY


def check_pyproject() -> dict:
    data = read_pyproject()
    project = data.get("project")
    if not isinstance(project, dict):
        wrong = next((k for k in data if k.lower().strip() in ("project", "projects", "tool.project")
                      and k != "project"), None)
        if wrong:
            fail(f"pyproject.toml has [{wrong}]: the table must be called exactly [project], "
                 "all lowercase.", see=PACKAGE)
        fail("pyproject.toml has no [project] table. Start it with [project], then name, "
             "version and the rest below it.", see=PACKAGE)
    if project.get("name") != PKG:
        fail(f"In pyproject.toml, name should be \"{PKG}\", but it's {project.get('name')!r}.",
             see=PACKAGE)
    version = project.get("version")
    if not isinstance(version, str) or not re.fullmatch(r"\d+\.\d+\.\d+", version):
        fail(f"In pyproject.toml, version is {version!r}. Use three numbers with dots, in double "
             "quotes: version = \"0.1.0\".", see=PACKAGE)
    deps = project.get("dependencies")
    if not isinstance(deps, list) or not any(
            isinstance(d, str) and re.match(r"^\s*pydantic\s*($|[<>=!~;\[ ])", d, re.I) for d in deps):
        groups = data.get("dependency-groups") or {}
        in_dev = any(isinstance(v, list) and any("pydantic" in str(x) for x in v)
                     for v in groups.values()) if isinstance(groups, dict) else False
        where = (" It's in a dependency group, but groups are for working on the package: "
                 "people who install studytrack only get [project] dependencies.") if in_dev else ""
        fail(f"pyproject.toml doesn't list pydantic in [project] dependencies, so someone who "
             f"installs studytrack wouldn't get it.{where} Write: dependencies = [\"pydantic>=2\"]",
             see=PACKAGE)
    build = data.get("build-system")
    if not isinstance(build, dict) or not build.get("build-backend"):
        fail("pyproject.toml has no [build-system] table. Without it, uv can't install the "
             "package, so it can't make the study command. Add:\n[build-system]\n"
             "requires = [\"hatchling\"]\nbuild-backend = \"hatchling.build\"", see=PACKAGE)
    entry_point(data)
    return data


# ---------------------------------------------------------------- running the learner's code


def env(extra: dict | None = None) -> dict:
    """A clean environment: only work/python-capstone on the path, no STUDY_DB, nothing of ours."""
    e = {k: v for k, v in os.environ.items()
         if not k.startswith(("COURSE_", "PYTEST_", "PYTHON", "VIRTUAL_ENV", "STUDY_"))}
    e.update(PYTHONPATH=str(work_dir()), PYTHONDONTWRITEBYTECODE="1", PYTHONSAFEPATH="1",
             PYTHONIOENCODING="utf-8", PYTHONUTF8="1", NO_COLOR="1")
    if extra:
        e.update(extra)
    return e


PROBE = r'''
import contextlib, datetime, importlib, io, json, os, sys, traceback
out_path, steps = sys.argv[1], json.loads(sys.argv[2])
sys.argv = ["probe"]
HOME = os.getcwd()

def frames_of(exc):
    return [[f.filename, f.lineno, f.name, f.line or ""] for f in traceback.extract_tb(exc.__traceback__)]

def run_main(argv, today=None, db=None, cwd=None, entry="studytrack.__main__:main"):
    """Call main(argv[, today=...]) with STUDY_DB set to `db` (None: unset) in folder `cwd`."""
    module, _, name = entry.partition(":")
    main = getattr(importlib.import_module(module), name)
    if db is None:
        os.environ.pop("STUDY_DB", None)
    else:
        os.environ["STUDY_DB"] = db
    os.chdir(cwd or HOME)
    out, err = io.StringIO(), io.StringIO()
    result = {"argv": argv, "code": None, "code_type": None, "exit": None, "crash": None}
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            if argv is None:
                code = main()  # what the study command does: main() reads sys.argv itself
            elif today is None:
                code = main(argv)
            else:
                code = main(argv, today=datetime.date.fromisoformat(today))
        result["code"] = code if isinstance(code, (int, type(None))) and not isinstance(code, bool) else repr(code)
        result["code_type"] = type(code).__name__
    except SystemExit as exc:
        result["exit"] = exc.code if isinstance(exc.code, (int, type(None))) else str(exc.code)
    except BaseException as exc:
        result["crash"] = {"type": type(exc).__name__, "message": str(exc), "frames": frames_of(exc)}
    finally:
        os.chdir(HOME)
        os.environ.pop("STUDY_DB", None)
    result["out"], result["err"] = out.getvalue(), err.getvalue()
    return result

ns = {"run_main": run_main, "datetime": datetime, "HOME": HOME}
results = []
for label, code in steps:
    buf = io.StringIO()
    ns["value"] = None
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            exec(code, ns)
    except BaseException as exc:
        results.append({"label": label, "ok": False, "printed": buf.getvalue(),
                        "type": type(exc).__name__, "message": str(exc),
                        "name": getattr(exc, "name", None) if isinstance(exc, ImportError) else None,
                        "frames": frames_of(exc)})
        break
    results.append({"label": label, "ok": True, "printed": buf.getvalue(), "value": ns.get("value")})
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(results, f, default=repr)
'''


@dataclass
class Step:
    label: str
    ok: bool
    printed: str = ""
    value: object = None
    type: str = ""
    message: str = ""
    name: str | None = None
    frames: list = field(default_factory=list)

    @property
    def error(self) -> str:
        return f"{self.type}: {self.message}" if self.message else self.type

    def where(self) -> str:
        return where_in_learner_code(self.frames)


def where_in_learner_code(frames) -> str:
    """The learner's file and line an error came from (the innermost one), or ''."""
    root = work_dir().resolve()
    for filename, line, _func, text in reversed(frames or []):
        try:
            inner = Path(filename).resolve().relative_to(root)
        except (OSError, ValueError):
            continue
        return f"{REL}/{inner.as_posix()}, line {line}" + (f": {text}" if text else "")
    return ""


@dataclass
class Probe:
    steps: dict[str, Step]
    folder: Path   # the temporary folder it ran in: databases made there are still readable


_probes: dict[str, Probe] = {}
_tmp = tempfile.TemporaryDirectory(prefix="studytrack-check-")


def probe(steps: list[tuple[str, str]], key: str | None = None) -> Probe:
    """Run each (label, code) in one fresh Python, in a new temporary folder (kept until the check
    run ends), stopping at the first error. Code sets `value` to report something back."""
    key = key or json.dumps(steps)
    if key in _probes:
        return _probes[key]
    folder = Path(tempfile.mkdtemp(dir=_tmp.name))
    out = folder / "probe.json"
    try:
        subprocess.run([sys.executable, "-c", PROBE, str(out), json.dumps(steps)], cwd=folder,
                       env=env(), stdin=subprocess.DEVNULL, capture_output=True, text=True,
                       timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        fail(f"Your package was still running after {TIMEOUT} seconds, so I stopped it. Is it "
             "waiting for input(), or stuck in a loop that never ends?", see=TRY)
    if not out.exists():
        fail("Python stopped before it could even load your package. Try it yourself (see "
             "Trying it out) and read the error from the bottom up.", see=TRY)
    data = json.loads(out.read_text(encoding="utf-8"))
    result = Probe({d["label"]: Step(**d) for d in data}, folder)
    _probes[key] = result
    return result


def explain_crash(step: Step, doing: str, see=TRY) -> None:
    """Fail with the best explanation of an error raised by the learner's code."""
    msg, where = step.message, step.where()
    at = f" ({where})" if where else ""
    said = f"{doing} stopped with {step.error}{at}\n"
    if step.type == "ModuleNotFoundError":
        missing = step.name or ""
        if missing == "pydantic":
            fail(said + "Pydantic isn't installed in the Python the checks use. From the course "
                 "folder, run uv sync, then check again.", see=MODEL)
        if missing.startswith(PKG + ".") or missing in ("models", "db", "reports"):
            wanted = missing.split(".")[-1]
            if missing in ("models", "db", "reports"):
                fail(said + f"Inside the package, `{wanted}` with no dot means a top-level "
                     f"{wanted}.py, not {PKG}/{wanted}.py. Add a dot: from .{wanted} import ...",
                     see=PACKAGE)
            fail(said + f"There's no {wanted}.py in the {PKG} folder. The file names are in How "
                 "it fits together.", see=CONTRACT)
        if missing == PKG:
            fail(said + f"Python can't find the {PKG} folder in {REL}.", see=PACKAGE)
    if "partially initialized module" in msg or "circular import" in msg:
        fail(said + "That's a circular import: two of your modules import each other. Make "
             "imports go one way: __main__.py imports from db.py, models.py and reports.py, and "
             "they never import from __main__.py.", see=PACKAGE)
    if "no known parent package" in msg:
        fail(said + "A relative import (from .db import ...) only works when the file is loaded "
             f"as part of the package: run it with python -m {PKG}, not python {PKG}/__main__.py.",
             see=PACKAGE)
    m = re.search(r"cannot import name '(\w+)' from '([\w.]+)'", msg)
    if m:
        name, module = m.groups()
        fail(said + f"{module} has no {name}. Check the spelling against How it fits together, "
             "and that the def is at the left edge of the file.", see=CONTRACT)
    if step.type == "OperationalError" and "syntax error" in msg:
        fail(said + "The SQL text was broken by a value in it: a ' in a subject or a note "
             "ends the text early. Never put values into SQL with an f-string or "
             "+: write a ? for each value, and pass the values separately: "
             "conn.execute(\"INSERT ... VALUES (?, ?, ?, ?)\", (...))", see=SQL)
    if step.type == "SystemExit":
        fail(f"{doing} ended the program (SystemExit){at}. sys.exit() only belongs under "
             "if __name__ == \"__main__\": at the bottom of __main__.py.", see=PACKAGE)
    fail(said + "Try it yourself (see Trying it out) and read the error from the bottom up.",
         see=see)


def no_import_output(step: Step, doing: str) -> None:
    printed = step.printed.strip()
    expect(not printed,
           f"{doing} printed {printed[:200]!r}. Importing shouldn't print anything: a print or a "
           "call at the left edge of a file runs every time it's imported. Delete it, or put it "
           "under if __name__ == \"__main__\":.", see=PACKAGE)


def get_steps(steps: list[tuple[str, str]], what: dict[str, str], see=TRY) -> Probe:
    """Probe, then fail on the first step that crashed, with `what[label]` naming what it did."""
    result = probe(steps)
    for label, _ in steps:
        step = result.steps.get(label)
        if step is None:
            break
        if not step.ok:
            explain_crash(step, what.get(label, label), see)
    return result


# ---------------------------------------------------------------- results of main()


@dataclass
class Ran:
    argv: list
    code: object
    code_type: str | None
    exit: object
    crash: dict | None
    out: str
    err: str

    @property
    def shown(self) -> str:
        return " ".join(["study", *[a if a and " " not in a and "'" not in a else repr(a)
                                    for a in self.argv or []]])

    @property
    def text(self) -> str:
        return (self.out + self.err).strip()

    @property
    def lines(self) -> list[str]:
        return [ln.rstrip() for ln in self.out.splitlines() if ln.strip()]

    def shown_output(self) -> str:
        lines = self.text.splitlines()
        if len(lines) > 12:
            lines = lines[:12] + ["..."]
        return "\n".join("    " + ln for ln in lines) or "    (nothing)"


def ran(value: dict) -> Ran:
    return Ran(value["argv"], value["code"], value["code_type"], value["exit"], value["crash"],
               value["out"], value["err"])


def main_call(argv, today=None, db="study.db", cwd=None) -> str:
    """Probe code that calls run_main and reports the result."""
    return (f"value = run_main({argv!r}, today={today!r}, "
            f"db={db if db is None else repr(db)}, cwd={cwd!r})")


def explain_main_problem(r: Ran, see=TASK3) -> None:
    """Fail if main() crashed, exited itself or didn't return a whole number."""
    shown = "main()" if r.argv is None else f"main({r.argv!r})"
    if r.crash:
        where = where_in_learner_code(r.crash.get("frames"))
        at = f" ({where})" if where else ""
        error = f"{r.crash['type']}: {r.crash['message']}"
        if r.crash["type"] == "TypeError" and "today" in r.crash["message"]:
            fail(f"{shown} with today=... stopped with {error}. Task 3 gives main a second "
                 "parameter, so the checks (and your tests) can choose the day: "
                 "def main(argv=None, today=None):", see=TODAY)
        if r.crash["type"] == "OperationalError" and "syntax" in r.crash["message"]:
            fail(f"`{r.shown}` crashed with {error}{at}. The SQL text was broken by the values "
                 "in it: a subject with a ' in it ends the text early. Never put values into "
                 "SQL with an f-string or +: write a ? for each value, and pass the values "
                 "separately: conn.execute(\"INSERT ... VALUES (?, ?, ?, ?)\", (...))", see=SQL)
        if r.crash["type"] == "ValidationError":
            fail(f"`{r.shown}` crashed with a ValidationError{at}, so the user sees a traceback. "
                 "Catch it (except ValidationError as err:), print one line per problem, and "
                 "return 1.", see=MODEL)
        if r.crash["type"] == "IndexError":
            fail(f"`{r.shown}` crashed with {error}{at}. Check how many words there are before "
                 "you use argv[1] or argv[2]: when one is missing, print the usage line and "
                 "return 1.", see=ARGV)
        fail(f"`{r.shown}` crashed with {error}{at}. Run the same command yourself (see Trying "
             "it out) to see the whole traceback.", see=see)
    if r.exit is not None or (r.code is None and r.code_type is None):
        fail(f"main() called sys.exit({r.exit!r}) itself while running `{r.shown}`. main() "
             "returns the exit code (return 0, return 1); only the line under "
             "if __name__ == \"__main__\": calls sys.exit(main()).", see=PACKAGE)
    if r.code_type != "int":
        fail(f"main() gave back {r.code!r} for `{r.shown}`, not a whole number. It must end "
             "with return 0 when it worked, or return 1 when the user made a mistake. (A "
             "function with no return gives back None.)", see=PACKAGE)


# ---------------------------------------------------------------- Task 1


def module_steps() -> list[tuple[str, str]]:
    return [("import", f"import {PKG}"),
            ("main_module", f"import {PKG}.__main__ as m\nvalue = callable(getattr(m, 'main', None))")]


def check_task1_files() -> None:
    check_package_folder()
    folder = pkg_dir()
    if not (folder / "__init__.py").is_file():
        near = lookalike("__init__.py", listing(folder), taken=["__main__.py"])
        if near:
            fail(f"I can't find {REL}/{PKG}/__init__.py, but there's {REL}/{PKG}/{near}. Rename it "
                 "to exactly __init__.py: two underscores, init, two underscores, .py.",
                 see=PACKAGE)
        fail(f"I can't find {REL}/{PKG}/__init__.py. It's what makes the folder a package: make "
             "it, with a one-line docstring in it.", see=PACKAGE)
    path = need_module("__main__.py", "Task 1", TASK1)
    tree = parse_file(path)
    if "main" not in defined(tree):
        if any(isinstance(n, ast.FunctionDef) and n.name == "main" for n in ast.walk(tree)):
            fail(f"{REL}/{PKG}/__main__.py has def main, but it's indented. Move def main( to the "
                 "very left edge of the line.", see=PACKAGE)
        fail(f"I can't find def main in {REL}/{PKG}/__main__.py. Write def main(argv=None): "
             "there.", see=TASK1)


def check_imports_quietly() -> Probe:
    check_task1_files()
    result = get_steps(module_steps(), {"import": f"import {PKG}",
                                        "main_module": f"Importing {PKG}.__main__"})
    no_import_output(result.steps["import"], f"import {PKG}")
    step = result.steps["main_module"]
    if step.printed.strip():
        fail(f"Importing {PKG}.__main__ printed {step.printed.strip()[:150]!r}: it ran main() "
             "straight away. The study command imports that file, then calls main itself. Put "
             "the call inside the if block at the bottom:\n\nif __name__ == \"__main__\":\n"
             "    sys.exit(main())", see=PACKAGE)
    return result


def no_argument_runs() -> dict[str, Ran]:
    """main([]), and the study command's function called the way its entry point calls it."""
    data = check_pyproject()
    entry = entry_point(data)
    module, _, func = entry.partition(":")
    code_entry = (
        "import importlib, sys\n"
        f"mod = importlib.import_module({module!r})\n"
        f"fn = getattr(mod, {func!r}, None)\n"
        "if fn is None:\n"
        f"    raise AttributeError('no function ' + {func!r} + ' in ' + {module!r})\n"
        "sys.argv = ['study']\n"
        f"value = run_main(None, db=None, entry={entry!r})"
    )
    steps = module_steps() + [("main_empty", main_call([], db=None)), ("entry", code_entry)]
    result = get_steps(steps, {"import": f"import {PKG}", "main_module": f"Importing {PKG}.__main__",
                               "main_empty": "main([])",
                               "entry": f"Running the study command ({entry})"}, see=PACKAGE)
    return {"main": ran(result.steps["main_empty"].value), "entry": ran(result.steps["entry"].value)}


def check_usage(r: Ran, how: str) -> None:
    if r.crash and r.crash["type"] == "TypeError" and "argv" in r.crash["message"]:
        fail(f"{how} stopped with {r.crash['type']}: {r.crash['message']}. The study command "
             "calls main() with nothing in the brackets, so main needs a default: "
             "def main(argv=None):, then if argv is None: argv = sys.argv[1:]", see=PACKAGE)
    if r.crash and r.crash["type"] == "IndexError":
        fail(f"{how} crashed with IndexError: {r.crash['message']}. With no arguments, argv is "
             "an empty list: check if not argv: first, print the usage line, and return 1.",
             see=ARGV)
    explain_main_problem(r, see=TASK1)
    first = r.text.splitlines()[0] if r.text else ""
    if not first.lower().startswith("usage:"):
        fail(f"{how} printed:\n{r.shown_output()}\nWith no arguments, it should print a usage "
             f"line that starts with \"usage: study\", like:\n    {USAGE_HINT}", see=ARGV)
    words = first.lower()
    missing = [w for w in ("study", "log", "report", "streak") if w not in words]
    if missing:
        fail(f"{how} printed the usage line {first!r}, but it doesn't mention "
             f"{', '.join(missing)}. Show every command on that one line, like:\n    {USAGE_HINT}",
             see=ARGV)
    if r.code != 1:
        fail(f"{how} printed the usage line but returned {r.code}. A program that couldn't do "
             "anything tells the terminal so: return 1 after printing the usage line (0 means "
             "\"it worked\").", see=ARGV)


def run_module(*args: str) -> subprocess.CompletedProcess:
    """`python -m studytrack <args>` in a temporary folder, with no STUDY_DB."""
    folder = Path(tempfile.mkdtemp(dir=_tmp.name))
    try:
        return subprocess.run([sys.executable, "-m", PKG, *args], cwd=folder, env=env(),
                              stdin=subprocess.DEVNULL, capture_output=True, text=True,
                              timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        fail(f"python -m {PKG} was still running after {TIMEOUT} seconds, so I stopped it. Is it "
             "waiting for input()?", see=TRY)


# ---------------------------------------------------------------- Task 2: the model (models.py)


MODEL_CASES = [
    # (label, keyword arguments, what should happen: ("ok", {field: repr}) or ("error", field))
    ("valid", {"subject": "Python", "minutes": 45, "day": "2026-03-10", "note": "chapter 3"},
     ("ok", {"subject": "'Python'", "minutes": "45", "day": "datetime.date(2026, 3, 10)",
             "note": "'chapter 3'"})),
    ("text minutes", {"subject": "Git", "minutes": "45", "day": "2026-03-10"},
     ("ok", {"minutes": "45"})),
    ("no note", {"subject": "Git", "minutes": 20, "day": "2026-03-10"}, ("ok", {"note": "None"})),
    ("stripped", {"subject": "  Python  ", "minutes": 30, "day": "2026-03-10"},
     ("ok", {"subject": "'Python'"})),
    ("40 characters", {"subject": "x" * 40, "minutes": 30, "day": "2026-03-10"}, ("ok", {})),
    ("padded 40 characters", {"subject": " " + "x" * 40, "minutes": 30, "day": "2026-03-10"},
     ("ok", {"subject": repr("x" * 40)})),
    ("padded both sides", {"subject": "  " + "x" * 40 + "  ", "minutes": 30, "day": "2026-03-10"},
     ("ok", {"subject": repr("x" * 40)})),
    ("1 minute", {"subject": "Git", "minutes": 1, "day": "2026-03-10"}, ("ok", {})),
    ("600 minutes", {"subject": "Git", "minutes": 600, "day": "2026-03-10"}, ("ok", {})),
    ("empty subject", {"subject": "", "minutes": 30, "day": "2026-03-10"}, ("error", "subject")),
    ("only spaces", {"subject": "   ", "minutes": 30, "day": "2026-03-10"}, ("error", "subject")),
    ("41 characters", {"subject": "x" * 41, "minutes": 30, "day": "2026-03-10"}, ("error", "subject")),
    ("padded 41 characters", {"subject": " " + "x" * 41, "minutes": 30, "day": "2026-03-10"},
     ("error", "subject")),
    ("0 minutes", {"subject": "Git", "minutes": 0, "day": "2026-03-10"}, ("error", "minutes")),
    ("601 minutes", {"subject": "Git", "minutes": 601, "day": "2026-03-10"}, ("error", "minutes")),
    ("minutes not a number", {"subject": "Git", "minutes": "lots", "day": "2026-03-10"},
     ("error", "minutes")),
    ("no such day", {"subject": "Git", "minutes": 30, "day": "2026-02-30"}, ("error", "day")),
]

MODEL_WHY = {
    "valid": "a good session",
    "text minutes": "minutes given as text, \"45\" (as it comes from the command line)",
    "no note": "a session without a note",
    "stripped": "a subject with spaces around it, \"  Python  \"",
    "40 characters": "a subject of exactly 40 characters",
    "padded 40 characters": "a subject of 40 characters with a space in front (40 once it's stripped)",
    "padded both sides": "a subject of 40 characters with spaces on both sides (40 once it's stripped)",
    "padded 41 characters": "a subject of 41 characters with a space in front (still 41 once it's stripped)",
    "1 minute": "1 minute",
    "600 minutes": "600 minutes",
    "empty subject": "an empty subject, \"\"",
    "only spaces": "a subject of only spaces, \"   \"",
    "41 characters": "a subject of 41 characters",
    "0 minutes": "0 minutes",
    "601 minutes": "601 minutes",
    "minutes not a number": "minutes = \"lots\"",
    "no such day": "day = \"2026-02-30\" (there's no 30 February)",
}

MODEL_PROBE = r'''
import datetime
from pydantic import ValidationError
from studytrack.models import Session
results = {}
for label, kwargs in CASES:
    try:
        s = Session(**kwargs)
        results[label] = {"ok": True, "fields": {k: repr(getattr(s, k, "<missing>"))
                                                  for k in ("subject", "minutes", "day", "note")},
                          "types": {k: type(getattr(s, k, None)).__name__ for k in ("minutes", "day")}}
    except ValidationError as err:
        results[label] = {"ok": False, "validation": True,
                          "fields": sorted({".".join(str(p) for p in e["loc"]) for e in err.errors()})}
    except Exception as err:
        results[label] = {"ok": False, "validation": False, "error": type(err).__name__ + ": " + str(err)}
before = datetime.date.today()
try:
    d = Session(subject="Git", minutes=5).day
    results["default day"] = {"ok": True, "value": repr(d), "today": [repr(before), repr(datetime.date.today())]}
except Exception as err:
    results["default day"] = {"ok": False, "error": type(err).__name__ + ": " + str(err)}
value = results
'''


def model_results() -> dict:
    need_module("models.py", "Task 2", TASK2)
    code = f"CASES = {[(label, kwargs) for label, kwargs, _ in MODEL_CASES]!r}\n" + MODEL_PROBE
    result = get_steps([("model", code)], {"model": f"Making Session objects (from {PKG}.models import Session)"},
                       see=MODEL)
    return result.steps["model"].value


def frozen_default_day() -> tuple[str, str]:
    """(file, line) where models.py asks for today's date when the file loads, or ("", ""):
    `day: date = date.today()`, or a module constant `TODAY = date.today()` used as the default.
    Either way the default is worked out once."""
    parse_file(pkg_dir() / "models.py")
    return date_asked_at_load("models.py")


def check_model() -> None:
    results = model_results()
    for label, kwargs, (want, detail) in MODEL_CASES:
        got = results[label]
        why = MODEL_WHY[label]
        if want == "ok":
            if not got["ok"]:
                if got.get("validation"):
                    fields = ", ".join(got["fields"])
                    hint = ""
                    if label.startswith("padded"):
                        hint = (" The length counts the subject after its spaces are stripped, so "
                                "strip first, then check 1 to 40 characters, both in the field "
                                "validator. Field(min_length=..., max_length=...) runs before the "
                                "validator, and counts the spaces.")
                    fail(f"Session refused {why}, which is fine (it complained about: {fields}). "
                         f"Check the rules in How it fits together.{hint}", see=MODEL)
                fail(f"Session crashed on {why}: {got['error']}", see=MODEL)
            for name, shown in detail.items():
                if got["fields"][name] != shown:
                    hint = ""
                    if name == "subject" and label == "stripped":
                        hint = (" Strip the spaces off the subject in a field validator, as in "
                                "Recap: a Pydantic model: value = value.strip(), then return "
                                "value.")
                    elif name == "day":
                        hint = " Give day the type date, so Pydantic turns \"2026-03-10\" into a date."
                    elif name == "minutes":
                        hint = " Give minutes the type int, so Pydantic turns \"45\" into 45."
                    fail(f"For {why}, Session's {name} is {got['fields'][name]}, but it should be "
                         f"{shown}.{hint}", see=MODEL)
            continue
        if got["ok"]:
            rule = {"subject": "subject: str, with a field validator that strips the spaces, then "
                               "refuses the result unless it's 1 to 40 characters long",
                    "minutes": "minutes: int = Field(ge=1, le=600)",
                    "day": "day: date"}[detail]
            fail(f"Session accepted {why}, but it should refuse it with a ValidationError. "
                 f"The rule: {rule}.", see=MODEL)
        if not got.get("validation"):
            fail(f"For {why}, Session raised {got['error']}, not a ValidationError. In a field "
                 "validator, refuse a value with raise ValueError(\"...\"): Pydantic turns that "
                 "into a ValidationError. Other kinds of error crash the program.", see=MODEL)
        if detail not in got["fields"]:
            fail(f"For {why}, Session's ValidationError is about {', '.join(got['fields'])}, not "
                 f"{detail}. Check the rule on {detail}.", see=MODEL)
    day = results["default day"]
    if not day["ok"]:
        fail(f"Session(subject=\"Git\", minutes=5), with no day, stopped with {day['error']}. "
             "day must default to today: day: date = Field(default_factory=date.today)",
             see=FACTORY)
    if day["value"] not in day["today"]:
        if "method" in day["value"] or "function" in day["value"]:
            fail(f"With no day given, Session's day is {day['value']}: the function itself, not "
                 "a date. Let Pydantic call it for each new session: "
                 "day: date = Field(default_factory=date.today)", see=FACTORY)
        fail(f"With no day given, Session's day is {day['value']}, not today. Write: "
             "day: date = Field(default_factory=date.today)", see=FACTORY)
    frozen_file, frozen_line = frozen_default_day()
    if frozen_file:
        fail(f"In {frozen_file}, {frozen_line}, date.today() runs once, when Python loads the "
             "file, whether it's written in day's default or in a constant like "
             "TODAY = date.today() that the default uses: a program (or a test run) still going "
             "after midnight would date new sessions yesterday. Hand Pydantic the function "
             "instead, and it calls it for each new Session: "
             "day: date = Field(default_factory=date.today)", see=FACTORY)


# ---------------------------------------------------------------- Task 3: the database and the log command


def read_rows(db: Path) -> list[tuple] | None:
    """The sessions in a database file, as (subject, minutes, day, note); None if no table."""
    if not db.is_file():
        return None
    conn = sqlite3.connect(db)
    try:
        cols = [r[1] for r in conn.execute("PRAGMA table_info(sessions)")]
        if not cols:
            return None
        return [tuple(r) for r in conn.execute(
            "SELECT subject, minutes, day, note FROM sessions ORDER BY id")]
    except sqlite3.DatabaseError:
        return None
    finally:
        conn.close()


def table_problem(db: Path, how: str) -> str | None:
    """What's wrong with the sessions table in `db`, as a message, or None."""
    if not db.is_file():
        return f"{how}, there's no database file at all."
    conn = sqlite3.connect(db)
    try:
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        if "sessions" not in tables:
            other = f" (it has: {', '.join(tables)})" if tables else ""
            return (f"{how}, the database has no table called sessions{other}. Use the table "
                    f"from How it fits together:\n{CREATE}")
        cols = [r[1] for r in conn.execute("PRAGMA table_info(sessions)")]
        if cols != COLUMNS:
            return (f"{how}, the sessions table's columns are {', '.join(cols)}, but they should be "
                    f"{', '.join(COLUMNS)}, in that order. Use the table from How it fits "
                    f"together:\n{CREATE}\n(An old study.db keeps its old table: delete the file "
                    "after you change CREATE TABLE.)")
    finally:
        conn.close()
    return None


DB_PROBE = r'''
import sqlite3, datetime
from studytrack.db import connect, add_session
from studytrack.models import Session
conn = connect("functions.db")
kind = type(conn).__name__
add_session(conn, Session(subject="Python", minutes=45, day=datetime.date(2026, 3, 10), note="chapter 3"))
add_session(conn, Session(subject="Rock 'n' roll", minutes=20, day=datetime.date(2026, 3, 9)))
conn2 = connect("functions.db")
value = {"kind": kind, "isconn": isinstance(conn, sqlite3.Connection)}
'''


def check_db_functions() -> None:
    need_module("db.py", "Task 3", TASK3)
    result = get_steps([("db", DB_PROBE)],
                       {"db": f"connect(path) and add_session(conn, session) from {PKG}.db"}, see=SQL)
    got = result.steps["db"].value
    if not got["isconn"]:
        fail(f"connect(path) gave back a {got['kind']}, not the connection itself. End it with "
             "return conn.", see=SQL)
    db = result.folder / "functions.db"
    problem = table_problem(db, "After connect(path)")
    if problem:
        fail(problem, see=SQL)
    rows = read_rows(db)
    want = [("Python", 45, "2026-03-10", "chapter 3"), ("Rock 'n' roll", 20, "2026-03-09", None)]
    if not rows:
        fail("After add_session(conn, session) twice, then connect(path) again, the sessions "
             "table is empty. Two things to check: after the INSERT, call conn.commit() (without "
             "it, the row is lost when the program ends); and connect() must keep what's there: "
             "CREATE TABLE IF NOT EXISTS, never DROP TABLE.", see=SQL)
    if rows != want:
        bad_day = next((r for r in rows if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(r[2]))), None)
        if bad_day:
            fail(f"add_session saved the day as {bad_day[2]!r}. Save it as text in the form "
                 "YYYY-MM-DD: session.day.isoformat()", see=SQL_DATES)
        fail(f"After add_session(conn, ...) twice, the sessions table holds {rows!r}, but it "
             f"should hold {want!r} (subject, minutes, day, note). Check the INSERT's columns "
             "and the order of the values.", see=SQL)
    # connect() again on the same file must not lose anything (CREATE TABLE IF NOT EXISTS)


def log_steps(folder_db: str = "log.db") -> list[tuple[str, str]]:
    return [
        ("full", main_call(["log", "Python", "45", "--day", "2026-03-10", "--note", "read chapter 3"],
                           db=folder_db)),
        ("quote", main_call(["log", "Rock 'n' roll", "20", "--day", "2026-03-09"], db=folder_db)),
        ("plain", main_call(["log", "Git", "30"], db=folder_db)),
        ("padded", main_call(["log", "  Git ", "45", "--day", "2026-03-10"], db="padded.db")),
        ("today", "value = [repr(datetime.date.today())]"),
        ("default_db", "import os\nos.makedirs('here', exist_ok=True)\n"
                       + main_call(["log", "SQL", "15", "--day", "2026-03-08"], db=None, cwd="here")),
    ]


def log_results() -> tuple[dict[str, Ran], Probe]:
    check_task1_files()
    result = get_steps(log_steps(), {"full": "study log Python 45 ..."})
    runs = {label: ran(result.steps[label].value) for label in ("full", "quote", "plain", "padded", "default_db")}
    return runs, result


def at_load(node):
    """Every node under `node` that runs when the file loads: outside every function body
    (default values and decorators included, a lambda's body not)."""
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            if not isinstance(child, ast.Lambda):
                for decorator in child.decorator_list:
                    yield decorator
                    yield from at_load(decorator)
            for default in [*child.args.defaults, *[d for d in child.args.kw_defaults if d]]:
                yield default
                yield from at_load(default)
            continue
        yield child
        yield from at_load(child)


def environ_read_at_load() -> str:
    """Where the package reads the environment when its files load (outside every function
    body, default values and decorators included), like "studytrack/db.py, line 6"; or ''."""
    reads = ("environ", "getenv")
    for path in sorted(pkg_dir().glob("*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
        except (SyntaxError, UnicodeDecodeError):
            continue
        for node in at_load(tree):
            if (isinstance(node, ast.Attribute) and node.attr in reads) \
                    or (isinstance(node, ast.Name) and node.id in reads):
                return f"{REL}/{PKG}/{path.name}, line {node.lineno}"
    return ""


def date_asked_at_load(only: str | None = None) -> tuple[str, str]:
    """(file, line) where a package file asks for today's date when it loads, as
    ("studytrack/db.py", "line 6"), or ("", ""): a module constant `TODAY = date.today()`, a
    default value `today=date.today()`, a class body. Only a call counts:
    `default_factory=date.today` hands over the function and calls nothing yet."""
    for path in sorted(pkg_dir().glob("*.py")):
        if only and path.name != only:
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.name)
        except (SyntaxError, UnicodeDecodeError):
            continue
        for node in at_load(tree):
            if isinstance(node, ast.Call):
                f = node.func
                called = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else ""
                if called in ("today", "now", "utcnow"):
                    return f"{REL}/{PKG}/{path.name}", f"line {node.lineno}"
    return "", ""


def logged_line(minutes: int, subject: str, day: str) -> str:
    return f"Logged {minutes} min of {subject} on {day}."


def check_log() -> None:
    runs, result = log_results()
    today = date_of(result.steps["today"].value[0])
    for label, line in [("full", logged_line(45, "Python", "2026-03-10")),
                        ("quote", logged_line(20, "Rock 'n' roll", "2026-03-09")),
                        ("plain", logged_line(30, "Git", today)),
                        ("padded", logged_line(45, "Git", "2026-03-10"))]:
        r = runs[label]
        explain_main_problem(r)
        if r.code != 0:
            fail(f"`{r.shown}` returned {r.code}, and printed:\n{r.shown_output()}\nIt's a good "
                 "session: save it, print a line saying so, and return 0.", see=TASK3)
        if not r.text:
            fail(f"`{r.shown}` printed nothing. Say what was saved, like: "
                 "Logged 45 min of Python on 2026-03-10.", see=TASK3)
        if r.lines != [line]:
            fail(f"`{r.shown}` printed:\n{r.shown_output()}\nbut it should print exactly one line:"
                 f"\n    {line}\n(\"Logged\", the minutes, \" min of \", the subject, \" on \", the "
                 "day and a full stop, using the session's own values: the subject without the "
                 "spaces around it.)", see=TASK3)
    db = result.folder / "log.db"
    problem = table_problem(db, "After `study log ...` with STUDY_DB set to a file")
    if problem:
        if not db.is_file():
            early = environ_read_at_load()
            if early:
                fail("After `study log Python 45 ...` with STUDY_DB set, there's no database file "
                     f"where STUDY_DB says. {early} reads the environment outside any function. "
                     "STUDY_DB is read when the file loads, so it's read before the command sets "
                     "it, and you always get study.db. Move os.environ.get(...) inside the "
                     "function that opens the database, so it runs each time a command runs.",
                     see=ARGV)
            fail(f"After `study log Python 45 ...` with STUDY_DB set, there's no database file "
                 "where STUDY_DB says. Open the path from os.environ.get(\"STUDY_DB\", "
                 "\"study.db\"), inside the function that runs the command: if it's at the top "
                 "of a file, STUDY_DB is read when the file loads, so move it inside the "
                 "function.", see=ARGV)
        fail(problem, see=SQL)
    rows = read_rows(db) or []
    want = [("Python", 45, "2026-03-10", "read chapter 3"), ("Rock 'n' roll", 20, "2026-03-09", None),
            ("Git", 30, today, None)]
    if len(rows) < 3:
        fail(f"After three `study log` commands into one database, it holds {len(rows)} "
             f"session(s): {rows!r}. Each log adds one row (and must call conn.commit()). Check "
             "that connect() uses CREATE TABLE IF NOT EXISTS, never DROP TABLE.", see=SQL)
    if rows[2][2] != today and rows[2][:2] == ("Git", 30):
        fail(f"`study log Git 30` (with no --day) saved the day as {rows[2][2]!r}, not today "
             f"({today}). With no --day, the day is today.", see=TASK3)
    if rows[0][3] != "read chapter 3" and rows[0][:3] == want[0][:3]:
        fail(f"`study log Python 45 --day 2026-03-10 --note \"read chapter 3\"` saved the note as "
             f"{rows[0][3]!r}. The word after --note is the note.", see=ARGV)
    if rows[:3] != want:
        fail("After these commands:\n  study log Python 45 --day 2026-03-10 --note \"read "
             "chapter 3\"\n  study log \"Rock 'n' roll\" 20 --day 2026-03-09\n  study log Git 30\n"
             f"the sessions table holds {rows!r} (subject, minutes, day, note), but it should "
             f"hold {want!r}.", see=TASK3)
    r = runs["default_db"]
    explain_main_problem(r)
    here = result.folder / "here" / "study.db"
    if not here.is_file() or not read_rows(here):
        fail("With STUDY_DB not set, `study log SQL 15 --day 2026-03-08` didn't save to study.db "
             "in the folder it ran in. Use os.environ.get(\"STUDY_DB\", \"study.db\"): the second "
             "value is what you get when STUDY_DB isn't set.", see=ARGV)
    padded_rows = read_rows(result.folder / "padded.db")
    if padded_rows != [("Git", 45, "2026-03-10", None)]:
        fail("`study log '  Git ' 45 --day 2026-03-10` saved "
             f"{padded_rows!r}, but it should save [('Git', 45, '2026-03-10', None)]: the subject "
             "is saved without the spaces around it. Save the Session's subject, which the model "
             "already stripped.", see=TASK3)


def date_of(text: str) -> str:
    m = re.search(r"date\((\d+), (\d+), (\d+)\)", text)
    return datetime.date(*map(int, m.groups())).isoformat() if m else text


BAD_INPUT = [
    # (argv, the field to mention or None, the description used in messages)
    (["log", "Python", "lots"], ["minutes"], "minutes that aren't a number"),
    (["log", "Python", "0"], ["minutes"], "0 minutes"),
    (["log", "Python", "601"], ["minutes"], "601 minutes"),
    (["log", "   ", "30"], ["subject"], "a subject of only spaces"),
    (["log", "Python", "30", "--day", "2026-02-30"], ["day"], "a day that doesn't exist"),
    (["log", "", "lots"], ["subject", "minutes"], "two problems at once"),
    (["log", "Python", "30", "--day"], [], "--day with no date after it"),
    (["log", "Python", "45", "--note"], [], "--note with no text after it"),
    (["log", "Python", "45", "--days", "3"], [], "an option that doesn't exist, --days"),
    (["log", "Python", "45", "--bogus"], [], "an option that doesn't exist, --bogus"),
    (["log", "Python"], [], "no minutes"),
    (["log"], [], "nothing after log"),
    (["fly"], [], "a command that doesn't exist"),
]


def bad_input_results() -> tuple[list[Ran], Probe]:
    check_task1_files()
    steps = [(f"bad{i}", main_call(argv, db=f"bad{i}.db")) for i, (argv, _, _) in enumerate(BAD_INPUT)]
    result = get_steps(steps, {})
    return [ran(result.steps[f"bad{i}"].value) for i in range(len(BAD_INPUT))], result


def check_bad_input() -> None:
    runs, result = bad_input_results()
    for i, ((argv, fields, why), r) in enumerate(zip(BAD_INPUT, runs)):
        if r.crash and r.crash["type"] in ("ValidationError", "ValueError", "IndexError"):
            explain_main_problem(r)
        if r.crash:
            where = where_in_learner_code(r.crash.get("frames"))
            fail(f"`{r.shown}` ({why}) crashed with {r.crash['type']}: {r.crash['message']}"
                 f"{' (' + where + ')' if where else ''}. Bad input must print a reason a person "
                 "can read, and return 1, never show a traceback.", see=TASK3)
        explain_main_problem(r)
        if r.code != 1:
            option = any(a.startswith("--") for a in argv)
            fail(f"`{r.shown}` ({why}) returned {r.code}. Bad input returns 1, so scripts (and "
                 "the terminal) know it failed. It printed:\n" + r.shown_output()
                 + ("\nAn option the command doesn't know (anything but --day and --note), and an "
                    "option with nothing after it, are bad input too: print an error line, and "
                    "return 1." if option else ""),
                 see=ARGV if option else TASK3)
        if not r.text:
            fail(f"`{r.shown}` ({why}) printed nothing. Tell the user what's wrong.", see=TASK3)
        if "Traceback" in r.text:
            fail(f"`{r.shown}` ({why}) printed a traceback:\n{r.shown_output()}\nCatch the error "
                 "and print a short reason instead.", see=TASK3)
        if fields:
            lines = [ln.strip() for ln in r.text.splitlines() if ln.strip()]
            if len(lines) != len(fields) or not all(ln.startswith("error:") for ln in lines):
                fail(f"`{r.shown}` ({why}) printed:\n{r.shown_output()}\nbut it should print one "
                     f"line per problem ({len(fields)} here), and every line starts with "
                     "\"error:\": f\"error: {where}: {problem['msg']}\"", see=MODEL)
        missing = [f for f in fields if f not in r.text]
        if missing:
            fail(f"`{r.shown}` ({why}) printed:\n{r.shown_output()}\nbut the reason doesn't name "
                 f"{' and '.join(missing)}. Print one line per problem, with its field, the way "
                 "Recap: a Pydantic model does: f\"error: {where}: {problem['msg']}\"", see=MODEL)
        rows = read_rows(result.folder / f"bad{i}.db")
        if rows:
            fail(f"`{r.shown}` ({why}) saved {rows!r} anyway. Check the input first, and only "
                 "open the database once the Session is made.", see=TASK3)


FUTURE_DAYS = [
    # (label, argv, today, db, refused?)
    ("future", ["log", "Python", "30", "--day", "2026-03-11"], "2026-03-10", "future.db", True),
    ("today", ["log", "Python", "30", "--day", "2026-03-10"], "2026-03-10", "today.db", False),
    ("past", ["log", "Python", "30", "--day", "2026-03-09"], "2026-03-10", "past.db", False),
    # "future" is after the today main was given, not after the real date
    ("later_future", ["log", "Python", "30", "--day", "2099-01-03"], "2099-01-02", "later_future.db", True),
    ("later_ok", ["log", "Python", "30", "--day", "2099-01-01"], "2099-01-02", "later_ok.db", False),
]


def check_future_day() -> None:
    check_task1_files()
    steps = [(label, main_call(argv, today=today, db=db)) for label, argv, today, db, _ in FUTURE_DAYS]
    result = get_steps(steps, {})
    for label, argv, today, db, refused in FUTURE_DAYS:
        r = ran(result.steps[label].value)
        explain_main_problem(r)
        day = argv[argv.index("--day") + 1]
        rows = read_rows(result.folder / db)
        if not refused:
            if r.code != 0 or rows != [("Python", 30, day, None)]:
                real = ("" if today == "2026-03-10" else " (Whether a day is in the future depends on "
                        "the today that main was given, not on the real date: compare with "
                        "`today`, never date.today().)")
                fail(f"`{r.shown}`, with today = {today}, printed:\n{r.shown_output()}\n(and returned "
                     f"{r.code}, saving {rows!r}), but {day} is not in the future: today and earlier "
                     f"days are fine. Only a day after today is refused.{real}", see=TASK3)
            continue
        if r.code != 1 or rows:
            fail(f"`{r.shown}`, with today = {today}, returned {r.code} (it saved {rows!r}). {day} is "
                 "after today, so it hasn't happened yet: refuse it. Print an error line, like "
                 f"`error: day: {day} is in the future`, return 1, and save nothing. Compare the day "
                 "with the `today` main was given (not date.today()), so a test can choose it.",
                 see=TASK3)
        lines = [ln.strip() for ln in r.text.splitlines() if ln.strip()]
        if not lines or not all(ln.startswith("error:") for ln in lines) \
                or day not in r.text or "future" not in r.text.lower():
            fail(f"`{r.shown}` printed:\n{r.shown_output()}\nA day after today is refused with a "
                 f"line that starts with \"error:\", names the date and says it's in the future, "
                 f"like: error: day: {day} is in the future", see=TASK3)


# ---------------------------------------------------------------- Tasks 4 and 5: reports


def make_db(path: Path, sessions=SESSIONS) -> None:
    conn = sqlite3.connect(path)
    conn.execute(CREATE)
    conn.executemany("INSERT INTO sessions (subject, minutes, day, note) VALUES (?, ?, ?, NULL)",
                     sessions)
    conn.commit()
    conn.close()


STREAK_CASES = [
    # (days, today, label)
    ([], "2026-03-10", "no sessions at all"),
    (["2026-03-10"], "2026-03-10", "a session today only"),
    (["2026-03-10", "2026-03-09", "2026-03-08", "2026-03-06"], "2026-03-10",
     "sessions today, yesterday and the day before, then a gap"),
    (["2026-03-09", "2026-03-08"], "2026-03-10", "nothing today yet, but yesterday and the day before"),
    (["2026-03-08", "2026-03-07"], "2026-03-10", "nothing today or yesterday"),
    (["2026-03-10", "2026-03-08"], "2026-03-10", "today, then a gap yesterday"),
    (["2026-03-01", "2026-02-28", "2026-02-27"], "2026-03-01", "three days in a row across the end of February"),
]

REPORT_ROWS = [
    ([("Python", 120), ("Git", 45)], "two subjects"),
    ([("Statistics", 5), ("Go", 1000)], "a long subject name and a big number"),
    ([("Art", 15)], "one short subject"),
]


FUNCTIONS_PROBE = r'''
import datetime
from studytrack import reports
D = datetime.date.fromisoformat
out = {"week": repr(reports.week_start(D("2026-03-10"))),
       "week_type": type(reports.week_start(D("2026-03-10"))).__name__}
out["streak"] = []
for days, today, label in STREAK:
    got = reports.streak({D(d) for d in days}, D(today))
    out["streak"].append([label, repr(got), type(got).__name__])
out["report"] = []
for rows, label in REPORT:
    out["report"].append([label, reports.report_lines([tuple(r) for r in rows])])
value = out
'''

DB_READ_PROBE = r'''
import datetime
from studytrack.db import connect, totals, study_days
conn = connect("reads.db")
everything = totals(conn)
week = totals(conn, datetime.date(2026, 3, 4))
days = study_days(conn)
value = {"all": repr(everything), "all_kind": type(everything).__name__,
         "row_kind": type(everything[0]).__name__ if everything else "",
         "week": repr(week),
         "days": repr(days), "days_kind": type(days).__name__,
         "day_kind": type(next(iter(days))).__name__ if days else ""}
'''


def check_report_functions() -> None:
    need_module("reports.py", "Task 4", TASK4)
    data = {"STREAK": [list(c) for c in STREAK_CASES], "REPORT": [[r, label] for r, label in REPORT_ROWS]}
    code = f"STREAK = {data['STREAK']!r}\nREPORT = {data['REPORT']!r}\n" + FUNCTIONS_PROBE
    result = get_steps([("reports", code)], {"reports": f"Calling week_start, streak and report_lines from {PKG}.reports"},
                       see=TASK4)
    got = result.steps["reports"].value
    want_week = repr(datetime.date(2026, 3, 4))
    if got["week"] != want_week:
        hint = (" That's 7 days before: the 7 days ending today are today and the 6 before it."
                if got["week"] == repr(datetime.date(2026, 3, 3)) else "")
        fail(f"week_start(date(2026, 3, 10)) gave back {got['week']}, but the last 7 days, today "
             f"included, start on {want_week}.{hint} Use today - timedelta(days=6).", see=TODAY)
    for (days, today, label), (_, shown, kind) in zip(STREAK_CASES, got["streak"]):
        want = ref_streak({datetime.date.fromisoformat(d) for d in days},
                          datetime.date.fromisoformat(today))
        if kind != "int" or shown != repr(want):
            fail(f"streak(days, today) with {label} (today is {today}) gave back {shown}, but the "
                 f"streak is {want}. Count back day by day from today, or from yesterday when "
                 "there's nothing today yet, and stop at the first day with no session.",
                 see=TODAY)
    for (rows, label), (_, lines) in zip(REPORT_ROWS, got["report"]):
        want = ref_report_lines(rows)
        if lines != want:
            shown = "\n".join(f"    {ln!r}" for ln in lines) if isinstance(lines, list) else f"    {lines!r}"
            fail(f"report_lines({rows!r}) ({label}) gave back:\n{shown}\nbut it should be:\n"
                 + "\n".join(f"    {ln!r}" for ln in want)
                 + "\nThe names are padded to the longest name (or \"Total\", if that's longer), "
                   "then two spaces, then the minutes right-aligned to the width of the total, "
                   "then \" min\". It's a list of lines, without newlines.", see=TABLE)


def check_database_reads() -> None:
    need_module("db.py", "Task 3", TASK3)
    folder = Path(tempfile.mkdtemp(dir=_tmp.name))
    make_db(folder / "reads.db")
    # The read functions run on the checks' own database, in a fresh Python.
    read = probe_in(folder, [("read", DB_READ_PROBE)],
                    {"read": f"totals(conn) and study_days(conn) from {PKG}.db"})
    v = read["read"].value
    if v["all_kind"] != "list" or v["row_kind"] != "tuple":
        fail(f"totals(conn) gave back {v['all']} (a {v['all_kind']} of {v['row_kind'] or 'nothing'}). "
             "It should be a list of (subject, minutes) tuples: turn each row into a tuple, "
             "return [(row[0], row[1]) for row in rows].", see=CONTRACT)
    explain_totals(v["all"], repr(ALL_TOTALS), "totals(conn)", None)
    explain_totals(v["week"], repr(WEEK_TOTALS), "totals(conn, date(2026, 3, 4))", "2026-03-04")
    want_days = repr({datetime.date.fromisoformat(d) for _, _, d in SESSIONS})
    if v["days_kind"] != "set" or v["day_kind"] != "date":
        fail(f"study_days(conn) gave back a {v['days_kind']} of {v['day_kind'] or 'nothing'}. "
             "It should be a set of dates: {date.fromisoformat(row[0]) for row in rows}",
             see=SQL_DATES)
    got_days = eval_dates(v["days"])
    if got_days != {datetime.date.fromisoformat(d) for _, _, d in SESSIONS}:
        fail(f"study_days(conn) gave back {v['days']}, but the days with a session are "
             f"{want_days}. Use SELECT DISTINCT day FROM sessions.", see=SQL)


def eval_dates(text: str) -> set:
    return {datetime.date(*map(int, m)) for m in re.findall(r"date\((\d+), (\d+), (\d+)\)", text)}


def explain_totals(got: str, want: str, call: str, since: str | None) -> None:
    if got == want:
        return
    data = SESSIONS
    if since is None:
        counted = sorted(((s, sum(1 for x, _, _ in data if x == s)) for s in {x for x, _, _ in data}),
                         key=lambda kv: (-kv[1], kv[0]))
        if got == repr(counted) or "1)" in got and "145" not in got:
            fail(f"{call} gave back {got}: it counts sessions, not minutes. Add the minutes up "
                 "with SUM(minutes).", see=SQL)
    expected = ALL_TOTALS if since is None else WEEK_TOTALS
    if got == repr(list(reversed(expected))) or got == repr(sorted(expected, key=lambda kv: (kv[1], kv[0]))):
        fail(f"{call} gave back {got}: smallest first. Biggest first: ORDER BY total DESC.",
             see=SQL)
    if since is None and got == repr([("Python", 145), ("SQL", 45), ("Git", 45), ("Docker", 30)]):
        fail(f"{call} gave back {got}: Git and SQL both have 45 minutes, and ties go in name "
             "order (Git before SQL). Sort by the name too: ORDER BY total DESC, subject",
             see=SQL)
    if since is not None:
        if "Docker" in got:
            fail(f"{call} gave back {got}. It counts the session on 2026-03-03, the day before "
                 "since. Only sessions on that day or later count: WHERE day >= ?", see=SQL_DATES)
        if "SQL" not in got:
            fail(f"{call} gave back {got}. It leaves out the session on 2026-03-04 itself. "
                 "Sessions on that day count too: WHERE day >= ? (not >).", see=SQL_DATES)
    fail(f"{call} gave back {got}, but on the checks' database it should be {want}: minutes "
         "per subject, biggest first, ties in name order"
         + (f", only from {since} on." if since else "."), see=SQL)


def probe_in(folder: Path, steps, what) -> dict[str, Step]:
    """Like probe(), but in an existing folder (one holding a database the checks made)."""
    out = folder / f"probe-{len(list(folder.glob('probe-*')))}.json"
    try:
        subprocess.run([sys.executable, "-c", PROBE, str(out), json.dumps(steps)], cwd=folder,
                       env=env(), stdin=subprocess.DEVNULL, capture_output=True, text=True,
                       timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        fail(f"Your package was still running after {TIMEOUT} seconds, so I stopped it.", see=TRY)
    data = json.loads(out.read_text(encoding="utf-8")) if out.exists() else []
    steps_out = {d["label"]: Step(**d) for d in data}
    for label, _ in steps:
        step = steps_out.get(label)
        if step is None:
            fail(f"Python stopped before {what.get(label, label)} could run.", see=TRY)
        if not step.ok:
            explain_crash(step, what.get(label, label))
    return steps_out


_commands: dict = {}


def command_runs() -> tuple[dict[str, Ran], Path]:
    """The report and streak commands, run on the checks' own databases with today injected."""
    check_task1_files()
    if "runs" not in _commands:
        _commands["runs"] = _command_runs()
    return _commands["runs"]


def _command_runs() -> tuple[dict[str, Ran], Path]:
    folder = Path(tempfile.mkdtemp(dir=_tmp.name))
    make_db(folder / "data.db")
    make_db(folder / "empty.db", [])
    t = CHECK_TODAY.isoformat()
    steps = [
        ("report", main_call(["report"], today=t, db="data.db")),
        ("week", main_call(["report", "--week"], today=t, db="data.db")),
        ("week_empty", main_call(["report", "--week"], today=EMPTY_WEEK_TODAY, db="data.db")),
        ("empty", main_call(["report"], today=t, db="empty.db")),
        ("odd", main_call(["report", "--month"], today=t, db="data.db")),
        ("report_extra", main_call(["report", "weekly"], today=t, db="data.db")),
        ("week_extra", main_call(["report", "--week", "now"], today=t, db="data.db")),
        ("streak_extra", main_call(["streak", "now"], today=t, db="data.db")),
        ("streak", main_call(["streak"], today=t, db="data.db")),
        ("streak_next", main_call(["streak"], today="2026-03-11", db="data.db")),
        ("streak_gone", main_call(["streak"], today="2026-03-12", db="data.db")),
        ("streak_one", main_call(["streak"], today="2026-02-20", db="data.db")),
    ]
    out = probe_in(folder, steps, {})
    return {label: ran(out[label].value) for label, _ in steps}, folder


def check_today_parameter() -> None:
    check_task1_files()
    # Its own probe, apart from command_runs(): Task 3 must never wait on the report and streak
    # commands (Task 5), which a loop that never ends could hang.
    result = get_steps([("log_today", main_call(["log", "Art", "10"], today="2026-01-05", db="log.db"))], {})
    r = ran(result.steps["log_today"].value)
    folder = result.folder
    explain_main_problem(r, see=TASK3)
    rows = read_rows(folder / "log.db") or []
    if not rows or rows[0][2] != "2026-01-05":
        fail(f"main([\"log\", \"Art\", \"10\"], today=date(2026, 1, 5)) saved the session on "
             f"{rows[0][2] if rows else 'nothing'}, not 2026-01-05. With no --day, use the "
             "`today` main was given, not date.today(): if today is None: today = date.today(), "
             "at the top of main, then pass today on.", see=TODAY)
    default = main_today_default()
    if default is not None:
        fail(f"In {REL}/{PKG}/__main__.py, main's `today` parameter has the default {default}. "
             "A default value is worked out once, when Python loads the file, so a program still "
             "running after midnight would keep yesterday. Write def main(argv=None, today=None): "
             "and, inside main, if today is None: today = date.today()", see=TODAY)
    file, line = date_asked_at_load()
    if file:
        fail(f"In {file}, {line}, the date is asked for when Python loads the file (a constant like "
             "TODAY = date.today(), or a default value). It's worked out once, so a program still "
             "running after midnight would keep yesterday. Ask for it inside main: "
             "if today is None: today = date.today()", see=TODAY)


def main_today_default() -> str | None:
    """The text of the default of main's `today` parameter, or None if it's None or has none."""
    tree = parse_file(pkg_dir() / "__main__.py")
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == "main":
            args = node.args
            names = [a.arg for a in [*args.posonlyargs, *args.args]]
            defaults = dict(zip(reversed(names), reversed(args.defaults)))
            defaults.update({a.arg: d for a, d in zip(args.kwonlyargs, args.kw_defaults) if d is not None})
            default = defaults.get("today")
            if default is not None and not (isinstance(default, ast.Constant) and default.value is None):
                return ast.unparse(default)
    return None


def check_report_command() -> None:
    runs, _ = command_runs()
    for label, want, how, today in [
        ("report", ref_report_lines(ALL_TOTALS), "study report", "2026-03-10"),
        ("week", ref_report_lines(WEEK_TOTALS), "study report --week", "2026-03-10"),
        ("week_empty", ["No sessions yet."], "study report --week, when nothing was saved in "
         "the last 7 days (the sessions are all older),", EMPTY_WEEK_TODAY),
        ("empty", ["No sessions yet."], "study report, on an empty database,", "2026-03-10"),
    ]:
        r = runs[label]
        explain_main_problem(r, see=TASK5)
        if r.lines != want or r.code != 0:
            extra = ""
            if label == "week" and r.lines == ref_report_lines(ALL_TOTALS):
                extra = ("\nThat's the report for every day. With --week, pass "
                         "since=week_start(today) to totals().")
            elif label == "week" and any("Docker" in ln for ln in r.lines):
                extra = "\nIt counts 2026-03-03, 7 days before today: that's 8 days."
            if label == "week_empty":
                extra = ("\nDecide \"no sessions\" from the rows you print (the week's), not from "
                         "the whole table.")
            fail(f"{how} with today = {today} printed:\n{r.shown_output()}\n"
                 f"(and returned {r.code}), but it should print, and return 0:\n"
                 + "\n".join("    " + ln for ln in want)
                 + f"{extra}\nThe checks' database holds: "
                 + ", ".join(f"{s} {m} min on {d}" for s, m, d in SESSIONS) + ".", see=TASK5)
    r = runs["odd"]
    explain_main_problem(r, see=TASK5)
    if r.code != 1 or "usage" not in r.text.lower():
        fail(f"`study report --month` printed:\n{r.shown_output()}\nand returned {r.code}. report "
             "only knows --week: anything else prints the usage line and returns 1.", see=TASK5)
    for label, how in [("report_extra", "study report weekly"), ("week_extra", "study report --week now")]:
        r = runs[label]
        explain_main_problem(r, see=TASK5)
        if r.code != 1 or "usage" not in r.text.lower():
            fail(f"`{how}` printed:\n{r.shown_output()}\nand returned {r.code}. Extra words after "
                 "report (or report --week) are a mistake, like an unknown option: print the usage "
                 "line and return 1, and don't print a report.", see=TASK5)


def check_streak_command() -> None:
    runs, _ = command_runs()
    for label, today, n in [("streak", "2026-03-10", 3), ("streak_next", "2026-03-11", 3),
                            ("streak_gone", "2026-03-12", 0), ("streak_one", "2026-02-20", 1)]:
        r = runs[label]
        explain_main_problem(r, see=TASK5)
        want = streak_text(n)
        if r.lines != [want] or r.code != 0:
            why = ""
            if today == "2026-03-11":
                why = (" There's no session on 2026-03-11 yet, so the streak ends yesterday: the "
                       "day isn't over.")
            fail(f"study streak with today = {today} printed:\n{r.shown_output()}\n(and returned "
                 f"{r.code}), but it should print {want!r} and return 0.{why} The checks' "
                 "database has sessions on " + ", ".join(sorted({d for _, _, d in SESSIONS})) + ".",
                 see=TASK5)
    r = runs["streak_extra"]
    explain_main_problem(r, see=TASK5)
    if r.code != 1 or "usage" not in r.text.lower():
        fail(f"`study streak now` printed:\n{r.shown_output()}\nand returned {r.code}. streak takes "
             "no more words: extra words after it are a mistake, like an unknown option. Print the "
             "usage line and return 1, and don't print a streak.", see=TASK5)


# ---------------------------------------------------------------- Task 6: the learner's tests


# name: (file, line in the reference, what it becomes). Each one is a planted bug.
MUTANTS = {
    "keeps_spaces": ("models.py", "        value = value.strip()\n", "        value = value\n"),
    "allows_blank": ("models.py", "not 1 <= len(value)", "not 0 <= len(value)"),
    "allows_long": ("models.py", "<= len(value) <= 40", "<= len(value) <= 400"),
    "counts_the_spaces": ("models.py",
                          "        value = value.strip()\n        if not 1 <= len(value) <= 40:\n"
                          "            raise ValueError(\"subject must be 1 to 40 characters\")\n",
                          "        if not 1 <= len(value) <= 40:\n"
                          "            raise ValueError(\"subject must be 1 to 40 characters\")\n"
                          "        value = value.strip()\n"),
    "refuses_40_characters": ("models.py", "<= len(value) <= 40", "<= len(value) <= 39"),
    "refuses_one_minute": ("models.py", "ge=1, le=600", "ge=2, le=600"),
    "refuses_600_minutes": ("models.py", "ge=1, le=600", "ge=1, le=599"),
    "allows_zero": ("models.py", "ge=1, le=600", "ge=0, le=600"),
    "allows_too_many": ("models.py", "ge=1, le=600", "ge=1, le=6000"),
    "counts_sessions": ("db.py", "SUM(minutes)", "COUNT(*)"),
    "smallest_first": ("db.py", "ORDER BY total DESC, subject", "ORDER BY total, subject"),
    "ties_reversed": ("db.py", "ORDER BY total DESC, subject", "ORDER BY total DESC, subject DESC"),
    "week_eight_days": ("reports.py", "timedelta(days=6)", "timedelta(days=7)"),
    "week_skips_first_day": ("db.py", "day >= ?", "day > ?"),
    # The log command, in __main__.py: only a test that calls main can catch these.
    "log_saves_wrong_minutes": ("__main__.py", '"minutes": words[1],', '"minutes": int(words[1]) - 1,'),
    "log_ignores_day": ("__main__.py", '"day": options.get("day", today),', '"day": today,'),
    "log_returns_0_on_bad_input": ("__main__.py",
                                   "            print(f\"error: {where}: {problem['msg']}\", file=sys.stderr)\n        return 1\n",
                                   "            print(f\"error: {where}: {problem['msg']}\", file=sys.stderr)\n        return 0\n"),
    "streak_needs_today": ("reports.py",
                           "    elif today - timedelta(days=1) in days:\n"
                           "        day = today - timedelta(days=1)\n", ""),
    "streak_ignores_gaps": ("reports.py",
                            "    while day in days:\n        count += 1\n"
                            "        day = day - timedelta(days=1)\n",
                            "    count = len([d for d in days if d <= day])\n"),
    # The report's lines, in reports.py.
    "report_no_total": ("reports.py", "    lines.append(f\"{'Total':<{width}}  {total:>{digits}} min\")\n", ""),
    "report_width_ignores_total": ("reports.py", "    names = [row[0] for row in rows] + [\"Total\"]\n",
                                   "    names = [row[0] for row in rows]\n"),
    "report_minutes_on_the_left": ("reports.py", "{minutes:>{digits}} min", "{minutes:<{digits}} min"),
}

# What slipped through when a mutant survives, and the test that would catch it.
SLIPPED = {
    "keeps_spaces": ("Session keeps the spaces around a subject",
                     "Check that Session(subject=\"  Python \", minutes=30).subject == \"Python\"."),
    "allows_blank": ("Session accepts a subject of only spaces",
                     "Check that Session(subject=\"   \", minutes=30) raises ValidationError "
                     "(with pytest.raises)."),
    "allows_long": ("Session accepts a subject longer than 40 characters",
                    "Check that a subject of 41 characters, \"x\" * 41, raises ValidationError."),
    "allows_zero": ("Session accepts 0 minutes",
                    "Check that minutes=0 raises ValidationError."),
    "allows_too_many": ("Session accepts more than 600 minutes",
                        "Check that minutes=601 raises ValidationError."),
    "counts_the_spaces": ("Session counts the spaces around a subject toward its 40 characters",
                          "Check that \" \" + \"x\" * 40 is accepted: it's 40 characters once the "
                          "spaces are stripped."),
    "refuses_40_characters": ("Session refuses a subject of exactly 40 characters",
                              "Check that \"x\" * 40 is accepted: 40 is allowed."),
    "refuses_one_minute": ("Session refuses 1 minute",
                           "Check that minutes=1 is accepted: 1 is allowed."),
    "refuses_600_minutes": ("Session refuses 600 minutes",
                            "Check that minutes=600 is accepted: 600 is allowed."),
    "counts_sessions": ("totals() counts sessions instead of adding up their minutes",
                        "Save two sessions of the same subject with different minutes, and check "
                        "totals(conn) adds them up."),
    "smallest_first": ("totals() lists the smallest total first",
                       "Save subjects with different totals, and check the biggest comes first."),
    "ties_reversed": ("totals() puts subjects with the same total in reverse name order",
                      "Give two subjects the same total, such as Git 45 and SQL 45, and check Git "
                      "comes before SQL."),
    "week_eight_days": ("week_start() goes back 7 days, so a \"week\" is 8 days long",
                        "Check that week_start(date(2026, 3, 10)) == date(2026, 3, 4)."),
    "week_skips_first_day": ("totals(conn, since) leaves out the sessions on the `since` day itself",
                             "Save a session on the `since` day, and check totals(conn, since) "
                             "counts it."),
    "log_saves_wrong_minutes": ("study log saves the wrong number of minutes",
                                "Call main([\"log\", \"Python\", \"45\"], today=date(2026, 3, 10)) with "
                                "STUDY_DB set to a file in tmp_path (the db fixture does it, or "
                                "monkeypatch.setenv). Then check what was saved: "
                                "totals(connect(that file)) == [(\"Python\", 45)]."),
    "log_ignores_day": ("study log ignores --day and saves the session on today's date",
                        "Call main([\"log\", \"Python\", \"45\", \"--day\", \"2026-03-01\"], "
                        "today=date(2026, 3, 10)), then check the session was saved on 1 March: "
                        "study_days(conn) == {date(2026, 3, 1)}."),
    "log_returns_0_on_bad_input": ("study log returns 0 when the input is bad",
                                   "Call main([\"log\", \"Python\", \"0\"], today=date(2026, 3, 10)) and "
                                   "check it returns 1."),
    "streak_needs_today": ("streak() is 0 when there's no session today yet, even after a run of "
                           "days up to yesterday",
                           "Check a streak where the last session was yesterday: "
                           "streak({date(2026, 3, 9), date(2026, 3, 8)}, date(2026, 3, 10)) == 2."),
    "streak_ignores_gaps": ("streak() counts every past day with a session, even across a gap",
                            "Check a streak with a missing day in it: the streak stops at the gap."),
    "report_no_total": ("report_lines() leaves out the Total line",
                        "Check that report_lines([(\"Python\", 120), (\"Git\", 45)]) ends with "
                        "\"Total   165 min\": the whole list of lines is what to compare."),
    "report_width_ignores_total": ("report_lines() pads the names to the longest subject, without "
                                   "counting the word Total",
                                   "Check a report where every subject is shorter than Total: "
                                   "report_lines([(\"Go\", 5)]) == [\"Go     5 min\", \"Total  5 min\"]."),
    "report_minutes_on_the_left": ("report_lines() pads the minutes on the right, so the numbers "
                                   "don't line up on their last digit",
                                   "Check a report with a short number and a long one, like 45 and "
                                   "120: the 45 has a space in front, to line up with the 120."),
}

GROUPS = {
    "validation": ["keeps_spaces", "allows_blank", "allows_long", "allows_zero", "allows_too_many",
                   "counts_the_spaces", "refuses_40_characters", "refuses_one_minute",
                   "refuses_600_minutes"],
    "totals": ["counts_sessions", "smallest_first", "ties_reversed"],
    "week": ["week_eight_days", "week_skips_first_day"],
    "streak": ["streak_needs_today", "streak_ignores_gaps"],
    "report": ["report_no_total", "report_width_ignores_total", "report_minutes_on_the_left"],
    "log":["log_saves_wrong_minutes", "log_ignores_day", "log_returns_0_on_bad_input"],
}

TESTS = "tests"
TESTS_REL = f"{REL}/{TESTS}"


STDERR_PRINT = re.compile(r"^( *print\(.*), file=sys\.stderr\)$", re.MULTILINE)


def route(files: dict[str, str], stream: str) -> dict[str, str]:
    """The package's files with the error and usage lines on the stream a test reads.

    The reference prints them to stderr, as the lesson teaches (`print(..., file=sys.stderr)`).
    Work that printed them to stdout, and tests that read `.out`, was released first, so the
    checks run the learner's tests on both: stream "err" is the reference as it is, "out" prints
    the same lines to stdout. Only the `, file=sys.stderr` goes."""
    if stream == "out":
        files = {**files, "__main__.py": STDERR_PRINT.sub(r"\1)", files["__main__.py"])}
    return files


def reference_files(stream: str = "err") -> dict[str, str]:
    files = {p.name: p.read_text(encoding="utf-8") for p in sorted(REFERENCE.glob("*.py"))}
    return route(files, stream)


def mutant_files(name: str, stream: str = "err") -> dict[str, str]:
    file, old, new = MUTANTS[name]
    files = reference_files()  # the planted bug first, then the stream
    assert files[file].count(old) == 1, f"expected exactly one {old!r} in {file}"
    files[file] = files[file].replace(old, new)
    return route(files, stream)


@dataclass
class Case:
    name: str
    outcome: str  # passed | failed | error | skipped
    message: str = ""
    details: str = ""
    classname: str = ""
    file: str = ""

    @property
    def load_error(self) -> bool:
        return self.outcome == "error" and (self.message == "collection failure" or not self.classname)


@dataclass
class Run:
    code: int | None
    cases: list[Case] = field(default_factory=list)
    output: str = ""

    @property
    def green(self) -> bool:
        return self.code == 0

    @property
    def caught(self) -> bool:
        return self.code == 1 and any(c.outcome in ("failed", "error") and not c.load_error
                                      for c in self.cases)

    @property
    def load_failed(self) -> bool:
        return self.code == 2 or any(c.load_error for c in self.cases)


def read_report(path: Path) -> list[Case]:
    if not path.exists():
        return []
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError:
        return []
    cases = []
    for tc in root.iter("testcase"):
        outcome, message, details = "passed", "", ""
        for tag in ("failure", "error", "skipped"):
            el = tc.find(tag)
            if el is not None:
                outcome = {"failure": "failed"}.get(tag, tag)
                message = el.get("message", "")
                details = el.text or ""
                break
        cases.append(Case(tc.get("name", ""), outcome, message, details, tc.get("classname", ""),
                          tc.get("file", "")))
    return cases


def _runner_env() -> dict:
    e = {k: v for k, v in os.environ.items()
         if not k.startswith(("COURSE_", "PYTEST_", "STUDY_")) and k != "PYTHONPATH"}
    e.update(PYTHONDONTWRITEBYTECODE="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONSAFEPATH="1",
             NO_COLOR="1")
    return e


COPY_IGNORE = shutil.ignore_patterns("__pycache__", ".pytest_cache", "*.db", ".venv", "venv",
                                     "dist", "build", "*.egg-info")


def _prepare(root: Path, name: str, package: dict[str, str] | None) -> Path:
    """A folder with a copy of the learner's tests and `package` as studytrack (None: theirs)."""
    d = root / name
    d.mkdir()
    shutil.copytree(work_dir() / TESTS, d / TESTS, ignore=COPY_IGNORE)
    if package is None:
        shutil.copytree(pkg_dir(), d / PKG, ignore=COPY_IGNORE)
    else:
        (d / PKG).mkdir()
        for filename, text in package.items():
            (d / PKG / filename).write_text(text, encoding="utf-8")
    (d / "pytest.ini").write_text("[pytest]\n")
    return d


def run_all(versions: dict[str, dict | None], stop_at_first: bool) -> dict[str, Run]:
    with tempfile.TemporaryDirectory() as tmp:
        dirs = {name: _prepare(Path(tmp), name, pkg) for name, pkg in versions.items()}
        cmd = [sys.executable, str(RUNNER), "1" if stop_at_first else "0",
               *(str(d) for d in dirs.values())]
        output = ""
        try:
            proc = subprocess.run(cmd, cwd=tmp, env=_runner_env(), stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True,
                                  timeout=RUN_TIMEOUT)
            output = proc.stdout
        except subprocess.TimeoutExpired:
            pass
        runs = {}
        for name, d in dirs.items():
            code = d / "exitcode"
            runs[name] = (Run(int(code.read_text()), read_report(d / "report.xml"), output)
                          if code.exists() else Run(None))
        return runs


_first: dict[str, Run] | None = None
_mutants: dict[str, dict[str, Run]] = {}


def first_runs() -> dict[str, Run]:
    """The learner's tests on their own code ("yours"), and on the correct reference, whose error
    and usage lines go to stderr ("correct") or to stdout ("correct_out"): see `route`."""
    global _first
    if _first is None:
        _first = run_all({"yours": None, "correct": reference_files(),
                          "correct_out": reference_files("out")}, stop_at_first=False)
    return _first


def correct_stream() -> str:
    """The stream ("err" or "out") the checks' correct studytrack prints errors to, so that the
    learner's tests pass on it: stderr, unless only stdout makes them pass."""
    runs = first_runs()
    return "out" if not runs["correct"].green and runs["correct_out"].green else "err"


def mutant_run(name: str) -> Run:
    stream = correct_stream()
    if stream not in _mutants:
        _mutants[stream] = run_all({n: mutant_files(n, stream) for n in MUTANTS}, stop_at_first=True)
    return _mutants[stream][name]


def find_test_files(folder: Path) -> list[Path]:
    """The files pytest reads by default: test_*.py and *_test.py."""
    return sorted(set(folder.glob("test_*.py")) | set(folder.glob("*_test.py")))


def test_files() -> list[Path]:
    folder = work_dir() / TESTS
    if not folder.is_dir():
        for other in ("test", "Tests"):
            if (work_dir() / other).is_dir() and find_test_files(work_dir() / other):
                fail(f"Your tests are in {REL}/{other}, but the folder is called {TESTS}: rename it "
                     f"to {TESTS_REL}.", see=TASK6)
        loose = find_test_files(work_dir()) + find_test_files(pkg_dir())
        if loose:
            fail(f"I found {rel(loose[0])}, but tests go in their own folder, {TESTS_REL}, next to "
                 f"the {PKG} folder. Move it there.", see=TASK6)
        fail(f"There's no {TESTS_REL} folder yet. Make it, with a file test_studytrack.py in it, "
             "as Task 6 shows.", see=TASK6)
    files = find_test_files(folder)
    if not files:
        others = [p.name for p in folder.glob("*.py") if p.name != "conftest.py"]
        if others:
            fail(f"pytest only reads files whose names start with test_ (or end with _test.py), and "
                 f"{TESTS_REL} has {', '.join(others)}. Rename it: test_studytrack.py.", see=TESTING)
        fail(f"{TESTS_REL} has no test files yet. Make test_studytrack.py in it.", see=TASK6)
    return files


SKIP_NAMES = {"skip", "skipif", "xfail", "importorskip"}


def skip_marks(tree: ast.Module) -> list[tuple[int, str]]:
    """(line, name) of each pytest skip, skipif, xfail or importorskip in the code (not in
    comments or strings): pytest.skip, pytest.mark.skipif, mark.xfail, from pytest import skip."""
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr in SKIP_NAMES:
            base = node.value
            if (isinstance(base, ast.Name) and base.id in ("pytest", "mark")) \
                    or (isinstance(base, ast.Attribute) and base.attr == "mark"):
                found.append((node.lineno, node.attr))
        elif isinstance(node, ast.ImportFrom) and node.module in ("pytest", "_pytest.mark"):
            found.extend((node.lineno, a.name) for a in node.names if a.name in SKIP_NAMES)
    return sorted(found)


def skip_message(path: Path, line: int, name: str) -> str:
    where = f"{rel(path)}, line {line}"
    if name == "xfail":
        return (f"{where}, marks a test xfail (\"expected to fail\"). pytest then counts the test as "
                "fine even when it fails, so it can't catch a bug. Remove the xfail: a test that "
                "fails is telling you something.")
    if name == "skipif":
        return (f"{where}, uses skipif. The checks run your tests on many versions of studytrack, and "
                "a test that can switch itself off on some of them can't catch a bug there. Remove "
                "the skipif, so every test always runs.")
    return (f"{where}, skips tests (pytest.{name}). A skipped test never runs, so it can't catch a "
            "bug. Remove the skip, or mend the test.")


def preflight() -> None:
    check_task1_files()
    found = 0
    # conftest.py holds fixtures, not tests, but a skip inside one would switch tests off too, and
    # its imports run on every version of studytrack, so it's read the same way.
    conftest = work_dir() / TESTS / "conftest.py"
    for path in [*test_files(), *([conftest] if conftest.is_file() else [])]:
        tree = parse_file(path)
        tests = [n for n in ast.walk(tree)
                 if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test")]
        if path != conftest:
            found += len(tests)
        marks = skip_marks(tree)
        if marks:
            fail(skip_message(path, *marks[0]), see=PROMISES)
        for imp in ast.walk(tree):
            if isinstance(imp, ast.ImportFrom) and imp.level == 0 and imp.module \
                    and imp.module.split(".")[0] in ("models", "db", "reports", "__main__"):
                fail(f"{rel(path)}, line {imp.lineno}, imports from {imp.module}. Import from the "
                     f"package: from {PKG}.{imp.module} import ...", see=PROMISES)
    if not found:
        fail(f"{TESTS_REL} has no tests yet. A test is a function whose name starts with test_.",
             see=TESTING)


def last_error_line(text: str) -> str:
    lines = [ln[1:].strip() for ln in text.splitlines() if ln.startswith("E ")]
    lines = [ln for ln in lines if ln]
    return lines[-1] if lines else text.strip().splitlines()[-1] if text.strip() else ""


def explain_load_error(run: Run, on: str) -> None:
    text = "\n".join(c.details for c in run.cases if c.outcome == "error") or run.output
    line = last_error_line(text)
    m = re.search(r"cannot import name '(\w+)' from '([\w.]+)'", line)
    if m and on == "correct":
        fail(f"Your tests import {m.group(1)} from {m.group(2)}, which the brief doesn't promise, "
             "so they can't run against another correct studytrack. Test only the names in How it "
             "fits together.", see=PROMISES)
    fail(f"pytest couldn't load your tests{' on ' + on if on != 'yours' else ''}: {line}\nRun "
         f"them yourself, from the course folder: uv run pytest {TESTS_REL}", see=TESTING)


def check_tests_pass_on_your_code() -> None:
    preflight()
    run = first_runs()["yours"]
    if run.code is None:
        fail(f"Your tests were still running after {RUN_TIMEOUT} seconds, so I stopped them. Is "
             "a test waiting for input, or stuck in a loop?", see=TESTING)
    if run.code == 5:
        fail(f"pytest found no tests in {TESTS_REL}. Test functions need names starting with "
             "test_, in files whose names start with test_.", see=TESTING)
    if run.load_failed and not any(c.outcome in ("passed", "failed") for c in run.cases):
        explain_load_error(run, "yours")
    wrong = [c for c in run.cases if c.outcome in ("failed", "error")]
    for c in wrong:
        lost = re.search(r"fixture '(\w+)' not found", c.message + c.details)
        if lost:
            fail(f"{c.name} asks for a fixture called {lost.group(1)}, but pytest can't find one. A "
                 f"fixture you write yourself goes in {TESTS_REL}/conftest.py, next to your tests, "
                 f"with @pytest.fixture directly above its def. The name in the test's brackets "
                 f"must match the def's name exactly.", see=MAIN_TESTS)
    if wrong:
        lines = "\n".join(f"  {c.name}: {(c.message.splitlines() or [last_error_line(c.details)])[0]}"
                          for c in wrong[:4])
        fail(f"Some of your tests fail on your own code:\n{lines}\nEither the test or the code is "
             "wrong: work it out by hand from the brief. Run them yourself, from the course "
             f"folder: uv run pytest {TESTS_REL}", see=TESTING)
    expect(any(c.outcome == "passed" for c in run.cases),
           "None of your tests ran: they were all skipped. Remove any skip marks.", see=TESTING)


def check_tests_pass_on_a_correct_studytrack() -> None:
    check_tests_pass_on_your_code()
    runs = first_runs()
    run = runs["correct"]
    if run.code is None:
        fail(f"Your tests were still running after {RUN_TIMEOUT} seconds on the checks' own "
             "studytrack, so I stopped them.", see=TESTING)
    if run.green or runs["correct_out"].green:
        return  # (the checks' studytrack prints its error and usage lines where your tests read them)
    if run.load_failed and not any(c.outcome in ("passed", "failed") for c in run.cases):
        explain_load_error(run, "correct")
    other = runs["correct_out"]
    if other.code is not None and len([c for c in other.cases if c.outcome in ("failed", "error")]) \
            < len([c for c in run.cases if c.outcome in ("failed", "error")]):
        run = other  # show the one that gets closest
    wrong = [c for c in run.cases if c.outcome in ("failed", "error")]
    if wrong:
        lines = []
        for c in wrong[:4]:
            msg = (c.message.splitlines() or [last_error_line(c.details)])[0]
            m = re.search(r"cannot import name '(\w+)'|has no attribute '(\w+)'", c.message + c.details)
            if m:
                msg += f" (the brief doesn't promise {m.group(1) or m.group(2)})"
            lines.append(f"  {c.name}: {msg}")
        fail("These tests pass on your code but fail on the checks' own, correct studytrack:\n"
             + "\n".join(lines) + "\nThe checks run your tests against other versions of the "
             "package, so a test may only rely on what the brief promises: the names, "
             "parameters and results in How it fits together, the report's exact lines, and "
             "the streak rules. Is it testing a detail of your own code, like a helper function "
             "or an error message's wording? Or does it read `capsys.readouterr().out` or `.err`: "
             "which one? An error or usage line is read from the stream it was printed to, "
             "`.err` for print(..., file=sys.stderr) and `.out` for a plain print(), the same "
             "one for every error and usage line (the checks try both, but not a mix).",
             see=PROMISES)


def check_catches(group: str) -> None:
    check_tests_pass_on_a_correct_studytrack()
    missed = []
    for name in GROUPS[group]:
        run = mutant_run(name)
        if run.code is None:
            fail(f"Your tests took longer than {RUN_TIMEOUT} seconds on a version of studytrack "
                 "with a planted bug, and were stopped. If the computer is busy, check again.",
                 see=TESTING)
        if run.caught:
            continue
        missed.append(name)
    if not missed:
        return
    lines = "\n".join(f"- {SLIPPED[n][0]}. {SLIPPED[n][1]}" for n in missed)
    fail(f"Your tests still pass on {'a version' if len(missed) == 1 else 'versions'} of "
         f"studytrack with a planted bug, so they wouldn't notice {'it' if len(missed) == 1 else 'them'}:\n"
         f"{lines}", see=MAIN_TESTS if group == "log" else TASK6)
