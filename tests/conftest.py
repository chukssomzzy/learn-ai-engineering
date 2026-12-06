"""Fixtures: a fake upstream course, and a learner's fresh template copy of it."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from helpers import IGNORE, ROOT, commit_all, git, set_setting, set_test_quiz


@pytest.fixture
def upstream(tmp_path: Path) -> Path:
    up = tmp_path / "upstream"
    shutil.copytree(ROOT, up, ignore=IGNORE)
    shutil.rmtree(up / "work")
    (up / "work").mkdir()
    (up / "work" / "README.md").write_text("# Your work\n")
    for module_dir in (up / "modules").iterdir():
        set_test_quiz(module_dir)
    set_setting(up, "upstream", str(up))
    set_setting(up, "version", "v0.1.0")
    git(up, "init", "-q", "-b", "main")
    commit_all(up, "Course v0.1.0")
    git(up, "tag", "v0.1.0")
    return up


@pytest.fixture
def learner(tmp_path: Path, upstream: Path) -> Path:
    """'Use this template': same files, brand-new history, plus a bare origin."""
    me = tmp_path / "learner"
    shutil.copytree(upstream, me, ignore=IGNORE)
    git(me, "init", "-q", "-b", "main")
    commit_all(me, "Initial commit")
    origin = tmp_path / "origin.git"
    git(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
    git(me, "remote", "add", "origin", str(origin))
    git(me, "push", "-q", "origin", "main")
    return me
