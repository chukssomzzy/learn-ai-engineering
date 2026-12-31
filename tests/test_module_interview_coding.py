"""interview-coding: the module's checks, each kata's starter, and its given files."""

from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest
from helpers import ROOT, course, load_checks, start

from course.testing import fake_llm
from solutions import interview_coding as ref

SLUG = "interview-coding"
MODULE = ROOT / "modules" / SLUG


def check(learner):
    return course(learner, "check", SLUG)


# ---------------------------------------------------------------------------------------------
# The module's files


def test_module_tests_never_skip():
    """Skipped checks count as passed, so a module check must never skip."""
    for f in (MODULE / "tests").glob("*.py"):
        assert "skip" not in f.read_text().lower(), f.name


def test_curriculum_entry():
    text = (ROOT / "curriculum.toml").read_text()
    entry = text.split(f'slug = "{SLUG}"', 1)[1].split("[[module]]", 1)[0]
    assert 'track = "Interview prep"' in entry
    assert 'requires = ["interview-loop"]' in entry
    assert "optional = true" in entry
    assert 'live = "uv run python work/interview-coding/live.py"' in entry


def test_task_titles_match_the_lesson():
    """Every task test file's first docstring line names a real "### Task N: <title>" heading."""
    import ast
    import re

    lesson = (MODULE / "lesson.md").read_text()
    headings = dict(re.findall(r"^### Task (\d+): (.+)$", lesson, re.MULTILINE))
    for f in sorted((MODULE / "tests").glob("test_task*.py")):
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text()))
        assert title == headings.get(number), (
            f"{f.name}: docstring {title!r} doesn't match lesson.md's Task {number} heading "
            f"{headings.get(number)!r}")


def test_the_given_kvstore_still_fails_at_least_two_of_the_three_probes():
    """starter/kvstore.py (what a learner's own tests must catch) is the course's own fixture,
    unmodified: if this ever goes green on more probes than it should, the kata no longer tests
    what the lesson says it does. (abort's and set's bugs interact: with every bug still in
    place, get's own probe happens to come out right anyway -- that's fine, it's abort's and
    set's probes that must catch this file.)"""
    import importlib.util

    given_path = MODULE / "starter" / "kvstore.py"
    spec = importlib.util.spec_from_file_location("given_kvstore", given_path)
    given = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(given)
    sys.path.insert(0, str(MODULE / "tests"))
    try:
        from _checks import KVSTORE_PROBES
    finally:
        sys.path.remove(str(MODULE / "tests"))
    caught = [name for name, (probe, expected, _msg) in KVSTORE_PROBES.items()
             if probe(given.KVStore) != expected]
    always_caught = ("abort_fully_closes_its_transaction",
                     "nested_writes_stay_inside_their_own_transaction")
    for name in always_caught:
        assert name in caught, (f"the given kvstore.py no longer fails its '{name}' probe: it's "
                                f"supposed to, every time, on the unmodified file")


def test_each_single_bug_variant_fails_exactly_its_own_probe():
    """SINGLE_BUG_VARIANTS puts back exactly one of the three bugs per variant, keyed by the
    KVSTORE_PROBES entry it's there to trip: each must fail that one probe, and pass the other
    two -- a `.replace()` that silently matched nothing (or the wrong thing) would otherwise
    pass this module's own tests forever."""
    sys.path.insert(0, str(MODULE / "tests"))
    try:
        from _checks import KVSTORE_PROBES, SINGLE_BUG_VARIANTS
    finally:
        sys.path.remove(str(MODULE / "tests"))
    assert set(SINGLE_BUG_VARIANTS) == set(KVSTORE_PROBES)
    for probe_name, kv_source in SINGLE_BUG_VARIANTS.items():
        namespace = {}
        exec(compile(kv_source, probe_name, "exec"), namespace)
        KVStore = namespace["KVStore"]
        broken = {name for name, (probe, expected, _msg) in KVSTORE_PROBES.items()
                 if probe(KVStore) != expected}
        assert broken == {probe_name}, (
            f"{probe_name} should fail exactly its own probe, but failed {broken!r} instead")


def test_starting_without_the_required_module_only_warns(learner):
    """`requires` names interview-loop: starting still works, with a heads-up, not a crash."""
    r = course(learner, "start", SLUG)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "isn't complete yet" in r.stdout and "Traceback" not in r.stderr
    assert (learner / "work" / SLUG / "top_k.py").is_file()


# ---------------------------------------------------------------------------------------------
# The reference solution, through the CLI


def test_unwritten_starter_is_explained(learner):
    start(learner, SLUG)
    r = check(learner)
    assert r.returncode == 1
    assert "isn't written yet" in r.stdout or "NotImplementedError" in r.stdout
    assert "Task 1: Top-k cosine search" in r.stdout


def test_reference_solution_passes_every_required_task(learner):
    """solve_required() (Tasks 1-6) passes, leaving Tasks 7-8 (optional) unwritten: an optional
    task left unwritten doesn't block completion, the way interview-loop's doesn't either."""
    start(learner, SLUG)
    ref.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "6/6 tasks done" in r.stdout, r.stdout
    for n in range(1, 7):
        assert f"✓ Task {n}" in r.stdout, r.stdout


# ---------------------------------------------------------------------------------------------
# Likely mistakes, one rule at a time: each kata's file gets one wrong part, everything else
# stays the reference solution's correct version.


def _base(learner):
    start(learner, SLUG)
    ref.solve_required(learner)


TOP_K_NO_DIMENSION_CHECK = ref.TOP_K_PY.replace(
    '    if any(len(v) != len(query) for v in vectors):\n'
    '        raise ValueError("every vector must be the same length as the query")\n', "")

TOP_K_ZERO_DIVISION = ref.TOP_K_PY.replace(
    "    if na == 0 or nb == 0:\n        return 0.0\n", "")

CHUNKER_NO_OVERLAP_CHECK = ref.CHUNKER_PY.replace(
    "    if overlap < 0 or overlap >= max_tokens:\n"
    '        raise ValueError("overlap must be smaller than max_tokens")\n', "")

CHUNKER_IGNORES_SENTENCES = ref.CHUNKER_PY.replace(
    "    pieces = []\n"
    "    for sentence in split_sentences(text):\n"
    "        if count_tokens(sentence) <= budget:\n"
    "            pieces.append(sentence)\n"
    "        else:\n"
    "            pieces.extend(_hard_split(sentence, budget))\n",
    "    pieces = _hard_split(text, budget)\n")

CHUNKER_FAKES_THE_OVERLAP = ref.CHUNKER_PY.replace(
    "        if count_tokens(text[-length:]) <= overlap:\n"
    "            return text[-length:]\n",
    "        if count_tokens(text[-length:]) <= overlap:\n"
    '            return "X" * length\n')

RETRY_ALSO_RETRIES_400 = ref.RETRY_PY.replace(
    "    return status is None or status == 429 or 500 <= status < 600\n",
    "    return status is None or status == 400 or status == 429 or 500 <= status < 600\n")

RETRY_IGNORES_CAP = ref.RETRY_PY.replace(
    "    return rand.uniform(0, min(cap, base * 2 ** attempt))\n",
    "    return rand.uniform(0, base * 2 ** attempt)\n")

RETRY_SKIPS_JITTER = ref.RETRY_PY.replace(
    "    return rand.uniform(0, min(cap, base * 2 ** attempt))\n",
    "    return min(cap, base * 2 ** attempt)\n")

RETRY_SLEEPS_AFTER_LAST_ATTEMPT = ref.RETRY_PY.replace(
    "            last = err\n"
    "            if attempt == attempts - 1:\n"
    "                raise\n"
    "            delay = err.retry_after if err.retry_after is not None else backoff_delay(\n"
    "                attempt, base, cap, rand)\n"
    "            sleep(delay)\n"
    "    raise last\n",
    "            last = err\n"
    "            delay = err.retry_after if err.retry_after is not None else backoff_delay(\n"
    "                attempt, base, cap, rand)\n"
    "            sleep(delay)\n"
    "            if attempt == attempts - 1:\n"
    "                raise\n"
    "    raise last\n")

RATELIMITER_NO_CAP = ref.RATELIMITER_PY.replace(
    "        tokens = min(self.capacity, tokens + (now - last) * self.rate)\n",
    "        tokens = tokens + (now - last) * self.rate\n")

RATELIMITER_TRUNCATES_REFILL = ref.RATELIMITER_PY.replace(
    "        tokens = min(self.capacity, tokens + (now - last) * self.rate)\n",
    "        tokens = min(self.capacity, tokens + int((now - last) * self.rate))\n")

STREAM_DECODES_EACH_CHUNK_ALONE = ref.STREAM_PY.replace(
    "def parse_sse(byte_chunks) -> list:\n"
    "    buffer = b\"\"\n"
    "    data_lines = []\n"
    "    for piece in byte_chunks:\n"
    "        buffer += piece\n"
    "        while b\"\\n\" in buffer:\n"
    "            raw_line, buffer = buffer.split(b\"\\n\", 1)\n"
    "            line = raw_line.rstrip(b\"\\r\").decode(\"utf-8\")\n",
    "def parse_sse(byte_chunks) -> list:\n"
    "    buffer = b\"\"\n"
    "    data_lines = []\n"
    "    for piece in byte_chunks:\n"
    "        buffer += piece\n"
    "        while b\"\\n\" in buffer:\n"
    "            raw_line, buffer = buffer.split(b\"\\n\", 1)\n"
    "            line = piece.rstrip(b\"\\r\").decode(\"utf-8\", \"ignore\")\n")

_TOOL_SLOT_LINE = ("                slot = tools.setdefault(idx, {\"id\": None, \"name\": None, "
                   "\"arguments\": \"\"})\n")
STREAM_TOOL_CALLS_BY_ARRIVAL_ORDER = ref.STREAM_PY.replace(
    "            for call in delta.get(\"tool_calls\") or []:\n"
    "                idx = call.get(\"index\", 0)\n" + _TOOL_SLOT_LINE,
    "            for position, call in enumerate(delta.get(\"tool_calls\") or []):\n"
    "                idx = position\n" + _TOOL_SLOT_LINE)

STREAM_CRASHES_ON_NULL_CONTENT = ref.STREAM_PY.replace(
    "            if delta.get(\"content\"):\n"
    "                text_parts.append(delta[\"content\"])\n",
    "            text_parts.append(delta.get(\"content\", \"\"))\n")

TEST_KVSTORE_NOT_NESTED = '''"""A test_kvstore.py that never actually nests a transaction."""

import kvstore


def test_set_and_commit_round_trips():
    kv = kvstore.KVStore()
    kv.begin()
    kv.set("x", 1)
    kv.commit()
    assert kv.get("x") == 1
'''

KVSTORE_ONLY_TWO_OF_THREE_BUGS_FIXED = ref.KVSTORE_FIXED_PY.replace(
    "    def get(self, key, default=None):\n"
    "        for layer in reversed(self._stack):\n",
    "    def get(self, key, default=None):\n"
    "        for layer in self._stack:\n")

TEST_KVSTORE_SYNTAX_ERROR = '''"""A test_kvstore.py with a syntax error -- never even collected."""

import kvstore


def test_nested_get_sees_the_inner_write(:
    pass
'''

# A test that expects something the KVStore contract never promised -- a "bug" it would "catch"
# on every variant below, including a correctly-behaved one, so it must never count as a catch.
TEST_KVSTORE_WRONG_EXPECTATION = '''"""A test that expects a value the contract never promised."""

import kvstore


def test_missing_key_returns_a_sentinel_string():
    kv = kvstore.KVStore()
    assert kv.get("missing") == "not found"
'''

# A kvstore.py (the learner's own) with one extra method the contract never mentions, and a
# test_kvstore.py that relies on it: passes on the learner's own file (it has depth()), but
# must still be refused, since it fails on the course's own baseline (which doesn't).
KVSTORE_WITH_EXTRA_DEPTH_METHOD = ref.KVSTORE_FIXED_PY + '''
    def depth(self) -> int:
        return len(self._stack)
'''

TEST_KVSTORE_WITH_DEPTH_CHECK = ref.TEST_KVSTORE_PY + '''

def test_depth_counts_open_transactions():
    kv = kvstore.KVStore()
    kv.begin()
    kv.begin()
    assert kv.depth() == 2
'''

# The same tests, minus the one that would catch the single "get reads forward" bug on its own.
TEST_KVSTORE_MISSING_GET_CHECK = ref.TEST_KVSTORE_PY.replace(
    'def test_nested_get_sees_the_inner_write():\n'
    '    kv = kvstore.KVStore()\n'
    '    kv.begin()\n'
    '    kv.set("x", 1)\n'
    '    kv.begin()\n'
    '    kv.set("x", 2)\n'
    '    assert kv.get("x") == 2\n\n\n', "")

# retry() re-raises the original HTTPError in both places; this wraps it in something else, the
# way a learner's own retry() might when it forgets the bare `raise`.
RETRY_WRAPS_FAILURE_IN_RUNTIMEERROR = ref.RETRY_PY.replace(
    "            if not is_retryable(err.status):\n"
    "                raise\n",
    "            if not is_retryable(err.status):\n"
    "                raise RuntimeError(str(err))\n"
).replace(
    "            if attempt == attempts - 1:\n"
    "                raise\n",
    "            if attempt == attempts - 1:\n"
    "                raise RuntimeError(str(err))\n")


MISTAKES = {
    "top_k_no_dimension_check": (
        lambda learner: ref.write_top_k(learner, text=TOP_K_NO_DIMENSION_CHECK),
        "Task 1", "instead of raising"),
    "top_k_divides_by_zero": (
        lambda learner: ref.write_top_k(learner, text=TOP_K_ZERO_DIVISION),
        "Task 1", "crashed with ZeroDivisionError"),
    "chunker_no_overlap_check": (
        lambda learner: ref.write_chunker(learner, text=CHUNKER_NO_OVERLAP_CHECK),
        "Task 7", "instead of raising"),
    "chunker_ignores_sentence_boundaries": (
        lambda learner: ref.write_chunker(learner, text=CHUNKER_IGNORES_SENTENCES),
        "Task 7", "every chunk should end right after a sentence"),
    "chunker_fakes_the_overlap": (
        lambda learner: ref.write_chunker(learner, text=CHUNKER_FAKES_THE_OVERLAP),
        "Task 7", "overlap must actually repeat the previous chunk's end"),
    "retry_also_retries_a_400": (
        lambda learner: ref.write_retry(learner, text=RETRY_ALSO_RETRIES_400),
        "Task 2", "is_retryable(400)"),
    "retry_ignores_the_cap": (
        lambda learner: ref.write_retry(learner, text=RETRY_IGNORES_CAP),
        "Task 2", "rand.uniform(0,"),
    "retry_skips_the_jitter": (
        lambda learner: ref.write_retry(learner, text=RETRY_SKIPS_JITTER),
        "Task 2", "didn't call"),
    "retry_sleeps_after_the_last_attempt": (
        lambda learner: ref.write_retry(learner, text=RETRY_SLEEPS_AFTER_LAST_ATTEMPT),
        "Task 2", "never after the last attempt"),
    "retry_wraps_the_error_instead_of_re_raising_it": (
        lambda learner: ref.write_retry(learner, text=RETRY_WRAPS_FAILURE_IN_RUNTIMEERROR),
        "Task 2", "raised RuntimeError"),
    "ratelimiter_refill_ignores_capacity": (
        lambda learner: ref.write_ratelimiter(learner, text=RATELIMITER_NO_CAP),
        "Task 3", "never goes above capacity"),
    "ratelimiter_truncates_fractional_refill": (
        lambda learner: ref.write_ratelimiter(learner, text=RATELIMITER_TRUNCATES_REFILL),
        "Task 3", "0.4 tokens should have refilled"),
    "stream_decodes_each_chunk_alone": (
        lambda learner: ref.write_stream(learner, text=STREAM_DECODES_EACH_CHUNK_ALONE),
        "Task 4", "crashed with"),
    "stream_tool_calls_by_arrival_order": (
        lambda learner: ref.write_stream(learner, text=STREAM_TOOL_CALLS_BY_ARRIVAL_ORDER),
        "Task 4", "reassembling by index"),
    "stream_crashes_on_null_content": (
        lambda learner: ref.write_stream(learner, text=STREAM_CRASHES_ON_NULL_CONTENT),
        "Task 4", "crashed with"),
}


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(learner, name):
    """Each mutant's own task fails with its own message. The chunker (Task 7) is optional, so
    a broken chunker is shown as the next unfinished task, but doesn't fail the module."""
    setup, task, message = MISTAKES[name]
    _base(learner)
    setup(learner)
    r = check(learner)
    if name.startswith("chunker_"):
        assert r.returncode == 0, r.stdout
        assert f"✗ {task} (optional)" in r.stdout, r.stdout
    else:
        assert r.returncode == 1, r.stdout
        assert f"✗ {task}" in r.stdout, r.stdout
    assert message in r.stdout, r.stdout


def test_a_shallow_test_kvstore_does_not_pass_task_5(learner):
    """A test_kvstore.py that never nests a transaction can't catch any of the three bugs, so
    it passes on the given file -- which Task 5 must refuse."""
    _base(learner)
    ref.write_test_kvstore(learner, text=TEST_KVSTORE_NOT_NESTED)
    r = check(learner)
    assert r.returncode == 1 and "✗ Task 5: The AI-assisted round" in r.stdout, r.stdout
    assert "none of them has actually found its three bugs yet" in r.stdout, r.stdout


def test_fixing_only_two_of_three_bugs_still_fails_task_5(learner):
    """Even if the learner's own (nested-transaction) tests happen to pass on a partial fix,
    the course's own probes still catch the bug that's left."""
    _base(learner)
    ref.write_kvstore(learner, text=KVSTORE_ONLY_TWO_OF_THREE_BUGS_FIXED)
    r = check(learner)
    assert r.returncode == 1 and "✗ Task 5: The AI-assisted round" in r.stdout, r.stdout
    assert "INNERMOST open transaction first" in r.stdout, r.stdout


def test_a_test_kvstore_with_a_syntax_error_is_reported_as_a_load_error(learner):
    """test_kvstore.py that can't even be collected (a typo) is told so plainly, and the
    message doesn't blame kvstore.py for it."""
    _base(learner)
    ref.write_test_kvstore(learner, text=TEST_KVSTORE_SYNTAX_ERROR)
    r = check(learner)
    assert r.returncode == 1 and "✗ Task 5: The AI-assisted round" in r.stdout, r.stdout
    assert "couldn't even be loaded" in r.stdout, r.stdout
    assert "Fix kvstore.py" not in r.stdout, r.stdout


def test_catching_each_bug_on_its_own_needs_a_test_kvstore_too(learner):
    """With no test_kvstore.py at all, the single-bug-variant check says so plainly, instead of
    reporting it as a test that fails on a correctly-behaved KVStore."""
    _base(learner)
    (learner / "work" / SLUG / "test_kvstore.py").unlink()
    r = check(learner)
    assert r.returncode == 1 and "✗ Task 5: The AI-assisted round" in r.stdout, r.stdout
    assert "I can't find work/interview-coding/test_kvstore.py yet" in r.stdout, r.stdout
    assert "behaves correctly" not in r.stdout, r.stdout


def test_a_test_that_expects_the_wrong_thing_is_refused_before_bug_hunting(learner):
    """A test_kvstore.py that fails even on a correctly-behaved KVStore (one that isn't the
    learner's own file) is refused outright -- it's testing something the contract never
    promised, so "catches a bug" wouldn't mean anything, on the given file or any variant."""
    _base(learner)
    ref.write_test_kvstore(learner, text=TEST_KVSTORE_WRONG_EXPECTATION)
    r = check(learner)
    assert r.returncode == 1 and "✗ Task 5: The AI-assisted round" in r.stdout, r.stdout
    assert "KVStore that behaves correctly" in r.stdout, r.stdout
    assert "class's own docstring" in r.stdout, r.stdout
    # Also fails against your own, correctly-fixed kvstore.py (the test's expectation is
    # just wrong) -- don't blame kvstore.py for that.
    assert "Fix kvstore.py" not in r.stdout, r.stdout


def test_relying_on_a_method_only_your_own_kvstore_has_is_still_refused(learner):
    """A kvstore.py with an extra method the contract never mentions, and a test_kvstore.py
    that relies on it, passes "your tests pass on your own kvstore.py" (it does have the
    method) -- but the baseline check still refuses it, since the method isn't there on the
    course's own correctly-behaved KVStore."""
    _base(learner)
    ref.write_kvstore(learner, text=KVSTORE_WITH_EXTRA_DEPTH_METHOD)
    ref.write_test_kvstore(learner, text=TEST_KVSTORE_WITH_DEPTH_CHECK)
    r = check(learner)
    assert r.returncode == 1 and "✗ Task 5: The AI-assisted round" in r.stdout, r.stdout
    assert "✓ your test_kvstore.py passes on your own, fixed kvstore.py" in r.stdout, r.stdout
    assert "KVStore that behaves correctly" in r.stdout, r.stdout


def test_catching_each_bug_names_the_one_its_tests_actually_miss(learner):
    """A test_kvstore.py that's missing the one test that would catch "get reads the stack
    forward" on its own is told that get() doesn't check the innermost transaction first, even
    though it still fails on the given (all-three-bugs) file and passes on the learner's own
    fixed kvstore.py."""
    _base(learner)
    ref.write_test_kvstore(learner, text=TEST_KVSTORE_MISSING_GET_CHECK)
    r = check(learner)
    assert r.returncode == 1 and "✗ Task 5: The AI-assisted round" in r.stdout, r.stdout
    assert "INNERMOST open transaction first" in r.stdout, r.stdout
    assert "empty it out" not in r.stdout, r.stdout  # abort's bug is still caught: not missed
    assert "must leave the outer" not in r.stdout, r.stdout  # nor is set's


def test_verify_md_needs_all_three_headings(learner):
    _base(learner)
    ref.write_verify(learner, text=ref.VERIFY_MD.split("## What I rejected")[0])
    r = check(learner)
    assert r.returncode == 1 and "✗ Task 5: The AI-assisted round" in r.stdout, r.stdout
    assert "What I rejected" in r.stdout, r.stdout


def test_verify_md_rejects_placeholder_sections(learner):
    _base(learner)
    ref.write_verify(learner, text="## What I asked\n...\n\n## What I checked\n...\n\n"
                     "## What I rejected\n...\n")
    r = check(learner)
    assert r.returncode == 1 and "✗ Task 5: The AI-assisted round" in r.stdout, r.stdout
    assert "too short" in r.stdout, r.stdout


def test_reference_solution_passes_task_6(learner):
    """solve_required() (Tasks 1-6) passes Task 6 too: a matching streams.jsonl/live_run.json
    pair, committed, from what reads as a real model. Task 7 (the chunker, optional) is left
    unwritten, and shows as the next, unfinished task -- without blocking completion
    (returncode 0)."""
    start(learner, SLUG)
    ref.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✓ Task 6: Run it on a real model" in r.stdout, r.stdout
    assert "✗ Task 7 (optional): A chunker" in r.stdout, r.stdout
    assert "Task 8 (optional): Eval metrics" in r.stdout, r.stdout
    assert "✗ Task 8" not in r.stdout, r.stdout


def test_skipping_the_optional_chunker_still_completes_the_module(learner):
    """A learner who never touches the optional chunker still completes the module: every
    required task passing is enough, whether or not Task 7 was ever started."""
    start(learner, SLUG)
    ref.solve_required(learner)
    chunker_text = (learner / "work" / SLUG / "chunker.py").read_text()
    assert "raise NotImplementedError" in chunker_text  # still the untouched starter
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "6/6 tasks done" in r.stdout, r.stdout
    assert "✗ Task 7 (optional): A chunker" in r.stdout, r.stdout


def test_reference_solution_passes_every_task_including_optional(learner):
    """solve() (Tasks 1-8) is fully green, Tasks 7 and 8 included."""
    start(learner, SLUG)
    ref.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
    assert "✓ Task 7 (optional): A chunker" in r.stdout, r.stdout
    assert "✓ Task 8 (optional): Eval metrics" in r.stdout, r.stdout


# ---------------------------------------------------------------------------------------------
# A genuine run of the given live.py, through course.live's own recording proxy, pairs the way
# Task 6's check expects -- not just solutions.interview_coding's hand-built record_live_run()
# fixture, which builds its preview with a copy of the same formula and so can't catch a real
# disagreement between live.py's output and _checks.py's pairing logic.


def _run_live(base_url, tmp_path):
    """The shipped live.py, for real, against `base_url`, through the reference retry(),
    TokenBucket and parse_sse()/assemble() (copied in beside it, since live.py imports them as
    sibling modules): (exit code, streams.jsonl's lines)."""
    (tmp_path / "retry.py").write_text(ref.RETRY_PY)
    (tmp_path / "ratelimiter.py").write_text(ref.RATELIMITER_PY)
    (tmp_path / "stream.py").write_text(ref.STREAM_PY)
    (tmp_path / "live.py").write_text((MODULE / "starter" / "live.py").read_text())
    env = {**os.environ, "LLM_BASE_URL": base_url, "LLM_API_KEY": "course-test-key",
           "LLM_MODEL": "course-model"}
    r = subprocess.run([sys.executable, str(tmp_path / "live.py")], cwd=tmp_path, env=env,
                       capture_output=True, text=True, timeout=30)
    out = tmp_path / "streams.jsonl"
    lines = [json.loads(line) for line in out.read_text().splitlines()] if out.is_file() else []
    return r, lines


def test_a_real_run_through_the_proxy_pairs_with_its_own_record(tmp_path):
    """Drive the given live.py through course.live.start_proxy, the same recording proxy
    `course live` uses: _checks.py's pairing and masking logic must agree with a genuine run's
    calls and transcript, call for call -- including the one call that's a pure tool call, with
    no text of its own at all, and the one that's rate-limited once before it succeeds (this
    module's fake_llm.json scripts that for the first question), so a retried attempt pairs up
    too, not just the three questions."""
    from course import live

    checks = load_checks(MODULE)
    with fake_llm(MODULE / "fake_llm.json") as llm:
        proxy = live.start_proxy(llm.base_url)
        try:
            r, lines = _run_live(proxy.base_url, tmp_path)
            calls = list(proxy.calls)
        finally:
            proxy.shutdown()
            proxy.server_close()
    assert r.returncode == 0, r.stderr
    assert len(lines) == len(calls) == 4  # 3 questions, one of them retried once
    with_tools = [line for line in lines if line.get("tool_calls")]
    assert len(with_tools) == 1
    retried = [line for line in lines if line["status"] == 429]
    assert len(retried) == 1 and retried[0]["text"].startswith("error: ")
    for call, line in zip(calls, lines):
        preview = call.get("reply_preview") or ""
        text = checks.expected_preview_text(line)
        assert checks.reply_matches_preview(text, preview), (call, line)
    record_models = sorted({c["model"] for c in calls if c.get("model")})
    stream_models = sorted({line["model"] for line in lines if line.get("model")})
    assert record_models == stream_models


def test_task_6_catches_a_mismatched_preview(learner):
    """live_run.json's reply_preview no longer matching streams.jsonl is a Task 6 failure."""
    start(learner, SLUG)
    ref.solve_required(learner)
    ref.record_live_run(learner, corrupt_preview=True)
    r = check(learner)
    assert r.returncode == 1 and "✗ Task 6: Run it on a real model" in r.stdout, r.stdout
    assert "isn't the start of streams.jsonl's matching line" in r.stdout, r.stdout


def test_task_6_catches_a_record_naming_a_different_model(learner):
    """live_run.json's calls naming a different model from streams.jsonl's is a Task 6 failure."""
    start(learner, SLUG)
    ref.solve_required(learner)
    ref.record_live_run(learner, record_model="gpt-5-mini")
    r = check(learner)
    assert r.returncode == 1 and "✗ Task 6: Run it on a real model" in r.stdout, r.stdout
    assert "gpt-5-mini" in r.stdout, r.stdout


def test_task_8_catches_ndcg_with_no_duplicate_penalty(learner):
    """An ndcg_at_k() that de-duplicates retrieved (so a repeat scores no higher) is a Task 8
    failure: a real retriever that repeats itself shouldn't get a free pass."""
    start(learner, SLUG)
    ref.solve(learner)
    broken = ref.EVAL_METRICS_PY.replace(
        "    dcg = sum(relevance.get(item, 0) / math.log2(i + 1)\n"
        "              for i, item in enumerate(retrieved[:k], start=1))\n",
        "    dcg = sum(relevance.get(item, 0) / math.log2(i + 1)\n"
        "              for i, item in enumerate(dict.fromkeys(retrieved[:k]), start=1))\n")
    assert broken != ref.EVAL_METRICS_PY
    ref.write_eval_metrics(learner, text=broken)
    r = check(learner)
    # Optional-task failures don't block completion: returncode stays 0, unlike a required one.
    assert r.returncode == 0, r.stdout
    assert "✗ Task 8 (optional): Eval metrics" in r.stdout, r.stdout
    assert "doesn't get a free pass" in r.stdout, r.stdout
