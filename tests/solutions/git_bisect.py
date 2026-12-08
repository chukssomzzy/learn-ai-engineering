"""Reference solution for git-bisect: find the commit that broke grade(), then fix it.

Every bisect really runs. By hand, the tests run at each step and the answer is
typed as `git bisect good/bad/skip`; `git bisect run` gets this Python's pytest
(a learner's copy in the tests has no venv for `uv run`).
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

from helpers import git

PYTEST = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "test_report.py"]
RUN_CMD = "git bisect run uv run pytest -q test_report.py"  # what a learner types and writes down

CHECK_PY = '''\
"""Tell git bisect run about one commit: 0 = good, 1 = bad, 125 = can't test it."""

import subprocess
import sys

result = subprocess.run([sys.executable, "-m", "pytest", "-q", "test_report.py"])
if result.returncode == 0:
    sys.exit(0)    # every test passed: good
if result.returncode == 1:
    sys.exit(1)    # a test failed: bad
sys.exit(125)      # pytest couldn't run the tests at all: skip this commit
'''


def scenario(learner: Path) -> Path:
    return learner / ".scenarios/git-bisect"


def tests_exit_code(repo: Path) -> int:
    return subprocess.run(PYTEST, cwd=repo, capture_output=True).returncode


# Git 2.56 put quotes round the term: "is the first 'bad' commit". Older Git: "is the first bad commit".
FIRST_BAD_LINE = re.compile(r"\b([0-9a-f]{40}) is the first '?bad'? commit")


def first_bad(output: str) -> str:
    return FIRST_BAD_LINE.search(output).group(1)


def bisect_by_hand(repo: Path, good: str = "v1.0") -> tuple[str, str]:
    """Answer every step from the tests' exit code. Returns (first bad hash, bisect log); bisect is reset."""
    git(repo, "bisect", "start")
    git(repo, "bisect", "bad")
    out = git(repo, "bisect", "good", good)
    for _ in range(50):  # far more steps than this repo needs: fail, don't spin, if Git's wording changes
        if FIRST_BAD_LINE.search(out):
            break
        code = tests_exit_code(repo)
        answer = "good" if code == 0 else "bad" if code == 1 else "skip"
        out = git(repo, "bisect", answer)
    else:
        raise AssertionError(f"bisect never named a first bad commit:\n{out}")
    log = git(repo, "bisect", "log")
    git(repo, "bisect", "reset")
    return first_bad(out), log


def bisect_run(repo: Path, command: list[str], good: str = "v1.0") -> tuple[str, str]:
    """`git bisect run` with `command`. Returns (its output, bisect log); bisect is reset."""
    git(repo, "bisect", "start", "main", good)
    out = git(repo, "bisect", "run", *command)
    log = git(repo, "bisect", "log")
    git(repo, "bisect", "reset")
    return out, log


def find_by_hand(learner: Path) -> str:
    """Task 1: bisect by hand, the first bad commit's short hash in bad_commit.txt."""
    sha, _ = bisect_by_hand(scenario(learner))
    (learner / "work/git-bisect/bad_commit.txt").write_text(sha[:7] + "\n")
    return sha


def automate(learner: Path) -> str:
    """Task 2: bisect run, the command and its answer line in bisect_run.txt."""
    out, _ = bisect_run(scenario(learner), PYTEST)
    sha = first_bad(out)
    (learner / "work/git-bisect/bisect_run.txt").write_text(f"{RUN_CMD}\n{sha} is the first bad commit\n")
    return sha


def fix(learner: Path, sha: str, branch: str = "fix-grade") -> None:
    """Task 3's fix: `>` back to `>=` on a branch from main, the bad commit named in the message."""
    repo = scenario(learner)
    git(repo, "switch", "-q", "-c", branch, "main")
    report = repo / "report.py"
    report.write_text(report.read_text().replace("if score > lowest:", "if score >= lowest:"))
    assert tests_exit_code(repo) == 0
    git(repo, "commit", "-q", "-am", f"Fix grade() at the band edges, broken in {sha[:7]}")
    git(repo, "switch", "-q", "main")


def bundle(learner: Path) -> None:
    git(scenario(learner), "bundle", "create", "-q", "../../work/git-bisect/answer.bundle", "--all")


def solve(learner: Path) -> None:
    """Tasks 1 to 3 (the required ones)."""
    sha = find_by_hand(learner)
    assert automate(learner) == sha
    fix(learner, sha)
    bundle(learner)


def skip_untestable(learner: Path) -> None:
    """Optional Task 4: bisect from v0.1 with a check script that exits 125, save the log."""
    work = learner / "work/git-bisect"
    (work / "check.py").write_text(CHECK_PY)
    _, log = bisect_run(scenario(learner), [sys.executable, "../../work/git-bisect/check.py"], good="v0.1")
    (work / "skip_log.txt").write_text(log)
