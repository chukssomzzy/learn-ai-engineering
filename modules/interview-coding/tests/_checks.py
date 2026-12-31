"""Shared helpers for interview-coding's task checks (not a test file itself).

Each kata is one standalone file in work/interview-coding/, so every check loads just that one
file with course.testing.load_solution(filename) -- never another kata's file, and never an
earlier module's code.

Several checks here expect the learner's function to RAISE (a dimension mismatch, overlap too
big): course.testing.call() turns every exception into a "crashed" failure, including the one
we WANT, so expect_raises() below calls the function itself instead.
"""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from course.testing import fail, load_solution, module_dir, work_dir, work_root

SLUG = "interview-coding"

# Lesson anchors
CODING_ROUND = "lesson.md#the-coding-round"
TASK1 = "lesson.md#task-1-top-k-cosine-search"
TASK2 = "lesson.md#task-2-retry-with-backoff"
TASK3 = "lesson.md#task-3-a-rate-limiter"
TASK4 = "lesson.md#task-4-a-streamed-response-parser"
TASK5 = "lesson.md#task-5-the-ai-assisted-round"
TASK6 = "lesson.md#task-6-run-it-on-a-real-model"
TASK7 = "lesson.md#task-7-a-chunker"
TASK8 = "lesson.md#task-8-eval-metrics"


def solution(filename: str):
    return load_solution(filename)


def direct(func, *args, expect: type | tuple, see: str, **kwargs):
    """Call func directly, bypassing course.testing.call()'s own try/except: use this when the
    test itself needs to catch a specific exception func is SUPPOSED to raise (call() would
    catch it first and report a generic "crashed" failure instead). `expect` names that
    exception type (or types) and lets it through to the caller's own try/except; anything
    else gets a message naming the real kind it raised instead, the way expect_raises() reports
    a wrong exception, rather than an uncaught traceback. Still gives the usual friendly
    message if func isn't written yet."""
    name = getattr(func, "__name__", "function")
    want = expect if isinstance(expect, tuple) else (expect,)
    try:
        return func(*args, **kwargs)
    except NotImplementedError:
        fail(f"{name}() isn't written yet. Replace the `raise NotImplementedError` line with "
             "your code.")
    except expect:
        raise
    except Exception as exc:  # noqa: BLE001 - report the kind actually raised
        fail(f"{name}() raised {type(exc).__name__}: {exc}, but it should raise "
             f"{' or '.join(t.__name__ for t in want)} instead.", see=see)


def expect_raises(func, args: tuple, exc_type: type, what: str, see: str):
    """Call func(*args), which must raise exc_type. Returns the exception if it does; fails,
    naming what it did instead, if it doesn't."""
    name = getattr(func, "__name__", "function")
    shown = ", ".join(repr(a) for a in args)
    try:
        got = func(*args)
    except NotImplementedError:
        fail(f"{name}() isn't written yet. Replace the `raise NotImplementedError` line with "
             "your code.")
    except exc_type as exc:
        return exc
    except Exception as exc:  # noqa: BLE001 - we report the kind the learner actually raised
        fail(f"{name}({shown}) raised {type(exc).__name__}: {exc}. {what} should raise "
             f"{exc_type.__name__} instead.", see=see)
    else:
        fail(f"{name}({shown}) returned {got!r} instead of raising {exc_type.__name__}: "
             f"{what}.", see=see)


# ---------------------------------------------------------------------------------------------
# Task 1: top-k cosine search


def ref_cosine(a: list[float], b: list[float]) -> float:
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    if na == 0 or nb == 0:
        return 0.0
    return sum(x * y for x, y in zip(a, b)) / (na * nb)


def ref_top_k(query: list[float], vectors: list[list[float]], k: int) -> list[int]:
    scored = sorted(range(len(vectors)), key=lambda i: (-ref_cosine(query, vectors[i]), i))
    return scored[:max(k, 0)]


def valid_top_k_order(query: list[float], vectors: list[list[float]], k: int, got: list[int],
                      tol: float = 1e-12) -> bool:
    """Whether `got` is a correct best-first top_k() answer, judged on -score with `tol` of
    slack: two mathematically-tied vectors (one an exact scalar multiple of the other, say)
    can still land a float's last bit apart once sqrt and division are involved, even in the
    reference's own computation -- so which of a near-tied pair "wins" isn't part of the real
    spec, only that nothing more than `tol` worse than what's kept is ever left out."""
    if not isinstance(got, list) or not all(isinstance(i, int) for i in got):
        return False
    n = len(vectors)
    want_len = min(max(k, 0), n)
    if len(got) != want_len or len(set(got)) != len(got) or any(not 0 <= i < n for i in got):
        return False
    scores = [ref_cosine(query, v) for v in vectors]
    for a, b in zip(got, got[1:]):
        if scores[a] < scores[b] - tol:
            return False  # out of best-first order, beyond what a near-tie can explain
    cutoff = min((scores[i] for i in got), default=float("inf"))
    return all(scores[i] <= cutoff + tol for i in range(n) if i not in got)


# ---------------------------------------------------------------------------------------------
# Task 2: retry with backoff


class FakeRand:
    """A stand-in for the `random` module: .uniform(low, high) always returns `high` (the
    widest possible jitter), so a check can predict the exact delay retry() should compute --
    and records every (low, high) it was called with, so a check can also catch an
    implementation that leaves out the randomness and uses the capped ceiling directly."""

    def __init__(self):
        self.calls: list[tuple[float, float]] = []

    def uniform(self, low, high):
        self.calls.append((low, high))
        return high


class RecordingSleep:
    """A stand-in for time.sleep that never actually waits, and remembers every call."""

    def __init__(self):
        self.calls: list[float] = []

    def __call__(self, seconds):
        self.calls.append(seconds)


# ---------------------------------------------------------------------------------------------
# Task 3: a rate limiter


class ManualClock:
    """A stand-in for time.monotonic: starts at 0, and only moves when you tell it to."""

    def __init__(self, start: float = 0.0):
        self.now = start

    def __call__(self):
        return self.now

    def advance(self, seconds: float):
        self.now += seconds


# ---------------------------------------------------------------------------------------------
# Task 4: a streamed-response parser


def sse_bytes(lines: list[str]) -> bytes:
    """One byte string for a full SSE stream: each item in `lines` (a JSON string, or the
    literal text "[DONE]") becomes its own "data: <item>\\n\\n" message."""
    return "".join(f"data: {line}\n\n" for line in lines).encode("utf-8")


def every_split(raw: bytes) -> list[list[bytes]]:
    """Every way of cutting `raw` into exactly two byte chunks, split points 0..len(raw)
    inclusive -- so every possible place a real network write could have broken the stream,
    including mid-UTF-8-character."""
    return [[raw[:i], raw[i:]] for i in range(len(raw) + 1)]


def multiline_sse_event(obj: dict) -> bytes:
    """One genuinely multi-line SSE event for `obj`: its JSON, pretty-printed so it has its own
    embedded newlines, sent as several "data:" lines (one per text line), which a receiver must
    join with "\\n" before parsing -- SSE's own rule for a data field that spans lines."""
    payload = json.dumps(obj, indent=2)
    return b"".join(f"data: {line}\n".encode() for line in payload.split("\n")) + b"\n"


# ---------------------------------------------------------------------------------------------
# Task 5: the AI-assisted round


def given_kvstore_source() -> str:
    return (module_dir() / "starter" / "kvstore.py").read_text(encoding="utf-8-sig")


def _pytest_env() -> dict:
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("COURSE_", "PYTEST_")) and k != "PYTHONPATH"}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    env["PYTHONSAFEPATH"] = "1"
    return env


def run_kvstore_tests_against(kv_source: str):
    """Runs the learner's work/interview-coding/test_kvstore.py in a scratch copy, against
    whatever kvstore.py source `kv_source` holds. Returns (returncode, output), (None, output)
    if the run never finished (a loop that never ends), or ("missing", "") if there's no
    test_kvstore.py yet. A pytest collection/import error (a typo, say) still gives a
    returncode here -- never "missing", and the output names it as pytest's own error, not a
    failed test, so a caller can tell "the tests can't even load" from "the tests ran and
    caught something"."""
    test_file = work_dir() / "test_kvstore.py"
    if not test_file.is_file():
        return "missing", ""
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        shutil.copy(test_file, folder / "test_kvstore.py")
        (folder / "kvstore.py").write_text(kv_source)
        (folder / "pytest.ini").write_text("[pytest]\n")
        try:
            r = subprocess.run(
                [sys.executable, "-m", "pytest", "test_kvstore.py", "-q", "-p", "no:cacheprovider",
                 "--rootdir", str(folder), "-c", str(folder / "pytest.ini")],
                cwd=folder, env=_pytest_env(), capture_output=True, text=True, timeout=30)
        except subprocess.TimeoutExpired as exc:
            return None, (exc.stdout or "") + (exc.stderr or "")
        return r.returncode, r.stdout + r.stderr


def run_kvstore_tests(use_given: bool):
    """run_kvstore_tests_against(), against either the ORIGINAL starter/kvstore.py
    (use_given=True) or the learner's own work/interview-coding/kvstore.py (use_given=False)."""
    kv_source = given_kvstore_source() if use_given else (
        work_dir() / "kvstore.py").read_text(encoding="utf-8-sig")
    return run_kvstore_tests_against(kv_source)


def kvstore_tests_failed_to_load(code) -> bool:
    """Whether `code` (run_kvstore_tests*'s first return value) is pytest's own "interrupted:
    collection error" exit code (2) -- a typo or a bad import in test_kvstore.py itself, never
    reaching a single real test, not a bug in kvstore.py that a test caught."""
    return code == 2


# Each probe: a (description, function(KVStore) -> actual, expected) triple. Every one only
# differs from "correct" once transactions nest -- that's deliberate (see the lesson).
def _probe_get_order(KVStore):
    kv = KVStore()
    kv.begin(); kv.set("x", 1)
    kv.begin(); kv.set("x", 2)
    return kv.get("x")


def _probe_abort_depth(KVStore):
    kv = KVStore()
    kv.set("a", 1)
    kv.begin(); kv.abort()
    kv.begin(); kv.set("a", 2); kv.commit()
    return kv.get("a"), kv.in_transaction()


def _probe_set_depth(KVStore):
    kv = KVStore()
    kv.begin(); kv.set("x", "outer")
    kv.begin(); kv.set("x", "inner"); kv.abort()
    after_abort = kv.get("x")
    kv.commit()
    return after_abort, kv.get("x")


KVSTORE_PROBES = {
    "nested_get_sees_the_inner_write": (
        _probe_get_order, 2,
        "get() must check the INNERMOST open transaction first: with two nested writes to the "
        "same key, it should see the most recent one."),
    "abort_fully_closes_its_transaction": (
        _probe_abort_depth, (2, False),
        "abort() must remove the transaction it closes, not just empty it out: afterwards, "
        "in_transaction() should be False once every begin() has been matched."),
    "nested_writes_stay_inside_their_own_transaction": (
        _probe_set_depth, ("outer", "outer"),
        "set() inside a transaction must write to the INNERMOST open one, not always the "
        "outermost: an inner set(), once its transaction is aborted, must leave the outer "
        "transaction's own value untouched."),
}


# A fixed KVStore (all three bugs gone): the baseline a learner's own tests must pass (healthy(),
# python-testing's pattern), and the base the single-bug variants below are built from -- the
# same pattern applied three times over, one bug at a time, instead of just once at "all three
# together": the given file's bugs interact (see test_module_interview_coding.py), so a
# learner's tests that pass on the compound file might still be missing one of them on its own.
KVSTORE_FIXED_SOURCE = '''class KVStore:
    _DELETED = object()

    def __init__(self):
        self._base = {}
        self._stack = []

    def begin(self) -> None:
        self._stack.append({})

    def commit(self) -> None:
        if not self._stack:
            raise RuntimeError("commit() with no open transaction")
        closing = self._stack.pop()
        if self._stack:
            self._stack[-1].update(closing)
            return
        for key, value in closing.items():
            if value is self._DELETED:
                self._base.pop(key, None)
            else:
                self._base[key] = value

    def abort(self) -> None:
        if not self._stack:
            raise RuntimeError("abort() with no open transaction")
        self._stack.pop()

    def in_transaction(self) -> bool:
        return bool(self._stack)

    def get(self, key, default=None):
        for layer in reversed(self._stack):
            if key in layer:
                value = layer[key]
                return default if value is self._DELETED else value
        return self._base.get(key, default)

    def set(self, key, value) -> None:
        if self._stack:
            self._stack[-1][key] = value
        else:
            self._base[key] = value

    def delete(self, key) -> None:
        if self._stack:
            self._stack[-1][key] = self._DELETED
        else:
            self._base.pop(key, None)
'''

# Keyed by the KVSTORE_PROBES entry each variant's one bug is there to trip, so a check that
# finds one missing can describe the SAME probe's own message -- never a bare internal name.
SINGLE_BUG_VARIANTS = {
    "abort_fully_closes_its_transaction": (KVSTORE_FIXED_SOURCE.replace(
        "        self._stack.pop()\n", "        self._stack[-1].clear()\n")),
    "nested_get_sees_the_inner_write": (KVSTORE_FIXED_SOURCE.replace(
        "        for layer in reversed(self._stack):\n",
        "        for layer in self._stack:\n")),
    "nested_writes_stay_inside_their_own_transaction": (KVSTORE_FIXED_SOURCE.replace(
        "            self._stack[-1][key] = value\n",
        "            self._stack[0][key] = value\n")),
}


# ---------------------------------------------------------------------------------------------
# Task 6: run it on a real model


def committed_text(rel: str) -> str | None:
    r = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=work_root(), capture_output=True,
                       text=True, encoding="utf-8")
    return r.stdout if r.returncode == 0 else None


def stream_lines(see: str | None = None) -> list[dict]:
    """The learner's committed work/interview-coding/streams.jsonl, as live.py wrote it."""
    rel = f"work/{SLUG}/streams.jsonl"
    text = committed_text(rel)
    if text is None:
        on_disk = (work_dir() / "streams.jsonl").is_file()
        fail(f"{rel} isn't committed yet." + (
            " It's on your disk: git add it, commit and push."
            if on_disk else
            " Run `uv run course live interview-coding`, then commit the streams.jsonl it "
            "writes."), see=see)
    try:
        return [json.loads(line) for line in text.lstrip("\ufeff").splitlines() if line.strip()]
    except ValueError:
        fail(f"The committed {rel} isn't valid JSON Lines (was it edited by hand?). Run the "
             "live command again and commit the new file.", see=see)


def expected_preview_text(result: dict) -> str:
    """What course.live's own recording proxy writes as a call's reply_preview, from one of
    streams.jsonl's own lines: the assembled text, then each tool call rendered as
    name(arguments) (course.live._tool_text's own format), joined with a space, empty parts
    dropped. A pure tool call (no text at all) previews as just the call; course.live never
    sees your "text" or "tool_calls" fields directly, only what the model actually sent back."""
    tool_texts = [f"{tc['name']}({tc['arguments']})" for tc in result.get("tool_calls") or []]
    return " ".join(p for p in [result.get("text") or "", *tool_texts] if p)


def reply_matches_preview(text: str, preview: str) -> bool:
    """Whether `text` (streams.jsonl's own assembled reply, exactly as it came back) is what
    live_run.json's `preview` -- its masked prefix -- would come from. *** stands for whatever
    course.live's masking replaced there (a key-like pattern, or the literal key from .env),
    which a checker can never know, so can never mask the same way. So *** matches any text
    here, not exactly three characters, and a span either side of it still has to appear, in
    order, for a match."""
    if not preview:
        return True
    pattern = r"(?:.*?)".join(re.escape(part) for part in preview.split("***"))
    return re.match(pattern, text, re.DOTALL) is not None
