"""docker: the module's checks, driven through the CLI.

Most tests need a working Docker and are skipped without one (CI and authors' machines have
it). The no-Docker tests never skip: they prove a learner without Docker gets one friendly
message, quickly, instead of a hang or a skip (a skipped check would count as passed).

Each mistake keeps every earlier task correct (via docker.stage), so the check for the
mistaken task is the next one, and the one the CLI expands and explains.
"""

import ast
import hashlib
import re
import shutil
import subprocess
import time
import uuid
from pathlib import Path

import pytest
from helpers import ROOT, course, load_checks, start
from solutions import docker as ref
from solutions import python_packages

MODULE = ROOT / "modules/docker"
STARTER = MODULE / "starter"


def docker_works() -> bool:
    try:
        return subprocess.run(["docker", "info"], stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=30).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


needs_docker = pytest.mark.skipif(not docker_works(), reason="Docker isn't running on this machine")


@pytest.fixture
def tmp_path():
    """Under the home folder, not the system temp folder: Docker on a Mac (Colima, and Docker
    Desktop with tighter file sharing) can't see /tmp or /var/folders, so `-v` there mounts an
    empty folder. A learner's course folder lives in their home folder too."""
    path = Path.home() / ".cache" / "course-docker-module-tests" / uuid.uuid4().hex[:12]
    path.mkdir(parents=True)
    yield path
    shutil.rmtree(path, ignore_errors=True)


def check(learner):
    return course(learner, "check", "docker")


def at(learner, n, files=None, remove=()):
    """Start the module, finish Tasks 1..n like the reference, then change some files."""
    start(learner, "docker")
    ref.stage(learner, n)
    if files:
        ref.write(learner, files)
    ref.remove(learner, *remove)


# --- static: the lesson, the starter and the reference agree -------------------------------------

def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", (MODULE / "lesson.md").read_text(), re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 5
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"
    assert "OPTIONAL = True" in files[-1].read_text()
    assert all("OPTIONAL = True" not in f.read_text() for f in files[:-1])


def test_lesson_says_the_module_is_optional_and_what_later_modules_assume():
    lesson = (MODULE / "lesson.md").read_text()
    assert "**This module is optional.**" in lesson.split("\n## ")[0]
    assert re.search(r"^## Skip this module\?$", lesson, re.MULTILINE)


def code_blocks(text):
    """The fenced code blocks of a Markdown text, without the indent of a numbered step."""
    blocks, current, indent = [], None, 0
    for line in text.splitlines():
        if line.strip().startswith("```"):
            if current is None:
                current, indent = [], len(line) - len(line.lstrip())
            else:
                blocks.append("".join(part[indent:] + "\n" for part in current))
                current = None
        elif current is not None:
            current.append(line)
    return blocks


def test_lesson_project_files_are_the_reference():
    """Every file a task tells the learner to write is exactly the reference's."""
    blocks = code_blocks((MODULE / "lesson.md").read_text())
    for text in (ref.DOCKERFILE_TASK2, ref.DOCKERFILE_TASK3, ref.DOCKERIGNORE_TASK2):
        assert text in blocks, text
    # The multi-stage example is the reference's Dockerfile.small, minus its project-only end.
    assert ref.SMALL.split('ENV SCORES_FILE')[0] in blocks
    # Task 4's Python lines are the ones the reference adds to main().
    snippet = next(b for b in blocks if "os.environ.get(\"SCORES_FILE\")" in b and "if scores_file" in b)
    assert snippet in ref.MAIN
    # ...and the finished top of main() shown after it is the reference's too.
    top = next(b for b in blocks if b.startswith("def main(argv=None):") and "if scores_file" in b)
    assert top in ref.MAIN
    assert 'ENV SCORES_FILE=/app/scores.csv\nCMD ["report"]\n' in blocks
    assert "data\n" in blocks


def test_lesson_outputs_are_what_the_package_prints():
    checks = load_checks(MODULE)
    lesson = "\n".join(code_blocks((MODULE / "lesson.md").read_text()))
    assert "\n".join(checks.SAMPLE) in lesson
    class_b = [line.split(",") for line in (STARTER / "data/class-b.csv").read_text().strip().split("\n")[1:]]
    assert "\n".join(checks.report_lines([(n, int(s)) for n, s in class_b])) in lesson
    sample = [line.split(",") for line in (STARTER / "scores.csv").read_text().strip().split("\n")[1:]]
    assert checks.report_lines([(n, int(s)) for n, s in sample]) == checks.SAMPLE


def test_starter_package_is_the_finished_python_packages_one():
    for rel, text in python_packages.PACKAGE.items():
        assert (STARTER / rel).read_text() == text, rel
    main = (STARTER / "reportcard/__main__.py").read_text()
    assert main.split("\n", 1)[1] == python_packages.MAIN.split("\n", 1)[1]
    assert (STARTER / "pyproject.toml").read_text() == python_packages.PYPROJECT
    assert 'name = "reportcard"' in (STARTER / "uv.lock").read_text()


def test_the_checks_own_csv_is_new_to_the_learner():
    checks = load_checks(MODULE)
    names = {name for name, _ in checks.CLASS_C}
    for csv in STARTER.rglob("*.csv"):
        assert not names & set(re.findall(r"^([^,\n]+),", csv.read_text(), re.MULTILINE)), csv


def test_dockerfile_parser():
    checks = load_checks(MODULE)
    steps = checks.parse('# a comment\n\nfrom python:3.12-slim AS build\nRUN pip install \\\n'
                         '    --no-cache-dir uv==0.9.27\nENV A=1 B="two words"\nENV OLD value here\n'
                         "CMD ['report']\nENTRYPOINT [\"report\"]\n")
    assert [s.keyword for s in steps] == ["FROM", "RUN", "ENV", "ENV", "CMD", "ENTRYPOINT"]
    assert steps[1].args == "pip install --no-cache-dir uv==0.9.27" and steps[1].line == 4
    assert checks.from_image(steps[0]) == ("python:3.12-slim", "build")
    assert checks.env_names(steps[2]) == ["A", "B"] and checks.env_value(steps[2], "B") == "two words"
    assert checks.env_names(steps[3]) == ["OLD"] and checks.env_value(steps[3], "OLD") == "value here"
    assert steps[4].exec_form() == "broken" and steps[5].exec_form() == ["report"]
    assert checks.parse("CMD report scores.csv")[0].exec_form() is None


# Messages for what a container printed, which the file checks usually catch first.
RUN_OUTPUTS = {
    "no_path": ('docker: Error response from daemon: ... exec: "report": executable file not found in $PATH',
                "Dockerfile", "add ENV PATH=\"/app/.venv/bin:$PATH\" to work/docker/Dockerfile"),
    "no_path_small": ('exec: "report": executable file not found in $PATH', "Dockerfile.small",
                      "ENV lines don't carry over from the build stage"),
    "venv_moved": ("exec /venv/bin/report: no such file or directory", "Dockerfile.small",
                   "A .venv only works at the path it was made at"),
    "editable": ('  File "/app/.venv/bin/report", line 4, in <module>\n    from reportcard.__main__ import main\n'
                 "ModuleNotFoundError: No module named 'reportcard'", "Dockerfile.small", "--no-editable"),
    "no_package": ("/usr/local/bin/python: No module named reportcard",
                   "Dockerfile", "WORKDIR /app comes before COPY reportcard ./reportcard"),
    "dollar": ("error: can't find $SCORES_FILE", "Dockerfile", "Exec form runs no shell"),
    "single_quotes": ("/bin/sh: 1: [report]: not found", "Dockerfile", "It has single quotes"),
    "no_scores": ("error: can't find scores.csv", "Dockerfile", "couldn't find scores.csv in the image"),
    "usage": ("usage: python -m reportcard <scores.csv>", "Dockerfile", "it was given no file"),
    "no_os": ("Traceback (most recent call last):\n  File \"/app/reportcard/__main__.py\", line 10, in main\n"
              "NameError: name 'os' is not defined. Did you forget to import 'os'?", "Dockerfile",
              "Add import os at the top of work/docker/reportcard/__main__.py"),
}


@pytest.mark.parametrize("name", RUN_OUTPUTS)
def test_container_output_gets_its_own_message(name, tmp_path, monkeypatch):
    checks = load_checks(MODULE)
    out, dockerfile, message = RUN_OUTPUTS[name]
    monkeypatch.setenv("COURSE_WORK_DIR", str(tmp_path))
    with pytest.raises(checks.FriendlyFailure) as failure:
        checks.explain_run(checks.Ran(1, "", out), "When I ran your image", checks.SAMPLE, dockerfile)
    assert message in failure.value.friendly, failure.value.friendly


PATH_NOT_FOUND = 'docker: Error response from daemon: ... exec: "report": executable file not found in $PATH'


@pytest.mark.parametrize("name, dockerfile, message, not_message", [
    # PATH is already set right: don't tell the learner to add it again, point at what's missing.
    ("Dockerfile.small", ref.SMALL, "check the COPY --from line", "add ENV PATH"),
    ("Dockerfile", ref.DOCKERFILE_TASK3, "RUN uv sync --frozen --no-editable in work/docker/Dockerfile comes after WORKDIR",
     "add ENV PATH"),
    # PATH is set, but to the wrong folder: say so.
    ("Dockerfile", ref.DOCKERFILE_TASK3.replace("/app/.venv/bin", "/.venv/bin"), "puts /.venv/bin:$PATH on the PATH",
     "add ENV PATH"),
    # PATH isn't set: tell the learner to add it (the final stage, for a multi-stage file).
    ("Dockerfile.small", ref.SMALL.replace('ENV PATH="/app/.venv/bin:$PATH"\n', ""), "add ENV PATH=",
     "check the COPY --from line"),
])
def test_missing_report_command_blames_the_right_line(name, dockerfile, message, not_message, tmp_path, monkeypatch):
    checks = load_checks(MODULE)
    monkeypatch.setenv("COURSE_WORK_DIR", str(tmp_path))
    (tmp_path / name).write_text(dockerfile)
    with pytest.raises(checks.FriendlyFailure) as failure:
        checks.explain_run(checks.Ran(1, "", PATH_NOT_FOUND), "When I ran your image", checks.SAMPLE, name)
    assert message in failure.value.friendly, failure.value.friendly
    assert not_message not in failure.value.friendly, failure.value.friendly


def test_venv_copy_destination_is_resolved_against_workdir(tmp_path, monkeypatch):
    """`./.venv`, `.venv` and `/app/.venv` are all /app/.venv under WORKDIR /app; `.` is /app."""
    checks = load_checks(MODULE)
    monkeypatch.setenv("COURSE_WORK_DIR", str(tmp_path))
    monkeypatch.setenv("COURSE_WORK_ROOT", str(tmp_path))
    good = "COPY --from=build /app/.venv /app/.venv\n"

    def check_with(copy, text=ref.SMALL):
        (tmp_path / "Dockerfile.small").write_text(text.replace(good, copy))
        checks.check_small_file()

    for dest in ("/app/.venv", "./.venv", ".venv", "/app/.venv/", "/app/./.venv"):
        check_with(f"COPY --from=build /app/.venv {dest}\n")
    check_with("COPY --from=build .venv ./.venv\n")  # the source is relative to the build stage's WORKDIR too
    for dest in (".", "./", "/app", "/venv", "other/.venv"):
        with pytest.raises(checks.FriendlyFailure) as failure:
            check_with(f"COPY --from=build /app/.venv {dest}\n")
        assert "A .venv only works at the path it was made at" in failure.value.friendly, dest
    with pytest.raises(checks.FriendlyFailure) as failure:
        check_with("COPY --from=build /app/uv.lock /app/uv.lock\n")
    assert "but not the .venv" in failure.value.friendly


def test_build_error_excerpt_shows_the_failing_step():
    checks = load_checks(MODULE)
    output = (
        "#9 [5/6] COPY reportcard ./reportcard\n#9 DONE 0.0s\n\n#10 [6/6] RUN uv sync --frozen\n"
        "#10 0.172 error: Unable to find lockfile at `uv.lock`\n#10 ERROR: process did not complete\n"
        "------\n > [6/6] RUN uv sync --frozen:\n0.172 error: Unable to find lockfile at `uv.lock`\n------\n"
        "Dockerfile:6\n   6 | >>> RUN uv sync --frozen\nERROR: failed to build: failed to solve: exit code: 2\n"
        "\nView build details: docker-desktop://dashboard/build/x\n")
    excerpt = checks.build_excerpt(output)
    assert excerpt.splitlines()[0].strip() == "------"
    assert ">>> RUN uv sync --frozen" in excerpt and "ERROR: failed to build" in excerpt
    assert "View build details" not in excerpt and "#9" not in excerpt


# --- no Docker: one friendly message, never a skip, never a hang ---------------------------------

NO_DOCKER = "I can't reach Docker, so I can't build or run anything."


def no_docker_check(learner):
    began = time.monotonic()
    r = check(learner)
    assert time.monotonic() - began < 90, "a check without Docker must fail fast, not wait"
    assert r.returncode == 1, r.stdout
    assert NO_DOCKER in r.stdout and "Codespaces: Rebuild Container" in r.stdout, r.stdout
    assert r.stdout.count(NO_DOCKER) == 1, r.stdout
    assert "Traceback" not in r.stdout
    return r


def test_no_docker_daemon_is_explained(learner, monkeypatch):
    monkeypatch.setenv("DOCKER_HOST", "unix:///nonexistent/course-docker-test.sock")
    start(learner, "docker")
    ref.stage(learner, 5, docker=False)  # finished work: every Docker check must still fail
    r = no_docker_check(learner)
    assert "✓ Task 1" not in r.stdout


def test_no_docker_command_is_explained(learner, tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "git").symlink_to(shutil.which("git"))  # the CLI still needs git, not docker
    monkeypatch.setenv("PATH", str(bin_dir))
    start(learner, "docker")
    no_docker_check(learner)


def test_no_docker_fails_every_docker_check_in_the_grader_itself(learner, monkeypatch):
    """Straight from the grader's results: no Docker check passes or is skipped, and every one
    says the same thing."""
    from course.config import Roots
    from course.grading import run_tests

    monkeypatch.setenv("DOCKER_HOST", "unix:///nonexistent/course-docker-test.sock")
    start(learner, "docker")
    ref.stage(learner, 5, docker=False)
    roots = Roots(course=learner, work=learner)
    tests, raw, error = run_tests(roots, "docker", learner / "modules/docker/tests", 120)
    assert error is None, raw
    results = {t.name: t for t in tests}
    for name in ("test_docker_runs_the_python_image", "test_image_prints_the_report",
                 "test_image_runs_the_report_command", "test_image_reads_a_mounted_folder",
                 "test_small_image_works", "test_small_image_is_smaller"):
        assert not results[name].passed, name
        assert results[name].friendly.startswith(NO_DOCKER), (name, results[name].friendly)
    assert "skipped" not in raw.split("\n")[-2], raw


# --- with Docker -----------------------------------------------------------------------------------

@needs_docker
def test_fresh_start_is_explained(learner):
    start(learner, "docker")
    r = check(learner)
    assert r.returncode == 1
    assert "✓ Docker works, and runs python:3.12-slim" in r.stdout
    assert "work/docker/runs.txt has no lines yet" in r.stdout


@needs_docker
def test_reference_solution_passes_every_task(learner):
    at(learner, 5)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout and "✓ Task 5 (optional): Build a smaller image in two stages" in r.stdout
    assert not leftovers(learner), "the checks must remove every image and container they make"


def leftovers(learner):
    """Containers and images the checks made for THIS learner (labelled with its work folder),
    so other tests running at the same time don't count."""
    owner = hashlib.sha1(str((learner / "work/docker").resolve()).encode()).hexdigest()[:12]
    found = ""
    for what in (["ps", "-a"], ["images"]):
        r = subprocess.run(["docker", *what, "-q", "--filter", f"label=course-docker-check={owner}"],
                           stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
        found += r.stdout.strip()
    return found


@needs_docker
def test_optional_task_does_not_block_completion(learner):
    at(learner, 4)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "4/4 tasks done" in r.stdout
    assert "✗ Task 5 (optional)" in r.stdout and "I can't find work/docker/Dockerfile.small" in r.stdout


@needs_docker
def test_wrong_required_task_blocks_completion(learner):
    start(learner, "docker")
    ref.break_it(learner)
    r = check(learner)
    assert r.returncode == 1 and "is in shell form" in r.stdout, r.stdout


T2, T3, T4, SMALL = ref.DOCKERFILE_TASK2, ref.DOCKERFILE_TASK3, ref.DOCKERFILE, ref.SMALL
LINE = "Python 3.12.16 in container {}\n"
MAIN_START = ref.MAIN_START


def main_with(lines):
    """reportcard/__main__.py with `lines` in place of Task 4's lines in main()."""
    return MAIN_START.replace("import csv\nimport sys\n", "import csv\nimport os\nimport sys\n").replace(
        "        argv = sys.argv[1:]\n    if not argv:\n", "        argv = sys.argv[1:]\n" + lines + "    if not argv:\n")


# name: (tasks done first, files to write (None = remove), message, [messages that must NOT show])
MISTAKES = {
    # Task 1
    "runs_missing": (0, {"runs.txt": None}, "I can't find work/docker/runs.txt"),
    "runs_command": (0, {"runs.txt": f"docker run --rm python:3.12-slim python -c \"{ref.TASK1_COMMAND}\"\n"},
                     "has the command itself in it"),
    "runs_host_python": (0, {"runs.txt": LINE.format("codespaces-1a2b3c") + LINE.format("codespaces-1a2b3c")},
                         "isn't a container's name"),
    "runs_once": (0, {"runs.txt": LINE.format("0123456789ab")}, "has one run"),
    "runs_same_twice": (0, {"runs.txt": LINE.format("0123456789ab") * 2}, "has the same container name"),
    "runs_other_python": (0, {"runs.txt": "Python 3.13.1 in container 0123456789ab\n" * 2}, "comes from Python 3.13"),
    "runs_something_else": (0, {"runs.txt": "Hello from a container\n"}, "isn't what the Task 1 command prints"),
    # Task 2: the files
    "no_dockerfile": (1, {}, "I can't find work/docker/Dockerfile. Task 2 asks you to make it"),
    "dockerfile_txt": (1, {"Dockerfile.txt": T2}, "but there's Dockerfile.txt"),
    "dockerfile_in_hello": (1, {"hello/Dockerfile": T2}, "that's the practice one"),
    "no_from": (1, {"Dockerfile": T2.replace("FROM python:3.12-slim\n", "")}, "has no FROM line"),
    "from_not_first": (1, {"Dockerfile": "WORKDIR /app\n" + T2}, "must start with FROM"),
    "from_untagged": (1, {"Dockerfile": T2.replace("python:3.12-slim", "python")}, "with no tag"),
    "from_latest": (1, {"Dockerfile": T2.replace("python:3.12-slim", "python:latest")}, "`latest` moves"),
    "from_full": (1, {"Dockerfile": T2.replace("python:3.12-slim", "python:3.12")}, "the full image, about 1 GB"),
    "from_alpine": (1, {"Dockerfile": T2.replace("3.12-slim", "3.12-alpine")}, "uses python:3.12-slim everywhere"),
    "copy_before_workdir": (1, {"Dockerfile": T2.replace("WORKDIR /app\n", "").replace("COPY scores.csv .\n", "COPY scores.csv .\nWORKDIR /app\n")},
                            "comes before WORKDIR"),
    "no_workdir": (1, {"Dockerfile": T2.replace("WORKDIR /app\n", "").replace("./reportcard", "/app/reportcard").replace("scores.csv .", "scores.csv /app/")},
                   "has no WORKDIR line"),
    "copy_everything": (1, {"Dockerfile": T2.replace("COPY reportcard ./reportcard\n", "COPY . .\n")},
                        "copies everything in work/docker"),
    "copy_work_path": (1, {"Dockerfile": T2.replace("COPY reportcard", "COPY work/docker/reportcard")},
                       "relative to the build context"),
    "copy_one_path": (1, {"Dockerfile": T2.replace("COPY scores.csv .", "COPY scores.csv")}, "only has one path"),
    "no_cmd": (1, {"Dockerfile": T2.split("CMD")[0]}, "has no CMD line"),
    "cmd_shell_form": (1, {"Dockerfile": T2.replace('CMD ["python", "-m", "reportcard", "scores.csv"]', "CMD python -m reportcard scores.csv")},
                       'is in shell form. Write it in exec form, a list of words in double quotes: CMD ["python", "-m", "reportcard", "scores.csv"]'),
    "cmd_single_quotes": (1, {"Dockerfile": T2.replace('"', "'")}, "uses single quotes"),
    "cmd_one_string": (1, {"Dockerfile": T2.replace('["python", "-m", "reportcard", "scores.csv"]', '["python -m reportcard scores.csv"]')},
                       "as ONE word"),
    "no_dockerignore": (1, {"Dockerfile": T2}, "I can't find work/docker/.dockerignore"),
    "dockerignore_no_dot": (1, {"Dockerfile": T2, "dockerignore": ref.DOCKERIGNORE_TASK2}, "but there's dockerignore"),
    "dockerignore_no_venv": (1, {"Dockerfile": T2, ".dockerignore": "**/__pycache__\n"}, "doesn't leave out .venv"),
    "dockerignore_plain_pycache": (1, {"Dockerfile": T2, ".dockerignore": ".venv\n__pycache__\n"},
                                   "only matches a __pycache__ folder at the top"),
    # Task 2: building and running
    "no_copy_scores": (1, {"Dockerfile": T2.replace("COPY scores.csv .\n", ""), ".dockerignore": ref.DOCKERIGNORE_TASK2},
                       "couldn't find scores.csv in the image"),
    "cmd_no_file": (1, {"Dockerfile": T2.replace(', "scores.csv"]', "]"), ".dockerignore": ref.DOCKERIGNORE_TASK2},
                    "printed its usage line"),
    "copy_package_contents": (1, {"Dockerfile": T2.replace("COPY reportcard ./reportcard", "COPY reportcard ."),
                                  ".dockerignore": ref.DOCKERIGNORE_TASK2}, "copies what's INSIDE the reportcard folder"),
    "dockerignore_hides_code": (1, {"Dockerfile": T2, ".dockerignore": ref.DOCKERIGNORE_TASK2 + "reportcard\n"},
                                ".dockerignore leaves it out of the build context"),
    "copy_misspelled": (1, {"Dockerfile": T2.replace("COPY reportcard ", "COPY reportcards "), ".dockerignore": ref.DOCKERIGNORE_TASK2},
                        "COPY can't find reportcards in work/docker"),
    "unknown_instruction": (1, {"Dockerfile": T2.replace("COPY scores.csv", "COPPY scores.csv"), ".dockerignore": ref.DOCKERIGNORE_TASK2},
                            "Docker doesn't know the instruction COPPY"),
    # Task 3
    "pip_project": (2, {"Dockerfile": T2.replace("WORKDIR /app\n", "WORKDIR /app\nCOPY pyproject.toml ./\n").replace(
        "COPY scores.csv .", "RUN pip install --no-cache-dir .\nCOPY scores.csv .").replace(
        '["python", "-m", "reportcard", "scores.csv"]', '["report", "scores.csv"]')}, "installs the project with pip"),
    "no_uv": (2, {}, "doesn't install uv"),
    "uv_after_code": (2, {"Dockerfile": T3.replace("RUN pip install --no-cache-dir uv==0.9.27\n", "").replace(
        "COPY reportcard ./reportcard\n", "COPY reportcard ./reportcard\nRUN pip install --no-cache-dir uv==0.9.27\n")},
        "AFTER your code is copied in"),
    "no_sync": (2, {"Dockerfile": T3.replace("RUN uv sync --frozen --no-editable\n", "")}, "installs uv, but never uses it"),
    # A mistake made in Task 3 is reported under Task 3 (never as Task 2 going red again).
    "no_lock": (2, {"Dockerfile": T3.replace("COPY pyproject.toml uv.lock ./", "COPY pyproject.toml ./")},
                "doesn't copy uv.lock in", "✗ Task 2"),
    "no_env_path": (2, {"Dockerfile": T3.replace('ENV PATH="/app/.venv/bin:$PATH"\n', "")}, "isn't on the PATH"),
    "cmd_python_m": (2, {"Dockerfile": T3.replace('["report", "scores.csv"]', '["python", "-m", "reportcard", "scores.csv"]')},
                     "should run your report command"),
    "env_path_wrong": (2, {"Dockerfile": T3.replace("/app/.venv/bin", "/.venv/bin")}, "the container can't find the report command", "✗ Task 2"),
    "uv_version_typo": (2, {"Dockerfile": T3.replace("uv==0.9.27", "uv==0.9.2777")}, "pip couldn't find what you asked it to install",
                        "✗ Task 2"),
    # Task 4: Python
    "main_ignores_env": (3, {"Dockerfile": T4, ".dockerignore": ref.DOCKERIGNORE}, "main() doesn't read SCORES_FILE yet",
                         "✗ Task 2", "✗ Task 3"),
    "image_no_import_os": (3, {"Dockerfile": T4, ".dockerignore": ref.DOCKERIGNORE,
                               "reportcard/__main__.py": ref.MAIN.replace("import os\n", "")}, "Add import os",
                           "✗ Task 2", "✗ Task 3"),
    "main_ignores_env_python_only": (3, {}, "main() doesn't read SCORES_FILE yet"),
    "main_no_import": (3, {"reportcard/__main__.py": ref.MAIN.replace("import os\n", "")}, "Add import os"),
    "main_environ_index": (3, {"reportcard/__main__.py": main_with('    if not argv:\n        argv = [os.environ["SCORES_FILE"]]\n')},
                           "crashes when it isn't set"),
    "main_none": (3, {"reportcard/__main__.py": main_with('    if not argv:\n        argv = [os.environ.get("SCORES_FILE")]\n')},
                  "None was used as a file name"),
    "main_default_in_python": (3, {"reportcard/__main__.py": main_with(
        '    if not argv:\n        argv = [os.environ.get("SCORES_FILE", "scores.csv")]\n')}, "not from a default in Python"),
    "main_env_wins": (3, {"reportcard/__main__.py": main_with(
        '    if os.environ.get("SCORES_FILE"):\n        argv = [os.environ["SCORES_FILE"]]\n')},
        "a file named on the command line should win"),
    # Task 4: the image
    "cmd_dollar": (3, {"reportcard/__main__.py": ref.MAIN, ".dockerignore": ref.DOCKERIGNORE,
                       "Dockerfile": T4.replace('CMD ["report"]', 'CMD ["report", "$SCORES_FILE"]')}, "has $SCORES_FILE in it"),
    "no_env_default": (3, {"reportcard/__main__.py": ref.MAIN, ".dockerignore": ref.DOCKERIGNORE,
                           "Dockerfile": T4.replace("ENV SCORES_FILE=/app/scores.csv\n", "")}, "doesn't set SCORES_FILE"),
    "cmd_still_names_file": (3, {"reportcard/__main__.py": ref.MAIN, ".dockerignore": ref.DOCKERIGNORE,
                                 "Dockerfile": T4.replace('CMD ["report"]', 'CMD ["report", "scores.csv"]')},
                             "a file named on the command line always wins"),
    "dockerignore_no_data": (3, {"reportcard/__main__.py": ref.MAIN, "Dockerfile": T4}, "doesn't leave out the data folder"),
    "env_default_wrong": (3, {"reportcard/__main__.py": ref.MAIN, ".dockerignore": ref.DOCKERIGNORE,
                              "Dockerfile": T4.replace("ENV SCORES_FILE=/app/scores.csv", "ENV SCORES_FILE=/app/data/scores.csv")},
                          "couldn't find /app/data/scores.csv in the image"),
    # Task 5
    "small_misnamed": (4, {"Dockerfile-small": SMALL}, "but there's Dockerfile-small"),
    "small_one_stage": (4, {"Dockerfile.small": T4}, "has only one FROM"),
    "small_no_name": (4, {"Dockerfile.small": SMALL.replace(" AS build", "").replace("--from=build", "--from=0")}, "has no name"),
    "small_from_build": (4, {"Dockerfile.small": SMALL.replace("\nFROM python:3.12-slim\n", "\nFROM build\n")}, "starts FROM build"),
    "small_installs_uv": (4, {"Dockerfile.small": SMALL.replace("COPY --from", "RUN pip install --no-cache-dir uv==0.9.27\nCOPY --from")},
                          "installs or runs uv"),
    "small_no_copy_from": (4, {"Dockerfile.small": SMALL.replace("COPY --from=build /app/.venv /app/.venv\n", "")},
                           "copies nothing from the build stage"),
    "small_wrong_stage": (4, {"Dockerfile.small": SMALL.replace("--from=build", "--from=builder")}, "copies from a stage called builder"),
    "small_moves_venv": (4, {"Dockerfile.small": SMALL.replace("/app/.venv /app/.venv", "/app/.venv /venv")}, "moves .venv to /venv"),
    "small_venv_into_workdir": (4, {"Dockerfile.small": SMALL.replace("/app/.venv /app/.venv", "/app/.venv .")},
                                "moves .venv to /app."),
    "small_no_venv_copy": (4, {"Dockerfile.small": SMALL.replace("/app/.venv /app/.venv", "/app/uv.lock /app/uv.lock")},
                           "but not the .venv"),
    "small_editable": (4, {"Dockerfile.small": SMALL.replace("--frozen --no-editable", "--frozen")}, "installs reportcard editable"),
    "small_no_path": (4, {"Dockerfile.small": SMALL.replace('ENV PATH="/app/.venv/bin:$PATH"\n', "")},
                      "ENV lines don't carry over from the build stage"),
    "small_no_scores_env": (4, {"Dockerfile.small": SMALL.replace("ENV SCORES_FILE=/app/scores.csv\n", "")}, "doesn't set SCORES_FILE"),
    "small_not_smaller": (4, {"Dockerfile.small": SMALL.replace("COPY --from=build /app/.venv /app/.venv\n",
                                                                "COPY --from=build /app/.venv /app/.venv\nCOPY --from=build /usr/local /usr/local\n")},
                          "It should be clearly smaller"),
}


@needs_docker
@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(learner, name):
    done, files, message, *wrong = MISTAKES[name]
    at(learner, done, {k: v for k, v in files.items() if v is not None},
       remove=[k for k, v in files.items() if v is None])
    r = check(learner)
    optional = done == 4
    assert r.returncode == (0 if optional else 1), r.stdout
    assert message in r.stdout, r.stdout
    # The task this mistake belongs to, or an earlier one whose build or run it breaks.
    failed = [int(n) for n in re.findall(r"✗ Task (\d+)", r.stdout)]
    assert failed and failed[0] <= done + 1, r.stdout
    for w in wrong:
        assert w not in r.stdout, r.stdout


@needs_docker
@pytest.mark.parametrize("files", [
    # Other correct ways to write the files must pass too.
    {"Dockerfile": T4.replace("COPY scores.csv .", "COPY scores.csv /app/").replace(
        "COPY reportcard ./reportcard", "COPY reportcard/ /app/reportcard/")},
    {"Dockerfile": T4.replace('CMD ["report"]', 'ENTRYPOINT ["report"]').replace("FROM ", "from ")},
    {"Dockerfile": T4.replace("RUN pip install --no-cache-dir uv==0.9.27", "RUN pip install \\\n    --no-cache-dir uv==0.9.27").replace(
        "ENV SCORES_FILE=/app/scores.csv", "ENV SCORES_FILE scores.csv")},
    {".dockerignore": "# not for the image\n.venv/\n**/__pycache__/\ndata/\n"},
    {"Dockerfile.small": SMALL.replace("AS build", "AS builder").replace("--from=build", "--from=builder")},
    # .venv copied to the same place, written relative to WORKDIR /app.
    {"Dockerfile.small": SMALL.replace("/app/.venv /app/.venv", "/app/.venv ./.venv")},
    {"Dockerfile.small": SMALL.replace("/app/.venv /app/.venv", "/app/.venv .venv")},
    {"reportcard/__main__.py": main_with('    scores_file = os.getenv("SCORES_FILE")\n'
                                         "    if not argv and scores_file:\n        argv = [scores_file]\n")},
])
def test_other_correct_solutions_pass(learner, files):
    at(learner, 5, files)
    r = check(learner)
    assert r.returncode == 0 and "✗" not in r.stdout, r.stdout
