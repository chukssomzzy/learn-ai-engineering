"""python-capstone: the module's checks, driven through the CLI, on a learner's real repo.

The reference studytrack lives in the checks themselves (modules/python-capstone/tests/_reference),
and tests/solutions/python_capstone.py writes it into work/python-capstone task by task. Each
mistake keeps every earlier task correct (via ref.stage), so the first failing task is the
mistaken one, and its message is the one the CLI explains. (The CLI only explains the first
failing task: a bug in reports.py is explained by Task 4's check on the function, not by
Task 5's check on the command.)

Everything runs under ~/.cache, not the system temp folder: Task 9 mounts folders into Docker
containers, and Docker on a Mac (Colima, Docker Desktop) can't see /tmp or /var/folders.
"""

from __future__ import annotations

import ast
import contextlib
import doctest
import hashlib
import importlib.util
import inspect
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import traceback
import uuid
from datetime import date
from pathlib import Path

import pytest
from helpers import ROOT, commit_all, git, load_checks, start
from solutions import git_releases as gr
from solutions import python_capstone as ref

SLUG = "python-capstone"
MODULE = ROOT / "modules" / SLUG
LESSON = MODULE / "lesson.md"
TITLES = {
    1: "Set up the package",
    2: "The Session model",
    3: "Save and log",
    4: "Totals, the week and the streak",
    5: "The report and streak commands",
    6: "Test it",
    7: "CI on every push",
    8: "Release 1.0.0",
    9: "Containerise it",
}
OPTIONAL_TASK = 9
REQUIRED = {n: True for n in range(1, 9)}
NO_DOCKER_HOST = "unix:///nonexistent/course-capstone-test.sock"


@pytest.fixture
def tmp_path():
    path = Path.home() / ".cache" / "course-capstone-tests" / uuid.uuid4().hex[:12]
    path.mkdir(parents=True)
    yield path
    shutil.rmtree(path, ignore_errors=True)


def run_course(repo: Path, *args: str, **env: str) -> subprocess.CompletedProcess:
    e = {k: v for k, v in os.environ.items() if not k.startswith(("GITHUB_", "COURSE_", "STUDY_"))}
    e.update(PYTHONPATH=str(repo / "src"), NO_COLOR="1", **env)
    return subprocess.run([sys.executable, "-m", "course", *args], cwd=repo, env=e,
                          capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=600)


def check(repo: Path, **env: str) -> subprocess.CompletedProcess:
    return run_course(repo, "check", SLUG, **env)


def tasks(repo: Path, tmp_path: Path, **env: str) -> dict[int, bool]:
    report = tmp_path / f"report-{uuid.uuid4().hex[:6]}.json"
    run_course(repo, "check", SLUG, "--json", str(report), **env)
    module = json.loads(report.read_text())["modules"][0]
    return {t["number"]: t["passed"] for t in module["tasks"]}


def ci_clone(learner: Path, tmp_path: Path, ref_name: str = "main", name: str = "ci") -> Path:
    dest = tmp_path / name
    origin = git(learner, "remote", "get-url", "origin").strip()
    git(tmp_path, "clone", "-q", "-b", ref_name, origin, str(dest))
    return dest


def load_helper(name: str):
    """One of the module's own helper files (_studytrack_release, _studytrack_docker), by path."""
    key = f"_capstone_{name}"
    if key in sys.modules:
        return sys.modules[key]
    spec = importlib.util.spec_from_file_location(key, MODULE / "tests" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[key] = mod
    spec.loader.exec_module(mod)
    return mod


def edit(learner: Path, rel: str, old: str, new: str) -> None:
    p = ref.work(learner) / rel
    text = p.read_text()
    assert old in text, (rel, old)
    p.write_text(text.replace(old, new))


def at(learner: Path, done: int, changes=()) -> None:
    """Start the module, finish Tasks 1..done like the reference, then make the changes:
    ("edit", rel, old, new), ("write", rel, text) or ("remove", rel)."""
    start(learner, SLUG)
    ref.stage(learner, done)
    for change in changes:
        if change[0] == "edit":
            edit(learner, *change[1:])
        elif change[0] == "write":
            ref.write(learner, {change[1]: change[2]})
        else:
            ref.remove(learner, change[1])


def failed_tasks(stdout: str) -> list[int]:
    return [int(n) for n in re.findall(r"✗ Task (\d+)", stdout)]


# --------------------------------------------------------------------------- shape of the module


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", LESSON.read_text(), re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == len(TITLES)
    for f in files:
        number = int(re.match(r"test_task(\d+)_", f.name).group(1))
        tree = ast.parse(f.read_text())
        assert ast.get_docstring(tree).strip() == TITLES[number]
        assert (str(number), TITLES[number]) in headings, f.name
        assert f.name == f"test_task{number}_" + re.sub(r"\W+", "_", TITLES[number]).strip("_").lower() + ".py"
        optional = [n for n in tree.body if isinstance(n, ast.Assign) and n.targets[0].id == "OPTIONAL"]
        assert optional and optional[0].value.value == (number == OPTIONAL_TASK)


def test_module_tests_never_skip():
    """A skipped check counts as passed, so the checks never skip. (_checks.py mentions
    pytest.skip in a message about the learner's tests: only code counts here.)"""
    for f in (MODULE / "tests").rglob("*.py"):
        for node in ast.walk(ast.parse(f.read_text())):
            if isinstance(node, ast.Attribute):
                assert node.attr not in ("skip", "skipif", "xfail"), f"{f.name}:{node.lineno}"


def test_no_helper_is_collected_as_a_check():
    """pytest collects any test* function a task file imports, as a check of its own."""
    for f in (MODULE / "tests").glob("test_task*.py"):
        for node in ast.parse(f.read_text()).body:
            if isinstance(node, ast.ImportFrom):
                assert not any(a.name.startswith("test") for a in node.names), (f.name, node.names)


def github_anchor(heading: str) -> str:
    text = heading.strip().lower()
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def anchors(lesson: Path) -> set[str]:
    return {github_anchor(m.group(1))
            for m in re.finditer(r"^#{1,6}\s+(.+)$", lesson.read_text(), re.MULTILINE)}


def test_links_to_other_modules_point_at_real_headings():
    """The recaps link back to earlier lessons (tests/test_quizzes.py checks only own anchors)."""
    found = 0
    for src in (LESSON, MODULE / "hints.md"):
        for slug, anchor in re.findall(r"\.\./([\w-]+)/lesson\.md#([\w\-]+)", src.read_text()):
            found += 1
            target = ROOT / "modules" / slug / "lesson.md"
            assert target.is_file(), f"{src.name} links to {slug}, which has no lesson"
            assert anchor in anchors(target), f"{src.name} links to {slug}/lesson.md#{anchor}"
    assert found >= 20


def test_checks_link_only_to_their_own_lesson():
    for f in (MODULE / "tests").glob("*.py"):
        assert "../" not in "".join(re.findall(r"see=[^)]*", f.read_text())), f.name


# --------------------------------------------------------------------------- the lesson


def recap_blocks(lesson: str):
    """(language, code, the text block right after it or None, line) for each block before
    "## Your project"."""
    text = lesson.split("\n## Your project")[0]
    blocks = list(re.finditer(r"^```(\w*)\n(.*?)^```\n", text, re.MULTILINE | re.DOTALL))
    for i, m in enumerate(blocks):
        after = None
        if i + 1 < len(blocks) and blocks[i + 1].group(1) == "text":
            if text[m.end():blocks[i + 1].start()].strip() in ("", "It prints:"):
                after = blocks[i + 1].group(2)
        yield m.group(1), m.group(2), after, text[:m.start()].count("\n") + 1


def prompt_output(source: str, namespace: dict) -> str:
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            exec(compile(source, "<stdin>", "single"), namespace)  # noqa: S102 - our own lesson
    except Exception as exc:  # noqa: BLE001 - shown as the prompt would
        return (out.getvalue() + "Traceback (most recent call last):\n  ...\n"
                + "".join(traceback.format_exception_only(type(exc), exc)))
    return out.getvalue()


BUILT_IN_FIXTURES = {"tmp_path", "monkeypatch", "capsys"}


def run_lesson_tests(code: str, namespace: dict, tmp_path, capsys, conftest: str | None = None) -> int:
    """Run each `def test_...` an example defines, giving it the fixtures it asks for.

    A test that asks only for pytest's own fixtures runs at the shared prompt. A test that asks
    for one the lesson writes in a conftest.py (the `db` fixture) runs for real: pytest, in a
    folder holding that conftest.py and the example, on the reference studytrack."""
    names = re.findall(r"^def (test_\w+)\(", code, re.MULTILINE)
    own = []
    for name in names:
        wanted = inspect.signature(namespace[name]).parameters
        if set(wanted) - BUILT_IN_FIXTURES:
            own.append(name)
            continue
        folder = tmp_path / name
        folder.mkdir()
        with pytest.MonkeyPatch.context() as patch:
            fixtures = {"tmp_path": folder, "monkeypatch": patch, "capsys": capsys}
            capsys.readouterr()
            namespace[name](**{k: fixtures[k] for k in wanted})
    if own:
        assert conftest is not None, f"{own} ask for a fixture, but no conftest.py block came before them"
        folder = tmp_path / "lesson-tests-with-conftest"
        (folder / "tests").mkdir(parents=True)
        (folder / "tests" / "conftest.py").write_text(conftest)
        (folder / "tests" / "test_lesson.py").write_text(code)
        env = {k: v for k, v in os.environ.items() if not k.startswith(("STUDY_", "PYTEST_"))}
        env.update(PYTHONPATH=str(MODULE / "tests" / "_reference"), PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--rootdir", str(folder),
                            str(folder / "tests")], cwd=folder, env=env, capture_output=True, text=True,
                           stdin=subprocess.DEVNULL, timeout=120)
        assert r.returncode == 0, r.stdout + r.stderr
        assert f"{len(own)} passed" in r.stdout, r.stdout
    return len(names)


def test_lesson_examples_run_exactly_as_shown(monkeypatch, tmp_path, capsys):
    """Every Python example in the recaps runs, at one shared prompt, with the output shown.
    The Task 6 test examples need studytrack: they run on the reference."""
    monkeypatch.syspath_prepend(str(MODULE / "tests" / "_reference"))
    monkeypatch.delenv("COURSE_CAPSTONE_EXAMPLE", raising=False)
    namespace = {"__name__": "__main__"}
    checker = doctest.OutputChecker()
    ran = lessons_tests = 0
    conftest = None
    for lang, code, after, line in recap_blocks(LESSON.read_text()):
        if lang != "python":
            continue
        ran += 1
        if "@pytest.fixture" in code:  # the lesson's tests/conftest.py: used by the tests after it
            conftest = code
            continue
        if not code.lstrip().startswith(">>>"):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                exec(compile(code, f"lesson.md:{line}", "exec"), namespace)  # noqa: S102
            if after is not None:
                assert out.getvalue() == after, f"lesson.md line {line}:\n{out.getvalue()}"
            lessons_tests += run_lesson_tests(code, namespace, tmp_path, capsys, conftest)
            continue
        for example in doctest.DocTestParser().get_examples(code):
            got = prompt_output(example.source, namespace)
            assert checker.check_output(example.want, got, 0), (
                f"lesson.md line {line + example.lineno + 1}:\n{example.source}"
                f"--- the lesson shows:\n{example.want}--- Python shows:\n{got}")
    assert ran >= 10
    assert conftest is not None
    assert lessons_tests == 3  # the database test (tmp_path), and the two main tests (the db fixture)


def blocks_of(text: str) -> list[str]:
    """Every fenced block's text, dedented (blocks inside a numbered step are indented)."""
    out = []
    for m in re.finditer(r"^( *)```\w*\n(.*?)^\1```", text, re.MULTILINE | re.DOTALL):
        pad = len(m.group(1))
        out.append("".join(ln[pad:] if ln.strip() else "\n" for ln in m.group(2).splitlines(True)))
    return out


def test_lesson_project_files_are_the_reference():
    blocks = blocks_of(LESSON.read_text())
    checks = load_checks(MODULE)
    for text in (ref.CONFTEST, ref.PYPROJECT, ref.PYTEST_SETTINGS.lstrip("\n"), ref.CI_WORKFLOW,
                 ref.RELEASE_WORKFLOW, ref.DOCKERFILE, ref.DOCKERIGNORE, checks.CREATE + "\n",
                 ref.CHANGELOG.replace(ref.TODAY, "2026-03-10"), checks.USAGE_HINT + "\n"):
        assert text in blocks, text


def test_lesson_log_tests_are_the_reference_tests():
    """The two tests of the command that the lesson shows are the ones in the reference solution."""
    shown = LESSON.read_text()
    for name in ("test_log_saves_the_session", "test_log_refuses_bad_input_and_saves_nothing"):
        start = ref.TESTS.index(f"def {name}(")
        end = ref.TESTS.find("\n\n\n", start)
        body = ref.TESTS[start:end if end != -1 else None].replace("TODAY", "date(2026, 3, 10)").rstrip()
        assert body in shown, name


def run_reference(argvs: list[list[str]], today: date, db: Path) -> str:
    code = (
        "import json, sys\nfrom datetime import date\nfrom studytrack.__main__ import main\n"
        "for argv in json.loads(sys.argv[1]):\n    main(argv, today=date.fromisoformat(sys.argv[2]))\n"
    )
    env = {k: v for k, v in os.environ.items() if not k.startswith("STUDY_")}
    env.update(PYTHONPATH=str(MODULE / "tests" / "_reference"), STUDY_DB=str(db))
    # The terminal shows both streams in one: the error lines (stderr) among the output (stdout).
    r = subprocess.run([sys.executable, "-u", "-c", code, json.dumps(argvs), today.isoformat()],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env,
                       cwd=db.parent, timeout=60)
    assert r.returncode == 0, r.stdout
    return r.stdout


def test_lesson_brief_output_is_what_the_reference_prints(tmp_path):
    """The brief's terminal sessions print exactly what the reference prints, today = 10 March."""
    brief = LESSON.read_text().split("## The brief")[1].split("\n## ")[0]
    pairs = re.findall(r"```bash\n(.*?)```\n\n(?:It prints:\n\n)?```text\n(.*?)```", brief, re.DOTALL)
    assert len(pairs) == 2
    db = tmp_path / "brief.db"
    for commands, shown in pairs:
        argvs = [shlex.split(line)[1:] for line in commands.splitlines()]
        assert run_reference(argvs, date(2026, 3, 10), db) == shown


def test_lesson_trying_it_out_prompt(tmp_path):
    assert run_reference([["streak"]], date(2026, 3, 10), tmp_path / "try.db") == "Streak: 0 days\n"
    assert 'main(["streak"], today=date(2026, 3, 10))\nStreak: 0 days\n0\n' in LESSON.read_text()


def test_starter_is_only_a_readme_and_a_gitignore():
    assert sorted(p.name for p in (MODULE / "starter").iterdir()) == [".gitignore", "README.md"]
    assert "*.db" in (MODULE / "starter" / ".gitignore").read_text()


# --------------------------------------------------------------------------- the whole module


def test_reference_solution_passes_locally_and_in_ci(learner, tmp_path):
    start(learner, SLUG)
    ref.solve(learner)
    if git(learner, "status", "--porcelain").strip():
        commit_all(learner, "python-capstone: quiz")
        git(learner, "push", "-q", "origin", "HEAD:main")
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert tasks(learner, tmp_path) == {**REQUIRED, 9: False}

    ci = ci_clone(learner, tmp_path)
    assert tasks(ci, tmp_path, GITHUB_ACTIONS="true") == {**REQUIRED, 9: False}
    r = run_course(ci, "ci", GITHUB_ACTIONS="true")
    assert r.returncode == 0, r.stdout + r.stderr


def test_ci_run_started_by_the_tag_push(learner, tmp_path):
    """actions/checkout re-fetches the pushed tag as a plain commit: still annotated for the checks."""
    start(learner, SLUG)
    ref.solve(learner)
    ci = ci_clone(learner, tmp_path, ref_name=ref.TAG)
    commit = git(ci, "rev-parse", f"{ref.TAG}^{{commit}}").strip()
    git(ci, "update-ref", f"refs/tags/{ref.TAG}", commit)
    assert git(ci, "cat-file", "-t", f"refs/tags/{ref.TAG}").strip() == "commit"
    env = dict(GITHUB_ACTIONS="true", GITHUB_REF=f"refs/tags/{ref.TAG}")
    assert tasks(ci, tmp_path, **env) == {**REQUIRED, 9: False}


@pytest.mark.parametrize("n", range(1, 9))
def test_each_task_passes_on_its_own_stage_while_the_next_one_fails(learner, tmp_path, n):
    """A learner who has done Tasks 1 to n sees Tasks 1 to n pass, and Task n+1 (and no earlier
    one) fail: the checks of a later task never show up under an earlier one. (Task 9 needs
    Docker: test_reference_image_passes_and_is_cleaned_up has it, and the stage-8 run here
    shows Task 9 failing without a Dockerfile.)"""
    start(learner, SLUG)
    ref.through(learner, n)
    got = tasks(learner, tmp_path)
    assert all(got[t] for t in range(1, n + 1)), (n, got)
    assert got[n + 1] is False, (n, got)


def test_solution_commits_ci_first_then_the_release_with_its_tag(learner):
    """Task 7's commit holds the tests workflow; Task 8's holds the version, changelog, lock and
    release workflow, and carries the tag. The lesson tells the learner the same."""
    start(learner, SLUG)
    ref.solve(learner)
    subjects = git(learner, "log", "--format=%s", "--reverse").splitlines()
    assert subjects.index(ref.CI_MESSAGE) < subjects.index(ref.RELEASE_MESSAGE), subjects
    ci = git(learner, "log", "--format=%H", "--grep", f"^{ref.CI_MESSAGE}$").strip()
    release = git(learner, "rev-parse", f"{ref.TAG}^{{commit}}").strip()
    assert git(learner, "log", "-1", "--format=%s", release).strip() == ref.RELEASE_MESSAGE
    changed_in_ci = git(learner, "show", "--name-only", "--format=", ci).split()
    changed_in_release = git(learner, "show", "--name-only", "--format=", release).split()
    assert ref.CI_FILE in changed_in_ci and ref.RELEASE_FILE not in changed_in_ci, changed_in_ci
    assert {f"{ref.WORK}/pyproject.toml", f"{ref.WORK}/uv.lock"} <= set(changed_in_ci), changed_in_ci
    assert sorted(changed_in_release) == sorted([ref.RELEASE_FILE, f"{ref.WORK}/CHANGELOG.md",
                                                 f"{ref.WORK}/pyproject.toml", f"{ref.WORK}/uv.lock"]), changed_in_release
    lesson = LESSON.read_text()
    for message in (ref.CI_MESSAGE, ref.RELEASE_MESSAGE):
        assert f'git commit -m "{message}"' in lesson, message
    assert f"git add {ref.CI_FILE} {ref.WORK}\n" in lesson
    assert f"git add {ref.RELEASE_FILE} {ref.WORK}\n" in lesson


def test_hints_are_grouped_under_the_lessons_task_headings():
    lesson = re.findall(r"^### Task (\d+): (.+)$", LESSON.read_text(), re.MULTILINE)
    hints = re.findall(r"^## Task (\d+): (.+)$", (MODULE / "hints.md").read_text(), re.MULTILINE)
    assert hints == lesson == [(str(n), t) for n, t in TITLES.items()]


def test_fresh_start_fails_in_plain_english(learner):
    start(learner, SLUG)
    r = check(learner)
    assert r.returncode == 1
    assert "work/python-capstone/pyproject.toml" in r.stdout, r.stdout
    assert "Traceback" not in r.stdout


def test_wrong_solution_blocks_completion(learner, tmp_path):
    start(learner, SLUG)
    ref.break_it(learner)
    got = tasks(learner, tmp_path)
    assert got[1] and got[2] and got[3] and not got[4], got


def test_a_later_release_still_passes(learner, tmp_path):
    """After 1.0.0, a learner may release 1.1.0: the 1.0.0 tag stays on its own commit."""
    start(learner, SLUG)
    ref.solve(learner)
    lock = ref.LOCK.replace('name = "studytrack"\nversion = "1.0.0"', 'name = "studytrack"\nversion = "1.1.0"')
    assert lock != ref.LOCK
    changelog = ref.CHANGELOG.replace("## [Unreleased]\n", "## [Unreleased]\n\n## [1.1.0] - 2026-04-01\n\n"
                                      "### Added\n\n- `study report` shows a note count.\n")
    ref.write(learner, {"pyproject.toml": ref.FINAL_PYPROJECT.replace('version = "1.0.0"', 'version = "1.1.0"'),
                        "uv.lock": lock, "CHANGELOG.md": changelog})
    ref.commit_push(learner, "studytrack: release 1.1.0")
    assert tasks(learner, tmp_path) == {**REQUIRED, 9: False}


# --------------------------------------------------------------------------- Tasks 1 to 6: mistakes

M1 = "studytrack/__main__.py"


def writes(task: int) -> list[tuple]:
    """The changes that write the files Task `task` adds (for a mistake made in that task)."""
    return [("write", k, v) for k, v in ref.STAGES[task].items()]


STAGE1 = writes(1)
STAGE2 = writes(2)
STAGE3 = writes(3)
STAGE4 = writes(4)
STAGE5 = writes(5)

# name: (tasks done correctly, then the changes, a phrase the explanation must contain).
# The first task that fails is the one after the ones done.
MISTAKES = {
    # Task 1
    "no_pyproject": (0, [("write", "studytrack/__init__.py", ref.INIT), ("write", M1, ref.TASK1_MAIN)],
                     "work/python-capstone/pyproject.toml"),
    "wrong_entry_point": (0, [*STAGE1, ("edit", "pyproject.toml", "studytrack.__main__:main", "studytrack.main:main")],
                          "studytrack.__main__:main"),
    "no_pydantic_dependency": (0, [*STAGE1, ("edit", "pyproject.toml", '["pydantic>=2"]', "[]")],
                               "doesn't list pydantic in [project] dependencies"),
    "no_init": (0, [*STAGE1, ("remove", "studytrack/__init__.py")], "__init__.py"),
    "argv_without_default": (0, [*STAGE1, ("edit", M1, "def main(argv=None):", "def main(argv):")], "def main(argv=None):"),
    "exits_instead_of_returning": (0, [*STAGE1, ("edit", M1, "        print(USAGE, file=sys.stderr)\n        return 1\n    print(f\"error",
                                        "        print(USAGE, file=sys.stderr)\n        sys.exit(1)\n    print(f\"error")],
                                   "sys.exit"),
    "no_usage_line": (0, [*STAGE1, ("edit", M1, "        print(USAGE, file=sys.stderr)\n        return 1\n    print(f\"error",
                           "        print(\"Try: study log\")\n        return 1\n    print(f\"error")],
                      "usage: study"),
    "no_main_guard": (0, [*STAGE1, ("edit", M1, 'if __name__ == "__main__":\n    sys.exit(main())\n', "")],
                      "python -m studytrack"),
    # Task 2: the Session model
    "frozen_default_day": (1, [*STAGE2, ("edit", "studytrack/models.py", "Field(default_factory=date.today)", "date.today()")],
                           "default_factory"),
    "minutes_any_size": (1, [*STAGE2, ("edit", "studytrack/models.py", "Field(ge=1, le=600)", "Field(ge=1)")], "600"),
    "frozen_default_day_in_a_constant": (1, [*STAGE2, ("edit", "studytrack/models.py", "Field(default_factory=date.today)", "TODAY"),
                                             ("edit", "studytrack/models.py", "class Session(", "TODAY = date.today()\n\n\nclass Session(")],
                                         "TODAY = date.today()"),
    "length_rule_before_stripping": (1, [*STAGE2, ("edit", "studytrack/models.py", "    subject: str\n",
                                                   "    subject: str = Field(min_length=1, max_length=40)\n")],
                                     "strip first, then check 1 to 40 characters"),
    # Task 3: save and log
    "no_validation_error_caught": (2, [*STAGE3, ("edit", M1, "    except ValidationError as err:\n        for problem",
                                                 "    except KeyError as err:\n        for problem")], "ValidationError"),
    "ignores_study_db": (2, [*STAGE3, ("edit", M1, 'os.environ.get("STUDY_DB", "study.db")', '"study.db"')], "STUDY_DB"),
    "no_commit": (2, [*STAGE3, ("edit", "studytrack/db.py", "    )\n    conn.commit()\n", "    )\n")],
                  "the sessions table is empty"),
    "wrong_column": (2, [*STAGE3, ("edit", "studytrack/db.py", "day TEXT NOT NULL", "date TEXT NOT NULL"),
                         ("edit", "studytrack/db.py", "(subject, minutes, day, note)", "(subject, minutes, date, note)")],
                     "CREATE TABLE IF NOT EXISTS sessions"),
    "sql_from_an_f_string": (2, [*STAGE3, ("edit", "studytrack/db.py",
                                           '"INSERT INTO sessions (subject, minutes, day, note) VALUES (?, ?, ?, ?)",\n'
                                           "        (session.subject, session.minutes, session.day.isoformat(), session.note),",
                                           'f"INSERT INTO sessions (subject, minutes, day, note) VALUES '
                                           "('{session.subject}', {session.minutes}, '{session.day}', NULL)\",")],
                             "The SQL text was broken by a value in it"),
    "study_db_read_at_import": (2, [*STAGE3, ("edit", M1, "def database():\n",
                                              'DB = os.environ.get("STUDY_DB", "study.db")\n\n\ndef database():\n'),
                                    ("edit", M1, '    return os.environ.get("STUDY_DB", "study.db")\n', "    return DB\n")],
                                "STUDY_DB is read when the file loads"),
    "study_db_read_in_a_default_value": (2, [*STAGE3,
                                             ("edit", M1, "def database():\n",
                                              'def database(path=os.environ.get("STUDY_DB", "study.db")):\n'),
                                             ("edit", M1, '    return os.environ.get("STUDY_DB", "study.db")\n',
                                              "    return path\n")],
                                         "Move os.environ.get(...) inside the function"),
    "logged_line_is_something_else": (2, [*STAGE3, ("edit", M1, 'print(f"Logged {session.minutes} min of {session.subject} on '
                                                    '{session.day.isoformat()}.")', 'print("Saved!")')],
                                      "it should print exactly one line"),
    "logged_line_keeps_the_spaces": (2, [*STAGE3, ("edit", M1, "min of {session.subject} on", "min of {words[0]} on")],
                                     "it should print exactly one line"),
    "error_lines_without_the_prefix": (2, [*STAGE3, ("edit", M1, "print(f\"error: {where}: {problem['msg']}\", file=sys.stderr)",
                                                     "print(f\"{where}: {problem['msg']}\", file=sys.stderr)")],
                                       "every line starts with"),
    "bad_input_returns_0": (2, [*STAGE3, ("edit", M1, "            print(f\"error: {where}: {problem['msg']}\", file=sys.stderr)\n        return 1",
                                          "            print(f\"error: {where}: {problem['msg']}\", file=sys.stderr)\n        return 0")],
                            "returns 1"),
    "accepts_a_future_day": (2, [*STAGE3, ("edit", M1, "    if session.day > today:\n"
                                           "        print(f\"error: day: {session.day.isoformat()} is in the future\", file=sys.stderr)\n"
                                           "        return 1\n", "")],
                             "it hasn't happened yet"),
    "refuses_today": (2, [*STAGE3, ("edit", M1, "if session.day > today:", "if session.day >= today:")],
                      "is not in the future"),
    "future_by_the_real_date": (2, [*STAGE3, ("edit", M1, "if session.day > today:", "if session.day > date.today():")],
                                "not date.today()"),
    "future_day_without_its_reason": (2, [*STAGE3, ("edit", M1, "is in the future\"", "is wrong\"")],
                                      "says it's in the future"),
    "note_without_a_value_crashes": (2, [*STAGE3, ("edit", M1, "            if i + 1 == len(args):",
                                                   '            if i + 1 == len(args) and args[i] == "--day":')],
                                     "crashed with IndexError"),
    "unknown_option_is_ignored": (2, [*STAGE3, ("edit", M1, '            raise ValueError(f"unknown option {args[i]}")',
                                                "            i = i + 1")],
                                  "An option the command doesn't know"),
    "today_default_worked_out_once": (2, [*STAGE3, ("edit", M1, "def main(argv=None, today=None):",
                                                    "def main(argv=None, today=date.today()):")],
                                      "has the default date.today()"),
    "today_constant_worked_out_once": (2, [*STAGE3, ("edit", M1, "USAGE = ", "TODAY = date.today()\nUSAGE = "),
                                          ("edit", M1, "        today = date.today()\n", "        today = TODAY\n")],
                                      "TODAY = date.today()"),
    "today_ignored": (2, [*STAGE3, ("edit", M1, '"day": options.get("day", today)', '"day": options.get("day", date.today())')],
                      "if today is None"),
    # Task 4: totals, the week and the streak (explained by the checks on the functions)
    "counts_sessions": (3, [*STAGE4, ("edit", "studytrack/db.py", "SUM(minutes)", "COUNT(*)")], "it counts sessions, not minutes"),
    "week_of_eight_days": (3, [*STAGE4, ("edit", "studytrack/reports.py", "timedelta(days=6)", "timedelta(days=7)")],
                           "That's 7 days before"),
    "streak_needs_today": (3, [*STAGE4, ("edit", "studytrack/reports.py",
                                         "    elif today - timedelta(days=1) in days:\n        day = today - timedelta(days=1)\n", "")],
                           "from yesterday when there's nothing today yet"),
    "ties_in_the_order_they_were_saved": (3, [*STAGE4, ("edit", "studytrack/db.py",
                                                        '    sql = sql + " GROUP BY subject ORDER BY total DESC, subject"\n'
                                                        "    rows = conn.execute(sql, params).fetchall()\n"
                                                        "    return [(row[0], row[1]) for row in rows]\n",
                                                        '    sql = "SELECT subject, minutes FROM sessions" + (" WHERE day >= ?" if since is not None else "")\n'
                                                        "    sums = {}\n"
                                                        "    for subject, minutes in conn.execute(sql, params).fetchall():\n"
                                                        "        sums[subject] = sums.get(subject, 0) + minutes\n"
                                                        "    return sorted(sums.items(), key=lambda item: -item[1])\n")],
                                          "ties go in name order"),
    "not_aligned": (3, [*STAGE4, ("edit", "studytrack/reports.py", 'f"{subject:<{width}}  {minutes:>{digits}} min"',
                                  'f"{subject}  {minutes} min"')], "Git      45 min"),
    # Task 5: the report and streak commands
    "empty_week_decided_by_the_whole_table": (4, [*STAGE5, ("edit", M1, "    rows = totals(conn, since)\n    conn.close()\n    if not rows:",
                                                            "    rows = totals(conn, since)\n    anything = totals(conn)\n"
                                                            "    conn.close()\n    if not anything:")],
                                              "nothing was saved in the last 7 days"),
    "no_empty_message": (4, [*STAGE5, ("edit", M1, '        print("No sessions yet.")\n        return 0\n', "        return 0\n")],
                         "No sessions yet."),
    "always_plural": (4, [*STAGE5, ("edit", M1, '    if count == 1:\n        print("Streak: 1 day")\n    else:\n'
                                    '        print(f"Streak: {count} days")', '    print(f"Streak: {count} days")')],
                      "Streak: 1 day"),
    "report_takes_anything": (4, [*STAGE5, ("edit", M1, '    if args == ["--week"]:', '    if "--week" in args:'),
                                  ("edit", M1, "    elif args == []:", "    elif True:")], "--month"),
    "report_week_takes_extra_words": (4, [*STAGE5, ("edit", M1, '    if args == ["--week"]:', '    if args[:1] == ["--week"]:')],
                                      "Extra words after report"),
    "streak_takes_extra_words": (4, [*STAGE5, ("edit", M1, "    if args:\n        print(USAGE, file=sys.stderr)\n"
                                               "        return 1\n    conn = connect", "    conn = connect")],
                                 "streak takes no more words"),
    # Task 6: your tests
    "no_tests_folder": (5, [("write", "pyproject.toml", ref.PYPROJECT + ref.PYTEST_SETTINGS)],
                        "There's no work/python-capstone/tests folder yet"),
    "tests_in_test_folder": (5, [("write", "test/test_studytrack.py", ref.TESTS)], "rename it"),
    "test_file_misnamed": (5, [("write", "tests/studytrack_tests.py", ref.TESTS)],
                          "start with test_ (or end with _test.py)"),
    "test_fails_on_own_code": (5, [("write", "tests/conftest.py", ref.CONFTEST),
                                   ("write", "tests/test_studytrack.py",
                                    ref.TESTS.replace("== date(2026, 3, 4)\n", "== date(2026, 3, 3)\n"))],
                               "test_week_starts_six_days_before_today"),
    "test_relies_on_a_helper": (5, [("edit", M1, "\n\ndef main(", "\n\ndef words_of(args):\n    return list(args)\n\n\ndef main("),
                                    ("write", "tests/conftest.py", ref.CONFTEST),
                                    ("write", "tests/test_studytrack.py", ref.TESTS.replace(
                                        "TODAY = date(2026, 3, 10)\n", "TODAY = date(2026, 3, 10)\n\n\ndef test_words():\n"
                                        "    from studytrack.__main__ import words_of\n    assert words_of([\"x\"]) == [\"x\"]\n"))],
                                "the brief doesn't promise words_of"),
    # the db fixture lives in conftest.py: a missing one, or one that breaks the rules, is explained
    "no_conftest": (5, [("write", "tests/test_studytrack.py", ref.TESTS)],
                    "asks for a fixture called db, but pytest can't find one"),
    "conftest_with_a_syntax_error": (5, [("write", "tests/test_studytrack.py", ref.TESTS),
                                         ("write", "tests/conftest.py", ref.CONFTEST.replace("(tmp_path, ", "(tmp_path "))],
                                     "tests/conftest.py: there's a syntax error"),
    "conftest_skips": (5, [("write", "tests/test_studytrack.py", ref.TESTS),
                           ("write", "tests/conftest.py", ref.CONFTEST.replace(
                               "    yield conn", '    pytest.skip("later")\n    yield conn'))],
                       "conftest.py, line"),
    "conftest_imports_a_bare_module": (5, [("write", "tests/test_studytrack.py", ref.TESTS),
                                           ("write", "tests/conftest.py", ref.CONFTEST.replace(
                                               "from studytrack.db import", "from db import"))],
                                       "Import from the package: from studytrack.db import"),
    "conftest_but_no_tests": (5, [("write", "tests/conftest.py", ref.CONFTEST)],
                              "has no test files yet"),
    # skipped tests can't catch bugs (skip, skipif and xfail: each says why)
    "test_skips_itself": (5, [("write", "tests/test_studytrack.py", ref.TESTS.replace(
        "def test_study_days(db):\n", "def test_study_days(db):\n    pytest.skip(\"later\")\n"))],
                          "skips tests (pytest.skip)"),
    "test_marked_skip": (5, [("write", "tests/test_studytrack.py", ref.TESTS.replace(
        "def test_study_days(", "@pytest.mark.skip(reason=\"later\")\ndef test_study_days("))],
                         "skips tests (pytest.skip)"),
    "test_marked_skipif": (5, [("write", "tests/test_studytrack.py", ref.TESTS.replace(
        "def test_report_lines(", "@pytest.mark.skipif(not hasattr(Session, \"x\"), reason=\"no\")\ndef test_report_lines("))],
                           "uses skipif"),
    "test_imports_skip": (5, [("write", "tests/test_studytrack.py", "from pytest import skip\n" + ref.TESTS)],
                          "skips tests (pytest.skip)"),
    "test_marked_xfail": (5, [("write", "tests/test_studytrack.py", ref.TESTS.replace(
        "def test_study_days(", "@pytest.mark.xfail\ndef test_study_days("))],
                          "marks a test xfail"),
}


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(learner, name):
    done, changes, message = MISTAKES[name]
    at(learner, done, changes)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert message in r.stdout, r.stdout
    assert "Traceback (most recent call last)" not in r.stdout, r.stdout
    failed = failed_tasks(r.stdout)
    assert failed and failed[0] == done + 1, r.stdout


def without_tests(*names: str) -> str:
    blocks = ref.TESTS.split("\n\n\n")
    kept = [b for b in blocks if not any(f"def {n}(" in b for n in names)]
    assert len(kept) == len(blocks) - len(names)
    return "\n\n\n".join(kept)


WEAK = {
    "validation": (["test_subject_is_stripped", "test_subject_of_only_spaces_is_refused",
                    "test_subject_over_40_characters_is_refused", "test_minutes_out_of_range_are_refused",
                    "test_subject_of_40_characters_is_accepted_even_with_spaces_around_it",
                    "test_minutes_at_the_edges_are_accepted",
                    "test_log_refuses_bad_input_and_saves_nothing"],  # (it logs 0 minutes)
                   ["Session keeps the spaces around a subject", "Session accepts a subject of only spaces",
                    "longer than 40 characters", "Session accepts 0 minutes", "more than 600 minutes",
                    "counts the spaces around a subject", "refuses a subject of exactly 40 characters",
                    "Session refuses 1 minute", "Session refuses 600 minutes"]),
    "totals": (["test_totals_add_up_minutes_biggest_first_ties_by_name"],
               # (test_the_first_day_of_the_week_counts still catches COUNT(*): 1 isn't 30)
               ["smallest total first", "reverse name order"]),
    "counting": (["test_totals_add_up_minutes_biggest_first_ties_by_name", "test_the_first_day_of_the_week_counts",
                  "test_log_saves_the_session"],  # (it checks the saved minutes)
                 ["counts sessions instead of adding up their minutes"]),
    "week": (["test_week_starts_six_days_before_today", "test_the_first_day_of_the_week_counts"],
             ['a "week" is 8 days long', "leaves out the sessions on the `since` day itself"]),
    "streak": (["test_streak_ending_today_stops_at_a_gap", "test_streak_ending_yesterday_when_nothing_today_yet"],
               ["no session today yet", "even across a gap"]),
    "report": (["test_report_lines", "test_report_lines_pad_to_the_word_total_when_it_is_the_longest_name"],
               ["leaves out the Total line", "without counting the word Total",
                "pads the minutes on the right"]),
    # only a test that calls main can catch these (the log command lives in __main__.py)
    "log_saved_session": (["test_log_saves_the_session"],
                          ["study log saves the wrong number of minutes", "study log ignores --day"]),
    "log_bad_input": (["test_log_refuses_bad_input_and_saves_nothing"],
                      ["study log returns 0 when the input is bad"]),
}


@pytest.mark.parametrize("group", WEAK)
def test_tests_that_miss_a_bug_are_told_which(learner, group):
    names, messages = WEAK[group]
    at(learner, 6, [("write", "tests/test_studytrack.py", without_tests(*names))])
    r = run_course(learner, "check", SLUG, "--verbose")
    assert r.returncode == 1, r.stdout
    for m in messages:
        assert m in r.stdout, (m, r.stdout)
    for other, (_, others) in WEAK.items():
        if other != group and not set(names) & set(WEAK[other][0]):  # tests no other group needs
            assert not any(m in r.stdout for m in others), (other, r.stdout)


# --------------------------------------------------------------------------- stdout or stderr

MAIN = ref.STAGES[5][M1]
TO_STDOUT = MAIN.replace(", file=sys.stderr)", ")")  # work released before the lesson taught stderr
TESTS_ON_OUT = ref.TESTS.replace('readouterr().err.startswith("error:")', 'readouterr().out.startswith("error:")')


def stdout_solution() -> list[tuple]:
    assert TO_STDOUT != MAIN and TESTS_ON_OUT != ref.TESTS
    return [("write", M1, TO_STDOUT), ("write", "tests/test_studytrack.py", TESTS_ON_OUT)]


def test_errors_on_stdout_still_pass_every_check(learner, tmp_path):
    """Work from before the lesson taught stderr (plain print, tests that read `.out`) passes
    Tasks 1 to 6, planted bugs included."""
    at(learner, 6, stdout_solution())
    got = tasks(learner, tmp_path)
    assert all(got[n] for n in range(1, 7)), run_course(learner, "check", SLUG, "--verbose").stdout


def test_errors_on_stdout_with_a_weak_test_are_told_which_bug_slipped(learner):
    """The planted bugs run on a studytrack that prints like the learner's, so a test they leave
    out is still missed (it doesn't pass because every test fails everywhere)."""
    tests = without_tests("test_log_saves_the_session").replace(
        'readouterr().err.startswith("error:")', 'readouterr().out.startswith("error:")')
    at(learner, 6, [("write", M1, TO_STDOUT), ("write", "tests/test_studytrack.py", tests)])
    r = run_course(learner, "check", SLUG, "--verbose")
    assert r.returncode == 1, r.stdout
    assert "study log saves the wrong number of minutes" in r.stdout, r.stdout
    assert "study log returns 0 when the input is bad" not in r.stdout, r.stdout


def test_a_test_reading_the_wrong_stream_is_asked_about_out_and_err(learner):
    """Errors on stdout, the usage line on stderr, and a test for each: they pass on the
    learner's own code, but no single stream matches the checks' studytrack."""
    main = TO_STDOUT.replace("print(USAGE)", "print(USAGE, file=sys.stderr)")
    tests = ref.TESTS.replace('readouterr().err.startswith("error:")', 'readouterr().out.startswith("error:")') + (
        "\n\ndef test_no_words_prints_the_usage_line(capsys):\n"
        "    assert main([], today=TODAY) == 1\n"
        '    assert capsys.readouterr().err.startswith("usage:")\n')
    at(learner, 6, [("write", M1, main), ("write", "tests/test_studytrack.py", tests)])
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "which one?" in r.stdout and ".err" in r.stdout, r.stdout
    assert failed_tasks(r.stdout)[0] == 6, r.stdout


def test_the_lessons_test_command_runs_the_learners_tests(learner):
    """Task 6 runs `uv run pytest work/python-capstone/tests` from the course folder: the
    pythonpath setting in work/python-capstone/pyproject.toml makes `import studytrack` work."""
    at(learner, 6)
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "work/python-capstone/tests"],
                       cwd=learner, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "18 passed" in r.stdout, r.stdout


def test_every_planted_bug_has_a_message_and_a_group():
    checks = load_checks(MODULE)
    grouped = [n for names in checks.GROUPS.values() for n in names]
    assert sorted(grouped) == sorted(checks.MUTANTS) == sorted(checks.SLIPPED)
    reference = {p.name: p.read_text() for p in (MODULE / "tests/_reference/studytrack").glob("*.py")}
    for name, (file, old, _new) in checks.MUTANTS.items():
        assert reference[file].count(old) == 1, name


# --------------------------------------------------------------------------- other correct solutions

ALT_OPTIONS = '''def split_options(args):
    words = []
    options = {}
    rest = list(args)
    while rest:
        word = rest.pop(0)
        if word.startswith("--"):
            if word not in ("--day", "--note") or not rest:
                raise ValueError(f"bad option {word}")
            options[word.removeprefix("--")] = rest.pop(0)
        else:
            words.append(word)
    return words, options
'''

ALT_REPORT_LINES = '''def report_lines(rows):
    total = sum(minutes for _, minutes in rows)
    width = max([len("Total")] + [len(subject) for subject, _ in rows])
    digits = len(str(total))
    return [name.ljust(width) + "  " + str(minutes).rjust(digits) + " min"
            for name, minutes in [*rows, ("Total", total)]]
'''

ALT_STREAK = '''def streak(days, today):
    one = timedelta(days=1)
    day = today if today in days else today - one
    count = 0
    while day in days:
        count += 1
        day -= one
    return count
'''

ALT_TOTALS = '''def totals(conn, since=None):
    rows = conn.execute("SELECT subject, minutes, day FROM sessions").fetchall()
    sums = {}
    for subject, minutes, day in rows:
        if since is None or date.fromisoformat(day) >= since:
            sums[subject] = sums.get(subject, 0) + minutes
    return sorted(sums.items(), key=lambda item: (-item[1], item[0]))
'''

ALT_MODEL = '''"""One study session."""

import datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class Session(BaseModel):
    subject: str
    minutes: int = Field(gt=0, lt=601)
    day: datetime.date = Field(default_factory=lambda: datetime.date.today())
    note: Optional[str] = None

    @field_validator("subject")
    @classmethod
    def tidy(cls, value):
        value = value.strip()
        if not 1 <= len(value) <= 40:
            raise ValueError("subject must be 1 to 40 characters")
        return value
'''

# The same rule, written with Pydantic's own strip-then-count constraint.
ALT_MODEL_CONSTRAINTS = '''"""One study session."""

import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints


class Session(BaseModel):
    subject: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    minutes: int = Field(ge=1, le=600)
    day: datetime.date = Field(default_factory=datetime.date.today)
    note: str | None = None
'''


def replace_function(text: str, name: str, new: str) -> str:
    begin = text.index(f"def {name}(")
    end = text.find("\n\n\ndef ", begin)
    return text[:begin] + new + (text[end:] if end != -1 else "")


@pytest.mark.parametrize("variant", ["options", "report_lines", "streak", "totals", "model", "model_constraints",
                                     "tests_package", "tests_suffix", "skip_words_in_comments", "fixture_in_the_test_file"])
def test_other_correct_solutions_pass(learner, tmp_path, variant):
    at(learner, 6)
    w = ref.work(learner)
    swaps = {"options": (M1, "split_options", ALT_OPTIONS),
             "report_lines": ("studytrack/reports.py", "report_lines", ALT_REPORT_LINES),
             "streak": ("studytrack/reports.py", "streak", ALT_STREAK),
             "totals": ("studytrack/db.py", "totals", ALT_TOTALS)}
    if variant in swaps:
        rel, name, new = swaps[variant]
        p = w / rel
        p.write_text(replace_function(p.read_text(), name, new))
    elif variant == "model":
        (w / "studytrack/models.py").write_text(ALT_MODEL)
    elif variant == "model_constraints":
        (w / "studytrack/models.py").write_text(ALT_MODEL_CONSTRAINTS)
    elif variant == "tests_package":  # tests as a package, with a helper of their own
        (w / "tests/test_studytrack.py").write_text(ref.TESTS.replace("save_all(", "_save("))
        (w / "tests/__init__.py").write_text("")
    elif variant == "fixture_in_the_test_file":  # no conftest.py: the db fixture is in the test file
        (w / "tests/conftest.py").unlink()
        fixture = "@pytest.fixture" + ref.CONFTEST.split("@pytest.fixture", 1)[1]
        (w / "tests/test_studytrack.py").write_text(
            ref.TESTS.replace("from studytrack.db import add_session,", "from studytrack.db import add_session, connect,")
            + "\n\n" + fixture)
    elif variant == "tests_suffix":  # pytest reads studytrack_test.py too
        (w / "tests/test_studytrack.py").rename(w / "tests/studytrack_test.py")
    else:  # the words skip and skipif in a comment and a string are not a skip
        (w / "tests/test_studytrack.py").write_text(
            "# never use pytest.skip or @pytest.mark.skipif here\n" + ref.TESTS.replace(
                "def test_study_days(db):\n", "def test_study_days(db):\n    \"pytest.mark.xfail\"\n"))
    got = tasks(learner, tmp_path)
    assert all(got[n] for n in range(1, 7)), (variant, run_course(learner, "check", SLUG, "--verbose").stdout)


# --------------------------------------------------------------------------- Tasks 7 and 8

Release = load_helper("_studytrack_release")
CI, RW = ref.CI_WORKFLOW, ref.RELEASE_WORKFLOW

WORKFLOW_MISTAKES = {
    "ci_no_paths": ("tests", CI.replace(
        '    paths:\n      - "work/python-capstone/**"\n      - ".github/workflows/studytrack-tests.yml"\n', ""),
        "runs on every push, whatever it changes"),
    "ci_reportcards_paths": ("tests", CI.replace("work/python-capstone/**", "work/python-packages/**"),
                             "matches reportcard's folder"),
    "ci_no_working_directory": ("tests", CI.replace(
        "    defaults:\n      run:\n        working-directory: work/python-capstone\n", ""),
        "runs in the top of the repository"),
    "ci_reportcards_folder": ("tests", CI.replace("working-directory: work/python-capstone",
                                                  "working-directory: work/python-packages"),
                              "that's reportcard's folder"),
    "ci_no_uv": ("tests", CI.replace("      - uses: astral-sh/setup-uv@v7\n", ""), "doesn't set up uv"),
    "ci_no_checkout": ("tests", CI.replace("      - uses: actions/checkout@v7\n", ""), "no checkout step"),
    "ci_plain_pytest": ("tests", CI.replace("run: uv run pytest", "run: pytest"), "runs pytest without uv"),
    "ci_tab": ("tests", CI.replace("  test:", "\ttest:"), "starts with a tab"),
    # CI that can't fail: each way has its own message
    "ci_no_test_step": ("tests", CI.replace("run: uv run pytest", "run: uv build"), "No step in"),
    "ci_only_echoes_pytest": ("tests", CI.replace("run: uv run pytest", "run: echo uv run pytest"),
                              "only mentions pytest"),
    "ci_only_installs_pytest": ("tests", CI.replace("run: uv run pytest", "run: uv pip install pytest"),
                                "only mentions pytest"),
    "ci_or_true": ("tests", CI.replace("run: uv run pytest", "run: uv run pytest || true"), "`||` means"),
    "ci_or_colon": ("tests", CI.replace("run: uv run pytest", 'run: "uv run pytest || :"'), "`||` means"),
    "ci_or_exit_0": ("tests", CI.replace("run: uv run pytest", "run: uv run pytest || exit 0"), "`||` means"),
    "ci_or_echo": ("tests", CI.replace("run: uv run pytest", 'run: uv run pytest || echo "tests failed"'),
                   "`||` means"),
    "ci_or_true_on_a_later_line": ("tests", CI.replace("run: uv run pytest", "run: |\n          uv run pytest -q || true\n"
                                                       "          echo done"), "`||` means"),
    "ci_piped": ("tests", CI.replace("run: uv run pytest", "run: uv run pytest | tee out.txt"), "with `|`"),
    "ci_continue_on_error": ("tests", CI.replace("        run: uv run pytest\n", "        run: uv run pytest\n"
                                                 "        continue-on-error: true\n"),
                             "has `continue-on-error: true`. GitHub then counts the step"),
    "ci_continue_on_error_quoted": ("tests", CI.replace("        run: uv run pytest\n", "        run: uv run pytest\n"
                                                        "        continue-on-error: \"true\"\n"),
                                    "has `continue-on-error: true`. GitHub then counts the step"),
    "ci_job_continue_on_error": ("tests", CI.replace("    runs-on: ubuntu-latest\n", "    runs-on: ubuntu-latest\n"
                                                     "    continue-on-error: true\n"),
                                 "GitHub then counts the whole job as passed"),
    "ci_step_if_false": ("tests", CI.replace("        run: uv run pytest\n", "        run: uv run pytest\n"
                                             "        if: false\n"), "so GitHub never runs it"),
    "ci_job_if_false": ("tests", CI.replace("    runs-on: ubuntu-latest\n", "    runs-on: ubuntu-latest\n"
                                            "    if: ${{ false }}\n"), "job `test` has `if: false`"),
    "ci_collect_only": ("tests", CI.replace("run: uv run pytest", "run: uv run pytest --collect-only"),
                        "only lists the tests"),
    "ci_prints_the_version": ("tests", CI.replace("run: uv run pytest", "run: uv run pytest --version"),
                              "only prints information"),
    "release_reportcards_tags": ("release", RW.replace("studytrack-v*", "reportcard-v*"), "is reportcard's"),
    "release_plain_tags": ("release", RW.replace("studytrack-v*", "v*"), "doesn't match studytrack-v1.0.0"),
    "release_on_branch": ("release", RW.replace('    tags:\n      - "studytrack-v*"', "    branches: [main]"),
                          "doesn't run when a tag is pushed"),
    "release_read_only": ("release", RW.replace("contents: write", "contents: read"), "permission to make a release"),
    "release_no_build": ("release", RW.replace("      - name: Build the package\n        run: uv build\n", ""),
                         "builds the package"),
    "release_no_token": ("release", RW.replace("        env:\n          GH_TOKEN: ${{ github.token }}\n", ""),
                         "without a token"),
    "release_pasted_token": ("release", RW.replace("${{ github.token }}", "ghp_abcdefghijklmnop0123"),
                             "looks like a real token"),
    "release_dist_twice": ("release", RW.replace(" dist/* ", " work/python-capstone/dist/* "),
                           "doesn't attach the files uv build made"),
}


@pytest.mark.parametrize("name", WORKFLOW_MISTAKES)
def test_workflow_mistake_is_explained(name):
    kind, text, message = WORKFLOW_MISTAKES[name]
    problem = (Release.tests_problem if kind == "tests" else Release.release_problem)(text)
    assert problem and message in problem, problem


@pytest.mark.parametrize("kind,text", [
    ("tests", CI),
    ("release", RW),
    ("tests", CI.replace("run: uv run pytest", "run: uv run --with pytest pytest")),
    ("tests", CI.replace("run: uv run pytest", "run: uv run pytest -q")),
    ("tests", CI.replace("run: uv run pytest", "run: uv run pytest || exit 1")),
    ("tests", CI.replace("run: uv run pytest", "run: |\n          uv run pytest -q\n          echo done")),
    ("tests", CI.replace("run: uv run pytest", "run: |\n          # not  uv run pytest || true\n          uv run pytest")),
    ("tests", CI.replace("run: uv run pytest", "run: uv run pytest | tee out.txt\n        shell: bash")),
    ("tests", CI.replace("        run: uv run pytest\n", "        run: uv run pytest\n        continue-on-error: false\n")),
    ("tests", CI.replace("        run: uv run pytest\n", "        run: uv run pytest\n        if: ${{ always() }}\n")),
    ("tests", CI.replace("run: uv run pytest", "run: uv run pytest || true\n      - run: uv run pytest -q")),
    ("tests", CI.replace("@v7", "@v5")),
    ("tests", CI.replace("checkout@v7", "checkout@v4").replace("setup-uv@v7", "setup-uv@v6")),
    ("tests", CI.replace('"work/python-capstone/**"', "work/python-capstone/**")),
    ("release", RW.replace(" dist/* ", " ./dist/* ")),
    ("release", RW.replace("${{ github.token }}", "${{ secrets.GITHUB_TOKEN }}")),
    ("release", RW.split("      - name: Create the GitHub release")[0]
     + "      - uses: softprops/action-gh-release@v2\n        with:\n          files: work/python-capstone/dist/*\n"),
])
def test_other_correct_workflows_pass(kind, text):
    assert (Release.tests_problem if kind == "tests" else Release.release_problem)(text) is None


CHANGELOG_MISTAKES = {
    "no_section": (ref.CHANGELOG.replace("## [1.0.0]", "## [0.9.0]"), "has no section for 1.0.0"),
    "no_date": (ref.CHANGELOG.replace(f" - {ref.TODAY}", ""), "has no date"),
    "odd_heading": (ref.CHANGELOG.replace("### Added", "### Stuff"), "Keep a Changelog uses only"),
    "nothing_said": (ref.CHANGELOG.split("### Added")[0] + "### Added\n", "doesn't say what changed"),
}


@pytest.mark.parametrize("name", CHANGELOG_MISTAKES)
def test_changelog_mistake_is_explained(name):
    text, message = CHANGELOG_MISTAKES[name]
    problem = Release.changelog_problem(text)
    assert problem and message in problem, problem


def test_lock_mistakes_are_explained():
    pyproject = ref.FINAL_PYPROJECT
    assert Release.lock_problem(ref.LOCK, pyproject) is None
    assert "records studytrack 1.0.0, but pyproject.toml says 1.0.1" in Release.lock_problem(
        ref.LOCK, pyproject.replace('version = "1.0.0"', 'version = "1.0.1"'))
    assert "lists other dependencies" in Release.lock_problem(
        ref.LOCK, pyproject.replace('["pydantic>=2"]', '["pydantic>=2", "rich"]'))
    assert "There's no work/python-capstone/uv.lock" in Release.lock_problem(None, pyproject)
    assert "isn't a lock file uv can read" in Release.lock_problem("not toml [[[", pyproject)


def ready_to_release(learner: Path) -> None:
    """Tasks 1 to 7 done and pushed (the CI commit too); Task 8's files written but not committed."""
    at(learner, 6)
    ref.commit_push(learner, "studytrack: tasks 1 to 6")
    ref.task7(learner)
    ref.stage_task(learner, 8)


@pytest.mark.parametrize("how", ["one_commit", "release_workflow_earlier", "version_before_the_release_workflow"])
def test_release_commit_may_be_split_in_any_sensible_way(learner, tmp_path, how):
    """The tagged commit needs the version, changelog, lock and both workflows to be in place.
    Whether a workflow came in the release commit or in one before it doesn't matter."""
    start(learner, SLUG)
    at(learner, 6)
    if how == "one_commit":  # CI and the release all together, as the capstone first asked
        ref.stage_task(learner, 7)
        ref.stage_task(learner, 8)
    elif how == "release_workflow_earlier":
        ref.commit_push(learner, "studytrack: tasks 1 to 6")
        ref.task7(learner)
        ref.workflows(learner)
        ref.commit_push(learner, "studytrack: the release workflow")
        ref.stage_task(learner, 8)
    else:
        ref.commit_push(learner, "studytrack: tasks 1 to 6")
        ref.task7(learner)
        ref.write(learner, {"pyproject.toml": ref.FINAL_PYPROJECT, "CHANGELOG.md": ref.CHANGELOG, "uv.lock": ref.LOCK})
        ref.commit_push(learner, "studytrack: version 1.0.0")
        ref.stage_task(learner, 8)
    ref.commit_push(learner, ref.RELEASE_MESSAGE)
    ref.tag(learner)
    assert tasks(learner, tmp_path) == {**REQUIRED, 9: False}


def test_lightweight_tag_is_explained(learner):
    ready_to_release(learner)
    ref.commit_push(learner, "studytrack: release 1.0.0")
    ref.tag(learner, annotated=False)
    r = check(learner)
    assert "studytrack-v1.0.0 is a lightweight tag" in r.stdout, r.stdout


def test_unpushed_tag_is_explained_and_missing_in_ci(learner, tmp_path):
    ready_to_release(learner)
    ref.commit_push(learner, "studytrack: release 1.0.0")
    ref.tag(learner, push=False)
    r = check(learner)
    assert "studytrack-v1.0.0 is only on your computer" in r.stdout, r.stdout
    ci = ci_clone(learner, tmp_path)
    r = check(ci, GITHUB_ACTIONS="true")
    assert r.returncode == 1 and "Made it already? Push it." in r.stdout, r.stdout


def test_tag_without_the_workflows_in_its_commit_is_explained(learner):
    """The release workflow came after the tagged commit (the CI workflow is in an earlier
    commit, which is fine), but GitHub runs the tagged commit's files."""
    at(learner, 6)
    ref.commit_push(learner, "studytrack: tasks 1 to 6")
    ref.task7(learner)
    ref.write(learner, ref.STAGES[8])
    ref.commit_push(learner, ref.RELEASE_MESSAGE)
    ref.tag(learner)
    ref.workflows(learner)
    ref.commit_push(learner, "studytrack: the release workflow")
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert failed_tasks(r.stdout)[0] == 8, r.stdout
    assert f"{ref.RELEASE_FILE} is missing or not working in that commit" in r.stdout, r.stdout
    assert ref.CI_FILE not in r.stdout, r.stdout
    assert "GitHub runs the workflows as they are in the tagged commit" in r.stdout, r.stdout
    assert "Move the tag there" in r.stdout, r.stdout


def test_uncommitted_release_is_explained(learner):
    ready_to_release(learner)
    r = check(learner)
    assert r.returncode == 1 and "haven't committed it yet" in r.stdout, r.stdout


def test_changelog_in_reportcards_folder_is_explained(learner):
    ready_to_release(learner)
    ref.remove(learner, "CHANGELOG.md")
    ref.write(learner, {"work/python-packages/CHANGELOG.md": ref.CHANGELOG}, base=".")
    ref.commit_push(learner, "studytrack: release 1.0.0")
    r = check(learner)
    assert "Each package has its own changelog" in r.stdout, r.stdout


def test_old_lock_in_the_release_is_explained(learner):
    ready_to_release(learner)
    ref.write(learner, {"uv.lock": ref.LOCK_0_1_0})
    ref.commit_push(learner, "studytrack: release 1.0.0")
    r = check(learner)
    assert "uv lock" in r.stdout and "records studytrack 0.1.0" in r.stdout, r.stdout


# --------------------------------------------------------------------------- next to git-releases


def test_reportcards_release_neither_counts_nor_gets_blamed(learner, tmp_path):
    """A learner who finished git-releases (reportcard's workflows, tags and changelog) and
    hasn't released studytrack yet: only studytrack's own things are asked for. Then both
    modules pass, locally and in CI. (tests/test_module_git_releases.py has the other side.)"""
    gr.solve_all(learner)
    at(learner, 6)
    ref.commit_push(learner, "studytrack: tasks 1 to 6")
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert failed_tasks(r.stdout)[0] == 7, r.stdout
    assert "reportcard-v0" not in r.stdout and "reportcard-tests.yml" not in r.stdout, r.stdout
    ref.task7(learner)
    r = check(learner)
    assert failed_tasks(r.stdout)[0] == 8, r.stdout
    assert "reportcard-v0" not in r.stdout and "reportcard-tests.yml" not in r.stdout, r.stdout
    ref.task8(learner)
    assert tasks(learner, tmp_path) == {**REQUIRED, 9: False}
    ci = ci_clone(learner, tmp_path)
    assert tasks(ci, tmp_path, GITHUB_ACTIONS="true") == {**REQUIRED, 9: False}
    r = run_course(learner, "check", "git-releases")
    assert r.returncode == 0, r.stdout


# --------------------------------------------------------------------------- Task 9: Docker

Docker = load_helper("_studytrack_docker")
DF = ref.DOCKERFILE

DOCKERFILE_MISTAKES = {
    "other_base": (DF.replace("python:3.12-slim", "python:3.12"), "FROM python:3.12-slim"),
    "copies_everything": (DF.replace("COPY studytrack ./studytrack", "COPY . ."), "copies the whole folder"),
    "copies_a_database": (DF.replace("COPY studytrack ./studytrack",
                                     "COPY studytrack ./studytrack\nCOPY study.db /data/study.db"),
                          "copies a database into the image"),
    "no_uv": (DF.replace("RUN pip install --no-cache-dir uv==0.9.27\n", ""), "doesn't install uv"),
    "no_sync": (DF.replace("RUN uv sync --frozen --no-editable --no-dev\n", ""), "doesn't install studytrack"),
    "lock_after_sync": (DF.replace("COPY pyproject.toml uv.lock ./\n", "COPY pyproject.toml ./\n").replace(
        "ENV PATH", "COPY uv.lock ./\nENV PATH"), "doesn't copy uv.lock in before"),
    "no_path": (DF.replace('ENV PATH="/app/.venv/bin:$PATH"\n', ""), "isn't on the PATH"),
    "no_study_db": (DF.replace("ENV STUDY_DB=/data/study.db\n", ""), "doesn't set STUDY_DB"),
    "study_db_is_the_folder": (DF.replace("/data/study.db", "/data"), "STUDY_DB is /data."),
    "study_db_in_app": (DF.replace("/data/study.db", "/app/study.db"), "STUDY_DB is /app/study.db"),
    "cmd_not_entrypoint": (DF.replace('ENTRYPOINT ["study"]', 'CMD ["study"]'), "Use ENTRYPOINT, which stays"),
    "shell_form": (DF.replace('ENTRYPOINT ["study"]', "ENTRYPOINT study"), "is in shell form"),
    "single_quotes": (DF.replace('ENTRYPOINT ["study"]', "ENTRYPOINT ['study']"), "needs double quotes"),
    "entrypoint_with_a_command": (DF.replace('ENTRYPOINT ["study"]', 'ENTRYPOINT ["study", "report"]'),
                                  "must be just the command"),
}


@pytest.mark.parametrize("name", DOCKERFILE_MISTAKES)
def test_dockerfile_mistake_is_explained(name):
    text, message = DOCKERFILE_MISTAKES[name]
    problem = Docker.dockerfile_problem(text)
    assert problem and message in problem, problem


@pytest.mark.parametrize("text", [
    DF,
    DF.replace("ENV STUDY_DB=/data/study.db", "ENV STUDY_DB /data/study.db"),
    DF.replace("RUN pip install --no-cache-dir uv==0.9.27", "RUN pip install \\\n    --no-cache-dir uv==0.9.27"),
    DF.replace("COPY pyproject.toml uv.lock ./\n", "COPY pyproject.toml ./\nCOPY uv.lock ./\n").replace(
        "COPY studytrack ./studytrack", "COPY studytrack/ /app/studytrack/"),
    DF.replace('ENV PATH="/app/.venv/bin:$PATH"\nENV STUDY_DB=/data/study.db',
               'ENV PATH="/app/.venv/bin:$PATH" STUDY_DB=/data/sessions.db'),
])
def test_other_correct_dockerfiles_pass(text):
    assert Docker.dockerfile_problem(text) is None


def test_no_dockerfile_fails_at_once_without_asking_docker(learner):
    """A learner who skips the optional task: Task 9 fails with one message, and never reaches
    Docker (DOCKER_HOST points nowhere, so asking it would say "I can't reach Docker")."""
    start(learner, SLUG)
    ref.solve(learner)
    r = run_course(learner, "check", SLUG, "--verbose", DOCKER_HOST=NO_DOCKER_HOST)
    assert r.returncode == 0, r.stdout
    assert "There's no work/python-capstone/Dockerfile yet" in r.stdout, r.stdout
    assert "I can't reach Docker" not in r.stdout, r.stdout


def test_no_docker_is_explained(learner, tmp_path):
    start(learner, SLUG)
    ref.solve_all(learner)
    r = run_course(learner, "check", SLUG, "--verbose", DOCKER_HOST=NO_DOCKER_HOST)
    assert r.returncode == 0, r.stdout  # optional: the module is still complete
    assert "I can't reach Docker" in r.stdout and "Codespaces: Rebuild Container" in r.stdout, r.stdout
    assert tasks(learner, tmp_path, DOCKER_HOST=NO_DOCKER_HOST)[9] is False


def docker_works() -> bool:
    try:
        return subprocess.run(["docker", "info"], stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=30).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


needs_docker = pytest.mark.skipif(not docker_works(), reason="Docker isn't running on this machine")


def leftovers(learner: Path) -> str:
    owner = hashlib.sha1(str((learner / ref.WORK).resolve()).encode()).hexdigest()[:12]
    found = ""
    for what in (["ps", "-a"], ["images"]):
        r = subprocess.run(["docker", *what, "-q", "--filter", f"label=course-studytrack-check={owner}"],
                           stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
        found += r.stdout.strip()
    return found


@needs_docker
def test_reference_image_passes_and_is_cleaned_up(learner, tmp_path):
    start(learner, SLUG)
    ref.solve_all(learner)
    assert tasks(learner, tmp_path) == {**REQUIRED, 9: True}
    assert not leftovers(learner), "the checks must remove every image and container they make"
    assert not list((learner / ".scenarios").glob("studytrack-check-*"))


@needs_docker
def test_sessions_saved_inside_the_container_are_explained(learner):
    """STUDY_DB is set twice: the checks read the first, Docker uses the last, outside /data."""
    start(learner, SLUG)
    ref.solve_all(learner)
    ref.write(learner, {"Dockerfile": DF.replace("ENV STUDY_DB=/data/study.db\n",
                                                 "ENV STUDY_DB=/data/study.db\nENV STUDY_DB=/tmp/study.db\n")})
    r = run_course(learner, "check", SLUG, "--verbose")
    assert "the mounted folder is still empty" in r.stdout, r.stdout
    assert not leftovers(learner)


@needs_docker
def test_build_failure_shows_dockers_error(learner):
    start(learner, SLUG)
    ref.solve_all(learner)
    ref.write(learner, {"Dockerfile": DF.replace("ENV PATH", "RUN python -c \"import studytrak\"\nENV PATH")})
    r = run_course(learner, "check", SLUG, "--verbose")
    assert "docker build failed" in r.stdout and "No module named 'studytrak'" in r.stdout, r.stdout
    assert not leftovers(learner)
