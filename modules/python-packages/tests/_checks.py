"""Shared helpers for this module's task checks (not a test file itself).

The learner's code is never imported into the checker. A package that prints, waits for input,
loops or crashes while loading would take the checker down with it, and Python only loads a
module once, so an edited file could be missed. Instead every check runs a fresh Python in a
subprocess, with only work/python-packages on its path: the way `python -m reportcard` sees it.

- `probe(steps)` runs small snippets in one fresh interpreter, stopping at the first error, and
  reports what each printed, gave back or raised. Results are written to a file, not printed,
  because "it printed something while importing" is itself one of the mistakes it detects.
- `run_command(args)` runs `python -m reportcard ...` in a temporary folder.
- Before anything is run, the files are read with `ast`, so mistakes that would happen to work
  (an import of a leftover file, say) are still explained.
"""

from __future__ import annotations

import ast
import csv
import difflib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from course.testing import FriendlyFailure, expect, fail, slug, work_dir

PKG = "reportcard"
TIMEOUT = 15  # seconds for one fresh Python; generous because CI machines can be slow

# Lesson anchors
MODULES = "lesson.md#what-a-module-is"
TWO_WAYS = "lesson.md#two-ways-to-import"
WHERE = "lesson.md#where-python-looks-for-modules"
RUN_OR_IMPORT = "lesson.md#running-a-file-or-importing-it"
PACKAGES = "lesson.md#packages-a-folder-of-modules"
INSIDE = "lesson.md#imports-inside-a-package"
RUNNING = "lesson.md#running-a-package"
MAIN = "lesson.md#a-main-function"
PYPROJECT = "lesson.md#pyprojecttoml"
ENTRY = "lesson.md#commands-entry-points"
NOT_FOUND = "lesson.md#modulenotfounderror"
CIRCULAR = "lesson.md#circular-imports"
NO_PARENT = "lesson.md#no-known-parent-package"
FUNCTIONS = "lesson.md#functions"
TRY = "lesson.md#try-your-function"
READING = "lesson.md#reading-an-error"
PROJECT = "lesson.md#your-project"
TASK1 = "lesson.md#task-1-move-initials-into-its-own-module"
TASK2 = "lesson.md#task-2-turn-the-tools-into-a-package"
TASK3 = "lesson.md#task-3-print-the-report-with-python--m"
TASK4 = "lesson.md#task-4-handle-a-missing-file-name"
TASK5 = "lesson.md#task-5-describe-the-project-in-pyprojecttoml"
TASK6 = "lesson.md#task-6-test-your-package"

# Files and folders that tools make, which never count as the learner's work.
CLUTTER = {"__pycache__", ".pytest_cache", ".venv", "venv", ".ruff_cache", ".mypy_cache",
           "uv.lock", "quiz.yaml", ".DS_Store", "build", "dist", ".python-version"}

# The package's modules: file name -> the function it defines.
HOMES = {"names.py": "initials", "grades.py": "grade", "report.py": "report_line"}
SIBLINGS = {name.removesuffix(".py") for name in HOMES}


# ---------------------------------------------------------------- the right answers


def ref_initials(name):
    return "".join(part[0].upper() + "." for part in name.split())


def ref_grade(score):
    for limit, letter in ((90, "A"), (80, "B"), (70, "C"), (60, "D")):
        if score >= limit:
            return letter
    return "F"


def ref_report_line(name, score):
    return f"{name} ({ref_initials(name)}): {score}, grade {ref_grade(score)}"


NAMES = ["Grace Hopper", "katherine coleman johnson", "Ada"]
SCORES = [100, 90, 89, 80, 79, 70, 69, 60, 59, 0]
LINES = [("Grace Hopper", 85), ("Alan Turing", 59), ("Katherine Coleman Johnson", 90)]

# The checker's own CSV file, so a hard-coded "scores.csv" can't pass.
CHECK_ROWS = [("Grace Hopper", 85), ("Katherine Coleman Johnson", 90), ("Alan Turing", 59),
              ("Margaret Hamilton", 100), ("Charles Babbage", 64)]
CHECK_CSV = "marks.csv"


def expected_report(rows=CHECK_ROWS):
    return [ref_report_line(name, score) for name, score in rows]


def csv_text(rows=CHECK_ROWS):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["name", "score"])
    writer.writerows(rows)
    return out.getvalue()


def sample_report():
    """The report for the starter's scores.csv: what a hard-coded file name prints."""
    path = work_dir() / "scores.csv"
    if not path.is_file():
        return None
    with open(path, newline="", encoding="utf-8") as f:
        return [ref_report_line(r["name"], int(r["score"])) for r in csv.DictReader(f)]


# ---------------------------------------------------------------- files and names


def rel(path: Path) -> str:
    """A path the way the learner sees it: work/python-packages/reportcard/names.py."""
    try:
        inner = path.relative_to(work_dir()).as_posix()
    except ValueError:
        return str(path)
    return f"work/{slug()}/{inner}"


def listing(folder: Path) -> list[str]:
    """What's in a folder, without the clutter tools leave behind."""
    if not folder.is_dir():
        return []
    return sorted(p.name for p in folder.iterdir()
                  if p.name not in CLUTTER and not p.name.endswith(".egg-info"))


def squash(name: str) -> str:
    """A name with the details beginners get wrong removed: case, underscores, spaces, .txt."""
    name = name.lower().removesuffix(".txt").removesuffix(".py")
    return re.sub(r"[\s_\-.]", "", name)


def lookalike(name: str, found: list[str], taken=()) -> str | None:
    """A file or folder in `found` that's probably a misspelling of `name`."""
    others = [f for f in found if f != name and f not in taken]
    for f in others:
        if squash(f) == squash(name):
            return f
    close = difflib.get_close_matches(name.lower(), [f.lower() for f in others], n=1, cutoff=0.8)
    if close:
        return next(f for f in others if f.lower() == close[0])
    return None


def need_file(folder: Path, name: str, why: str, see: str, taken=()) -> Path:
    """folder/name must be a file. Explain a misspelling or a missing file."""
    path = folder / name
    if path.is_file():
        return path
    if path.is_dir():
        fail(f"{rel(path)} is a folder, but it should be a file. Delete the folder and make a "
             f"file called {name}.", see=see)
    found = listing(folder)
    near = lookalike(name, found, taken)
    if near:
        fail(f"I can't find {rel(path)}, but there's {rel(folder / near)}. Rename it to exactly "
             f"{name}: Python finds a module by its exact file name, so {near} isn't the module "
             f"{name.removesuffix('.py')}.", see=see)
    fail(f"I can't find {rel(path)}. {why}", see=see)


def parse(path: Path) -> ast.Module:
    """A learner's file, parsed, with a friendly message if Python can't read it."""
    try:
        # utf-8-sig: an editor may save a hidden byte-order mark first. Python itself accepts it.
        return ast.parse(path.read_text(encoding="utf-8-sig"), filename=path.name)
    except IndentationError as exc:
        fail(f"Python couldn't read {rel(path)}: the indentation is wrong on line {exc.lineno} "
             f"({exc.msg}). When you move a function, its def line goes at the very left edge "
             "and its body stays indented by exactly 4 spaces.", see=FUNCTIONS)
    except SyntaxError as exc:
        fail(f"Python couldn't read {rel(path)}: there's a syntax error on line {exc.lineno} "
             f"({exc.msg}). Look for a missing colon, bracket or quote on or just before that "
             "line, or a piece of a function left behind when you moved it.", see=READING)
    except UnicodeDecodeError:
        fail(f"{rel(path)} isn't saved as UTF-8 text. Save it again from the editor.", see=READING)


def defined(tree: ast.Module) -> list[str]:
    """Functions defined at the file's left edge."""
    return [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]


def defined_anywhere(tree: ast.Module) -> list[str]:
    return [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]


@dataclass
class Import:
    line: int
    module: str      # "report_tools", "names", "reportcard.grades", "" for `from . import x`
    level: int       # number of leading dots
    names: list[str]
    text: str        # the line as written


def imports(path: Path, tree: ast.Module) -> list[Import]:
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found.append(Import(node.lineno, alias.name, 0, [], lines[node.lineno - 1].strip()))
        elif isinstance(node, ast.ImportFrom):
            found.append(Import(node.lineno, node.module or "", node.level,
                                [a.name for a in node.names], lines[node.lineno - 1].strip()))
    return found


def top_level_calls(tree: ast.Module) -> list[ast.stmt]:
    """Statements at the left edge that do something when the file is imported (not a def,
    class, import, constant, docstring or `if __name__ == ...` block)."""
    doing = []
    for node in tree.body:
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            doing.append(node)
    return doing


def main_guard(tree: ast.Module) -> ast.If | None:
    """The `if __name__ == ...:` block at the left edge, written right or not."""
    for node in tree.body:
        if isinstance(node, ast.If) and "__name__" in ast.unparse(node.test):
            return node
        if isinstance(node, ast.If) and re.search(r"\bname\b", ast.unparse(node.test)):
            return node
    return None


def guard_problem(tree: ast.Module) -> str | None:
    """What's wrong with the `if __name__ == "__main__":` line, if anything."""
    guard = main_guard(tree)
    if guard is None:
        return None
    test = guard.test
    if (isinstance(test, ast.Compare) and isinstance(test.left, ast.Name)
            and test.left.id == "__name__" and len(test.comparators) == 1
            and isinstance(test.comparators[0], ast.Constant)
            and test.comparators[0].value == "__main__"
            and isinstance(test.ops[0], ast.Eq)):
        return None
    return (f"The line `if {ast.unparse(test)}:` never matches. Write it exactly like this: "
            "if __name__ == \"__main__\": (two underscores on each side of both, quotes around "
            "\"__main__\" only).")


# ---------------------------------------------------------------- running the learner's code


def env(path_dirs=None) -> dict:
    """A clean environment: only work/python-packages on the path, nothing from the checker."""
    e = {k: v for k, v in os.environ.items()
         if not k.startswith(("COURSE_", "PYTEST_", "PYTHON", "VIRTUAL_ENV"))}
    dirs = path_dirs if path_dirs is not None else [work_dir()]
    e.update(PYTHONPATH=os.pathsep.join(str(d) for d in dirs), PYTHONDONTWRITEBYTECODE="1",
             PYTHONSAFEPATH="1", PYTHONIOENCODING="utf-8", PYTHONUTF8="1", NO_COLOR="1")
    return e


PROBE = r'''
import contextlib, io, json, sys, traceback
out_path, steps = sys.argv[1], json.loads(sys.argv[2])
sys.argv = ["probe"]
ns = {}
results = []
for label, code in steps:
    buf = io.StringIO()
    ns["value"] = None
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            exec(code, ns)
    except BaseException as exc:
        frames = [[f.filename, f.lineno, f.name, f.line or ""]
                  for f in traceback.extract_tb(exc.__traceback__)]
        results.append({"label": label, "ok": False, "printed": buf.getvalue(),
                        "type": type(exc).__name__, "message": str(exc),
                        "name": getattr(exc, "name", None) if isinstance(exc, ImportError) else None,
                        "code": exc.code if isinstance(exc, SystemExit) else None,
                        "frames": frames})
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
    code: object = None
    frames: list = field(default_factory=list)

    @property
    def error(self) -> str:
        return f"{self.type}: {self.message}" if self.message else self.type

    def where(self) -> str:
        """The learner's file and line the error came from (the innermost one), or ''."""
        root = work_dir().resolve()
        for filename, line, _func, text in reversed(self.frames):
            try:
                inner = Path(filename).resolve().relative_to(root)
            except (OSError, ValueError):
                continue
            return f"{rel(work_dir() / inner)}, line {line}" + (f": {text}" if text else "")
        return ""


_probes: dict[str, dict[str, Step]] = {}


def probe(steps: list[tuple[str, str]], path_dirs=None, what="your package") -> dict[str, Step]:
    """Run each (label, code) in one fresh Python, in a temporary folder, stopping at the first
    error. Code sets `value` to report something back. Steps not reached are missing."""
    key = json.dumps([steps, [str(d) for d in path_dirs or []]])
    if key in _probes:
        return _probes[key]
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / CHECK_CSV).write_text(csv_text(), encoding="utf-8")
        out = Path(tmp) / "probe.json"
        try:
            subprocess.run([sys.executable, "-c", PROBE, str(out), json.dumps(steps)], cwd=tmp,
                           env=env(path_dirs), stdin=subprocess.DEVNULL, capture_output=True,
                           text=True, timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            fail(f"Loading {what} took more than {TIMEOUT} seconds, so I stopped it. Is there "
                 "an input() or a loop that never ends at the left edge of a file? Code that "
                 "runs something belongs inside a function.", see=RUN_OR_IMPORT)
        if not out.exists():
            fail(f"Python stopped before it could even load {what}. Try it yourself (see Try "
                 "your function) and read the error from the bottom up.", see=TRY)
        data = json.loads(out.read_text(encoding="utf-8"))
    results = {d["label"]: Step(**d) for d in data}
    _probes[key] = results
    return results


@dataclass
class Command:
    args: list[str]
    code: int
    out: str
    err: str

    @property
    def shown(self) -> str:
        return " ".join(["python -m reportcard", *self.args])

    @property
    def both(self) -> str:
        return self.out + self.err

    @property
    def lines(self) -> list[str]:
        return [ln.rstrip() for ln in self.out.splitlines() if ln.strip()]

    @property
    def raw_lines(self) -> list[str]:
        """Every line printed, exactly: blank lines and spaces at the end included."""
        return self.out.splitlines()

    @property
    def crashed(self) -> bool:
        return "Traceback (most recent call last)" in self.err

    def last_error(self) -> str:
        """The last line of a traceback: what went wrong."""
        lines = [ln for ln in self.err.strip().splitlines() if ln.strip()]
        return lines[-1].strip() if lines else ""


_commands: dict[tuple, Command] = {}


def run_command(*args: str, files: dict[str, str] | None = None) -> Command:
    """`python -m reportcard <args>` in a temporary folder that holds the checker's CSV file
    (and any other files given as {name: text})."""
    key = (args, tuple(sorted((files or {}).items())))
    if key in _commands:
        return _commands[key]
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / CHECK_CSV).write_text(csv_text(), encoding="utf-8")
        for name, text in (files or {}).items():
            (Path(tmp) / name).write_text(text, encoding="utf-8")
        try:
            proc = subprocess.run([sys.executable, "-m", PKG, *args], cwd=tmp, env=env(),
                                  stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                  timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            fail(f"`python -m reportcard {' '.join(args)}` was still running after {TIMEOUT} "
                 "seconds, so I stopped it. Is it waiting for input(), or stuck in a loop?",
                 see=MAIN)
        result = Command(list(args), proc.returncode, proc.stdout, proc.stderr)
    _commands[key] = result
    return result


# ---------------------------------------------------------------- explaining import problems


def module_file(dotted: str) -> Path:
    """reportcard.grades -> work/python-packages/reportcard/grades.py"""
    return work_dir().joinpath(*dotted.split(".")).with_suffix(".py")


def explain_import(step: Step, doing: str) -> None:
    """Fail with the best explanation of an error raised while importing the learner's code.
    Returns quietly if the error isn't an import problem."""
    msg, where = step.message, step.where()
    at = f" ({where})" if where else ""
    said = f"{doing} stopped with {step.error}{at}\n"
    if step.type not in ("ImportError", "ModuleNotFoundError", "NameError"):
        return
    if "partially initialized module" in msg or "circular import" in msg:
        circle = re.search(r"partially initialized module '([\w.]+)'", msg)
        loading = circle.group(1) if circle else PKG
        if loading == PKG:
            fail(said + "That's a circular import: a module in reportcard imports from reportcard "
                 "itself (from reportcard import ... or from . import ...), while __init__.py is "
                 "still loading it. Import each function from the module that defines it: "
                 "from .grades import grade, from .names import initials.", see=CIRCULAR)
        fail(said + f"That's a circular import: {loading} is still loading when another module "
             "asks it for a function, because the two import each other. Make imports go one "
             "way: report.py imports from grades.py and names.py, and they import nothing back "
             "from each other or from report.py.", see=CIRCULAR)
    if "no known parent package" in msg:
        fail(said + "A relative import (one starting with a dot) only works in a module that's "
             "part of a package, loaded as part of it. This file isn't: write the import "
             "without the dot, from names import initials.", see=NO_PARENT)
    if step.type == "ModuleNotFoundError":
        missing = step.name or (re.search(r"No module named '([\w.]+)'", msg) or [None, ""])[1]
        if missing == "report_tools" or (missing or "").startswith("report_tools."):
            fail(said + "Something still imports from report_tools.py, which you deleted. Import "
                 "from the package's own modules instead: from .grades import grade, "
                 "from .names import initials.", see=INSIDE)
        if missing in SIBLINGS:
            fail(said + f"Inside the package, `{missing}` on its own means a top-level "
                 f"{missing}.py, which isn't there. Add a dot: from .{missing} import ... "
                 "(or write it in full: from reportcard." f"{missing} import ...).", see=INSIDE)
        if missing and missing.startswith(PKG + "."):
            wanted = missing.split(".")[-1] + ".py"
            near = lookalike(wanted, listing(work_dir() / PKG))
            hint = f" There's {near}: did you mean {near.removesuffix('.py')}?" if near else ""
            fail(said + f"There's no {wanted} in the reportcard folder.{hint} Check the spelling "
                 "of the module in the import.", see=NOT_FOUND)
        if missing == PKG:
            fail(said + f"Python can't find the reportcard folder. It should be in "
                 f"work/{slug()}, next to scores.csv.", see=PACKAGES)
        fail(said + f"There's no module called {missing!r}. Check its spelling: file names are "
             "exact, and written without .py in an import.", see=NOT_FOUND)
    if step.type == "ImportError":
        m = re.search(r"cannot import name '(\w+)' from '([\w.]+)'", msg)
        if m:
            name, module = m.groups()
            if "unknown location" in msg:
                fail(said + f"{module} has no __init__.py, so Python treats the folder as an "
                     f"empty shell. Make {module}/__init__.py.", see=PACKAGES)
            path = module_file(module) if module != PKG else work_dir() / PKG / "__init__.py"
            has = defined(parse(path)) if path.is_file() else []
            if module == PKG:
                home = next((f for f, fn in HOMES.items() if fn == name), None)
                how = (f" Add from .{home.removesuffix('.py')} import {name} to __init__.py."
                       if home else "")
                fail(said + f"reportcard/__init__.py doesn't import {name}, so the package "
                     f"doesn't have it.{how}", see=PACKAGES)
            fail(said + f"{rel(path)} has no {name}. Functions it has: "
                 f"{', '.join(has) or 'none'}. Check the spelling, and that you imported it from "
                 "the module that defines it.", see=NOT_FOUND)
    if step.type == "NameError":
        m = re.search(r"name '(\w+)' is not defined", msg)
        if m and m.group(1) in HOMES.values():
            name = m.group(1)
            home = next(f for f, fn in HOMES.items() if fn == name).removesuffix(".py")
            fail(said + f"The file uses {name}() without importing it. If you wrote "
                 f"import ...{home}, you have the module, not the function: import the function "
                 f"itself, from .{home} import {name} (or from {home} import {name} in "
                 "report_tools.py).", see=TWO_WAYS)


def explain_crash(step: Step, doing: str, see=READING) -> None:
    """Fail with the best explanation of any error, import problem or not."""
    explain_import(step, doing)
    where = step.where()
    at = f" ({where})" if where else ""
    if step.type == "SystemExit":
        fail(f"{doing} ended the program (SystemExit {step.code}){at}. sys.exit() only belongs "
             "under if __name__ == \"__main__\": at the bottom of __main__.py.", see=MAIN)
    fail(f"{doing} stopped with {step.error}{at}\nTry it yourself (see Try your function) and "
         "read the error from the bottom up.", see=see)


def no_import_time_output(step: Step, doing: str, files: str) -> None:
    printed = step.printed.strip()
    expect(not printed,
           f"{doing} printed {printed[:200]!r}. Importing shouldn't print anything: a print or "
           f"a call at the left edge of {files} runs every time it's imported. Delete it, or "
           "put it under if __name__ == \"__main__\":.", see=RUN_OR_IMPORT)


# ---------------------------------------------------------------- the package (Task 2)


def pkg_dir() -> Path:
    return work_dir() / PKG


def check_package_folder() -> Path:
    folder = pkg_dir()
    if folder.is_dir():
        return folder
    if (work_dir() / f"{PKG}.py").is_file():
        fail(f"There's a file work/{slug()}/{PKG}.py, but a package is a folder. Make a folder "
             f"called {PKG} and put the modules in it.", see=PACKAGES)
    folders = [n for n in listing(work_dir()) if (work_dir() / n).is_dir()]
    near = lookalike(PKG, folders)
    if near:
        fail(f"I can't find the folder work/{slug()}/{PKG}, but there's work/{slug()}/{near}. "
             f"Rename it to exactly {PKG}: the folder's name is the package's name, so it's what "
             "every import uses.", see=PACKAGES)
    fail(f"I can't find the folder work/{slug()}/{PKG}. Task 2 starts by making it, next to "
         "scores.csv.", see=TASK2)


def check_package_files() -> None:
    """Everything Task 2 makes is there, in the right place, with nothing left behind."""
    folder = check_package_folder()
    init = folder / "__init__.py"
    if not init.is_file():
        near = lookalike("__init__.py", listing(folder), taken=["__main__.py"])
        if near:
            fail(f"I can't find {rel(init)}, but there's {rel(folder / near)}. Rename it to "
                 "exactly __init__.py: two underscores, init, two underscores, .py. Without it, "
                 "Python treats the folder as an empty shell, and from reportcard import grade "
                 "stops with \"cannot import name 'grade' from 'reportcard' (unknown "
                 "location)\".", see=PACKAGES)
        fail(f"I can't find {rel(init)}. It's what makes the folder a package. Without it, "
             "Python treats the folder as an empty shell, and from reportcard import grade stops "
             "with \"cannot import name 'grade' from 'reportcard' (unknown location)\".",
             see=PACKAGES)
    trees = {}
    for name, func in HOMES.items():
        path = need_file(folder, name, f"Task 2 moves def {func} into it.", TASK2,
                         taken=[*HOMES, "__init__.py", "__main__.py"])
        trees[name] = parse(path)
    for name, func in HOMES.items():
        if func not in defined(trees[name]):
            elsewhere = [n for n, t in trees.items() if func in defined(t)]
            if elsewhere:
                fail(f"def {func} should be in {rel(folder / name)}, but it's in "
                     f"{rel(folder / elsewhere[0])}. Move it.", see=TASK2)
            if func in defined_anywhere(trees[name]):
                fail(f"{rel(folder / name)} has def {func}, but it's indented, so Python treats "
                     f"it as part of the code above it. Move def {func}( to the very left edge "
                     "of the line.", see=FUNCTIONS)
            fail(f"I can't find def {func} in {rel(folder / name)}. Move the whole function "
                 "there, docstring and all.", see=TASK2)
    for name, func in HOMES.items():
        copies = [f for f in HOMES.values() if f != func and f in defined(trees[name])]
        if copies:
            other = copies[0]
            home = next(f for f, fn in HOMES.items() if fn == other).removesuffix(".py")
            fail(f"{rel(folder / name)} has its own copy of def {other}. Keep one copy, in "
                 f"{home}.py, and import it where it's needed: from .{home} import {other}.",
                 see=FUNCTIONS)
    parse(init)


def check_package_imports() -> None:
    """Read Task 2's modules for imports that would only work by accident. (__main__.py is
    Task 3's: check_main_imports_quietly() reads it.)"""
    for path in sorted(pkg_dir().glob("*.py")):
        if path.name != "__main__.py":
            check_imports_in(path)


def check_imports_in(path: Path) -> None:
    """One module's imports: leftovers from report_tools.py, missing dots, misspelled modules."""
    folder = pkg_dir()
    tree = parse(path)
    for imp in imports(path, tree):
        spot = f"{rel(path)}, line {imp.line}: {imp.text}"
        if imp.level == 0 and imp.module.split(".")[0] == "report_tools":
            fail(f"{spot}\nThat still imports from report_tools.py, which Task 2 replaces. "
                 "Import from the package's own modules: from .grades import grade, "
                 "from .names import initials.", see=INSIDE)
        if imp.level == 0 and imp.module.split(".")[0] in SIBLINGS:
            first = imp.module.split(".")[0]
            fail(f"{spot}\nInside a package, `{first}` with no dot means a top-level "
                 f"{first}.py, not reportcard/{first}.py. Add a dot: from .{first} import "
                 f"... (or write it in full: from reportcard.{first} import ...).",
                 see=INSIDE)
        target = None
        if imp.level == 1 and imp.module:
            target = imp.module.split(".")[0]
        elif imp.level == 0 and imp.module.startswith(PKG + "."):
            target = imp.module.split(".")[1]
        if target and not (folder / f"{target}.py").is_file() and not (folder / target).is_dir():
            near = lookalike(f"{target}.py", listing(folder))
            hint = f" Did you mean {near.removesuffix('.py')}?" if near else ""
            fail(f"{spot}\nThere's no {target}.py in the reportcard folder.{hint}",
                 see=NOT_FOUND)


def check_no_self_imports() -> None:
    """A module of the package must import from the module that defines a function, never from
    the package itself. That can work (by luck, in the right order), so it's read, not run."""
    for path in sorted(pkg_dir().glob("*.py")):
        if path.name in ("__init__.py", "__main__.py"):
            continue
        for imp in imports(path, parse(path)):
            from_package = (imp.level == 0 and imp.module == PKG) or (imp.level == 1 and not imp.module)
            wanted = [n for n in imp.names if n in HOMES.values()]
            if from_package and wanted:
                home = next(f for f, fn in HOMES.items() if fn == wanted[0]).removesuffix(".py")
                fail(f"{rel(path)}, line {imp.line}: {imp.text}\nThis imports {wanted[0]} from the "
                     "package itself. It works today only because __init__.py happens to load "
                     f"{home}.py first: change the order there and it's a circular import. Import it "
                     f"from the module that defines it: from .{home} import {wanted[0]}.", see=CIRCULAR)


def check_no_leftovers() -> None:
    for name, why in [("report_tools.py", "its functions now live in the package"),
                      ("names.py", "reportcard/names.py replaces it"),
                      ("grades.py", "reportcard/grades.py replaces it"),
                      ("report.py", "reportcard/report.py replaces it")]:
        expect(not (work_dir() / name).exists(),
               f"work/{slug()}/{name} is still there, next to the reportcard folder. Delete it: "
               f"{why}. Leftover copies hide mistakes: an import you forgot to change quietly "
               "keeps using the old file.", see=TASK2)


PACKAGE_STEPS = [
    ("import", "import reportcard"),
    ("modules", "import reportcard.names, reportcard.grades, reportcard.report"),
    ("public", "from reportcard import grade, initials, report_line"),
]


def check_package() -> dict[str, Step]:
    """The whole of Task 2's structure: files, imports, and a clean import in a fresh Python."""
    check_package_files()
    check_package_imports()
    check_no_leftovers()
    steps = probe(PACKAGE_STEPS)
    for label, doing in [("import", "import reportcard"),
                         ("modules", "Importing reportcard.names, reportcard.grades and "
                                     "reportcard.report"),
                         ("public", "from reportcard import grade, initials, report_line")]:
        step = steps.get(label)
        if step is None:
            break
        if not step.ok:
            explain_crash(step, doing)
        no_import_time_output(step, doing, "a file in the reportcard folder")
    check_no_self_imports()
    return steps


def needs_package(task: str) -> None:
    """For later tasks: the package from Task 2 must work first."""
    try:
        check_package()
    except FriendlyFailure as problem:
        fail(f"{task} uses your package from Task 2, which isn't working yet:\n{problem.friendly}",
             see=problem.see)


# ---------------------------------------------------------------- __main__.py (Tasks 3 and 4)


def main_file() -> Path:
    return need_file(pkg_dir(), "__main__.py",
                     "Task 3 makes it: it's the file python -m reportcard runs.", TASK3,
                     taken=[*HOMES, "__init__.py"])


def check_main_imports_quietly() -> None:
    """Importing reportcard.__main__ must not run anything: the `report` command imports it."""
    path = main_file()
    tree = parse(path)
    check_imports_in(path)
    if "main" not in defined(tree):
        if "main" in defined_anywhere(tree):
            fail(f"{rel(path)} has def main, but it's indented. Move def main( to the very left "
                 "edge of the line.", see=FUNCTIONS)
        fail(f"I can't find def main in {rel(path)}. Write def main(argv): there.", see=TASK3)
    step = probe([("import", "import reportcard.__main__ as m\nvalue = callable(getattr(m, 'main', None))")])["import"]
    doing = "Importing reportcard.__main__ (the way a test or the report command will)"
    explain_import(step, doing)
    calls = [ast.unparse(n).strip() for n in top_level_calls(tree)]
    if not step.ok or step.printed.strip():
        what = (f"printed {step.printed.strip()[:150]!r}" if step.ok
                else f"stopped with {step.error}")
        line = f" The line {calls[0]!r} at the left edge runs it." if calls else ""
        fail(f"{doing} {what}: it ran main() straight away.{line} Importing a file runs it, so "
             "the call to main must be inside the if block, indented under it:\n\n"
             "if __name__ == \"__main__\":\n    sys.exit(main(sys.argv[1:]))", see=RUN_OR_IMPORT)


def compare_report(cmd_or_lines, doing: str, see=TASK3) -> None:
    """The printed lines must be the report for the checker's CSV file."""
    got = cmd_or_lines
    want = expected_report()
    if got == want:
        return
    sample = sample_report()
    if sample and got == sample:
        fail(f"{doing} printed the report for scores.csv, but I gave it a file of my own, "
             f"{CHECK_CSV}. Open the file named in argv, argv[0], not \"scores.csv\".", see=see)
    if got and "name" in got[0] and "score" in got[0] and got[1:] == want:
        fail(f"{doing} printed a line for the header row too: {got[0]!r}. csv.DictReader reads "
             "the header for you and gives you only the rows below it.", see=see)
    if got and re.search(r"can.?t find|cannot find|not found", got[0], re.IGNORECASE):
        fail(f"{doing} printed {got[0]!r}, but {CHECK_CSV} is there. It opened a file name of its "
             "own (like \"scores.csv\") instead of the one it was given, then blamed the missing "
             "file. Open the file named in argv: argv[0].", see=see)
    if got and "usage" in got[0].lower():
        fail(f"{doing} printed {got[0]!r}, as if it had been given no file name. If the bottom "
             "of __main__.py is sys.exit(main()), then argv is None, so main must read the "
             "arguments itself. Make these its first lines:\n\n    if argv is None:\n"
             "        argv = sys.argv[1:]", see=ENTRY)
    if not got:
        fail(f"{doing} printed nothing. It should print one report line per row, like "
             f"{want[0]!r}.", see=see)
    if len(got) == 1 and got[0].startswith("["):
        fail(f"{doing} printed a list in one go: {got[0][:120]}. Print one line at a time, "
             "inside the loop: print(report_line(...)).", see=see)
    shown = "\n".join(f"    {line}" for line in got[:8])
    expected = "\n".join(f"    {line}" for line in want)
    fail(f"{doing} printed:\n{shown}\nIt should print one line per row of the file, in order:\n"
         f"{expected}", see=see)


def exact_lines(lines: list[str], doing: str, see=TASK3) -> None:
    """The report's lines, with nothing else around them: no blank lines, no spaces at the end."""
    want = expected_report()
    expect(lines == want,
           f"{doing} printed the right report, but with extra blank lines or spaces: "
           f"{lines[:8]!r}. Print each line exactly as report_line() gives it: "
           "print(report_line(...)), once per row, and nothing else.", see=see)


def explain_command_crash(cmd: Command, see=TASK3) -> None:
    """Fail with the best explanation of `python -m reportcard` stopping with a traceback."""
    last = cmd.last_error()
    what = f"`{cmd.shown}` stopped with {last}"
    if "invalid literal for int()" in last and "'score'" in last:
        fail(f"{what}\nYour code read the header row, name,score, as if it were a student. Loop "
             "over csv.DictReader(f): it reads the header for you, and gives each row below it "
             "as a dictionary, like {'name': 'Ada Lovelace', 'score': '91'}.", see=see)
    if "not supported between instances of 'str' and 'int'" in last:
        fail(f"{what}\nThe CSV gives every value as text, so the score is '85', not 85, and "
             "grade() can't compare text with 90. Turn it into a number first: "
             "int(row[\"score\"]).", see=see)
    if last.startswith("FileNotFoundError") and "scores.csv" in last:
        fail(f"{what}\nmain() opens \"scores.csv\", but the checks run it in another folder "
             f"with a file of their own, {CHECK_CSV}. Open the file named in argv: argv[0].",
             see=see)
    if last.startswith("TypeError") and "list indices must be integers" in last:
        fail(f"{what}\ncsv.reader gives each row as a list, so row[\"name\"] doesn't work. Use "
             "csv.DictReader(f), which gives each row as a dictionary.", see=see)
    if last.startswith("KeyError"):
        fail(f"{what}\nThe file's columns are called name and score (from its header row): "
             "row[\"name\"] and row[\"score\"].", see=see)
    if last.startswith("IndexError") and not cmd.args:
        fail(f"{what}\nWith no file name, argv is an empty list, so argv[0] doesn't exist. "
             "Check first: if not argv: print the usage line and return 1.", see=TASK4)
    if "No module named" in last or "ImportError" in last or "circular import" in cmd.err:
        fail(f"{what}\nTry it yourself (see Try your function) and read the error from the "
             "bottom up.", see=READING)
    if last.startswith("TypeError") and "main()" in last and "argument" in last:
        fail(f"{what}\nThe call at the bottom of __main__.py and the def main line don't match. "
             "Write def main(argv): and call it as main(sys.argv[1:]) (or def main(argv=None): "
             "and main(), from Task 5).", see=MAIN)
    fail(f"{what}\nRun it yourself (see Try your function) and read the error from the bottom "
         "up: the last File line is the line in your code that failed.", see=READING)


def check_report_command() -> None:
    """`python -m reportcard marks.csv` prints the report for that file."""
    check_imports_in(main_file())
    cmd = run_command(CHECK_CSV)
    if "is a package and cannot be directly executed" in cmd.err:
        fail("`python -m reportcard` can't run: there's no reportcard/__main__.py.", see=RUNNING)
    if cmd.crashed:
        explain_command_crash(cmd)
    if cmd.code != 0 and not cmd.lines:
        # Usage and error lines belong on stderr (see Messages, data and logs): explain them
        # the same way as when they were printed to stdout.
        said = [ln.rstrip() for ln in cmd.err.splitlines() if ln.strip()]
        if said and re.search(r"usage|can.?t find|cannot find|not found", said[0], re.IGNORECASE):
            compare_report(said, f"`{cmd.shown}`")
        fail(f"`{cmd.shown}` failed with exit code {cmd.code} and printed: "
             f"{cmd.both.strip()[:300]!r}", see=READING)
    if not cmd.lines:
        problem = guard_problem(parse(main_file()))
        if problem:
            fail(f"`{cmd.shown}` printed nothing. {problem}", see=RUN_OR_IMPORT)
        if main_guard(parse(main_file())) is None:
            fail(f"`{cmd.shown}` printed nothing: nothing calls main(). Add this at the bottom of "
                 "__main__.py, at the left edge:\n\nif __name__ == \"__main__\":\n"
                 "    sys.exit(main(sys.argv[1:]))", see=MAIN)
    compare_report(cmd.lines, f"`{cmd.shown}`")
    exact_lines(cmd.raw_lines, f"`{cmd.shown}`")
    expect(cmd.code == 0,
           f"`{cmd.shown}` printed the right report, but ended with exit code {cmd.code}, which "
           "means it failed. main() should return 0 after the loop, and the bottom line should "
           "be sys.exit(main(sys.argv[1:])).", see=MAIN)


def check_main_function() -> None:
    """main(["marks.csv"]) prints the report, called from Python as tests will."""
    step = probe([("main", f"from reportcard.__main__ import main\nvalue = main([{CHECK_CSV!r}])")])["main"]
    doing = f"main([{CHECK_CSV!r}])"
    if not step.ok:
        if step.type == "TypeError" and "positional argument" in step.message:
            fail(f"{doing} stopped with {step.error}\nmain should take one parameter, the list "
                 "of arguments: def main(argv):", see=MAIN)
        if "usage" in step.printed.lower() or step.type in ("IndexError", "SystemExit"):
            fail(f"{doing} didn't use the list it was given: it read sys.argv instead (or ended "
                 "the program). Inside main, use argv, the parameter: open argv[0].", see=MAIN)
        if step.type == "FileNotFoundError" and "scores.csv" in step.message:
            fail(f"{doing} opened \"scores.csv\". Open the file named in argv: argv[0].", see=TASK3)
        explain_crash(step, doing)
    lines = [ln.rstrip() for ln in step.printed.splitlines() if ln.strip()]
    if "usage" in step.printed.lower():
        fail(f"{doing} printed {step.printed.strip()[:120]!r}: it read sys.argv instead of argv, "
             "the list it was given. Inside main, use argv.", see=MAIN)
    compare_report(lines, doing)
    exact_lines(step.printed.splitlines(), doing)
    expect(step.value in (0, None),
           f"{doing} printed the report, but returned {step.value!r}. Return 0 when it worked: "
           "that's the exit code for \"no problems\".", see=MAIN)


def check_problem_command(args, must_mention, should, see):
    """`python -m reportcard <args>` must explain the problem and fail, without a traceback.

    The lesson sends the message to stderr, but it's read from either stream (`cmd.both`) on
    purpose, so work that printed it to stdout, before the lesson said stderr, still passes."""
    cmd = run_command(*args)
    if cmd.crashed:
        last = cmd.last_error()
        if last.startswith("IndexError") and not args:
            fail(f"`{cmd.shown}` stopped with {last}\nWith no file name, argv is an empty list, "
                 "so argv[0] doesn't exist. Check first, at the start of main: if not argv:, "
                 "print the usage line and return 1.", see=TASK4)
        if last.startswith("FileNotFoundError"):
            fail(f"`{cmd.shown}` stopped with {last}\nA user who mistypes a file name should see "
                 "a short message, not a traceback. Put the with block in a try:, then\n"
                 "    except FileNotFoundError:\n"
                 "        print(f\"error: can't find {argv[0]}\", file=sys.stderr)\n"
                 "        return 1", see=TASK4)
        explain_command_crash(cmd, see=see)
    text = cmd.both.strip()
    expect(text, f"`{cmd.shown}` printed nothing. It should {should}.", see=see)
    expect(must_mention.lower() in text.lower(),
           f"`{cmd.shown}` printed {text[:200]!r}. It should {should}.", see=see)
    guard = main_guard(parse(main_file()))
    exits = guard is not None and "sys.exit" in ast.unparse(guard)
    expect(cmd.code != 0,
           f"`{cmd.shown}` printed {text[:120]!r}, good, but its exit code is 0, which tells the "
           "terminal everything worked. Return 1 after printing the message" +
           ("." if exits else ", and make the bottom line sys.exit(main(sys.argv[1:])), so the "
            "number main returns becomes the exit code."), see=MAIN)


BAD_ROW_CSV = "bad-marks.csv"
BAD_ROW_TEXT = "name,score\nAda Lovelace,abc\n"


BROAD_ERRORS = {"Exception", "BaseException"}


def broad_handlers(tree: ast.Module) -> list[tuple[int, str]]:
    """The `except` lines that catch every error: a bare `except:`, or Exception/BaseException
    (alone, in a tuple, or written builtins.Exception). Other handlers are left alone."""
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.ExceptHandler):
            continue
        if node.type is None:
            found.append((node.lineno, "except:"))
            continue
        kinds = node.type.elts if isinstance(node.type, ast.Tuple) else [node.type]
        for kind in kinds:
            name = kind.id if isinstance(kind, ast.Name) else getattr(kind, "attr", "")
            if name in BROAD_ERRORS:
                found.append((node.lineno, f"except {name}:"))
                break
    return found


def check_only_missing_files_are_caught() -> None:
    """A file that's there, but has a score that isn't a number, is a bug in the data: it must not
    be reported as a missing file (catch FileNotFoundError only), and must not be hidden."""
    broad = broad_handlers(parse(main_file()))
    if broad:
        line, text = broad[0]
        fail(f"Your except catches too much: `{text}` on line {line} of __main__.py catches every "
             "kind of error, not only a missing file. Wanting to handle errors is the right "
             "instinct, so keep the message and the return 1, but name the one error you expect: "
             "except FileNotFoundError:\nThen a different problem, like a score that isn't a "
             "number, still stops with a traceback that tells you what went wrong, instead of "
             "being swallowed (or called a missing file).", see=TASK4)
    cmd = run_command(BAD_ROW_CSV, files={BAD_ROW_CSV: BAD_ROW_TEXT})
    said = (cmd.out + cmd.last_error()).lower()
    expect(not re.search(r"can.?t find|cannot find|not found|no such file", said),
           f"`{cmd.shown}` printed {cmd.both.strip()[:200]!r}, but the file is there: it's one of "
           "its scores that isn't a number. Your except catches too much, so a different problem "
           "is reported as a missing file. Catch only FileNotFoundError: any other error is a bug "
           "that should still show its traceback.", see=TASK4)
    expect(cmd.code != 0,
           f"`{cmd.shown}` ended with exit code 0, so the error was hidden: the score abc isn't a "
           "number, and the program should stop with a traceback. Catch only FileNotFoundError: "
           "any other error is a bug that should still show its traceback.", see=TASK4)
