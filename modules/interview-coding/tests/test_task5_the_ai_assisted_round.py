"""The AI-assisted round"""

import re

from _checks import (
    KVSTORE_FIXED_SOURCE, KVSTORE_PROBES, SINGLE_BUG_VARIANTS, TASK5, kvstore_tests_failed_to_load,
    run_kvstore_tests, run_kvstore_tests_against, solution,
)

from course.testing import expect, fail, get_function, work_dir

VERIFY_HEADINGS = ("What I asked", "What I checked", "What I rejected")
MIN_WORDS_PER_SECTION = 8


def test_your_tests_fail_on_the_kvstore_you_were_given():
    """your test_kvstore.py fails on the given, buggy kvstore.py"""
    code, output = run_kvstore_tests(use_given=True)
    if code == "missing":
        fail("I can't find work/interview-coding/test_kvstore.py yet. Write tests for KVStore's "
             "nested transactions first -- they should fail on the file you were given.",
             see=TASK5)
    if code is None:
        fail("Your test_kvstore.py took too long against the kvstore.py you were given, and was "
             "stopped. Is there a loop that never ends?", see=TASK5)
    if kvstore_tests_failed_to_load(code):
        tail = "\n".join(output.strip().splitlines()[-12:])
        fail(f"Your test_kvstore.py couldn't even be loaded against the kvstore.py you were "
             f"given -- pytest never got as far as running a single test:\n{tail}\nThat's a "
             "mistake in test_kvstore.py itself (a typo, a bad import), not a bug in "
             "kvstore.py. Fix test_kvstore.py and try again.", see=TASK5)
    if code == 0:
        fail("Your test_kvstore.py passes on the kvstore.py you were given -- every test is "
             "green, so none of them has actually found its three bugs yet. Test nested "
             "transactions (a begin() inside a begin()): that's the only way any of the three "
             "bugs ever shows up. See the hints if you're stuck on where to look.", see=TASK5)
    if "collected 0 items" in output or "no tests ran" in output.lower():
        fail("pytest collected no tests at all from your test_kvstore.py. Write at least one "
             "test function, named test_...().", see=TASK5)


def test_your_tests_pass_on_your_own_kvstore():
    """your test_kvstore.py passes on your own, fixed kvstore.py"""
    code, output = run_kvstore_tests(use_given=False)
    if code == "missing":
        fail("I can't find work/interview-coding/test_kvstore.py yet. Write tests for KVStore's "
             "nested transactions first -- they should fail on the file you were given.",
             see=TASK5)
    if code is None:
        fail("Your test_kvstore.py took too long against your own kvstore.py, and was stopped. "
             "Is there a loop that never ends?", see=TASK5)
    if kvstore_tests_failed_to_load(code):
        tail = "\n".join(output.strip().splitlines()[-12:])
        fail(f"test_kvstore.py and kvstore.py couldn't even be loaded together -- pytest never "
             f"got as far as running a single test:\n{tail}\nThe lines above name where it "
             "broke (either file).", see=TASK5)
    if code != 0:
        tail = "\n".join(output.strip().splitlines()[-12:])
        # Which file is really wrong? Run the same tests against a KVStore that's known to
        # behave correctly (just not the learner's own file): if THAT'S also red, the test is
        # checking something the class never promised, not a real bug in kvstore.py.
        base_code, _ = run_kvstore_tests_against(KVSTORE_FIXED_SOURCE)
        if base_code != 0:
            fail(f"Your own test_kvstore.py fails on your own kvstore.py:\n{tail}\nIt also "
                 "fails on a KVStore that behaves correctly, so at least one test is checking "
                 "something your class doesn't actually promise, not a real bug in kvstore.py.",
                 see=TASK5)
        fail(f"Your own test_kvstore.py fails on your own kvstore.py:\n{tail}\nFix kvstore.py "
             "until your tests pass.", see=TASK5)


def test_kvstore_actually_fixes_all_three_bugs():
    """your fixed kvstore.py really fixes all three bugs, not just enough to fool your own test"""
    module = solution("kvstore.py")
    KVStore = get_function(module, "KVStore")
    for name, (probe, expected, message) in KVSTORE_PROBES.items():
        try:
            got = probe(KVStore)
        except Exception as exc:  # noqa: BLE001 - report exactly what broke
            fail(f"Running a nested-transaction check against your KVStore crashed with "
                 f"{type(exc).__name__}: {exc}. {message}", see=TASK5)
        expect(got == expected, f"{message} (got {got!r}, expected {expected!r})", see=TASK5)


def test_your_tests_catch_each_bug_on_its_own():
    """your test_kvstore.py catches each bug on its own, not just the given file's combination.

    The three bugs interact, so tests that only work against all three at once could still be
    missing one of them on its own. First, healthy() (python-testing's pattern): your tests
    must all PASS on a correctly-behaved KVStore that isn't your own file, or they're testing
    something the class doesn't promise, and "catches a bug" wouldn't mean anything."""
    base_code, base_output = run_kvstore_tests_against(KVSTORE_FIXED_SOURCE)
    if base_code == "missing":
        fail("I can't find work/interview-coding/test_kvstore.py yet.", see=TASK5)
    if base_code is None:
        fail("Your test_kvstore.py took too long against a correctly-behaved KVStore (not your "
             "own file), and was stopped. Is there a loop that never ends?", see=TASK5)
    if kvstore_tests_failed_to_load(base_code):
        tail = "\n".join(base_output.strip().splitlines()[-12:])
        fail(f"Your test_kvstore.py couldn't even be loaded against a correctly-behaved "
             f"KVStore:\n{tail}\nThat's a mistake in test_kvstore.py itself (a typo, a bad "
             "import).", see=TASK5)
    if base_code == 5:
        fail("pytest collected no tests at all from your test_kvstore.py. Write at least one "
             "test function, named test_...().", see=TASK5)
    if base_code != 0:
        tail = "\n".join(base_output.strip().splitlines()[-12:])
        fail(f"Your test_kvstore.py fails on a KVStore that behaves correctly, but isn't your "
             f"own file:\n{tail}\nThat means at least one test checks something your own class "
             "happens to do that begin()/commit()/abort()/get()/set() don't actually promise. "
             "Test only what the class's own docstring says.", see=TASK5)
    missed = []
    for name, kv_source in SINGLE_BUG_VARIANTS.items():
        _, _, message = KVSTORE_PROBES[name]
        code, output = run_kvstore_tests_against(kv_source)
        if code is None:
            fail("Your test_kvstore.py took too long on one of three variants, each with only "
                 "one of the three bugs put back, and was stopped. Is there a loop that never "
                 "ends?", see=TASK5)
        if kvstore_tests_failed_to_load(code):
            tail = "\n".join(output.strip().splitlines()[-12:])
            fail(f"Your test_kvstore.py couldn't even be loaded, on one of three variants each "
                 f"with only one of the three bugs put back:\n{tail}\nThat's a mistake in "
                 "test_kvstore.py itself.", see=TASK5)
        if code != 1:
            missed.append(message)
    expect(not missed, "Your tests still pass on a kvstore.py that breaks one of these rules, "
           "one at a time, with the other two already fixed -- add a test that fails there: "
           + " ".join(missed), see=TASK5)


def _sections(text: str) -> dict[str, list[str]]:
    out, name = {}, None
    for line in text.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            name = m.group(1).strip()
            out[name] = []
        elif name is not None:
            out[name].append(line)
    return out


def test_verify_md_explains_what_you_asked_checked_and_rejected():
    """VERIFY.md has the three required sections, each with a real sentence, not a placeholder"""
    path = work_dir() / "VERIFY.md"
    if not path.is_file():
        fail("I can't find work/interview-coding/VERIFY.md yet. Write it under three headings: "
             "## What I asked, ## What I checked, ## What I rejected.", see=TASK5)
    sections = _sections(path.read_text(encoding="utf-8-sig"))
    by_lower = {k.lower(): v for k, v in sections.items()}
    for heading in VERIFY_HEADINGS:
        body = by_lower.get(heading.lower())
        if body is None:
            fail(f'VERIFY.md has no "## {heading}" section. Keep all three headings, worded '
                 "exactly as the lesson shows them.", see=TASK5)
        words = " ".join(body).split()
        if len(words) < MIN_WORDS_PER_SECTION:
            fail(f'VERIFY.md\'s "## {heading}" section is too short ({len(words)} word(s)) to '
                 "be a real sentence or two. Say what actually happened, not a placeholder.",
                 see=TASK5)
