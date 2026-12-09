"""The Docker modules' reference solutions pass together and CI agrees, like
test_every_module_solution_passes_and_ci_is_green does for the rest."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from helpers import commit_all, course, git, start


def docker_works() -> bool:
    try:
        return subprocess.run(["docker", "info"], capture_output=True, stdin=subprocess.DEVNULL,
                              timeout=30).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


@pytest.fixture
def tmp_path(tmp_path):
    """On a Mac, Docker (Colima, Docker Desktop) can only mount folders under your home folder."""
    if sys.platform != "darwin":
        yield tmp_path
        return
    base = Path.home() / ".cache" / "course-platform-tests"
    base.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(dir=base))
    yield folder
    shutil.rmtree(folder, ignore_errors=True)


@pytest.mark.skipif(not docker_works(), reason="Docker isn't running on this machine")
def test_docker_module_solutions_pass_and_ci_is_green(learner):
    from solutions import docker, docker_compose

    for slug, sol in [("docker", docker), ("docker-compose", docker_compose)]:
        start(learner, slug)
        sol.solve(learner)
        commit_all(learner, f"{slug}: done") if git(learner, "status", "--porcelain").strip() else None
        r = course(learner, "check", slug)
        assert r.returncode == 0, f"{slug}:\n{r.stdout}"
    assert course(learner, "ci").returncode == 0


@pytest.mark.skipif(not docker_works(), reason="Docker isn't running on this machine")
def test_capstone_solution_with_its_image_passes_and_ci_is_green(learner, tmp_path):
    """The Python capstone's every task, its optional Docker one too, after the modules it needs."""
    from solutions import git_releases, python_capstone, python_pydantic

    for slug, sol in [("python-pydantic", python_pydantic), ("git-releases", git_releases)]:
        start(learner, slug)
        sol.solve(learner)
        commit_all(learner, f"{slug}: done") if git(learner, "status", "--porcelain").strip() else None
    start(learner, "python-capstone")
    python_capstone.solve_all(learner)
    commit_all(learner, "python-capstone: done") if git(learner, "status", "--porcelain").strip() else None
    report = tmp_path / "report.json"
    r = course(learner, "check", "python-capstone", "--json", str(report))
    assert r.returncode == 0, r.stdout
    tasks = {t["number"]: t["passed"] for t in json.loads(report.read_text())["modules"][0]["tasks"]}
    assert tasks == {1: True, 2: True, 3: True, 4: True, 5: True, 6: True}, r.stdout
    assert course(learner, "ci").returncode == 0
