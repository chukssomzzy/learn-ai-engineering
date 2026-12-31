"""interview-design: the module's checks, the given interviewer, its fake fragment and the
lesson. Every deliverable but estimates.py is markdown, so MISTAKES breaks one file's rule at a
time, through solutions.interview_design's write_* helpers, keeping every other file right.
"""

from __future__ import annotations

import ast
import http.server
import json
import os
import re
import subprocess
import sys
import threading

import pytest
from helpers import ROOT, course, load_checks, start
from solutions import interview_design as ref

from course.testing import fake_llm

SLUG = "interview-design"
MODULE = ROOT / "modules" / SLUG
LESSON = (MODULE / "lesson.md").read_text()
SCRIPT = json.loads((MODULE / "fake_llm.json").read_text())
INTERVIEWER = (MODULE / "starter" / "interviewer.py").read_text()
CANONICAL = (ROOT / "tests" / "interviewer_base" / "interviewer.py").read_text()


def check(learner):
    return course(learner, "check", SLUG)


# ---------------------------------------------------------------------------------------------
# The module's files


def test_task_titles_match_the_lesson():
    headings = set(re.findall(r"^### Task (\d+): (.+)$", LESSON, re.MULTILINE))
    files = sorted((MODULE / "tests").glob("test_task*.py"))
    assert len(files) == 7
    for f in files:
        number = re.match(r"test_task(\d+)_", f.name).group(1)
        title = ast.get_docstring(ast.parse(f.read_text())).strip()
        assert (number, title) in headings, (
            f"{f.name}: no '### Task {number}: {title}' in lesson.md")
    optional = sorted(f.name for f in files if "OPTIONAL = True" in f.read_text())
    assert optional == ["test_task6_a_second_prompt.py", "test_task7_the_bad_day.py"]


def test_module_tests_never_skip():
    for f in (MODULE / "tests").glob("*.py"):
        assert "skip" not in f.read_text().lower(), f.name


def test_starter_ships_the_interviewer_unchanged():
    assert INTERVIEWER == CANONICAL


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
    assert 'live = "uv run python work/interview-design/interviewer.py review ' in entry
    assert "--design work/interview-design/design.md" in entry
    assert "--out work/interview-design/review.jsonl" in entry
    assert "--json-out work/interview-design/review.json" in entry


def test_starting_without_the_required_module_only_warns(learner):
    """`requires` names interview-loop, built alongside: starting still works, with a heads-up"""
    r = course(learner, "start", SLUG)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "isn't complete yet" in r.stdout and "Traceback" not in r.stderr
    assert (learner / "work" / SLUG / "estimates.py").is_file()


def test_fake_fragment_only_reuses_the_shared_interviewer_rules():
    shared = json.loads((ROOT / "tests" / "interviewer_base" / "fake_llm.json").read_text())
    shared_names = {r["name"] for r in shared["rules"]}
    for rule in SCRIPT["rules"]:
        assert rule["name"] in shared_names, rule["name"]
        assert rule["name"].startswith("interviewer-")


# ---------------------------------------------------------------------------------------------
# The reference deliverables, through the CLI


def test_unwritten_starter_is_explained(learner):
    start(learner, SLUG)
    r = check(learner)
    assert r.returncode == 1
    assert f"I can't find work/{SLUG}/questions.md" in r.stdout
    assert "Task 1: Clarify" in r.stdout


def test_reference_solution_passes_every_task(learner):
    start(learner, SLUG)
    ref.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
    assert "Task 6 (optional): A second prompt" in r.stdout
    assert "Task 7 (optional): The bad day" in r.stdout


def test_optional_tasks_do_not_block_completion(learner):
    start(learner, SLUG)
    ref.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "5/5 tasks done" in r.stdout
    assert "✗ Task 6 (optional)" in r.stdout
    assert "· Task 7 (optional)" in r.stdout


def test_task_5_needs_a_committed_live_run_from_a_real_model(learner):
    start(learner, SLUG)
    ref.write_questions(learner)
    ref.write_estimates(learner)
    ref.write_design(learner)
    ref.write_tradeoff(learner)
    rel = f"work/{SLUG}/live_run.json"

    def task_5_fails_with(message):
        r = check(learner)
        assert r.returncode == 1 and "✗ Task 5: Run it on a real model" in r.stdout, r.stdout
        assert message in r.stdout, r.stdout
        return r

    r = task_5_fails_with(f"There's no {rel} yet")
    assert "✓ Task 4: Defend a trade-off" in r.stdout
    ref.record_review_run(learner, commit=False)
    task_5_fails_with(f"{rel} isn't committed yet")
    ref.record_review_run(learner, model="course-model")
    task_5_fails_with("from a run on the course's fake model")
    ref.record_review_run(learner, calls_to_keep=1)
    task_5_fails_with("successful call(s) to the model, and this task needs at least 2")
    ref.record_review_run(learner)
    r = check(learner)
    assert r.returncode == 0 and "✓ Task 5: Run it on a real model" in r.stdout, r.stdout


# ---------------------------------------------------------------------------------------------
# _checks.py's pure helpers, directly: no git repo or subprocess needed for these


def test_strip_fences_blanks_a_fenced_block_but_keeps_its_line_count():
    checks = load_checks(MODULE)
    text = "before\n```\n| not | a | table |\n## not a heading\n```\nafter"
    out = checks.strip_fences(text)
    assert out.splitlines() == ["before", "", "", "", "", "after"]


def test_sections_ignores_headings_inside_a_fence():
    checks = load_checks(MODULE)
    text = "## Real\nbody\n```\n## Fake heading inside a fence\n```\nmore body"
    found = checks.sections(text)
    assert list(found) == ["Real"]
    assert "more body" in found["Real"]


def test_tables_in_keeps_two_tables_in_one_document_separate():
    checks = load_checks(MODULE)
    text = ("| Metric | Value |\n|---|---|\n| a | 1 |\n\nsome prose\n\n"
           "| Step | p95 (ms) |\n|---|---|\n| x | 10 |\n| y | 20 |\n")
    tables = checks.tables_in(text)
    assert len(tables) == 2
    assert tables[0]["header"] == ["Metric", "Value"] and tables[0]["rows"] == [["a", "1"]]
    assert tables[1]["rows"] == [["x", "10"], ["y", "20"]]


def test_find_table_matches_a_header_cell_case_insensitively():
    checks = load_checks(MODULE)
    text = "| Step | P95 (ms) |\n|---|---|\n| x | 10 |\n"
    table = checks.find_table(text, r"p95")
    assert table is not None and checks.column_index(table, r"p95") == 1


def test_slo_ms_reads_seconds_and_milliseconds():
    checks = load_checks(MODULE)
    assert checks.slo_ms("**Latency SLO (p95):** 4 s") == 4000
    assert checks.slo_ms("**Latency SLO (p95):** 4000 ms") == 4000
    assert checks.slo_ms("no slo here") is None


def test_money_after_reads_a_dollar_figure_after_its_label():
    checks = load_checks(MODULE)
    assert checks.money_after("**Cost per 1,000 requests:** $1.35", checks.COST_LABEL) == 1.35
    assert checks.money_after("nothing here", checks.COST_LABEL) is None


def test_category_lines_matches_case_insensitively():
    checks = load_checks(MODULE)
    found = checks.category_lines("- [Users] how many?\n- [COST] how much?\n")
    assert found["users"] and found["cost"]
    assert not found["safety"]


def test_section_starting_with_matches_a_chosen_suffix():
    checks = load_checks(MODULE)
    text = "## Alternative A: Retrieval\nbody a\n\n## Alternative B: Long context\nbody b\n"
    heading, lines = checks.section_starting_with(text, "Alternative A")
    assert heading == "Alternative A: Retrieval" and lines == ["body a", ""]


def test_a_bom_and_a_curly_apostrophe_dont_hide_what_i_d_cut(learner):
    """A BOM at the file's start, and a curly apostrophe in "What I'd cut", still pass Task 3"""
    _base(learner)
    text = ref.DESIGN_MD.replace("What I'd cut", "What I\u2019d cut")
    (learner / "work" / SLUG / "design.md").write_bytes(b"\xef\xbb\xbf" + text.encode())
    r = check(learner)
    assert "✓ Task 3: The design doc" in r.stdout, r.stdout


# ---------------------------------------------------------------------------------------------
# Likely mistakes, one rule at a time


def _base(learner):
    start(learner, SLUG)
    ref.write_questions(learner)
    ref.write_estimates(learner)
    ref.write_design(learner)
    ref.write_tradeoff(learner)


MISTAKES = {
    "questions_too_few": (
        lambda learner: ref.write_questions(learner, text="- [users] Just one question?\n"),
        "Task 1", "at least 8"),
    "questions_missing_category": (
        lambda learner: ref.write_questions(learner, text="\n".join(
            line for line in ref.QUESTIONS_MD.splitlines() if "[safety]" not in line)),
        "Task 1", "[safety]"),
    "questions_no_numbers": (
        lambda learner: ref.write_questions(learner, text=ref.QUESTIONS_MD.split(
            "## Assumptions")[0] + "## Assumptions\n\nSome reasonable amount of traffic.\n"),
        "Task 1", "doesn't say much with numbers"),
    "estimates_not_written": (
        lambda learner: ref.write_estimates(learner, text=ref.ESTIMATES_PY.replace(
            "return {\"input\": system_prompt_tokens", "raise NotImplementedError\n    return "
            "{\"input\": system_prompt_tokens", 1)),
        "Task 2", "raise NotImplementedError"),
    "estimates_placeholder_assumptions": (
        lambda learner: ref.write_estimates(learner, text=ref.ESTIMATES_PY.replace(
            str(ref.ASSUMPTIONS), str({k: 0 for k in ref.ASSUMPTIONS}), 1)),
        "Task 2", "placeholder values"),
    "design_missing_section": (
        lambda learner: ref.write_design(learner, text=ref.DESIGN_MD.split("## What I'd cut")[0]),
        "Task 3", "What I'd cut"),
    "design_over_word_limit": (
        lambda learner: ref.write_design(learner, text=ref.DESIGN_MD.replace(
            "## Models\n\nOne hosted model", "## Models\n\n" + " ".join(["word"] * 320), 1)),
        "Task 3", "word limit"),
    "design_no_slo": (
        lambda learner: ref.write_design(learner, text=ref.DESIGN_MD.replace(
            "**Latency SLO (p95):** 4 s. ", "")),
        "Task 3", "doesn't state a latency SLO"),
    "design_estimates_mismatch": (
        lambda learner: ref.write_design(learner, text=ref.DESIGN_MD.replace(
            "| Daily cost (USD) | 24.25 |", "| Daily cost (USD) | 999.99 |", 1)),
        "Task 3", "doesn't hold the same table"),
    "design_no_diagram": (
        lambda learner: ref.write_design(learner, text=re.sub(
            r"```\ncustomer.*?```\n", "", ref.DESIGN_MD, flags=re.DOTALL)),
        "Task 3", "has no diagram"),
    "design_latency_over_slo": (
        lambda learner: ref.write_design(learner, text=ref.DESIGN_MD.replace(
            "| Model call (prefill + decode) | LLM API | 900 | 3200 |",
            "| Model call (prefill + decode) | LLM API | 900 | 30000 |", 1)),
        "Task 3", "over its own stated SLO"),
    "design_few_failure_rows": (
        lambda learner: ref.write_design(learner, text=ref.DESIGN_MD.replace(
            ref.FAILURE_TABLE, "\n".join(ref.FAILURE_TABLE.splitlines()[:4]) + "\n", 1)),
        "Task 3", "at least 5"),
    "design_evals_no_metric": (
        lambda learner: ref.write_design(learner, text=ref.DESIGN_MD.replace(
            "recall@5 on retrieval, and faithfulness", "a vague sense of quality", 1)),
        "Task 3", "doesn't name a real metric"),
    "tradeoff_missing_alternative": (
        lambda learner: ref.write_tradeoff(learner, text=ref.TRADEOFF_MD.split(
            "## Alternative B")[0] + "## Decision\nAlternative A.\n\n## Flip condition\nNever.\n"),
        "Task 4", "Alternative B"),
    "tradeoff_cost_mismatch": (
        lambda learner: ref.write_tradeoff(learner, text=ref.TRADEOFF_MD.replace(
            "$1.35", "$9.99").replace("$5.11", "$9.98")),
        "Task 4", "Neither alternative's"),
    "tradeoff_decision_names_nothing": (
        lambda learner: ref.write_tradeoff(learner, text=ref.TRADEOFF_MD.replace(
            "Alternative A. Retrieval costs", "We'll go with the cheaper one. It costs", 1)),
        "Task 4", "doesn't name which alternative"),
    "tradeoff_flip_condition_no_number": (
        lambda learner: ref.write_tradeoff(learner, text=ref.TRADEOFF_MD.split(
            "## Flip condition")[0] + "## Flip condition\n\nIf the help centre got a lot "
            "smaller, we'd switch.\n"),
        "Task 4", "has no number in it"),
}


@pytest.mark.parametrize("name", MISTAKES)
def test_likely_mistake_gets_its_own_message(learner, name):
    setup, task, message = MISTAKES[name]
    _base(learner)
    setup(learner)
    r = check(learner)
    assert r.returncode == 1, r.stdout
    assert f"✗ {task}" in r.stdout, r.stdout
    assert message in r.stdout, r.stdout


OPTIONAL_MISTAKES = {
    "design2_few_failure_rows": (
        lambda learner: ref.write_design2(learner, text=ref.DESIGN2_MD.replace(
            ref.FAILURE_TABLE_2, "\n".join(ref.FAILURE_TABLE_2.splitlines()[:4]) + "\n", 1)),
        "Task 6", "at least 5"),
    "bad_day_fallback_cost_same_as_main": (
        lambda learner: ref.write_bad_day(learner, text=ref.BAD_DAY_MD.replace(
            "**Fallback cost per 1,000 requests:** $0.31",
            "**Fallback cost per 1,000 requests:** $1.35", 1)),
        "Task 7", "is the same as tradeoff.md's main design"),
    "bad_day_one_degradation": (
        lambda learner: ref.write_bad_day(learner, text=ref.BAD_DAY_MD.split(
            "## What degrades")[0] + "## What degrades\n\n- Only one thing changes.\n"),
        "Task 7", "fewer than 2 things"),
}


@pytest.mark.parametrize("name", OPTIONAL_MISTAKES)
def test_optional_mistake_is_explained_without_failing_the_module(learner, name):
    setup, task, message = OPTIONAL_MISTAKES[name]
    _base(learner)
    ref.record_review_run(learner)
    ref.write_design2(learner)
    ref.write_bad_day(learner)
    setup(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert f"✗ {task} (optional)" in r.stdout, r.stdout
    assert message in r.stdout, r.stdout


# ---------------------------------------------------------------------------------------------
# The fake plays the reviewer offline


def _answers_file(tmp, answers):
    path = tmp / "answers.md"
    path.write_text("\n---\n".join(answers) + "\n")
    return path


def _run_review(base_url, tmp):
    """The shipped interviewer.py, for real, against `base_url`: (exit code, transcript lines).
    Run straight from modules/interview-design/starter/ so INTERVIEW_DATA points it at the real
    data/interview/."""
    env = {**os.environ, "LLM_BASE_URL": base_url, "LLM_API_KEY": "course-test-key",
          "LLM_MODEL": "course-model", "INTERVIEW_DATA": str(ROOT / "data" / "interview")}
    (tmp / "design.md").write_text(ref.DESIGN_MD)
    out = tmp / "review.jsonl"
    r = subprocess.run(
        [sys.executable, str(MODULE / "starter" / "interviewer.py"), "review", "--design",
         str(tmp / "design.md"), "--out", str(out), "--json-out", str(tmp / "review.json"),
         "--answers", str(_answers_file(tmp, ref.ANSWERS))],
        cwd=tmp, env=env, capture_output=True, text=True, timeout=30)
    lines = [json.loads(line) for line in out.read_text().splitlines()] if out.is_file() else []
    return r, lines


def test_the_fake_plays_a_full_design_review(tmp_path):
    with fake_llm(MODULE / "fake_llm.json") as llm:
        r, lines = _run_review(llm.base_url, tmp_path)
    assert r.returncode == 0, r.stderr
    assert lines[0]["mode"] == "review"
    model_lines = [t for t in lines if t["role"] == "interviewer" and t["call"] is not None]
    assert len(model_lines) == 2
    assert [t["kind"] for t in model_lines] == ["review", "answers_score"]
    follow_ups = [t for t in lines if t.get("kind") == "follow_up"]
    assert len(follow_ups) == 3


def test_every_rule_in_the_fragment_is_reached(tmp_path):
    with fake_llm(MODULE / "fake_llm.json") as llm:
        r, _ = _run_review(llm.base_url, tmp_path)
        rules = [req["rule"] for req in llm.model_requests]
    assert r.returncode == 0, r.stderr
    names = {rule["name"] for rule in SCRIPT["rules"]}
    assert names - set(rules) == set()


# ---------------------------------------------------------------------------------------------
# A genuine run, through course.live's own recording proxy, pairs the way Task 5's check expects


def test_a_real_run_through_the_proxy_pairs_with_its_own_record(tmp_path):
    """Drive the shipped interviewer.py through course.live.start_proxy, the same recording
    proxy `course live` uses, instead of solutions.interview_design's hand-built fixture."""
    from course import live

    checks = load_checks(MODULE)
    with fake_llm(MODULE / "fake_llm.json") as llm:
        proxy = live.start_proxy(llm.base_url)
        try:
            r, lines = _run_review(proxy.base_url, tmp_path)
            calls = list(proxy.calls)
        finally:
            proxy.shutdown()
            proxy.server_close()
    assert r.returncode == 0, r.stderr
    model_lines = [t for t in lines if t["role"] == "interviewer" and t["call"] is not None]
    assert len(model_lines) == len(calls) == 2
    for call, line in zip(calls, model_lines):
        preview = call.get("reply_preview") or ""
        text = line.get("text") or ""
        assert checks.reply_matches_preview(text, preview), (call, line)
    assert sorted({c["model"] for c in calls}) == sorted({t["model"] for t in model_lines})


def test_task_5_catches_a_mismatched_preview(learner):
    _base(learner)
    ref.record_review_run(learner, corrupt_preview=True)
    r = check(learner)
    assert r.returncode == 1 and "✗ Task 5: Run it on a real model" in r.stdout, r.stdout
    assert "isn't the start of review.jsonl" in r.stdout, r.stdout


def test_task_5_catches_a_record_naming_a_different_model(learner):
    _base(learner)
    ref.record_review_run(learner, record_model="gemini-3.5-flash")
    r = check(learner)
    assert r.returncode == 1 and "✗ Task 5: Run it on a real model" in r.stdout, r.stdout
    assert "name" in r.stdout and "gemini-3.5-flash" in r.stdout, r.stdout


class _KeyEchoHandler(http.server.BaseHTTPRequestHandler):
    """A stand-in model server (see interview-loop's own version of this test for why
    course.fake_llm itself can't be used here: it always sends the X-Course-Fake header)."""

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        self.rfile.read(length)
        auth = self.headers.get("Authorization", "")
        key = auth.removeprefix("Bearer ").strip()
        # "note" goes FIRST: the full reply is well over 600 characters (PREVIEW), and a key
        # placed after that point would never appear in the truncated preview either way --
        # masked or not -- which would make this test's own assertion meaningless.
        text = json.dumps({"note": key, **ref.SECTIONS_REPLY})
        body = json.dumps({
            "id": "resp-1", "object": "chat.completion", "model": "stand-in-model",
            "choices": [{"message": {"content": text}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 5, "completion_tokens": 5, "total_tokens": 10},
        }).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def test_task_5_masking_the_configured_key_does_not_break_pairing(tmp_path, learner):
    """course.live's proxy masks the literal LLM_API_KEY from reply_preview, not just key-shaped
    patterns -- driven through the real interviewer.py and the real course.live.start_proxy."""
    from course import live

    key = "a-local-test-key"
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _KeyEchoHandler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        proxy = live.start_proxy(f"http://127.0.0.1:{httpd.server_address[1]}", secrets=[key])
        try:
            env = {**os.environ, "LLM_BASE_URL": proxy.base_url, "LLM_API_KEY": key,
                  "LLM_MODEL": "stand-in-model", "INTERVIEW_DATA": str(ROOT / "data" / "interview")}
            (tmp_path / "design.md").write_text(ref.DESIGN_MD)
            out = tmp_path / "review.jsonl"
            r = subprocess.run(
                [sys.executable, str(MODULE / "starter" / "interviewer.py"), "review", "--design",
                 str(tmp_path / "design.md"), "--out", str(out), "--max-calls", "2", "--answers",
                 str(_answers_file(tmp_path, ref.ANSWERS))],
                cwd=tmp_path, env=env, capture_output=True, text=True, timeout=30)
            lines = [json.loads(line) for line in out.read_text().splitlines()]
            calls = list(proxy.calls)
        finally:
            proxy.shutdown()
            proxy.server_close()
    finally:
        httpd.shutdown()
        httpd.server_close()
    assert r.returncode == 1, r.stderr  # the key-echoing reply is never valid review JSON
    model_lines = [t for t in lines if t.get("role") == "interviewer" and t.get("call") is not None]
    assert model_lines and all(key in line["text"] for line in model_lines)
    assert all(key not in (c.get("reply_preview") or "") for c in calls)
    assert all("***" in (c.get("reply_preview") or "") for c in calls)
