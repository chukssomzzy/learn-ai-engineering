"""Run a ready-made image"""

import re

from _checks import BASE, NO_DOCKER, READY, RUN, TASK1, run, shown

from course.testing import expect, fail, work_dir

COMMAND = "import platform; print('Python', platform.python_version(), 'in container', platform.node())"
LINE = re.compile(r"Python (\d+)\.(\d+)\.(\d+) in container (\S+)")
CONTAINER_NAME = re.compile(r"[0-9a-f]{12}")


def test_docker_runs_the_python_image():
    """Docker works, and runs python:3.12-slim"""
    ran = run(BASE, "python", "-c", COMMAND, timeout=240, what=f"Downloading and running {BASE}")
    if ran.code != 0:
        if re.search(r"Cannot connect to the Docker daemon|daemon is not running|permission denied",
                     ran.text, re.IGNORECASE):
            fail(NO_DOCKER, see=READY)
        fail(f"Docker couldn't run {BASE}:\n{shown(ran.text)}\nIf it couldn't download the image, "
             "check that you're online, then check again.", see=RUN)
    expect(LINE.fullmatch(ran.out.strip()),
           f"I ran the Task 1 command in {BASE}, and expected a line like "
           f"'Python 3.12.16 in container 4f2a1c9d0b7e', but got:\n{shown(ran.text)}", see=RUN)


def test_runs_txt_has_two_runs():
    """runs.txt has the lines from two runs, each from a new container"""
    path = work_dir() / "runs.txt"
    expect(path.is_file(),
           "I can't find work/docker/runs.txt. Make it, and paste the two lines the Task 1 command "
           "printed into it.", see=TASK1)
    lines = [line.strip() for line in path.read_text(encoding="utf-8", errors="replace").splitlines()
             if line.strip() and not line.strip().startswith("#")]
    expect(lines,
           "work/docker/runs.txt has no lines yet (lines starting with # don't count). Run the Task 1 "
           "command twice, and paste the line each run printed, one per line.", see=TASK1)
    names = []
    for line in lines:
        if "docker run" in line or "platform.node()" in line:
            fail(f"work/docker/runs.txt has the command itself in it: {line[:60]}...\nPaste what the "
                 "command PRINTED instead: one line like 'Python 3.12.16 in container 4f2a1c9d0b7e' "
                 "per run.", see=TASK1)
        match = LINE.search(line)
        if not match:
            fail(f"This line in work/docker/runs.txt isn't what the Task 1 command prints: {line!r}\n"
                 "Each line should look like 'Python 3.12.16 in container 4f2a1c9d0b7e'. Copy the "
                 "whole line from the terminal.", see=TASK1)
        major, minor, _, name = match.groups()
        if not CONTAINER_NAME.fullmatch(name):
            fail(f"In work/docker/runs.txt, {name!r} isn't a container's name: a container calls itself "
                 "by the start of its ID, 12 letters and digits like 4f2a1c9d0b7e. Did you run the "
                 "python -c part on its own, on your own computer? Run the whole command, starting "
                 f"with docker run --rm {BASE}.", see=TASK1)
        if (major, minor) != ("3", "12"):
            fail(f"In work/docker/runs.txt, {line!r} comes from Python {major}.{minor}, but "
                 f"{BASE} has Python 3.12. Run the command exactly as shown, with {BASE}.",
                 see=TASK1)
        names.append(name)
    expect(len(names) >= 2,
           "work/docker/runs.txt has one run. Run the same command a second time, and paste that "
           "line under the first: the container's name will be different.", see=TASK1)
    expect(len(set(names)) >= 2,
           f"Every line in work/docker/runs.txt has the same container name, {names[0]}. Each "
           "docker run makes a NEW container, with a new name, so two runs never print the same "
           "one. Run the command again, and paste the line it prints.", see=TASK1)
