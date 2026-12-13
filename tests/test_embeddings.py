"""course.embeddings (the pinned embedding model), the frozen corpus, `course models`, and the CI
steps that cache the model.

The model is real (BAAI/bge-small-en-v1.5 at a pinned revision): these tests need it in the
Hugging Face cache, as CI's platform workflow puts it there (`uv run course models`).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import numpy as np
import pytest
import yaml

from course import embeddings
from course.testing import FriendlyFailure

ROOT = Path(__file__).resolve().parents[1]


def run_course(*args: str, env: dict | None = None, cwd: Path = ROOT) -> subprocess.CompletedProcess:
    full = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "NO_COLOR": "1", **(env or {})}
    return subprocess.run([sys.executable, "-m", "course", *args], cwd=cwd, env=full,
                          capture_output=True, text=True, timeout=300)


# ---------------------------------------------------------------------------------------------
# The model


def test_the_model_is_pinned():
    assert embeddings.MODEL == "BAAI/bge-small-en-v1.5"
    assert re.fullmatch(r"[0-9a-f]{40}", embeddings.REVISION)
    assert embeddings.DIMENSIONS == 384


def test_embed_gives_normalised_vectors_that_rank_by_meaning():
    texts = ["How do I undo my last commit?",
             "git revert makes a new commit that undoes an earlier one",
             "A dictionary maps keys to values"]
    v = embeddings.embed(texts)
    assert v.shape == (3, 384) and v.dtype == np.float32
    assert np.allclose(np.linalg.norm(v, axis=1), 1, atol=1e-4)
    scores = v[1:] @ v[0]
    assert scores[0] > scores[1] + 0.2, scores  # rankings and margins, never exact floats
    assert embeddings.embed("A dictionary maps keys to values").shape == (1, 384)
    assert embeddings.embed([]).shape == (0, 384)
    with pytest.raises(TypeError):
        embeddings.embed([1, 2])


def test_embed_works_out_each_text_once(monkeypatch):
    calls = []

    class Model:
        def encode(self, texts, **kwargs):
            calls.append(list(texts))
            assert kwargs["normalize_embeddings"] is True
            return np.ones((len(texts), 384), dtype=np.float32) / np.sqrt(384)

    monkeypatch.setattr(embeddings, "load_model", lambda: Model())
    monkeypatch.setattr(embeddings, "_vectors", {})
    first = embeddings.embed(["a", "b", "a"])
    again = embeddings.embed(["b", "c"])
    assert calls == [["a", "b"], ["c"]]  # "b" was already known, and "a" twice is one text
    assert first.shape == (3, 384) and again.shape == (2, 384)
    with pytest.raises(ValueError):  # the cached rows are read-only: a caller can't spoil them
        embeddings._vectors["a"][0] = 5.0


def test_threads(monkeypatch):
    monkeypatch.setenv(embeddings.THREADS_VARIABLE, "3")
    assert embeddings.threads() == 3
    monkeypatch.setenv(embeddings.THREADS_VARIABLE, "lots")
    monkeypatch.setattr(os, "cpu_count", lambda: 8)
    assert embeddings.threads() == 2
    monkeypatch.setattr(os, "cpu_count", lambda: 2)
    assert embeddings.threads() == 1


def test_no_model_and_offline_fails_kindly(tmp_path):
    """With an empty cache and HF_HUB_OFFLINE=1, a check gets a FriendlyFailure that names the fix."""
    code = ("from course.embeddings import embed\n"
            "from course.testing import FriendlyFailure\n"
            "try:\n    embed(['hello'])\n"
            "except FriendlyFailure as err:\n    print('FRIENDLY', err.friendly)\n")
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "HF_HOME": str(tmp_path / "hf"),
           "HF_HUB_OFFLINE": "1"}
    r = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True,
                       timeout=300)
    assert "FRIENDLY" in r.stdout, r.stdout + r.stderr
    assert "uv run course models" in r.stdout and "HF_HUB_OFFLINE" in r.stdout


def test_importing_the_course_never_imports_torch():
    """Modules 25-30 must not pay for PyTorch: only asking for a vector loads it."""
    code = ("import sys\nimport course.cli, course.fake_llm, course.live, course.testing, "
            "course.embeddings\nprint('torch' in sys.modules, 'sentence_transformers' in sys.modules)")
    r = subprocess.run([sys.executable, "-c", code], env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
                       capture_output=True, text=True, timeout=120)
    assert r.stdout.split() == ["False", "False"], r.stdout + r.stderr


# ---------------------------------------------------------------------------------------------
# `uv run course models`


def test_course_models_is_idempotent():
    embeddings.load_model()  # the model is in the cache (CI downloads it first)
    r = run_course("models")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "already here" in r.stdout and embeddings.REVISION in r.stdout and "MB" in r.stdout


def test_course_models_offline_with_nothing_cached_says_what_to_do(tmp_path):
    r = run_course("models", env={"HF_HOME": str(tmp_path / "hf"), "HF_HUB_OFFLINE": "1"})
    assert r.returncode == 1
    assert "HF_HUB_OFFLINE" in r.stderr and "uv run course models" in r.stderr
    assert "Traceback" not in r.stderr


def tiny_course(root: Path, started: list[str]) -> Path:
    (root / "curriculum.toml").write_text(
        '[[module]]\nslug = "git-commits"\ntitle = "Commits"\n\n'
        '[[module]]\nslug = "llm-embeddings"\ntitle = "Embeddings"\nneeds_models = true\n'
        'live_needs = ["LLM_EMBED_MODEL"]\n')
    for slug in started:
        (root / "work" / slug).mkdir(parents=True)
    return root


@pytest.mark.parametrize("started, needed", [([], "false"), (["git-commits"], "false"),
                                             (["git-commits", "llm-embeddings"], "true")])
def test_course_models_needed_reads_needs_models(tmp_path, started, needed):
    root = tiny_course(tmp_path, started)
    r = run_course("models", "--needed", "--course-root", str(root), "--work-root", str(root),
                   cwd=root)
    assert r.returncode == 0, r.stderr
    lines = dict(line.split("=", 1) for line in r.stdout.split())
    assert lines["needed"] == needed
    assert lines["cache-key"] == f"hf-BAAI--bge-small-en-v1.5-{embeddings.REVISION}"


def test_curriculum_fields_for_the_retrieval_modules(tmp_path):
    from course.config import load_curriculum

    modules = {m.slug: m for m in load_curriculum(tiny_course(tmp_path, []))}
    assert modules["llm-embeddings"].needs_models is True
    assert modules["llm-embeddings"].live_needs == ("LLM_EMBED_MODEL",)
    assert modules["git-commits"].needs_models is False and modules["git-commits"].live_needs == ()


# ---------------------------------------------------------------------------------------------
# CI: both workflows cache the model and grade offline


@pytest.mark.parametrize("name, grade", [("check.yml", "course ci"), ("platform.yml", "pytest")])
def test_workflows_cache_the_model_and_grade_offline(name, grade):
    flow = yaml.safe_load((ROOT / ".github" / "workflows" / name).read_text())
    assert flow["env"]["HF_HOME"]
    steps = next(iter(flow["jobs"].values()))["steps"]
    runs = [s.get("run", "") for s in steps]
    needed = next(i for i, r in enumerate(runs) if "course models --needed" in r)
    cache = next(i for i, s in enumerate(steps) if str(s.get("uses", "")).startswith("actions/cache"))
    fetch = next(i for i, r in enumerate(runs) if re.search(r"course models\s*$", r.strip()))
    graded = next(i for i, r in enumerate(runs) if grade in r)
    assert needed < cache < fetch < graded
    assert steps[cache]["with"] == {"path": "${{ env.HF_HOME }}",
                                    "key": "${{ steps.models.outputs.cache-key }}"}
    assert steps[graded]["env"]["HF_HUB_OFFLINE"] == "1"


def test_learners_ci_installs_pytorch_only_when_a_started_module_needs_it():
    """Git-only learners' CI stays as fast as before: the retrieval group waits for --needed."""
    steps = yaml.safe_load((ROOT / ".github/workflows/check.yml").read_text())["jobs"]["check"]["steps"]
    assert next(s for s in steps if s.get("name") == "Install")["run"].strip() == "uv sync --frozen"
    rest = [s for s in steps if "--group retrieval" in s.get("run", "")]
    assert len(rest) == 1 and rest[0]["run"].strip() == "uv sync --frozen --group retrieval"
    assert rest[0]["if"] == "steps.models.outputs.needed == 'true'"
    for s in steps:
        if "uv run" in s.get("run", ""):
            assert "uv run --no-sync" in s["run"], s["run"]
    for s in steps:
        if ("models" in s.get("name", "").lower() or "PyTorch" in s.get("name", "")) and s.get("id") != "models":
            assert s["if"] == "steps.models.outputs.needed == 'true'", s
    platform = yaml.safe_load((ROOT / ".github/workflows/platform.yml").read_text())["jobs"]["test"]["steps"]
    assert any(s.get("run", "").startswith("uv sync --frozen --all-groups") for s in platform)


def test_the_retrieval_group_is_installed_only_on_demand_and_never_on_intel_macs():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())
    groups = project["dependency-groups"]
    defaults = project["tool"]["uv"]["default-groups"]
    assert "retrieval" not in defaults and sorted(defaults) == sorted(set(groups) - {"retrieval"})
    names = {re.match(r"[\w-]+", d).group(0): d for d in groups["retrieval"]}
    assert set(names) == {"torch", "sentence-transformers"}
    for spec in names.values():
        assert spec.endswith("; sys_platform != 'darwin' or platform_machine != 'x86_64'"), spec
    assert {"psycopg[binary]", "pgvector"} <= {re.match(r"[\w\[\]-]+", d).group(0) for d in groups["llm"]}
    lock = (ROOT / "uv.lock").read_text()
    assert "torch-2" in lock and "manylinux_2_28_x86_64" in lock and "win_amd64" in lock


# ---------------------------------------------------------------------------------------------
# Installing the retrieval group when a module needs it, and refusing on Intel Macs


@pytest.fixture
def retrieval_course(tmp_path, monkeypatch):
    """A tiny course with a needs_models module, and a fake `uv` so nothing is downloaded."""
    from course import cli

    root = tmp_path / "course"
    (root / "modules" / "llm-embeddings").mkdir(parents=True)
    (root / "modules" / "git-commits").mkdir(parents=True)
    (root / "modules" / "llm-rag").mkdir(parents=True)
    tiny_course(root, [])
    with (root / "curriculum.toml").open("a") as f:
        f.write('\n[[module]]\nslug = "llm-rag"\ntitle = "RAG"\nneeds_models = true\n')
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.delenv("UV_HTTP_TIMEOUT", raising=False)
    monkeypatch.setattr(embeddings, "intel_mac", lambda: False)
    state = {"installed": False, "runs": []}
    monkeypatch.setattr(embeddings, "retrieval_installed", lambda: state["installed"])
    monkeypatch.setattr(cli.shutil, "which", lambda name: "/usr/bin/uv" if name == "uv" else None)

    def fake_run(cmd, **kwargs):
        if cmd[:2] == ["/usr/bin/uv", "sync"]:
            state["runs"].append((cmd, kwargs.get("cwd")))
            state["timeout"] = (kwargs.get("env") or {}).get("UV_HTTP_TIMEOUT")
            state["installed"] = state.get("works", True)
            return subprocess.CompletedProcess(cmd, 0 if state["installed"] else 2)
        return real_run(cmd, **kwargs)

    real_run = subprocess.run
    monkeypatch.setattr(cli.subprocess, "run", fake_run)

    def course(*args):
        return cli.main([*args, "--course-root", str(root), "--work-root", str(root)])

    return root, state, course


def test_start_installs_the_retrieval_group_first(retrieval_course, capsys):
    root, state, course = retrieval_course
    assert course("start", "llm-embeddings") == 0
    out = capsys.readouterr().out
    assert "installing PyTorch (CPU-only) and sentence-transformers" in out and "1 GB" in out
    assert "$ uv sync --group retrieval" in out and "Started" in out
    assert state["runs"] == [(["/usr/bin/uv", "sync", "--group", "retrieval"], root)]
    assert state["timeout"] == "300"  # PyTorch's wheel outlasts uv's 30-second default
    assert (root / "work" / "llm-embeddings").is_dir()
    assert course("start", "llm-embeddings") == 0 and len(state["runs"]) == 1  # already there


def test_a_learners_own_uv_timeout_wins(retrieval_course, monkeypatch):
    root, state, course = retrieval_course
    monkeypatch.setenv("UV_HTTP_TIMEOUT", "900")
    assert course("start", "llm-embeddings") == 0 and state["timeout"] == "900"


def test_start_of_other_modules_installs_nothing(retrieval_course):
    root, state, course = retrieval_course
    assert course("start", "git-commits") == 0 and state["runs"] == []


def test_a_failed_install_says_what_to_run_and_doesnt_start(retrieval_course, capsys):
    root, state, course = retrieval_course
    state["works"] = False
    assert course("start", "llm-embeddings") == 1
    assert "run `uv sync --group retrieval` yourself" in capsys.readouterr().err
    assert not (root / "work" / "llm-embeddings").exists()


def test_check_puts_a_removed_group_back_once(retrieval_course, capsys):
    root, state, course = retrieval_course
    (root / "work" / "llm-embeddings").mkdir(parents=True)
    (root / "work" / "llm-rag").mkdir(parents=True)
    course("check")
    out = capsys.readouterr().out
    assert out.count("a plain `uv sync`, or rebuilding a Codespace, removes them") == 1
    assert len(state["runs"]) == 1  # one install for both modules
    course("check")  # installed now: nothing more to do
    assert len(state["runs"]) == 1


def test_a_failed_install_during_check_is_tried_once(retrieval_course, capsys):
    root, state, course = retrieval_course
    state["works"] = False
    (root / "work" / "llm-embeddings").mkdir(parents=True)
    (root / "work" / "llm-rag").mkdir(parents=True)
    course("check")
    assert len(state["runs"]) == 1
    assert capsys.readouterr().err.count("run `uv sync --group retrieval` yourself") == 1


def test_in_ci_it_only_says_what_to_run(retrieval_course, monkeypatch, capsys):
    root, state, course = retrieval_course
    monkeypatch.setenv("CI", "true")
    (root / "work" / "llm-embeddings").mkdir(parents=True)
    (root / "work" / "llm-rag").mkdir(parents=True)
    course("check")
    assert capsys.readouterr().err.count("uv sync --group retrieval") == 1 and state["runs"] == []


def test_intel_macs_check_grades_the_rest_and_refuses_the_retrieval_modules(
        retrieval_course, monkeypatch, capsys):
    root, state, course = retrieval_course
    for slug in ("git-commits", "llm-embeddings", "llm-rag"):
        (root / "work" / slug).mkdir(parents=True)
    monkeypatch.setattr(embeddings, "intel_mac", lambda: True)
    json_path = root / "report.json"
    assert course("check", "--json", str(json_path)) == 1
    graded = [m["slug"] for m in json.loads(json_path.read_text())["modules"]]
    assert graded == ["git-commits"]
    assert capsys.readouterr().err.count("Intel Macs") == 1
    assert course("check", "llm-rag") == 1
    assert state["runs"] == []


@pytest.mark.parametrize("command", [["start", "llm-embeddings"], ["live", "llm-embeddings"],
                                     ["fake-llm", "llm-embeddings"]])
def test_intel_macs_are_refused_kindly(retrieval_course, monkeypatch, capsys, command):
    root, state, course = retrieval_course
    (root / "modules" / "llm-embeddings" / "fake_llm.json").write_text('{"default": {"text": "hi"}}')
    if command[0] != "start":
        (root / "work" / "llm-embeddings").mkdir(parents=True)
    monkeypatch.setattr(embeddings, "intel_mac", lambda: True)
    assert course(*command) == 1
    err = capsys.readouterr().err
    assert "Intel Macs" in err and "Codespace" in err and "Modules up to 30" in err
    assert state["runs"] == []
    if command[0] == "start":
        assert not (root / "work" / "llm-embeddings").exists()
        assert course("start", "git-commits") == 0  # every other module is unaffected


def test_intel_mac_detection(monkeypatch):
    import platform

    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(platform, "machine", lambda: "x86_64")
    assert embeddings.intel_mac()
    with pytest.raises(FriendlyFailure, match="Intel Macs"):
        embeddings.load_model.__wrapped__()
    monkeypatch.setattr(platform, "machine", lambda: "arm64")
    assert not embeddings.intel_mac()
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(platform, "machine", lambda: "x86_64")
    assert not embeddings.intel_mac()


def test_retrieval_installed_here():
    """The platform tests' environment has every group (platform.yml: --all-groups)."""
    assert embeddings.retrieval_installed()


def test_upgrade_delivers_the_corpus():
    from course.cli import COURSE_OWNED

    assert "data" in COURSE_OWNED


# ---------------------------------------------------------------------------------------------
# The frozen corpus


def test_the_corpus_is_a_frozen_snapshot_of_eight_lessons():
    lessons = embeddings.load_corpus()
    assert [lesson["slug"] for lesson in lessons] == [
        "git-commits", "git-branches", "git-undo", "git-conflicts",
        "python-functions", "python-dicts", "python-errors", "python-testing"]
    curriculum = {m["slug"]: m for m in tomllib.loads((ROOT / "curriculum.toml").read_text())["module"]}
    for lesson in lessons:
        assert set(lesson) == {"slug", "title", "track", "text"}
        assert lesson["title"] == curriculum[lesson["slug"]]["title"]
        assert lesson["track"] == curriculum[lesson["slug"]]["track"]
        assert lesson["text"].startswith("# ") and "## " in lesson["text"]
    size = embeddings.CORPUS_FILE.stat().st_size
    assert 150_000 <= size <= 200_000, size
    readme = (ROOT / "data" / "README.md").read_text()
    assert "frozen" in readme.lower() and "course-lessons.jsonl" in readme


def test_the_corpus_file_is_one_json_object_per_line():
    lines = embeddings.CORPUS_FILE.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 8 and all(isinstance(json.loads(line), dict) for line in lines)
