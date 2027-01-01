"""interview-debugging: the module's checks, the given desk/, and the reference fixes."""

from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys

import pytest
from helpers import ROOT, commit_all, course, load_checks, start
from solutions import interview_debugging as ref

from course import live
from course.testing import fake_llm

SLUG = "interview-debugging"
MODULE = ROOT / "modules" / SLUG
LESSON = (MODULE / "lesson.md").read_text()
checks = load_checks(MODULE)


def check(learner):
    return course(learner, "check", SLUG)


# ---------------------------------------------------------------------------------------------
# The module's files


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", LESSON, re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 6
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, (
            f"{f.name}: no '### Task {number}: {title}' in lesson.md")
    optional = [f.name for f in files if "OPTIONAL = True" in f.read_text()]
    assert optional == []


def test_module_tests_never_skip():
    """Skipped checks count as passed, so a module check must never skip. (_checks.py and
    _runner.py legitimately parse pytest's own "skipped" outcome for a LEARNER's test, which
    is a different thing -- this checks the task graders that run during `course check`.)"""
    for f in (MODULE / "tests").glob("test_*.py"):
        assert "skip" not in f.read_text().lower(), f.name


def test_starter_has_a_fake_settings_env_example():
    example = (MODULE / "starter" / ".env.example").read_text()
    values = dict(line.split("=", 1) for line in example.splitlines() if line.startswith("LLM_"))
    assert values == {"LLM_BASE_URL": "http://127.0.0.1:8100/v1", "LLM_API_KEY": "course-test-key",
                      "LLM_MODEL": "course-model"}


def test_curriculum_entry():
    text = (ROOT / "curriculum.toml").read_text()
    entry = text.split(f'slug = "{SLUG}"', 1)[1].split("[[module]]", 1)[0]
    assert 'track = "Interview prep"' in entry
    assert 'requires = ["interview-loop"]' in entry
    assert "optional = true" in entry
    assert 'live = "uv run python work/interview-debugging/live.py"' in entry


def test_desk_has_no_bug_comments_that_would_give_the_location_away():
    """Symptoms only, never locations: the given code mustn't name its own bugs. (A word-boundary
    match on "bug", so "debugging" in a docstring doesn't trip this -- plus a few phrases, found
    in review, that describe a bug's mechanism without ever saying the word "bug": e.g. "# only
    the first of possibly several calls in this turn" and "# ... but nothing below checks it"
    on desk/agent.py's repeat guard, or retrieval.py's old __main__ comment spelling out exactly
    how ingest() + recall_at_k() double-count a gold id. This list isn't exhaustive -- it's the
    specific phrasing already caught once -- not a general "sounds revealing" detector."""
    tell = ("only the first", "but nothing", "doesn't check", "never checks",
            "double-count", "double count", "gold id")
    for f in (MODULE / "starter" / "desk").glob("*.py"):
        text = f.read_text()
        assert not re.search(r"\bbug\b", text, re.IGNORECASE), (
            f"{f.name} names its own bug in a comment")
        for phrase in tell:
            assert phrase not in text.lower(), (
                f"{f.name} has a comment giving away a bug's mechanism: {phrase!r}")


def test_lesson_task_text_never_names_a_function_or_file():
    """The project intro names desk/ once, but each individual task should read as a symptom
    report, naming no function and no desk/ file."""
    named = ("chunk_text(", "cosine(", "recall_at_k(", "build_context(", "dedupe_citations(",
            "get_ticket(", "run_agent(", "retry_call(", "ResponseCache(", "desk/agent.py",
            "desk/retrieval.py")
    for m in re.finditer(r"^### Task (\d+):.*?(?=^### Task|\Z)", LESSON, re.MULTILINE | re.DOTALL):
        task_text = m.group(0)
        assert not any(fn in task_text for fn in named), (m.group(1), task_text)


BEHAVIOURAL_PROBE_NAMES = (
    "chunking_loses_no_words", "cosine_is_normalised", "recall_never_inflates",
    "context_keeps_the_question", "citations_match_after_dedup",
    "agent_names_a_valid_id_and_never_echoes_the_bad_one",
    "agent_never_repeats_an_identical_failing_call", "agent_answers_every_parallel_tool_call",
    "retry_retries_429_never_400", "cache_key_includes_model_and_system_prompt")

FIX_PRESCRIBING_PHRASES = (
    "divide by", "should", "instead", "count how many", " add ", " move ", "reserve room",
    "loop over", "only retry", "include the", "don't run it again", "substitute",
    "stop with a clear")


def test_behavioural_probe_messages_never_prescribe_the_fix():
    """Spec-1: a failed check must say only what was OBSERVED, then point to hints.md -- never
    which file to open or how to fix it. Checked on the message text actually passed to
    expect()/fail() (not a function's own docstring, which _checks.py's maintainers read, not
    the learner), inside each of the 9 behavioural probes (Task 1's probe is read too, but its
    message is an explicit, approved exception -- see the lesson's own project intro)."""
    tree = ast.parse((MODULE / "tests" / "_checks.py").read_text())
    funcs = [n for n in ast.walk(tree)
             if isinstance(n, ast.FunctionDef) and n.name in BEHAVIOURAL_PROBE_NAMES]
    assert len(funcs) == len(BEHAVIOURAL_PROBE_NAMES)

    def text_of(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        if isinstance(node, ast.JoinedStr):
            return "".join(v.value for v in node.values
                          if isinstance(v, ast.Constant) and isinstance(v.value, str))
        return ""

    for fn in funcs:
        for node in ast.walk(fn):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id in ("expect", "fail")):
                continue
            message = node.args[1] if node.func.id == "expect" else node.args[0]
            text = text_of(message).lower()
            for phrase in FIX_PRESCRIBING_PHRASES:
                assert phrase not in text, (fn.name, phrase, text_of(message))


# ---------------------------------------------------------------------------------------------
# The reference fixes, through the CLI


def test_unwritten_starter_is_explained(learner):
    start(learner, SLUG)
    r = check(learner)
    assert r.returncode == 1
    assert "Task 1: The failing test" in r.stdout


def test_reference_solution_passes_every_task(learner):
    start(learner, SLUG)
    ref.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout


def _base(learner):
    start(learner, SLUG)
    ref.apply_all_fixes(learner)
    ref.write_my_tests(learner)
    ref.write_bugs_md(learner)


def test_task1_alone_is_enough_to_pass_task1(learner):
    """Task 1's given test, with just the chunking fix, passes on its own."""
    start(learner, SLUG)
    ref.apply_fix(learner, "retrieval.py", 1)
    ref.write_bugs_md(learner)
    r = check(learner)
    assert "✓ Task 1: The failing test" in r.stdout, r.stdout


def test_a_single_my_tests_file_runs_alone_without_conftest(learner):
    """There's no conftest.py doing sys.path setup; each my_tests file carries its own two-line
    shim (the lesson says so). Delete test_task1's file -- the one that would otherwise be
    collected first and quietly do the path setup for everyone else -- and confirm a single,
    unrelated test file still imports `desk` and runs standalone, exactly the way the lesson's
    own suggested command runs it: `uv run pytest work/<slug>/my_tests/<name>.py` from the
    course folder, not `python -m pytest` with cwd already inside work/ -- `-m` would put that
    cwd on sys.path itself and pass with or without the shim, proving nothing about it."""
    start(learner, SLUG)
    ref.apply_fix(learner, "retrieval.py", 1, 2, 3)
    work = learner / "work" / SLUG
    (work / "my_tests" / "test_task1_chunk_overlap.py").unlink()
    ref.write_my_tests(learner)
    target = "work/" + SLUG + "/my_tests/test_task2_cosine.py"
    r = subprocess.run([sys.executable, "-m", "pytest", target, "-q"],
                        cwd=learner, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr

    # Without the shim, the same command genuinely fails: proof the pass above wasn't free.
    (work / "my_tests" / "test_task2_cosine.py").write_text(
        (work / "my_tests" / "test_task2_cosine.py").read_text().replace(ref._SHIM, ""))
    r = subprocess.run([sys.executable, "-m", "pytest", target, "-q"],
                        cwd=learner, capture_output=True, text=True)
    assert r.returncode != 0 and "ModuleNotFoundError: No module named 'desk'" in r.stdout, \
        r.stdout + r.stderr


def test_course_check_never_needs_the_my_tests_shim(learner):
    """_runner.py puts each mutant's own folder on sys.path itself (so `import desk` always
    resolves there), before pytest ever collects a learner's my_tests/ -- grading supplies the
    path a learner's own shim supplies when running a file alone, so a learner who deletes or
    forgets the shim everywhere still gets graded on the substance, not an ImportError."""
    start(learner, SLUG)
    ref.apply_all_fixes(learner)
    shimless = {name: text.replace(ref._SHIM, "") for name, text in ref.MY_TESTS.items()}
    ref.write_my_tests(learner, shimless)
    ref.write_bugs_md(learner)
    work = learner / "work" / SLUG
    task1 = work / "my_tests" / "test_task1_chunk_overlap.py"
    task1_shim = ("import sys\nfrom pathlib import Path\n\n"
                  "sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  "
                  "# so `import desk...` resolves\n\n")
    text = task1.read_text()
    assert task1_shim in text  # catches drift from the starter file's own shim wording
    task1.write_text(text.replace(task1_shim, ""))

    r = check(learner)
    for n in range(1, 6):
        assert f"✓ Task {n}:" in r.stdout, r.stdout
    assert "ImportError" not in r.stdout and "ModuleNotFoundError" not in r.stdout, r.stdout


def test_starting_without_the_required_module_only_warns(learner):
    """`requires` names interview-loop: starting still works, with a heads-up, even if the
    learner hasn't done it yet."""
    r = course(learner, "start", SLUG)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "isn't complete yet" in r.stdout and "Traceback" not in r.stderr
    assert (learner / "work" / SLUG / "desk" / "agent.py").is_file()


def test_root_gitignore_covers_both_env_files(learner):
    """The module's .env (the fake) and the root .env (the real key): the lesson shows both."""
    start(learner, SLUG)
    _write_env(learner / "work" / SLUG)
    (learner / ".env").write_text("LLM_API_KEY=paste-your-key-here\n")
    for path in (f"work/{SLUG}/.env", ".env"):
        r = subprocess.run(["git", "check-ignore", "-v", path], cwd=learner,
                           capture_output=True, text=True)
        assert r.returncode == 0, path
    subprocess.run(["git", "-C", str(learner), "add", "-A"], check=True, capture_output=True)
    tracked = subprocess.run(["git", "-C", str(learner), "ls-files"], capture_output=True,
                             text=True).stdout
    assert f"work/{SLUG}/.env.example" in tracked
    assert f"work/{SLUG}/.env\n" not in tracked and "\n.env\n" not in f"\n{tracked}"
    assert f"cp work/{SLUG}/.env.example work/{SLUG}/.env" in LESSON


# ---------------------------------------------------------------------------------------------
# Likely mistakes, one rule at a time

MISSING_TEST_CASES = [2, 6, 8, 9]


@pytest.mark.parametrize("n", MISSING_TEST_CASES)
def test_missing_regression_test_is_explained(learner, n):
    _base(learner)
    _, name, hint = checks.BUGS[n]
    (learner / "work" / SLUG / "my_tests" / name).unlink()
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert name in r.stdout, r.stdout
    assert hint in r.stdout, r.stdout  # A10: the bug's hint, not just the filename
    assert "the the" not in r.stdout, r.stdout  # bug 9's hint must not double up with "the"


VACUOUS_TEST_CASES = [3, 4, 9]


@pytest.mark.parametrize("n", VACUOUS_TEST_CASES)
def test_regression_test_that_never_fails_on_a_single_bug_mutant_is_explained(learner, n):
    """A test that passes even on a desk with ONLY this bug doesn't prove anything."""
    _base(learner)
    _, name, _ = checks.BUGS[n]
    (learner / "work" / SLUG / "my_tests" / name).write_text("def test_nothing():\n    assert True\n")
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "doesn't actually" in r.stdout, r.stdout


def test_a_test_file_with_a_syntax_error_is_reported_as_a_load_failure(learner):
    """A test file that can't even be collected is a different kind of wrong than one that
    passes when it shouldn't -- explain_not_caught()'s two messages must not be confused."""
    _base(learner)
    (learner / "work" / SLUG / "my_tests" / "test_task2_cosine.py").write_text(
        "def test_typo(:\n    assert True\n")
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "couldn't even load" in r.stdout, r.stdout
    assert "doesn't actually" not in r.stdout, r.stdout


def test_a_test_that_loops_forever_times_out_and_the_rest_still_grades(learner):
    """_runner.py's own per-test cap (pytest-timeout) contains one hanging test to itself: the
    rest of Task 5's own file, and every other task's check, still run in the same `course
    check` -- a hang in a file every mutant folder shares mustn't starve the whole batch."""
    _base(learner)
    (learner / "work" / SLUG / "my_tests" / "test_task5_cache.py").write_text(
        "def test_loops_forever():\n"
        "    while True:\n"
        "        pass\n"
        "\n"
        "\n"
        "def test_still_runs():\n"
        "    assert True\n")
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "ran longer than" in r.stdout and "loop with no limit" in r.stdout, r.stdout
    for n in range(1, 5):
        assert f"✓ Task {n}:" in r.stdout, r.stdout


def test_a_parametrized_class_based_test_with_a_helper_module_is_accepted(learner):
    """_runner.py collects the whole my_tests/ directory with real pytest, not a hand-rolled
    runner, so a learner test written as a parametrized method on a class, using the tmp_path
    fixture, and importing a plain helper module that sits beside it in my_tests/ (not copied
    as a test file itself, but copied all the same -- run_all() copies the whole work dir, not
    a test_*.py glob) is accepted exactly like a plain function would be: the bug's task shows
    ✓, not merely "no load error."."""
    _base(learner)
    work = learner / "work" / SLUG / "my_tests"
    (work / "_recall_cases.py").write_text(
        "CASES = [\n"
        '    (["g1", "g1"], ["g1", "g2"], 0.5),\n'
        '    (["g1", "g2"], ["g1", "g2"], 1.0),\n'
        "]\n")
    (work / "test_task2_recall.py").write_text(
        "import sys\n"
        "from pathlib import Path\n\n"
        "sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  "
        "# so `import desk...` resolves\n\n"
        "import pytest\n\n"
        "from desk.retrieval import recall_at_k\n"
        "from _recall_cases import CASES  # the helper module beside this file\n\n\n"
        "class TestRecall:\n"
        '    @pytest.mark.parametrize("retrieved,gold,expected", CASES)\n'
        "    def test_recall_matches_the_hand_worked_value(self, retrieved, gold, expected, "
        "tmp_path):\n"
        '        got = recall_at_k(retrieved, gold)\n'
        '        (tmp_path / "recall.txt").write_text(repr(got))  # exercise the fixture for real\n'
        '        logged = float((tmp_path / "recall.txt").read_text())\n'
        "        assert logged == pytest.approx(expected)\n")
    r = check(learner)
    assert "✓ Task 2:" in r.stdout, r.stdout


def test_a_work_root_conftest_fixture_resolves_in_every_mutant_folder(learner):
    """Std-1: run_all() builds every mutant folder as a full copy of the work dir, like "yours"
    always was, with only desk/ overwritten -- so a fixture from a work-root conftest.py (not
    inside my_tests/) resolves in EVERY one, not just "yours". Before this, every mutant lacked
    the conftest entirely, so a test using the fixture errored at setup on all of them -- and an
    "error" used to count as a catch regardless of why, so a test that asserts nothing meaningful
    through the fixture would have shown a false ✓. Fixed, it shows the honest, generic
    "doesn't actually catch it" message instead, since the fixture resolves and the assertion
    is trivially true on every mutant, catching nothing."""
    _base(learner)
    work = learner / "work" / SLUG
    (work / "conftest.py").write_text(
        "import pytest\n\n\n"
        "@pytest.fixture\n"
        "def sample():\n"
        "    return 42\n")
    (work / "my_tests" / "test_task2_cosine.py").write_text(
        "import sys\n"
        "from pathlib import Path\n\n"
        "sys.path.insert(0, str(Path(__file__).resolve().parent.parent))\n\n\n"
        "def test_cheats_with_the_fixture(sample):\n"
        "    assert sample == 42\n")
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "passes on a desk with ONLY the cosine similarity bug" in r.stdout, r.stdout
    assert "errored during setup" not in r.stdout, r.stdout


def test_a_work_root_helper_module_resolves_in_every_mutant_folder(learner):
    """Std-1 continued: a plain helper module at the work root (not inside my_tests/, imported
    through the same two-line shim every test already carries for `desk`) used to be missing
    from every mutant folder too, so an otherwise correct regression test "couldn't even load"
    against every one of them -- even though the exact command that message points the learner
    at, run directly against their own desk, worked fine. Mirroring the whole work dir removes
    that contradiction: the task shows ✓."""
    _base(learner)
    work = learner / "work" / SLUG
    (work / "_shared_cases.py").write_text("GOLD_IDS = ['g1', 'g2']\n")
    (work / "my_tests" / "test_task2_recall.py").write_text(
        "import sys\n"
        "from pathlib import Path\n\n"
        "sys.path.insert(0, str(Path(__file__).resolve().parent.parent))\n\n"
        "from desk.retrieval import recall_at_k\n"
        "from _shared_cases import GOLD_IDS\n\n\n"
        "def test_recall_matches_expected():\n"
        "    assert recall_at_k(['g1', 'g1'], GOLD_IDS) == 0.5\n")
    r = check(learner)
    assert "✓ Task 2:" in r.stdout, r.stdout


def test_a_bad_import_in_my_tests_conftest_is_a_runner_failure_not_a_bug_verdict(learner):
    """Std-2/3: a conftest.py that fails to import kills pytest's whole collection for that
    folder (exit code 4, no usable report) -- explain_not_caught() must recognise this as the
    RUN failing, not fall through to "passes on a desk with ONLY" or blame one bug for it."""
    _base(learner)
    (learner / "work" / SLUG / "my_tests" / "conftest.py").write_text(
        "import this_module_does_not_exist_anywhere\n")
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "pytest itself exited 4" in r.stdout, r.stdout
    assert "ModuleNotFoundError" in r.stdout, r.stdout  # the tail of the captured output
    assert "passes on a desk with ONLY" not in r.stdout, r.stdout


def test_three_parametrized_hangs_in_one_file_is_a_batch_failure_not_a_bug_verdict(learner):
    """Std-2/3: three hanging cases in one shared file cost 3 x RUNNER_TEST_TIMEOUT per folder,
    not one -- enough, across 10 folders, to exceed RUN_TIMEOUT itself. explain_not_caught()'s
    never-finished message must name that (several tests hanging at once, not a lone one), and
    show the runner's own captured output, not blame whichever bug's check happened to run
    first."""
    _base(learner)
    (learner / "work" / SLUG / "my_tests" / "test_task5_cache.py").write_text(
        "import pytest\n\n\n"
        '@pytest.mark.parametrize("n", [1, 2, 3])\n'
        "def test_hangs(n):\n"
        "    while True:\n"
        "        pass\n")
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "ran for longer than" in r.stdout, r.stdout
    assert "more than one test hanging at once" in r.stdout, r.stdout
    assert "Timeout" in r.stdout, r.stdout  # the runner's own captured output, in the tail
    assert "passes on a desk with ONLY" not in r.stdout, r.stdout


INCOMPLETE_FIX_CASES = [(1, "Task 1"), (5, "Task 3"), (7, "Task 4")]


@pytest.mark.parametrize("n,task", INCOMPLETE_FIX_CASES)
def test_an_unfixed_bug_fails_against_the_learners_own_desk(learner, n, task):
    """Leaving one bug's fix out: the regression test for THAT bug still fails on the learner's
    own desk/, so the check names its task, not a different one."""
    start(learner, SLUG)
    for filename, numbers in (("retrieval.py", (1, 2, 3)), ("agent.py", (4, 5, 6, 7, 8, 9))):
        ref.apply_fix(learner, filename, *[x for x in numbers if x != n])
    ref.write_my_tests(learner)
    ref.write_bugs_md(learner)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert f"✗ {task}" in r.stdout, r.stdout


def test_half_fix_clamped_recall_is_rejected(learner):
    """A6: min(1.0, ...) clamping never fixes the double-count -- recall_at_k(['g1','g1'],
    ['g1','g2']) is still 1.0, not 0.5, so the behavioural probe (not the regression test) must
    still catch it."""
    _base(learner)
    path = learner / "work" / SLUG / "desk" / "retrieval.py"
    [(_, _, real)] = checks.PATCHES[3]
    half_fix = ("    hits = min(len(gold_ids), "
                "sum(1 for rid in retrieved_ids if rid in gold_ids))\n")
    path.write_text(checks.replace_once(path.read_text(), real, half_fix))
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "can't be worth more than retrieving it once" in r.stdout, r.stdout


def test_half_fix_model_only_cache_key_is_rejected(learner):
    """A6: a cache key that includes the model but still ignores the system prompt -- varying
    the prompt under the SAME model still collides."""
    _base(learner)
    path = learner / "work" / SLUG / "desk" / "agent.py"
    [(_, _, real)] = checks.PATCHES[9]
    half_fix = ('    def key(self, question: str, model: str, system_prompt: str) -> str:\n'
                '        return hashlib.sha256(f"{model}:{question}".encode()).hexdigest()\n')
    path.write_text(checks.replace_once(path.read_text(), real, half_fix))
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "that second write changed what the first prompt's own question returns" in r.stdout, (
        r.stdout)


def test_half_fix_context_keeps_the_question_but_still_overflows_budget_is_rejected(learner):
    """A6: a fix that stops dropping the question, but forgets to truncate the whole thing to
    budget -- 129 words for a budget of 100, the same shape of mistake a learner might make by
    patching only the "drops the question" half of the symptom."""
    _base(learner)
    path = learner / "work" / SLUG / "desk" / "agent.py"
    [(_, _, real)] = checks.PATCHES[4]
    half_fix = (
        'def build_context(chunks: list[str], question: str, budget: int = CONTEXT_BUDGET_WORDS'
        ') -> str:\n'
        '    """Join the retrieved `chunks` (best first) under `budget` words, with the '
        'question last."""\n'
        '    parts: list[str] = []\n'
        '    used = 0\n'
        '    for chunk in chunks:\n'
        '        parts.append(chunk)\n'
        '        used += len(chunk.split())\n'
        '        if used >= budget:\n'
        '            break\n'
        '    body = "\\n\\n".join(parts)\n'
        '    return f"{body}\\n\\nQuestion: {question}"\n')
    path.write_text(checks.replace_once(path.read_text(), real, half_fix))
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert "129" in r.stdout and "budget of" in r.stdout, r.stdout


def test_one_honest_test_copied_into_every_slot_fails_eight_of_nine(learner, tmp_path):
    """Per-bug mutants catch gaming: copying ONE real regression test (bug 1's given chunking
    test, not bug 2's -- bug 2's own test copied into bug 2's own slot is a no-op, which would
    only exercise 7 of the other 8 bugs) into every OTHER my_tests/ filename leaves only bug 1's
    own, untouched slot passing. `course check` only ever expands the first unfinished task, so
    a plain run only shows that one task's checks; `--json` (a real flag, hidden from --help)
    gives an exact test count regardless of which task is first, and -v's raw pytest output
    names every failed check, so this counts checks, not tasks, and reads each one's reason."""
    _base(learner)
    bug1_test = (learner / "work" / SLUG / "my_tests" / "test_task1_chunk_overlap.py").read_text()
    overrides = {name: bug1_test for n, (_, name, _) in checks.BUGS.items() if n != 1}
    ref.write_my_tests(learner, overrides)

    report_path = tmp_path / "report.json"
    r = course(learner, "check", SLUG, "--json", str(report_path))
    assert r.returncode == 1, r.stdout
    tests = json.loads(report_path.read_text())["modules"][0]["tests"]
    # 13 checks total (1 + 2+2+2+2 bug checks, + 4 of Task 6's, which _base() never sets up):
    # bug 1's own check and Task 6's env-stays-out-of-git check are the only two that can pass.
    assert tests == {"passed": 2, "total": 13}, tests

    v = course(learner, "check", SLUG, "-v")
    bug_checks = {
        "test_cosine_bug_is_fixed_and_documented", "test_recall_bug_is_fixed_and_documented",
        "test_truncation_bug_is_fixed_and_documented", "test_citation_bug_is_fixed_and_documented",
        "test_repeat_bug_is_fixed_and_documented", "test_parallel_tool_call_bug_is_fixed_and_documented",
        "test_retry_bug_is_fixed_and_documented", "test_cache_key_bug_is_fixed_and_documented",
    }
    failed = set(re.findall(r"^_+ (test_\S+) _+$", v.stdout, re.MULTILINE))
    assert bug_checks <= failed, (bug_checks - failed, v.stdout)
    # Each of the 8 fails for the SAME reason: caught on a desk with every other bug fixed (bug
    # 1's test asserts something none of the others' mutants make true), not a load error. Only
    # the raised exception's own line, not pytest's source-context echo of the same f-string
    # text just above it, so this counts failures once each, not the lines that mention it.
    reasons = re.findall(r"^E\s+course\.testing\.FriendlyFailure: (.*passes on a desk with "
                         r"ONLY.*)$", v.stdout, re.MULTILINE)
    assert len(reasons) == 8, (reasons, v.stdout)


BUGS_MD_CASES = [
    ("missing_file", lambda text: None, "I can't find"),
    ("missing_heading", lambda text: text.replace("## Bug 2:", "## Something 2:"), "no \"## Bug 2\""),
    ("missing_field", lambda text: text.replace(
        "**Fix:** Divided the dot product by the product of both vectors' norms.\n", ""),
     "missing its Fix"),
    ("h3_heading", lambda text: text.replace("## Bug 2:", "### bug 2:"), None),  # A9: tolerated
    ("colon_outside_bold", lambda text: text.replace("**Symptom:**", "**Symptom**:"), None),
    ("bullet_field", lambda text: text.replace("**Root cause:**", "- **Root cause:**"), None),
]


@pytest.mark.parametrize("name,mutate,message", BUGS_MD_CASES)
def test_bugs_md_parsing(learner, name, mutate, message):
    # _base() never satisfies Task 6 (no live run), so a tolerated variant is checked by Task 2
    # (which bug 2's mutated entry belongs to) passing, not by the whole module passing.
    _base(learner)
    text = mutate(ref.bugs_md())
    if text is None:
        (learner / "work" / SLUG / "BUGS.md").unlink()
    else:
        ref.write_bugs_md(learner, text=text)
    r = check(learner)
    if message is None:  # A9: tolerated variants still let Task 2's checks pass
        assert "✓ Task 2: Retrieval and metric bugs" in r.stdout, r.stdout
    else:
        assert r.returncode == 1, r.stdout
        assert message in r.stdout, r.stdout


# ---------------------------------------------------------------------------------------------
# Task 6: the live run


def test_task6_needs_run_jsonl_and_live_run(learner):
    _base(learner)
    r = check(learner)
    assert r.returncode == 1 and "✗ Task 6" in r.stdout, r.stdout
    assert "run.jsonl" in r.stdout, r.stdout
    ref.record_live_run(learner, commit=False)
    r = check(learner)
    assert r.returncode == 1 and "isn't committed yet" in r.stdout, r.stdout
    ref.record_live_run(learner, record_model="course-model")
    r = check(learner)
    assert r.returncode == 1 and "from a run on the course's fake model" in r.stdout, r.stdout
    ref.record_live_run(learner)
    r = check(learner)
    assert r.returncode == 0 and "✓ Task 6" in r.stdout, r.stdout


def test_task6_catches_a_question_that_hit_the_step_limit(learner):
    _base(learner)
    lines, calls = ref._transcript_and_record()
    for line in lines:
        if line.get("role") == "meta" and line.get("kind") == "answer":
            line["stopped"] = "step_limit"
    work = learner / "work" / SLUG
    work.mkdir(parents=True, exist_ok=True)
    (work / "run.jsonl").write_text("\n".join(json.dumps(t) for t in lines) + "\n")
    record = {"slug": SLUG, "when": ref.WHEN,
             "upstream_host": "generativelanguage.googleapis.com", "calls": calls}
    (work / "live_run.json").write_text(json.dumps(record, indent=2) + "\n")
    commit_all(learner, "a live run that hit the step limit")
    r = check(learner)
    assert r.returncode == 1 and "✗ Task 6" in r.stdout, r.stdout
    assert "step limit" in r.stdout, r.stdout
    assert "varied its arguments" in r.stdout, r.stdout  # A10


def test_task6_catches_a_mismatched_preview(learner):
    _base(learner)
    ref.record_live_run(learner, corrupt_preview=True)
    r = check(learner)
    assert r.returncode == 1 and "✗ Task 6" in r.stdout, r.stdout
    assert "isn't the start of run.jsonl" in r.stdout, r.stdout


# ---------------------------------------------------------------------------------------------
# A genuine run, through the real fake model server and the real live.py


def _env_for(base_url: str) -> dict:
    return {**os.environ, "LLM_BASE_URL": base_url, "LLM_API_KEY": "course-test-key",
           "LLM_MODEL": "course-model"}


def _write_env(work) -> None:
    (work / ".env").write_text("LLM_BASE_URL=http://127.0.0.1:8100/v1\n"
                               "LLM_API_KEY=course-test-key\nLLM_MODEL=course-model\n")


def test_live_py_runs_cleanly_against_the_fake_once_fixed(learner):
    """The real live.py (not an inline copy), against the real fake server, once every bug is
    fixed: all three questions finish, none hits the step limit, and run.jsonl is well-formed."""
    start(learner, SLUG)
    ref.apply_all_fixes(learner)
    work = learner / "work" / SLUG
    _write_env(work)
    with fake_llm(MODULE / "fake_llm.json") as llm:
        env = _env_for(llm.base_url)
        r = subprocess.run([sys.executable, str(work / "live.py")], cwd=work, env=env,
                           capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stdout + r.stderr
    lines = [json.loads(line) for line in (work / "run.jsonl").read_text().splitlines()]
    answers = [t for t in lines if t.get("role") == "meta" and t.get("kind") == "answer"]
    assert len(answers) == 3
    assert all(a.get("stopped") != "step_limit" for a in answers)
    calls = checks.assistant_lines(lines)
    assert len(calls) == 6


def _dry_run(work, *args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(work / "live.py"), "--dry-run", *args],
                          cwd=work, capture_output=True, text=True, timeout=30)


def _citation_count(stdout: str) -> int:
    return len(ast.literal_eval(re.search(r"citations: (\{.*\})", stdout).group(1)))


def _printed_word_count(stdout: str) -> int:
    return int(re.search(r"context \((\d+) words, budget \d+\)", stdout).group(1))


def _search_ranking(stdout: str) -> list[str]:
    block = re.search(r"search scores for '[^']*':\n((?:  .+\n)+)", stdout).group(1)
    return [line.split()[1] for line in block.splitlines()]


def test_dry_run_shows_bug_2_then_shows_it_gone(learner):
    """Spec-3: bug 2 (an unnormalised cosine) had no symptom a learner could see without reading
    search() in isolation -- --dry-run's new scored ranking makes it visible on the given desk's
    OWN existing KB, no new document needed: "shipping" ranks the long, mostly off-topic
    kb-refund chunk above the short, exact kb-shipping match, because a plain dot product grows
    with every repeated word -- and kb-shipping wins once bug 2 (alone) is fixed."""
    start(learner, SLUG)
    work = learner / "work" / SLUG
    given = _dry_run(work, "shipping")
    assert given.returncode == 0, given.stdout + given.stderr
    assert _search_ranking(given.stdout)[0] != "kb-shipping", given.stdout

    ref.apply_fix(learner, "retrieval.py", 2)  # bug 2 alone; bugs 1 and 3 untouched
    fixed = _dry_run(work, "shipping")
    assert fixed.returncode == 0, fixed.stdout + fixed.stderr
    assert _search_ranking(fixed.stdout)[0] == "kb-shipping", fixed.stdout


def test_dry_run_shows_bug_4_then_shows_it_gone(learner):
    """Task 3's own repro for the truncation bug: --dry-run on a small budget drops the question
    on the given desk, and keeps it once bug 4 is fixed -- within budget too, not just with the
    question back, since a half-fix that keeps the question but ignores the budget is a
    different, real bug (see test_half_fix_context_...). Needs no .env and no fake model."""
    start(learner, SLUG)
    work = learner / "work" / SLUG
    given = _dry_run(work, "refund policy", "--budget", "60")
    assert given.returncode == 0, given.stdout + given.stderr
    assert "Question: refund policy" not in given.stdout

    ref.apply_all_fixes(learner)
    fixed = _dry_run(work, "refund policy", "--budget", "60")
    assert fixed.returncode == 0, fixed.stdout + fixed.stderr
    assert "Question: refund policy" in fixed.stdout
    assert _printed_word_count(fixed.stdout) <= 60, fixed.stdout


def test_dry_run_shows_bug_5_then_shows_it_gone(learner):
    """Task 3's own repro for the citation bug: --dry-run's citations dict, at the default
    budget, has more entries than the context has real chunks on the given desk, and exactly
    one per real chunk once bug 5 is fixed."""
    start(learner, SLUG)
    work = learner / "work" / SLUG
    given = _dry_run(work, "refund policy")
    assert given.returncode == 0, given.stdout + given.stderr
    assert _citation_count(given.stdout) == 3

    ref.apply_all_fixes(learner)
    fixed = _dry_run(work, "refund policy")
    assert fixed.returncode == 0, fixed.stdout + fixed.stderr
    assert _citation_count(fixed.stdout) == 1


def test_ask_demo_shows_bug_9_then_shows_it_gone(learner):
    """Task 5's own repro for the cache bug: --ask, asked under a second --model, never reaches
    the fake model on the given desk, and does once bug 9 is fixed."""
    start(learner, SLUG)
    work = learner / "work" / SLUG
    args = ["How do I reset my password?", "--model", "model-a", "--model", "model-b"]
    with fake_llm(MODULE / "fake_llm.json") as llm:
        env = _env_for(llm.base_url)
        given = subprocess.run([sys.executable, str(work / "live.py"), "--ask", *args],
                               cwd=work, env=env, capture_output=True, text=True, timeout=30)
    assert given.returncode == 0, given.stdout + given.stderr
    assert "model='model-b': no model call" in given.stdout

    ref.apply_all_fixes(learner)
    with fake_llm(MODULE / "fake_llm.json") as llm:
        env = _env_for(llm.base_url)
        fixed = subprocess.run([sys.executable, str(work / "live.py"), "--ask", *args],
                               cwd=work, env=env, capture_output=True, text=True, timeout=30)
    assert fixed.returncode == 0, fixed.stdout + fixed.stderr
    assert "model='model-b': called the model" in fixed.stdout


def test_error_message_reads_a_list_wrapped_or_string_valued_error_body(learner):
    """Std-4: live.py's _error_message() used to crash (or just show the whole body) on a
    provider that wraps its error in a list ([{"error": {...}}]) or sends "error" as a plain
    string instead of {"message": ...} -- shapes modules/llm-api/starter/assistant.py already
    has to handle for the same reason. Imports the real live.py (not a copy) and calls the
    helper directly with a hand-built httpx.Response -- no network, no fake server needed,
    since the fake's own HTTPError.body() only ever produces the one OpenAI shape."""
    start(learner, SLUG)
    work = learner / "work" / SLUG
    script = (
        "import importlib.util, httpx\n"
        f"spec = importlib.util.spec_from_file_location('_live_under_test', {str(work / 'live.py')!r})\n"
        "mod = importlib.util.module_from_spec(spec)\n"
        "spec.loader.exec_module(mod)\n"
        "print(mod._error_message(httpx.Response(429, json=[{'error': {'message': 'slow down'}}])))\n"
        "print(mod._error_message(httpx.Response(429, json={'error': 'rate limited'})))\n"
    )
    r = subprocess.run([sys.executable, "-c", script], cwd=work, capture_output=True, text=True,
                       timeout=10)
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout.splitlines()
    assert out == ["slow down", "rate limited"], r.stdout + r.stderr


def test_ask_demo_shows_bug_8_attempt_count_then_shows_it_gone(learner):
    """Spec-3: bug 8 (retrying a 400) had no symptom a learner could see on its own -- the new
    per-attempt stderr print makes it visible: the fake's standing trigger-a-400 debug rule
    shows up as three "attempt N: 400" lines on the given desk, and one once retry_call() stops
    retrying a status that means the request itself is wrong."""
    start(learner, SLUG)
    work = learner / "work" / SLUG
    args = ["Test the retry-on-400 guard", "--model", "model-a"]
    with fake_llm(MODULE / "fake_llm.json") as llm:
        env = _env_for(llm.base_url)
        given = subprocess.run([sys.executable, str(work / "live.py"), "--ask", *args],
                               cwd=work, env=env, capture_output=True, text=True, timeout=30)
    assert len(re.findall(r"attempt \d+: 400", given.stderr)) == 3, given.stdout + given.stderr

    ref.apply_all_fixes(learner)
    with fake_llm(MODULE / "fake_llm.json") as llm:
        env = _env_for(llm.base_url)
        fixed = subprocess.run([sys.executable, str(work / "live.py"), "--ask", *args],
                               cwd=work, env=env, capture_output=True, text=True, timeout=30)
    assert len(re.findall(r"attempt \d+: 400", fixed.stderr)) == 1, fixed.stdout + fixed.stderr


def test_dry_run_needs_no_env_file_at_all(learner):
    """--dry-run must work before Task 6's .env even exists -- line 34's old eager KeyError on
    import is exactly the regression this guards."""
    start(learner, SLUG)
    work = learner / "work" / SLUG
    assert not (work / ".env").is_file()
    r = _dry_run(work, "refund policy")
    assert r.returncode == 0, r.stdout + r.stderr


def test_a_bare_question_with_neither_flag_exits_2_and_leaves_run_jsonl_alone(learner):
    """Std-5: a positional question given with NEITHER --dry-run nor --ask used to fall through
    to main(), silently overwriting run.jsonl with the real three-question run instead of doing
    anything with the question. Now it's parser.error(): exit 2, usage on stderr, run.jsonl
    untouched. --dry-run/--ask with no question at all is the other half of the same
    validation."""
    start(learner, SLUG)
    work = learner / "work" / SLUG
    (work / "run.jsonl").write_text('{"turn": 0, "role": "meta", "kind": "sentinel"}\n')
    before = (work / "run.jsonl").read_text()
    r = subprocess.run([sys.executable, str(work / "live.py"), "a bare question"], cwd=work,
                       capture_output=True, text=True, timeout=10)
    assert r.returncode == 2, r.stdout + r.stderr
    assert (work / "run.jsonl").read_text() == before

    r2 = subprocess.run([sys.executable, str(work / "live.py"), "--dry-run"], cwd=work,
                        capture_output=True, text=True, timeout=10)
    assert r2.returncode == 2, r2.stdout + r2.stderr
    assert (work / "run.jsonl").read_text() == before


def test_live_py_crashes_cleanly_on_the_unfixed_desk(learner):
    """Before Task 4's parallel-tool-call bug is fixed, the third question's second model call
    is refused with a 400 by the fake's own request validation -- the same way a real provider
    refuses it -- and live.py exits non-zero instead of hanging or silently losing the bug."""
    start(learner, SLUG)
    work = learner / "work" / SLUG
    _write_env(work)
    with fake_llm(MODULE / "fake_llm.json") as llm:
        env = _env_for(llm.base_url)
        r = subprocess.run([sys.executable, str(work / "live.py")], cwd=work, env=env,
                           capture_output=True, text=True, timeout=30)
    assert r.returncode != 0
    assert "400" in (r.stdout + r.stderr)


def test_live_py_loops_to_the_step_limit_on_the_unfixed_ticket_bug(learner):
    """Bug 6 unfixed, bug 7 fixed in isolation: the ticket question alone spins to the step
    limit and answers nothing -- but doesn't crash the run, since run_agent() always returns,
    even stopped. Bug 7 being fixed means the third (parallel-tool) question still completes."""
    start(learner, SLUG)
    ref.apply_fix(learner, "retrieval.py", 1, 2, 3)
    ref.apply_fix(learner, "agent.py", 4, 5, 7, 8, 9)  # bug 6 (ticket message + repeat) left out
    work = learner / "work" / SLUG
    _write_env(work)
    with fake_llm(MODULE / "fake_llm.json") as llm:
        env = _env_for(llm.base_url)
        r = subprocess.run([sys.executable, str(work / "live.py")], cwd=work, env=env,
                           capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stdout + r.stderr
    lines = [json.loads(line) for line in (work / "run.jsonl").read_text().splitlines()]
    answers = [t for t in lines if t.get("role") == "meta" and t.get("kind") == "answer"]
    assert len(answers) == 3
    q2 = next(a for a in answers if a.get("question") == 2)
    assert q2["stopped"] == "step_limit"
    q3 = next(a for a in answers if a.get("question") == 3)
    assert q3["stopped"] != "step_limit"


# ---------------------------------------------------------------------------------------------
# A1: a retried 429 shows up in run.jsonl, paired one to one with live_run.json's own record,
# through course.live's real recording proxy (not a hand-built fixture)

RETRY_SCRIPT = {
 "model": "course-model",
 "rules": [
  {"name": "flaky-then-ok", "when": {"last_role": "user", "has_tools": True},
   "replies": [{"error": {"status": 429, "message": "slow down"}},
              {"tool_calls": [{"name": "search_kb", "arguments": {"query": "password reset"}}]}]},
  {"name": "answer", "when": {"last_role": "tool"}, "reply": {"text": "Reset it in Settings."}},
 ],
}


def test_a_retried_429_is_logged_once_per_attempt_and_pairs_with_the_record(learner):
    start(learner, SLUG)
    ref.apply_all_fixes(learner)
    work = learner / "work" / SLUG
    _write_env(work)
    with fake_llm(RETRY_SCRIPT) as llm:
        proxy = live.start_proxy(llm.base_url)
        try:
            env = {**os.environ, "LLM_BASE_URL": proxy.base_url, "LLM_API_KEY": "course-test-key",
                  "LLM_MODEL": "course-model"}
            r = subprocess.run([sys.executable, str(work / "live.py")], cwd=work, env=env,
                               capture_output=True, text=True, timeout=30)
            calls = list(proxy.calls)
        finally:
            proxy.shutdown()
            proxy.server_close()
    assert r.returncode == 0, r.stdout + r.stderr
    lines = [json.loads(line) for line in (work / "run.jsonl").read_text().splitlines()]
    assistant_lines = checks.assistant_lines(lines)
    assert len(assistant_lines) == len(calls)
    statuses = [c["status"] for c in calls]
    assert 429 in statuses  # the retry actually happened
    for call, line in zip(calls, assistant_lines):
        assert line["status"] == call["status"]
        assert checks.reply_matches_preview(line["text"], call.get("reply_preview") or "")


def test_live_py_resolves_an_alternate_bug6_wording(learner):
    """fake_llm.json's "resolved" rule keys on "TK-100" (a real, always-present id), not this
    module's own reference phrasing -- so a learner's honestly-worded, differently-phrased fix
    for bug 6's message still lets Task 6's live run finish instead of looping."""
    start(learner, SLUG)
    ref.apply_fix(learner, "retrieval.py", 1, 2, 3)
    ref.apply_fix(learner, "agent.py", 4, 5, 7, 8, 9)  # bug 6's repeat-guard patch, applied below
    desk = learner / "work" / SLUG / "desk" / "agent.py"
    text = desk.read_text()
    text = text.replace(
        '        raise ToolError("invalid input")\n',
        '        raise ToolError(f"Unknown ticket {ticket_id!r}. Known tickets: '
        '{\', \'.join(sorted(TICKETS))}.")\n', 1)
    text = text.replace(
        "            # last_call: the previous (tool, arguments) pair\n"
        "            result = _call_tool(name, arguments, index)\n",
        '            if (name, raw_arguments) == last_call:\n'
        '                return AgentResult("Already tried that; stopping.", steps, citations,\n'
        '                                   stopped="repeat")\n'
        "            result = _call_tool(name, arguments, index)\n", 1)
    desk.write_text(text)
    work = learner / "work" / SLUG
    _write_env(work)
    with fake_llm(MODULE / "fake_llm.json") as llm:
        env = _env_for(llm.base_url)
        r = subprocess.run([sys.executable, str(work / "live.py")], cwd=work, env=env,
                           capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stdout + r.stderr
    lines = [json.loads(line) for line in (work / "run.jsonl").read_text().splitlines()]
    answers = [t for t in lines if t.get("role") == "meta" and t.get("kind") == "answer"]
    assert len(answers) == 3
    assert all(a.get("stopped") != "step_limit" for a in answers)


def test_live_py_resolves_a_substitute_and_continue_fix_naming_a_different_ticket(learner):
    """Spec-2: fake_llm.json used to resolve the ticket question only on the literal "TK-100",
    the reference fix's own wording -- so an equally valid error-and-continue fix that suggests
    a DIFFERENT real id ("TK-103") would substitute its error result, ask the model again, and
    still hit the step limit, only because the fake never recognised what it named. The ticket
    message itself (bug 6's other half) is left unfixed here, so "TK-103" only ever appears
    through the substituted result, never through get_ticket()'s own error text."""
    start(learner, SLUG)
    ref.apply_fix(learner, "retrieval.py", 1, 2, 3)
    ref.apply_fix(learner, "agent.py", 4, 5, 7, 8, 9)  # bug 6 left out; patched by hand below
    desk = learner / "work" / SLUG / "desk" / "agent.py"
    text = desk.read_text()
    text = text.replace(
        "            # last_call: the previous (tool, arguments) pair\n"
        "            result = _call_tool(name, arguments, index)\n",
        '            if (name, raw_arguments) == last_call:\n'
        '                result = json.dumps({"error": "That failed already; try TK-103 '
        'instead."})\n'
        '            else:\n'
        '                result = _call_tool(name, arguments, index)\n', 1)
    desk.write_text(text)
    work = learner / "work" / SLUG
    _write_env(work)
    with fake_llm(MODULE / "fake_llm.json") as llm:
        env = _env_for(llm.base_url)
        r = subprocess.run([sys.executable, str(work / "live.py")], cwd=work, env=env,
                           capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stdout + r.stderr
    lines = [json.loads(line) for line in (work / "run.jsonl").read_text().splitlines()]
    answers_a6 = [t for t in lines if t.get("role") == "meta" and t.get("kind") == "answer"]
    assert len(answers_a6) == 3
    assert all(a.get("stopped") != "step_limit" for a in answers_a6)
