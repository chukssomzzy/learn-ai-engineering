"""Shared helpers for the platform's end-to-end tests."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

from course import quiz

ROOT = Path(__file__).resolve().parents[1]
_IGNORE_NAMES = shutil.ignore_patterns(
    ".git", ".venv", "__pycache__", ".scenarios", "answers.local.toml", ".pytest_cache", "evaluations"
)


def IGNORE(folder, names):
    """What copies of the course leave out. Also .cache/llm-finetune/: module 43's training
    fixture writes temporary files there while other tests copy the repo, and a file that
    vanishes mid-copy fails shutil.copytree. (.cache/course-embeddings/ is kept: copies reuse
    its vectors.)"""
    ignored = set(_IGNORE_NAMES(folder, names))
    if Path(folder).name == ".cache":
        ignored.add("llm-finetune")
    return ignored


def load_checks(module_dir: Path):
    """Import one module's tests/_checks.py under its own name.

    Every module has a `_checks.py`, so a plain `import _checks` returns whichever one
    this test process imported first. Loading by path, as `_checks_<slug>`, keeps them apart.
    """
    import importlib.util

    name = f"_checks_{module_dir.name.replace('-', '_')}"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, module_dir / "tests" / "_checks.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    sys.path.insert(0, str(module_dir / "tests"))  # for anything _checks imports from its own folder
    try:
        spec.loader.exec_module(mod)
    except BaseException:
        del sys.modules[name]
        raise
    finally:
        sys.path.remove(str(module_dir / "tests"))
    return mod


def git(repo: Path, *args: str, check: bool = True) -> str:
    r = subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", *args],
        cwd=repo, capture_output=True, text=True,
    )
    if check and r.returncode:
        raise AssertionError(f"git {args} failed: {r.stderr}")
    return r.stdout


def commit_all(repo: Path, message: str) -> None:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)


def course(repo: Path, *args: str) -> subprocess.CompletedProcess:
    """Run the course CLI in `repo` as a learner would."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GITHUB_", "COURSE_"))}
    env["PYTHONPATH"] = str(repo / "src")
    env["NO_COLOR"] = "1"
    return subprocess.run([sys.executable, "-m", "course", *args], cwd=repo, env=env, capture_output=True, text=True)


def set_test_quiz(module_dir: Path) -> None:
    """Real answer keys never live in the repo, so tests use a one-question quiz: answer "yes"."""
    salt = "testsalt"
    data = {"questions": [{
        "id": "q1", "type": "token", "prompt": "Say yes", "salt": salt,
        "answers": [quiz.answer_hash(salt, "q1", "yes")],
    }]}
    (module_dir / "quiz.yaml").write_text(yaml.safe_dump(data))


def set_setting(repo: Path, key: str, value: str) -> None:
    from course.config import set_setting as _set
    _set(repo, key, value)


def answer_quiz(me: Path, slug: str) -> None:
    (me / "work" / slug / "quiz.yaml").write_text("q1: yes\n")


def start(me: Path, slug: str) -> None:
    """Start a module and pass its (test) quiz."""
    r = course(me, "start", slug)
    assert r.returncode == 0, r.stdout + r.stderr
    answer_quiz(me, slug)
