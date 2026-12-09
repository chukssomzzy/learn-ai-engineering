"""Helpers for the optional Task 9: containerise studytrack (not a test file itself).

The Dockerfile is read first (fast, and it explains most mistakes). Then it's built once and
run for real, with a folder of the checks' own mounted at /data:

- No Dockerfile: fail at once, before Docker is even asked, so a learner who skips this task
  waits for nothing. Docker missing or not running: one message, NO_DOCKER. Never skip: a
  skipped check counts as passed.
- Every docker command has a timeout and stdin=DEVNULL, and all of them share one budget.
- The image is built under a unique tag; conftest.py removes it when the check run ends.
  Containers run with --rm and a unique name, and are removed again in a `finally`.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

from course.testing import FriendlyFailure, fail, work_dir, work_root

BASE = "python:3.12-slim"
PREFIX = "course-studytrack-check-"
REL = "work/python-capstone/Dockerfile"
BUDGET_SECONDS = 480

DOCKER = "lesson.md#recap-a-container-with-a-volume"
TASK9 = "lesson.md#task-9-containerise-it"

NO_DOCKER = (
    "I can't reach Docker, so I can't build or run your image. `docker info` must work first.\n"
    "- In a Codespace: run `uv run course upgrade`, then open the Command Palette (Ctrl+Shift+P, "
    "or Cmd+Shift+P on a Mac) and choose \"Codespaces: Rebuild Container\". Your files stay.\n"
    "- On your own computer: start Docker Desktop (or Docker Engine), and wait until `docker info` "
    "works in the terminal.\n"
    "This task is optional: the capstone is complete without it.")

_start = time.monotonic()
_state: dict = {}
CREATED: list[str] = []

# What the checks log through the image, and the report it must print afterwards.
LOGS = [["log", "Python", "30", "--day", "2026-03-02"], ["log", "Git", "15", "--day", "2026-03-03"]]
REPORT = ["Python  30 min", "Git     15 min", "Total   45 min"]


# --------------------------------------------------------------------------- the Dockerfile


@dataclass
class Line:
    keyword: str
    args: str
    line: int

    def show(self) -> str:
        return f"{self.keyword} {self.args}".strip()

    def exec_form(self):
        text = self.args.strip()
        if not text.startswith("["):
            return None
        try:
            value = json.loads(text)
        except ValueError:
            return "broken"
        return value if isinstance(value, list) and all(isinstance(v, str) for v in value) else "broken"


def parse(text: str) -> list[Line]:
    lines, buffer, start = [], "", 0
    for number, raw in enumerate(text.splitlines(), start=1):
        s = raw.strip()
        if not buffer and (not s or s.startswith("#")):
            continue
        if not buffer:
            start = number
        if s.endswith("\\"):
            buffer += s[:-1].rstrip() + " "
            continue
        buffer += s
        keyword, _, args = buffer.strip().partition(" ")
        lines.append(Line(keyword.upper(), args.strip(), start))
        buffer = ""
    if buffer.strip():
        keyword, _, args = buffer.strip().partition(" ")
        lines.append(Line(keyword.upper(), args.strip(), start))
    return lines


def copy_sources(step: Line) -> tuple[list[str], str]:
    form = step.exec_form()
    words = form if isinstance(form, list) else [w for w in step.args.split() if not w.startswith("--")]
    return [w.rstrip("/").removeprefix("./") for w in words[:-1]], (words[-1] if words else "")


def env_values(step: Line) -> dict[str, str]:
    words = step.args.split()
    if words and "=" not in words[0]:
        return {words[0]: " ".join(words[1:]).strip("\"'")}
    return {k: v.strip("\"'") for k, v in re.findall(r'(\S+?)=("[^"]*"|\'[^\']*\'|\S*)', step.args)}


def read_dockerfile() -> list[Line]:
    path = work_dir() / "Dockerfile"
    if not path.is_file():
        near = [p.name for p in work_dir().iterdir() if p.is_file() and p.name != "Dockerfile"
                and p.name.lower().startswith("dockerfile")] if work_dir().is_dir() else []
        if near:
            fail(f"I can't find {REL}, but there's {near[0]}. Rename it to exactly Dockerfile "
                 "(capital D, nothing after it).", see=TASK9)
        if (work_root() / "Dockerfile").is_file():
            fail(f"There's a Dockerfile at the top of the course, but studytrack's goes in its own "
                 f"folder: {REL}, next to pyproject.toml.", see=TASK9)
        fail(f"There's no {REL} yet. This task is optional: make it as Task 9 shows, or skip it. "
             "The capstone is complete without it.", see=TASK9)
    steps = parse(path.read_text(encoding="utf-8", errors="replace"))
    if not steps:
        fail(f"{REL} is empty. Task 9 shows what goes in it.", see=TASK9)
    return steps


def dockerfile_problem(text: str) -> str | None:
    """The first problem in a Dockerfile's text that a build wouldn't explain well, or None."""
    steps = parse(text)
    if not steps or steps[0].keyword != "FROM":
        return f"{REL} must start with FROM: put FROM {BASE} on the first line."
    image = next((w for w in steps[0].args.split() if not w.startswith("--")), "")
    if image != BASE:
        return (f"Line {steps[0].line} of {REL} says FROM {image}. Use the same pinned, slim base "
                f"image as the Docker module: FROM {BASE}")
    if not any(s.keyword == "WORKDIR" for s in steps):
        return f"{REL} has no WORKDIR. Put WORKDIR /app after FROM."
    copies = [(s, *copy_sources(s)) for s in steps if s.keyword in ("COPY", "ADD")]
    for s, sources, _ in copies:
        if any(src in (".", "", "*") for src in sources):
            return (f"Line {s.line} of {REL}, `{s.show()}`, copies the whole folder: your tests, "
                    "your own study.db, .venv... Copy only what the image needs, by name: "
                    "COPY pyproject.toml uv.lock ./ then COPY studytrack ./studytrack")
        if any(src.endswith(".db") for src in sources):
            return (f"Line {s.line} of {REL}, `{s.show()}`, copies a database into the image. The "
                    "sessions live in /data, mounted with -v when the container runs: never in "
                    "the image. Remove that line.")
    installs = [s for s in steps if s.keyword == "RUN" and re.search(r"\bpip3?\s+install\b.*\buv\b", s.args)]
    syncs = [s for s in steps if s.keyword == "RUN" and re.search(r"\buv\s+sync\b", s.args)]
    if not installs:
        return f"{REL} doesn't install uv. Add RUN pip install --no-cache-dir uv==0.9.27 after FROM."
    if not syncs:
        return (f"{REL} doesn't install studytrack. After copying pyproject.toml, uv.lock and the "
                "studytrack folder in, add RUN uv sync --frozen --no-editable --no-dev")
    sync = syncs[0]
    for needed in ("pyproject.toml", "uv.lock", "studytrack"):
        if not any(needed in sources and s.line < sync.line for s, sources, _ in copies):
            return (f"{REL} doesn't copy {needed} in before `{sync.show()}` (line {sync.line}): uv "
                    f"needs it there. Copy it in above that line.")
    if not any(s.keyword == "ENV" and ".venv/bin" in env_values(s).get("PATH", "") for s in steps):
        return (f"{REL} installs study into /app/.venv/bin, but that folder isn't on the PATH. Add "
                'after the uv sync line: ENV PATH="/app/.venv/bin:$PATH"')
    db = next((env_values(s)["STUDY_DB"] for s in steps if s.keyword == "ENV"
               and "STUDY_DB" in env_values(s)), None)
    if db is None:
        return (f"{REL} doesn't set STUDY_DB, so study saves to study.db in /app, inside the "
                "container, and it's thrown away with it. Point it into the mounted folder: "
                "ENV STUDY_DB=/data/study.db")
    if not db.startswith("/data/") or db == "/data/":
        return (f"In {REL}, STUDY_DB is {db}. The sessions must live in the folder you mount, "
                "/data, as a file: ENV STUDY_DB=/data/study.db")
    entry = next((s for s in reversed(steps) if s.keyword == "ENTRYPOINT"), None)
    cmd = next((s for s in reversed(steps) if s.keyword == "CMD"), None)
    if entry is None:
        if cmd is not None and isinstance(cmd.exec_form(), list) and cmd.exec_form()[:1] == ["study"]:
            return (f"{REL} runs study with CMD. Anything you type after the image's name replaces "
                    "CMD, so `docker run ... studytrack report` would run `report`, not "
                    "`study report`. Use ENTRYPOINT, which stays: ENTRYPOINT [\"study\"]")
        return f"{REL} doesn't say what to run. End it with ENTRYPOINT [\"study\"]"
    form = entry.exec_form()
    if form is None:
        return (f"Line {entry.line} of {REL}, `{entry.show()}`, is in shell form, which ignores "
                "the words after the image's name. Write it in exec form: ENTRYPOINT [\"study\"]")
    if form == "broken":
        return (f"Line {entry.line} of {REL}, `{entry.show()}`, isn't a valid list: exec form needs "
                "double quotes. Write ENTRYPOINT [\"study\"]")
    if form != ["study"]:
        return (f"Line {entry.line} of {REL} is `{entry.show()}`. The words after the image's name "
                "are added to it, so it must be just the command: ENTRYPOINT [\"study\"]")
    return None


def check_dockerfile() -> None:
    steps = read_dockerfile()
    problem = dockerfile_problem("\n".join(f"{s.keyword} {s.args}" for s in steps))
    if problem:
        fail(problem, see=TASK9 if "STUDY_DB" in problem or "ENTRYPOINT" in problem else DOCKER)


# --------------------------------------------------------------------------- running docker


def remaining() -> float:
    return BUDGET_SECONDS - (time.monotonic() - _start)


def docker(*args: str, timeout: int = 60, what: str = "Docker") -> subprocess.CompletedProcess:
    left = remaining()
    if left < 5:
        fail(f"{what} took too long, so I stopped. Check that `docker info` answers quickly and "
             "that you're online, then check again.", see=DOCKER)
    try:
        return subprocess.run(["docker", *args], stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, timeout=min(timeout, left))
    except FileNotFoundError:
        fail(NO_DOCKER, see=DOCKER)
    except subprocess.TimeoutExpired:
        fail(f"{what} took too long, so I stopped it. Docker may still be downloading something: "
             "check that you're online, then check again.", see=DOCKER)


def quietly(*args: str, timeout: int = 30) -> None:
    try:
        subprocess.run(["docker", *args], stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        pass


def require_docker() -> None:
    if "ready" not in _state:
        try:
            r = subprocess.run(["docker", "info", "--format", "{{.ServerVersion}}"],
                               stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20)
            _state["ready"] = r.returncode == 0 and r.stdout.strip() != ""
        except (OSError, subprocess.SubprocessError):
            _state["ready"] = False
    if not _state["ready"]:
        fail(NO_DOCKER, see=DOCKER)


def cleanup() -> None:
    while CREATED:
        quietly("rmi", "-f", CREATED.pop(), timeout=60)


def label() -> str:
    owner = hashlib.sha1(str(work_dir().resolve()).encode()).hexdigest()[:12]
    return f"course-studytrack-check={owner}"


def excerpt(output: str) -> str:
    lines = [ln for ln in output.splitlines() if ln.strip() and "View build details" not in ln]
    at = next((i for i, ln in enumerate(lines) if re.match(r"#\d+ ERROR|ERROR", ln)), None)
    part = lines[max(0, at - 3):at + 8] if at is not None else lines[-14:]
    return "\n".join("    " + ln for ln in part)


def image() -> str:
    """Build work/python-capstone/Dockerfile once per check run; give back its tag."""
    check_dockerfile()
    cached = _state.get("image")
    if isinstance(cached, FriendlyFailure):
        raise cached
    if cached:
        return cached
    require_docker()
    tag = PREFIX + uuid.uuid4().hex[:12]
    CREATED.append(tag)
    r = docker("build", "-t", tag, "--label", label(), str(work_dir()), timeout=300,
               what="Building your image")
    if r.returncode != 0:
        out = r.stdout + r.stderr
        try:
            if "Unable to find lockfile" in out or "uv.lock" in out and "not found" in out:
                fail(f"docker build failed: uv.lock isn't there. Make it with (cd work/python-capstone "
                     f"&& uv lock), Task 8, and copy it in before uv sync.\nDocker said:\n{excerpt(out)}",
                     see=DOCKER)
            if re.search(r"lock ?file .* needs to be updated|--locked|--frozen", out) and "error" in out.lower():
                fail("docker build failed: uv.lock is out of date with pyproject.toml. Run (cd "
                     f"work/python-capstone && uv lock), then check again.\nDocker said:\n{excerpt(out)}",
                     see=DOCKER)
            if re.search(r"Temporary failure in name resolution|Network is unreachable|dns error|Failed to fetch", out):
                fail("docker build failed: a step couldn't download what it needs. The build needs "
                     f"the internet: check you're online, then check again.\nDocker said:\n{excerpt(out)}",
                     see=DOCKER)
            fail(f"docker build failed for {REL}. Read Docker's output from the ERROR line, like a "
                 f"traceback.\nDocker said:\n{excerpt(out)}", see=DOCKER)
        except FriendlyFailure as failure:
            _state["image"] = failure
            raise
    _state["image"] = tag
    return tag


@dataclass
class Ran:
    code: int
    out: str
    err: str

    @property
    def lines(self) -> list[str]:
        return [ln.rstrip() for ln in self.out.splitlines() if ln.strip()]

    def shown(self) -> str:
        text = (self.out + self.err).strip().splitlines()[-12:]
        return "\n".join("    " + ln for ln in text) or "    (nothing)"


def run(tag: str, args: list[str], folder: Path) -> Ran:
    name = PREFIX + uuid.uuid4().hex[:12]
    try:
        r = docker("run", "--rm", "--name", name, "--label", label(), "-v", f"{folder}:/data", tag,
                   *args, timeout=90, what="Running your image")
    finally:
        quietly("rm", "-f", name)
    return Ran(r.returncode, r.stdout, r.stderr)


def data_folder() -> Path:
    """A folder Docker can share (under the course folder, like the Docker module's)."""
    folder = work_root() / ".scenarios" / f"studytrack-check-{uuid.uuid4().hex[:8]}"
    folder.mkdir(parents=True)
    return folder


def check_sessions_survive() -> None:
    tag = image()
    folder = data_folder()
    try:
        how = "docker run --rm -v <a folder>:/data <your image>"
        for args in LOGS:
            r = run(tag, args, folder)
            if r.code != 0:
                if "executable file not found" in r.err:
                    fail(f"{how} {' '.join(args)}: the container can't find the study command.\n"
                         f"{r.shown()}\nIt's in /app/.venv/bin: check ENV PATH=\"/app/.venv/bin:$PATH\" "
                         "and that uv sync runs after WORKDIR /app.", see=DOCKER)
                if "unable to open database" in r.out + r.err:
                    fail(f"{how} {' '.join(args)}: SQLite can't open the database.\n{r.shown()}\n"
                         "Check that STUDY_DB points to a file in /data: ENV STUDY_DB=/data/study.db",
                         see=TASK9)
                fail(f"{how} {' '.join(args)} failed:\n{r.shown()}", see=TASK9)
        dbs = [p.name for p in folder.iterdir()]
        if not dbs:
            probe = docker("run", "--rm", "-v", f"{folder}:/data", BASE, "sh", "-c",
                           "touch /data/probe && ls /data", what="Checking the mounted folder")
            if "probe" not in probe.stdout or not (folder / "probe").exists():
                fail("Docker can't see the folders I share with -v here: a folder from your course "
                     f"folder ({folder}) doesn't reach the container. On a Mac, Docker Desktop or "
                     "Colima only shares some folders: keep the course folder in your home folder. "
                     "In a Codespace this just works.", see=DOCKER)
            fail(f"After `{how} log Python 30 ...`, the mounted folder is still empty: the session "
                 "was saved inside the container, and thrown away with it. Set ENV "
                 "STUDY_DB=/data/study.db in the Dockerfile.", see=TASK9)
        r = run(tag, ["report"], folder)
        if r.code != 0 or r.lines != REPORT:
            hint = ""
            if r.lines == ["No sessions yet."]:
                hint = ("\nThe sessions were saved somewhere the second container can't see: check "
                        "that STUDY_DB is /data/study.db.")
            elif r.lines and r.lines[0].startswith("Git"):
                hint = "\nOnly the last session is there: each run started a fresh database."
            fail(f"After logging two sessions with two `docker run`s, `{how} report` printed:\n"
                 f"{r.shown()}\nbut it should print:\n" + "\n".join("    " + ln for ln in REPORT)
                 + hint, see=TASK9)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
