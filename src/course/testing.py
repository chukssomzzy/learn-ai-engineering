"""Helpers that module tests use. Tests never hard-code paths: they ask here.

    from course.testing import expect, work_dir, load_solution, git

`expect()` is the important one: it turns a failed check into a plain-English
message plus a link to the lesson, which is all a beginner sees by default.
"""

from __future__ import annotations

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
