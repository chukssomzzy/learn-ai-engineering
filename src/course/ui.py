"""Terminal output: small, colourful, beginner-readable."""

from __future__ import annotations

import os
import sys

from course import grading
from course.grading import ModuleResult

_COLOR = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None


def _c(code: str, text: str) -> str:
    return f"\033[{code}m{text}\033[0m" if _COLOR else text


def green(t: str) -> str:
    return _c("32", t)


def red(t: str) -> str:
    return _c("31", t)


def yellow(t: str) -> str:
    return _c("33", t)


def dim(t: str) -> str:
    return _c("2", t)


def bold(t: str) -> str:
    return _c("1", t)


ICONS = {
    grading.PASSED: "✅",
    grading.QUIZ: "📝",
    grading.PROJECT: "🔧",
    grading.NOT_STARTED: "⬜",
    grading.BROKEN: "⚠️ ",
}


def lesson_link(slug: str, see: str | None) -> str:
    return f"modules/{slug}/{see}" if see else ""


def print_result(result: ModuleResult, verbose: bool = False) -> None:
    m = result.module
    print()
    print(bold(f"{m.title}  ({m.slug})"))

    if result.status == grading.NOT_STARTED:
        print(f"  Not started. Begin with:  uv run course start {m.slug}")
        return

    q = result.quiz
    if q is not None:
        if q.error:
            print(red(f"  📝 Quiz: {q.error}"))
        else:
            correct = sum(x.correct for x in q.questions)
            label = green("passed") if q.passed else yellow("not yet")
            print(f"  📝 Quiz: {correct}/{len(q.questions)} correct, {label}")
            for x in q.questions:
                if x.correct:
                    continue
                state = "no answer yet" if not x.answered else "not right yet"
                print(f"     {red('✗')} {x.qid} ({state}): {x.prompt}")
                if x.see:
                    print(dim(f"        📖 re-read: {lesson_link(m.slug, x.see)}"))
            if not q.passed:
                print(dim(f"     Edit work/{m.slug}/quiz.yaml, then check again."))
                print(dim("     🔒 The project is graded once the quiz passes."))

    if result.status == grading.BROKEN:
        print(red(f"  ⚠️  {result.message}"))

    if result.tests:
        passed = sum(t.passed for t in result.tests)
        label = green("all passing") if passed == len(result.tests) else yellow("not yet")
        print(f"  🔧 Project: {passed}/{len(result.tests)} checks passing, {label}")
        shown = set()
        for t in result.tests:
            name = t.doc or t.name.removeprefix("test_").replace("_", " ")
            if t.passed:
                print(f"     {green('✓')} {name}")
            else:
                print(f"     {red('✗')} {name}")
                if t.friendly in shown:
                    print(dim("        (same problem as above)"))
                    continue
                shown.add(t.friendly)
                for line in (t.friendly or "failed").splitlines():
                    print(f"        {line}")
                if t.see:
                    print(dim(f"        📖 see: {lesson_link(m.slug, t.see)}"))
        if result.status == grading.PROJECT:
            print(dim(f"     Stuck? Hints, from gentle to explicit: modules/{m.slug}/hints.md"))

    if verbose and result.raw_output:
        print(dim("  ---- raw pytest output ----"))
        print(result.raw_output)

    if result.passed:
        print(green("  🎉 Module complete! Commit and push to make it official."))
