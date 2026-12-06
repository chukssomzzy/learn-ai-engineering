"""python-dicts: the module's checks, driven through the CLI.

Each mistake variant keeps every other function correct (via python_dicts.write), so the
check for the mistaken task is the one that fails and explains itself.
"""

import ast
import re

import pytest
from helpers import ROOT, course, start
from solutions import python_dicts
from solutions.python_dicts import COUNT_WORDS_TASK1, FUNCTIONS, STUBS

MODULE = ROOT / "modules/python-dicts"

COUNT = FUNCTIONS["count_words"]
CLEAN = FUNCTIONS["clean_words"]
TOP = FUNCTIONS["top_words"]
GROUP = FUNCTIONS["words_by_first_letter"]
SHARED = FUNCTIONS["shared_words"]
STOP = FUNCTIONS["remove_stop_words"]

COUNT_LINE = "        counts[word] = counts.get(word, 0) + 1\n"
TOP_SORTS = ("    by_word = sorted(counts.items())\n"
             "    by_count = sorted(by_word, key=get_count, reverse=True)\n")
GROUP_START = "    groups = {}\n    for word in count_words(text):\n"
GROUP_NEW_LIST = "        if letter not in groups:\n            groups[letter] = []\n"
GROUP_SORT = "    for letter in groups:\n        groups[letter].sort()\n"
CLEAN_LINE = "        word = word.lower().strip(\".,!?\")\n"
CLEAN_SKIP = "        if word != \"\":\n            result.append(word)\n"
# clean_words() as the lesson had it before Task 2 skipped empty words: "..." stays as "".
CLEAN_KEEPS_EMPTY = CLEAN.replace(CLEAN_SKIP, "        result.append(word)\n")


def check(learner):
    return course(learner, "check", "python-dicts")


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", (MODULE / "lesson.md").read_text(), re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 6
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, f"{f.name}: no '### Task {number}: {title}' in lesson.md"


def test_starter_has_every_function():
    tree = ast.parse((MODULE / "starter/solution.py").read_text())
    names = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
    assert names == set(FUNCTIONS)


def test_unwritten_functions_are_explained(learner):
    start(learner, "python-dicts")
    r = check(learner)
    assert r.returncode == 1 and "count_words() isn't written yet" in r.stdout, r.stdout
    assert "Task 1: Count the words" in r.stdout


def test_reference_solution_passes_every_task(learner):
    start(learner, "python-dicts")
    python_dicts.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout and "Task 6 (optional): Leave out stop words" in r.stdout


def test_task1_alone_passes_task1(learner):
    """Task 1 as the lesson first has it (text.split(), clean_words unwritten) gets its ✓."""
    start(learner, "python-dicts")
    python_dicts.write(learner, count_words=COUNT_WORDS_TASK1,
                       clean_words='\ndef clean_words(text):\n    raise NotImplementedError\n')
    r = check(learner)
    assert r.returncode == 1
    assert "✓ Task 1: Count the words" in r.stdout and "clean_words() isn't written yet" in r.stdout, r.stdout


def test_optional_tasks_do_not_block_completion(learner):
    start(learner, "python-dicts")
    python_dicts.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "4/4 tasks done" in r.stdout
    assert "✗ Task 5 (optional)" in r.stdout and "shared_words() isn't written yet" in r.stdout


def test_wrong_required_task_blocks_completion(learner):
    start(learner, "python-dicts")
    python_dicts.break_it(learner)
    r = check(learner)
    assert r.returncode == 1 and "every word has a count of 1" in r.stdout, r.stdout


MISTAKES = {
    # Task 1
    "count_keyerror": (
        dict(count_words=COUNT.replace(COUNT_LINE, "        counts[word] += 1\n")),
        "The first time a word comes along",
    ),
    "count_get_without_default": (
        dict(count_words=COUNT.replace("counts.get(word, 0)", "counts.get(word)")),
        "give .get() a default",
    ),
    "count_always_one": (
        dict(count_words=COUNT.replace(COUNT_LINE, "        counts[word] = 1\n")),
        "every word has a count of 1",
    ),
    "count_not_stored": (
        dict(count_words=COUNT.replace(COUNT_LINE, "        counts.get(word, 0) + 1\n")),
        "nothing was stored",
    ),
    "count_reset_in_loop": (
        dict(count_words=COUNT.replace("    counts = {}\n    for word in clean_words(text):\n",
                                       "    for word in clean_words(text):\n        counts = {}\n")),
        "only the LAST word was counted",
        "Is your return",
    ),
    "count_return_in_loop": (
        dict(count_words=COUNT.replace("    return counts", "        return counts")),
        "only the first word was counted",
        "LAST word",
    ),
    "count_print": (
        dict(count_words=COUNT.replace("    return counts", "    print(counts)")),
        "gave back None",
    ),
    "count_uses_unwritten_clean_words": (  # changed count_words before writing clean_words
        dict(clean_words='\ndef clean_words(text):\n    raise NotImplementedError\n'),
        "count_words() uses clean_words(), which isn't written yet",
        "count_words() isn't written yet",
    ),
    "count_uses_broken_clean_words": (  # clean_words returns the text itself: letters get counted
        dict(clean_words='\ndef clean_words(text):\n    return text.lower()\n'),
        "count_words() uses clean_words() from Task 2, which isn't working yet",
    ),
    # Task 2
    "clean_loop_variable": (
        dict(clean_words='\ndef clean_words(text):\n    words = text.split()\n    for word in words:\n'
                         '        word = word.lower().strip(".,!?")\n    return words\n'),
        "the words came back unchanged",
    ),
    "clean_method_alone": (
        dict(clean_words=CLEAN.replace(CLEAN_LINE, "        word.lower()\n        word.strip(\".,!?\")\n")),
        "the words came back unchanged",
    ),
    "clean_strip_no_args": (
        dict(clean_words=CLEAN.replace('.strip(".,!?")', ".strip()")),
        "the punctuation is still there",
    ),
    "clean_no_lower": (
        dict(clean_words=CLEAN.replace(".lower()", "")),
        "still has a capital",
    ),
    "clean_whole_text": (
        dict(clean_words='\ndef clean_words(text):\n    return text.lower().strip(".,!?").split()\n'),
        "only the very end of the text lost its punctuation",
    ),
    "clean_return_in_loop": (
        dict(clean_words=CLEAN.replace("    return result", "        return result")),
        "only one word came back",
    ),
    "clean_keeps_empty_words": (  # the lesson's pattern before empty words were skipped
        dict(clean_words=CLEAN_KEEPS_EMPTY),
        "became an empty word",
        "Try the same call yourself",
    ),
    "count_still_splits": (
        dict(count_words=COUNT_WORDS_TASK1),
        "it still counts the raw words",
    ),
    "count_repeats_cleaning": (
        dict(count_words=COUNT.replace("clean_words(text)", "text.split()").replace(
            COUNT_LINE, "        word = word.lower().strip(\".,!?\")\n" + COUNT_LINE)),
        "doesn't call your clean_words() function",
    ),
    # Task 3
    "top_no_reverse": (
        dict(top_words=TOP.replace(", reverse=True", "")),
        "the LEAST common words came first",
    ),
    "top_by_word_only": (
        dict(top_words=TOP.replace(TOP_SORTS, "    by_count = sorted(counts.items())\n")),
        "sorted by word, not by count",
    ),
    "top_sorts_in_wrong_order": (
        dict(top_words=TOP.replace(TOP_SORTS, "    by_count = sorted(counts.items(), key=get_count, reverse=True)\n"
                                              "    by_count = sorted(by_count)\n")),
        "the sort by count must come LAST",
    ),
    "top_ties_first_seen": (
        dict(top_words=TOP.replace(TOP_SORTS, "    by_count = sorted(counts.items(), key=get_count, reverse=True)\n")),
        "in the order they first appeared",
    ),
    "top_ties_reversed": (
        dict(top_words=TOP.replace("sorted(counts.items())", "sorted(counts.items(), reverse=True)")),
        "reverse alphabetical order",
    ),
    "top_no_slice": (
        dict(top_words=TOP.replace("by_count[:n]", "by_count")),
        "It should return only the top n",
    ),
    "top_returns_dict": (
        dict(top_words=TOP.replace("return by_count[:n]", "return dict(by_count[:n])")),
        "returned a dictionary",
    ),
    "top_words_only": (
        dict(top_words=TOP.replace("return by_count[:n]", "return [pair[0] for pair in by_count[:n]]")),
        "not just the word",
    ),
    "top_returns_sort": (
        dict(top_words=TOP.replace(TOP_SORTS + "    return by_count[:n]\n",
                                   "    by_word = sorted(counts.items())\n"
                                   "    return by_word.sort(key=get_count, reverse=True)\n")),
        "If you used .sort(), it sorts a list in place",
    ),
    "top_items_have_no_sort": (
        dict(top_words=TOP.replace(TOP_SORTS + "    return by_count[:n]\n",
                                   "    pairs = counts.items()\n    pairs.sort(key=get_count, reverse=True)\n"
                                   "    return pairs[:n]\n")),
        "counts.items() isn't a list, so it has no .sort()",
    ),
    "top_sorts_keys_with_get_count": (  # sorted(counts, ...): get_count gets 'b', and 'b'[1] fails
        dict(top_words=TOP.replace(TOP_SORTS, "    by_count = sorted(counts, key=get_count, reverse=True)\n")),
        "get_count was handed a word, not a (word, count) pair. Sort counts.items(), not counts.",
        "Try the same call yourself",
    ),
    "top_sorts_keys_twice": (
        dict(top_words=TOP.replace("sorted(counts.items())", "sorted(counts)")),
        "get_count was handed a word, not a (word, count) pair",
        "Try the same call yourself",
    ),
    "top_key_called": (
        dict(top_words=TOP.replace("key=get_count,", "key=get_count(),")),
        "Write key=get_count, without brackets",
    ),
    "top_counts_raw_words": (
        dict(top_words=TOP.replace("    counts = count_words(text)\n",
                                   "    counts = {}\n    for word in text.split():\n"
                                   "        counts[word] = counts.get(word, 0) + 1\n")),
        "were counted as different words",
    ),
    "top_repeats_counting": (
        dict(top_words=TOP.replace("    counts = count_words(text)\n",
                                   "    counts = {}\n    for word in clean_words(text):\n"
                                   "        counts[word] = counts.get(word, 0) + 1\n")),
        "doesn't call your count_words() function",
    ),
    # Task 4
    "group_keyerror": (
        dict(words_by_first_letter=GROUP.replace(GROUP_NEW_LIST, "")),
        "has nothing to append to",
    ),
    "group_get_append": (
        dict(words_by_first_letter=GROUP.replace(GROUP_NEW_LIST, "").replace(
            "groups[letter].append(word)", "groups.get(letter, []).append(word)")),
        "the new empty list .get() gives you is never put in groups",
    ),
    "group_replaces_list": (
        dict(words_by_first_letter=GROUP.replace(GROUP_NEW_LIST, "").replace(
            "groups[letter].append(word)", "groups[letter] = [word]")),
        "only the LAST word for each letter",
    ),
    "group_reset_in_loop": (
        dict(words_by_first_letter=GROUP.replace(GROUP_START, "    for word in count_words(text):\n        groups = {}\n")),
        "Is groups = {} indented inside the loop?",
        "LAST word for each letter",
    ),
    "group_return_in_loop": (
        dict(words_by_first_letter=GROUP.replace("        groups[letter].append(word)\n",
                                                 "        groups[letter].append(word)\n        return groups\n")),
        "only the first word was used",
    ),
    "group_not_sorted": (
        dict(words_by_first_letter=GROUP.replace(GROUP_SORT, "")),
        "the words are in the order they came in",
    ),
    "group_sorted_not_stored": (
        dict(words_by_first_letter=GROUP.replace("groups[letter].sort()", "sorted(groups[letter])")),
        "the words are in the order they came in",
    ),
    "group_raw_words": (
        dict(words_by_first_letter=GROUP.replace("count_words(text)", "text.split()")),
        "the words weren't cleaned",
    ),
    "group_duplicates": (
        dict(words_by_first_letter=GROUP.replace("count_words(text)", "clean_words(text)")),
        "'bob' appears twice",
    ),
    # An empty word reaching word[0]. With the old clean_words() Task 2 fails first and Task 4
    # waits behind it, so feed the "" in directly to reach Task 4's own explanation.
    "group_empty_word": (
        dict(words_by_first_letter=GROUP.replace("for word in count_words(text):",
                                                 "for word in [*count_words(text), \"\"]:")),
        "an empty string has no first letter",
        "Try the same call yourself",
    ),
}


def not_shown(wrong):
    return (wrong,) if isinstance(wrong, str) else wrong


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(learner, name):
    replace, message, *wrong = MISTAKES[name]
    start(learner, "python-dicts")
    python_dicts.write(learner, **replace)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert message in r.stdout, r.stdout
    for w in not_shown(wrong[0]) if wrong else ():
        assert w not in r.stdout, r.stdout


@pytest.mark.parametrize("code", [
    # Ties broken with one sort on a (-count, word) key: a different, correct technique.
    TOP.replace(TOP_SORTS, "    by_count = sorted(counts.items(), key=lambda p: (-p[1], p[0]))\n"),
    # A lambda instead of get_count.
    TOP.replace("key=get_count", "key=lambda pair: pair[1]"),
])
def test_other_correct_top_words_pass(learner, code):
    start(learner, "python-dicts")
    python_dicts.write(learner, top_words=code)
    r = check(learner)
    assert r.returncode == 0, r.stdout


@pytest.mark.parametrize("code", [
    # Each word once by checking the list, instead of looping over count_words().
    GROUP.replace("count_words(text)", "clean_words(text)").replace(
        "        groups[letter].append(word)\n",
        "        if word not in groups[letter]:\n            groups[letter].append(word)\n"),
    # sorted() stored back.
    GROUP.replace("groups[letter].sort()", "groups[letter] = sorted(groups[letter])"),
])
def test_other_correct_groupings_pass(learner, code):
    start(learner, "python-dicts")
    python_dicts.write(learner, words_by_first_letter=code)
    r = check(learner)
    assert r.returncode == 0, r.stdout


@pytest.mark.parametrize("code", [
    # `if word:` is the same test as `if word != "":`.
    CLEAN.replace('if word != "":', "if word:"),
    # Clean and append in one line, skipping empty words with len().
    CLEAN.replace(CLEAN_LINE + CLEAN_SKIP,
                  "        if len(word.strip(\".,!?\")) > 0:\n"
                  "            result.append(word.lower().strip(\".,!?\"))\n"),
])
def test_other_correct_cleanings_pass(learner, code):
    start(learner, "python-dicts")
    python_dicts.write(learner, clean_words=code)
    r = check(learner)
    assert r.returncode == 0, r.stdout


def test_reference_clean_words_skips_empty_words():
    assert CLEAN_KEEPS_EMPTY != CLEAN and CLEAN_LINE in CLEAN
    namespace = {}
    exec(CLEAN, namespace)
    assert namespace["clean_words"]("Wait ... what?") == ["wait", "what"]


OPTIONAL_MISTAKES = {
    # Task 5
    "shared_union": (dict(shared_words=SHARED.replace("&", "|")), "every word in EITHER text"),
    "shared_difference": (dict(shared_words=SHARED.replace("&", "-")), "only in the FIRST text"),
    "shared_returns_set": (
        dict(shared_words=SHARED.replace("return sorted(words_a & words_b)", "return words_a & words_b")),
        "returned a set",
    ),
    "shared_raw_words": (
        dict(shared_words=SHARED.replace("clean_words(text_a)", "text_a.split()")
             .replace("clean_words(text_b)", "text_b.split()")),
        "nothing in common was found",
    ),
    # Task 6
    "stop_del_while_looping": (
        dict(remove_stop_words='\ndef remove_stop_words(counts, stop_words):\n    for word in counts:\n'
                               '        if word in stop_words:\n            del counts[word]\n    return counts\n'),
        "changed size during iteration",
    ),
    "stop_del_each_stop_word": (
        dict(remove_stop_words='\ndef remove_stop_words(counts, stop_words):\n    for word in stop_words:\n'
                               '        del counts[word]\n    return counts\n'),
        "crashed for a stop word that isn't in counts",
    ),
    "stop_changes_given_dict": (
        dict(remove_stop_words='\ndef remove_stop_words(counts, stop_words):\n    result = counts\n'
                               '    for word in stop_words:\n        if word in result:\n'
                               '            del result[word]\n    return result\n'),
        "changed the counts dictionary it was given",
    ),
    "stop_in_place_no_return": (
        dict(remove_stop_words='\ndef remove_stop_words(counts, stop_words):\n    for word in stop_words:\n'
                               '        counts.pop(word, None)\n'),
        "gave back None and changed the counts it was given",
    ),
    "stop_inverted": (
        dict(remove_stop_words=STOP.replace("not in stop_words", "in stop_words")),
        "it kept ONLY the stop words",
    ),
}


@pytest.mark.parametrize("name", OPTIONAL_MISTAKES)
def test_optional_task_mistakes_are_explained_without_failing_the_module(learner, name):
    replace, message = OPTIONAL_MISTAKES[name]
    start(learner, "python-dicts")
    python_dicts.write(learner, **replace)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert message in r.stdout, r.stdout


def test_optional_stubs_match_the_starter():
    starter = (MODULE / "starter/solution.py").read_text()
    for name in STUBS:
        assert f"def {name}(" in starter
