"""Reference solution for docker: the reportcard package in an image, built in 5 tasks.

The project is a set of files that later tasks change (the Dockerfile grows in Tasks 2-4).
So the reference is a list of stages: `stage(learner, n)` leaves work/docker exactly as a
learner has it after finishing Task n. Module tests then change single files on top of a
stage with `write(learner, {path: text})` and `remove(learner, path)`.
"""

import subprocess
from pathlib import Path

from helpers import ROOT

WORK = "work/docker"
STARTER = ROOT / "modules/docker/starter"
TASK1_COMMAND = ("import platform; print('Python', platform.python_version(), 'in container', "
                 "platform.node())")

DOCKERFILE_TASK2 = '''FROM python:3.12-slim
WORKDIR /app
COPY reportcard ./reportcard
COPY scores.csv .
CMD ["python", "-m", "reportcard", "scores.csv"]
'''

DOCKERFILE_TASK3 = '''FROM python:3.12-slim
RUN pip install --no-cache-dir uv==0.9.27
WORKDIR /app
COPY pyproject.toml uv.lock ./
COPY reportcard ./reportcard
RUN uv sync --frozen --no-editable
ENV PATH="/app/.venv/bin:$PATH"
COPY scores.csv .
CMD ["report", "scores.csv"]
'''

DOCKERFILE = DOCKERFILE_TASK3.replace('CMD ["report", "scores.csv"]\n',
                                      'ENV SCORES_FILE=/app/scores.csv\nCMD ["report"]\n')

DOCKERIGNORE_TASK2 = ".venv\n**/__pycache__\n"
DOCKERIGNORE = DOCKERIGNORE_TASK2 + "data\n"

SMALL = '''FROM python:3.12-slim AS build
RUN pip install --no-cache-dir uv==0.9.27
WORKDIR /app
COPY pyproject.toml uv.lock ./
COPY reportcard ./reportcard
RUN uv sync --frozen --no-editable

FROM python:3.12-slim
WORKDIR /app
COPY --from=build /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH"
ENV SCORES_FILE=/app/scores.csv
COPY scores.csv .
CMD ["report"]
'''

MAIN_START = (STARTER / "reportcard/__main__.py").read_text()
MAIN = (MAIN_START
        .replace("import csv\nimport sys\n", "import csv\nimport os\nimport sys\n")
        .replace("        argv = sys.argv[1:]\n    if not argv:\n",
                 "        argv = sys.argv[1:]\n"
                 "    if not argv:\n"
                 "        scores_file = os.environ.get(\"SCORES_FILE\")\n"
                 "        if scores_file:\n"
                 "            argv = [scores_file]\n"
                 "    if not argv:\n"))
assert MAIN != MAIN_START and "os.environ.get" in MAIN


def runs_txt() -> str:
    """Task 1, done for real: the command run twice, each line pasted under the comment."""
    lines = []
    for _ in range(2):
        r = subprocess.run(["docker", "run", "--rm", "python:3.12-slim", "python", "-c", TASK1_COMMAND],
                           stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=300, check=True)
        lines.append(r.stdout.strip())
    return (STARTER / "runs.txt").read_text() + "\n".join(lines) + "\n"


def fake_runs_txt() -> str:
    """Task 1's lines, for tests that must work with no Docker at all."""
    return ((STARTER / "runs.txt").read_text() + "Python 3.12.16 in container 0123456789ab\n"
            "Python 3.12.16 in container ba9876543210\n")


# (files written, files removed) by each task, in order. A callable is run when the stage is.
STAGES = {
    1: ({"runs.txt": runs_txt}, []),
    2: ({"Dockerfile": DOCKERFILE_TASK2, ".dockerignore": DOCKERIGNORE_TASK2}, []),
    3: ({"Dockerfile": DOCKERFILE_TASK3}, []),
    4: ({"Dockerfile": DOCKERFILE, ".dockerignore": DOCKERIGNORE, "reportcard/__main__.py": MAIN}, []),
    5: ({"Dockerfile.small": SMALL}, []),
}


def work(learner: Path) -> Path:
    return learner / WORK


def write(learner: Path, files: dict) -> None:
    for rel, text in files.items():
        path = work(learner) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text() if callable(text) else text)


def remove(learner: Path, *rels: str) -> None:
    for rel in rels:
        (work(learner) / rel).unlink(missing_ok=True)


def stage(learner: Path, n: int, docker: bool = True) -> None:
    """Leave work/docker as it is after finishing Task n. docker=False fakes Task 1's runs."""
    for task in range(1, n + 1):
        files, gone = STAGES[task]
        if not docker and task == 1:
            files = {"runs.txt": fake_runs_txt}
        write(learner, files)
        remove(learner, *gone)


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    stage(learner, 5)


def solve_required(learner: Path) -> None:
    """Only the required tasks."""
    stage(learner, 4)


def break_it(learner: Path) -> None:
    """A wrong solution: CMD in shell form."""
    solve(learner)
    write(learner, {"Dockerfile": DOCKERFILE.replace('CMD ["report"]', "CMD report")})
