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

    def to_json(self) -> dict:
        return {
            "slug": self.module.slug,
            "title": self.module.title,
            "status": self.status,
            "passed": self.passed,
            "quiz": None
            if self.quiz is None
            else {
                "passed": self.quiz.passed,
                "correct": sum(q.correct for q in self.quiz.questions),
                "total": len(self.quiz.questions),
            },
            "tests": {"passed": sum(t.passed for t in self.tests), "total": len(self.tests)},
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

    tests, raw, error = run_tests(roots, module.slug, tests_dir)
    if error:
        return ModuleResult(module, BROKEN, quiz=quiz_result, message=error, raw_output=raw)
    status = PASSED if tests and all(t.passed for t in tests) else PROJECT
    return ModuleResult(module, status, quiz=quiz_result, tests=tests, raw_output=raw)


def run_tests(roots: Roots, slug: str, tests_dir: Path) -> tuple[list[TestResult], str, str | None]:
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
        ]
        try:
            proc = subprocess.run(
                cmd, env=env, cwd=tmp, capture_output=True, text=True, timeout=TEST_TIMEOUT_SECONDS
            )
        except subprocess.TimeoutExpired:
            return [], "", (
                f"The tests took longer than {TEST_TIMEOUT_SECONDS} seconds and were stopped. "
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
        )
        for t in data["tests"]
    ]
    return tests, raw, None
