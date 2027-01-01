"""Platform behaviour (CI, tampering, upgrade, progress, init), independent of
any one module's content. Modules are solved via tests/solutions/."""

from __future__ import annotations

import os
import subprocess
import sys

from helpers import ROOT, commit_all, course, git, set_setting, start

from course.grading import NOT_STARTED as TODO
from course.grading import PASSED as DONE
from course.grading import PROJECT as BUSY
from solutions import python_functions


def test_fresh_copy_is_green(learner):
    r = course(learner, "ci")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Nothing started yet" in r.stdout
    assert "official tests" in r.stdout  # CI used the pinned upstream, not local files


def test_template_repo_uses_its_own_tests(upstream):
    r = subprocess.run(
        [sys.executable, "-m", "course", "ci"], cwd=upstream, capture_output=True, text=True,
        env={**os.environ, "COURSE_IS_TEMPLATE": "true", "PYTHONPATH": str(upstream / "src")},
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert "own tests" in r.stdout


def test_quiz_gates_the_project(learner):
    course(learner, "start", "python-functions")
    r = course(learner, "check", "python-functions")
    assert r.returncode == 1
    assert "project is graded once the quiz passes" in r.stdout


def test_tampered_local_tests_are_ignored_in_ci(learner):
    start(learner, "python-functions")
    python_functions.solve(learner)
    assert course(learner, "check", "python-functions").returncode == 0

    # A wrong answer plus gutted local tests: passes locally, but CI uses the pinned upstream.
    python_functions.break_it(learner)
    tests_dir = learner / "modules/python-functions/tests"
    for f in tests_dir.glob("test_*.py"):
        f.unlink()
    (tests_dir / "test_task1_everything.py").write_text('"""Everything"""\ndef test_everything():\n    assert True\n')
    assert course(learner, "check", "python-functions").returncode == 0
    commit_all(learner, "Sneaky")
    r = course(learner, "ci")
    assert r.returncode == 1, r.stdout
    assert "project to finish" in r.stdout


def test_upgrade_replaces_course_files_only(learner, upstream):
    course(learner, "init", "--repo", "ada/my-course")
    start(learner, "python-functions")
    python_functions.solve(learner)
    commit_all(learner, "My work")
    solution = (learner / "work/python-functions/solution.py").read_text()
    own_workflow = learner / ".github/workflows/package-ci.yml"
    own_workflow.parent.mkdir(parents=True, exist_ok=True)
    own_workflow.write_text("name: My package\n")
    evals = learner / ".github/workflows/evals.yml"  # module 36's regression gate
    evals.write_text("name: Evals\n")
    commit_all(learner, "My workflows")

    lesson = upstream / "modules/python-functions/lesson.md"
    lesson.write_text(lesson.read_text() + "\nNew section in v0.2.0.\n")
    set_setting(upstream, "version", "v0.2.0")
    commit_all(upstream, "Course v0.2.0")
    git(upstream, "tag", "v0.2.0")

    r = course(learner, "upgrade")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "New section in v0.2.0." in (learner / "modules/python-functions/lesson.md").read_text()
    assert (learner / "work/python-functions/solution.py").read_text() == solution
    assert own_workflow.read_text() == "name: My package\n"  # a learner's own workflows survive
    assert evals.read_text() == "name: Evals\n"
    assert (learner / ".github/workflows/check.yml").is_file()  # the course's own are delivered
    settings = (learner / "course.toml").read_text()
    assert 'version = "v0.2.0"' in settings and 'repo = "ada/my-course"' in settings
    assert 'upstream = "' + str(upstream) in settings  # learner's own settings kept
    assert "ada/my-course/progress" in (learner / "README.md").read_text()
    assert "work/ folder was not touched" in r.stdout  # no starter changed, so nothing to refresh


def release(upstream, version="v0.2.0"):
    set_setting(upstream, "version", version)
    commit_all(upstream, f"Course {version}")
    git(upstream, "tag", version)


def test_upgrade_refreshes_given_files_the_learner_never_changed(learner, upstream):
    """A fixed starter file (like the shared assistant.py) reaches a module already started."""
    start(learner, "python-functions")
    commit_all(learner, "Started")
    starter = upstream / "modules/python-functions/starter"
    fixed = (starter / "solution.py").read_text() + "\n# Fixed in v0.2.0.\n"
    (starter / "solution.py").write_text(fixed)
    (starter / "data.txt").write_text("new in v0.2.0\n")
    other = upstream / "modules/docker/starter"  # a module the learner hasn't started
    (other / "new.txt").write_text("x\n")
    release(upstream)

    r = course(learner, "upgrade")
    assert r.returncode == 0, r.stdout + r.stderr
    assert (learner / "work/python-functions/solution.py").read_text() == fixed
    assert (learner / "work/python-functions/data.txt").read_text() == "new in v0.2.0\n"
    assert "work/python-functions/solution.py" in r.stdout
    assert "work/python-functions/data.txt" in r.stdout
    assert "work/ folder was not touched" not in r.stdout
    assert not (learner / "work/docker").exists()  # never starts a module


def test_upgrade_keeps_a_given_file_the_learner_edited(learner, upstream):
    start(learner, "python-functions")
    python_functions.solve(learner)
    commit_all(learner, "My work")
    mine = (learner / "work/python-functions/solution.py").read_bytes()
    starter = upstream / "modules/python-functions/starter"
    (starter / "solution.py").write_text((starter / "solution.py").read_text() + "\n# Fixed.\n")
    release(upstream)

    r = course(learner, "upgrade")
    assert r.returncode == 0, r.stdout + r.stderr
    assert (learner / "work/python-functions/solution.py").read_bytes() == mine
    assert "yours was kept" in r.stdout
    assert "git diff -- modules/python-functions/starter/solution.py" in r.stdout


def test_a_starter_file_the_learner_deleted_stays_deleted(tmp_path):
    from course.cli import _starter_files, refresh_starters

    starter = tmp_path / "modules/demo/starter"
    starter.mkdir(parents=True)
    (starter / "a.py").write_text("old\n")
    (tmp_path / "work/demo").mkdir(parents=True)  # started, then a.py deleted by the learner
    old = _starter_files(tmp_path)
    (starter / "a.py").write_text("new\n")
    assert refresh_starters(tmp_path, old) == {"updated": [], "added": [], "kept": []}
    assert not (tmp_path / "work/demo/a.py").exists()


def add_quiz_question(module_dir, qid="q2"):
    """The course adds a question to a module's quiz after a learner started it."""
    import yaml
    from course import quiz

    path = module_dir / "quiz.yaml"
    data = yaml.safe_load(path.read_text())
    data["questions"].append({
        "id": qid, "type": "choice", "prompt": "Pick b", "options": {"a": "No", "b": "Yes"},
        "salt": "testsalt", "answers": [quiz.answer_hash("testsalt", qid, "b")],
    })
    path.write_text(yaml.safe_dump(data))


def test_upgrade_adds_new_quiz_questions_to_answer_sheets(learner, upstream):
    start(learner, "python-functions")  # answers q1
    commit_all(learner, "My answers")
    add_quiz_question(upstream / "modules/python-functions")
    set_setting(upstream, "version", "v0.2.0")
    commit_all(upstream, "Course v0.2.0")
    git(upstream, "tag", "v0.2.0")

    r = course(learner, "upgrade")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "python-functions: q2" in r.stdout
    sheet = (learner / "work/python-functions/quiz.yaml").read_text()
    assert sheet.startswith("q1: yes\n")  # the learner's answer is untouched
    assert "# q2. Pick b" in sheet and "#     b) Yes" in sheet and sheet.rstrip().endswith("q2:")
    assert "work/ folder was not touched" not in r.stdout  # it was, a little: say so


def test_check_adds_a_question_missing_from_the_sheet(learner):
    """A learner who upgraded before upgrades added questions: check adds the line instead."""
    start(learner, "python-functions")
    add_quiz_question(learner / "modules/python-functions")
    commit_all(learner, "Upgraded the course")
    sheet = learner / "work/python-functions/quiz.yaml"

    course(learner, "ci")  # CI grades what was pushed (against the upstream) and writes nothing
    assert sheet.read_text() == "q1: yes\n"

    r = course(learner, "check", "python-functions")
    assert r.returncode == 1
    assert "python-functions quiz gained q2" in r.stdout
    assert "q2 (no answer yet)" in r.stdout
    assert sheet.read_text().startswith("q1: yes\n") and sheet.read_text().rstrip().endswith("q2:")

    sheet.write_text(sheet.read_text().rstrip() + " b\n")  # answer it: "q2: b"
    r = course(learner, "check", "python-functions")
    assert "gained" not in r.stdout  # added once, never again
    assert "Quiz: 2/2" in r.stdout


def test_a_full_answer_sheet_is_left_alone(learner):
    from course import quiz

    start(learner, "python-functions")
    sheet = learner / "work/python-functions/quiz.yaml"
    before = sheet.read_text()
    assert quiz.add_missing_questions(learner / "modules/python-functions", sheet.parent) == []
    assert sheet.read_text() == before
    assert quiz.add_missing_questions(learner / "modules/python-functions", learner / "work/none") == []


def test_upgrade_refuses_with_uncommitted_changes(learner):
    (learner / "work/notes.txt").write_text("wip")
    r = course(learner, "upgrade")
    assert r.returncode == 1 and "uncommitted" in r.stdout


def test_progress_is_published_to_its_own_branch(learner, tmp_path):
    start(learner, "python-functions")
    python_functions.solve(learner)
    commit_all(learner, "Done")
    main_before = git(learner, "rev-parse", "main").strip()

    out = tmp_path / "progress-out"
    course(learner, "ci", "--progress-dir", str(out))
    assert {"progress.svg", "PROGRESS.md", "progress.json"} <= {p.name for p in out.iterdir()}
    r = course(learner, "publish-progress", str(out))
    assert r.returncode == 0, r.stdout + r.stderr

    origin = tmp_path / "origin.git"
    files = git(origin, "ls-tree", "--name-only", "progress").split()
    assert "progress.svg" in files and "PROGRESS.md" in files
    from course.config import load_curriculum

    required = sum(1 for m in load_curriculum(ROOT) if not m.optional)
    assert f"1 / {required} modules complete" in git(origin, "show", "progress:PROGRESS.md")
    assert git(learner, "rev-parse", "main").strip() == main_before  # main untouched
    assert "unchanged" in course(learner, "publish-progress", str(out)).stdout


def test_check_warns_about_uncommitted_work(learner):
    start(learner, "python-functions")
    python_functions.solve(learner)
    r = course(learner, "check", "python-functions")
    assert r.returncode == 0 and "Not committed yet" in r.stdout and "solution.py" in r.stdout
    commit_all(learner, "Done")
    assert "Not committed yet" not in course(learner, "check", "python-functions").stdout


def test_complete_line_asks_to_commit_and_push_only_while_something_is_left(learner):
    start(learner, "python-functions")
    python_functions.solve(learner)
    ask = "Commit and push to make it official"
    done = "Your work is committed and pushed"

    r = course(learner, "check", "python-functions")  # saved, not committed
    assert "Module complete" in r.stdout and ask in r.stdout and done not in r.stdout, r.stdout

    commit_all(learner, "Done")  # committed, not pushed
    r = course(learner, "check", "python-functions")
    assert "Module complete" in r.stdout and ask in r.stdout and done not in r.stdout, r.stdout
    assert "Not committed yet" not in r.stdout

    git(learner, "push", "-q", "origin", "main")  # nothing left
    r = course(learner, "check", "python-functions")
    assert "Module complete" in r.stdout and done in r.stdout and ask not in r.stdout, r.stdout

    (learner / "work/python-functions/notes.txt").write_text("one more thing\n")  # new change
    r = course(learner, "check", "python-functions")
    assert ask in r.stdout and done not in r.stdout, r.stdout


def test_complete_line_asks_for_a_push_of_course_toml_too(learner):
    start(learner, "python-functions")
    python_functions.solve(learner)
    commit_all(learner, "Done")
    git(learner, "push", "-q", "origin", "main")
    course(learner, "init", "--repo", "ada/my-course")
    commit_all(learner, "Name my repo")  # committed, but only course.toml / README.md changed
    r = course(learner, "check", "python-functions")
    assert "Commit and push to make it official" in r.stdout, r.stdout


def test_complete_line_still_asks_when_the_repo_has_no_remote(learner):
    start(learner, "python-functions")
    python_functions.solve(learner)
    commit_all(learner, "Done")
    git(learner, "remote", "remove", "origin")
    r = course(learner, "check", "python-functions")
    assert "Commit and push to make it official" in r.stdout, r.stdout


def test_init_rejects_placeholders_and_accepts_urls(learner):
    assert course(learner, "init", "--repo", "your-name/your-repo").returncode == 1
    assert course(learner, "init", "--repo", "not a repo").returncode == 1
    r = course(learner, "init", "--repo", "https://github.com/ada/my-course")
    assert r.returncode == 0 and 'repo = "ada/my-course"' in (learner / "course.toml").read_text()


def test_every_module_solution_passes_and_ci_is_green(learner):
    """Each module's reference solution completes it, and CI agrees once committed."""
    from solutions import (
        git_branches, git_capstone, git_commits, git_conflicts, git_pull_requests, git_remotes, git_undo,
        git_bisect, git_rebase, python_classes, python_dicts, python_errors, python_files, python_lists,
        git_releases, python_async, python_capstone, python_http, python_packages, python_pydantic,
        python_sql, python_testing, python_text, workspace,
    )

    for slug, sol in [("workspace", workspace), ("git-commits", git_commits),
                      ("git-branches", git_branches), ("git-pull-requests", git_pull_requests),
                      ("git-conflicts", git_conflicts), ("git-remotes", git_remotes),
                      ("git-capstone", git_capstone),
                      ("python-functions", python_functions), ("python-lists", python_lists),
                      ("git-undo", git_undo), ("python-dicts", python_dicts), ("python-text", python_text),
                      ("python-files", python_files), ("python-errors", python_errors),
                      ("python-testing", python_testing), ("git-rebase", git_rebase),
                      ("python-packages", python_packages), ("python-classes", python_classes),
                      ("python-sql", python_sql), ("git-bisect", git_bisect),
                      ("python-http", python_http), ("python-pydantic", python_pydantic),
                      ("python-async", python_async), ("git-releases", git_releases),
                      ("python-capstone", python_capstone)]:
        # The Docker modules are in test_platform_docker.py: they need Docker and, on a Mac,
        # a folder Docker can see.
        start(learner, slug)
        sol.solve(learner)
        commit_all(learner, f"{slug}: done") if git(learner, "status", "--porcelain").strip() else None
        r = course(learner, "check", slug)
        assert r.returncode == 0, f"{slug}:\n{r.stdout}"
    assert course(learner, "ci").returncode == 0


def test_optional_module_is_labelled_and_skipped_by_next(learner):
    """An optional module shows '(optional)' and 'Next' passes over it."""
    cur = learner / "curriculum.toml"
    text = cur.read_text()
    first = text.index('slug = "workspace"')
    cur.write_text(text[:first] + 'optional = true\n' + text[first:])
    r = course(learner, "status")
    assert "Your workspace (optional)" in r.stdout, r.stdout
    assert "Next:  uv run course start git-commits" in r.stdout, r.stdout


def _status_output(monkeypatch, capsys, modules):
    """`course status` over built results: (slug, track, optional, status) per module."""
    from course import cli, grading
    from course.config import Module

    results = [grading.ModuleResult(Module(slug=s, title=s.title(), track=t, optional=o), status)
               for s, t, o, status in modules]
    monkeypatch.setattr(cli, "_roots", lambda args: None)
    monkeypatch.setattr(cli, "_grade_all", lambda roots: results)
    cli.cmd_status(None)
    return capsys.readouterr().out




def test_next_points_into_an_optional_track_the_learner_started(monkeypatch, capsys):
    """Once every required module has passed, a learner inside an optional track still gets
    a pointer: the first unfinished module of that track, not of an untouched one."""
    out = _status_output(monkeypatch, capsys, [
        ("a", "Core", False, DONE), ("extra", "Core", True, TODO),
        ("i1", "Interview prep", True, TODO), ("i2", "Interview prep", True, TODO),
        ("a1", "Agents", True, DONE), ("a2", "Agents", True, TODO), ("a3", "Agents", True, TODO)])
    assert "Next:  uv run course start a2" in out, out
    out = _status_output(monkeypatch, capsys, [
        ("a", "Core", False, DONE), ("a1", "Agents", True, DONE), ("a2", "Agents", True, BUSY)])
    assert "Next:  uv run course check a2" in out, out


def test_required_work_comes_before_an_optional_track(monkeypatch, capsys):
    out = _status_output(monkeypatch, capsys, [
        ("a", "Core", False, DONE), ("b", "Core", False, TODO), ("a1", "Agents", True, BUSY)])
    assert "Next:  uv run course start b" in out, out


def test_finishing_the_required_modules_names_the_optional_tracks(monkeypatch, capsys):
    """An optional module inside a required track is a skip, not a track to suggest."""
    out = _status_output(monkeypatch, capsys, [
        ("a", "Core", False, DONE), ("extra", "Core", True, TODO),
        ("i1", "Interview prep", True, TODO), ("a1", "Agents", True, TODO)])
    assert "Every required module is complete." in out, out
    assert "Optional track, Interview prep:  uv run course start i1" in out, out
    assert "Optional track, Agents:  uv run course start a1" in out, out
    assert "extra" not in out.split("complete.")[-1], out
    out = _status_output(monkeypatch, capsys, [
        ("a", "Core", False, DONE), ("extra", "Core", True, TODO), ("a1", "Agents", True, DONE)])
    assert "Every module is complete." in out and "Optional track" not in out, out


def test_progress_counts_only_required_modules_and_stars_optional_ones():
    from course.progress import render_markdown, render_svg

    def mod(slug, passed, optional=False):
        return {"slug": slug, "title": slug.title(), "status": "passed" if passed else "not started",
                "passed": passed, "optional_module": optional, "quiz": None,
                "tests": {"passed": 0, "total": 0}, "optional": {"done": 0, "total": 0}}

    report = {"course_version": "test", "modules": [
        mod("a", True), mod("sql", True, optional=True), mod("docker", False, optional=True), mod("b", False)]}
    md = render_markdown(report)
    assert "**1 / 2 modules complete.**" in md  # optional modules don't count
    assert "Next up: **B**" in md               # the skipped optional one isn't 'next'
    assert "Sql *(optional)*" in md and "⭐" in md.split("Sql *(optional)*")[1].split("\n")[0]
    assert "1 / 2 modules" in render_svg(report)


def test_check_timeout_defaults_and_can_be_raised(tmp_path):
    """Modules that build Docker images need longer than the default 120 seconds."""
    from course.config import load_curriculum

    (tmp_path / "curriculum.toml").write_text(
        '[[module]]\nslug = "a"\ntitle = "A"\n\n[[module]]\nslug = "b"\ntitle = "B"\ncheck_timeout = 600\n'
    )
    a, b = load_curriculum(tmp_path)
    assert (a.check_timeout, b.check_timeout) == (120, 600)


def _load_learner_file(tmp_path, monkeypatch, source):
    """Load a learner's solution.py through course.testing and give back the failure it raises."""
    import pytest

    from course.testing import FriendlyFailure, load_solution

    folder = tmp_path / "work" / "any-module"
    folder.mkdir(parents=True)
    (folder / "solution.py").write_text(source)
    monkeypatch.setenv("COURSE_WORK_ROOT", str(tmp_path))
    monkeypatch.setenv("COURSE_WORK_DIR", str(folder))
    with pytest.raises(FriendlyFailure) as caught:
        load_solution()
    return caught.value


def test_await_outside_async_def_says_to_write_async_def(tmp_path, monkeypatch):
    """A plain `def` with `await` in it is explained in plain words, with the file and line."""
    failure = _load_learner_file(
        tmp_path, monkeypatch,
        "import httpx\n\ndef fetch_one(client, url):\n    response = await client.get(url)\n    return response\n",
    )
    assert "work/any-module/solution.py" in failure.friendly
    assert "line 4" in failure.friendly
    assert ("`await` can only be used inside an `async def` function. "
            "Did you write `def` instead of `async def`?") in failure.friendly
    assert "missing colon" not in failure.friendly and "outside async function" not in failure.friendly


def test_other_async_keywords_outside_async_def_get_the_same_help(tmp_path, monkeypatch):
    cases = [("async with lock:\n        pass", "async with"),
             ("async for x in y:\n        pass", "async for"),
             ("return [x async for x in y]", "async for")]
    for number, (line, keyword) in enumerate(cases):
        failure = _load_learner_file(tmp_path / str(number), monkeypatch,
                                     f"def f(y, lock):\n    {line}\n")
        assert f"`{keyword}` can only be used inside an `async def` function." in failure.friendly
        assert "line 2" in failure.friendly


def test_await_at_the_top_of_a_file_gets_the_same_help(tmp_path, monkeypatch):
    failure = _load_learner_file(tmp_path, monkeypatch, "import asyncio\n\nawait asyncio.sleep(1)\n")
    assert "`await` can only be used inside an `async def` function." in failure.friendly
    assert "line 3" in failure.friendly


def test_other_syntax_errors_keep_the_generic_message(tmp_path, monkeypatch):
    failure = _load_learner_file(tmp_path, monkeypatch, "def f(:\n    pass\n")
    assert "syntax error on line 1" in failure.friendly and "missing colon" in failure.friendly


def test_model_files_are_ignored_except_module_43s_adapter(tmp_path):
    """The course's .gitignore (delivered to learners by `course upgrade`) keeps weights and
    checkpoints out of their repos, but lets module 43 commit its small LoRA adapter."""
    from course.cli import COURSE_OWNED

    assert ".gitignore" in COURSE_OWNED
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q")
    (repo / ".gitignore").write_text((ROOT / ".gitignore").read_text())

    def ignored(path: str) -> bool:  # check-ignore exits 0 for an ignored path, 1 otherwise
        return subprocess.run(["git", "check-ignore", "--no-index", "-q", path],
                              cwd=repo).returncode == 0

    for path in ("work/llm-finetune/adapter/adapter_model.safetensors",
                 "work/llm-finetune/adapter/adapter_config.json",
                 "work/llm-finetune/gpu_run.json", "work/llm-finetune/qlora.ipynb",
                 "work/llm-training-basics/train.py", "work/llm-training-basics/config.json",
                 "data/finetune-questions.jsonl"):
        assert not ignored(path), path
    for path in ("work/llm-training-basics/checkpoints/epoch-3.pt",
                 "work/llm-finetune/out/checkpoint-50/adapter_model.safetensors",
                 "work/llm-finetune/merged/model.safetensors",
                 "work/llm-finetune/model.pt", "work/llm-open-models/smollm2-q4_K_M.gguf",
                 "work/llm-open-models/pytorch_model.bin", "work/llm-open-models/.ollama/models/x",
                 "work/llm-finetune/adapter/checkpoint-10/adapter_model.safetensors"):
        assert ignored(path), path


def test_a_missing_environment_variable_never_prints_the_environment(tmp_path, monkeypatch):
    """A check (or the learner's code) that reads a missing variable with os.environ[...] raises a
    KeyError inside os.environ. pytest's long traceback would print os.environ in full, every API
    key with it, into `course check --verbose` and CI logs. The checker uses short tracebacks."""
    from course import grading
    from course.config import Roots

    secret = "planted-secret-value-6f1c2b"
    monkeypatch.setenv("LLM_API_KEY", secret)
    tests_dir = tmp_path / "modules" / "demo" / "tests"
    tests_dir.mkdir(parents=True)
    (tests_dir / "test_task1_reads_env.py").write_text(
        '"""Reads env"""\nimport os\n\ndef test_reads():\n    assert os.environ["DOES_NOT_EXIST_ANYWHERE"]\n'
    )
    (tmp_path / "work" / "demo").mkdir(parents=True)
    tests, raw, error = grading.run_tests(Roots(course=tmp_path, work=tmp_path), "demo", tests_dir)
    assert tests and not tests[0].passed, raw
    assert "DOES_NOT_EXIST_ANYWHERE" in raw  # the failure is still explained
    assert secret not in raw
    assert all(secret not in (t.raw or "") for t in tests)


def test_course_paths_say_how_to_run_the_checks_when_unset(monkeypatch):
    from course import testing

    secret = "planted-secret-value-9a7d33"
    monkeypatch.setenv("LLM_API_KEY", secret)
    monkeypatch.delenv("COURSE_WORK_ROOT", raising=False)
    try:
        testing.work_root()
    except RuntimeError as e:
        assert "uv run course check" in str(e) and secret not in str(e)
    else:
        raise AssertionError("work_root() should refuse when COURSE_WORK_ROOT is unset")
