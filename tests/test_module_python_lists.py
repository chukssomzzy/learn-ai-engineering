"""python-lists: the module's checks, driven through the CLI.

Each mistake variant keeps every other function correct (via python_lists.write),
so the check for the mistaken task is the one that fails and explains itself.
"""

import ast
import re

import pytest
from helpers import ROOT, course, start
from solutions import python_lists
from solutions.python_lists import FUNCTIONS

MODULE = ROOT / "modules/python-lists"

AVERAGE_LOOP = '''
def average(scores):
    if len(scores) == 0:
        return 0
    total = 0
    for score in scores:
        total = total + score
    return total / len(scores)
'''
ABOVE = FUNCTIONS["above_average"]
ABOVE_START = "    result = []\n    for name, score in zip(names, scores):\n"
RANKED = FUNCTIONS["ranked"]
RANKED_START = "    pairs = []\n    for name, score in zip(names, scores):\n"
TOP = FUNCTIONS["top_n"]
TOP_START = "    lines = []\n    for place, name in enumerate(ranked(names, scores)[:n], start=1):\n"
STANDINGS = FUNCTIONS["standings"]
# Task 5 written line by line from the lesson's steps (pairs built with a zip loop, so
# name and score are left over from that loop: the steps must redefine them).
STANDINGS_AS_TAUGHT = '''
def standings(names, scores):
    pairs = []
    for name, score in zip(names, scores):
        pairs.append([score, name])
    sorted_pairs = sorted(pairs, reverse=True)
    result = []
    place = 0
    previous = None
    for position, pair in enumerate(sorted_pairs, start=1):
        score = pair[0]
        name = pair[1]
        if score != previous:
            place = position
        result.append(f"{place}. {name} ({score})")
        previous = score
    return result
'''
# ranked() that turns sorted scores back into names with .index(): fine until two scores tie.
RANKED_INDEX = '''
def ranked(names, scores):
    result = []
    for s in sorted(scores, reverse=True):
        result.append(names[scores.index(s)])
    return result
'''


def check(learner):
    return course(learner, "check", "python-lists")


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", (MODULE / "lesson.md").read_text(), re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 5
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"


def lesson_section(heading):
    """The text of one `### ...` section of lesson.md, up to the next heading."""
    text = (MODULE / "lesson.md").read_text()
    line = f"### {heading}\n"
    rest = text[text.index(line) + len(line):]
    end = re.search(r"^#{1,3} ", rest, re.MULTILINE)
    return rest[: end.start()] if end else rest


def test_task5_steps_spell_out_every_variable():
    """A literal follower of the Task 5 steps defines every name the loop uses."""
    steps = lesson_section("Task 5: Share places when scores tie")
    for line in ("sorted_pairs = sorted(pairs, reverse=True)", "result = []", "place = 0",
                 "previous = None", "for position, pair in enumerate(sorted_pairs, start=1):",
                 "score = pair[0]", "name = pair[1]", "place = position",
                 'result.append(f"{place}. {name} ({score})")', "previous = score",
                 "return result"):
        assert line in steps, f"Task 5 steps never show: {line}"


def test_task3_says_every_student_appears_once():
    steps = lesson_section("Task 3: Rank the class")
    assert "exactly once" in steps


def test_lesson_teaches_in_before_remove_and_index():
    text = (MODULE / "lesson.md").read_text()
    list_methods = text[text.index("## List methods"): text.index("### sort() vs sorted()")]
    for fragment in ('"Bo" in queue', "not in queue", "ValueError"):
        assert fragment in list_methods, f"List methods never shows {fragment}"
    assert "ValueError" in text[text.index("## Reading an error"): text.index("## Your project")]


def test_starter_sample_class_matches_the_checks():
    """The NAMES/SCORES learners try things on are the class the checks quote back."""
    starter = (MODULE / "starter/solution.py").read_text()
    assert 'NAMES = ["Linus", "Ada", "Grace", "Cy", "Bo"]' in starter
    assert "SCORES = [72, 91, 98, 60, 85]" in starter
    assert python_lists.HEADER.strip() in starter


def test_unwritten_functions_are_explained(learner):
    start(learner, "python-lists")
    r = check(learner)
    assert r.returncode == 1 and "average() isn't written yet" in r.stdout
    assert "Task 1: Find the class average" in r.stdout


def test_reference_solution_passes_every_task(learner):
    start(learner, "python-lists")
    python_lists.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout and "Task 5 (optional): Share places when scores tie" in r.stdout


def test_optional_task_does_not_block_completion(learner):
    start(learner, "python-lists")
    python_lists.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "4/4 tasks done" in r.stdout
    assert "✗ Task 5 (optional)" in r.stdout and "standings() isn't written yet" in r.stdout


def test_wrong_required_task_blocks_completion(learner):
    start(learner, "python-lists")
    python_lists.break_it(learner)
    r = check(learner)
    assert r.returncode == 1 and "rounded down to a whole number" in r.stdout


# Other correct ways to write each function must pass too.
ALSO_RIGHT = {
    "average_loop": dict(average=AVERAGE_LOOP),
    "above_average_range": dict(above_average='''
def above_average(names, scores):
    middle = average(scores)
    result = []
    for i in range(len(names)):
        if scores[i] > middle:
            result.append(names[i])
    return result
'''),
    "above_average_comprehension": dict(above_average='''
def above_average(names, scores):
    middle = average(scores)
    return [name for name, score in zip(names, scores) if score > middle]
'''),
    "ranked_sort_own_pairs": dict(ranked=RANKED.replace(
        "    in_order = sorted(pairs, reverse=True)\n    return [pair[1] for pair in in_order]\n",
        "    pairs.sort(reverse=True)\n    return [pair[1] for pair in pairs]\n")),
    "ranked_on_copies": dict(ranked='''
def ranked(names, scores):
    names_left = names[:]
    scores_left = scores[:]
    result = []
    while len(scores_left) > 0:
        i = scores_left.index(max(scores_left))
        result.append(names_left.pop(i))
        scores_left.pop(i)
    return result
'''),
    "top_n_counter": dict(top_n='''
def top_n(names, scores, n):
    lines = []
    place = 1
    for name in ranked(names, scores)[:n]:
        lines.append(f"{place}. {name}")
        place = place + 1
    return lines
'''),
    "standings_as_the_lesson_steps_say": dict(standings=STANDINGS_AS_TAUGHT),
    "standings_ties_alphabetical": dict(standings=STANDINGS.replace(
        "pairs.append([score, name])", "pairs.append([-score, name])").replace(
        "sorted(pairs, reverse=True)", "sorted(pairs)").replace(
        "score = pair[0]", "score = -pair[0]")),
}


@pytest.mark.parametrize("name", ALSO_RIGHT)
def test_other_correct_solutions_pass(learner, name):
    start(learner, "python-lists")
    python_lists.write(learner, **ALSO_RIGHT[name])
    r = check(learner)
    assert r.returncode == 0 and "✗" not in r.stdout, r.stdout


MISTAKES = {
    # Task 1
    "average_floor_division": (
        dict(average=FUNCTIONS["average"].replace("/ len", "// len")),
        "rounded down to a whole number",
    ),
    "average_rounded": (
        dict(average=FUNCTIONS["average"].replace(
            "return sum(scores) / len(scores)", "return round(sum(scores) / len(scores))")),
        "Don't round the average",
        "rounded down",
    ),
    "average_no_empty_check": (
        dict(average=FUNCTIONS["average"].replace("    if len(scores) == 0:\n        return 0\n", "")),
        "an empty list has len() 0",
    ),
    "average_bare_return": (
        dict(average=FUNCTIONS["average"].replace("return 0", "return")),
        "write return 0 (not just return)",
    ),
    "average_print": (
        dict(average=FUNCTIONS["average"].replace(
            "return sum(scores) / len(scores)", "print(sum(scores) / len(scores))")),
        "gave back None",
    ),
    "average_return_in_loop": (
        dict(average=AVERAGE_LOOP.replace("    return total /", "        return total /")),
        "only the FIRST score was added",
        "LAST score",
    ),
    "average_reset_in_loop": (
        dict(average=AVERAGE_LOOP.replace(
            "    total = 0\n    for score in scores:\n", "    for score in scores:\n        total = 0\n")),
        "only the LAST score was kept. Is total = 0 indented inside the loop?",
        ("Is your return", "UnboundLocalError"),
    ),
    "average_no_division": (
        dict(average=AVERAGE_LOOP.replace("return total / len(scores)", "return total")),
        "that's the total",
    ),
    # Task 2
    "above_return_in_loop": (
        dict(above_average=ABOVE.replace("    return result", "        return result")),
        "stopped after the first student",
        "LAST student",
    ),
    "above_return_in_if": (
        dict(above_average=ABOVE.replace("    return result", "            return result")),
        "stopped after the first student",
        "LAST student",
    ),
    "above_reset_in_loop": (
        dict(above_average=ABOVE.replace(
            ABOVE_START, "    for name, score in zip(names, scores):\n        result = []\n")),
        "only the LAST student was kept",
        "Is your return",
    ),
    "above_appends_scores": (
        dict(above_average=ABOVE.replace("result.append(name)", "result.append(score)")),
        "those are scores, but the teacher wants names",
    ),
    "above_at_least_average": (
        dict(above_average=ABOVE.replace("score > middle", "score >= middle")),
        "Use > (more than), not >=",
    ),
    "above_wrong_way_round": (
        dict(above_average=ABOVE.replace("score > middle", "score < middle")),
        "the student BELOW the average",
    ),
    "above_stores_append": (
        dict(above_average=ABOVE.replace("result.append(name)", "result = result.append(name)")),
        "lost its list: .append() changes the list itself and gives back None",
    ),
    "above_never_adds": (
        dict(above_average=ABOVE.replace("result.append(name)", "result + [name]")),
        "no name was ever added",
    ),
    "above_compares_with_function": (
        dict(above_average=ABOVE.replace("    middle = average(scores)\n", "").replace(
            "score > middle", "score > average")),
        "compared a score with the average() function itself",
    ),
    "above_shadows_average": (
        dict(above_average=ABOVE.replace("middle", "average")),
        "You named a variable average",
    ),
    "above_repeats_average": (
        dict(above_average=ABOVE.replace(
            "    middle = average(scores)\n",
            "    middle = 0\n    if len(scores) > 0:\n        middle = sum(scores) / len(scores)\n")),
        "doesn't call your average() function",
    ),
    "above_before_average_written": (  # learner skipped ahead: pointed back at Task 1
        dict(average="\ndef average(scores):\n    raise NotImplementedError\n"),
        "average() isn't written yet",
    ),
    # Task 3
    "ranked_sorts_callers_names": (
        dict(ranked="\ndef ranked(names, scores):\n    names.sort()\n    return names\n"),
        "ranked() changed the names list it was given",
    ),
    "ranked_pops_callers_lists": (
        dict(ranked='''
def ranked(names, scores):
    result = []
    while len(scores) > 0:
        i = scores.index(max(scores))
        result.append(names.pop(i))
        scores.pop(i)
    return result
'''),
        "ranked() changed the names list it was given",
    ),
    "ranked_sorts_callers_scores": (
        dict(ranked=RANKED.replace(RANKED_START, "    scores.sort(reverse=True)\n" + RANKED_START)),
        "ranked() changed the scores list it was given",
    ),
    "ranked_stores_sort": (
        dict(ranked=RANKED.replace("sorted(pairs, reverse=True)", "pairs.sort(reverse=True)")),
        "crashed with TypeError: 'NoneType' object is not iterable. .sort() sorts a list in place",
    ),
    "ranked_returns_sort": (
        dict(ranked="\ndef ranked(names, scores):\n    pairs = []\n"
                    "    for name, score in zip(names, scores):\n        pairs.append([score, name])\n"
                    "    return pairs.sort(reverse=True)\n"),
        "gave back None. .sort() sorts a list in place",
    ),
    "ranked_returns_pairs": (
        dict(ranked=RANKED.replace("return [pair[1] for pair in in_order]", "return in_order")),
        "those are the sorted pairs",
    ),
    "ranked_lowest_first": (
        dict(ranked=RANKED.replace("sorted(pairs, reverse=True)", "sorted(pairs)")),
        "that's lowest first",
    ),
    "ranked_name_first_pairs": (
        dict(ranked=RANKED.replace("[score, name]", "[name, score]").replace("pair[1]", "pair[0]")),
        "sorted by NAME",
    ),
    "ranked_sorted_not_stored": (
        dict(ranked=RANKED.replace("    in_order = sorted(pairs, reverse=True)\n",
                                   "    sorted(pairs, reverse=True)\n    in_order = pairs\n")),
        "nothing was sorted",
    ),
    "ranked_return_in_loop": (
        dict(ranked="\ndef ranked(names, scores):\n    pairs = []\n"
                    "    for name, score in zip(names, scores):\n        pairs.append([score, name])\n"
                    "        in_order = sorted(pairs, reverse=True)\n"
                    "        return [pair[1] for pair in in_order]\n"),
        "only one name, the first one",
        "the LAST one",
    ),
    "ranked_reset_in_loop": (
        dict(ranked=RANKED.replace(
            RANKED_START, "    for name, score in zip(names, scores):\n        pairs = []\n")),
        "only one name, the LAST one",
        "Is a return",
    ),
    "ranked_index_lookup": (
        dict(ranked=RANKED_INDEX),
        "scores.index(80) always finds the FIRST 80",
        "changed the names list",
    ),
    "ranked_one_entry_per_name": (
        dict(ranked='''
def ranked(names, scores):
    by_name = {}
    for name, score in zip(names, scores):
        by_name[name] = score
    return sorted(by_name, key=by_name.get, reverse=True)
'''),
        "every student must come back exactly once",
        "scores.index",
    ),
    # Task 4
    "top_no_numbers": (
        dict(top_n="\ndef top_n(names, scores, n):\n    return ranked(names, scores)[:n]\n"),
        "each line needs its place number",
    ),
    "top_numbers_from_zero": (
        dict(top_n=TOP.replace(", start=1)", ")")),
        "the numbers start at 0",
    ),
    "top_one_too_few": (
        dict(top_n=TOP.replace("[:n]", "[:n-1]")),
        "one too few",
    ),
    "top_one_too_many": (
        dict(top_n=TOP.replace("[:n]", "[:n+1]")),
        "one too many",
    ),
    "top_skips_first": (
        dict(top_n=TOP.replace("[:n]", "[1:n+1]")),
        "it skipped Grace",
    ),
    "top_bottom_of_class": (
        dict(top_n=TOP.replace("[:n]", "[-n:]")),
        "that's the bottom of the class",
    ),
    "top_return_in_loop": (
        dict(top_n=TOP.replace("    return lines", "        return lines")),
        "only the first line",
        "LAST line",
    ),
    "top_reset_in_loop": (
        dict(top_n=TOP.replace(TOP_START, TOP_START.replace("    lines = []\n", "") + "        lines = []\n")),
        "only the LAST line was kept",
        "Is your return",
    ),
    "top_indexes_past_the_end": (
        dict(top_n='''
def top_n(names, scores, n):
    order = ranked(names, scores)
    lines = []
    for i in range(n):
        lines.append(f"{i + 1}. {order[i]}")
    return lines
'''),
        "there's no 10th one to look up",
    ),
    "top_repeats_ranked": (
        dict(top_n='''
def top_n(names, scores, n):
    pairs = []
    for name, score in zip(names, scores):
        pairs.append([score, name])
    lines = []
    for place, pair in enumerate(sorted(pairs, reverse=True)[:n], start=1):
        lines.append(f"{place}. {pair[1]}")
    return lines
'''),
        "doesn't call your ranked() function",
    ),
    "top_before_ranked_written": (  # learner skipped ahead: pointed back at Task 3
        dict(ranked="\ndef ranked(names, scores):\n    raise NotImplementedError\n"),
        "ranked() isn't written yet",
    ),
}


def test_index_based_ranked_fails_task_4_too(learner):
    """top_n() is built on ranked(), so a ranked() that loses tied students fails Task 4 as well."""
    start(learner, "python-lists")
    python_lists.write(learner, ranked=RANKED_INDEX)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "✗ Task 3: Rank the class" in r.stdout, r.stdout
    # Task 4 is folded under Task 3 ("· ... (after the task above)"), but it isn't ticked:
    # only Tasks 1 and 2 count as done.
    assert "2/4 tasks done" in r.stdout, r.stdout
    assert "✓ Task 4" not in r.stdout, r.stdout
    assert "Module complete" not in r.stdout, r.stdout


def not_shown(wrong):
    return (wrong,) if isinstance(wrong, str) else wrong


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(learner, name):
    replace, message, *wrong = MISTAKES[name]
    start(learner, "python-lists")
    python_lists.write(learner, **replace)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert message in r.stdout, r.stdout
    for w in not_shown(wrong[0]) if wrong else ():
        assert w not in r.stdout, r.stdout


OPTIONAL_MISTAKES = {
    "standings_no_ties": (
        STANDINGS.replace("        if score != previous:\n            place = position\n",
                          "        place = position\n"),
        "every student got a new place", "4th, not 3rd"),
    "standings_previous_never_updated": (
        STANDINGS.replace("        previous = score\n", ""),
        "every student got a new place", "4th, not 3rd"),
    "standings_dense": (
        STANDINGS.replace("place = position", "place = place + 1"),
        "come 4th, not 3rd", "every student got a new place"),
    "standings_return_in_loop": (
        STANDINGS.replace("    return lines", "        return lines"),
        "only the first line", "LAST line"),
    "standings_reset_in_loop": (
        STANDINGS.replace("    lines = []\n", "").replace(
            "        score = pair[0]\n", "        lines = []\n        score = pair[0]\n"),
        "only the LAST line was kept", "Is your return"),
    "standings_from_zero": (
        STANDINGS.replace("enumerate(sorted_pairs, start=1)", "enumerate(sorted_pairs)"),
        "the places start at 0", "gets place 0"),
    "standings_place_reset_in_loop": (
        STANDINGS.replace("    place = 0\n", "").replace(
            "        score = pair[0]\n", "        place = 0\n        score = pair[0]\n"),
        "a student who ties gets place 0", "start at 0"),
    "standings_stale_pair_values": (
        STANDINGS_AS_TAUGHT.replace("        score = pair[0]\n        name = pair[1]\n", ""),
        "every line shows the same student", "4th, not 3rd"),
    "standings_one_back_on_ties": (
        STANDINGS.replace("        if score != previous:\n            place = position\n",
                          "        if score == previous:\n            place = position - 1\n"
                          "        else:\n            place = position\n"),
        "all three share 2nd", "every student got a new place"),
}


@pytest.mark.parametrize("name", OPTIONAL_MISTAKES)
def test_optional_task_mistakes_are_explained_without_failing_the_module(learner, name):
    code, message, wrong = OPTIONAL_MISTAKES[name]
    start(learner, "python-lists")
    python_lists.write(learner, standings=code)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert message in r.stdout and wrong not in r.stdout, r.stdout
