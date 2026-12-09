"""Shared helpers for this module's task checks (not a test file itself).

The checks read the learner's files first (fast, and they explain most mistakes), then build
and run for real:

- Every docker command has a timeout and stdin=DEVNULL, and all of them together share one
  time budget, so a check never hangs and never outlives the runner's own time limit.
- Docker missing, not running or hanging all fail with the SAME message (NO_DOCKER), so the
  checker shows it once and says "(same problem as above)" for the rest. Never skip: a skipped
  check counts as passed.
- Each Dockerfile is built once per check run, under a unique tag, and conftest.py removes
  every image made here when the run ends. Every container is run with --rm and a unique name,
  and removed again in a `finally`.
"""

from __future__ import annotations

import hashlib
import json
import os
import posixpath
import re
import shutil
import subprocess
import sys
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

from course.testing import FriendlyFailure, expect, fail, work_dir, work_root

BASE = "python:3.12-slim"
PREFIX = "course-docker-check-"
MB = 1_000_000

READY = "lesson.md#is-docker-ready"
TAGS = "lesson.md#image-names-and-tags"
RUN = "lesson.md#running-a-container-docker-run"
FILES = "lesson.md#a-container-has-its-own-files"
ENV_VARS = "lesson.md#environment-variables--e"
VOLUMES = "lesson.md#folders--v"
FIRST = "lesson.md#your-first-dockerfile"
INSTRUCTIONS = "lesson.md#the-dockerfile-instructions"
CMD_FORMS = "lesson.md#cmd-exec-form-and-shell-form"
CACHE = "lesson.md#layers-and-the-build-cache"
CONTEXT = "lesson.md#the-build-context-and-dockerignore"
UV = "lesson.md#installing-your-package-with-uv"
SMALL = "lesson.md#small-images"
MULTI = "lesson.md#multi-stage-builds"
BUILD_FAILS = "lesson.md#when-a-build-fails"
TASK1 = "lesson.md#task-1-run-a-ready-made-image"
TASK2 = "lesson.md#task-2-write-a-dockerfile-for-the-report"
TASK3 = "lesson.md#task-3-install-the-package-with-uv"
TASK4 = "lesson.md#task-4-configure-it-and-mount-your-data"
TASK5 = "lesson.md#task-5-build-a-smaller-image-in-two-stages"

NO_DOCKER = (
    "I can't reach Docker, so I can't build or run anything. `docker info` must work first.\n"
    "- In a Codespace: your Codespace may have been made before the course added Docker. Run "
    "`uv run course upgrade`, then open the Command Palette (Ctrl+Shift+P, or Cmd+Shift+P on a "
    "Mac) and choose \"Codespaces: Rebuild Container\". Your files stay.\n"
    "- On your own computer: install Docker Desktop (Windows, Mac) or Docker Engine (Linux), "
    "start it, and wait until `docker info` works in the terminal. (On Linux, if it says "
    "\"permission denied\", follow Docker's \"Linux post-installation steps\".)\n"
    "Then check again.")

# All docker commands in one check run share this budget (the module's check_timeout is 600s).
BUDGET_SECONDS = 480
_start = time.monotonic()
_state: dict = {}
_images: dict[str, object] = {}  # Dockerfile name -> tag, or the FriendlyFailure its build gave
CREATED: list[str] = []  # every tag built here, removed by conftest.py when the run ends

SAMPLE = [
    "Ada Lovelace (A.L.): 91, grade A",
    "Alan Turing (A.T.): 78, grade C",
    "Grace Hopper (G.H.): 85, grade B",
    "Katherine Johnson (K.J.): 99, grade A",
    "Charles Babbage (C.B.): 64, grade D",
]

# The checks' own class: names and scores that appear in no starter file.
CLASS_C = [("Frances Allen", 93), ("Barbara Liskov", 81), ("John Backus", 67),
           ("Margaret Hamilton", 74), ("Tim Berners Lee", 58)]


def report_lines(rows):
    """What the finished reportcard prints for these rows."""
    def grade(score):
        for limit, letter in ((90, "A"), (80, "B"), (70, "C"), (60, "D")):
            if score >= limit:
                return letter
        return "F"
    return [f"{name} ({''.join(p[0].upper() + '.' for p in name.split())}): {score}, grade {grade(score)}"
            for name, score in rows]


def csv_text(rows):
    return "name,score\n" + "".join(f"{name},{score}\n" for name, score in rows)


# --- running docker ---------------------------------------------------------------------------

def _env():
    env = dict(os.environ)
    env.update(BUILDKIT_PROGRESS="plain", DOCKER_CLI_HINTS="false", DOCKER_SCAN_SUGGEST="false")
    return env


def label():
    """`--label` for everything made here: says it's the checks', and whose work folder it was for."""
    owner = hashlib.sha1(str(work_dir().resolve()).encode()).hexdigest()[:12]
    return f"course-docker-check={owner}"


def remaining():
    return BUDGET_SECONDS - (time.monotonic() - _start)


def too_slow(what):
    fail(f"{what} took too long, so I stopped it. Docker may still be downloading something, or be "
         "stuck. Check that `docker info` answers quickly and that you're online, then check "
         "again: what was downloaded is kept, so the next try is quicker.", see=READY)


def docker(*args, timeout=60, what="Docker"):
    """Run one docker command; give back the CompletedProcess. Never hangs, never prompts."""
    left = remaining()
    if left < 5:
        too_slow("Checking")
    try:
        return subprocess.run(["docker", *args], stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, timeout=min(timeout, left), env=_env())
    except FileNotFoundError:
        fail(NO_DOCKER, see=READY)
    except subprocess.TimeoutExpired:
        too_slow(what)


def quietly(*args, timeout=30):
    """A clean-up docker command: never raises, never waits long."""
    try:
        subprocess.run(["docker", *args], stdin=subprocess.DEVNULL, capture_output=True,
                       timeout=timeout, env=_env())
    except (OSError, subprocess.SubprocessError):
        pass


def require_docker():
    """Fail with NO_DOCKER unless the docker command exists and its daemon answers."""
    if "ready" not in _state:
        try:
            r = subprocess.run(["docker", "info", "--format", "{{.ServerVersion}}"],
                               stdin=subprocess.DEVNULL, capture_output=True, text=True,
                               timeout=20, env=_env())
            _state["ready"] = r.returncode == 0 and r.stdout.strip() != ""
        except (OSError, subprocess.SubprocessError):
            _state["ready"] = False
    if not _state["ready"]:
        fail(NO_DOCKER, see=READY)


def cleanup():
    """Remove every image this check run built (conftest.py calls this at the very end)."""
    while CREATED:
        quietly("rmi", "-f", CREATED.pop(), timeout=60)


@dataclass
class Ran:
    code: int
    out: str
    err: str

    @property
    def lines(self):
        return self.out.strip().splitlines()

    @property
    def text(self):
        return (self.out + self.err).strip()


def run(image, *command, env=None, mount=None, entrypoint=None, timeout=90, what=None):
    """`docker run --rm` one container under a unique name, and remove it whatever happens."""
    require_docker()
    name = PREFIX + uuid.uuid4().hex[:12]
    args = ["run", "--rm", "--name", name, "--label", label()]
    for key, value in (env or {}).items():
        args += ["-e", f"{key}={value}"]
    if mount:
        args += ["-v", f"{mount[0]}:{mount[1]}"]
    if entrypoint:
        args += ["--entrypoint", entrypoint]
    try:
        r = docker(*args, image, *command, timeout=timeout, what=what or f"Running {image}")
    finally:
        quietly("rm", "-f", name)
    return Ran(r.returncode, r.stdout, r.stderr)


def shown(text, limit=12):
    lines = [line for line in text.strip().splitlines() if line.strip()]
    if len(lines) > limit:
        lines = ["..."] + lines[-limit:]
    return "\n".join("    " + line for line in lines) or "    (nothing)"


# --- reading a Dockerfile ----------------------------------------------------------------------

@dataclass
class Step:
    keyword: str  # upper case: FROM, COPY, ...
    args: str     # everything after the keyword, continuation lines joined
    line: int     # where it starts, counting from 1

    @property
    def words(self):
        return self.args.split()

    def exec_form(self):
        """The list for exec form, None for shell form, or "broken" for a list that isn't JSON."""
        text = self.args.strip()
        if not text.startswith("["):
            return None
        try:
            value = json.loads(text)
        except ValueError:
            return "broken"
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            return "broken"
        return value

    def show(self):
        return f"{self.keyword} {self.args}".strip()


def parse(text):
    """Instructions of a Dockerfile: comments and blank lines dropped, `\\` lines joined."""
    steps, buffer, start = [], "", 0
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not buffer and (not line or line.startswith("#")):
            continue
        if buffer and line.startswith("#"):
            continue
        if not buffer:
            start = number
        if line.endswith("\\"):
            buffer += line[:-1].rstrip() + " "
            continue
        buffer += line
        keyword, _, args = buffer.strip().partition(" ")
        steps.append(Step(keyword.upper(), args.strip(), start))
        buffer = ""
    if buffer.strip():
        keyword, _, args = buffer.strip().partition(" ")
        steps.append(Step(keyword.upper(), args.strip(), start))
    return steps


def stages(steps):
    """Split the steps at each FROM: a list of (from_step, [steps after it])."""
    found = []
    for step in steps:
        if step.keyword == "FROM":
            found.append((step, []))
        elif found:
            found[-1][1].append(step)
    return found


def from_image(step):
    """(image, stage name) of a FROM line, skipping options like --platform."""
    words = [w for w in step.words if not w.startswith("--")]
    image = words[0] if words else ""
    name = words[2] if len(words) >= 3 and words[1].lower() == "as" else None
    return image, name


def copy_parts(step):
    """(options, sources, destination) of a COPY or ADD."""
    form = step.exec_form()
    words = form if isinstance(form, list) else step.words
    options = [w for w in words if w.startswith("--")]
    rest = [w for w in words if not w.startswith("--")]
    if isinstance(form, list):
        options = []
        rest = form
    return options, rest[:-1], (rest[-1] if rest else "")


def env_names(step):
    """The variable names an ENV line sets (both `ENV A=1 B=2` and the old `ENV A 1`)."""
    words = step.words
    if words and "=" not in words[0]:
        return [words[0]]
    return [w.split("=", 1)[0] for w in re.findall(r'(\S+?=(?:"[^"]*"|\'[^\']*\'|\S*))', step.args)]


def env_value(step, name):
    match = re.search(rf'(?:^|\s){re.escape(name)}=("[^"]*"|\'[^\']*\'|\S*)', step.args)
    if match:
        return match.group(1).strip("\"'")
    words = step.words
    if words and words[0] == name and len(words) > 1:
        return " ".join(words[1:])
    return None


def dockerfile_path(name):
    return work_dir() / name


def resolve_path(path, cwd):
    """Where `path` points in an image, when the WORKDIR is `cwd`: /app/.venv, ./.venv and .venv
    (under WORKDIR /app) are all the same place."""
    return posixpath.normpath(path if path.startswith("/") else posixpath.join(cwd, path))


def workdir_of(body, before=None):
    """The WORKDIR in force in a stage: after all its steps, or just before the step `before`."""
    cwd = "/"
    for step in body:
        if step is before:
            break
        if step.keyword == "WORKDIR" and step.args.strip():
            cwd = resolve_path(step.args.strip().strip("\"'"), cwd)
    return cwd


def read_dockerfile(name, task, see):
    path = dockerfile_path(name)
    rel = f"work/docker/{name}"
    if not path.is_file():
        folder = work_dir()
        near = [p.name for p in folder.iterdir() if p.is_file()
                and p.name.lower().replace("-", ".").startswith(name.lower())
                and p.name != name] if folder.is_dir() else []
        if near:
            fail(f"I can't find {rel}, but there's {near[0]}. Rename it to exactly {name} "
                 "(capital D, no .txt or other ending): Docker looks for that name.", see=FIRST)
        if (folder / "hello" / name).is_file() and name == "Dockerfile":
            fail(f"I can't find {rel}. There's one in work/docker/hello, but that's the practice "
                 "one: the project's Dockerfile goes in work/docker itself, next to the reportcard "
                 "folder.", see=see)
        fail(f"I can't find {rel}. {task} asks you to make it, in work/docker, next to the "
             "reportcard folder.", see=see)
    steps = parse(path.read_text(encoding="utf-8", errors="replace"))
    expect(steps, f"{rel} is empty (or only has comments). {task} shows what goes in it.", see=see)
    return steps


def command(steps):
    """The container's command, ENTRYPOINT then CMD (the last of each), and the steps they came from."""
    entry = next((s for s in reversed(steps) if s.keyword == "ENTRYPOINT"), None)
    cmd = next((s for s in reversed(steps) if s.keyword == "CMD"), None)
    return entry, cmd


def check_exec_form(step, name):
    form = step.exec_form()
    kw = step.keyword
    if form is None:
        words = step.args.split()
        good = json.dumps(words)
        fail(f"Line {step.line} of work/docker/{name}, `{step.show()}`, is in shell form. Write it in "
             f"exec form, a list of words in double quotes: {kw} {good}", see=CMD_FORMS)
    if form == "broken":
        if "'" in step.args:
            fixed = step.args.replace("'", '"')
            fail(f"Line {step.line} of work/docker/{name}, `{step.show()}`, uses single quotes. Exec "
                 "form must be valid JSON, so only double quotes work: with single quotes, Docker "
                 f"quietly runs the line as shell form, and it fails. Write: {kw} {fixed}", see=CMD_FORMS)
        fail(f"Line {step.line} of work/docker/{name}, `{step.show()}`, starts like exec form but "
             "isn't a valid list: check for a missing comma, quote or bracket. It should look like "
             f'{kw} ["report"]', see=CMD_FORMS)
    if not form:
        fail(f"Line {step.line} of work/docker/{name}, `{step.show()}`, is an empty list: put the "
             "command's words in it.", see=CMD_FORMS)
    for word in form:
        if " " in word.strip():
            split = json.dumps(word.split() + form[form.index(word) + 1:])
            fail(f"Line {step.line} of work/docker/{name}, `{step.show()}`, has \"{word}\" as ONE "
                 f"word, so Docker looks for a program with that whole name. Give each word its "
                 f"own string: {kw} {split}", see=CMD_FORMS)
    return form


def check_from(step, name, stage_names=()):
    image, _ = from_image(step)
    rel = f"work/docker/{name}"
    if image in stage_names:
        return
    if not image:
        fail(f"Line {step.line} of {rel} is FROM with no image after it. Write FROM {BASE}", see=TAGS)
    repo, _, tag = image.partition(":")
    if repo in ("python", "library/python", "docker.io/library/python") and not tag:
        fail(f"Line {step.line} of {rel} says FROM {image}, with no tag, so Docker uses "
             f"{image}:latest, which changes whenever a new Python comes out. Pin the tag: FROM {BASE}",
             see=TAGS)
    if tag == "latest":
        fail(f"Line {step.line} of {rel} says FROM {image}. `latest` moves: next year it's a "
             f"different image, and yours changes without you changing anything. Pin it: FROM {BASE}",
             see=TAGS)
    if image == "python:3.12":
        fail(f"Line {step.line} of {rel} says FROM python:3.12: the full image, about 1 GB, with "
             f"compilers you don't need. Use the slim one: FROM {BASE}", see=TAGS)
    if image != BASE:
        fail(f"Line {step.line} of {rel} says FROM {image}. This project uses {BASE} everywhere, "
             "so the checks and your builds share one base image and its build cache. Write "
             f"FROM {BASE}", see=TAGS)


def check_basics(name="Dockerfile", task="Task 2", see=TASK2, single_stage_rules=True):
    """What every Dockerfile here needs. Run before any build, so a build never explains it."""
    rel = f"work/docker/{name}"
    steps = read_dockerfile(name, task, see)
    first = next((s for s in steps if s.keyword not in ("ARG",)), steps[0])
    if first.keyword != "FROM":
        if any(s.keyword == "FROM" for s in steps):
            fail(f"The first instruction in {rel} is `{first.show()}` (line {first.line}), but a "
                 f"Dockerfile must start with FROM. Move FROM {BASE} to the top.", see=INSTRUCTIONS)
        fail(f"{rel} has no FROM line. Every Dockerfile starts from an image: put FROM {BASE} "
             "on the first line.", see=INSTRUCTIONS)
    names = []
    for from_step, body in stages(steps):
        check_from(from_step, name, names)
        stage_name = from_image(from_step)[1]
        if stage_name:
            names.append(stage_name)
        workdir_seen = False
        for step in body:
            if step.keyword == "WORKDIR":
                workdir_seen = True
            if step.keyword not in ("COPY", "ADD"):
                continue
            options, sources, dest = copy_parts(step)
            if any(o.startswith("--from") for o in options):
                if not workdir_seen and not dest.startswith("/"):
                    fail(f"Line {step.line} of {rel}, `{step.show()}`, comes before WORKDIR, so it "
                         f"copies into / (the top folder). Put WORKDIR /app above it.", see=INSTRUCTIONS)
                continue
            if any(src.rstrip("/") in (".", "", "*", "./*") for src in sources):
                fail(f"Line {step.line} of {rel}, `{step.show()}`, copies everything in work/docker "
                     "into the image: runs.txt, quiz.yaml, data/, the Dockerfile itself... and then "
                     "ANY change to any of them redoes this step and every step after it. Copy only "
                     "what the image needs, by name, like COPY reportcard ./reportcard",
                     see=INSTRUCTIONS)
            for src in sources:
                if src.lstrip("./").startswith(("work/", "work\\")):
                    fail(f"Line {step.line} of {rel}, `{step.show()}`, copies {src}. COPY paths are "
                         "relative to the build context, the work/docker folder, so leave out "
                         f"work/docker/: COPY {src.lstrip('./').removeprefix('work/docker/')} ...",
                         see=CONTEXT)
            if "reportcard" in [src.rstrip("/").removeprefix("./") for src in sources] and \
                    dest.rstrip("/") in (".", "", "/app") and len(sources) == 1:
                fail(f"Line {step.line} of {rel}, `{step.show()}`, copies what's INSIDE the "
                     "reportcard folder straight into the WORKDIR, so there's no reportcard folder "
                     "in the image, and Python can't find the package. Give the folder its name "
                     "on both sides: COPY reportcard ./reportcard", see=INSTRUCTIONS)
            if not dest:
                fail(f"Line {step.line} of {rel}, `{step.show()}`, doesn't say where to copy to. "
                     "Write what to copy, then where: COPY scores.csv .", see=INSTRUCTIONS)
            if not sources:
                fail(f"Line {step.line} of {rel}, `{step.show()}`, only has one path. COPY needs "
                     "what to copy, then where to put it: COPY scores.csv .", see=INSTRUCTIONS)
            if not workdir_seen and not dest.startswith("/"):
                fail(f"Line {step.line} of {rel}, `{step.show()}`, comes before WORKDIR, so "
                     f"{dest} means / (the top folder of the image), not /app. Put WORKDIR /app "
                     "above your first COPY.", see=INSTRUCTIONS)
        if single_stage_rules and not workdir_seen:
            fail(f"{rel} has no WORKDIR line, so everything goes in / (the top folder of the "
                 "image). Put WORKDIR /app right after the FROM line.", see=INSTRUCTIONS)
    entry, cmd = command(steps)
    if entry is None and cmd is None:
        example = ('CMD ["python", "-m", "reportcard", "scores.csv"]' if task == "Task 2"
                   else 'CMD ["report"]')
        fail(f"{rel} has no CMD line, so the image doesn't know what to run. End it with the "
             f"command, in exec form, like {example}", see=INSTRUCTIONS)
    for step in (entry, cmd):
        if step is not None:
            check_exec_form(step, name)
    return steps


def read_dockerignore():
    """The patterns in .dockerignore, failing with a clear message if the file is missing."""
    path = work_dir() / ".dockerignore"
    if not path.is_file():
        folder = work_dir()
        near = [p.name for p in folder.iterdir()
                if "dockerignore" in p.name.lower() and p.name != ".dockerignore"]
        if near:
            fail(f"I can't find work/docker/.dockerignore, but there's {near[0]}. Rename it to "
                 "exactly .dockerignore: a dot at the start, nothing after.", see=CONTEXT)
        fail("I can't find work/docker/.dockerignore. Make it next to the Dockerfile, with "
             "these two lines: .venv and **/__pycache__", see=CONTEXT)
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.strip().startswith("#")]


def ignores(patterns, *accepted):
    clean = {p.rstrip("/").removeprefix("./").removeprefix("/") for p in patterns}
    return any(a in clean for a in accepted)


def check_dockerignore_basics():
    patterns = read_dockerignore()
    if not ignores(patterns, ".venv", "**/.venv", ".venv/**", "**/.venv/**"):
        fail("work/docker/.dockerignore doesn't leave out .venv. Add a line: .venv", see=CONTEXT)
    if not ignores(patterns, "**/__pycache__", "**/__pycache__/**"):
        if ignores(patterns, "__pycache__", "__pycache__/**", "*/__pycache__"):
            fail("In work/docker/.dockerignore, __pycache__ only matches a __pycache__ folder at the "
                 "top of work/docker, not reportcard/__pycache__. Write **/__pycache__ (the **/ "
                 "means \"in any folder\").", see=CONTEXT)
        fail("work/docker/.dockerignore doesn't leave out __pycache__ folders. Add a line: "
             "**/__pycache__", see=CONTEXT)
    return patterns


def is_uv_install(step):
    return step.keyword == "RUN" and re.search(r"\bpip3?\s+install\b.*\buv\b", step.args) is not None


def uses_uv(step):
    return step.keyword == "RUN" and re.search(r"\buv\s+(sync|pip\s+install)\b", step.args) is not None


def copies(step, name):
    if step.keyword not in ("COPY", "ADD"):
        return False
    options, sources, _ = copy_parts(step)
    if any(o.startswith("--from") for o in options):
        return False
    return any(src.rstrip("/").removeprefix("./") == name for src in sources)


def check_uv_install(steps, name="Dockerfile", see=TASK3):
    """Task 3: uv installed before the code is copied in, then the project installed with uv."""
    rel = f"work/docker/{name}"
    installs = [s for s in steps if is_uv_install(s)]
    syncs = [s for s in steps if uses_uv(s)]
    code_copy = next((s for s in steps if copies(s, "reportcard")), None)
    pip_project = next((s for s in steps if s.keyword == "RUN"
                        and re.search(r"\bpip3?\s+install\b[^&;|]*\s\.(\s|$)", s.args)), None)
    if not installs:
        if pip_project:
            fail(f"Line {pip_project.line} of {rel} installs the project with pip. Task 3 installs it "
                 "with uv, the way the course does: first RUN pip install --no-cache-dir uv==0.9.27, "
                 "then RUN uv sync --frozen --no-editable.", see=UV)
        fail(f"{rel} doesn't install uv. Add RUN pip install --no-cache-dir uv==0.9.27 right after "
             "the FROM line.", see=UV)
    if code_copy is None:
        fail(f"{rel} doesn't copy the reportcard folder in. Add COPY reportcard ./reportcard, "
             "before the RUN uv sync line.", see=TASK3)
    if installs[0].line > code_copy.line:
        fail(f"In {rel}, uv is installed (line {installs[0].line}) AFTER your code is copied in "
             f"(line {code_copy.line}). Then every change to your code downloads uv again. Move "
             "the RUN pip install line up, right after FROM.", see=CACHE)
    if not syncs:
        fail(f"{rel} installs uv, but never uses it. After copying pyproject.toml, uv.lock and "
             "reportcard in, add RUN uv sync --frozen --no-editable.", see=UV)
    sync = syncs[0]
    if sync.line < code_copy.line:
        fail(f"In {rel}, `{sync.show()}` (line {sync.line}) runs before reportcard is copied in "
             f"(line {code_copy.line}), so there's nothing to install yet. Copy first, then sync.",
             see=UV)
    for needed in ("pyproject.toml", "uv.lock"):
        if needed == "uv.lock" and "uv sync" not in sync.args:
            continue
        if not any(copies(s, needed) and s.line < sync.line for s in steps):
            fail(f"{rel} doesn't copy {needed} in before `{sync.show()}` (line {sync.line}). uv "
                 f"needs it: add COPY pyproject.toml uv.lock ./ above that line.", see=UV)
    if "uv sync" in sync.args and not any(s.keyword == "ENV" and "PATH" in env_names(s)
                                          and ".venv/bin" in (env_value(s, "PATH") or "")
                                          for s in steps):
        fail(f"{rel} installs report into .venv/bin, but that folder isn't on the PATH, so the "
             "container can't find the report command. Add, after the uv sync line: "
             'ENV PATH="/app/.venv/bin:$PATH"', see=UV)
    entry, cmd = command(steps)
    words = (check_exec_form(entry, name) if entry else []) + (check_exec_form(cmd, name) if cmd else [])
    if not words or words[0] != "report":
        fail(f"The image should run your report command, but its command is {json.dumps(words)}. "
             'Write CMD ["report", "scores.csv"] (from Task 4 on: CMD ["report"]).', see=TASK3)
    return words


def check_scores_file_setting(steps, name="Dockerfile", see=TASK4):
    """Task 4: ENV SCORES_FILE gives the default, and the command doesn't name a file."""
    rel = f"work/docker/{name}"
    entry, cmd = command(steps)
    words = (check_exec_form(entry, name) if entry else []) + (check_exec_form(cmd, name) if cmd else [])
    dollar = next((w for w in words if "$" in w), None)
    if dollar:
        fail(f"The command in {rel}, {json.dumps(words)}, has {dollar} in it. Exec form runs no "
             f"shell, so nothing swaps {dollar} for its value: report gets the text {dollar} "
             'itself. Write CMD ["report"]: main() reads SCORES_FILE itself, with os.environ.',
             see=CMD_FORMS)
    if not any(s.keyword == "ENV" and "SCORES_FILE" in env_names(s) for s in steps):
        fail(f"{rel} doesn't set SCORES_FILE. Give it a default with ENV, above the CMD line: "
             "ENV SCORES_FILE=/app/scores.csv", see=TASK4)
    if len(words) > 1:
        fail(f"The command in {rel} is {json.dumps(words)}: it names a file, and a file named on "
             "the command line always wins, so SCORES_FILE is never read. Leave the file out: "
             'CMD ["report"]', see=TASK4)


def check_progress(name="Dockerfile"):
    """The file checks for every task the Dockerfile seems to have reached. Used to explain a
    failed build or run, so a Task 3 or 4 mistake is named even while Task 2 is the one shown."""
    if name != "Dockerfile":
        return
    steps = parse(dockerfile_path(name).read_text(encoding="utf-8", errors="replace"))
    entry, cmd = command(steps)
    words = []
    for step in (entry, cmd):
        form = step.exec_form() if step else None
        words += form if isinstance(form, list) else []
    if any(is_uv_install(s) or uses_uv(s) for s in steps) or words[:1] == ["report"]:
        check_uv_install(steps, name)
    if any(s.keyword == "ENV" and "SCORES_FILE" in env_names(s) for s in steps) or words == ["report"]:
        check_scores_file_setting(steps, name)


def reached(name="Dockerfile"):
    """How far the Dockerfile has got, from what's in it: 2 (the Task 2 file), 3 (installs with uv,
    or runs `report`) or 4 (sets SCORES_FILE, or runs `report` with no file)."""
    try:
        path = dockerfile_path(name)
    except KeyError:  # outside a check run
        return 2
    if name != "Dockerfile" or not path.is_file():
        return 2
    steps = parse(path.read_text(encoding="utf-8", errors="replace"))
    entry, cmd = command(steps)
    words = []
    for step in (entry, cmd):
        form = step.exec_form() if step else None
        words += form if isinstance(form, list) else []
    if any(s.keyword == "ENV" and "SCORES_FILE" in env_names(s) for s in steps) or words == ["report"]:
        return 4
    if any(is_uv_install(s) or uses_uv(s) for s in steps) or words[:1] == ["report"]:
        return 3
    return 2


def later_task_owns(name, task):
    """True when this check is for an earlier task than the one the Dockerfile has reached. That
    later task's own checks build and run the same file and explain what's wrong, under the right
    task, so the earlier one stays green instead of going red again."""
    return task is not None and name == "Dockerfile" and reached(name) > task


def sets_scores_file(name):
    try:
        path = dockerfile_path(name)
    except KeyError:  # outside a check run
        return False
    return path.is_file() and any(s.keyword == "ENV" and "SCORES_FILE" in env_names(s)
                                  for s in parse(path.read_text(encoding="utf-8", errors="replace")))


def expect_output(ran, how, expected, name="Dockerfile", task=None):
    """Fail unless the container printed `expected`, explaining why as specifically as we can.
    `task` is the task whose check this is: a Dockerfile that has moved on to a later task is
    explained by that task's checks, not this one's (see later_task_owns)."""
    if ran.code == 0 and ran.lines == expected:
        return
    if later_task_owns(name, task):
        return
    check_progress(name)
    explain_run(ran, how, expected, name)


def check_dockerignore_data():
    patterns = read_dockerignore()
    if not ignores(patterns, "data", "data/**", "data/*", "**/data"):
        fail("work/docker/.dockerignore doesn't leave out the data folder. The data comes in "
             "through -v when the container runs, so it never belongs in the image. Add a line: "
             "data", see=TASK4)


def check_small_file():
    """Task 5: Dockerfile.small builds in a `build` stage and copies only .venv into a fresh one."""
    name = "Dockerfile.small"
    rel = f"work/docker/{name}"
    steps = check_basics(name, task="Task 5", see=TASK5, single_stage_rules=False)
    found = stages(steps)
    if len(found) < 2:
        fail(f"{rel} has only one FROM, so it's a single stage, like your Dockerfile. A multi-stage "
             f"build has two: FROM {BASE} AS build for building, then a second FROM {BASE} for "
             "the image you keep.", see=MULTI)
    (build_from, build_body), (final_from, final_body) = found[0], found[-1]
    stage_name = from_image(build_from)[1]
    if not stage_name:
        fail(f"The first FROM in {rel} (line {build_from.line}) has no name, so the second stage "
             f"can't copy from it by name. Add AS build: FROM {BASE} AS build", see=MULTI)
    names = [from_image(f)[1] for f, _ in found[:-1] if from_image(f)[1]]
    if from_image(final_from)[0] in names:
        fail(f"The last stage of {rel} starts FROM {from_image(final_from)[0]} (line "
             f"{final_from.line}), so it keeps everything that stage has, uv included. Start it "
             f"afresh, FROM {BASE}, and copy only .venv across.", see=MULTI)
    for step in final_body:
        if is_uv_install(step) or uses_uv(step):
            fail(f"The last stage of {rel} installs or runs uv (line {step.line}, `{step.show()}`). "
                 "That's what the build stage is for: the last stage only copies the finished "
                 ".venv in, so uv stays behind.", see=MULTI)
    from_copies = [s for s in final_body if s.keyword == "COPY"
                   and any(o.startswith("--from") for o in copy_parts(s)[0])]
    if not from_copies:
        fail(f"The last stage of {rel} copies nothing from the build stage. Add "
             f"COPY --from={stage_name} /app/.venv /app/.venv after its WORKDIR.", see=MULTI)
    made_at = workdir_of(build_body)
    venv_copied = False
    for step in from_copies:
        options, sources, dest = copy_parts(step)
        ref = next(o for o in options if o.startswith("--from")).partition("=")[2]
        if ref not in names and not ref.isdigit():
            fail(f"Line {step.line} of {rel}, `{step.show()}`, copies from a stage called {ref}, "
                 f"but the first stage is called {stage_name}. Write --from={stage_name}",
                 see=MULTI)
        for src in sources:
            where = resolve_path(src, made_at)  # where it is in the build stage
            if posixpath.basename(where) != ".venv":
                continue
            lands = resolve_path(dest, workdir_of(final_body, before=step))  # and where it goes
            if lands != where:
                fail(f"Line {step.line} of {rel}, `{step.show()}`, moves .venv to {lands}. A .venv "
                     f"only works at the path it was made at ({where}): copy it to the same place, "
                     f"COPY --from={stage_name} {where} {where}", see=MULTI)
            venv_copied = True
    if not venv_copied:
        fail(f"The last stage of {rel} copies from the build stage, but not the .venv. Add "
             f"COPY --from={stage_name} /app/.venv /app/.venv after its WORKDIR.", see=MULTI)
    syncs = [s for s in build_body if uses_uv(s)]
    if not syncs:
        fail(f"The build stage of {rel} doesn't install the project. Give it the same lines as "
             "your Dockerfile, down to RUN uv sync --frozen --no-editable.", see=TASK5)
    if "uv sync" in syncs[0].args and "--no-editable" not in syncs[0].args:
        fail(f"Line {syncs[0].line} of {rel}, `{syncs[0].show()}`, installs reportcard editable: "
             ".venv only points back at the reportcard folder, which the last stage doesn't have. "
             "Add --no-editable: RUN uv sync --frozen --no-editable", see=UV)
    if not any(s.keyword == "ENV" and "PATH" in env_names(s)
               and ".venv/bin" in (env_value(s, "PATH") or "") for s in final_body):
        fail(f"The last stage of {rel} doesn't put .venv/bin on the PATH, so report can't be found. "
             "ENV lines don't carry over from the build stage: add "
             'ENV PATH="/app/.venv/bin:$PATH" after the COPY --from line.', see=MULTI)
    check_scores_file_setting(final_body, name, see=TASK5)
    entry, cmd = command(final_body)
    words = ((check_exec_form(entry, name) if entry else [])
             + (check_exec_form(cmd, name) if cmd else []))
    if not words or words[0] != "report":
        fail(f"The last stage of {rel} should run your report command, but its command is "
             f'{json.dumps(words)}. End it with CMD ["report"]', see=TASK5)
    return steps


# --- building ----------------------------------------------------------------------------------

def build_excerpt(output):
    """The part of `docker build` output that explains a failure."""
    lines = [line for line in output.splitlines() if "View build details" not in line]
    error_at = next((i for i, line in enumerate(lines) if re.match(r"#\d+ ERROR|ERROR", line)), None)
    if error_at is not None:
        block = next((i for i in range(error_at, len(lines)) if lines[i].startswith("------")), None)
        if block is not None:
            part = lines[block:]
            if len(part) > 30:
                part = part[:14] + ["..."] + part[-14:]
            return "\n".join("    " + line for line in part)
        return "\n".join("    " + line for line in lines[max(0, error_at - 3):error_at + 6])
    return shown(output, 20)


def explain_build_failure(name, output):
    rel = f"work/docker/{name}"
    excerpt = build_excerpt(output)
    text = output
    missing = re.search(r'"/([^"]+)": not found', text)
    if missing:
        what = missing.group(1)
        patterns = []
        if (work_dir() / ".dockerignore").is_file():
            patterns = read_dockerignore()
        if (work_dir() / what).exists() and any(p.rstrip("/") == what for p in patterns):
            hint = (f"{what} is there, but .dockerignore leaves it out of the build context, so "
                    f"COPY can't see it. Take {what} out of work/docker/.dockerignore.")
        else:
            hint = (f"COPY can't find {what} in work/docker, the build context. Check the "
                    "spelling, and that the path is relative to work/docker.")
        fail(f"docker build failed for {rel}: {hint}\nDocker said:\n{excerpt}", see=CONTEXT)
    if "Unable to find lockfile" in text:
        fail(f"docker build failed for {rel}: uv sync --frozen needs uv.lock, but it isn't in the "
             "image yet. Copy it in before that line: COPY pyproject.toml uv.lock ./\n"
             f"Docker said:\n{excerpt}", see=UV)
    unknown = re.search(r"unknown instruction: (\S+)", text, re.IGNORECASE)
    if unknown:
        fail(f"docker build failed for {rel}: Docker doesn't know the instruction "
             f"{unknown.group(1)}. Check its spelling.\nDocker said:\n{excerpt}", see=INSTRUCTIONS)
    if re.search(r"pull access denied|manifest unknown|failed to resolve source metadata", text):
        fail(f"docker build failed for {rel}: Docker couldn't get the image on a FROM line. "
             f"Check it's exactly {BASE}, and that you're online.\nDocker said:\n{excerpt}", see=TAGS)
    if re.search(r"No matching distribution|Could not find a version", text):
        fail(f"docker build failed for {rel}: pip couldn't find what you asked it to install. "
             "Check the spelling and version: uv==0.9.27\n"
             f"Docker said:\n{excerpt}", see=UV)
    if re.search(r"Temporary failure in name resolution|Failed to establish a new connection|"
                 r"Network is unreachable|dns error|Failed to fetch", text):
        fail(f"docker build failed for {rel}: a step couldn't download what it needs. The build "
             f"needs the internet: check you're online, then check again.\nDocker said:\n{excerpt}",
             see=UV)
    fail(f"docker build failed for {rel}. Read Docker's output from the `>>>` line, like a "
         f"traceback: the error line says what went wrong.\nDocker said:\n{excerpt}", see=BUILD_FAILS)


def image(name="Dockerfile", task=None):
    """Build work/docker/<name> once per check run, after its file checks pass; give back the tag.

    `task` is the task whose check this is. If the Dockerfile has moved on to a later task and
    doesn't build, give back None: that later task's checks explain it, under their own name."""
    if name == "Dockerfile":
        check_basics()
        check_dockerignore_basics()
    else:
        check_small_file()
    cached = _images.get(name)
    if isinstance(cached, FriendlyFailure):
        if later_task_owns(name, task):
            return None
        raise cached
    if cached:
        return cached
    require_docker()
    tag = PREFIX + uuid.uuid4().hex[:12]
    CREATED.append(tag)
    r = docker("build", "-f", str(dockerfile_path(name)), "-t", tag, "--label", label(), str(work_dir()),
               timeout=300, what=f"Building work/docker/{name}")
    if r.returncode != 0:
        try:
            if not later_task_owns(name, task):
                check_progress(name)
            explain_build_failure(name, r.stdout + r.stderr)
        except FriendlyFailure as failure:
            _images[name] = failure
            if later_task_owns(name, task):
                return None
            raise
    _images[name] = tag
    return tag


def size(tag):
    r = docker("image", "inspect", "--format", "{{.Size}}", tag, timeout=30)
    expect(r.returncode == 0 and r.stdout.strip().isdigit(),
           f"I couldn't read the size of the image I built: {r.stderr.strip()}", see=SMALL)
    return int(r.stdout.strip())


# --- explaining what a container printed ---------------------------------------------------------

def venv_path_value(name):
    """The value of the ENV PATH line that mentions .venv/bin in the Dockerfile's last stage, or None."""
    try:
        path = dockerfile_path(name)
    except KeyError:  # outside a check run
        return None
    if not path.is_file():
        return None
    steps = parse(path.read_text(encoding="utf-8", errors="replace"))
    found = stages(steps)
    for step in (found[-1][1] if found else steps):
        value = env_value(step, "PATH") if step.keyword == "ENV" and "PATH" in env_names(step) else None
        if value and ".venv/bin" in value:
            return value
    return None


def explain_run(ran, how, expected, name="Dockerfile"):
    """Fail with a specific message unless the container printed exactly `expected`."""
    if ran.code == 0 and ran.lines == expected:
        return
    rel = f"work/docker/{name}"
    text = ran.text
    got = shown(text)
    want = "\n".join("    " + line for line in expected)
    if "executable file not found" in text:
        missing = re.search(r'exec: "([^"]+)"', text)
        program = missing.group(1) if missing else "the command"
        if program == "report":
            put = venv_path_value(name)
            if put and "/app/.venv/bin" in put:
                if name != "Dockerfile":
                    fail(f"{how}: the container can't find the report command.\n{got}\nYour "
                         "ENV PATH line is already there, so /app/.venv/bin must be missing from "
                         f"the image: check the COPY --from line in {rel}. It must copy .venv to "
                         "/app/.venv: COPY --from=build /app/.venv /app/.venv", see=MULTI)
                fail(f"{how}: the container can't find the report command.\n{got}\nYour ENV PATH "
                     "line is already there, so /app/.venv/bin must be empty or missing: check "
                     f"that RUN uv sync --frozen --no-editable in {rel} comes after WORKDIR /app, "
                     "so it makes /app/.venv.", see=UV)
            if put:
                fail(f"{how}: the container can't find the report command.\n{got}\nYour ENV PATH "
                     f"line puts {put} on the PATH, but report is in /app/.venv/bin. Write "
                     f'ENV PATH="/app/.venv/bin:$PATH" in {rel}.', see=UV)
            fail(f"{how}: the container can't find the report command.\n{got}\nIt's in "
                 "/app/.venv/bin, which must be on the PATH: add "
                 f'ENV PATH="/app/.venv/bin:$PATH" to {rel}, after the uv sync line'
                 + (" (in the final stage: ENV lines don't carry over from the build stage)."
                    if name != "Dockerfile" else "."), see=UV)
        fail(f"{how}: the container can't find the program {program}.\n{got}\nCheck the "
             f"spelling of the first word of CMD in {rel}.", see=CMD_FORMS)
    if re.search(r"exec .*: no such file or directory", text):
        fail(f"{how}: the report command is there, but the Python it points at isn't.\n{got}\n"
             "A .venv only works at the path it was made at. Copy it to the same place it was "
             "built: COPY --from=build /app/.venv /app/.venv, and keep "
             'ENV PATH="/app/.venv/bin:$PATH"', see=MULTI)
    if re.search(r"No module named '?reportcard'?(\s|$)", text):
        if ".venv/bin/report" in text:
            fail(f"{how}: report crashed with ModuleNotFoundError: No module named 'reportcard'.\n"
                 "The .venv was installed editable: it only points back at the reportcard folder, "
                 "which isn't in this image. Build it with RUN uv sync --frozen --no-editable.",
                 see=UV)
        fail(f"{how}: Python can't find the reportcard package.\n{got}\n"
             "python -m reportcard looks in the folder the command runs in, the WORKDIR. Check "
             "that WORKDIR /app comes before COPY reportcard ./reportcard, so the package ends up "
             "in /app/reportcard.", see=INSTRUCTIONS)
    if "name 'os' is not defined" in text:
        fail(f"{how}: report crashed with NameError: name 'os' is not defined.\n{got}\nAdd "
             "import os at the top of work/docker/reportcard/__main__.py, next to import sys.",
             see=ENV_VARS)
    if "$SCORES_FILE" in text:
        fail(f"{how}: report was given the text $SCORES_FILE, not the file name.\n{got}\nExec form "
             'runs no shell, so nothing swaps $SCORES_FILE for its value. Write CMD ["report"]: '
             "main() reads SCORES_FILE with os.environ.", see=CMD_FORMS)
    if re.search(r"/bin/sh: \d+: \[", text):
        fail(f"{how}: the shell couldn't run your CMD.\n{got}\nIt has single quotes, so it isn't "
             "exec form: Docker ran the whole line as a shell command. Use double quotes.",
             see=CMD_FORMS)
    missing = re.search(r"error: can't find (\S+)", text)
    if missing and not missing.group(1).startswith("/data/"):
        fail(f"{how}: the program ran, but it couldn't find {missing.group(1)} in the image.\n{got}\n"
             f"Check that {rel} copies scores.csv in (COPY scores.csv .), and that the file it "
             "names (in CMD, or from Task 4 on in ENV SCORES_FILE=/app/scores.csv) is where it "
             "ended up.", see=INSTRUCTIONS)
    first = text.splitlines()[0] if text else ""
    if first.startswith("usage:") and sets_scores_file(name):
        fail(f"{how}: the report printed its usage line.\n{got}\n{rel} sets SCORES_FILE, but "
             "main() doesn't read SCORES_FILE yet: add the lines from Task 4, step 1, to "
             "work/docker/reportcard/__main__.py.", see=TASK4)
    if first.startswith("usage:"):
        fail(f"{how}: the report printed its usage line, so it was given no file.\n{got}\n"
             "Name the file in CMD (Tasks 2 and 3), or, from Task 4 on, set its default with "
             "ENV SCORES_FILE=/app/scores.csv.", see=INSTRUCTIONS)
    fail(f"{how}, I expected:\n{want}\nbut got:\n{got}", see=TASK2)


def mounted_class():
    """A folder Docker can share, with the checks' own CSV in it. Remove it when done."""
    base = work_root() / ".scenarios"
    folder = base / f"docker-check-{uuid.uuid4().hex[:8]}"
    folder.mkdir(parents=True)
    filename = f"class-{uuid.uuid4().hex[:6]}.csv"
    (folder / filename).write_text(csv_text(CLASS_C), encoding="utf-8")
    return folder, filename


def check_mounted_run(tag, name="Dockerfile"):
    """The image reads the checks' CSV from a mounted folder, chosen with -e SCORES_FILE."""
    folder, filename = mounted_class()
    try:
        how = (f"docker run --rm -v <a folder>:/data -e SCORES_FILE=/data/{filename} <your image>")
        ran = run(tag, env={"SCORES_FILE": f"/data/{filename}"}, mount=(str(folder), "/data"))
        expected = report_lines(CLASS_C)
        if ran.code == 0 and ran.lines == SAMPLE:
            fail(f"With {how}, your image printed the sample report from scores.csv, not the "
                 "report for the file SCORES_FILE names. Check that CMD names no file "
                 '(CMD ["report"]), and that main() reads SCORES_FILE (Task 4, step 1), in '
                 "the copy of reportcard in work/docker.", see=TASK4)
        if f"can't find /data/{filename}" in ran.text:
            probe = run(BASE, "ls", "/data", mount=(str(folder), "/data"))
            if filename not in probe.out:
                fail("Docker can't see the folders I share with -v here: a folder from your "
                     f"course folder ({folder}) shows up empty in the container. On a Mac or "
                     "Windows, Docker Desktop (or Colima) only shares some folders: put the "
                     "course folder in your home folder, or add its location to Docker's file "
                     "sharing settings. In a Codespace this just works.", see=VOLUMES)
            fail(f"With {how}, your image said it can't find the file, but it's there in /data.\n"
                 f"{shown(ran.text)}", see=TASK4)
        expect_output(ran, f"With {how}", expected, name)
    finally:
        shutil.rmtree(folder, ignore_errors=True)


# --- Task 4: the Python side -----------------------------------------------------------------------

def run_reportcard(args, scores_file=None):
    """Run the learner's package on the host: python -m reportcard <args>, in work/docker."""
    env = {k: v for k, v in os.environ.items() if k != "SCORES_FILE"}
    if scores_file is not None:
        env["SCORES_FILE"] = scores_file
    try:
        r = subprocess.run([sys.executable, "-m", "reportcard", *args], cwd=work_dir(), env=env,
                           stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
    except subprocess.TimeoutExpired:
        fail("python -m reportcard didn't finish within 30 seconds. Is it waiting for something?",
             see=TASK4)
    return Ran(r.returncode, r.stdout, r.stderr)


def last_error_line(text):
    lines = [line for line in text.strip().splitlines() if line.strip()]
    return lines[-1] if lines else ""


def check_crash(ran, how):
    if ran.code == 0 or "Traceback" not in ran.err:
        return
    error = last_error_line(ran.err)
    if "name 'os' is not defined" in error:
        fail(f"{how} crashed with {error.rstrip('.')}. Add import os at the top of reportcard/__main__.py, "
             "next to import sys.", see=ENV_VARS)
    if "NoneType" in error:
        fail(f"{how} crashed with {error}: SCORES_FILE isn't set, so os.environ.get() gave None, "
             "and None was used as a file name. Only use it when it's set: if scores_file: "
             "argv = [scores_file]", see=ENV_VARS)
    if error.startswith("KeyError") and "SCORES_FILE" in error:
        fail(f"{how} crashed with {error}: os.environ[\"SCORES_FILE\"] crashes when it isn't set. "
             "Use os.environ.get(\"SCORES_FILE\"), which gives None instead.", see=ENV_VARS)
    fail(f"{how} crashed:\n{shown(ran.err, 8)}\nTry it yourself, from the course folder: "
         "(cd work/docker && SCORES_FILE=data/class-b.csv python -m reportcard)", see=TASK4)
