"""python-functions: the module's checks, driven through the CLI.

Each mistake variant keeps every other function correct (via python_functions.write),
so the check for the mistaken task is the one that fails and explains itself.
"""

import ast
import re

import pytest
from helpers import ROOT, course, start
from solutions import python_functions
from solutions.python_functions import FUNCTIONS

MODULE = ROOT / "modules/python-functions"


def check(learner):
    return course(learner, "check", "python-functions")


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", (MODULE / "lesson.md").read_text(), re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 6
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"


def test_unwritten_functions_are_explained(learner):
    start(learner, "python-functions")
    r = check(learner)
    assert r.returncode == 1 and "isn't written yet" in r.stdout
    assert "Task 1: Greet a student" in r.stdout


def test_reference_solution_passes_every_task(learner):
    start(learner, "python-functions")
    python_functions.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout and "Task 6 (optional): Find the best score" in r.stdout


def test_optional_task_does_not_block_completion(learner):
    start(learner, "python-functions")
    python_functions.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "5/5 tasks done" in r.stdout
    assert "✗ Task 6 (optional)" in r.stdout and "best_score() isn't written yet" in r.stdout


def test_wrong_required_task_blocks_completion(learner):
    start(learner, "python-functions")
    python_functions.break_it(learner)
    r = check(learner)
    assert r.returncode == 1 and "greet('Ada') should return 'Hello, Ada!'" in r.stdout


MISTAKES = {
    # Task 1
    "greet_without_f": (
        dict(greet='\ndef greet(name):\n    return "Hello, {name}!"\n'),
        "Put an f right before",
    ),
    "greet_print": (
        dict(greet='\ndef greet(name):\n    print(f"Hello, {name}!")\n'),
        "gave back None",
    ),
    # Task 2
    "grade_wrong_order": (
        dict(grade='\ndef grade(score):\n    if score >= 70:\n        return "C"\n'
                     '    elif score >= 80:\n        return "B"\n    elif score >= 90:\n        return "A"\n'
                     '    else:\n        return "F"\n'),
        "check the highest score first",
    ),
    "grade_no_else": (
        dict(grade=FUNCTIONS["grade"].replace('    else:\n        return "F"\n', "")),
        "did you forget an else?",
    ),
    # Task 3
    "initials_return_in_loop": (
        dict(initials=FUNCTIONS["initials"].replace("    return result", "        return result")),
        "only the first word was used",
    ),
    "initials_lowercase": (
        dict(initials=FUNCTIONS["initials"].replace("word[0].upper()", "word[0]")),
        "gives back a NEW string",
    ),
    "initials_two_words_only": (
        dict(initials='\ndef initials(full_name):\n    words = full_name.split()\n'
                        '    if len(words) == 1:\n        return words[0][0].upper() + "."\n'
                        '    if len(words) == 3:\n'
                        '        return words[0][0].upper() + "." + words[1][0].upper() + "." + words[2][0].upper() + "."\n'
                        '    return words[0][0].upper() + "." + words[1][0].upper() + "."\n'),
        "work for any number of words",
    ),
    # Task 4
    "report_full_name": (
        dict(report_line='\ndef report_line(full_name, score):\n    return f"{full_name} scored {score}: {grade(score)}"\n'),
        "not the full name",
    ),
    "report_missing_colon": (
        dict(report_line='\ndef report_line(full_name, score):\n    return f"{initials(full_name)} scored {score} {grade(score)}"\n'),
        "should return 'A.L. scored 95: A'",
    ),
    "report_repeats_grade": (
        dict(report_line='\ndef report_line(full_name, score):\n'
                           '    if score >= 90:\n        letter = "A"\n    elif score >= 80:\n        letter = "B"\n'
                           '    elif score >= 70:\n        letter = "C"\n    else:\n        letter = "F"\n'
                           '    return f"{initials(full_name)} scored {score}: {letter}"\n'),
        "doesn't call your grade() function",
    ),
    "report_before_grade_written": (  # learner skipped ahead: pointed back at Task 2
        dict(grade='\ndef grade(score):\n    raise NotImplementedError\n'),
        "grade() isn't written yet",
    ),
    # Task 5
    "count_passes_not_written": (
        dict(count_passes="\n# Task 5: count_passes(scores)\n"),
        "count_passes() isn't written yet. This one has no def line",
    ),
    "count_passes_misspelled": (
        dict(count_passes=FUNCTIONS["count_passes"].replace("count_passes", "count_pass")),
        "Check the spelling",
    ),
    "count_passes_indented": (
        dict(count_passes=FUNCTIONS["count_passes"].replace("\n", "\n    ").rstrip() + "\n"),
        "it's indented",
    ),
    "count_passes_return_in_loop": (
        dict(count_passes=FUNCTIONS["count_passes"].replace("    return count", "        return count")),
        "only the first score was counted",
    ),
    "count_passes_strict_mark": (
        dict(count_passes=FUNCTIONS["count_passes"].replace(">= 70", "> 70")),
        "Use score >= 70, not score > 70",
    ),
}


@pytest.mark.parametrize("code", [
    '\ndef report_line(full_name, score):\n    return f"{full_name} scored {score}: {grade(score)}"\n',
    '\ndef report_line(full_name, score):\n    print(f"{initials(full_name)} scored {score}: {grade(score)}")\n',
])
def test_wrong_report_line_is_not_called_right(learner, code):
    start(learner, "python-functions")
    python_functions.write(learner, report_line=code)
    r = check(learner)
    assert r.returncode == 1 and "gets the right answer" not in r.stdout, r.stdout


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(learner, name):
    replace, message = MISTAKES[name]
    start(learner, "python-functions")
    python_functions.write(learner, **replace)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert message in r.stdout, r.stdout


OPTIONAL_MISTAKES = {
    "best_return_in_loop": (
        FUNCTIONS["best_score"].replace("    return best", "        return best"), "the first score"),
    "best_kept_lowest": (FUNCTIONS["best_score"].replace("score > best", "score < best"), "the LOWEST score"),
}


@pytest.mark.parametrize("name", OPTIONAL_MISTAKES)
def test_optional_task_mistakes_are_explained_without_failing_the_module(learner, name):
    code, message = OPTIONAL_MISTAKES[name]
    start(learner, "python-functions")
    python_functions.write(learner, best_score=code)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert message in r.stdout, r.stdout
