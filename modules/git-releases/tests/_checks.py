"""Shared helpers for this module's task checks (not a test file itself).

The project ships the `reportcard` package from python-packages (work/python-packages):

- Workflow files can't run here, so they are graded by reading them: the YAML is parsed and
  its triggers, jobs and steps are compared with what GitHub needs. Every workflow file of the
  learner's in .github/workflows is a candidate; the one that gets furthest is graded, and its
  first problem is explained. The course's own three workflow files are never graded.
- Tags and commits are read from the learner's real repo with plumbing (`for-each-ref`,
  `cat-file`, `merge-base`), never by matching Git's wording. A CI checkout (fetch-depth 0)
  only has what was pushed, so there a tag that exists is a pushed tag. Locally, "pushed" is
  asked of origin with `git ls-remote`; when that can't answer (offline), it isn't held
  against the learner: CI grades again.
- actions/checkout, on a run started by pushing a tag, re-fetches that one tag as a plain
  commit, so an annotated tag looks lightweight in that run. When GITHUB_REF names the tag,
  origin is asked instead (`ls-remote` lists a peeled `^{}` line only for annotated tags).

Every subprocess has a timeout and no stdin; git never gets the chance to open an editor.
"""

from __future__ import annotations

import datetime
import functools
import os
import posixpath
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from course.testing import fail, work_root

PKG = "work/python-packages"
PYPROJECT = f"{PKG}/pyproject.toml"
CHANGELOG = f"{PKG}/CHANGELOG.md"
PREFIX = "reportcard-v"
FIRST_VERSION = (0, 1, 0)  # what python-packages' Task 5 wrote
WORKFLOWS = ".github/workflows"
COURSE_WORKFLOWS = ("check.yml", "platform.yml", "release-please.yml")
# Other packages in the same repository, with workflows and tags of their own (the
# python-capstone's studytrack): never graded as reportcard's, never blamed as a misnamed tag.
OTHER_PACKAGES = ("studytrack-",)


def theirs(name: str) -> bool:
    """A workflow file or a tag that belongs to another package of the course."""
    return name.lower().startswith(OTHER_PACKAGES)
CI_FILE = f"{WORKFLOWS}/reportcard-tests.yml"
RELEASE_FILE = f"{WORKFLOWS}/reportcard-release.yml"
GIT_TIMEOUT = 20
TEST_TIMEOUT = 60

TAG_RE = re.compile(r"^reportcard-v(\d+)\.(\d+)\.(\d+)$")
PLAIN_TAG_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")
SEMVER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")

# Lesson anchors
BEFORE = "lesson.md#before-you-start"
NO_TESTS = "lesson.md#no-tests-yet"
SEMVER = "lesson.md#versions-semantic-versioning"
TAGS = "lesson.md#tags-names-for-releases"
ANNOTATED = "lesson.md#lightweight-and-annotated-tags"
PUSHING = "lesson.md#pushing-tags"
FIXING = "lesson.md#fixing-a-tag"
MONOREPO = "lesson.md#tags-in-a-monorepo"
CHANGELOG_SEE = "lesson.md#a-changelog"
YAML_SEE = "lesson.md#yaml-in-five-minutes"
WORKFLOW_SEE = "lesson.md#a-workflow-file"
TRIGGERS = "lesson.md#triggers-on"
PATHS = "lesson.md#only-when-the-package-changes-paths"
JOBS = "lesson.md#jobs-and-steps"
USES_RUN = "lesson.md#uses-and-run"
WHERE = "lesson.md#where-the-commands-run-working-directory"
BUILD = "lesson.md#building-the-package-uv-build"
GH_RELEASE = "lesson.md#a-github-release"
PERMISSIONS = "lesson.md#permissions-and-the-token"
TASK1 = "lesson.md#task-1-run-the-tests-on-every-push"
TASK2 = "lesson.md#task-2-prepare-the-release"
TASK3 = "lesson.md#task-3-tag-the-release"
TASK4 = "lesson.md#task-4-publish-releases-from-tags"

PUSH_HINT = (
    "(This check also runs on GitHub, which only has what you pushed. Made it already? Push it.)"
)


# Which section to re-read for a workflow problem. The first phrase found in the message wins, so
# the order matters: "never creates the release" also mentions the token, and "builds the
# package" appears in it too. Anything else gets the caller's default.
WORKFLOW_SEE_RULES = (
    ("never creates the release", GH_RELEASE),
    ("release step comes before", GH_RELEASE),
    ("has no checkout step", USES_RUN),
    ("doesn't set up uv", USES_RUN),
    ("with no version", USES_RUN),
    ("both `uses:` and `run:`", USES_RUN),
    ("steps run from top to bottom", JOBS),
    ("working-directory", WHERE),
    ("runs in ", WHERE),
    ("permission", PERMISSIONS),
    ("token", PERMISSIONS),
    ("builds the package. Add one", BUILD),
)


def see_for(problem: str, default: str) -> str:
    """The lesson section that explains a workflow problem, picked by what it says."""
    for phrase, section in WORKFLOW_SEE_RULES:
        if phrase in problem:
            return section
    return default


# --------------------------------------------------------------------------- running things


def run(cmd: list[str], cwd: Path | None = None, timeout: int = GIT_TIMEOUT,
        env: dict | None = None) -> subprocess.CompletedProcess | None:
    """Run a command with no stdin and a timeout. None if it couldn't run or took too long."""
    e = dict(os.environ)
    e.update(GIT_TERMINAL_PROMPT="0", GIT_EDITOR="true", GIT_PAGER="cat", LC_ALL="C")
    if env:
        e.update(env)
    try:
        return subprocess.run(cmd, cwd=cwd or work_root(), env=e, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None


def git(*args: str) -> str | None:
    """git's output, or None if it failed."""
    r = run(["git", *args])
    if r is None or r.returncode != 0:
        return None
    return r.stdout


def git_ok(*args: str) -> bool:
    r = run(["git", *args])
    return r is not None and r.returncode == 0


def in_ci() -> bool:
    return os.environ.get("GITHUB_ACTIONS") == "true"


def show(commit: str, path: str) -> str | None:
    """A file as committed in `commit`, or None."""
    if not git_ok("cat-file", "-e", f"{commit}:{path}"):
        return None
    return git("show", f"{commit}:{path}")


def short(commit: str) -> str:
    return commit[:7]


def subject(commit: str) -> str:
    return (git("log", "-1", "--format=%s", commit) or "").strip()


def is_ancestor(commit: str, ref: str) -> bool:
    return git_ok("merge-base", "--is-ancestor", commit, ref)


def has_ref(ref: str) -> bool:
    return git_ok("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")


def head() -> str | None:
    out = git("rev-parse", "--verify", "--quiet", "HEAD^{commit}")
    return out.strip() if out else None


def today() -> str:
    return datetime.date.today().isoformat()


def vstr(v: tuple[int, int, int]) -> str:
    return ".".join(map(str, v))


def semver(text: object) -> tuple[int, int, int] | None:
    m = SEMVER_RE.match(str(text).strip()) if isinstance(text, str) else None
    return tuple(int(x) for x in m.groups()) if m else None  # type: ignore[return-value]


# --------------------------------------------------------------------------- the package (python-packages)


def read_toml(text: str | None) -> dict | None:
    if text is None:
        return None
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return None


def pyproject_on_disk() -> str | None:
    p = work_root() / PYPROJECT
    return p.read_text(encoding="utf-8") if p.is_file() else None


def version_in(text: str | None) -> object:
    data = read_toml(text) or {}
    return (data.get("project") or {}).get("version")


def require_package() -> dict:
    """The package from python-packages must be there; returns its pyproject data."""
    root = work_root()
    text = pyproject_on_disk()
    back = ("This module ships the reportcard package you built in the module *Modules, packages "
            "and uv* (python-packages), in work/python-packages. ")
    if not (root / PKG).is_dir():
        fail(back + "I can't find work/python-packages at all. Do that module first "
             "(uv run course start python-packages), finish its required tasks, and check it "
             "with: uv run course check python-packages", see=BEFORE)
    if text is None:
        fail(back + "I can't find work/python-packages/pyproject.toml: that's its Task 5. Finish "
             "it, and check with: uv run course check python-packages", see=BEFORE)
    data = read_toml(text)
    if data is None:
        try:
            tomllib.loads(text)
        except tomllib.TOMLDecodeError as exc:
            fail(f"Python can't read work/python-packages/pyproject.toml: {exc}. Fix that line "
                 "(text needs double quotes), then check again.", see=BEFORE)
    project = data.get("project") or {}
    if project.get("name") != "reportcard":
        fail(back + f"Its pyproject.toml should say name = \"reportcard\" in [project], but I "
             f"found {project.get('name')!r}. Check python-packages again: "
             "uv run course check python-packages", see=BEFORE)
    if not (root / PKG / "reportcard" / "__init__.py").is_file():
        fail(back + "I can't find work/python-packages/reportcard/__init__.py: the package "
             "itself is missing. Finish that module's Tasks 2 to 5 first: "
             "uv run course check python-packages", see=BEFORE)
    return data


def require_tests() -> list[Path]:
    folder = work_root() / PKG / "tests"
    files = sorted(folder.glob("test_*.py")) if folder.is_dir() else []
    if not files:
        fail("Your package has no tests yet, so a workflow would have nothing to run. They "
             "were the optional Task 6 of python-packages. Make "
             "work/python-packages/tests/test_reportcard.py as shown in the lesson's section "
             "\"No tests yet?\", then try them: (cd work/python-packages && uv run pytest)",
             see=NO_TESTS)
    return files


@dataclass
class TestRun:
    code: int | None
    output: str


@functools.lru_cache(maxsize=None)
def run_package_tests() -> TestRun:
    """The package's tests, on a copy, with this Python's pytest (no network, no uv)."""
    clutter = shutil.ignore_patterns(".venv", "venv", "__pycache__", ".pytest_cache", "dist",
                                     "build", "*.egg-info", "uv.lock")
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "pytest.ini").write_text("[pytest]\n")  # stop pytest looking further up
        copy = Path(tmp) / "project"
        shutil.copytree(work_root() / PKG, copy, ignore=clutter)
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("COURSE_", "PYTEST_", "PYTHON", "VIRTUAL_ENV"))}
        env.update(PYTHONDONTWRITEBYTECODE="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", NO_COLOR="1",
                   PYTHONIOENCODING="utf-8")
        cmd = [sys.executable, "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider",
               "--color=no", "-rfE"]
        try:
            p = subprocess.run(cmd, cwd=copy, env=env, stdin=subprocess.DEVNULL,
                               capture_output=True, text=True, timeout=TEST_TIMEOUT)
        except subprocess.TimeoutExpired:
            return TestRun(None, "")
        return TestRun(p.returncode, (p.stdout + p.stderr).replace(str(copy), PKG))


PYTEST_REQ = re.compile(r"^\s*pytest\s*($|[<>=!~;\[ ])")


def pytest_requirement(data: dict) -> str:
    """Where pyproject lists pytest: 'dev', 'dependencies' or ''."""
    groups = data.get("dependency-groups") or {}
    dev = groups.get("dev") if isinstance(groups, dict) else None
    legacy = ((data.get("tool") or {}).get("uv") or {}).get("dev-dependencies")
    for lst in (dev, legacy):
        if isinstance(lst, list) and any(isinstance(x, str) and PYTEST_REQ.match(x) for x in lst):
            return "dev"
    deps = (data.get("project") or {}).get("dependencies")
    if isinstance(deps, list) and any(isinstance(x, str) and PYTEST_REQ.match(x) for x in deps):
        return "dependencies"
    return ""


# --------------------------------------------------------------------------- YAML workflows


@dataclass
class Workflow:
    rel: str                     # as the learner sees it: .github/workflows/x.yml
    text: str
    data: dict | None = None
    error: str | None = None     # a friendly "can't read it" message


def parse_workflow(rel: str, text: str) -> Workflow:
    wf = Workflow(rel, text)
    lines = text.splitlines()
    for n, line in enumerate(lines, 1):
        indent = line[: len(line) - len(line.lstrip())]
        if "\t" in indent:
            wf.error = (f"{rel}, line {n} starts with a tab. YAML only allows spaces for "
                        "indenting: delete the tab and type spaces (2 per level).")
            return wf
    try:
        data = yaml.safe_load(text)
    except yaml.MarkedYAMLError as exc:
        mark = exc.problem_mark or exc.context_mark
        n = mark.line + 1 if mark else 0
        shown = lines[n - 1] if 0 < n <= len(lines) else ""
        problem = " ".join(str(x) for x in (exc.context, exc.problem) if x)
        wf.error = (
            f"GitHub can't read {rel}: it isn't valid YAML. The YAML reader stopped at line {n}, "
            f"saying \"{problem}\":\n  {n} | {shown}\nThe mistake is on that line or just above it. "
            "Usually it's the indentation: lines at the same level must start in exactly the "
            "same column, and a line ending in : opens a block whose lines are indented 2 more "
            "spaces. A list item starts with \"- \" (a dash and a space)."
        )
        return wf
    except yaml.YAMLError as exc:
        wf.error = f"GitHub can't read {rel}: it isn't valid YAML ({exc})."
        return wf
    if data is None:
        wf.error = f"{rel} is empty. Write the workflow in it and save it."
    elif not isinstance(data, dict):
        wf.error = (f"{rel} doesn't have the shape of a workflow: it should be keys at the left "
                    "edge, like name:, on: and jobs:, each followed by its settings.")
    else:
        wf.data = data
    return wf


def learner_workflows() -> list[Workflow]:
    folder = work_root() / WORKFLOWS
    found = []
    if folder.is_dir():
        for p in sorted(folder.iterdir()):
            if p.is_file() and p.suffix.lower() in (".yml", ".yaml") and p.name not in COURSE_WORKFLOWS \
                    and not theirs(p.name):
                found.append(parse_workflow(f"{WORKFLOWS}/{p.name}",
                                            p.read_text(encoding="utf-8", errors="replace")))
    return found


def workflows_at(commit: str) -> list[Workflow]:
    out = git("ls-tree", "--name-only", f"{commit}:{WORKFLOWS}") or ""
    found = []
    for name in out.split():
        if name.lower().endswith((".yml", ".yaml")) and name not in COURSE_WORKFLOWS and not theirs(name):
            text = show(commit, f"{WORKFLOWS}/{name}")
            if text is not None:
                found.append(parse_workflow(f"{WORKFLOWS}/{name}", text))
    return found


SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache", "dist"}
COURSE_DIRS = {"modules", "src", "tests", "docs", "scripts", ".devcontainer", ".scenarios",
               ".claude", "evaluations"}


def misplaced_workflows() -> list[str]:
    """Files that look like workflows but sit where GitHub doesn't look."""
    root = work_root()
    found, seen = [], 0
    for dirpath, dirnames, filenames in os.walk(root):
        here = Path(dirpath)
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS
                             and not (here == root and d in COURSE_DIRS))
        for name in sorted(filenames):
            seen += 1
            if seen > 20000:
                return found
            p = here / name
            rel = p.relative_to(root).as_posix()
            if rel.startswith(WORKFLOWS + "/") and rel.count("/") == 2:
                continue
            if "yml" not in name.lower() and "yaml" not in name.lower():
                continue
            try:
                if p.stat().st_size > 200_000:
                    continue
                text = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            if "runs-on" in text or ("jobs:" in text and "steps:" in text):
                found.append(rel)
    return found


def wrong_extensions() -> list[str]:
    folder = work_root() / WORKFLOWS
    if not folder.is_dir():
        return []
    return sorted(p.name for p in folder.iterdir()
                  if p.is_file() and not p.name.startswith(".")
                  and p.suffix.lower() not in (".yml", ".yaml"))


def edited_course_workflow() -> str | None:
    """A course workflow the learner wrote their own steps into."""
    for name in COURSE_WORKFLOWS:
        p = work_root() / WORKFLOWS / name
        if p.is_file() and re.search(r"python-packages|reportcard", p.read_text(errors="replace")):
            return name
    return None


def restore_hint(name: str) -> str:
    rel = f"{WORKFLOWS}/{name}"
    committed = show("HEAD", rel)
    if committed is None or not re.search(r"python-packages|reportcard", committed):
        return f"Put it back as it was with: git restore {rel}"
    for sha in (git("log", "--format=%H", "-n", "50", "--", rel) or "").split():
        before = show(sha, rel)
        if before is not None and not re.search(r"python-packages|reportcard", before):
            return f"Put it back as it was with: git restore --source={short(sha)} {rel}"
    return "Put it back with: uv run course upgrade (it replaces the course's own files)."


def no_workflow_message(kind: str) -> str:
    """Why there's no (learner) workflow file to grade, as precisely as possible."""
    edited = edited_course_workflow()
    if edited:
        return (f"You wrote your steps into {WORKFLOWS}/{edited}. That file is the course's own: "
                "`uv run course upgrade` replaces it, and your steps would be gone. Make a file "
                f"of your own instead, {CI_FILE if kind == 'ci' else RELEASE_FILE}, and move "
                f"your steps there. {restore_hint(edited)}")
    wrong = wrong_extensions()
    if wrong:
        return (f"I found {WORKFLOWS}/{wrong[0]}, but GitHub only reads workflow files whose "
                f"names end in .yml or .yaml. Rename it, for example: "
                f"git mv {WORKFLOWS}/{wrong[0]} {CI_FILE if kind == 'ci' else RELEASE_FILE} "
                "(or mv, if you haven't committed it yet).")
    stray = misplaced_workflows()
    if stray:
        name = stray[0].rsplit("/", 1)[-1]
        if not name.endswith((".yml", ".yaml")):
            name = "reportcard-tests.yml" if kind == "ci" else "reportcard-release.yml"
        return (f"I found a workflow at {stray[0]}, but GitHub only looks in one folder: "
                f"{WORKFLOWS}, at the top of the repository (where check.yml is). Move it there:\n"
                f"  mv {stray[0]} {WORKFLOWS}/{name}")
    if kind == "ci":
        return (f"There's no workflow file of yours in {WORKFLOWS} yet. Make {CI_FILE} as in "
                "Task 1 (the folder is at the top of the course, next to check.yml).")
    return (f"There's no release workflow in {WORKFLOWS} yet. Make {RELEASE_FILE} as in Task 4.")


# ---- reading a parsed workflow


def triggers(data: dict) -> dict | None:
    """`on:` as {event: settings}. YAML 1.1 reads the key `on` as True."""
    on = data.get(True, data.get("on"))
    if on is None:
        return None
    if isinstance(on, str):
        return {on: None}
    if isinstance(on, list):
        return {str(x): None for x in on}
    if isinstance(on, dict):
        return {str(k): v for k, v in on.items()}
    return {}


def as_list(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, (str, int, float)):
        return [str(value)]
    if isinstance(value, list):
        return [str(x) for x in value if x is not None]
    return []


def glob_regex(pattern: str) -> re.Pattern | None:
    """GitHub's filter patterns: * stops at /, ** doesn't, ? and + repeat the character before."""
    out, i = [], 0
    while i < len(pattern):
        c = pattern[i]
        if pattern.startswith("**", i):
            out.append(".*")
            i += 2
            continue
        if c == "*":
            out.append("[^/]*")
        elif c in "?+":
            out.append(c)
        elif c == "[" and "]" in pattern[i:]:
            j = pattern.index("]", i)
            out.append(pattern[i:j + 1])
            i = j + 1
            continue
        elif c == "\\" and i + 1 < len(pattern):
            out.append(re.escape(pattern[i + 1]))
            i += 2
            continue
        else:
            out.append(re.escape(c))
        i += 1
    try:
        return re.compile("".join(out))
    except re.error:
        return None


def filter_matches(patterns: list[str], name: str) -> bool:
    """GitHub's rule: patterns in order, the last one that matches decides; ! excludes."""
    matched = False
    for p in patterns:
        negate = p.startswith("!")
        rx = glob_regex(p[1:] if negate else p)
        if rx is not None and rx.fullmatch(name):
            matched = not negate
    return matched


def norm_dir(path: str | None) -> str:
    """A working directory relative to the repository's top folder ("" for the top)."""
    if not path:
        return ""
    p = str(path).strip().strip("'\"")
    for prefix in ("${{ github.workspace }}", "${{github.workspace}}", "$GITHUB_WORKSPACE",
                   "${GITHUB_WORKSPACE}"):
        if p.startswith(prefix):
            p = p[len(prefix):]
    p = p.lstrip("/")
    p = posixpath.normpath(p) if p else ""
    return "" if p == "." else p


def in_package(path: str) -> bool:
    return path == PKG or path.startswith(PKG + "/")


@dataclass
class Step:
    job: str
    index: int
    data: dict
    wd: str = ""   # where a run: step's commands start (job/workflow defaults included)

    @property
    def uses(self) -> str:
        return str(self.data.get("uses") or "")

    @property
    def run(self) -> str:
        return str(self.data.get("run") or "")

    def label(self) -> str:
        name = self.data.get("name")
        if name:
            return f"the step \"{name}\""
        if self.uses:
            return f"the step `uses: {self.uses}`"
        first = self.run.strip().splitlines()[0] if self.run.strip() else ""
        return f"the step `run: {first}`"


STEP_KEYS = {"id", "if", "name", "uses", "run", "shell", "with", "env", "continue-on-error",
             "timeout-minutes", "working-directory"}
JOB_KEYS = {"name", "needs", "runs-on", "permissions", "environment", "concurrency", "outputs",
            "env", "defaults", "steps", "timeout-minutes", "strategy", "continue-on-error",
            "container", "services", "if", "uses", "with", "secrets"}
TOP_KEYS = {"name", "run-name", "on", "permissions", "env", "defaults", "concurrency", "jobs"}
FILTER_KEYS = {"branches", "branches-ignore", "tags", "tags-ignore", "paths", "paths-ignore"}


def default_wd(d: object) -> str | None:
    if isinstance(d, dict) and isinstance(d.get("run"), dict):
        return d["run"].get("working-directory")
    return None


def structure_problem(wf: Workflow) -> str | None:
    """Keys GitHub doesn't know, and jobs or steps in the wrong shape."""
    data, rel = wf.data, wf.rel
    assert data is not None
    for key in data:
        if key is True or key in TOP_KEYS:
            continue
        k = str(key)
        if k in ("push", "pull_request", "workflow_dispatch"):
            return (f"In {rel}, `{k}:` is at the left edge. It's a trigger: it belongs under "
                    "`on:`, indented 2 spaces.")
        if k in ("job", "Jobs"):
            return f"In {rel}, `{k}:` should be `jobs:` (all lowercase, with an s)."
        if k in ("steps", "runs-on", "defaults.run"):
            return (f"In {rel}, `{k}:` is at the left edge, but it belongs inside a job: under "
                    "`jobs:`, then the job's name (like `test:`), indented 4 spaces.")
        return (f"In {rel}, GitHub doesn't know the key `{k}:` at the left edge. A workflow's "
                "top level has only name:, on:, permissions:, env:, defaults:, concurrency: "
                "and jobs:. Check its spelling and its indentation.")
    if triggers(data) is None:
        return (f"{rel} has no `on:`: GitHub doesn't know when to run it. Add `on:` at the left "
                "edge, with `push:` under it.")
    jobs = data.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        return (f"{rel} has no jobs. Add `jobs:` at the left edge, then a job's name (like "
                "`test:`) indented 2 spaces, with `runs-on:` and `steps:` inside it.")
    for name, job in jobs.items():
        if not isinstance(job, dict):
            return (f"In {rel}, the job `{name}:` has nothing inside it. Indent its `runs-on:` "
                    "and `steps:` 2 spaces more than the job's name.")
        for key in job:
            if key in JOB_KEYS:
                continue
            if key in ("step", "Steps"):
                return f"In {rel}, job `{name}`: `{key}:` should be `steps:`."
            if key in ("runs_on", "run-on", "runs-0n", "runson"):
                return f"In {rel}, job `{name}`: `{key}:` should be `runs-on:`."
            if key == "working-directory":
                return (f"In {rel}, job `{name}` has `working-directory:` directly in it. For a "
                        "whole job, it goes under defaults: run: (see the lesson):\n"
                        "    defaults:\n      run:\n        working-directory: work/python-packages")
            if key in ("uses", "run") or str(key).startswith("- "):
                return (f"In {rel}, job `{name}` has `{key}:` directly in it: steps go in the "
                        "list under `steps:`, each starting with \"- \".")
            return (f"In {rel}, job `{name}` has a key GitHub doesn't know: `{key}:`. Check its "
                    "spelling and indentation: a job usually holds runs-on:, defaults: and "
                    "steps:.")
        if "runs-on" not in job:
            return (f"In {rel}, job `{name}` has no `runs-on:`. Add `runs-on: ubuntu-latest` "
                    "inside it, so GitHub knows which machine to use.")
        steps = job.get("steps")
        if steps is None:
            return f"In {rel}, job `{name}` has no `steps:`. Add them, as in the lesson."
        if not isinstance(steps, list):
            return (f"In {rel}, `steps:` in job `{name}` isn't a list. Each step starts with "
                    "\"- \" (a dash and a space), like `- uses: actions/checkout@v7`.")
        for i, step in enumerate(steps, 1):
            where = f"In {rel}, step {i} of job `{name}`"
            if not isinstance(step, dict):
                return (f"{where} is `{step}`: GitHub needs to know what kind of step it is. "
                        f"Write `- uses: {step}` for an action, or `- run: {step}` for a command.")
            unknown = [k for k in step if k not in STEP_KEYS]
            if unknown:
                k = unknown[0]
                if k in ("working_directory", "working-dir", "workdir", "working_dir", "cwd"):
                    return f"{where} has `{k}:`. The key is spelled `working-directory:`."
                return (f"{where} has a key GitHub doesn't know: `{k}:`. Check its spelling and "
                        "its indentation (a step's keys line up under its first key).")
            if "uses" in step and "run" in step:
                return (f"{where} has both `uses:` and `run:`. A step does one or the other: "
                        "start a new step, with its own \"- \", for the second one.")
            if "uses" not in step and "run" not in step:
                return (f"{where} has neither `uses:` nor `run:`, so it does nothing. Did a "
                        "line lose its indentation, or its \"- \"?")
            if "uses" in step:
                uses = str(step["uses"])
                if "@" not in uses and not uses.startswith(("./", "docker://")):
                    return (f"{where} says `uses: {uses}` with no version. GitHub needs one, "
                            f"after an @: `uses: {uses}@v7` for checkout and for setup-uv.")
                if "working-directory" in step:
                    return (f"{where} is a `uses:` step with `working-directory:`. That key is "
                            "only for `run:` steps: an action runs from the top of the "
                            "repository. Remove it from this step.")
    return None


def steps_of(wf: Workflow) -> list[Step]:
    data = wf.data or {}
    top = default_wd(data.get("defaults"))
    found = []
    for name, job in (data.get("jobs") or {}).items():
        if not isinstance(job, dict):
            continue
        job_wd = default_wd(job.get("defaults"))
        for i, step in enumerate(job.get("steps") or []):
            if isinstance(step, dict):
                wd = step.get("working-directory") or job_wd or top
                found.append(Step(str(name), i, step, norm_dir(wd)))
    return found


CD_RE = re.compile(r"^\s*cd\s+(\S+)\s*(?:&&|;|\n)", re.MULTILINE)
DIRECTORY_RE = re.compile(r"uv\s+run\s+(?:[^\n]*?\s)?--directory[ =](\S+)")


def command_dir(step: Step) -> str:
    """Where the step's command really runs: its working directory, then any `cd` first."""
    wd = step.wd
    m = CD_RE.search(step.run)
    if m:
        wd = norm_dir(posixpath.join(wd, m.group(1).strip("'\"")))
    m = DIRECTORY_RE.search(step.run)
    if m:
        wd = norm_dir(posixpath.join(wd, m.group(1).strip("'\"")))
    return wd


def path_args(command: str, after: str) -> list[str]:
    """Arguments after `after` (like pytest or build) that look like paths."""
    try:
        words = shlex.split(command.replace("\n", " ; "))
    except ValueError:
        words = command.split()
    if after not in words:
        return []
    rest = words[words.index(after) + 1:]
    found = []
    for w in rest:
        if w in (";", "&&", "|", "||"):
            break
        if not w.startswith("-"):
            found.append(w)
    return found


def job_steps(steps: list[Step], job: str) -> list[Step]:
    return [s for s in steps if s.job == job]


def first_index(steps: list[Step], prefix: str) -> int | None:
    for s in steps:
        if s.uses.split("@")[0].strip().lower() == prefix:
            return s.index
    return None


def setup_problem(wf: Workflow, steps: list[Step], target: Step, what: str) -> str | None:
    """Checkout and setup-uv must come before `target` in its job."""
    checkout = first_index(steps, "actions/checkout")
    setup = first_index(steps, "astral-sh/setup-uv")
    if checkout is None:
        return (f"In {wf.rel}, job `{target.job}` has no checkout step. Each job starts on an "
                "empty machine: without `- uses: actions/checkout@v7` as its first step, your "
                f"files aren't there, and {what} finds nothing.")
    if setup is None:
        return (f"In {wf.rel}, job `{target.job}` doesn't set up uv. GitHub's machine doesn't "
                "have uv: add `- uses: astral-sh/setup-uv@v7` right after the checkout step.")
    if checkout > target.index or setup > target.index:
        late = "actions/checkout" if checkout > target.index else "astral-sh/setup-uv"
        return (f"In {wf.rel}, job `{target.job}`, steps run from top to bottom, and the "
                f"`{late}` step comes after {target.label()}. Move it above: first checkout, "
                "then setup-uv, then your commands.")
    return None


# ---- the test workflow (Task 1)


SAMPLE_FILES = (f"{PKG}/reportcard/grades.py", f"{PKG}/pyproject.toml",
                f"{PKG}/tests/test_reportcard.py")
OUTSIDE_FILES = ("work/python-text/solution.py", "README.md", "work/git-commits/journal.md")


def push_filters(trig: dict) -> dict:
    push = trig.get("push")
    return push if isinstance(push, dict) else {}


def ci_trigger_problem(wf: Workflow) -> str | None:
    trig = triggers(wf.data) or {}
    rel = wf.rel
    misplaced = [k for k in trig if k in FILTER_KEYS]
    if misplaced:
        k = misplaced[0]
        return (f"In {rel}, `{k}:` is directly under `on:`, where GitHub expects events like "
                f"push. `{k}:` belongs under `push:`, indented 2 more spaces than `push:`.")
    if "push" not in trig:
        near = [k for k in trig if k.lower().strip() in ("pushes", "on_push", "push_request")
                or k == "Push"]
        if near:
            return f"In {rel}, the event `{near[0]}:` should be `push:` (all lowercase)."
        return (f"{rel} doesn't run on push: under `on:` it has "
                f"{', '.join(f'`{k}`' for k in trig) or 'nothing'}. Add `push:` under `on:`.")
    push = trig["push"]
    if push is not None and not isinstance(push, dict):
        return (f"In {rel}, `push:` should be followed by its filters, indented under it "
                "(like `paths:`), not by a value on the same line.")
    push = push or {}
    for k in push:
        if k not in FILTER_KEYS:
            return (f"In {rel}, `push:` has `{k}:`, which GitHub doesn't know. The filters are "
                    "branches:, tags:, paths: (and the same with -ignore). Check the spelling.")
    if "tags" in push and "branches" not in push:
        return (f"In {rel}, `push:` has a `tags:` filter, so the workflow runs only when you "
                "push a tag, not when you push commits. Remove `tags:` from this workflow.")
    branches = as_list(push.get("branches"))
    if "branches" in push and not filter_matches(branches, "main"):
        return (f"In {rel}, `branches:` under push doesn't include main, so pushes to main "
                "don't run the tests. Remove `branches:` (every branch), or list main in it.")
    if filter_matches(as_list(push.get("branches-ignore")), "main"):
        return f"In {rel}, `branches-ignore:` leaves out main. Remove main from it."
    paths = as_list(push.get("paths"))
    if not paths:
        if "paths-ignore" in push:
            return (f"In {rel}, use `paths:` (what should start the tests) rather than "
                    "`paths-ignore:`: list the package's folder, work/python-packages/**.")
        return (f"{rel} runs on every push, whatever it changes. Your repository holds many "
                "projects, so make it run only when the package changes: under `push:`, add\n"
                "    paths:\n      - \"work/python-packages/**\"\n      - "
                f"\"{CI_FILE}\"")
    bad = [p for p in paths if p.startswith(("./", "/"))]
    if bad:
        return (f"In {rel}, the path `{bad[0]}` starts with {'./' if bad[0].startswith('./') else '/'}. "
                "Paths in filters start at the top of the repository with no ./ or / in front: "
                "\"work/python-packages/**\".")
    if not all(filter_matches(paths, f) for f in SAMPLE_FILES):
        if any(filter_matches(paths, f) for f in SAMPLE_FILES):
            return (f"In {rel}, `paths:` matches some of the package's files but not "
                    f"{next(f for f in SAMPLE_FILES if not filter_matches(paths, f))}. One * "
                    "stops at a /, so it never goes into subfolders. Use two: "
                    "\"work/python-packages/**\".")
        return (f"In {rel}, `paths:` doesn't match the package's files, like "
                f"{SAMPLE_FILES[0]}, so changing them doesn't run the tests. A folder's name on "
                "its own matches nothing: add ** for \"everything inside\": "
                "\"work/python-packages/**\".")
    outside = [f for f in OUTSIDE_FILES if filter_matches(paths, f)]
    if outside:
        return (f"In {rel}, `paths:` also matches {outside[0]}, outside the package, so it runs "
                "for other projects' changes too. List only the package's folder (and the "
                "workflow file itself): \"work/python-packages/**\".")
    return None


def ci_job_problem(wf: Workflow) -> str | None:
    steps = steps_of(wf)
    runs = [s for s in steps if re.search(r"\bpytest\b", s.run)]
    if not runs:
        return (f"No step in {wf.rel} runs your tests. Add a step at the end of the job:\n"
                "      - name: Run the tests\n        run: uv run pytest")
    step = runs[0]
    command = step.run
    if not re.search(r"\buv\s+run\b[^\n]*\bpytest\b", command):
        return (f"In {wf.rel}, {step.label()} runs pytest without uv. On GitHub, pytest is "
                "only in your package's environment, and `uv run` is what uses it. Write: "
                "run: uv run pytest")
    where = command_dir(step)
    if in_package(where):
        return setup_problem(wf, job_steps(steps, step.job), step, "pytest")
    targets = [norm_dir(posixpath.join(where, a)) for a in path_args(command, "pytest")]
    if targets and all(in_package(t) for t in targets):
        return setup_problem(wf, job_steps(steps, step.job), step, "pytest")
    shown = where or "the top of the repository"
    return (f"In {wf.rel}, {step.label()} runs in {shown}, but your package is in {PKG}. From "
            "the top, uv uses the course's project, not yours, and pytest runs the course's "
            "tests. Make the command run in the package's folder: add to the job\n"
            "    defaults:\n      run:\n        working-directory: work/python-packages")


# ---- the release workflow (Task 4)


RELEASE_ACTIONS = ("softprops/action-gh-release", "ncipollo/release-action")


def is_release_workflow(wf: Workflow) -> bool:
    if wf.data is None:
        return bool(re.search(r"\btags\s*:|release", wf.text, re.IGNORECASE))
    trig = triggers(wf.data) or {}
    return "tags" in push_filters(trig) or "release" in trig or bool(
        re.search(r"gh\s+release|action-gh-release|release-action|uv\s+build", wf.text))


def release_trigger_problem(wf: Workflow) -> str | None:
    trig = triggers(wf.data) or {}
    rel = wf.rel
    if "tags" in trig:
        return (f"In {rel}, `tags:` is directly under `on:`. It's a filter of push: put it "
                "under `push:`, indented 2 more spaces.")
    push = push_filters(trig)
    if "tags" not in push:
        if "release" in trig:
            return (f"{rel} runs when a release is made, but in this task the workflow makes "
                    "the release, from the tag you push. Use:\n  on:\n    push:\n      tags:\n"
                    "        - \"reportcard-v*\"")
        return (f"{rel} doesn't run when a tag is pushed. Its trigger should be:\n  on:\n    "
                "push:\n      tags:\n        - \"reportcard-v*\"")
    tags = as_list(push.get("tags"))
    if not filter_matches(tags, "reportcard-v0.3.0"):
        return (f"In {rel}, the tag filter {tags} doesn't match your tags, like "
                "reportcard-v0.3.0. Use \"reportcard-v*\".")
    if filter_matches(tags, "v0.3.0") or filter_matches(tags, "python-text-v1.0.0"):
        return (f"In {rel}, the tag filter {tags} also matches tags that aren't reportcard's, "
                "like v0.3.0. In a repository with many projects, each one's release runs only "
                "for its own tags: \"reportcard-v*\".")
    if "branches" in push or "branches-ignore" in push:
        return (f"In {rel}, `push:` has a branches filter too, so it also runs when you push "
                "commits, and tries to make a release from a branch. Keep only `tags:`.")
    for other in ("pull_request", "schedule"):
        if other in trig:
            return (f"{rel} also runs on `{other}`. A release workflow runs only for tags: "
                    f"remove `{other}:`.")
    return None


TOKEN_OK = re.compile(r"^\s*\$\{\{\s*(github\.token|secrets\.GITHUB_TOKEN)\s*\}\}\s*$")
TOKEN_LITERAL = re.compile(r"^\s*(ghp_|github_pat_|gho_|ghu_|ghs_|ghr_)")


def token_value(wf: Workflow, step: Step) -> object:
    """What the step's GH_TOKEN (or GITHUB_TOKEN) is set to: the step's own env first, then
    its job's, then the workflow's. None when it isn't set anywhere."""
    data = wf.data or {}
    job = (data.get("jobs") or {}).get(step.job) or {}
    for env in (step.data.get("env"), job.get("env"), data.get("env")):
        if isinstance(env, dict):
            for key in ("GH_TOKEN", "GITHUB_TOKEN"):
                if key in env:
                    return env[key]
    return None


def token_problem(wf: Workflow, step: Step) -> str | None:
    """Why the step's token is wrong, or None when it is GitHub's own per-run token."""
    value = token_value(wf, step)
    where = f"In {wf.rel}, {step.label()}"
    if value is None:
        return (f"{where} runs gh without a token, so gh can't log in "
                "to GitHub. Give the step:\n        env:\n          GH_TOKEN: ${{ github.token }}")
    text = str(value)
    if TOKEN_LITERAL.match(text):
        return (f"{where} has what looks like a real token written into the file. Never paste "
                "a real token into a file: everyone who can see the repository can read it. If "
                "you did, revoke it now (GitHub, Settings, Developer settings, Personal access "
                "tokens), then use GitHub's own token for the run:\n        env:\n"
                "          GH_TOKEN: ${{ github.token }}")
    if not TOKEN_OK.match(text):
        return (f"{where} sets GH_TOKEN to something GitHub can't fill in. Use exactly, braces "
                "and all:\n        env:\n          GH_TOKEN: ${{ github.token }}\n"
                "(${{ secrets.GITHUB_TOKEN }} works too.)")
    return None


def can_write(wf: Workflow, job: str) -> bool:
    data = wf.data or {}
    for perms in (((data.get("jobs") or {}).get(job) or {}).get("permissions"),
                  data.get("permissions")):
        if perms is None:
            continue
        if perms == "write-all":
            return True
        return isinstance(perms, dict) and perms.get("contents") == "write"
    return False


def dist_ok(base: str, words: list[str]) -> bool:
    return any(in_package(norm_dir(posixpath.join(base, w))) and "dist" in w for w in words)


def release_job_problem(wf: Workflow) -> str | None:
    steps = steps_of(wf)
    builds = [s for s in steps if re.search(r"\buv\s+build\b", s.run)]
    if not builds:
        return (f"No step in {wf.rel} builds the package. Add one before the release step:\n"
                "      - name: Build the package\n        run: uv build")
    build = builds[0]
    where = command_dir(build)
    built_here = in_package(where) or any(
        in_package(norm_dir(posixpath.join(where, a))) for a in path_args(build.run, "build"))
    if not built_here:
        shown = where or "the top of the repository"
        return (f"In {wf.rel}, `uv build` runs in {shown}. There it builds the course's own "
                f"project, not reportcard. Run it in {PKG}: add to the job\n    defaults:\n"
                "      run:\n        working-directory: work/python-packages")
    same_job = job_steps(steps, build.job)
    problem = setup_problem(wf, same_job, build, "uv build")
    if problem:
        return problem
    releases = [s for s in same_job if re.search(r"\bgh\s+release\s+create\b", s.run)
                or s.uses.split("@")[0].lower() in RELEASE_ACTIONS]
    if not releases:
        return (f"In {wf.rel}, job `{build.job}` builds the package but never creates the "
                "release. Add a last step:\n      - name: Create the GitHub release\n"
                "        run: gh release create \"$GITHUB_REF_NAME\" dist/* --title "
                "\"$GITHUB_REF_NAME\" --notes \"See CHANGELOG.md for what changed.\"\n"
                "        env:\n          GH_TOKEN: ${{ github.token }}")
    release = releases[0]
    if release.index < build.index:
        return (f"In {wf.rel}, the release step comes before `uv build`: steps run from top to "
                "bottom, so there are no files to attach yet. Move it to the end.")
    if not can_write(wf, build.job):
        return (f"{wf.rel} doesn't give its token permission to make a release. GitHub's token "
                "can only read your repository unless the workflow asks for more. Add at the "
                "left edge, above jobs:\n  permissions:\n    contents: write")
    if release.uses:
        files = as_list((release.data.get("with") or {}).get("files" if "softprops" in release.uses
                                                             else "artifacts"))
        words = [w for f in files for w in f.replace(",", " ").split()]
        if not dist_ok("", words):
            if any("dist" in w for w in words):
                return (f"In {wf.rel}, {release.label()} attaches {files}, but a `uses:` step "
                        "runs from the top of the repository (working-directory doesn't apply "
                        "to it). Write the whole path: work/python-packages/dist/*")
            return (f"In {wf.rel}, {release.label()} doesn't attach the files uv build made. "
                    "Add under its with: files: work/python-packages/dist/*")
        return None
    problem = token_problem(wf, release)
    if problem:
        return problem
    if not re.search(r"GITHUB_REF_NAME|github\.ref_name|github\.ref\b|GITHUB_REF\b", release.run):
        return (f"In {wf.rel}, {release.label()} doesn't use the tag that started the run. Name "
                "the release after it: gh release create \"$GITHUB_REF_NAME\" ...")
    words = path_args(release.run, "create")
    if not dist_ok(command_dir(release), words):
        if any("dist" in w for w in words):
            return (f"In {wf.rel}, {release.label()} runs in "
                    f"{command_dir(release) or 'the top of the repository'}, where there's no "
                    f"dist folder: uv build put the files in {PKG}/dist. Run the step in the "
                    "package's folder too (defaults: run: working-directory for the whole job).")
        return (f"In {wf.rel}, {release.label()} doesn't attach the files uv build made. Add "
                "dist/* after the tag name: gh release create \"$GITHUB_REF_NAME\" dist/* ...")
    return None


# ---- picking the workflow to grade


@dataclass
class Graded:
    wf: Workflow | None
    problems: dict[str, str | None] = field(default_factory=dict)  # stage -> message or None
    missing: str | None = None    # no candidate at all: why

    def problem(self, stage: str) -> str | None:
        return self.problems.get(stage)


def grade(wf: Workflow, stages: list[tuple[str, object]]) -> Graded:
    g = Graded(wf)
    if wf.error:
        g.problems = {name: wf.error if i == 0 else "first" for i, (name, _) in enumerate(stages)}
        return g
    structure = structure_problem(wf)
    for i, (name, check) in enumerate(stages):
        if i == 0:
            g.problems[name] = structure
        else:
            g.problems[name] = "first" if structure else check(wf)  # type: ignore[operator]
    return g


def best(graded: list[Graded], prefer) -> Graded:
    def score(g: Graded):
        return (sum(1 for v in g.problems.values() if v is None), prefer(g.wf))
    return max(graded, key=score)


@functools.lru_cache(maxsize=None)
def ci_workflow() -> Graded:
    every = learner_workflows()
    found = [wf for wf in every if not is_release_workflow(wf)]
    if not found:  # only a release workflow: if it runs the tests, explain why it isn't enough
        found = [wf for wf in every if "pytest" in wf.text]
    if not found:
        return Graded(None, missing=no_workflow_message("ci"))
    stages = [("file", None), ("trigger", ci_trigger_problem), ("job", ci_job_problem)]
    return best([grade(wf, stages) for wf in found],
                lambda wf: ("pytest" in wf.text, wf.rel == CI_FILE))


def release_stages():
    return [("file", None), ("trigger", release_trigger_problem), ("job", release_job_problem)]


@functools.lru_cache(maxsize=None)
def release_workflow() -> Graded:
    found = [wf for wf in learner_workflows() if is_release_workflow(wf)]
    if not found:
        return Graded(None, missing=no_workflow_message("release"))
    return best([grade(wf, release_stages()) for wf in found],
                lambda wf: (wf.rel == RELEASE_FILE,))


def working_release_at(commit: str) -> bool:
    for wf in workflows_at(commit):
        if is_release_workflow(wf):
            g = grade(wf, release_stages())
            if all(v is None for v in g.problems.values()):
                return True
    return False


def uses_with_pytest() -> bool:
    return any(re.search(r"uv\s+run\s+[^\n]*--with[ =]pytest\b", wf.text) for wf in learner_workflows())


# --------------------------------------------------------------------------- the changelog


ENTRY_TYPES = ("Added", "Changed", "Deprecated", "Removed", "Fixed", "Security")
VERSION_HEADING = re.compile(r"^##\s+\[?v?(?P<ver>[^\]\s]+)\]?\s*(?:[-–—]\s*(?P<date>.*?))?\s*$")


@dataclass
class Section:
    version: str
    date: str | None
    lines: list[str]


def sections(text: str) -> list[Section]:
    found: list[Section] = []
    for line in text.splitlines():
        if line.startswith("## "):
            m = VERSION_HEADING.match(line.rstrip())
            ver = m.group("ver") if m else line[3:].strip()
            date = (m.group("date") or None) if m else None
            found.append(Section(ver, date.strip() if date else None, []))
        elif found:
            found[-1].lines.append(line)
    return found


def changelog_problem(text: str | None, version: str, where: str) -> str | None:
    """What's wrong with the changelog's section for `version` (None: nothing)."""
    where = f" {where}" if where else ""
    example = (f"## [{version}] - {today()}\n\n### Added\n\n"
               "- Tests run on GitHub Actions on every push.")
    if text is None:
        return f"there's no {CHANGELOG}{where}"
    secs = sections(text)
    mine = [s for s in secs if s.version == version]
    if not mine:
        loose = [ln for ln in text.splitlines() if version in ln and not ln.startswith("## ")]
        if loose and loose[0].lstrip().startswith("#"):
            return (f"{CHANGELOG}{where} mentions {version} in `{loose[0].strip()}`, but a "
                    f"version's heading starts with exactly two #, like this:\n{example}")
        listed = [s.version for s in secs if s.version.lower() != "unreleased"]
        got = f" (it has: {', '.join(listed)})" if listed else ""
        return (f"{CHANGELOG}{where} has no section for {version}{got}. Add one, newest "
                f"first, below `## [Unreleased]`:\n{example}")
    sec = mine[0]
    if not sec.date:
        return (f"In {CHANGELOG}{where}, the heading for {version} has no date. Write it after "
                f"a dash, as year-month-day: ## [{version}] - {today()}")
    try:
        datetime.date.fromisoformat(sec.date)
        good_date = re.fullmatch(r"\d{4}-\d{2}-\d{2}", sec.date) is not None
    except ValueError:
        good_date = False
    if not good_date:
        return (f"In {CHANGELOG}{where}, the date for {version} is `{sec.date}`. Write it as "
                f"year-month-day, with dashes, like today: ## [{version}] - {today()}")
    heading = None
    bullets = 0
    for line in sec.lines:
        s = line.strip()
        if s.startswith("### "):
            heading = s[4:].strip()
            if heading not in ENTRY_TYPES:
                return (f"In {CHANGELOG}{where}, the section for {version} has `### {heading}`. "
                        f"A Keep a Changelog file uses only these six: {', '.join(ENTRY_TYPES)}.")
        elif s.startswith(("- ", "* ")) and s[2:].strip():
            if heading is None:
                return (f"In {CHANGELOG}{where}, the lines under {version} need a kind of "
                        f"change above them: ### Added, ### Changed or ### Fixed, for example. "
                        f"Like this:\n{example}")
            bullets += 1
    if not bullets:
        return (f"In {CHANGELOG}{where}, the section for {version} doesn't say what changed. "
                f"Add at least one line starting with \"- \" under a kind of change:\n{example}")
    versions = [semver(s.version) for s in secs if semver(s.version)]
    if versions != sorted(versions, reverse=True):
        return (f"In {CHANGELOG}{where}, the versions aren't newest first. Move "
                f"## [{version}] above the older ones.")
    return None


def changelog_lookalike() -> str | None:
    root = work_root()
    pkg = root / PKG
    for p in sorted(pkg.iterdir()) if pkg.is_dir() else []:
        if p.is_file() and p.name != "CHANGELOG.md" and re.match(r"(?i)change(s|log)", p.name):
            return (f"I found {PKG}/{p.name}. Name it exactly CHANGELOG.md (capital letters, "
                    f"ending .md): git mv {PKG}/{p.name} {CHANGELOG}")
    for rel in (f"{PKG}/reportcard/CHANGELOG.md", f"{PKG}/tests/CHANGELOG.md",
                "work/git-releases/CHANGELOG.md", "work/CHANGELOG.md"):
        if (root / rel).is_file():
            return (f"I found {rel}. The changelog goes in the package's own folder, next to "
                    f"pyproject.toml: git mv {rel} {CHANGELOG}")
    top = root / "CHANGELOG.md"
    if top.is_file() and re.search(r"reportcard", top.read_text(errors="replace")):
        return ("You wrote reportcard's changes into CHANGELOG.md at the top of the course. That "
                "one is the course's own changelog: `uv run course upgrade` replaces it. Put "
                f"yours in the package's folder, {CHANGELOG}, and undo your edit to the "
                "course's: git restore CHANGELOG.md (if you committed it already: "
                "git restore --source=HEAD~1 CHANGELOG.md, then commit).")
    return None


# --------------------------------------------------------------------------- tags


@dataclass(frozen=True)
class Tag:
    name: str
    kind: str        # "tag" (annotated) or "commit" (lightweight)
    obj: str         # what refs/tags/<name> points at
    commit: str      # the commit it names

    @property
    def version(self) -> tuple[int, int, int] | None:
        m = TAG_RE.match(self.name)
        return tuple(int(x) for x in m.groups()) if m else None  # type: ignore[return-value]

    @property
    def vtext(self) -> str:
        return self.name.removeprefix(PREFIX)


@functools.lru_cache(maxsize=None)
def all_tags() -> tuple[Tag, ...]:
    out = git("for-each-ref", "--format=%(refname:strip=2)%00%(objecttype)%00%(objectname)%00"
              "%(*objectname)%00%(*objecttype)", "refs/tags") or ""
    found = []
    for line in out.splitlines():
        parts = line.split("\0")
        if len(parts) < 5:
            continue
        name, kind, obj, peeled, peeled_kind = parts
        if kind == "tag" and peeled_kind != "commit":
            continue  # a tag of a tag, or of a tree: not a release
        if kind not in ("tag", "commit"):
            continue
        found.append(Tag(name, kind, obj, peeled if kind == "tag" else obj))
    return tuple(found)


def release_tags() -> list[Tag]:
    """Well-named reportcard tags, newest version first."""
    return sorted((t for t in all_tags() if t.version), key=lambda t: t.version, reverse=True)


@functools.lru_cache(maxsize=None)
def remote_tags() -> tuple[dict[str, str], frozenset[str]] | None:
    """origin's tags: ({name: object}, {names that are annotated}). None if origin can't answer."""
    r = run(["git", "ls-remote", "--tags", "origin"], timeout=GIT_TIMEOUT)
    if r is None or r.returncode != 0:
        return None
    objs, annotated = {}, set()
    for line in r.stdout.splitlines():
        sha, _, ref = line.partition("\t")
        name = ref.removeprefix("refs/tags/")
        if name.endswith("^{}"):
            annotated.add(name[:-3])
        else:
            objs[name] = sha.strip()
    return objs, frozenset(annotated)


def is_annotated(tag: Tag) -> bool:
    if tag.kind == "tag":
        return True
    # On a run started by pushing this tag, actions/checkout re-fetches it as a plain commit.
    if in_ci() and os.environ.get("GITHUB_REF") == f"refs/tags/{tag.name}":
        remote = remote_tags()
        return remote is None or tag.name in remote[1]
    return False


def tag_pushed(tag: Tag) -> bool | None:
    """True/False, or None when origin can't be asked."""
    if in_ci():
        return True
    remote = remote_tags()
    if remote is None:
        return None
    return tag.name in remote[0]


def remote_differs(tag: Tag) -> bool:
    if in_ci():
        return False
    remote = remote_tags()
    return remote is not None and tag.name in remote[0] and remote[0][tag.name] != tag.obj


def tag_message(version: str) -> str:
    return f"reportcard {version}"


def retag(tag: Tag, commit: str, pushed: bool) -> str:
    """Commands that remake `tag` as an annotated tag on `commit`."""
    lines = [f"  git tag -d {tag.name}",
             f"  git tag -a {tag.name} -m \"{tag_message(tag.vtext)}\" {short(commit)}"]
    if pushed:
        lines.append(f"  git push origin --delete {tag.name}")
    lines.append(f"  git push origin {tag.name}")
    return "\n".join(lines)


def was_pushed(tag: Tag) -> bool:
    return bool(tag_pushed(tag))


def release_commit_for(version: str) -> str | None:
    """The newest commit on main/HEAD whose pyproject.toml has `version` and whose changelog is ready."""
    for ref in ("HEAD", "refs/heads/main", "refs/remotes/origin/main"):
        if not has_ref(ref):
            continue
        out = git("log", "--format=%H", "-n", "200", ref, "--", PYPROJECT, f"{PKG}/CHANGELOG.md") or ""
        for sha in out.split():
            if version_in(show(sha, PYPROJECT)) == version and changelog_problem(
                    show(sha, CHANGELOG), version, "") is None:
                return sha
    return None


def commit_problem(tag: Tag) -> str | None:
    """Is the tag on the release commit (version in pyproject, section in the changelog)?"""
    v = tag.vtext
    at = version_in(show(tag.commit, PYPROJECT))
    where = "in that commit"
    problem = None
    if at != v:
        shown = f"version = \"{at}\"" if at is not None else "no version (or no pyproject.toml)"
        problem = (f"{tag.name} is on commit {short(tag.commit)} (\"{subject(tag.commit)}\"), "
                   f"where {PYPROJECT} has {shown}, not \"{v}\". A release tag goes on the "
                   "commit that set the version: Task 2's commit.")
    else:
        cl = changelog_problem(show(tag.commit, CHANGELOG), v, where)
        if cl:
            problem = (f"{tag.name} is on commit {short(tag.commit)} (\"{subject(tag.commit)}\"), "
                       f"but {cl[0].lower() + cl[1:]}")
    if problem is None:
        return None
    good = release_commit_for(v)
    if good:
        return (problem + f"\nCommit {short(good)} (\"{subject(good)}\") has both. Move the tag "
                "there (a tag is only a label: the commits don't change):\n"
                + retag(tag, good, was_pushed(tag))
                + "\n(On a real project, once people may have downloaded a release, you'd "
                "release a new version instead of moving its tag.)")
    return (problem + f"\nFinish Task 2 first: set version = \"{v}\" in {PYPROJECT}, add its "
            f"section to {CHANGELOG}, commit, and push. Then move the tag to that commit:\n"
            + retag(tag, "HEAD", was_pushed(tag)))


def push_problem(tag: Tag) -> str | None:
    pushed = tag_pushed(tag)
    if pushed is False:
        return (f"{tag.name} is only in your Codespace: `git push` doesn't send tags. Push it by "
                f"name:\n  git push origin {tag.name}\nthen see it on GitHub: "
                "git ls-remote --tags origin")
    if remote_differs(tag):
        return (f"GitHub has an older {tag.name}, from before you remade it. Replace it "
                f"there:\n  git push origin --delete {tag.name}\n  git push origin {tag.name}")
    origin_main = "refs/remotes/origin/main"
    if has_ref(origin_main) and not is_ancestor(tag.commit, origin_main):
        if has_ref("refs/heads/main") and is_ancestor(tag.commit, "refs/heads/main"):
            return (f"{tag.name}'s commit {short(tag.commit)} isn't on GitHub's main yet: you "
                    "pushed the tag, but not main. Push it: git switch main, then git push")
        return (f"{tag.name} is on commit {short(tag.commit)}, which isn't on main. Releases "
                "are tagged on main: commit the release on main, push it, and move the tag "
                "there (see \"Fixing a tag\").")
    return None


def annotated_problem(tag: Tag) -> str | None:
    if is_annotated(tag):
        return None
    return (f"{tag.name} is a lightweight tag: a bare label, with no message, date or "
            "tagger. Releases use annotated tags, made with git tag -a. Replace it (the "
            "commit doesn't change):\n" + retag(tag, tag.commit, was_pushed(tag)))


def tag_problems(tag: Tag) -> dict[str, str | None]:
    return {"annotated": annotated_problem(tag), "commit": commit_problem(tag),
            "pushed": push_problem(tag)}


def good_release_tags() -> list[Tag]:
    return [t for t in release_tags() if not any(tag_problems(t).values())]


def head_version() -> object:
    h = head()
    return version_in(show(h, PYPROJECT)) if h else None


def suggested_version() -> str:
    v = semver(head_version())
    return vstr(v) if v and v > FIRST_VERSION else "0.2.0"


def other_tag_message() -> str | None:
    """No well-named reportcard tag: explain the nearest miss."""
    tags = [t for t in all_tags() if not theirs(t.name)]
    v = suggested_version()
    plain = [t for t in tags if PLAIN_TAG_RE.match(t.name) and show(t.commit, PYPROJECT) is not None]
    if plain:
        t = plain[0]
        ver = ".".join(PLAIN_TAG_RE.match(t.name).groups())
        pushed = was_pushed(t)
        new = f"{PREFIX}{ver}"
        steps = [f"  git tag -a {new} -m \"{tag_message(ver)}\" {short(t.commit)}",
                 f"  git tag -d {t.name}"]
        if pushed:
            steps.append(f"  git push origin --delete {t.name}")
        steps.append(f"  git push origin {new}")
        return (f"You made the tag {t.name}, without the package's name. This repository holds "
                "many projects (and the course's own releases are tagged v0.6.0 and so on, "
                "upstream), so each package's tags start with its name: "
                f"{new}. Make that one on the same commit, and remove {t.name}:\n"
                + "\n".join(steps))
    near = [t for t in tags if re.search(r"(?i)report|card", t.name)
            or re.search(r"\d+\.\d+", t.name) and show(t.commit, PYPROJECT) is not None]
    if near:
        t = near[0]
        steps = [f"  git tag -a {PREFIX}{v} -m \"{tag_message(v)}\" {short(t.commit)}",
                 f"  git tag -d {t.name}"]
        if was_pushed(t):
            steps.append(f"  git push origin --delete {t.name}")
        steps.append(f"  git push origin {PREFIX}{v}")
        return (f"You made the tag {t.name}, but the checks look for exactly "
                f"{PREFIX}<version>: all lowercase, a hyphen, a v, then three numbers with "
                f"dots, like {PREFIX}{v}. Rename it (make the new one, remove the old):\n"
                + "\n".join(steps))
    return None
