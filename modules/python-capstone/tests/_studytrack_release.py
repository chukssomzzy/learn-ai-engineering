"""Helpers for Tasks 7 and 8: CI on every push, then release 1.0.0 (not test files themselves).

Adapted from git-releases' checks, which learners have passed already, for the capstone's own
package. Two packages now live in one repository, so these checks only ever look at what is
studytrack's: workflow files named studytrack-*.yml (or .yaml) and tags named studytrack-v*.
reportcard's files and tags are never graded or blamed here.

- Workflow files can't run here, so they are graded by reading them (YAML parsed, then its
  triggers, jobs and steps compared with what GitHub needs). `*_problem(text)` functions take
  the file's text and give back the first problem, or None, so tests can drive them directly.
- Tags and commits are read from the learner's real repo with plumbing. In CI (fetch-depth 0)
  a tag that exists was pushed. Locally, origin is asked with `git ls-remote`; when it can't
  answer, that isn't held against the learner: CI grades again.
- On a run started by pushing the tag, actions/checkout re-fetches it as a plain commit, so an
  annotated tag looks lightweight: then origin is asked instead.
"""

from __future__ import annotations

import datetime
import functools
import os
import posixpath
import re
import shlex
import subprocess
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from course.testing import fail, work_root

PKG = "work/python-capstone"
PYPROJECT = f"{PKG}/pyproject.toml"
CHANGELOG = f"{PKG}/CHANGELOG.md"
LOCK = f"{PKG}/uv.lock"
NAME = "studytrack"
VERSION = "1.0.0"
PREFIX = "studytrack-v"
TAG = PREFIX + VERSION
WORKFLOWS = ".github/workflows"
COURSE_WORKFLOWS = ("check.yml", "platform.yml", "release-please.yml")
CI_FILE = f"{WORKFLOWS}/studytrack-tests.yml"
RELEASE_FILE = f"{WORKFLOWS}/studytrack-release.yml"
GIT_TIMEOUT = 20

TAG_RE = re.compile(r"^studytrack-v(\d+)\.(\d+)\.(\d+)$")
SEMVER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")

# Lesson anchors
CI = "lesson.md#recap-ci-versions-and-tags"
TESTS_WF = "lesson.md#the-tests-workflow"
RELEASE_WF = "lesson.md#the-release-workflow"
RELEASE_COMMIT = "lesson.md#the-release-commit-and-its-tag"
TWO = "lesson.md#two-packages-in-one-repository"
TASK7 = "lesson.md#task-7-ci-on-every-push"
TASK8 = "lesson.md#task-8-release-100"

PUSH_HINT = "(This check also runs on GitHub, which only has what you pushed. Made it already? Push it.)"


# --------------------------------------------------------------------------- running git


def run(cmd: list[str], timeout: int = GIT_TIMEOUT) -> subprocess.CompletedProcess | None:
    e = dict(os.environ)
    e.update(GIT_TERMINAL_PROMPT="0", GIT_EDITOR="true", GIT_PAGER="cat", LC_ALL="C")
    try:
        return subprocess.run(cmd, cwd=work_root(), env=e, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None


def git(*args: str) -> str | None:
    r = run(["git", *args])
    return r.stdout if r is not None and r.returncode == 0 else None


def git_ok(*args: str) -> bool:
    r = run(["git", *args])
    return r is not None and r.returncode == 0


def in_ci() -> bool:
    return os.environ.get("GITHUB_ACTIONS") == "true"


def show(commit: str, path: str) -> str | None:
    if not git_ok("cat-file", "-e", f"{commit}:{path}"):
        return None
    return git("show", f"{commit}:{path}")


def short(commit: str) -> str:
    return commit[:7]


def subject(commit: str) -> str:
    return (git("log", "-1", "--format=%s", commit) or "").strip()


def has_ref(ref: str) -> bool:
    return git_ok("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")


def head() -> str | None:
    out = git("rev-parse", "--verify", "--quiet", "HEAD^{commit}")
    return out.strip() if out else None


def today() -> str:
    return datetime.date.today().isoformat()


def read_toml(text: str | None) -> dict | None:
    if text is None:
        return None
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        return None


def version_in(text: str | None) -> object:
    return ((read_toml(text) or {}).get("project") or {}).get("version")


# --------------------------------------------------------------------------- pytest for CI


PYTEST_REQ = re.compile(r"^\s*pytest\s*($|[<>=!~;\[ ])")


def pytest_requirement(data: dict) -> str:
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


def pyproject_on_disk() -> dict:
    p = work_root() / PYPROJECT
    data = read_toml(p.read_text(encoding="utf-8")) if p.is_file() else None
    if data is None:
        fail(f"I can't read {PYPROJECT}: finish Task 1 first.", see=TASK7)
    return data


def check_pytest_dependency() -> None:
    data = pyproject_on_disk()
    where = pytest_requirement(data)
    if where == "dev" or uses_with_pytest():
        return
    if where == "dependencies":
        fail("pytest is in [project] dependencies, so everyone who installs studytrack would get "
             "it too. It's only for working on the package: move it to the dev group, from the "
             "course folder:\n  (cd work/python-capstone && uv remove pytest && uv add --dev "
             "pytest)", see=TESTS_WF)
    fail(f"{PYPROJECT} doesn't list pytest. On GitHub, `uv run pytest` runs in the package's own "
         "environment, which only has what pyproject.toml asks for, so it would stop with "
         "\"Failed to spawn: `pytest`\". Add it as a dev dependency, from the course folder:\n"
         "  (cd work/python-capstone && uv add --dev pytest)", see=TESTS_WF)


# --------------------------------------------------------------------------- YAML workflows


@dataclass
class Workflow:
    rel: str
    text: str
    data: dict | None = None
    error: str | None = None


def parse_workflow(rel: str, text: str) -> Workflow:
    wf = Workflow(rel, text)
    lines = text.splitlines()
    for n, line in enumerate(lines, 1):
        if "\t" in line[: len(line) - len(line.lstrip())]:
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
        wf.error = (f"GitHub can't read {rel}: it isn't valid YAML. The YAML reader stopped at line "
                    f"{n}, saying \"{problem}\":\n  {n} | {shown}\nThe mistake is on that line or "
                    "just above it. Usually it's the indentation: lines at the same level start in "
                    "exactly the same column, and a line ending in : opens a block indented 2 more "
                    "spaces.")
        return wf
    except yaml.YAMLError as exc:
        wf.error = f"GitHub can't read {rel}: it isn't valid YAML ({exc})."
        return wf
    if data is None:
        wf.error = f"{rel} is empty. Write the workflow in it and save it."
    elif not isinstance(data, dict):
        wf.error = (f"{rel} doesn't have the shape of a workflow: keys at the left edge, like "
                    "name:, on: and jobs:.")
    else:
        wf.data = data
    return wf


def is_ours(name: str) -> bool:
    """A workflow file of studytrack's: studytrack-<anything>.yml or .yaml."""
    return name.startswith("studytrack-") and name.lower().endswith((".yml", ".yaml"))


def read_workflow(rel: str) -> Workflow | None:
    """The workflow at `rel` (or its .yaml twin), on disk; None if there isn't one."""
    for candidate in (rel, rel.removesuffix(".yml") + ".yaml"):
        p = work_root() / candidate
        if p.is_file():
            return parse_workflow(candidate, p.read_text(encoding="utf-8", errors="replace"))
    return None


def workflow_at(commit: str, rel: str) -> Workflow | None:
    for candidate in (rel, rel.removesuffix(".yml") + ".yaml"):
        text = show(commit, candidate)
        if text is not None:
            return parse_workflow(candidate, text)
    return None


def missing_workflow_message(rel: str, kind: str) -> str:
    """Why there's no `rel`, as precisely as possible."""
    root = work_root()
    folder = root / WORKFLOWS
    want = rel.rsplit("/", 1)[1]
    mentions = []
    if folder.is_dir():
        for p in sorted(folder.iterdir()):
            if not p.is_file() or p.name in COURSE_WORKFLOWS or p.name == want:
                continue
            text = p.read_text(encoding="utf-8", errors="replace")
            if is_ours(p.name) or "python-capstone" in text or "studytrack" in text:
                looks_release = bool(re.search(r"\btags\s*:|gh\s+release|uv\s+build", text))
                if looks_release == (kind == "release"):
                    mentions.append(p.name)
    if mentions:
        return (f"I found {WORKFLOWS}/{mentions[0]}, which is about studytrack, but the checks "
                f"look for {rel}. Your repository has two packages now, so each package's files "
                f"start with its name. Rename it:\n  git mv {WORKFLOWS}/{mentions[0]} {rel}\n"
                "(or mv, if you haven't committed it yet).")
    for stray in (f"{PKG}/{rel}", f"{PKG}/.github/workflow/{want}", f".github/workflow/{want}",
                  f"github/workflows/{want}"):
        if (root / stray).is_file():
            return (f"I found a workflow at {stray}, but GitHub only looks in one folder: "
                    f"{WORKFLOWS}, at the top of the repository (where check.yml is). Move it:\n"
                    f"  mv {stray} {rel}")
    for name in COURSE_WORKFLOWS:
        p = folder / name
        if p.is_file() and re.search(r"python-capstone|studytrack", p.read_text(errors="replace")):
            return (f"You wrote your steps into {WORKFLOWS}/{name}. That file is the course's own: "
                    "`uv run course upgrade` replaces it, and your steps would be gone. Make a file "
                    f"of your own, {rel}, move your steps there, and put {name} back with: "
                    f"git restore {WORKFLOWS}/{name}")
    if kind == "ci":
        return f"There's no {rel} yet. Make it as Task 7 shows."
    return f"There's no {rel} yet. Make it as Task 8 shows."


def triggers(data: dict) -> dict | None:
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
        else:
            out.append(re.escape(c))
        i += 1
    try:
        return re.compile("".join(out))
    except re.error:
        return None


def filter_matches(patterns: list[str], name: str) -> bool:
    matched = False
    for p in patterns:
        negate = p.startswith("!")
        rx = glob_regex(p[1:] if negate else p)
        if rx is not None and rx.fullmatch(name):
            matched = not negate
    return matched


def norm_dir(path: str | None) -> str:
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
    wd: str = ""

    @property
    def uses(self) -> str:
        return str(self.data.get("uses") or "")

    @property
    def run(self) -> str:
        return str(self.data.get("run") or "")

    def label(self) -> str:
        if self.data.get("name"):
            return f"the step \"{self.data['name']}\""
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
    data, rel = wf.data, wf.rel
    for key in data:
        if key is True or key in TOP_KEYS:
            continue
        k = str(key)
        if k in ("push", "pull_request", "workflow_dispatch"):
            return f"In {rel}, `{k}:` is at the left edge. It's a trigger: put it under `on:`, indented 2 spaces."
        if k in ("job", "Jobs"):
            return f"In {rel}, `{k}:` should be `jobs:` (all lowercase, with an s)."
        if k in ("steps", "runs-on"):
            return (f"In {rel}, `{k}:` is at the left edge, but it belongs inside a job: under "
                    "`jobs:`, then the job's name, indented 4 spaces.")
        return (f"In {rel}, GitHub doesn't know the key `{k}:` at the left edge. A workflow's top "
                "level has only name:, on:, permissions:, env:, defaults:, concurrency: and jobs:.")
    if triggers(data) is None:
        return f"{rel} has no `on:`: GitHub doesn't know when to run it."
    jobs = data.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        return f"{rel} has no jobs. Add `jobs:`, then a job with `runs-on:` and `steps:` inside it."
    for name, job in jobs.items():
        if not isinstance(job, dict):
            return f"In {rel}, the job `{name}:` has nothing inside it. Indent its keys 2 more spaces."
        for key in job:
            if key in JOB_KEYS:
                continue
            if key in ("step", "Steps"):
                return f"In {rel}, job `{name}`: `{key}:` should be `steps:`."
            if key == "working-directory":
                return (f"In {rel}, job `{name}` has `working-directory:` directly in it. For a whole "
                        "job, it goes under defaults: run::\n    defaults:\n      run:\n"
                        f"        working-directory: {PKG}")
            return f"In {rel}, job `{name}` has a key GitHub doesn't know: `{key}:`. Check its spelling and indentation."
        if "runs-on" not in job:
            return f"In {rel}, job `{name}` has no `runs-on:`. Add `runs-on: ubuntu-latest`."
        steps = job.get("steps")
        if not isinstance(steps, list):
            return f"In {rel}, job `{name}` has no list of `steps:` (each step starts with \"- \")."
        for i, step in enumerate(steps, 1):
            where = f"In {rel}, step {i} of job `{name}`"
            if not isinstance(step, dict):
                return f"{where} is `{step}`: write `- uses: {step}` for an action, or `- run: {step}` for a command."
            unknown = [k for k in step if k not in STEP_KEYS]
            if unknown:
                return f"{where} has a key GitHub doesn't know: `{unknown[0]}:`. Check its spelling and indentation."
            if "uses" in step and "run" in step:
                return f"{where} has both `uses:` and `run:`. A step does one or the other."
            if "uses" not in step and "run" not in step:
                return f"{where} has neither `uses:` nor `run:`, so it does nothing."
            if "uses" in step:
                uses = str(step["uses"])
                if "@" not in uses and not uses.startswith(("./", "docker://")):
                    return f"{where} says `uses: {uses}` with no version: write `uses: {uses}@v7`."
                if "working-directory" in step:
                    return (f"{where} is a `uses:` step with `working-directory:`. That key is only for "
                            "`run:` steps: remove it from this step.")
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
                found.append(Step(str(name), i, step, norm_dir(step.get("working-directory") or job_wd or top)))
    return found


CD_RE = re.compile(r"^\s*cd\s+(\S+)\s*(?:&&|;|\n)", re.MULTILINE)
DIRECTORY_RE = re.compile(r"uv\s+run\s+(?:[^\n]*?\s)?--directory[ =](\S+)")


def command_dir(step: Step) -> str:
    wd = step.wd
    m = CD_RE.search(step.run)
    if m:
        wd = norm_dir(posixpath.join(wd, m.group(1).strip("'\"")))
    m = DIRECTORY_RE.search(step.run)
    if m:
        wd = norm_dir(posixpath.join(wd, m.group(1).strip("'\"")))
    return wd


def path_args(command: str, after: str) -> list[str]:
    try:
        words = shlex.split(command.replace("\n", " ; "))
    except ValueError:
        words = command.split()
    if after not in words:
        return []
    found = []
    for w in words[words.index(after) + 1:]:
        if w in (";", "&&", "|", "||"):
            break
        if not w.startswith("-"):
            found.append(w)
    return found


def first_index(steps: list[Step], prefix: str) -> int | None:
    for s in steps:
        if s.uses.split("@")[0].strip().lower() == prefix:
            return s.index
    return None


def setup_problem(wf: Workflow, steps: list[Step], target: Step, what: str) -> str | None:
    checkout = first_index(steps, "actions/checkout")
    setup = first_index(steps, "astral-sh/setup-uv")
    if checkout is None:
        return (f"In {wf.rel}, job `{target.job}` has no checkout step. The runner starts empty: "
                f"without `- uses: actions/checkout@v7` first, your files aren't there, and {what} "
                "finds nothing.")
    if setup is None:
        return (f"In {wf.rel}, job `{target.job}` doesn't set up uv. Add "
                "`- uses: astral-sh/setup-uv@v7` right after the checkout step.")
    if checkout > target.index or setup > target.index:
        late = "actions/checkout" if checkout > target.index else "astral-sh/setup-uv"
        return (f"In {wf.rel}, job `{target.job}`, the `{late}` step comes after {target.label()}. "
                "Steps run from top to bottom: checkout, then setup-uv, then your commands.")
    return None


SAMPLE_FILES = (f"{PKG}/studytrack/db.py", f"{PKG}/pyproject.toml", f"{PKG}/tests/test_studytrack.py")
OUTSIDE_FILES = ("work/python-packages/reportcard/grades.py", "README.md", "work/python-text/solution.py")


def tests_trigger_problem(wf: Workflow) -> str | None:
    trig = triggers(wf.data) or {}
    rel = wf.rel
    misplaced = [k for k in trig if k in FILTER_KEYS]
    if misplaced:
        return f"In {rel}, `{misplaced[0]}:` is directly under `on:`. It's a filter: put it under `push:`, indented 2 more spaces."
    if "push" not in trig:
        return f"{rel} doesn't run on push: add `push:` under `on:`."
    push = trig["push"]
    if push is not None and not isinstance(push, dict):
        return f"In {rel}, `push:` should be followed by its filters, indented under it (like `paths:`)."
    push = push or {}
    if "tags" in push and "branches" not in push:
        return (f"In {rel}, `push:` has a `tags:` filter, so the tests only run when you push a tag, "
                "not when you push commits. Remove `tags:` from this workflow.")
    branches = as_list(push.get("branches"))
    if "branches" in push and not filter_matches(branches, "main"):
        return f"In {rel}, `branches:` under push doesn't include main. Remove `branches:`, or list main in it."
    paths = as_list(push.get("paths"))
    if not paths:
        return (f"{rel} runs on every push, whatever it changes. Make it run only when studytrack "
                f"changes: under `push:`, add\n    paths:\n      - \"{PKG}/**\"\n      - \"{CI_FILE}\"")
    bad = [p for p in paths if p.startswith(("./", "/"))]
    if bad:
        return (f"In {rel}, the path `{bad[0]}` starts with {bad[0][:2] if bad[0].startswith('./') else '/'}. "
                f"Paths in filters start at the top of the repository: \"{PKG}/**\".")
    if any(filter_matches(paths, f) for f in ("work/python-packages/pyproject.toml",)) and \
            not any(filter_matches(paths, f) for f in SAMPLE_FILES):
        return (f"In {rel}, `paths:` matches reportcard's folder, work/python-packages, not "
                f"studytrack's. This workflow is studytrack's: \"{PKG}/**\".")
    if not all(filter_matches(paths, f) for f in SAMPLE_FILES):
        if any(filter_matches(paths, f) for f in SAMPLE_FILES):
            return (f"In {rel}, `paths:` matches some of studytrack's files but not "
                    f"{next(f for f in SAMPLE_FILES if not filter_matches(paths, f))}. One * stops "
                    f"at a /: use two, \"{PKG}/**\".")
        return (f"In {rel}, `paths:` doesn't match studytrack's files, like {SAMPLE_FILES[0]}. "
                f"Use \"{PKG}/**\".")
    outside = [f for f in OUTSIDE_FILES if filter_matches(paths, f)]
    if outside:
        return (f"In {rel}, `paths:` also matches {outside[0]}, outside studytrack, so it runs for "
                f"other projects' changes too. List only \"{PKG}/**\" (and the workflow file).")
    return None


SKIP_COMMANDS = {"echo", "printf", "cat", "grep", "which", "type", "pip", "pip3", "apt", "apt-get",
                 "true", "false", ":"}
UV_NOT_RUNNING = {"add", "remove", "pip", "sync", "lock", "build", "tree", "init", "venv"}
ONLY_LISTS = {"--collect-only", "--co"}
ONLY_PRINTS = {"--version", "-V", "--help", "-h", "--fixtures", "--markers"}


def script_commands(run: str) -> list[tuple[list[str], str]]:
    """The commands of a `run:` script: (the command's words, the separator after it: ; && || |
    or ""). Comments are dropped."""
    out = []
    for line in run.replace("\\\n", " ").splitlines():
        try:
            lexer = shlex.shlex(line, posix=True, punctuation_chars=True)
            lexer.whitespace_split = True
            lexer.commenters = "#"
            words = list(lexer)
        except ValueError:
            words = line.split()
        current: list[str] = []
        for word in words:
            if word and set(word) <= set(";&|()"):
                if current:
                    out.append((current, word))
                current = []
            else:
                current.append(word)
        if current:
            out.append((current, ""))
    return out


def runs_pytest(words: list[str]) -> bool:
    """Is this command pytest being run (not echoed, installed or only named)?"""
    words = [w for w in words if not re.fullmatch(r"\w+=\S*", w)]
    if not words or words[0] in SKIP_COMMANDS:
        return False
    if words[0] == "uv" and len(words) > 1 and words[1] in UV_NOT_RUNNING:
        return False
    return any(w == "pytest" or w.endswith("/pytest") for w in words)


def is_flag(value: object, wanted: bool) -> bool:
    """Is a workflow value (`continue-on-error:`, `if:`) plainly true or false? Other
    expressions can't be worked out here, so they are left alone."""
    if isinstance(value, bool):
        return value is wanted
    return isinstance(value, str) and re.fullmatch(
        r"\s*(\$\{\{\s*)?" + str(wanted).lower() + r"(\s*\}\})?\s*", value, re.IGNORECASE) is not None


def failure_hidden_by_job(wf: Workflow, step: Step) -> str | None:
    job = ((wf.data or {}).get("jobs") or {}).get(step.job) or {}
    if "continue-on-error" in job and is_flag(job["continue-on-error"], True):
        return (f"In {wf.rel}, job `{step.job}` has `continue-on-error: true`. GitHub then counts the "
                "whole job as passed even when a step in it fails, so a failing test would never turn "
                "the run red. Remove that line.")
    if "if" in job and is_flag(job["if"], False):
        return (f"In {wf.rel}, job `{step.job}` has `if: false`, so GitHub never runs it, and the tests "
                "never run. Remove that line.")
    return None


def failure_hidden_by_step(wf: Workflow, step: Step, commands: list[tuple[list[str], str]]) -> str | None:
    rel, label = wf.rel, step.label()
    if "continue-on-error" in step.data and is_flag(step.data["continue-on-error"], True):
        return (f"In {rel}, {label} has `continue-on-error: true`. GitHub then counts the step as passed "
                "even when it fails, so a failing test would never turn the run red. Remove that line.")
    if "if" in step.data and is_flag(step.data["if"], False):
        return (f"In {rel}, {label} has `if: false`, so GitHub never runs it, and the tests never "
                "run. Remove that line.")
    for i, (words, after) in enumerate(commands):
        if not runs_pytest(words):
            continue
        if after == "||":
            then = commands[i + 1][0] if i + 1 < len(commands) else []
            if then[:1] == ["false"] or (then[:1] == ["exit"] and then[1:2] != ["0"]):
                continue  # `|| exit 1` still fails the step
            shown = " ".join([*words, "||", *then])
            return (f"In {rel}, {label} runs `{shown}`. `||` means \"if that fails, run this "
                    "instead\", so GitHub counts the step as passed even when a test fails. Remove "
                    "the `||` and everything after it: run: uv run pytest")
        if after == "|" and not str(step.data.get("shell", "")).startswith("bash"):
            return (f"In {rel}, {label} sends the output of pytest into another command with `|`. "
                    "Without `shell: bash`, the step only fails if that last command fails, so a "
                    "failing test is hidden. Run pytest by itself: run: uv run pytest")
        if ONLY_LISTS & set(words):
            return (f"In {rel}, {label} runs `{' '.join(words)}`, which only lists the tests and stops. "
                    "It never runs one, so it can't fail on a broken test. Remove the "
                    "`--collect-only`: run: uv run pytest")
        if ONLY_PRINTS & set(words):
            return (f"In {rel}, {label} runs `{' '.join(words)}`, which only prints information and "
                    "stops. It never runs a test, so it can't fail on a broken one: run: uv run pytest")
    return None


def tests_job_problem(wf: Workflow) -> str | None:
    steps = steps_of(wf)
    mentions = [s for s in steps if re.search(r"\bpytest\b", s.run)]
    if not mentions:
        return (f"No step in {wf.rel} runs the tests. Add a step at the end of the job:\n"
                "      - name: Run the tests\n        run: uv run pytest")
    running = [(s, script_commands(s.run)) for s in mentions]
    running = [(s, c) for s, c in running if any(runs_pytest(words) for words, _ in c)]
    if not running:
        first = mentions[0].run.strip().splitlines()[0]
        return (f"In {wf.rel}, {mentions[0].label()} only mentions pytest (`{first}`): it never runs "
                "it. A step that runs the tests is:\n      - name: Run the tests\n        run: uv run pytest")
    problems = [failure_hidden_by_job(wf, s) or failure_hidden_by_step(wf, s, c) for s, c in running]
    if all(problems):
        return problems[0]
    step = next(s for (s, _), problem in zip(running, problems) if not problem)
    if not re.search(r"\buv\s+run\b[^\n]*\bpytest\b", step.run):
        return (f"In {wf.rel}, {step.label()} runs pytest without uv. On GitHub, pytest is only in "
                "the package's environment, and `uv run` is what uses it: run: uv run pytest")
    where = command_dir(step)
    job = [s for s in steps if s.job == step.job]
    if in_package(where):
        return setup_problem(wf, job, step, "pytest")
    targets = [norm_dir(posixpath.join(where, a)) for a in path_args(step.run, "pytest")]
    if targets and all(in_package(t) for t in targets):
        return setup_problem(wf, job, step, "pytest")
    if where == "work/python-packages":
        return (f"In {wf.rel}, {step.label()} runs in work/python-packages: that's reportcard's "
                f"folder. This workflow tests studytrack, in {PKG}.")
    return (f"In {wf.rel}, {step.label()} runs in {where or 'the top of the repository'}, but "
            f"studytrack is in {PKG}. Make the job's commands run there:\n    defaults:\n      run:\n"
            f"        working-directory: {PKG}")


def release_trigger_problem(wf: Workflow) -> str | None:
    trig = triggers(wf.data) or {}
    rel = wf.rel
    if "tags" in trig:
        return f"In {rel}, `tags:` is directly under `on:`. It's a filter of push: put it under `push:`."
    push = trig.get("push") if isinstance(trig.get("push"), dict) else {}
    if "tags" not in push:
        return (f"{rel} doesn't run when a tag is pushed. Its trigger should be:\n  on:\n    push:\n"
                "      tags:\n        - \"studytrack-v*\"")
    tags = as_list(push.get("tags"))
    if filter_matches(tags, "reportcard-v0.3.0") and not filter_matches(tags, TAG):
        return (f"In {rel}, the tag filter {tags} is reportcard's. This workflow releases studytrack: "
                "\"studytrack-v*\".")
    if not filter_matches(tags, TAG):
        return f"In {rel}, the tag filter {tags} doesn't match {TAG}. Use \"studytrack-v*\"."
    if filter_matches(tags, "reportcard-v0.3.0") or filter_matches(tags, "v0.6.0"):
        return (f"In {rel}, the tag filter {tags} also matches other projects' tags, like "
                "reportcard-v0.3.0, so pushing one of those would release studytrack too. Use "
                "\"studytrack-v*\".")
    if "branches" in push or "branches-ignore" in push:
        return f"In {rel}, `push:` has a branches filter too, so it also runs for commits. Keep only `tags:`."
    for other in ("pull_request", "schedule"):
        if other in trig:
            return f"{rel} also runs on `{other}`. A release workflow runs only for tags: remove `{other}:`."
    return None


TOKEN_OK = re.compile(r"^\s*\$\{\{\s*(github\.token|secrets\.GITHUB_TOKEN)\s*\}\}\s*$")
TOKEN_LITERAL = re.compile(r"^\s*(ghp_|github_pat_|gho_|ghu_|ghs_|ghr_)")
RELEASE_ACTIONS = ("softprops/action-gh-release", "ncipollo/release-action")


def token_value(wf: Workflow, step: Step) -> object:
    data = wf.data or {}
    job = (data.get("jobs") or {}).get(step.job) or {}
    for env in (step.data.get("env"), job.get("env"), data.get("env")):
        if isinstance(env, dict):
            for key in ("GH_TOKEN", "GITHUB_TOKEN"):
                if key in env:
                    return env[key]
    return None


def can_write(wf: Workflow, job: str) -> bool:
    data = wf.data or {}
    for perms in (((data.get("jobs") or {}).get(job) or {}).get("permissions"), data.get("permissions")):
        if perms is None:
            continue
        if perms == "write-all":
            return True
        return isinstance(perms, dict) and perms.get("contents") == "write"
    return False


def dist_ok(base: str, words: list[str]) -> bool:
    """Does one of `words`, read from the folder `base`, name studytrack's dist folder? (Not
    work/python-capstone/dist/* again inside work/python-capstone: that's a folder inside it.)"""
    return any(norm_dir(posixpath.join(base, w)).startswith(f"{PKG}/dist") for w in words)


def release_job_problem(wf: Workflow) -> str | None:
    steps = steps_of(wf)
    builds = [s for s in steps if re.search(r"\buv\s+build\b", s.run)]
    if not builds:
        return (f"No step in {wf.rel} builds the package. Add one before the release step:\n"
                "      - name: Build the package\n        run: uv build")
    build = builds[0]
    where = command_dir(build)
    if not (in_package(where) or any(in_package(norm_dir(posixpath.join(where, a)))
                                     for a in path_args(build.run, "build"))):
        return (f"In {wf.rel}, `uv build` runs in {where or 'the top of the repository'}, which "
                f"builds {'reportcard' if 'python-packages' in where else 'the course itself'}, "
                f"not studytrack. Run it in {PKG}: add to the job\n    defaults:\n      run:\n"
                f"        working-directory: {PKG}")
    job = [s for s in steps if s.job == build.job]
    problem = setup_problem(wf, job, build, "uv build")
    if problem:
        return problem
    releases = [s for s in job if re.search(r"\bgh\s+release\s+create\b", s.run)
                or s.uses.split("@")[0].lower() in RELEASE_ACTIONS]
    if not releases:
        return (f"In {wf.rel}, job `{build.job}` builds the package but never makes the release. "
                "Add a last step that runs gh release create, as in Task 8.")
    release = releases[0]
    if release.index < build.index:
        return f"In {wf.rel}, the release step comes before `uv build`: move it to the end."
    if not can_write(wf, build.job):
        return (f"{wf.rel} doesn't give its token permission to make a release. Add at the left "
                "edge, above jobs:\n  permissions:\n    contents: write")
    if release.uses:
        files = as_list((release.data.get("with") or {}).get(
            "files" if "softprops" in release.uses else "artifacts"))
        words = [w for f in files for w in f.replace(",", " ").split()]
        if not dist_ok("", words):
            return (f"In {wf.rel}, {release.label()} doesn't attach studytrack's built files. A "
                    f"`uses:` step runs from the top of the repository: files: {PKG}/dist/*")
        return None
    value = token_value(wf, release)
    where_s = f"In {wf.rel}, {release.label()}"
    if value is None:
        return (f"{where_s} runs gh without a token, so gh can't log in to GitHub. Give the step:\n"
                "        env:\n          GH_TOKEN: ${{ github.token }}")
    if TOKEN_LITERAL.match(str(value)):
        return (f"{where_s} has what looks like a real token written into the file. Never paste a "
                "real token into a file: everyone who can see the repository can read it. If you "
                "did, revoke it now (GitHub, Settings, Developer settings), then use GitHub's own:\n"
                "        env:\n          GH_TOKEN: ${{ github.token }}")
    if not TOKEN_OK.match(str(value)):
        return (f"{where_s} sets GH_TOKEN to something GitHub can't fill in. Use exactly: "
                "GH_TOKEN: ${{ github.token }}")
    if not re.search(r"GITHUB_REF_NAME|github\.ref_name|github\.ref\b|GITHUB_REF\b", release.run):
        return (f"{where_s} doesn't use the tag that started the run. Name the release after it: "
                "gh release create \"$GITHUB_REF_NAME\" ...")
    if not dist_ok(command_dir(release), path_args(release.run, "create")):
        return (f"{where_s} doesn't attach the files uv build made, in {PKG}/dist. Add dist/* after "
                "the tag name, with the step running in the package's folder.")
    return None


@dataclass
class Graded:
    wf: Workflow | None
    problems: dict[str, str | None] = field(default_factory=dict)
    missing: str | None = None

    def problem(self, stage: str) -> str | None:
        return self.problems.get(stage)


def grade(wf: Workflow, stages) -> Graded:
    g = Graded(wf)
    if wf.error:
        g.problems = {name: wf.error if i == 0 else "first" for i, (name, _) in enumerate(stages)}
        return g
    structure = structure_problem(wf)
    for i, (name, check) in enumerate(stages):
        g.problems[name] = structure if i == 0 else ("first" if structure else check(wf))
    return g


TESTS_STAGES = [("file", None), ("trigger", tests_trigger_problem), ("job", tests_job_problem)]
RELEASE_STAGES = [("file", None), ("trigger", release_trigger_problem), ("job", release_job_problem)]


def tests_problem(text: str, rel: str = CI_FILE) -> str | None:
    """The first problem of a tests workflow's text (for authors' tests), or None."""
    g = grade(parse_workflow(rel, text), TESTS_STAGES)
    return next((v for v in g.problems.values() if v and v != "first"), None)


def release_problem(text: str, rel: str = RELEASE_FILE) -> str | None:
    g = grade(parse_workflow(rel, text), RELEASE_STAGES)
    return next((v for v in g.problems.values() if v and v != "first"), None)


@functools.lru_cache(maxsize=None)
def ci_workflow() -> Graded:
    wf = read_workflow(CI_FILE)
    if wf is None:
        return Graded(None, missing=missing_workflow_message(CI_FILE, "ci"))
    return grade(wf, TESTS_STAGES)


@functools.lru_cache(maxsize=None)
def release_workflow() -> Graded:
    wf = read_workflow(RELEASE_FILE)
    if wf is None:
        return Graded(None, missing=missing_workflow_message(RELEASE_FILE, "release"))
    return grade(wf, RELEASE_STAGES)


FIRST = "Fix the check above first: there's no workflow file I can read yet."


def graded(g: Graded, stage: str, see: str) -> None:
    """Fail with the problem the graded workflow has at this stage (file, trigger or job)."""
    if g.wf is None:
        fail(g.missing, see=see)
    problem = g.problem(stage)
    if problem == "first":
        fail(FIRST, see=see)
    if problem:
        fail(problem, see=see)


def uses_with_pytest() -> bool:
    wf = read_workflow(CI_FILE)
    return wf is not None and re.search(r"uv\s+run\s+[^\n]*--with[ =]pytest\b", wf.text) is not None


def working_workflows_at(commit: str) -> list[str]:
    """Which of the two workflows are missing or broken in `commit` (empty: both work)."""
    bad = []
    for rel, stages in ((CI_FILE, TESTS_STAGES), (RELEASE_FILE, RELEASE_STAGES)):
        wf = workflow_at(commit, rel)
        if wf is None or any(v for v in grade(wf, stages).problems.values()):
            bad.append(rel)
    return bad


# --------------------------------------------------------------------------- changelog


ENTRY_TYPES = ("Added", "Changed", "Deprecated", "Removed", "Fixed", "Security")
VERSION_HEADING = re.compile(r"^##\s+\[?v?(?P<ver>[^\]\s]+)\]?\s*(?:[-–—]\s*(?P<date>.*?))?\s*$")


def changelog_problem(text: str | None, version: str = VERSION, where: str = "") -> str | None:
    where = f" {where}" if where else ""
    example = (f"## [{version}] - {today()}\n\n### Added\n\n"
               "- `study log` saves a study session to SQLite.")
    if text is None:
        return f"there's no {CHANGELOG}{where}"
    secs = []
    for line in text.splitlines():
        if line.startswith("## "):
            m = VERSION_HEADING.match(line.rstrip())
            secs.append([m.group("ver") if m else line[3:].strip(),
                         (m.group("date") or "").strip() if m else "", []])
        elif secs:
            secs[-1][2].append(line)
    mine = [s for s in secs if s[0] == version]
    if not mine:
        loose = [ln for ln in text.splitlines() if version in ln and not ln.startswith("## ")]
        if loose and loose[0].lstrip().startswith("#"):
            return (f"{CHANGELOG}{where} mentions {version} in `{loose[0].strip()}`, but a version's "
                    f"heading starts with exactly two #, like this:\n{example}")
        return f"{CHANGELOG}{where} has no section for {version}. Add one, below `## [Unreleased]`:\n{example}"
    ver, date, lines = mine[0]
    if not date:
        return f"In {CHANGELOG}{where}, the heading for {version} has no date: ## [{version}] - {today()}"
    try:
        datetime.date.fromisoformat(date)
        good = re.fullmatch(r"\d{4}-\d{2}-\d{2}", date) is not None
    except ValueError:
        good = False
    if not good:
        return f"In {CHANGELOG}{where}, the date for {version} is `{date}`. Write it as year-month-day: {today()}"
    heading, bullets = None, 0
    for line in lines:
        s = line.strip()
        if s.startswith("### "):
            heading = s[4:].strip()
            if heading not in ENTRY_TYPES:
                return (f"In {CHANGELOG}{where}, the section for {version} has `### {heading}`. Keep a "
                        f"Changelog uses only: {', '.join(ENTRY_TYPES)}.")
        elif s.startswith(("- ", "* ")) and s[2:].strip():
            if heading is None:
                return (f"In {CHANGELOG}{where}, the lines under {version} need a kind of change above "
                        f"them, like ### Added:\n{example}")
            bullets += 1
    if not bullets:
        return f"In {CHANGELOG}{where}, the section for {version} doesn't say what changed:\n{example}"
    return None


# --------------------------------------------------------------------------- uv.lock


def lock_problem(lock_text: str | None, pyproject_text: str | None, where: str = "") -> str | None:
    """Is uv.lock up to date with pyproject.toml? (Its studytrack entry: version and dependencies.)"""
    where = f" {where}" if where else ""
    fix = ("Bring it up to date, from the course folder:\n  (cd work/python-capstone && uv lock)\n"
           "then commit it with the release.")
    if lock_text is None:
        return f"There's no {LOCK}{where}. {fix}"
    lock = read_toml(lock_text)
    if lock is None:
        return f"{LOCK}{where} isn't a lock file uv can read. Delete it and make it again. {fix}"
    project = (read_toml(pyproject_text) or {}).get("project") or {}
    entry = next((p for p in lock.get("package") or [] if p.get("name") == NAME), None)
    if entry is None:
        return f"{LOCK}{where} has no entry for studytrack: it was made for another project. {fix}"
    if entry.get("version") != project.get("version"):
        return (f"{LOCK}{where} records studytrack {entry.get('version')}, but pyproject.toml says "
                f"{project.get('version')}: uv.lock records your package's own version too, so it's "
                f"out of date. {fix}")

    def names(reqs) -> set[str]:
        out = set()
        for r in reqs or []:
            name = r.get("name") if isinstance(r, dict) else re.split(r"[<>=!~;\[ ]", str(r), 1)[0]
            if name:
                out.add(name.lower().replace("_", "-"))
        return out

    meta = entry.get("metadata") or {}
    if names(meta.get("requires-dist")) != names(project.get("dependencies")):
        return (f"{LOCK}{where} lists other dependencies than pyproject.toml "
                f"({', '.join(sorted(names(meta.get('requires-dist')))) or 'none'} instead of "
                f"{', '.join(sorted(names(project.get('dependencies')))) or 'none'}). {fix}")
    groups = (read_toml(pyproject_text) or {}).get("dependency-groups") or {}
    want_dev = names(groups.get("dev")) if isinstance(groups, dict) else set()
    got_dev = names((meta.get("requires-dev") or {}).get("dev"))
    if want_dev != got_dev:
        return (f"{LOCK}{where} doesn't match pyproject.toml's dev group (it has "
                f"{', '.join(sorted(got_dev)) or 'none'}, pyproject.toml has "
                f"{', '.join(sorted(want_dev)) or 'none'}). {fix}")
    return None


# --------------------------------------------------------------------------- tags


@dataclass(frozen=True)
class Tag:
    name: str
    kind: str
    obj: str
    commit: str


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
            continue
        if kind not in ("tag", "commit"):
            continue
        found.append(Tag(name, kind, obj, peeled if kind == "tag" else obj))
    return tuple(found)


@functools.lru_cache(maxsize=None)
def remote_tags() -> tuple[dict[str, str], frozenset[str]] | None:
    r = run(["git", "ls-remote", "--tags", "origin"])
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
    if in_ci() and os.environ.get("GITHUB_REF") == f"refs/tags/{tag.name}":
        remote = remote_tags()
        return remote is None or tag.name in remote[1]
    return False


def tag_pushed(tag: Tag) -> bool | None:
    if in_ci():
        return True
    remote = remote_tags()
    return None if remote is None else tag.name in remote[0]


def remote_differs(tag: Tag) -> bool:
    if in_ci():
        return False
    remote = remote_tags()
    return remote is not None and tag.name in remote[0] and remote[0][tag.name] != tag.obj


def retag(tag: Tag, commit: str, pushed: bool) -> str:
    lines = [f"  git tag -d {tag.name}",
             f"  git tag -a {tag.name} -m \"studytrack {VERSION}\" {short(commit)}"]
    if pushed:
        lines.append(f"  git push origin --delete {tag.name}")
    lines.append(f"  git push origin {tag.name}")
    return "\n".join(lines)


def the_tag() -> Tag | None:
    return next((t for t in all_tags() if t.name == TAG), None)


def other_tag_message() -> str:
    """There's no studytrack-v1.0.0: explain the nearest miss (never another project's tags)."""
    tags = all_tags()
    near = [t for t in tags if re.search(r"(?i)study|track", t.name)]
    if near:
        t = near[0]
        steps = [f"  git tag -a {TAG} -m \"studytrack {VERSION}\" {short(t.commit)}",
                 f"  git tag -d {t.name}"]
        if tag_pushed(t):
            steps.append(f"  git push origin --delete {t.name}")
        steps.append(f"  git push origin {TAG}")
        return (f"You made the tag {t.name}, but the checks look for exactly {TAG}: all lowercase, "
                "studytrack, a hyphen, a v, then the version. Make that one on the same commit, and "
                "remove yours:\n" + "\n".join(steps))
    plain = [t for t in tags if re.fullmatch(r"v?1\.0\.0", t.name)]
    if plain:
        t = plain[0]
        return (f"You made the tag {t.name}, without the package's name. Your repository holds "
                f"several packages (and reportcard's tags start reportcard-v), so studytrack's "
                f"start with its name: {TAG}. Make that one on the same commit:\n"
                f"  git tag -a {TAG} -m \"studytrack {VERSION}\" {short(t.commit)}\n"
                f"  git push origin {TAG}\nthen remove {t.name}: git tag -d {t.name}"
                + (f" and git push origin --delete {t.name}" if tag_pushed(t) else ""))
    return (f"There's no {TAG} tag yet. On main, once the release commit is pushed:\n"
            f"  git tag -a {TAG} -m \"studytrack {VERSION}\"\n  git push origin {TAG}\n" + PUSH_HINT)


def release_commit() -> str | None:
    """The newest commit on main/HEAD that is a finished 1.0.0 release (for "move the tag there")."""
    for ref in ("HEAD", "refs/heads/main", "refs/remotes/origin/main"):
        if not has_ref(ref):
            continue
        out = git("log", "--format=%H", "-n", "200", ref, "--", PKG, WORKFLOWS) or ""
        for sha in out.split():
            if commit_problem_at(sha) is None:
                return sha
    return None


def commit_problem_at(commit: str) -> str | None:
    """What the commit lacks to be studytrack's 1.0.0 release, or None."""
    pyproject = show(commit, PYPROJECT)
    at = version_in(pyproject)
    if at != VERSION:
        shown = f"version = \"{at}\"" if at is not None else "no version (or no pyproject.toml)"
        return f"{PYPROJECT} has {shown}, not \"{VERSION}\""
    cl = changelog_problem(show(commit, CHANGELOG), VERSION, "in that commit")
    if cl:
        return cl[0].lower() + cl[1:]
    lk = lock_problem(show(commit, LOCK), pyproject, "in that commit")
    if lk:
        return lk.split(" Bring it up to date")[0].rstrip(".")
    bad = working_workflows_at(commit)
    if bad:
        return (f"{' and '.join(bad)} {'is' if len(bad) == 1 else 'are'} missing or not working "
                "in that commit, and GitHub runs the workflows as they are in the tagged commit")
    return None


def tag_commit_problem(tag: Tag) -> str | None:
    problem = commit_problem_at(tag.commit)
    if problem is None:
        return None
    msg = f"{tag.name} is on commit {short(tag.commit)} (\"{subject(tag.commit)}\"), but {problem}."
    good = release_commit()
    if good and good != tag.commit:
        return (msg + f"\nCommit {short(good)} (\"{subject(good)}\") has everything. Move the tag "
                "there (a tag is only a label: the commits don't change):\n"
                + retag(tag, good, bool(tag_pushed(tag))))
    return (msg + f"\nFinish the release commit first (see The release commit and its tag, in Task 8): commit it and push. "
            "Then move the tag to it:\n" + retag(tag, "HEAD", bool(tag_pushed(tag))))


def tag_push_problem(tag: Tag) -> str | None:
    pushed = tag_pushed(tag)
    if pushed is False:
        return (f"{tag.name} is only on your computer: `git push` doesn't send tags. Push it by "
                f"name:\n  git push origin {tag.name}")
    if remote_differs(tag):
        return (f"GitHub has an older {tag.name}, from before you remade it. Replace it there:\n"
                f"  git push origin --delete {tag.name}\n  git push origin {tag.name}")
    origin_main = "refs/remotes/origin/main"
    if has_ref(origin_main) and not git_ok("merge-base", "--is-ancestor", tag.commit, origin_main):
        if has_ref("refs/heads/main") and git_ok("merge-base", "--is-ancestor", tag.commit, "refs/heads/main"):
            return (f"{tag.name}'s commit {short(tag.commit)} isn't on GitHub's main yet: you pushed "
                    "the tag, but not main. Push it: git switch main, then git push")
        return (f"{tag.name} is on commit {short(tag.commit)}, which isn't on main. Releases are "
                "tagged on main: commit the release on main, push it, and move the tag there.")
    return None


def annotated_problem(tag: Tag) -> str | None:
    if is_annotated(tag):
        return None
    return (f"{tag.name} is a lightweight tag: a bare label, with no message, date or tagger. "
            "Releases use annotated tags, made with git tag -a. Replace it (the commit doesn't "
            "change):\n" + retag(tag, tag.commit, bool(tag_pushed(tag))))


def need_tag() -> Tag:
    tag = the_tag()
    if tag is None:
        fail(other_tag_message(), see=RELEASE_COMMIT)
    return tag


# --------------------------------------------------------------------------- the release commit (HEAD)


def committed(path: str) -> str | None:
    h = head()
    return show(h, path) if h else None


def check_version() -> None:
    text = committed(PYPROJECT)
    if text is None:
        fail(f"{PYPROJECT} isn't committed yet. Commit your studytrack work:\n  git add "
             "work/python-capstone\n  git commit -m \"studytrack: the package\"\n  git push",
             see=TASK8)
    raw = version_in(text)
    disk = work_root() / PYPROJECT
    on_disk = version_in(disk.read_text(encoding="utf-8")) if disk.is_file() else None
    if isinstance(raw, str) and raw.strip().lower().startswith("v"):
        fail(f"In {PYPROJECT}, version = \"{raw}\": no v there. The version is just the numbers, "
             f"\"{VERSION}\". The v belongs only in the tag's name.", see=RELEASE_COMMIT)
    m = SEMVER_RE.match(raw) if isinstance(raw, str) else None
    if m and tuple(map(int, m.groups())) >= (1, 0, 0):
        return  # 1.0.0, or a later release made after this capstone
    if raw != VERSION:
        if on_disk == VERSION:
            fail(f"You changed the version to {VERSION} in {PYPROJECT}, but haven't committed it yet. "
                 "A release is a commit: commit pyproject.toml, CHANGELOG.md and uv.lock together.",
                 see=RELEASE_COMMIT)
        fail(f"{PYPROJECT} says version = \"{raw}\". studytrack's first real release is "
             f"{VERSION}: its commands work and are tested, so its interface is stable from now on. "
             f"Write version = \"{VERSION}\", and commit it.", see=RELEASE_COMMIT)


def check_changelog() -> None:
    check_version()
    text = committed(CHANGELOG)
    disk = work_root() / CHANGELOG
    on_disk = disk.read_text(encoding="utf-8") if disk.is_file() else None
    if text is None:
        if on_disk is not None:
            problem = changelog_problem(on_disk)
            fail((problem + "\n(It isn't committed yet either.)") if problem else
                 f"{CHANGELOG} is saved, but not committed yet.", see=RELEASE_COMMIT)
        for wrong in ("work/python-packages/CHANGELOG.md", "CHANGELOG.md"):
            p = work_root() / wrong
            if p.is_file() and "studytrack" in p.read_text(errors="replace"):
                fail(f"You wrote studytrack's changes into {wrong}. Each package has its own "
                     f"changelog, next to its pyproject.toml: {CHANGELOG}. Undo your edit to {wrong} "
                     f"(git restore {wrong}) and make {CHANGELOG}.", see=TWO)
        fail(f"There's no {CHANGELOG} yet. Make it next to pyproject.toml, as in Task 8:\n"
             f"# Changelog\n\n## [Unreleased]\n\n## [{VERSION}] - {today()}\n\n### Added\n\n"
             "- `study log` saves a study session to SQLite.", see=RELEASE_COMMIT)
    problem = changelog_problem(text, VERSION, "(as committed)")
    if problem:
        if on_disk and on_disk != text and changelog_problem(on_disk) is None:
            fail(f"Your saved {CHANGELOG} is right, but the committed one isn't: commit it.",
                 see=RELEASE_COMMIT)
        fail(problem, see=RELEASE_COMMIT)


def check_lock() -> None:
    check_version()
    problem = lock_problem(committed(LOCK), committed(PYPROJECT), "(as committed)")
    if problem:
        disk_lock, disk_py = work_root() / LOCK, work_root() / PYPROJECT
        if disk_lock.is_file() and lock_problem(disk_lock.read_text(), disk_py.read_text()) is None:
            fail(f"Your saved {LOCK} is up to date, but the committed one isn't: commit it, with "
                 "the version bump.", see=RELEASE_COMMIT)
        fail(problem, see=RELEASE_COMMIT)
