"""Terminal output: small, colourful, beginner-readable."""

from __future__ import annotations

import os
import re
import sys

from course import grading, quiz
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


_CROSS_MODULE_SEE = re.compile(r"^[\w-]+/")


def lesson_link(slug: str, see: str | None) -> str:
    """Bank questions may point at any module's lesson: a `see` that already starts with
    `<some-slug>/` is used as-is (under modules/); a plain `lesson.md#anchor`, today's only
    shape, keeps resolving against the question's own module."""
    if not see:
        return ""
    if _CROSS_MODULE_SEE.match(see):
        return f"modules/{see}"
    return f"modules/{slug}/{see}"


def _band(correct: int, total: int) -> str:
    if total == 0:
        return "–"
    ratio = correct / total
    return "strong" if ratio >= 0.8 else "close" if ratio >= 0.6 else "weak"


def _print_normal_quiz(q: "quiz.QuizResult", slug: str) -> None:
    """Today's per-question feedback, unchanged: every wrong question in the graded set."""
    for x in q.questions:
        if x.correct:
            continue
        state = ("not in your quiz.yaml: add a line for it" if not x.in_sheet
                 else "no answer yet" if not x.answered else "not right yet")
        print(f"     {red('✗')} {x.qid} ({state}): {x.prompt}")
        if x.see:
            print(dim(f"        📖 re-read: {lesson_link(slug, x.see)}"))
    for x in q.extras:  # a `since` question this sheet predates: shown, never required
        tag = "not answered" if not x.answered else "correct" if x.correct else "not right yet"
        print(dim(f"     ☆ {x.qid} (optional for your version, {tag}): {x.prompt}"))


def print_locked_bank_feedback(q: "quiz.QuizResult", slug: str) -> None:
    """The locked (not-yet-passed) bank view, shared by `course check` and `course explain`
    (P1), so the two can never drift apart: no per-question right/wrong, areas that draw
    enough questions show a band, not a count, so the total stays the only oracle (DESIGN.md,
    "friction, not prevention").

    The weakest non-pooled area's lesson links are the *distinct* `see` values of every
    question drawn into it, not just the wrong ones (S1): a link's presence must never depend
    on which answers were wrong, or the set of links shown becomes a per-question verdict."""
    other_c = other_t = 0
    for area in sorted(q.areas):
        c, t = q.areas[area]
        if area in quiz.SMALL_BANK_AREAS or t < 6:
            other_c, other_t = other_c + c, other_t + t
            continue
        print(f"     {area}: {_band(c, t)}")
    if other_t:
        print(f"     other: {_band(other_c, other_t)}")
    scored = sorted(
        (c / t, area) for area, (c, t) in q.areas.items()
        if t and area not in quiz.SMALL_BANK_AREAS and t >= 6
    )
    if scored:
        weakest = scored[0][1]
        seen = set()
        for x in q.questions:
            if x.area == weakest and x.see and x.see not in seen:
                seen.add(x.see)
                print(dim(f"     📖 re-read: {lesson_link(slug, x.see)}"))


def _print_bank_quiz(q: "quiz.QuizResult", slug: str) -> None:
    correct, total = sum(x.correct for x in q.questions), len(q.questions)
    label = green("passed") if q.passed else yellow("not yet")
    print(f"  📝 Quiz: {correct}/{total} correct, pass mark {q.required} ({q.pass_percent}%), {label}")

    if q.feedback == "questions":  # the pre-bank, per-question behaviour
        for area in sorted(q.areas):
            c, t = q.areas[area]
            print(f"     {area}: {c}/{t}")
        _print_normal_quiz(q, slug)
        return

    if not q.passed:
        print_locked_bank_feedback(q, slug)
    else:  # passed: now it's safe to say which ones were wrong, with counts too
        for area in sorted(q.areas):
            c, t = q.areas[area]
            print(f"     {area}: {c}/{t}")
        for x in q.questions:
            if x.correct:
                continue
            print(f"     {red('✗')} {x.qid}: {x.prompt}")
            if x.see:
                print(dim(f"        📖 re-read: {lesson_link(slug, x.see)}"))


def print_result(result: ModuleResult, verbose: bool = False, needs_commit: bool = True) -> None:
    """Print one module's result. `needs_commit` is False only when the module's work is known to
    be committed and pushed already: then the "complete" line doesn't ask for a commit."""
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
        elif q.areas is not None:
            _print_bank_quiz(q, m.slug)
            if not q.passed:
                print(dim(f"     Edit work/{m.slug}/quiz.yaml, then check again."))
                print(dim("     🔒 The project is graded once the quiz passes."))
        else:
            correct = sum(x.correct for x in q.questions)
            label = green("passed") if q.passed else yellow("not yet")
            print(f"  📝 Quiz: {correct}/{len(q.questions)} correct, {label}")
            _print_normal_quiz(q, m.slug)
            if not q.passed:
                print(dim(f"     Edit work/{m.slug}/quiz.yaml, then check again."))
                print(dim("     🔒 The project is graded once the quiz passes."))

    if result.status == grading.BROKEN:
        print(red(f"  ⚠️  {result.message}"))

    if result.tests:
        tasks = result.tasks
        required = [t for t in tasks if not t.optional]
        done = sum(t.passed for t in required)
        label = green("all done") if done == len(required) else yellow("not yet")
        print(f"  🔧 Project: {done}/{len(required)} tasks done, {label}")
        shown = set()
        next_shown = False
        for task in tasks:
            tag = " (optional)" if task.optional else ""
            if task.passed:
                print(f"     {green('✓')} Task {task.number}{tag}: {task.title}")
                continue
            # Optional tasks stay folded until every required task is done.
            if task.optional and done < len(required):
                print(dim(f"     ☆ Task {task.number}{tag}: {task.title}  (after the required tasks)"))
                continue
            # Only the next unfinished task is expanded; later ones are one line each,
            # so a beginner sees one thing to fix at a time.
            if next_shown:
                print(f"     {dim('·')} Task {task.number}{tag}: {task.title}  {dim('(after the task above)')}")
                continue
            next_shown = True
            print(f"     {red('✗')} Task {task.number}{tag}: {task.title}{bold('  ← next')}")
            for t in task.checks:
                name = t.doc or t.name.removeprefix("test_").replace("_", " ")
                if t.passed:
                    print(f"        {green('✓')} {name}")
                    continue
                print(f"        {red('✗')} {name}")
                if t.friendly in shown:
                    print(dim("           (same problem as above)"))
                    continue
                shown.add(t.friendly)
                for line in (t.friendly or "failed").splitlines():
                    print(f"           {line}")
                if t.see:
                    print(dim(f"           📖 see: {lesson_link(m.slug, t.see)}"))
        if result.status == grading.PROJECT:
            print(dim(f"     Stuck? Hints, from gentle to explicit: modules/{m.slug}/hints.md"))

    if verbose and result.raw_output:
        print(dim("  ---- raw pytest output ----"))
        print(result.raw_output)

    if result.passed:
        if needs_commit:
            print(green("  🎉 Module complete! Commit and push to make it official."))
        else:
            print(green("  🎉 Module complete! Your work is committed and pushed."))
