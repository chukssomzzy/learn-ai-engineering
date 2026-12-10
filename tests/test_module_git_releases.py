"""git-releases: the module's checks, driven through the CLI, on a learner's real repo.

The learner's repo comes from the `learner` fixture (a template copy with a bare `origin`
standing in for GitHub). CI is simulated two ways: a fresh clone of origin (what
actions/checkout with fetch-depth 0 gives: only what was pushed), graded with
GITHUB_ACTIONS=true; and, for a run started by pushing a tag, that clone with the tag
re-fetched as a plain commit, which is what actions/checkout does to it.
"""

from __future__ import annotations

import ast
import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from helpers import ROOT, commit_all, course, git, start
from solutions import git_releases as gr
from solutions import python_packages as pk
from solutions.git_releases import CI_FILE, CI_WORKFLOW, PKG, RELEASE_FILE, RELEASE_WORKFLOW

SLUG = "git-releases"
MODULE = ROOT / "modules" / SLUG
TITLES = {
    1: "Run the tests on every push",
    2: "Prepare the release",
    3: "Tag the release",
    4: "Publish releases from tags",
}


def run_course(repo: Path, *args: str, **env: str) -> subprocess.CompletedProcess:
    """`course` as in helpers.course, plus extra environment (GITHUB_ACTIONS etc.)."""
    e = {k: v for k, v in os.environ.items() if not k.startswith(("GITHUB_", "COURSE_"))}
    e.update(PYTHONPATH=str(repo / "src"), NO_COLOR="1", **env)
    return subprocess.run([sys.executable, "-m", "course", *args], cwd=repo, env=e,
                          capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=300)


def check(repo: Path, **env: str) -> subprocess.CompletedProcess:
    return run_course(repo, "check", SLUG, **env)


def tasks(repo: Path, tmp_path: Path, **env: str) -> dict[int, bool]:
    report = tmp_path / "report.json"
    run_course(repo, "check", SLUG, "--json", str(report), **env)
    module = json.loads(report.read_text())["modules"][0]
    return {t["number"]: t["passed"] for t in module["tasks"]}


def ci_clone(learner: Path, tmp_path: Path, ref: str = "main", name: str = "ci") -> Path:
    dest = tmp_path / name
    origin = git(learner, "remote", "get-url", "origin").strip()
    git(tmp_path, "clone", "-q", "-b", ref, origin, str(dest))
    return dest


@pytest.fixture
def me(learner: Path) -> Path:
    """A learner who finished python-packages and started this module."""
    gr.package(learner)
    start(learner, SLUG)
    commit_all(learner, "git-releases: start")
    git(learner, "push", "-q", "origin", "HEAD:main")
    return learner


def write(repo: Path, rel: str, text: str) -> None:
    gr.write(repo, rel, text)


def out(r: subprocess.CompletedProcess) -> str:
    return r.stdout + r.stderr


# --------------------------------------------------------------------------- shape of the module


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", (MODULE / "lesson.md").read_text(), re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == len(TITLES)
    for f in files:
        number = int(re.match(r"test_task(\d+)_", f.name).group(1))
        tree = ast.parse(f.read_text())
        assert ast.get_docstring(tree).strip() == TITLES[number]
        assert (str(number), TITLES[number]) in headings, f.name
        optional = [n for n in tree.body if isinstance(n, ast.Assign) and n.targets[0].id == "OPTIONAL"]
        assert optional and optional[0].value.value == (number == 4)


def test_module_tests_never_skip():
    """A skipped check counts as passed, so the checks never skip."""
    for f in (MODULE / "tests").glob("*.py"):
        assert "pytest.skip" not in f.read_text() and "skipif" not in f.read_text(), f.name


def lesson_section(heading: str) -> str:
    """The text of one `##`/`###` section of the lesson, from its heading to the next one."""
    text = (MODULE / "lesson.md").read_text()
    start = text.index(f"\n{heading}\n") + 1
    nxt = re.search(r"^#{2,3} ", text[start + len(heading):], re.MULTILINE)
    return text[start:start + len(heading) + nxt.start()] if nxt else text[start:]


def test_the_lesson_shows_a_terminal_route_to_both_workflow_files():
    lesson = (MODULE / "lesson.md").read_text()
    assert lesson.count("mkdir -p .github/workflows") == 2
    for rel in (CI_FILE, RELEASE_FILE):
        assert f"code {rel}" in lesson, rel


def test_the_uv_build_example_shows_the_names_a_learner_gets_at_that_point():
    """Read before Task 2, pyproject.toml still says what python-packages wrote."""
    version = re.search(r'^version = "([^"]+)"', pk.PYPROJECT, re.MULTILINE).group(1)
    section = lesson_section("### Building the package: uv build")
    assert f"reportcard-{version}-py3-none-any.whl" in section and f"reportcard-{version}.tar.gz" in section
    later = gr.CHANGELOG_020.split("## [")[2].split("]")[0]  # the version Task 2 sets
    assert f"reportcard-{later}" in section and "After Task 2" in section, "say what changes"
    assert f"reportcard-{later}-py3-none-any" not in section.split("The version in the names")[0]


def test_the_lesson_says_a_tag_push_also_runs_the_tests_workflow():
    lesson = (MODULE / "lesson.md").read_text()
    assert "runs for **every** tag you push" in lesson
    assert "*reportcard tests* on the **Actions** tab" in lesson_section("### Task 3: Tag the release")
    assert "*reportcard tests*" in lesson_section("### Task 4: Publish releases from tags")


def test_pinned_actions_are_not_on_the_deprecated_node_runtime():
    """checkout and setup-uv v4/v6 run on Node 20, which GitHub has deprecated: v7 runs on 24."""
    for f in [MODULE / "lesson.md", MODULE / "hints.md", *(MODULE / "tests").glob("*.py")]:
        text = f.read_text()
        assert "actions/checkout@v4" not in text and "setup-uv@v6" not in text, f.name
    lesson = (MODULE / "lesson.md").read_text()
    assert "actions/checkout@v7" in lesson and "astral-sh/setup-uv@v7" in lesson
    assert "only use actions from people you trust" in lesson


def test_quiz_q3_says_what_form_the_answer_takes():
    quiz = yaml.safe_load((MODULE / "quiz.yaml").read_text())["questions"]
    q3 = next(q for q in quiz if q["id"] == "q3")
    assert "whole command" in q3["prompt"] and "starting with git" in q3["prompt"]


def test_hints_headings_quote_messages_the_checks_can_print():
    """A learner finds their hint by matching the message: each heading needs a phrase that a
    check can really print (string pieces of the check code, f-string pieces included)."""
    printed = []
    for f in (MODULE / "tests").glob("*.py"):
        for node in ast.walk(ast.parse(f.read_text())):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                printed.append(node.value)
    lost = []
    for heading in re.findall(r"^### (.+)$", (MODULE / "hints.md").read_text(), re.MULTILINE):
        phrases = re.findall(r'"([^"]+)"', heading)
        assert phrases, heading
        if not any(p in piece for p in phrases for piece in printed):
            lost.append(heading)
    assert not lost, lost


def test_reference_workflows_are_in_the_lesson():
    lesson = (MODULE / "lesson.md").read_text()
    assert CI_WORKFLOW in lesson
    assert RELEASE_WORKFLOW in lesson


# --------------------------------------------------------------------------- the whole module


def test_reference_solution_passes_locally_and_in_ci(me, tmp_path):
    gr.solve(me)
    r = check(me)
    assert r.returncode == 0, out(r)
    assert tasks(me, tmp_path) == {1: True, 2: True, 3: True, 4: False}

    ci = ci_clone(me, tmp_path)
    assert tasks(ci, tmp_path, GITHUB_ACTIONS="true") == {1: True, 2: True, 3: True, 4: False}
    r = run_course(ci, "ci", GITHUB_ACTIONS="true")
    assert r.returncode == 0, out(r)

    # python-packages is still green with the bumped version, the changelog and the dev group
    r = course(me, "check", "python-packages")
    assert r.returncode == 0, r.stdout


def test_optional_task_passes_locally_and_in_ci(me, tmp_path):
    gr.solve_all(me)
    assert tasks(me, tmp_path) == {1: True, 2: True, 3: True, 4: True}
    ci = ci_clone(me, tmp_path)
    assert tasks(ci, tmp_path, GITHUB_ACTIONS="true") == {1: True, 2: True, 3: True, 4: True}


def test_ci_run_started_by_the_tag_push(me, tmp_path):
    """actions/checkout re-fetches the pushed tag as a plain commit: still annotated for the checks."""
    gr.solve(me)
    ci = ci_clone(me, tmp_path, ref="reportcard-v0.2.0")
    commit = git(ci, "rev-parse", "reportcard-v0.2.0^{commit}").strip()
    git(ci, "update-ref", "refs/tags/reportcard-v0.2.0", commit)
    assert git(ci, "cat-file", "-t", "refs/tags/reportcard-v0.2.0").strip() == "commit"
    env = dict(GITHUB_ACTIONS="true", GITHUB_REF="refs/tags/reportcard-v0.2.0")
    assert tasks(ci, tmp_path, **env) == {1: True, 2: True, 3: True, 4: False}
    # ...but a tag that really is lightweight on GitHub is still caught in such a run
    git(me, "push", "-q", "origin", "--delete", "reportcard-v0.2.0")
    git(me, "tag", "-d", "reportcard-v0.2.0")
    gr.tag(me, "0.2.0", annotated=False)
    ci2 = ci_clone(me, tmp_path, ref="reportcard-v0.2.0", name="ci2")
    r = check(ci2, **env)
    assert "lightweight tag" in r.stdout, r.stdout


def test_fresh_start_fails_in_plain_english(me):
    r = check(me)
    assert r.returncode == 1
    assert "Unexpected error" not in out(r), out(r)
    assert "There's no workflow file of yours in .github/workflows yet" in r.stdout, r.stdout


def test_missing_python_packages_work_points_back(learner):
    start(learner, SLUG)
    r = check(learner)
    assert "Modules, packages and uv" in r.stdout and "uv run course start python-packages" in r.stdout, r.stdout


# --------------------------------------------------------------------------- Task 1 mistakes


def add_dev_group(repo: Path) -> None:
    p = repo / PKG / "pyproject.toml"
    p.write_text(p.read_text() + gr.DEV_GROUP)


def test_no_tests_and_failing_tests_are_explained(me):
    add_dev_group(me)
    write(me, CI_FILE, CI_WORKFLOW)
    tests = me / PKG / "tests" / "test_reportcard.py"
    good = tests.read_text()
    tests.unlink()
    r = check(me)
    assert "Your package has no tests yet" in r.stdout and "No tests yet?" in r.stdout, r.stdout
    tests.write_text(good + "\n\ndef test_wrong():\n    from reportcard import grade\n    assert grade(90) == 'B'\n")
    r = check(me)
    assert "Some of the package's tests fail" in r.stdout and "test_wrong" in r.stdout, r.stdout


def test_pytest_dependency_is_explained(me, tmp_path):
    write(me, CI_FILE, CI_WORKFLOW)
    r = check(me)
    assert "uv add --dev pytest" in r.stdout and "Failed to spawn" in r.stdout, r.stdout
    p = me / PKG / "pyproject.toml"
    p.write_text(p.read_text().replace("dependencies = []", 'dependencies = ["pytest>=8"]'))
    r = check(me)
    assert "move it to the dev group" in r.stdout, r.stdout
    p.write_text(p.read_text().replace('dependencies = ["pytest>=8"]', "dependencies = []"))
    # `uv run --with pytest pytest` in the workflow works too
    write(me, CI_FILE, CI_WORKFLOW.replace("uv run pytest", "uv run --with pytest pytest"))
    assert tasks(me, tmp_path)[1]


@pytest.mark.parametrize("where", [
    "work/python-packages/.github/workflows/reportcard-tests.yml",
    ".github/workflow/reportcard-tests.yml",
    "github/workflows/reportcard-tests.yml",
])
def test_workflow_in_the_wrong_folder(me, where):
    add_dev_group(me)
    write(me, where, CI_WORKFLOW)
    r = check(me)
    assert f"I found a workflow at {where}" in r.stdout and "GitHub only looks in one folder" in r.stdout, r.stdout


def test_workflow_with_the_wrong_extension(me):
    add_dev_group(me)
    write(me, CI_FILE + ".txt", CI_WORKFLOW)
    r = check(me)
    assert "only reads workflow files whose names end in .yml or .yaml" in r.stdout, r.stdout


def test_steps_written_into_the_course_workflow(me):
    add_dev_group(me)
    check_yml = me / ".github/workflows/check.yml"
    check_yml.write_text(check_yml.read_text() + "\n      - run: uv run pytest\n        working-directory: work/python-packages\n")
    r = check(me)
    assert "the course's own" in r.stdout and "git restore .github/workflows/check.yml" in r.stdout, r.stdout


BROKEN = {
    "tab": (CI_WORKFLOW.replace("    runs-on", "\truns-on"), "starts with a tab"),
    "indent": (CI_WORKFLOW.replace("      - name: Run the tests\n        run:", "      - name: Run the tests\n       run:"),
               "isn't valid YAML. The YAML reader stopped at line 23,"),
    "paths under on": (CI_WORKFLOW.replace("    paths:\n      - \"work/python-packages/**\"\n      - \".github/workflows/reportcard-tests.yml\"\n  pull_request:",
                                           "  paths:\n    - \"work/python-packages/**\"\n  pull_request:"),
                       "`paths:` is directly under `on:`"),
    "no paths": ("name: t\non: push\njobs:\n" + CI_WORKFLOW.split("jobs:\n")[1], "runs on every push, whatever it changes"),
    "one star": (CI_WORKFLOW.replace("python-packages/**", "python-packages/*"), "One * stops at a /"),
    "folder only": (CI_WORKFLOW.replace("python-packages/**", "python-packages"), "A folder's name on its own matches nothing"),
    "dot slash": (CI_WORKFLOW.replace('"work/python-packages/**"', '"./work/python-packages/**"'), "starts with ./"),
    "everything": (CI_WORKFLOW.replace('"work/python-packages/**"', '"**"'), "also matches work/python-text/solution.py"),
    "tags only": (CI_WORKFLOW.replace("  push:\n    paths:", "  push:\n    tags:\n      - \"x\"\n    paths:"), "only when you push a tag"),
    "top folder": (CI_WORKFLOW.replace("    defaults:\n      run:\n        working-directory: work/python-packages\n", ""),
                   "runs in the top of the repository, but your package is in work/python-packages"),
    "wrong folder": (CI_WORKFLOW.replace("working-directory: work/python-packages", "working-directory: python-packages"),
                     "runs in python-packages, but your package is in work/python-packages"),
    "no uv": (CI_WORKFLOW.replace("run: uv run pytest", "run: pytest"), "runs pytest without uv"),
    "no checkout": (CI_WORKFLOW.replace("      - uses: actions/checkout@v7\n", ""), "has no checkout step"),
    "no setup-uv": (CI_WORKFLOW.replace("      - uses: astral-sh/setup-uv@v7\n", ""), "doesn't set up uv"),
    "late checkout": (CI_WORKFLOW.replace("      - uses: actions/checkout@v7\n", "") + "      - uses: actions/checkout@v7\n",
                      "steps run from top to bottom"),
    "no version": (CI_WORKFLOW.replace("actions/checkout@v7", "actions/checkout"), "with no version"),
    "wd on uses": (CI_WORKFLOW.replace("      - uses: astral-sh/setup-uv@v7\n", "      - uses: astral-sh/setup-uv@v7\n        working-directory: work/python-packages\n"),
                   "is a `uses:` step with `working-directory:`"),
    "step typo": (CI_WORKFLOW.replace("    steps:", "    step:"), "`step:` should be `steps:`"),
    "uses and run": (CI_WORKFLOW.replace("      - uses: astral-sh/setup-uv@v7\n", "      - uses: astral-sh/setup-uv@v7\n        run: uv sync\n"),
                     "has both `uses:` and `run:`"),
    "no pytest step": (CI_WORKFLOW.replace("run: uv run pytest", "run: uv sync"), "No step in .github/workflows/reportcard-tests.yml runs your tests"),
    "no runs-on": (CI_WORKFLOW.replace("    runs-on: ubuntu-latest\n", ""), "has no `runs-on:`"),
    "jobs typo": (CI_WORKFLOW.replace("jobs:", "job:"), "should be `jobs:`"),
}


def test_workflow_mistakes_are_explained(me):
    add_dev_group(me)
    seen = []
    for name, (text, message) in BROKEN.items():
        write(me, CI_FILE, text)
        r = check(me)
        assert message in r.stdout, f"{name}:\n{r.stdout}"
        assert "Unexpected error" not in out(r), out(r)
        seen.append(name)
    assert len(seen) == len(BROKEN)


def first_see(stdout: str) -> str:
    """The lesson section the first failing check links to."""
    m = re.search(r"📖 see: modules/git-releases/(lesson\.md#[\w-]+)", stdout)
    assert m, stdout
    return m.group(1)


# Each problem links to the section that explains it (not to whatever word the message holds).
CI_SEE = {
    "no checkout": "uses-and-run",
    "no setup-uv": "uses-and-run",
    "no version": "uses-and-run",
    "uses and run": "uses-and-run",
    "no uv": "uses-and-run",
    "no pytest step": "uses-and-run",
    "late checkout": "jobs-and-steps",
    "step typo": "jobs-and-steps",
    "top folder": "where-the-commands-run-working-directory",
    "wd on uses": "where-the-commands-run-working-directory",
    "tab": "yaml-in-five-minutes",
    "paths under on": "triggers-on",
    "one star": "only-when-the-package-changes-paths",
}


def test_workflow_problems_link_to_the_right_section(me):
    add_dev_group(me)
    for name, anchor in CI_SEE.items():
        write(me, CI_FILE, BROKEN[name][0])
        assert first_see(check(me).stdout) == f"lesson.md#{anchor}", name


def test_failing_package_tests_link_to_task_1_not_to_the_no_tests_section(me):
    add_dev_group(me)
    write(me, CI_FILE, CI_WORKFLOW)
    tests = me / PKG / "tests" / "test_reportcard.py"
    tests.write_text(tests.read_text() + "\n\ndef test_wrong():\n    assert 1 == 2\n")
    stdout = check(me).stdout
    assert "Some of the package's tests fail" in stdout
    assert first_see(stdout) == "lesson.md#task-1-run-the-tests-on-every-push"


WORKING = {
    "step working-directory": CI_WORKFLOW.replace("    defaults:\n      run:\n        working-directory: work/python-packages\n", "")
    .replace("        run: uv run pytest\n", "        run: uv run pytest\n        working-directory: work/python-packages\n"),
    "cd first": CI_WORKFLOW.replace("    defaults:\n      run:\n        working-directory: work/python-packages\n", "")
    .replace("run: uv run pytest", "run: cd work/python-packages && uv run pytest"),
    "cd on its own line": CI_WORKFLOW.replace("    defaults:\n      run:\n        working-directory: work/python-packages\n", "")
    .replace("run: uv run pytest", "run: |\n          uv --version\n          cd work/python-packages\n          uv run pytest"),
    "--directory": CI_WORKFLOW.replace("    defaults:\n      run:\n        working-directory: work/python-packages\n", "")
    .replace("run: uv run pytest", "run: uv run --directory work/python-packages pytest"),
    "push list and on as a list": "name: t\non:\n  push:\n    paths: [\"work/python-packages/**\"]\n  workflow_dispatch:\njobs:\n" + CI_WORKFLOW.split("jobs:\n")[1],
    "yaml extension, branches main": CI_WORKFLOW.replace("  push:\n", "  push:\n    branches: [main]\n"),
}


def test_working_variants_pass(me, tmp_path):
    add_dev_group(me)
    for name, text in WORKING.items():
        (me / CI_FILE).unlink(missing_ok=True)
        write(me, CI_FILE.replace(".yml", ".yaml") if "yaml" in name else CI_FILE, text)
        assert tasks(me, tmp_path)[1], f"{name}:\n{check(me).stdout}"
        for f in (me / ".github/workflows").glob("reportcard-tests.*"):
            f.unlink()


# --------------------------------------------------------------------------- Task 2 mistakes


def finish_task1(me: Path) -> None:
    gr.task1(me)


def test_version_mistakes_are_explained(me):
    finish_task1(me)
    gr.set_version(me, "0.2.0")
    r = check(me)
    assert "You changed the version to 0.2.0" in r.stdout and "haven't committed it" in r.stdout, r.stdout
    gr.set_version(me, "v0.2.0")
    commit_all(me, "bump")
    r = check(me)
    assert "no v there" in r.stdout, r.stdout
    gr.set_version(me, "0.2")
    commit_all(me, "bump again")
    r = check(me)
    assert "exactly three numbers" in r.stdout, r.stdout


def changelog_case(me: Path, text: str) -> str:
    gr.write(me, f"{PKG}/CHANGELOG.md", text)
    commit_all(me, "changelog")
    return check(me).stdout


def test_changelog_mistakes_are_explained(me):
    finish_task1(me)
    gr.set_version(me, "0.2.0")
    commit_all(me, "bump")
    r = check(me)
    assert "There's no work/python-packages/CHANGELOG.md yet" in r.stdout, r.stdout

    good = gr.CHANGELOG_020
    gr.write(me, f"{PKG}/CHANGELOG.md", good)
    r = check(me)
    assert "is saved, but not committed yet" in r.stdout, r.stdout
    (me / PKG / "CHANGELOG.md").unlink()

    gr.write(me, f"{PKG}/CHANGES.md", good)
    r = check(me)
    assert "Name it exactly CHANGELOG.md" in r.stdout, r.stdout
    (me / PKG / "CHANGES.md").unlink()

    top = me / "CHANGELOG.md"
    course_log = top.read_text()
    top.write_text(good)
    r = check(me)
    assert "the course's own changelog" in r.stdout, r.stdout
    top.write_text(course_log)

    today = gr.TODAY
    cases = {
        "no date": (good.replace(f"## [0.2.0] - {today}", "## [0.2.0]"), "has no date"),
        "bad date": (good.replace(today, "08/12/2026"), "Write it as year-month-day"),
        "wrong level": (good.replace("## [0.2.0]", "### [0.2.0]"), "starts with exactly two #"),
        "other version": (good.replace("[0.2.0]", "[0.1.5]"), "has no section for 0.2.0 (it has: 0.1.5)"),
        "no lines": (good.split("### Added")[0], "doesn't say what changed"),
        "odd kind": (good.replace("### Added", "### New stuff"), "uses only these six"),
        "no kind": (good.replace("### Added\n\n", ""), "need a kind of change above them"),
        "order": (good + "\n## [0.3.0] - 2027-01-01\n\n### Added\n\n- x\n", "aren't newest first"),
    }
    for name, (text, message) in cases.items():
        stdout = changelog_case(me, text)
        assert message in stdout, f"{name}:\n{stdout}"
    stdout = changelog_case(me, good)
    assert "Task 3: Tag the release  ← next" in stdout, stdout


# --------------------------------------------------------------------------- Task 3 mistakes


def ready_to_tag(me: Path) -> None:
    gr.task1(me)
    gr.task2(me)


def test_no_tag_locally_and_unpushed_tag_in_ci(me, tmp_path):
    ready_to_tag(me)
    r = check(me)
    assert 'git tag -a reportcard-v0.2.0 -m "reportcard 0.2.0"' in r.stdout, r.stdout
    gr.tag(me, "0.2.0", push=False)
    r = check(me)
    assert "is only in your Codespace" in r.stdout and "git push origin reportcard-v0.2.0" in r.stdout, r.stdout
    ci = ci_clone(me, tmp_path)
    r = check(ci, GITHUB_ACTIONS="true")
    assert "There's no reportcard-v<version> tag yet" in r.stdout and "Made it already? Push it." in r.stdout, r.stdout
    git(me, "push", "-q", "origin", "reportcard-v0.2.0")
    assert tasks(me, tmp_path)[3]


def test_plain_and_misnamed_tags_are_explained(me, tmp_path):
    ready_to_tag(me)
    gr.tag(me, "0.2.0", name="v0.2.0")
    r = check(me)
    assert "You made the tag v0.2.0, without the package's name" in r.stdout, r.stdout
    assert "git push origin --delete v0.2.0" in r.stdout and "git tag -d v0.2.0" in r.stdout, r.stdout
    git(me, "push", "-q", "origin", "--delete", "v0.2.0")
    git(me, "tag", "-d", "v0.2.0")
    gr.tag(me, "0.2.0", name="reportcard-0.2.0", push=False)
    r = check(me)
    assert "the checks look for exactly reportcard-v<version>" in r.stdout, r.stdout
    git(me, "tag", "-d", "reportcard-0.2.0")
    # the course's own tags (no work/python-packages in their commit) are never blamed
    first = git(me, "rev-list", "--max-parents=0", "HEAD").split()[0]
    git(me, "tag", "v0.6.0", first)
    r = check(me)
    assert "There's no reportcard-v<version> tag yet" in r.stdout, r.stdout


def run_commands(repo: Path, message: str, start: str) -> None:
    """Run the `git ...` lines that follow `start` in a check's message, as a learner would."""
    lines = message[message.index(start):].splitlines()[1:]
    for line in lines:
        line = line.strip()
        if not line.startswith("git "):
            break
        git(repo, *shlex.split(line)[1:])


def test_lightweight_tag_is_fixed_by_the_message(me, tmp_path):
    ready_to_tag(me)
    gr.tag(me, "0.2.0", annotated=False)
    r = check(me)
    assert "is a lightweight tag" in r.stdout, r.stdout
    assert "git push origin --delete reportcard-v0.2.0" in r.stdout, r.stdout
    run_commands(me, r.stdout, "the commit doesn't change):")
    r = check(me)
    assert r.returncode == 0, r.stdout


def test_tag_before_the_release_commit_is_fixed_by_the_message(me, tmp_path):
    gr.task1(me)
    gr.tag(me, "0.2.0")  # tagged first...
    gr.task2(me)         # ...then committed the bump and the changelog
    r = check(me)
    assert 'where work/python-packages/pyproject.toml has version = "0.1.0", not "0.2.0"' in r.stdout, r.stdout
    assert "Move the tag there" in r.stdout, r.stdout
    run_commands(me, r.stdout, "the commits don't change):")
    r = check(me)
    assert r.returncode == 0, r.stdout


def test_retagged_after_push_and_main_not_pushed(me, tmp_path):
    ready_to_tag(me)
    gr.tag(me, "0.2.0", annotated=False)
    git(me, "tag", "-d", "reportcard-v0.2.0")
    gr.tag(me, "0.2.0", push=False)  # remade, but GitHub still has the old one
    r = check(me)
    assert "GitHub has an older reportcard-v0.2.0" in r.stdout, r.stdout
    git(me, "push", "-q", "origin", "--delete", "reportcard-v0.2.0")
    git(me, "push", "-q", "origin", "reportcard-v0.2.0")
    assert tasks(me, tmp_path)[3]

    # a later release: committed and tagged, the tag pushed, main not
    gr.set_version(me, "0.2.1")
    gr.write(me, f"{PKG}/CHANGELOG.md", gr.CHANGELOG_020.replace("## [Unreleased]\n", f"## [Unreleased]\n\n## [0.2.1] - {gr.TODAY}\n\n### Fixed\n\n- Nothing, really.\n"))
    commit_all(me, "reportcard: release 0.2.1")
    gr.tag(me, "0.2.1")
    git(me, "tag", "-d", "reportcard-v0.2.0")  # so 0.2.1 is the only candidate
    r = check(me)
    assert "you pushed the tag, but not main" in r.stdout, r.stdout
    git(me, "push", "-q", "origin", "main")
    assert tasks(me, tmp_path)[3]


def test_unreachable_origin_is_not_held_against_you(me, tmp_path):
    gr.solve(me)
    git(me, "remote", "set-url", "origin", str(tmp_path / "nowhere.git"))
    assert tasks(me, tmp_path)[3]


# --------------------------------------------------------------------------- Task 4


RELEASE_BROKEN = {
    "plain tags": (RELEASE_WORKFLOW.replace('"reportcard-v*"', '"v*"'), "doesn't match your tags"),
    "all tags": (RELEASE_WORKFLOW.replace('"reportcard-v*"', '"*"'), "also matches tags that aren't reportcard's"),
    "release event": (RELEASE_WORKFLOW.replace('  push:\n    tags:\n      - "reportcard-v*"', "  release:\n    types: [published]"),
                      "runs when a release is made"),
    "and branches": (RELEASE_WORKFLOW.replace("    tags:", "    branches: [main]\n    tags:"), "also runs when you push commits"),
    "no permissions": (RELEASE_WORKFLOW.replace("permissions:\n  contents: write\n\n", ""), "permission to make a release"),
    "no token": (RELEASE_WORKFLOW.replace("        env:\n          GH_TOKEN: ${{ github.token }}\n", ""), "runs gh without a token"),
    "real token pasted in": (RELEASE_WORKFLOW.replace("${{ github.token }}", "ghp_" + "a1B2" * 9),
                             "Never paste a real token into a file"),
    "fine-grained token pasted in": (RELEASE_WORKFLOW.replace("${{ github.token }}", "github_pat_" + "a1B2" * 9),
                                     "revoke it"),
    "token without the braces": (RELEASE_WORKFLOW.replace("${{ github.token }}", "github.token"),
                                 "something GitHub can't fill in"),
    "some other secret": (RELEASE_WORKFLOW.replace("${{ github.token }}", "${{ secrets.MY_TOKEN }}"),
                          "something GitHub can't fill in"),
    "no build": (RELEASE_WORKFLOW.replace("run: uv build", "run: uv sync"), "builds the package"),
    "build at the top": (RELEASE_WORKFLOW.replace("    defaults:\n      run:\n        working-directory: work/python-packages\n", "")
                         .replace("run: uv run pytest", "run: uv run pytest work/python-packages/tests"),
                         "There it builds the course's own project"),
    "no files": (RELEASE_WORKFLOW.replace(" dist/*", ""), "doesn't attach the files uv build made"),
    "no release": (RELEASE_WORKFLOW.split("      - name: Create the GitHub release")[0], "never creates the release"),
    "action with a relative path": (RELEASE_WORKFLOW.split("      - name: Create the GitHub release")[0]
                                    + "      - uses: softprops/action-gh-release@v2\n        with:\n          files: dist/*\n",
                                    "Write the whole path: work/python-packages/dist/*"),
}


def test_release_workflow_mistakes_are_explained(me, tmp_path):
    gr.solve(me)
    for name, (text, message) in RELEASE_BROKEN.items():
        write(me, RELEASE_FILE, text)
        shown = check(me).stdout
        assert message in shown, f"{name}:\n{shown}"


RELEASE_SEE = {
    "no build": "building-the-package-uv-build",
    "build at the top": "where-the-commands-run-working-directory",
    "no release": "a-github-release",
    "no files": "a-github-release",
    "no permissions": "permissions-and-the-token",
    "no token": "permissions-and-the-token",
    "token without the braces": "permissions-and-the-token",
    "plain tags": "triggers-on",
    "no checkout": "uses-and-run",
    "no setup-uv": "uses-and-run",
}


def test_release_workflow_problems_link_to_the_right_section(me):
    gr.solve(me)
    cases = dict(RELEASE_BROKEN)
    cases["no checkout"] = (RELEASE_WORKFLOW.replace("      - uses: actions/checkout@v7\n", ""), "has no checkout step")
    cases["no setup-uv"] = (RELEASE_WORKFLOW.replace("      - uses: astral-sh/setup-uv@v7\n", ""), "doesn't set up uv")
    for name, anchor in RELEASE_SEE.items():
        write(me, RELEASE_FILE, cases[name][0])
        shown = check(me).stdout
        assert cases[name][1] in shown, f"{name}:\n{shown}"
        assert first_see(shown) == f"lesson.md#{anchor}", f"{name}:\n{shown}"


def test_a_misnamed_tag_links_to_tags_in_a_monorepo(me):
    ready_to_tag(me)
    gr.tag(me, "0.2.0", name="v0.2.0")
    assert first_see(check(me).stdout) == "lesson.md#tags-in-a-monorepo"


@pytest.mark.parametrize("value", [
    "${{ github.token }}", "${{github.token}}", "${{  github.token  }}",
    "${{ secrets.GITHUB_TOKEN }}", "${{secrets.GITHUB_TOKEN}}",
])
def test_release_workflow_accepts_githubs_own_token(me, tmp_path, value):
    gr.solve(me)
    text = RELEASE_WORKFLOW.replace("${{ github.token }}", value)
    assert text != RELEASE_WORKFLOW or value == "${{ github.token }}"
    write(me, RELEASE_FILE, text)
    gr.task2(me, "0.3.0", gr.CHANGELOG_030)
    gr.task3(me, "0.3.0")
    assert tasks(me, tmp_path)[4]


def test_release_workflow_token_in_job_env_is_checked_too(me):
    gr.solve(me)
    text = RELEASE_WORKFLOW.replace("        env:\n          GH_TOKEN: ${{ github.token }}\n", "")
    text = text.replace("    runs-on: ubuntu-latest\n",
                        "    runs-on: ubuntu-latest\n    env:\n      GH_TOKEN: " + "ghp_" + "a1B2" * 9 + "\n", 1)
    assert "ghp_" in text
    write(me, RELEASE_FILE, text)
    assert "Never paste a real token into a file" in check(me).stdout


def test_release_workflow_needs_a_new_tag(me, tmp_path):
    gr.solve(me)
    write(me, RELEASE_FILE, RELEASE_WORKFLOW)
    commit_all(me, "add the release workflow")
    git(me, "push", "-q", "origin", "main")
    shown = check(me).stdout
    assert "GitHub runs the workflow files as they are in the tagged commit" in shown, shown
    assert 'version = "0.3.0"' in shown and "git push origin reportcard-v0.3.0" in shown, shown
    # following the message: a new release, with the workflow in its commit
    gr.task2(me, "0.3.0", gr.CHANGELOG_030)
    gr.task3(me, "0.3.0")
    assert tasks(me, tmp_path)[4]


def test_release_with_an_action_and_the_full_path_passes(me, tmp_path):
    gr.solve(me)
    text = (RELEASE_WORKFLOW.split("      - name: Create the GitHub release")[0]
            + "      - uses: softprops/action-gh-release@v2\n        with:\n"
            "          files: work/python-packages/dist/*\n")
    write(me, RELEASE_FILE, text)
    gr.task2(me, "0.3.0", gr.CHANGELOG_030)
    gr.task3(me, "0.3.0")
    assert tasks(me, tmp_path) == {1: True, 2: True, 3: True, 4: True}


def test_ci_on_a_branch_push_has_no_local_main(me, tmp_path):
    """A push of another branch: CI has origin/main but no local main."""
    gr.solve(me)
    git(me, "switch", "-q", "-c", "more-work")
    write(me, "work/git-releases/notes.md", "notes\n")
    commit_all(me, "notes")
    git(me, "push", "-q", "-u", "origin", "more-work")
    ci = ci_clone(me, tmp_path, ref="more-work")
    assert not git(ci, "branch", "--list", "main").strip()
    assert tasks(ci, tmp_path, GITHUB_ACTIONS="true") == {1: True, 2: True, 3: True, 4: False}


def test_solve_does_python_packages_first(learner, tmp_path):
    """The generic harness: start the module, then solve, on a learner with nothing done."""
    start(learner, SLUG)
    gr.solve(learner)
    if git(learner, "status", "--porcelain").strip():  # as the platform's harness does
        commit_all(learner, "done")
    r = check(learner)
    assert r.returncode == 0, r.stdout


def test_learner_who_skipped_the_optional_tests_uses_the_lesson_snippet(learner, tmp_path):
    gr.package(learner, with_tests=False)
    start(learner, SLUG)
    gr.solve(learner)
    assert tasks(learner, tmp_path) == {1: True, 2: True, 3: True, 4: False}
    r = course(learner, "check", "python-packages")
    assert r.returncode == 0, r.stdout  # the snippet even earns python-packages' optional Task 6


# --------------------------------------------------------------------------- next to the capstone
# The python-capstone's studytrack has its own workflows (studytrack-*.yml) and its own tags
# (studytrack-v*) in the same repository. They belong to another package: never graded as
# reportcard's, and never blamed as a misnamed reportcard tag.


def studytrack_workflows(repo: Path, release: bool = True) -> None:
    from solutions import python_capstone as cap
    write(repo, cap.CI_FILE, cap.CI_WORKFLOW)
    if release:
        write(repo, cap.RELEASE_FILE, cap.RELEASE_WORKFLOW)


def test_studytrack_workflows_are_not_reportcards(me):
    studytrack_workflows(me)
    shown = check(me).stdout
    assert "There's no workflow file of yours in .github/workflows yet" in shown, shown
    assert "studytrack" not in shown, shown


def test_studytrack_release_workflow_is_not_reportcards(me, tmp_path):
    gr.solve(me)
    studytrack_workflows(me)
    commit_all(me, "studytrack workflows")
    git(me, "push", "-q", "origin", "main")
    r = check(me)
    assert r.returncode == 0, out(r)
    assert "There's no release workflow in .github/workflows yet" in r.stdout, r.stdout
    assert tasks(me, tmp_path) == {1: True, 2: True, 3: True, 4: False}


def test_studytrack_tag_is_not_a_misnamed_reportcard_tag(me):
    ready_to_tag(me)
    git(me, "tag", "-a", "studytrack-v1.0.0", "-m", "studytrack 1.0.0")
    shown = check(me).stdout
    assert "There's no reportcard-v<version> tag yet" in shown, shown
    assert "studytrack-v1.0.0" not in shown, shown


def test_finished_capstone_keeps_git_releases_green(me, tmp_path):
    from solutions import python_capstone as cap
    gr.solve_all(me)
    start(me, "python-capstone")
    cap.solve(me)
    assert tasks(me, tmp_path) == {1: True, 2: True, 3: True, 4: True}
    ci = ci_clone(me, tmp_path)
    assert tasks(ci, tmp_path, GITHUB_ACTIONS="true") == {1: True, 2: True, 3: True, 4: True}
