"""python-capstone: the module's checks, driven through the CLI (scratch, being built)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from helpers import ROOT, start
from solutions import python_capstone as ref

SLUG = "python-capstone"
MODULE = ROOT / "modules" / SLUG


def run_course(repo: Path, *args: str, **env: str) -> subprocess.CompletedProcess:
    e = {k: v for k, v in os.environ.items() if not k.startswith(("GITHUB_", "COURSE_", "STUDY_"))}
    e.update(PYTHONPATH=str(repo / "src"), NO_COLOR="1", **env)
    return subprocess.run([sys.executable, "-m", "course", *args], cwd=repo, env=e,
                          capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=600)


def tasks(repo: Path, tmp_path: Path, **env: str) -> dict[int, bool]:
    report = tmp_path / "report.json"
    run_course(repo, "check", SLUG, "--json", str(report), **env)
    module = json.loads(report.read_text())["modules"][0]
    return {t["number"]: t["passed"] for t in module["tasks"]}


def test_stage_four(learner, tmp_path):
    start(learner, SLUG)
    ref.stage(learner, 4)
    r = run_course(learner, "check", SLUG, "--verbose")
    print(r.stdout[-6000:])
    got = tasks(learner, tmp_path)
    assert got[1] and got[2] and got[3] and got[4], r.stdout


def test_solve(learner, tmp_path):
    start(learner, SLUG)
    ref.solve(learner)
    r = run_course(learner, "check", SLUG, "--verbose")
    print(r.stdout[-8000:])
    got = tasks(learner, tmp_path)
    assert all(got[n] for n in range(1, 6)), r.stdout



import shutil as _sh, uuid as _uu
import pytest as _pt


@_pt.fixture
def tmp_path():
    p = Path.home() / ".cache" / "course-capstone-tests" / _uu.uuid4().hex[:12]
    p.mkdir(parents=True)
    yield p
    _sh.rmtree(p, ignore_errors=True)


def test_docker_scratch(learner, tmp_path):
    start(learner, SLUG)
    ref.solve_all(learner)
    r = run_course(learner, "check", SLUG, "--verbose")
    print(r.stdout[-8000:])
    got = tasks(learner, tmp_path)
    assert all(got[n] for n in range(1, 7)), r.stdout
