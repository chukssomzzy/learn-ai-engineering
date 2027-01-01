"""Grade one module: quiz first, then (only if the quiz passes) the project tests."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from course import quiz
from course.config import Module, Roots

TEST_TIMEOUT_SECONDS = 120

NOT_STARTED = "not started"
QUIZ = "quiz to finish"
PROJECT = "project to finish"
PASSED = "passed"
BROKEN = "checker error"


@dataclass
class TestResult:
    name: str
    doc: str
    passed: bool
    friendly: str | None = None
    see: str | None = None
    raw: str | None = None
    task: int = 1
    task_title: str = "Project"
    optional: bool = False


@dataclass
class TaskResult:
    number: int
    title: str
    optional: bool
    checks: list[TestResult]

    @property
    def passed(self) -> bool:
        return all(c.passed for c in self.checks)


def group_tasks(tests: list[TestResult]) -> list[TaskResult]:
    tasks: dict[int, TaskResult] = {}
    for t in tests:
        task = tasks.setdefault(t.task, TaskResult(t.task, t.task_title, t.optional, []))
        task.checks.append(t)
    return [tasks[n] for n in sorted(tasks)]


@dataclass
class ModuleResult:
    module: Module
    status: str
    quiz: quiz.QuizResult | None = None
    tests: list[TestResult] = field(default_factory=list)
    message: str | None = None
    raw_output: str = ""

    @property
    def passed(self) -> bool:
        return self.status == PASSED

    @property
    def tasks(self) -> list[TaskResult]:
        return group_tasks(self.tests)

    def to_json(self) -> dict:
        tasks = self.tasks
        optional = [t for t in tasks if t.optional]
        return {
            "slug": self.module.slug,
            "title": self.module.title,
            "track": self.module.track,
            "optional_module": self.module.optional,
            "status": self.status,
            "passed": self.passed,
            "quiz": None
            if self.quiz is None
            else {
                "passed": self.quiz.passed,
                "correct": sum(q.correct for q in self.quiz.questions),
                "total": len(self.quiz.questions),
                "required": self.quiz.required,
                "areas": None if self.quiz.areas is None
                else {a: list(v) for a, v in self.quiz.areas.items()},
            },
            "tests": {"passed": sum(t.passed for t in self.tests), "total": len(self.tests)},
            "tasks": [
                {"number": t.number, "title": t.title, "optional": t.optional, "passed": t.passed}
                for t in tasks
            ],
            "optional": {"done": sum(t.passed for t in optional), "total": len(optional)},
        }


def is_started(roots: Roots, slug: str) -> bool:
    return roots.work_dir(slug).is_dir()


def grade_module(roots: Roots, module: Module) -> ModuleResult:
    if not is_started(roots, module.slug):
        return ModuleResult(module, NOT_STARTED)

    quiz_result = quiz.grade(roots.module_dir(module.slug), roots.work_dir(module.slug))
    if not quiz_result.passed:
        return ModuleResult(module, QUIZ, quiz=quiz_result)

    tests_dir = roots.module_dir(module.slug) / "tests"
    if not tests_dir.is_dir():
        return ModuleResult(module, PASSED, quiz=quiz_result)

    tests, raw, error = run_tests(roots, module.slug, tests_dir, module.check_timeout)
    if error:
        return ModuleResult(module, BROKEN, quiz=quiz_result, message=error, raw_output=raw)
    required = [t for t in tests if not t.optional]
    status = PASSED if required and all(t.passed for t in required) else PROJECT
    return ModuleResult(module, status, quiz=quiz_result, tests=tests, raw_output=raw)


def run_tests(
    roots: Roots, slug: str, tests_dir: Path, timeout: int = TEST_TIMEOUT_SECONDS
) -> tuple[list[TestResult], str, str | None]:
    """Run a module's pytest suite in a subprocess and read back its JSON report."""
    with tempfile.TemporaryDirectory() as tmp:
        results_file = Path(tmp) / "results.json"
        env = os.environ.copy()
        # The course root's copy of the `course` package wins over any installed
        # one, so in CI the trusted upstream helpers are used.
        env["PYTHONPATH"] = os.pathsep.join(
            p for p in [str(roots.course / "src"), env.get("PYTHONPATH", "")] if p
        )
        env.update(
            COURSE_ROOT=str(roots.course),
            COURSE_WORK_ROOT=str(roots.work),
            COURSE_WORK_DIR=str(roots.work_dir(slug)),
            COURSE_MODULE_DIR=str(roots.module_dir(slug)),
            COURSE_RESULTS_FILE=str(results_file),
            PYTHONDONTWRITEBYTECODE="1",
        )
        cmd = [
            sys.executable, "-m", "pytest", str(tests_dir),
            "-p", "course.pytest_plugin",
            "-p", "no:cacheprovider",
            "--rootdir", str(tests_dir),
            "-q", "--no-header", "-rN",
            # Short tracebacks name the failing lines but never print a frame's arguments: a long
            # one prints os.environ in full (every API key) when code reads a variable that's
            # missing with os.environ[...], and a learner's `--verbose` output would show it.
            "--tb=short",
        ]
        try:
            proc = subprocess.run(
                cmd, env=env, cwd=tmp, capture_output=True, text=True, timeout=timeout
            )
        except subprocess.TimeoutExpired:
            return [], "", (
                f"The tests took longer than {timeout} seconds and were stopped. "
                "Is there a loop in your code that never ends?"
            )
        raw = proc.stdout + proc.stderr
        if not results_file.exists():
            return [], raw, "The tests couldn't run at all. Run again with --verbose to see why."
        data = json.loads(results_file.read_text())

    tests = [
        TestResult(
            name=t["name"],
            doc=t["doc"],
            passed=t["outcome"] in ("passed", "skipped"),
            friendly=t["friendly"],
            see=t["see"],
            raw=t["raw"],
            task=t.get("task", 1),
            task_title=t.get("task_title", "Project"),
            optional=t.get("optional", False),
        )
        for t in data["tests"]
    ]
    return tests, raw, None
