"""A latency and cost budget test"""

OPTIONAL = True

import os  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import tempfile  # noqa: E402
import xml.etree.ElementTree as ET  # noqa: E402
from pathlib import Path  # noqa: E402

from _checks import (  # noqa: E402
    BUDGETS, EMBED, KEY, MODEL, SLUG, TASK7, course_root, get_function, run_local, script, solution,
)

from course.testing import fail, fake_llm, work_dir  # noqa: E402

TEST_FILE = "test_budget.py"
SLOW_TEXT = "Run `git reset --soft HEAD~1` [git-undo#8]."
PLANTED = {
    "slow": {"name": "planted-slow", "reply": {"text": SLOW_TEXT, "delay": 1.6,
                                              "usage": {"prompt_tokens": 1180, "completion_tokens": 62}}},
    "costly": {"name": "planted-costly", "reply": {"text": SLOW_TEXT,
                                                  "usage": {"prompt_tokens": 60000, "completion_tokens": 3000}}},
}


def test_percentile_95():
    """percentile_95() takes the nearest rank"""
    s = solution()
    func = get_function(s, "percentile_95")
    got = run_local("percentile_95([0.2, 0.4, 0.3])", func, [0.2, 0.4, 0.3]).value
    if got != 0.4:
        fail(f"percentile_95([0.2, 0.4, 0.3]) gave {got!r}, but with 3 numbers the nearest rank is "
             "the 3rd smallest, 0.4. Sort the numbers first.", see=BUDGETS)
    # 20 different numbers, so the 19th smallest (the p95) isn't the largest too.
    values = [round(0.1 * i, 1) for i in (7, 3, 19, 1, 12, 20, 5, 14, 9, 16, 2, 18, 11, 6, 15, 8,
                                           13, 4, 17, 10)]
    got = run_local("percentile_95(<20 numbers>)", func, values).value
    want = sorted(values)[18]  # ceil(0.95 * 20) = 19th, counting from 1: 1.9
    if got != want:
        fail(f"percentile_95() of 20 numbers gave {got!r}, but the 95th percentile by nearest rank "
             f"is the 19th smallest, {want}: sort them, then take ordered[math.ceil(0.95 * n) - 1].",
             see=BUDGETS)
    got = run_local("percentile_95([1.0] * 19 + [9.0])", func, [1.0] * 19 + [9.0]).value
    if got != 1.0:
        fail(f"percentile_95([1.0] * 19 + [9.0]) gave {got!r}, but it's 1.0: with 20 numbers, one "
             "slow answer is the 1 in 20 the p95 allows. Take ordered[math.ceil(0.95 * n) - 1].",
             see=BUDGETS)


def test_cost_of():
    """cost_of() prices the prompt and completion tokens separately"""
    s = solution()
    func = get_function(s, "cost_of")
    usage = {"prompt_tokens": 1_000_000, "completion_tokens": 200_000, "total_tokens": 1_200_000}
    got = run_local("cost_of(usage, {\"input\": 0.3, \"output\": 2.5})", func, usage,
                    {"input": 0.3, "output": 2.5}).value
    if not isinstance(got, (int, float)) or abs(got - 0.8) > 1e-9:
        fail(f"cost_of() of a million prompt tokens and 200,000 completion tokens, at $0.30 and "
             f"$2.50 a million, gave {got!r}, but it's 0.30 + 0.50 = 0.80 dollars. Price each kind "
             "at its own rate, per million tokens, and use the prices argument.", see=BUDGETS)
    got = run_local("cost_of(usage, {\"input\": 1.0, \"output\": 4.0})", func, usage,
                    {"input": 1.0, "output": 4.0}).value
    if not isinstance(got, (int, float)) or abs(got - 1.8) > 1e-9:
        fail(f"cost_of() of the same usage at $1.00 and $4.00 a million gave {got!r}, but it's "
             "1.00 + 0.80 = 1.80 dollars. Use the prices argument, not PRICES: a caller may pass "
             "other prices.", see=BUDGETS)
    if run_local("cost_of(None)", func, None).value != 0:
        fail("cost_of(None) should be 0: no usage, no model call, nothing paid.", see=BUDGETS)


def run_budget_tests(llm):
    """The learner's test_budget.py, run with pytest against this fake: (passed, failed, output)."""
    with tempfile.TemporaryDirectory() as folder:
        report = Path(folder) / "report.xml"
        env = {k: v for k, v in os.environ.items() if not k.startswith(("LLM_", "ASSISTANT_MIN"))}
        env.update(LLM_BASE_URL=llm.base_url, LLM_API_KEY=KEY, LLM_MODEL=MODEL,
                   LLM_EMBED_MODEL=EMBED, ASSISTANT_MIN_SCORE="0.70",
                   ASSISTANT_CORPUS=str(course_root() / "data" / "course-lessons.jsonl"),
                   ASSISTANT_CACHE=str(course_root() / ".cache" / "assistant"))
        r = subprocess.run([sys.executable, "-m", "pytest", TEST_FILE, "-q", "-p", "no:cacheprovider",
                            "--rootdir", str(work_dir()), "--junitxml", str(report)],
                           cwd=work_dir(), env=env, capture_output=True, text=True, timeout=240)
        if not report.is_file():
            return 0, 0, r.stdout + r.stderr
        suite = ET.parse(report).getroot()
        suite = suite if suite.tag == "testsuite" else suite.find("testsuite")
        tests = int(suite.get("tests", 0))
        bad = int(suite.get("failures", 0)) + int(suite.get("errors", 0))
        return tests - bad, bad, r.stdout + r.stderr


def planted(kind):
    data = script()
    data["rules"] = [PLANTED[kind], *data["rules"]]
    return data


def test_budget_tests_pass_and_catch_regressions():
    """your test_budget.py passes on the fake, and fails when it gets slow or costly"""
    solution()
    if not (work_dir() / TEST_FILE).is_file():
        fail(f"There's no work/{SLUG}/{TEST_FILE} yet. Make it, with the tests from Task 7.",
             see=TASK7)
    with fake_llm() as llm:
        passed, failed, output = run_budget_tests(llm)
    if passed == 0 and failed == 0:
        fail(f"pytest ran no tests in {TEST_FILE}. Name each test function test_..., and run it "
             f"yourself: uv run pytest work/{SLUG}/{TEST_FILE}\n{output[-800:]}", see=TASK7)
    if failed:
        fail(f"{TEST_FILE} fails on the fake model, where the assistant is fast and cheap. Run it "
             f"yourself (with the fake running): uv run pytest work/{SLUG}/{TEST_FILE}\n"
             f"{output[-1200:]}", see=TASK7)
    if passed < 2:
        fail(f"{TEST_FILE} has {passed} test: write one for the p95 latency and one for the cost "
             "per question.", see=TASK7)
    for kind, why in (("slow", "every answer takes 1.6 s more"),
                      ("costly", "every answer costs 50 times as many tokens")):
        with fake_llm(planted(kind)) as llm:
            passed, failed, output = run_budget_tests(llm)
            reached = any(r.get("rule") == PLANTED[kind]["name"] for r in llm.model_requests)
        if not reached:
            fail(f"Your {TEST_FILE} never asked the model a question. Ask questions the lessons "
                 "answer (like the three in Task 7), without a cache, so each one reaches the "
                 "model.", see=TASK7)
        if not failed:
            fail(f"The course made the fake {kind} ({why}), and your {TEST_FILE} still passed. A "
                 f"budget test must fail then: check the p95 of the answers' seconds against "
                 "P95_SECONDS, and the average cost_of(result[\"usage\"]) against "
                 "DOLLARS_PER_QUESTION.", see=BUDGETS)
