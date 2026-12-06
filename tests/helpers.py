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
IGNORE = shutil.ignore_patterns(
    ".git", ".venv", "__pycache__", ".scenarios", "answers.local.toml", ".pytest_cache", "evaluations"
)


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
