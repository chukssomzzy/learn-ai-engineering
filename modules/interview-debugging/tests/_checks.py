"""Shared helpers for this module's task checks (not a test file itself).

The learner reads and fixes given code (`work/<slug>/desk/`), so the checks judge two things for
every planted bug: that the fix actually works (a behavioural probe, called directly on the
learner's own desk/) and that their OWN regression test in `my_tests/` really catches it. "Really
catches it" means something specific here: it must go red on a desk that has ONLY that one bug
(the fully-fixed reference, with just that bug's patch reverted -- a "mutant", python-testing's
pattern from `modules/python-testing/tests/_runner.py`) and green on the learner's own desk. A
single shared "every bug present" original isn't enough: a test for a different bug could go red
on it by accident and be wrongly credited.

Every version is built from this module's own starter/desk/ by applying or reverting named
patches, so there is a single source of truth (no second "correct" desk copy to keep in sync).
`tests/solutions/interview_debugging.py` loads this file (via `helpers.load_checks`) to apply the
same patches for the reference solution.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree as ET

from course.testing import expect, fail, module_dir, slug, work_dir, work_root

PROJECT = "lesson.md#your-project-fix-the-helpdesk"
BUGS_MD = "lesson.md#bugsmd"
TASK6 = "lesson.md#task-6-run-it-on-a-real-model"

BUG_FIELDS = ("Symptom", "Root cause", "Fix", "Test", "How production would have caught it")

RUN_TIMEOUT = 60  # seconds for one batch of runs. The real bound _runner.py's own per-test cap
# gives is 3s x (hanging tests) x (10 folders): one hang in a file every folder shares is
# contained (30s worst case); two or more hanging AT ONCE -- several hanging tests in one file,
# say -- can still exceed this, and fall through to the batch-level "never finished" message
# instead of a per-bug one. Generous on top of that because CI machines can be slow.
RUNNER_TEST_TIMEOUT = 3  # must match _runner.py's own TEST_TIMEOUT -- only used in messages here


# ---------------------------------------------------------------------------------------------
# Patches: one source of truth for "fixed" and for every single-bug "mutant"


def replace_once(text: str, old: str, new: str) -> str:
    assert text.count(old) == 1, f"expected exactly one {old!r}"
    return text.replace(old, new)


# name -> (filename, buggy text, fixed text). BUG6 is two disjoint patches (the message, and the
# repeat guard) because its BUGS.md entry covers both, but a mutant can still isolate either half
# if a future task ever needs to.
PATCHES: dict[int, list[tuple[str, str, str]]] = {
    1: [("retrieval.py", "        start = end - overlap + 1\n", "        start = end - overlap\n")],
    2: [("retrieval.py", "import hashlib\n", "import hashlib\nimport math\n"),
        ("retrieval.py",
         'def cosine(a: list[float], b: list[float]) -> float:\n'
         '    """How similar two vectors are, in direction."""\n'
         '    return sum(x * y for x, y in zip(a, b))\n',
         'def cosine(a: list[float], b: list[float]) -> float:\n'
         '    """How similar two vectors are, in direction, normalised so length doesn\'t '
         'matter."""\n'
         '    dot = sum(x * y for x, y in zip(a, b))\n'
         '    norm_a = math.sqrt(sum(x * x for x in a))\n'
         '    norm_b = math.sqrt(sum(x * x for x in b))\n'
         '    return dot / (norm_a * norm_b) if norm_a and norm_b else 0.0\n')],
    3: [("retrieval.py",
         "    hits = sum(1 for rid in retrieved_ids if rid in gold_ids)\n",
         "    hits = len({rid for rid in retrieved_ids if rid in gold_ids})\n")],
    4: [("agent.py",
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
         '    text = "\\n\\n".join(parts) + f"\\n\\nQuestion: {question}"\n'
         '    return " ".join(text.split()[:budget])\n',
         'def build_context(chunks: list[str], question: str, budget: int = CONTEXT_BUDGET_WORDS'
         ') -> str:\n'
         '    """Join the retrieved `chunks` (best first) under `budget` words total, reserving '
         'room for\n'
         '    the question first so it\'s never the part that gets cut."""\n'
         '    question_words = question.split()\n'
         '    reserved = min(len(question_words) + 1, budget)  # +1 for the "Question:" label\n'
         '    available = budget - reserved\n'
         '    parts: list[str] = []\n'
         '    used = 0\n'
         '    for chunk in chunks:\n'
         '        if used >= available:\n'
         '            break\n'
         '        words = chunk.split()[: available - used]\n'
         '        if words:\n'
         '            parts.append(" ".join(words))\n'
         '            used += len(words)\n'
         '    body = "\\n\\n".join(parts)\n'
         '    question_text = " ".join(question_words[: max(0, reserved - 1)])\n'
         '    return f"{body}\\n\\nQuestion: {question_text}" if body else '
         'f"Question: {question_text}"\n')],
    5: [("agent.py",
         "    citation_map = {i + 1: source_id for i, (source_id, _) in enumerate(chunks)}\n",
         "    citation_map = {i + 1: source_id for i, source_id in "
         "enumerate(dict.fromkeys(sid for sid, _ in chunks))}\n")],
    6: [("agent.py", '        raise ToolError("invalid input")\n',
         '        raise ToolError(f"no such ticket id; valid ids are {min(TICKETS)} to '
         '{max(TICKETS)}")\n'),
        ("agent.py",
         "            # last_call: the previous (tool, arguments) pair\n"
         "            result = _call_tool(name, arguments, index)\n",
         '            if (name, raw_arguments) == last_call:\n'
         '                return AgentResult(\n'
         '                    f"I already tried {name}({raw_arguments}) and got the same "\n'
         '                    "result; stopping instead of repeating it.", steps, citations,\n'
         '                    stopped="repeat")\n'
         "            result = _call_tool(name, arguments, index)\n")],
    7: [("agent.py",
         "        for call in [calls[0]]:\n",
         "        for call in calls:\n")],
    8: [("agent.py",
         "            if err.status not in (400, 429, 500, 502, 503, 504) or "
         "attempt == attempts - 1:\n",
         "            if err.status not in (429, 500, 502, 503, 504) or "
         "attempt == attempts - 1:\n")],
    9: [("agent.py",
         "    def key(self, question: str, model: str, system_prompt: str) -> str:\n"
         "        return hashlib.sha256(question.encode()).hexdigest()\n",
         "    def key(self, question: str, model: str, system_prompt: str) -> str:\n"
         '        return hashlib.sha256(f"{model}:{system_prompt}:{question}".encode())'
         ".hexdigest()\n")],
}

# bug number -> (filename, the my_tests/ file that should catch it, a short hint for messages)
BUGS: dict[int, tuple[str, str, str]] = {
    1: ("retrieval.py", "test_task1_chunk_overlap.py", "chunk overlap"),
    2: ("retrieval.py", "test_task2_cosine.py", "cosine similarity"),
    3: ("retrieval.py", "test_task2_recall.py", "recall@k"),
    4: ("agent.py", "test_task3_truncation.py", "context truncation"),
    5: ("agent.py", "test_task3_citations.py", "citation numbering"),
    6: ("agent.py", "test_task4_ticket_errors.py", "tool error and repeat guard"),
    7: ("agent.py", "test_task4_parallel_tools.py", "parallel tool calls"),
    8: ("agent.py", "test_task5_retry.py", "retry on a 400"),
    9: ("agent.py", "test_task5_cache.py", "response cache key"),
}


def given_source(filename: str) -> str:
    """The desk's file exactly as given -- read fresh from this module's own starter/ every
    time (module_dir() / "starter"), so there's nothing to keep in sync."""
    return (module_dir() / "starter" / "desk" / filename).read_text()


def fixed_source(filename: str) -> str:
    """The given file, with every one of this module's fixes applied."""
    text = given_source(filename)
    for patches in PATCHES.values():
        for fname, old, new in patches:
            if fname == filename:
                text = replace_once(text, old, new)
    return text


def mutant_source(filename: str, bug_n: int) -> str:
    """The fixed file, with bug `bug_n`'s own patch(es) reverted -- a desk with that one bug
    and no others."""
    text = fixed_source(filename)
    for fname, old, new in PATCHES[bug_n]:
        if fname == filename:
            text = replace_once(text, new, old)
    return text


# ---------------------------------------------------------------------------------------------
# Importing the learner's desk/ package directly (for the behavioural probes)

_desk_cache: dict[str, tuple] = {}


def load_desk():
    """(desk.retrieval, desk.agent), imported fresh from work/<slug>/desk/."""
    import importlib

    path = work_dir()
    key = str(path)
    if key in _desk_cache:
        return _desk_cache[key]
    if not (path / "desk" / "retrieval.py").is_file() or not (path / "desk" / "agent.py").is_file():
        fail(f"I can't find work/{slug()}/desk/retrieval.py and desk/agent.py. Did you run "
             f"`uv run course start {slug()}`? (If you renamed or moved them, put them back.)",
             see=PROJECT)
    inserted = str(path) not in sys.path
    if inserted:
        sys.path.insert(0, str(path))
    for name in [n for n in list(sys.modules) if n == "desk" or n.startswith("desk.")]:
        del sys.modules[name]
    try:
        retrieval = importlib.import_module("desk.retrieval")
        agent = importlib.import_module("desk.agent")
    except Exception as exc:
        fail(f"Python couldn't import work/{slug()}/desk/: {type(exc).__name__}: {exc}. Run "
             f"`uv run python -c \"import sys; sys.path.insert(0, 'work/{slug()}'); "
             "import desk.agent\"` from the course folder to see the full error.", see=PROJECT)
    finally:
        if inserted and str(path) in sys.path:
            sys.path.remove(str(path))
    _desk_cache[key] = (retrieval, agent)
    return _desk_cache[key]


# ---------------------------------------------------------------------------------------------
# Running my_tests/ through real pytest, in one subprocess, against every mutant and "yours"
# (python-testing's _runner.py pattern: starting Python and pytest once, not once per version)


@dataclass
class Case:
    name: str
    outcome: str  # passed | failed | error | skipped
    message: str = ""
    details: str = ""
    classname: str = ""
    file: str = ""

    @property
    def load_error(self) -> bool:
        """pytest couldn't load this file at all (a collection error), so no test in it ran."""
        return self.outcome == "error" and (self.message == "collection failure"
                                            or not self.classname)

    @property
    def setup_error(self) -> bool:
        """The file loaded and this test was collected (it has a real classname), but it errored
        during setup or teardown -- a fixture that's missing or itself raises, say -- before its
        own body ever got a chance to run. pytest reports that as an "error", same tag as a
        collection failure, but with a real classname attached; a call-phase exception, even one
        that isn't an AssertionError, is always a "failure" instead (see Case.outcome's own
        comment) -- so an "error" with a classname is never a test that ran and lost, only one
        that never got to try."""
        return self.outcome == "error" and not self.load_error

    @property
    def timed_out(self) -> bool:
        """_runner.py's own per-test cap (pytest-timeout) killed this one test -- it ran, so it's
        not a load error, but it never reached an assertion either, so it's not a real catch.
        Matches pytest-timeout's own marker, not a bare "Timeout" substring -- an honest test
        for a retry-on-timeout bug can legitimately fail with "Timeout" in its own message or
        traceback, and that failure, unlike this one, did reach and lose an assertion."""
        return "from pytest-timeout" in self.message or "from pytest-timeout" in self.details


@dataclass
class Run:
    code: int | None  # pytest's exit code; None if it never finished (the batch hit RUN_TIMEOUT)
    cases: list[Case] = field(default_factory=list)
    output: str = ""  # _runner.py's own captured stdout/stderr for the whole batch, shown (its
    # last lines) only when something about the RUN itself, not one test, needs explaining

    def for_file(self, name: str) -> "Run":
        """Only this run's cases from my_tests/<name> -- the whole directory was collected, but
        a bug's check only cares about its own file. `code` and `output` describe the RUN, not
        one file, so they carry through unfiltered -- but that also means `runner_failed` must
        only ever be read from the WHOLE run, before this narrows `cases` down to one name's."""
        return Run(self.code, [c for c in self.cases if c.file == name], self.output)

    @property
    def green(self) -> bool:
        return self.code == 0 or (self.code == 1 and not any(c.outcome in ("failed", "error")
                                                              for c in self.cases))

    @property
    def caught(self) -> bool:
        """A real test function in this file actually ran its own body and lost. pytest always
        reports that as a "failure" (even for an exception that isn't an AssertionError) --
        "error" is reserved for a collection or setup/teardown problem, never a body that ran and
        asserted something wrong -- so, a timeout aside, this means exactly `failed`."""
        return any(c.outcome == "failed" and not c.timed_out for c in self.cases)

    @property
    def timed_out(self) -> bool:
        return any(c.timed_out for c in self.cases)

    @property
    def load_failed(self) -> bool:
        return self.code == 2 or any(c.load_error or c.setup_error for c in self.cases)

    @property
    def runner_failed(self) -> bool:
        """pytest's own exit code says something went wrong with the RUN itself, not with one
        test: 3 (interrupted), 4 (usage error) or 5 (no tests collected at all), or it claims to
        have finished (0 or 1) but wrote no cases at all -- a report.xml that's missing or didn't
        parse. Either way there's nothing here to credit one test with or blame on one bug. Only
        ever call this on the WHOLE folder's run, before for_file() narrows `cases` to one name
        -- a single file genuinely collecting zero tests of its own, inside an otherwise healthy
        run, is a different, narrower problem (see require_test_file), not this one."""
        return self.code not in (0, 1, None) or not self.cases


def _read_report(path: Path) -> list[Case]:
    if not path.exists():
        return []
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError:
        return []
    cases = []
    for tc in root.iter("testcase"):
        outcome, message, details = "passed", "", ""
        for tag in ("failure", "error", "skipped"):
            el = tc.find(tag)
            if el is not None:
                outcome = {"failure": "failed"}.get(tag, tag)
                message, details = el.get("message", ""), el.text or ""
                break
        classname = tc.get("classname", "")
        # classname is "my_tests.<module>" or "my_tests.<module>.<TestClass>": the module name
        # (this test's file) is always the second dotted part, class name or not. A collection
        # error has no classname at all -- the module path is in `name` instead.
        parts = (classname or tc.get("name", "")).split(".")
        file = f"{parts[1]}.py" if len(parts) > 1 else ""
        cases.append(Case(tc.get("name", ""), outcome, message, details, classname, file))
    return cases


RUNNER = Path(__file__).with_name("_runner.py")


def _write_desk(folder: Path, files: dict[str, str]) -> None:
    desk = folder / "desk"
    desk.mkdir(parents=True, exist_ok=True)
    for filename, text in files.items():
        (desk / filename).write_text(text)


def _run_env() -> dict:
    import os
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("COURSE_", "PYTEST_")) and k != "PYTHONPATH"}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


_IGNORE = shutil.ignore_patterns("__pycache__", ".pytest_cache", "*.jsonl", "*.json", ".env",
                                 "BUGS.md")


def _tail(output: str, n: int = 15) -> str:
    lines = output.strip("\n").splitlines()
    shown = "\n".join(lines[-n:])
    return f"The runner's own last {min(n, len(lines))} line(s) of output:\n{shown}" if shown else ""


def run_all() -> dict[str, Run]:
    """Run the learner's my_tests/ against every single-bug mutant and against their own desk/,
    in one pytest process. Cached for the life of this `course check`. Every folder -- each
    mutant AND "yours" -- starts as a full copy of the work dir (the same ignore list for both),
    with only desk/ overwritten afterwards: a conftest.py, a helper module beside my_tests/,
    anything else a learner's test relies on at the work root is there in every one, not just
    "yours". Without this, a test that's otherwise perfectly fine either silently "catches" every
    mutant through a setup error that never even runs it (a fixture the mutant folders didn't
    have), or "can't even load" against every one of them (a helper module they didn't have)."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        dirs: dict[str, Path] = {}
        for n in BUGS:
            d = root / f"mutant_{n}"
            shutil.copytree(work_dir(), d, ignore=_IGNORE)
            _write_desk(d, {fn: mutant_source(fn, n) for fn in ("retrieval.py", "agent.py")})
            dirs[f"mutant_{n}"] = d
        yours = root / "yours"
        shutil.copytree(work_dir(), yours, ignore=_IGNORE)
        dirs["yours"] = yours
        cmd = [sys.executable, str(RUNNER), *(str(d) for d in dirs.values())]
        output = ""
        try:
            proc = subprocess.run(cmd, cwd=tmp, env=_run_env(), stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True,
                                  timeout=RUN_TIMEOUT)
            output = proc.stdout or ""
        except subprocess.TimeoutExpired as exc:
            raw = exc.output
            output = raw if isinstance(raw, str) else (raw or b"").decode("utf-8", "replace")
        runs = {}
        for name, d in dirs.items():
            code_path = d / "exitcode"
            runs[name] = (Run(int(code_path.read_text()), _read_report(d / "report.xml"), output)
                          if code_path.exists() else Run(None, output=output))
        return runs


_runs: dict[str, Run] | None = None


def all_runs() -> dict[str, Run]:
    global _runs
    if _runs is None:
        _runs = run_all()
    return _runs


def require_test_file(name: str, bug_hint: str) -> None:
    if not (work_dir() / "my_tests" / name).is_file():
        fail(f"I can't find work/{slug()}/my_tests/{name} yet. Write a regression test there "
             f"for the {bug_hint} bug: a test that fails on a desk with only that bug, and "
             "passes once you've fixed it.", see=PROJECT)


def _explain_runner_failed(whole: Run, label: str) -> None:
    """Something about the RUN itself -- not any one test -- needs explaining, before anything
    here gets blamed on a particular bug or credited to a particular test. Never finishing (a
    batch-wide timeout) and an unusual pytest exit code are both read from `whole`, the run
    BEFORE for_file() narrows it to one name -- a timeout stops every folder mid-batch, and an
    odd exit code says pytest itself didn't produce a result to attribute to any one file."""
    if whole.code is None:
        fail(f"my_tests ran for longer than {RUN_TIMEOUT} seconds against {label}, and was "
             f"stopped -- most likely more than one test hanging at once (each one only gets "
             f"{RUNNER_TEST_TIMEOUT} seconds on its own, so this means several, not just one). "
             f"Look for a loop with no limit in your tests or in the code they call.\n"
             f"{_tail(whole.output)}", see=PROJECT)
    if whole.runner_failed:
        fail(f"my_tests ran against {label}, but pytest itself exited {whole.code} without a "
             "usable result for any test there -- not any one test's fault. Run "
             f"`uv run pytest work/{slug()}/my_tests` yourself to see why.\n{_tail(whole.output)}",
             see=PROJECT)


def explain_not_caught(whole: Run, run: Run, name: str, bug_hint: str) -> None:
    """Why my_tests/<name> didn't go red on a desk with only this bug (only called when it
    isn't). `whole` is the same folder's run before for_file() narrowed `run` to one name --
    passed through so a runner failure or a timeout, which describes the RUN, is read from
    there, not from `run`, which for_file() may have already emptied out."""
    _explain_runner_failed(whole, f"a desk with only the {bug_hint} bug")
    if run.timed_out:
        fail(f"my_tests/{name} ran longer than {RUNNER_TEST_TIMEOUT} seconds against a desk with "
             f"only the {bug_hint} bug, and was stopped -- that's a loop with no limit, not a "
             "catch. Look for a loop with no limit in your test or in the code it calls.",
             see=PROJECT)
    if run.load_failed:
        case = next((c for c in run.cases if c.load_error or c.setup_error), None)
        detail = (case.details or case.message).strip().splitlines()[-1] if case else ""
        if case and case.setup_error:
            fail(f"my_tests/{name} errored during setup against a desk with only the {bug_hint} "
                 f"bug, before its own body ever ran ({detail}). A fixture that's missing or "
                 "itself raises doesn't count as a test catching a bug. Run "
                 f"`uv run pytest work/{slug()}/my_tests/{name}` to see the error.", see=PROJECT)
        fail(f"my_tests/{name} couldn't even load against a desk with only the {bug_hint} bug "
             f"({detail}). A file that fails to load doesn't count as a test catching a bug. Run "
             f"`uv run pytest work/{slug()}/my_tests/{name}` to see the error.", see=PROJECT)
    fail(f"my_tests/{name} passes on a desk with ONLY the {bug_hint} bug, so it doesn't actually "
         "catch it yet -- it would pass even if that bug were still there and every other bug "
         "were fixed. Work out, by hand, what that one bug actually does on your test's inputs, "
         "and assert the CORRECT value instead.", see=PROJECT)


def check_regression_test(bug_n: int) -> None:
    """my_tests/<name> must fail on a desk with ONLY bug_n, and pass on the learner's own desk/."""
    _, name, bug_hint = BUGS[bug_n]
    require_test_file(name, bug_hint)
    runs = all_runs()
    whole_mutant = runs[f"mutant_{bug_n}"]
    mutant = whole_mutant.for_file(name)
    if not mutant.caught:
        explain_not_caught(whole_mutant, mutant, name, bug_hint)
    whole_yours = runs["yours"]
    _explain_runner_failed(whole_yours, "your own fixed desk/")
    yours = whole_yours.for_file(name)
    if not yours.green:
        wrong = [c for c in yours.cases if c.outcome in ("failed", "error")]
        detail = (wrong[0].message or wrong[0].details).strip().splitlines()[0] if wrong else ""
        fail(f"my_tests/{name} fails against your OWN fixed desk/ ({detail}). Either your fix "
             f"for the {bug_hint} bug isn't complete, or the fix broke something your test now "
             f"disagrees with -- read the failure with `uv run pytest work/{slug()}/my_tests/"
             f"{name}`.", see=PROJECT)


# ---------------------------------------------------------------------------------------------
# BUGS.md -- tolerant of ## or ###, any case, an optional title, and the colon either inside or
# outside the bold markers (mirrors interview-loop's tolerance for free-text sections)

_HEADING = re.compile(r"^#{2,3}[ \t]*bug[ \t]+(\d+)\b.*$", re.MULTILINE | re.IGNORECASE)
_FIELD = re.compile(
    r"^[ \t]*[-*]?[ \t]*({})[ \t]*:[ \t]*(.*?)(?=\n[ \t]*[-*]?[ \t]*(?:{})[ \t]*:|\Z)".format(
        "|".join(re.escape(f) for f in BUG_FIELDS), "|".join(re.escape(f) for f in BUG_FIELDS)),
    re.DOTALL | re.MULTILINE | re.IGNORECASE)


def _read_bugs_md() -> dict[int, dict[str, str]] | None:
    path = work_dir() / "BUGS.md"
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8-sig").replace("**", "")
    headings = list(_HEADING.finditer(text))
    out: dict[int, dict[str, str]] = {}
    for i, m in enumerate(headings):
        start = m.end()
        end = headings[i + 1].start() if i + 1 < len(headings) else len(text)
        body = text[start:end]
        entry: dict[str, str] = {}
        for raw_name, value in _FIELD.findall(body):
            canon = next(f for f in BUG_FIELDS if f.lower() == raw_name.strip().lower())
            entry[canon] = value.strip()
        out[int(m.group(1))] = entry
    return out


def _placeholder(text: str) -> bool:
    stripped = text.strip().strip(".")
    return stripped in ("", "...") or len(stripped) < 8


def check_bugs_md_entry(n: int, bug_hint: str) -> None:
    bugs = _read_bugs_md()
    if bugs is None:
        fail(f"I can't find work/{slug()}/BUGS.md yet. Add an entry for bug {n} (the {bug_hint} "
             f"bug): a \"## Bug {n}: <short title>\" heading, with Symptom, Root cause, Fix, "
             "Test and How production would have caught it.", see=BUGS_MD)
    if n not in bugs:
        fail(f"work/{slug()}/BUGS.md has no \"## Bug {n}\" entry yet (the {bug_hint} bug). Add "
             f"one with all five parts: {', '.join(BUG_FIELDS)}.", see=BUGS_MD)
    entry = bugs[n]
    missing = [f for f in BUG_FIELDS if _placeholder(entry.get(f, ""))]
    if missing:
        fail(f"work/{slug()}/BUGS.md's \"## Bug {n}\" entry is missing its {missing[0]} part "
             f"(the {bug_hint} bug) -- write what really happened, not a placeholder.",
             see=BUGS_MD)


def check_bug(n: int) -> None:
    """The common shape of one planted bug's check: the fix works, the learner's own regression
    test actually catches it (and only it), and BUGS.md documents it."""
    _, _, bug_hint = BUGS[n]
    BEHAVIOURAL[n]()
    check_regression_test(n)
    check_bugs_md_entry(n, bug_hint)


# ---------------------------------------------------------------------------------------------
# Behavioural probes: called directly on the learner's own (fixed) desk/, never on a mutant


def chunking_loses_no_words() -> None:
    retrieval, _ = load_desk()
    text = " ".join(f"word{i}" for i in range(1, 221))
    chunks = retrieval.chunk_text(text, max_words=80, overlap=20)
    rebuilt = [chunks[0]]
    for chunk in chunks[1:]:
        rebuilt.append(" ".join(chunk.split()[20:]))
    got = " ".join(rebuilt)
    expect(got == text,
           "desk/retrieval.py's chunk_text() still loses a word at the seam between chunks: "
           "joining the chunks back together (dropping each one's declared 20-word overlap) "
           "doesn't give back the text you started with. Check the arithmetic for where the "
           "next chunk starts, relative to the previous chunk's end and the overlap.",
           see=PROJECT)


def cosine_is_normalised() -> None:
    """Probes search() end to end, not cosine() in isolation: a constant (always-equal) cosine
    would pass a narrower test, but still rank a long, padded chunk above an exact short match.
    "long" is indexed FIRST, so a constant cosine's ties -- sort() is stable -- keep "long" on
    top instead of accidentally matching by input order."""
    retrieval, _ = load_desk()
    index = retrieval.build_index([
        ("long", "refund policy exactly covers this topic in full detail here now "
                + "refund policy " * 20),
        ("short", "refund policy"),
    ])
    ranked = [source_id for _, source_id, _ in retrieval.search(index, "refund policy", k=2)]
    expect(ranked[0] == "short",
           f"search() ranked {ranked!r} for 'refund policy': the padded chunk outranks the "
           "exact short match.", see=PROJECT)


def recall_never_inflates() -> None:
    retrieval, _ = load_desk()
    doubled = retrieval.recall_at_k(["g1", "g1"], ["g1"])
    expect(doubled <= 1.0,
           f"recall_at_k(['g1', 'g1'], ['g1']) gave {doubled!r}; recall can't go above 1.0.",
           see=PROJECT)
    partial = retrieval.recall_at_k(["g1", "g1"], ["g1", "g2"])
    expect(abs(partial - 0.5) < 1e-9,
           f"recall_at_k(['g1', 'g1'], ['g1', 'g2']) gave {partial!r}; retrieving the same gold "
           "id twice can't be worth more than retrieving it once.", see=PROJECT)


def context_keeps_the_question() -> None:
    _, agent = load_desk()
    chunks = [" ".join(f"chunk{i}word{j}" for j in range(60)) for i in range(5)]
    question = "What is the refund policy for international orders?"
    text = agent.build_context(chunks, question, budget=100)
    expect(len(text.split()) <= 100,
           f"build_context() returned {len(text.split())} words for a budget of 100.",
           see=PROJECT)
    expect("refund policy for international orders" in text,
           "build_context() dropped the question entirely from its output, at a 100-word "
           "budget with chunks that alone already fill it.", see=PROJECT)


def citations_match_after_dedup() -> None:
    _, agent = load_desk()
    chunks = [("docA", "first"), ("docA", "second"), ("docB", "third")]
    deduped, citation_map = agent.dedupe_citations(chunks)
    expect(len(deduped) == 2,
           f"dedupe_citations() gave {len(deduped)} texts after removing the repeated docA "
           "chunk; two of the three chunks share one source id.", see=PROJECT)
    expect(citation_map.get(2) == "docB",
           f"dedupe_citations()'s citation_map[2] is {citation_map.get(2)!r}, but the second "
           "text in its OWN deduplicated list is docB's.", see=PROJECT)


def _tool_call_reply(call_id: str, name: str, arguments: dict) -> dict:
    return {"choices": [{"message": {"content": None, "tool_calls": [
        {"id": call_id, "type": "function",
         "function": {"name": name, "arguments": json.dumps(arguments)}}]}}]}


def agent_names_a_valid_id_and_never_echoes_the_bad_one() -> None:
    """Probes what the model actually sees (_call_tool()'s own return value), not the raw
    exception message: it must name a real ticket id or the valid range. Mentioning the id that
    failed is fine ("no ticket TK-999; valid ids are TK-100-TK-104") -- the starter's actual bug
    is giving the model NOTHING usable ("invalid input"), not merely restating the bad id."""
    _, agent = load_desk()
    result = json.loads(agent._call_tool("get_ticket", {"ticket_id": "TK-999"}, index=None))
    message = str(result.get("error", ""))
    names_something_valid = (any(tid in message for tid in agent.TICKETS)
                             or bool(re.search(r"TK-\d+[^\d]{1,6}TK-\d+", message)))
    expect(names_something_valid,
           f"get_ticket()'s error, as the model actually sees it, is {message!r} -- it names no "
           "real ticket id and no valid id range.", see=PROJECT)


def agent_never_repeats_an_identical_failing_call() -> None:
    """Accepts either fix the lesson allows: stopping on its own, or substituting an error result
    and continuing. Either way, the exact same (tool, arguments) pair must never be sent to
    _call_tool() a second time -- so this counts real executions, not model calls or steps,
    which the two fixes shape differently."""
    _, agent = load_desk()
    target = ("get_ticket", json.dumps({"ticket_id": "TK-999"}))
    executions = {"n": 0}
    real_call_tool = agent._call_tool

    def counting_call_tool(name, arguments, index):
        if (name, json.dumps(arguments)) == target:
            executions["n"] += 1
        return real_call_tool(name, arguments, index)

    agent._call_tool = counting_call_tool
    try:
        calls = {"n": 0}

        def call_model(messages, tools):
            calls["n"] += 1
            return _tool_call_reply(f"call_{calls['n']}", "get_ticket", {"ticket_id": "TK-999"})

        agent.run_agent("What's the status of TK-999?", [], call_model, max_steps=6)
    finally:
        agent._call_tool = real_call_tool
    expect(executions["n"] == 1,
           f"run_agent() executed the exact same failing get_ticket(TK-999) call "
           f"{executions['n']} times (expected exactly once).", see=PROJECT)


def agent_answers_every_parallel_tool_call() -> None:
    """Checks the actual messages the agent sent, not just whether a second request succeeds:
    both tool_call_ids from the parallel turn must get their own "tool" reply, appended to the
    conversation -- not inferred after the fact from the next request going through."""
    _, agent = load_desk()
    state = {"step": 0}
    seen_messages: list[list[dict]] = []

    def call_model(messages, tools):
        seen_messages.append(messages)
        state["step"] += 1
        if state["step"] == 1:
            return {"choices": [{"message": {"content": None, "tool_calls": [
                {"id": "call_1", "type": "function",
                 "function": {"name": "get_ticket", "arguments": json.dumps({"ticket_id": "TK-101"})}},
                {"id": "call_2", "type": "function",
                 "function": {"name": "search_kb", "arguments": json.dumps({"query": "refund"})}},
            ]}}]}
        return {"choices": [{"message": {"content": "Ticket TK-101 is open.", "tool_calls": None}}]}

    agent.run_agent("Status of TK-101, and what's the refund policy?", [], call_model, max_steps=4)
    expect(len(seen_messages) >= 2,
           "run_agent() never made a second call after the parallel tool calls.", see=PROJECT)
    tool_messages = [m for m in seen_messages[-1] if m.get("role") == "tool"]
    answered = {m["tool_call_id"] for m in tool_messages}
    expect(answered == {"call_1", "call_2"},
           f"run_agent() asked the model for two tool calls at once, but the conversation it "
           f"sent back only has tool replies for {sorted(answered)!r} -- a real provider (and "
           "the course's fake) answers that with a 400.", see=PROJECT)


def retry_retries_429_never_400() -> None:
    _, agent = load_desk()

    def failing(status, message):
        calls = {"n": 0}

        def fn():
            calls["n"] += 1
            raise agent.CallError(status, message)

        try:
            agent.retry_call(fn, attempts=3, sleep=lambda s: None, rand=lambda: 1.0)
        except agent.CallError:
            pass
        return calls["n"]

    n429 = failing(429, "rate limited")
    expect(n429 == 3,
           f"retry_call() gave up after {n429} attempt(s) on a 429 (expected 3).", see=PROJECT)
    n400 = failing(400, "bad request")
    expect(n400 == 1,
           f"retry_call() called the function {n400} time(s) on a 400 (expected 1).",
           see=PROJECT)


def cache_key_includes_model_and_system_prompt() -> None:
    _, agent = load_desk()
    cache = agent.ResponseCache()
    cache.set("What's the weather?", "model-a", "sys-a", "It's sunny.")
    hit = cache.get("What's the weather?", "model-a", "sys-a")
    expect(hit == "It's sunny.",
           f"cache.get() for the exact same question, model and system prompt it was just "
           f"cached under gave {hit!r}, not the cached answer.", see=PROJECT)
    missed_model = cache.get("What's the weather?", "model-b", "sys-a")
    expect(missed_model is None,
           f"cache.get() for the same question under model-b, right after caching an answer "
           f"under model-a, gave {missed_model!r} -- model-a's own answer, not a fresh miss.",
           see=PROJECT)
    cache.set("What's the weather?", "model-a", "sys-b", "It's raining.")
    missed_prompt = cache.get("What's the weather?", "model-a", "sys-a")
    expect(missed_prompt == "It's sunny.",
           f"cache.get() for model-a's FIRST system prompt's question gave {missed_prompt!r} "
           "after a second answer was cached for model-a under a DIFFERENT system prompt -- "
           "that second write changed what the first prompt's own question returns.",
           see=PROJECT)


BEHAVIOURAL = {
    1: chunking_loses_no_words,
    2: cosine_is_normalised,
    3: recall_never_inflates,
    4: context_keeps_the_question,
    5: citations_match_after_dedup,
    6: lambda: (agent_names_a_valid_id_and_never_echoes_the_bad_one(),
               agent_never_repeats_an_identical_failing_call()),
    7: agent_answers_every_parallel_tool_call,
    8: retry_retries_429_never_400,
    9: cache_key_includes_model_and_system_prompt,
}


# ---------------------------------------------------------------------------------------------
# Task 6: run.jsonl, compared with its own live_run.json record


def committed_text(rel: str) -> str | None:
    r = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=work_root(), capture_output=True,
                       text=True, encoding="utf-8")
    return r.stdout if r.returncode == 0 else None


def run_jsonl_lines() -> list[dict]:
    rel = f"work/{slug()}/run.jsonl"
    text = committed_text(rel)
    if text is None:
        on_disk = (work_dir() / "run.jsonl").is_file()
        fail(f"{rel} isn't committed yet." + (
            " It's on your disk: git add it, commit and push." if on_disk else
            f" Run `uv run course live {slug()}`, then commit the run.jsonl it writes."),
             see=TASK6)
    try:
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    except ValueError:
        fail(f"The committed {rel} isn't valid JSON Lines (was it edited by hand?). Run the live "
             "command again and commit the new file.", see=TASK6)


def reply_matches_preview(text: str, preview: str) -> bool:
    """Whether `text` (a run.jsonl line's own reply, exactly as it came back) is what
    live_run.json's `preview` -- its masked prefix -- would come from. *** stands for whatever
    course.live's masking replaced there, so it matches any text, not exactly three characters."""
    if not preview:
        return True
    pattern = r"(?:.*?)".join(re.escape(part) for part in preview.split("***"))
    return re.match(pattern, text, re.DOTALL) is not None


def assistant_lines(lines: list[dict]) -> list[dict]:
    """run.jsonl's own per-attempt lines -- one per HTTP request, success or not, the same
    granularity live_run.json's calls list records (so a retried 429 pairs up one to one)."""
    return [t for t in lines if t.get("role") == "assistant" and t.get("call") is not None]
