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
    assert tasks == {n: True for n in range(1, 10)}, r.stdout
    assert course(learner, "ci").returncode == 0


# --------------------------------------------------------------------------------- compose_project

PGVECTOR = """services:
  db:
    image: pgvector/pgvector:pg17
    environment:
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
    ports:
      - "5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 1s
      timeout: 3s
      retries: 60
"""


def project_containers(name: str) -> str:
    return subprocess.run(["docker", "ps", "-aq", "--filter", f"label=com.docker.compose.project={name}"],
                          capture_output=True, text=True, timeout=30).stdout.strip()


@pytest.mark.skipif(not docker_works(), reason="Docker isn't running on this machine")
def test_compose_project_runs_pgvector_on_a_free_port_and_always_cleans_up(tmp_path):
    """Module 32's set-up: pgvector/pgvector:pg17 through Compose, the shared chunks table with
    an HNSW index, a nearest-neighbour query, and nothing left behind."""
    import numpy as np
    import psycopg
    from pgvector.psycopg import register_vector

    from course.testing import compose_project

    (tmp_path / "compose.yaml").write_text(PGVECTOR)
    password = "grader-secret"
    with compose_project(tmp_path, publish={"db": 5432}, env={"POSTGRES_PASSWORD": password}) as project:
        port = project.port("db", 5432)
        assert port > 0  # a free port the operating system chose (5432 may be the learner's own)
        name = project.name
        url = f"postgresql://postgres:{password}@127.0.0.1:{port}/postgres"
        with psycopg.connect(url, autocommit=True) as conn:
            conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
            register_vector(conn)
            conn.execute("CREATE TABLE chunks (id text PRIMARY KEY, lesson text NOT NULL, "
                         "title text NOT NULL, track text NOT NULL, text text NOT NULL, "
                         "embedding vector(384) NOT NULL)")
            conn.execute("CREATE INDEX ON chunks USING hnsw (embedding vector_cosine_ops)")
            rng = np.random.default_rng(0)
            vectors = rng.normal(size=(3, 384)).astype(np.float32)
            vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
            for n, vec in enumerate(vectors):
                conn.execute("INSERT INTO chunks VALUES (%s, 'git-undo', 'Undo', 'Git', %s, %s)",
                             (f"git-undo#{n}", f"chunk {n}", vec))
            best = conn.execute("SELECT id, 1 - (embedding <=> %s) FROM chunks "
                                "ORDER BY embedding <=> %s LIMIT 1", (vectors[2], vectors[2])).fetchone()
        assert best[0] == "git-undo#2" and round(best[1], 2) == 1.0
        assert project_containers(name)
    assert not project_containers(name)  # down -v ran: containers, network and volume are gone


@pytest.mark.skipif(not docker_works(), reason="Docker isn't running on this machine")
def test_compose_project_cleans_up_after_a_failing_check(tmp_path):
    from course.testing import FriendlyFailure, compose_project

    (tmp_path / "compose.yaml").write_text(PGVECTOR)
    with pytest.raises(ZeroDivisionError):
        with compose_project(tmp_path, publish={"db": 5432}, env={"POSTGRES_PASSWORD": "x"}) as project:
            name = project.name
            1 / 0
    assert not project_containers(name)
    (tmp_path / "compose.yaml").write_text(PGVECTOR.replace("pg_isready -U postgres", "exit 1")
                                           .replace("retries: 60", "retries: 2"))
    with pytest.raises(FriendlyFailure) as caught:
        with compose_project(tmp_path, publish={"db": 5432}, env={"POSTGRES_PASSWORD": "x"}, wait=20):
            pass
    assert "didn't get every service running" in caught.value.friendly
