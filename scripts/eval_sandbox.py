"""Build sandboxes for evaluating a module (used by .claude/workflows/evaluate-module.js).

    uv run python scripts/eval_sandbox.py blind <dest>   # learner copy with no tests/answers
    uv run python scripts/eval_sandbox.py full  <dest>   # complete copy, for test-robustness work

Blind layout:
    <dest>/learner/      what a beginner has: lessons, starters, quiz prompts. No tests,
                         no answer hashes, no platform tests (they contain solutions).
                         Fresh git history and a local bare `origin`, so `git push` works.
    <dest>/.grader/      the complete course. `course.toml` in learner/ points at it via
                         `course_root`, so `uv run course check` grades for real.
    <dest>/origin.git    stand-in for GitHub.

Prints the created paths as JSON.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
ALWAYS_SKIP = shutil.ignore_patterns(
    ".git", ".venv", "__pycache__", ".pytest_cache", ".scenarios", "evaluations", "answers.local.toml"
)
LEARNER_SKIP = {"tests", "scripts", ".claude", "docs"}  # authoring material a learner never needs


def git(cwd: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=Learner", "-c", "user.email=learner@example.com", *args],
        cwd=cwd, check=True, capture_output=True,
    )


def fresh_work(root: Path) -> None:
    shutil.rmtree(root / "work", ignore_errors=True)
    (root / "work").mkdir()
    shutil.copy2(REPO / "work" / "README.md", root / "work" / "README.md")


def init_repo_with_origin(root: Path, origin: Path) -> None:
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.name", "Learner")
    git(root, "config", "user.email", "learner@example.com")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "Initial commit")
    git(origin.parent, "init", "-q", "--bare", "-b", "main", str(origin))
    git(root, "remote", "add", "origin", str(origin))
    git(root, "push", "-q", "-u", "origin", "main")


def set_toml(root: Path, key: str, value: str) -> None:
    sys.path.insert(0, str(REPO / "src"))
    from course.config import set_setting

    set_setting(root, key, value)


def blind(dest: Path) -> dict:
    grader, learner, origin = dest / ".grader", dest / "learner", dest / "origin.git"
    shutil.copytree(REPO, grader, ignore=ALWAYS_SKIP)
    shutil.copytree(REPO, learner, ignore=ALWAYS_SKIP)
    for name in LEARNER_SKIP:
        shutil.rmtree(learner / name, ignore_errors=True)
    fresh_work(learner)
    for module in (learner / "modules").iterdir():
        shutil.rmtree(module / "tests", ignore_errors=True)
        quiz = module / "quiz.yaml"
        if quiz.exists():
            data = yaml.safe_load(quiz.read_text())
            for q in data.get("questions", []):
                q.pop("answers", None)
                q.pop("salt", None)
            quiz.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=100))
    set_toml(learner, "version", "unreleased")
    set_toml(learner, "course_root", str(grader))
    init_repo_with_origin(learner, origin)
    # A resumed workflow can re-run the learner while reusing this setup step, so the
    # learner starts by running this: it throws away whatever an earlier learner did.
    (dest / "reset.sh").write_text(
        f'cd "{REPO}" && uv run python scripts/eval_sandbox.py --fresh blind "{dest}" > /dev/null && echo "clean copy ready"\n'
    )
    return {"mode": "blind", "learner": str(learner), "grader": str(grader), "origin": str(origin)}


def full(dest: Path) -> dict:
    copy, origin = dest / "full", dest / "origin.git"
    shutil.copytree(REPO, copy, ignore=ALWAYS_SKIP)
    fresh_work(copy)
    set_toml(copy, "version", "unreleased")
    init_repo_with_origin(copy, origin)
    return {"mode": "full", "copy": str(copy), "origin": str(origin)}


def main() -> None:
    args = sys.argv[1:]
    fresh = "--fresh" in args
    if fresh:
        args.remove("--fresh")
    mode, dest = args[0], Path(args[1]).resolve()
    if fresh and dest.exists():
        shutil.rmtree(dest)
    if dest.exists() and any(dest.iterdir()):
        raise SystemExit(f"{dest} already exists and isn't empty")
    dest.mkdir(parents=True, exist_ok=True)
    print(json.dumps(blind(dest) if mode == "blind" else full(dest)))


if __name__ == "__main__":
    main()
