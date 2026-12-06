"""Shared helpers for this module's task checks (not a test file itself).

The learner writes tests, so the checks judge those tests. Their test_shop.py is run with
pytest, in a subprocess, against several versions of shop.py:

- a correct one: every test must pass on it (a test that fails on correct code is wrong);
- the one the learner was given, which has one real bug (Task 5 must reveal it);
- the learner's own shop.py (Task 5: after the fix, every test passes on it);
- "mutants": the correct version with one planted bug each. A good set of tests fails on
  every mutant. Messages only ever describe the behaviour that slipped through.

Every version is made from the starter shop.py by replacing one line, so there is a single
source of truth. The runs happen once per `course check` and are cached here.
"""

from __future__ import annotations

import ast
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

from course.testing import expect, fail, module_dir, work_dir

TEST_FILE = "test_shop.py"
REL = f"work/python-testing/{TEST_FILE}"
RUN_TIMEOUT = 40  # seconds for one batch of runs; generous because CI machines can be slow

# Lesson anchors
FUNCTIONS = "lesson.md#functions"
FIRST_TEST = "lesson.md#your-first-test-file"
RUNNING = "lesson.md#running-your-tests"
READING = "lesson.md#reading-an-error"
TRYING = "lesson.md#try-your-function"
VALUES = "lesson.md#choosing-good-test-values"
EDGES = "lesson.md#edge-cases"
RAISES = "lesson.md#testing-that-an-error-is-raised"
PARAMETRIZE = "lesson.md#many-cases-at-once-parametrize"
RED_GREEN = "lesson.md#red-green-refactor"
PROJECT = "lesson.md#your-project"

# The given shop.py's one real bug (Task 5), and its fix.
BUG = "    if total > 5000:\n"
FIX = "    if total >= 5000:\n"

# name: (line in the correct shop.py, what it becomes). Each one is a planted bug.
MUTANTS = {
    # Task 1
    "no_tax": ("    return round(price * 1.2)\n", "    return price\n"),
    # Task 2
    "discount_amount": ("    return price * (100 - percent) // 100\n",
                        "    return price * percent // 100\n"),
    "ignores_quantity": ("        total += price * quantity\n", "        total += price\n"),
    "last_item_only": ("        total += price * quantity\n", "        total = price * quantity\n"),
    # Task 3
    "empty_cart_crash": ("    total = 0\n    for price, quantity in items:\n",
                         "    total = items[0][0] * items[0][1]\n"
                         "    for price, quantity in items[1:]:\n"),
    "rejects_zero": ("    if percent < 0 or percent > 100:\n", "    if percent <= 0 or percent > 100:\n"),
    "rejects_hundred": ("    if percent < 0 or percent > 100:\n", "    if percent < 0 or percent >= 100:\n"),
    # Task 4
    "accepts_over_100": ("    if percent < 0 or percent > 100:\n", "    if percent < 0:\n"),
    "accepts_negative": ("    if percent < 0 or percent > 100:\n", "    if percent > 100:\n"),
    # Task 6
    "truncates": ("    return round(price * 1.2)\n", "    return int(price * 1.2)\n"),
}

# What slipped through when a mutant survives, and the test that would catch it. These are
# all a learner sees: they describe behaviour, never the planted code.
SLIPPED = {
    "no_tax": (
        "price_with_tax() adds no tax at all (it gives back the price unchanged)",
        "Add a test that checks price_with_tax(1000) gives 1200.",
        FIRST_TEST,
    ),
    "discount_amount": (
        "apply_discount() gives back the amount taken off instead of the new price",
        "Add a test like apply_discount(2000, 25) == 1500. Avoid 50%: half the price and the "
        "amount taken off are the same number, so a 50% test can't tell them apart.",
        VALUES,
    ),
    "ignores_quantity": (
        "cart_total() ignores the quantity (it counts every item once)",
        "Add a test with a quantity bigger than 1, such as cart_total([(250, 4)]) == 1000.",
        VALUES,
    ),
    "last_item_only": (
        "cart_total() only counts the last item in the cart",
        "Add a test with two or more different items, such as "
        "cart_total([(250, 4), (1000, 1)]) == 2000.",
        VALUES,
    ),
    "empty_cart_crash": (
        "cart_total() crashes on an empty cart",
        "Add a test that checks cart_total([]) is 0.",
        EDGES,
    ),
    "rejects_zero": (
        "apply_discount() refuses a 0% discount (it raises ValueError)",
        "Add a test that checks apply_discount(2000, 0) is 2000: 0% off changes nothing.",
        EDGES,
    ),
    "rejects_hundred": (
        "apply_discount() refuses a 100% discount (it raises ValueError)",
        "Add a test that checks apply_discount(2000, 100) is 0: 100% off makes it free.",
        EDGES,
    ),
    "accepts_over_100": (
        "apply_discount() accepts a discount over 100% (and gives back a negative price)",
        "Add a test that checks apply_discount(2000, 150) raises ValueError, using "
        "`with pytest.raises(ValueError):`.",
        RAISES,
    ),
    "accepts_negative": (
        "apply_discount() accepts a negative discount (and puts the price up)",
        "Add a test that checks apply_discount(2000, -10) raises ValueError, using "
        "`with pytest.raises(ValueError):`.",
        RAISES,
    ),
    "truncates": (
        "price_with_tax() cuts off the fraction of a penny instead of rounding to the nearest "
        "penny",
        "Add a case where the tax isn't a whole number of pence, such as a price of 999 "
        "(999 * 1.2 is 1198.8, which rounds to 1199).",
        PARAMETRIZE,
    ),
}


def replace_once(text: str, old: str, new: str) -> str:
    assert text.count(old) == 1, f"expected exactly one {old!r} in shop.py"
    return text.replace(old, new)


def given_source() -> str:
    return (module_dir() / "starter" / "shop.py").read_text()


def correct_source() -> str:
    return replace_once(given_source(), BUG, FIX)


def mutant_source(name: str) -> str:
    old, new = MUTANTS[name]
    return replace_once(correct_source(), old, new)


# ---------------------------------------------------------------- running the learner's tests


@dataclass
class Case:
    name: str
    outcome: str  # passed | failed | error | skipped
    message: str = ""
    details: str = ""
    classname: str = ""

    @property
    def load_error(self) -> bool:
        """pytest couldn't load the file at all (a collection error), so no test function ran."""
        return self.outcome == "error" and (self.message == "collection failure"
                                            or not self.classname)


@dataclass
class Run:
    code: int | None  # pytest's exit code; None if it ran out of time
    cases: list[Case] = field(default_factory=list)
    output: str = ""

    @property
    def green(self) -> bool:
        return self.code == 0

    @property
    def caught(self) -> bool:
        """A real test function went red: it failed, or errored while setting up.

        A file that couldn't even load (exit code 2: code outside the test functions broke, so
        no test ran) is not a catch, and nor is a run that ran out of time: the checks say so
        instead."""
        return self.code == 1 and any(c.outcome in ("failed", "error") and not c.load_error
                                      for c in self.cases)

    @property
    def load_failed(self) -> bool:
        """pytest couldn't load test_shop.py on this version, so none of its tests ran."""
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
        cases.append(Case(tc.get("name", ""), outcome, message, details,
                          tc.get("classname", "")))
    return cases


def _env() -> dict:
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("COURSE_", "PYTEST_")) and k != "PYTHONPATH"}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"  # plain pytest: starts faster
    env["PYTHONSAFEPATH"] = "1"  # the runner's own folder isn't importable by the learner's tests
    return env


def _prepare(root: Path, name: str, shop: str | None) -> Path:
    """A folder holding a copy of the learner's files, with `shop` as shop.py (None: theirs)."""
    d = root / name
    ignore = shutil.ignore_patterns("__pycache__", ".pytest_cache", "quiz.yaml",
                                    *(["shop.py"] if shop is not None else []))
    shutil.copytree(work_dir(), d, ignore=ignore)
    if shop is not None:
        (d / "shop.py").write_text(shop)
    (d / "pytest.ini").write_text("[pytest]\n")
    return d


RUNNER = Path(__file__).with_name("_runner.py")


def run_all(versions: dict[str, str | None], stop_at_first: bool) -> dict[str, Run]:
    """Run the learner's tests against each version of shop.py, in one pytest process.

    A version whose run didn't finish in time (a test that never ends, say) gets Run(None),
    and so do the versions after it.
    """
    with tempfile.TemporaryDirectory() as tmp:
        dirs = {name: _prepare(Path(tmp), name, shop) for name, shop in versions.items()}
        cmd = [sys.executable, str(RUNNER), "1" if stop_at_first else "0",
               *(str(d) for d in dirs.values())]
        output = ""
        try:
            proc = subprocess.run(cmd, cwd=tmp, env=_env(), stdout=subprocess.PIPE,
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


_correct: Run | None = None
_others: dict[str, Run] | None = None


def correct_run() -> Run:
    global _correct
    if _correct is None:
        _correct = run_all({"correct": correct_source()}, stop_at_first=False)["correct"]
    return _correct


def run_on(name: str) -> Run:
    """The learner's tests on one version: a mutant name, "given" or "yours"."""
    global _others
    if _others is None:
        versions: dict[str, str | None] = {n: mutant_source(n) for n in MUTANTS}
        versions["given"] = given_source()
        versions["yours"] = None
        _others = run_all(versions, stop_at_first=True)
    return _others[name]


# ---------------------------------------------------------------- explaining problems


def last_error_line(text: str) -> str:
    """The most useful line of a pytest error: the last `E   ...` line."""
    lines = [ln[1:].strip() for ln in text.splitlines() if ln.startswith("E ")]
    lines = [ln for ln in lines if ln]
    return lines[-1] if lines else text.strip().splitlines()[-1] if text.strip() else ""


def find_tests(tree: ast.Module) -> list[str]:
    return [n.name for n in tree.body
            if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef) and n.name.startswith("test")]


def learner_tree() -> ast.Module:
    """test_shop.py, parsed (preflight() has already made sure it parses)."""
    return ast.parse((work_dir() / TEST_FILE).read_text(), filename=TEST_FILE)


def _is_raises(node: ast.AST) -> bool:
    return isinstance(node, ast.With) and any(
        "raises" in ast.unparse(item.context_expr) for item in node.items)


def checks_outside_tests(tree: ast.Module) -> list[int]:
    """Line numbers of asserts and `with pytest.raises` blocks at the left edge of the file.

    They run once, when pytest loads the file, and pytest never counts them as tests."""
    return [n.lineno for n in tree.body if isinstance(n, ast.Assert) or _is_raises(n)]


def unprefixed_tests(tree: ast.Module) -> list[str]:
    """Functions that look like tests, but pytest skips them because the name doesn't start
    with test. A helper (one the file uses, or a fixture) isn't one of them."""
    used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    used |= {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    used |= {n.arg for n in ast.walk(tree) if isinstance(n, ast.arg)}  # fixtures
    found = []
    for n in tree.body:
        if not isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef) or n.name.startswith("test"):
            continue
        decorators = " ".join(ast.unparse(d) for d in n.decorator_list)
        a = n.args
        takes_args = bool(a.posonlyargs or a.args or a.kwonlyargs or a.vararg or a.kwarg)
        helper = "fixture" in decorators or n.name in used
        if helper or (takes_args and "parametrize" not in decorators):
            continue
        if any(isinstance(x, ast.Assert) or _is_raises(x) for x in ast.walk(n)):
            found.append(n.name)
    return found


def prefixed_name(name: str) -> str:
    """What a function pytest skips should be called: `shipping_works` -> `test_shipping_works`."""
    if name.lower().startswith("test"):
        return "test_" + name[4:].lstrip("_")
    return "test_" + name


def skipped_note(tree: ast.Module) -> str:
    """A sentence naming functions pytest skips for lack of the test_ prefix, or ''."""
    names = unprefixed_tests(tree)
    if not names:
        return ""
    renames = ", ".join(f"{n} to {prefixed_name(n)}" for n in names)
    which = names[0] if len(names) == 1 else ", ".join(names)
    return (f"pytest skips {which}: a function only runs as a test when its name starts with "
            f"test_. Rename {renames}.\n")


def duplicate_def(tree: ast.Module) -> tuple[str, int, int] | None:
    """The first function defined twice in the same place: (name, first line, second line)."""
    bodies = [tree.body] + [n.body for n in tree.body if isinstance(n, ast.ClassDef)]
    for body in bodies:
        seen: dict[str, int] = {}
        for n in body:
            if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef):
                if n.name in seen:
                    return n.name, seen[n.name], n.lineno
                seen[n.name] = n.lineno
    return None


def preflight() -> str:
    """Read test_shop.py ourselves first, so a broken or empty file gets a clear message."""
    path = work_dir() / TEST_FILE
    if not path.is_file():
        fail(f"I can't find {REL}. Did you run `uv run course start python-testing`? "
             "(If you renamed the file, name it test_shop.py again.)", see=PROJECT)
    text = path.read_text()
    try:
        tree = ast.parse(text, filename=TEST_FILE)
    except IndentationError as exc:
        fail(f"Python couldn't read {REL}: the indentation is wrong on line {exc.lineno} "
             f"({exc.msg}). The lines inside a def must be indented by exactly 4 spaces more than "
             "the def line. Don't mix tabs and spaces.", see=FUNCTIONS)
    except SyntaxError as exc:
        fail(f"Python couldn't read {REL}: there's a syntax error on line {exc.lineno} ({exc.msg}). "
             "Look for a missing colon, bracket or quote on or just before that line.",
             see=READING)
    has_classes = any(isinstance(n, ast.ClassDef) and n.name.startswith("Test") for n in tree.body)
    if not find_tests(tree) and not has_classes:
        indented = re.search(r"^\s+def (test\w*)\(", text, re.MULTILINE)
        if indented:
            fail(f"{REL} has `def {indented.group(1)}(` but it's indented, so Python treats it as "
                 "part of the code above it. Move the def to the very left edge of the line.",
                 see=FUNCTIONS)
        others = [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
        if others:
            fail(f"pytest only runs functions whose names start with test_, and {REL} has none. "
                 f"Rename {', '.join(others)} so each name starts with test_.", see=FIRST_TEST)
        fail(f"{REL} has no tests yet. A test is a function whose name starts with test_, "
             "written at the left edge of the file. Start with Task 1.", see=FIRST_TEST)
    twice = duplicate_def(tree)
    if twice:
        name, first, second = twice
        fail(f"{REL} has two functions called {name} (lines {first} and {second}). When two "
             "functions share a name, Python keeps only the last one, so the first never runs. "
             "Give each test its own name that says what it checks.", see=FUNCTIONS)
    return text


def explain_load_error(run: Run) -> None:
    """pytest couldn't even load the file (exit code 2): say why."""
    text = "\n".join(c.details for c in run.cases if c.outcome == "error") or run.output
    line = last_error_line(text)
    missing = re.search(r"cannot import name '(\w+)' from 'shop'", line)
    if missing:
        fail(f"pytest couldn't load {REL}: it imports {missing.group(1)} from shop, but shop.py "
             "has no function with that name. The functions are price_with_tax, apply_discount, "
             "cart_total and shipping: check the spelling in your `from shop import ...` line.",
             see=FIRST_TEST)
    if "No module named" in line:
        fail(f"pytest couldn't load {REL}: {line}\nImport the shop's functions with "
             "`from shop import price_with_tax, apply_discount, cart_total, shipping` "
             "(just `shop`, not the folder it's in).", see=FIRST_TEST)
    fail(f"pytest couldn't load {REL}: {line}\nCode outside your test functions runs as soon as "
         "the file loads. Keep every check inside a `def test_...():`, and run "
         "`uv run pytest work/python-testing` to see the full error.", see=READING)


def explain_wrong_test(case: Case) -> tuple[str, str]:
    """Why one test fails on a correct shop.py, in a line or two, and the section to read."""
    msg = case.message.strip()
    first = msg.splitlines()[0] if msg else last_error_line(case.details)
    if "DID NOT RAISE" in msg:
        return (f"{case.name}: {first}. A correct shop.py doesn't raise there: discounts from "
                "0 to 100 are allowed. Use pytest.raises only for values the spec says are wrong.",
                RAISES)
    if "NameError" in msg and "'pytest'" in msg:
        return f"{case.name}: {first}. Put `import pytest` at the top of the file.", READING
    name_error = re.search(r"NameError: name '(\w+)' is not defined", msg)
    if name_error:
        return (f"{case.name}: {first}. Add {name_error.group(1)} to the `from shop import ...` "
                "line at the top (or check its spelling).", READING)
    if msg.startswith("ValueError"):
        return (f"{case.name}: {first}. A correct shop.py raises ValueError there, which is right. "
                "To check that a call raises an error, put it inside "
                "`with pytest.raises(ValueError):`.", RAISES)
    if case.outcome == "error":
        return f"{case.name} couldn't start: {first}", READING
    return f"{case.name}: {first}", TRYING


def healthy() -> Run:
    """Every check starts here: the tests load, and they all pass on a correct shop.py."""
    preflight()
    run = correct_run()
    if run.code is None:
        fail(f"Your tests took longer than {RUN_TIMEOUT} seconds and were stopped. Is there a "
             "loop in test_shop.py that never ends?", see=RUNNING)
    if run.code == 2 and not any(c.outcome in ("failed", "passed") for c in run.cases):
        explain_load_error(run)
    if run.code == 5:
        fail(f"pytest found no tests in {REL}. A test is a function whose name starts with test_, "
             "written at the left edge of the file.", see=FIRST_TEST)
    wrong = [c for c in run.cases if c.outcome in ("failed", "error")]
    if wrong:
        explained = [explain_wrong_test(c) for c in wrong[:4]]
        lines = "\n".join("  " + text for text, _ in explained)
        more = f"\n  ...and {len(wrong) - 4} more." if len(wrong) > 4 else ""
        fail("These tests fail on a CORRECT shop.py, so the test itself is wrong. Check each one "
             "against the spec in Your project, working the answer out by hand:\n"
             f"{lines}{more}", see=explained[0][1])
    if run.code not in (0, None):
        fail(f"pytest couldn't run your tests (exit code {run.code}). Run "
             "`uv run pytest work/python-testing` to see what it says.", see=RUNNING)
    expect(any(c.outcome == "passed" for c in run.cases),
           "None of your tests ran: they were all skipped. Remove any skip marks.", see=RUNNING)
    return run


def out_of_time(run: Run) -> None:
    """A run on another version of shop.py was stopped: never count that as a catch."""
    if run.code is None:
        fail(f"Your tests took longer than {RUN_TIMEOUT} seconds on one version of shop.py and "
             "were stopped. If the computer is busy, check again. Otherwise, look for a loop in "
             "test_shop.py that might never end.", see=RUNNING)


def not_caught(run: Run, version: str, when_green: str, see: str) -> None:
    """Say why the learner's tests didn't go red on one version of shop.py (`version` names it:
    "a version of shop.py with a planted bug", say). Only called when `run` isn't a catch."""
    tree = learner_tree()
    note = skipped_note(tree)
    if run.load_failed:
        lines = checks_outside_tests(tree)
        where = (f" (line{'s' if len(lines) > 1 else ''} {', '.join(map(str, lines))})"
                 if lines else "")
        fail(f"Your file has code outside test functions{where}. On {version}, that code broke "
             f"while pytest was loading {REL}, so no test ran at all, and a file that fails to "
             "load doesn't count as a test catching a bug. An assert at the left edge of the file "
             "isn't a test: move each assert into a `def test_...():` function, one behaviour "
             f"per test.\n{note}".rstrip(), see=FUNCTIONS)
    if run.green:
        fail(note + when_green, see=see)  # the rename leads: it's the likelier cause
    fail(f"pytest couldn't run your tests on {version} (exit code {run.code}). Run "
         "`uv run pytest work/python-testing` to see what it says.", see=RUNNING)


def catches(name: str) -> None:
    """The learner's tests must fail on the mutant `name`: a real test function must go red."""
    healthy()
    run = run_on(name)
    out_of_time(run)
    if run.caught:
        return
    behaviour, advice, see = SLIPPED[name]
    not_caught(run, "a version of shop.py with a planted bug",
               f"A version of shop.py where {behaviour} still passes all your tests, so they "
               f"wouldn't notice that bug. {advice}", see)
