"""interview-loop: the module's checks, the given interviewer, its fake fragment and the lesson.

Every deliverable here is a markdown or JSON Lines file, not code, so there's no `solution.py` to
mutate task by task: `MISTAKES` instead breaks one file's rule at a time, through
`solutions.interview_loop`'s `write_*` helpers, keeping every other file right.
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
from helpers import ROOT, commit_all, course, load_checks, start
from solutions import interview_loop as ref

from course.testing import fake_llm

SLUG = "interview-loop"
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
    assert optional == ["test_task6_questions_you_ask_them.py", "test_task7_a_second_posting.py"]


def test_module_tests_never_skip():
    """Skipped checks count as passed, so a module check must never skip."""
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
    assert 'requires = ["llm-capstone"]' in entry
    assert "optional = true" in entry
    assert 'live = "uv run python work/interview-loop/interviewer.py recruiter ' in entry
    assert "--portfolio work/interview-loop/portfolio.md" in entry
    assert "--out work/interview-loop/screen.jsonl" in entry


def test_fake_fragment_only_reuses_the_shared_interviewer_rules():
    """No new fake capability: every rule name and its system-prompt match come from the shared
    tests/interviewer_base/fake_llm.json fragment, used here for the recruiter mode only."""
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
    assert f"I can't find work/{SLUG}/posting.md" in r.stdout
    assert "Task 1: Map a posting" in r.stdout


def test_reference_solution_passes_every_task(learner):
    start(learner, SLUG)
    ref.solve(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "✗" not in r.stdout, r.stdout
    assert "Task 6 (optional): Questions you ask them" in r.stdout
    assert "Task 7 (optional): A second posting" in r.stdout


def test_optional_tasks_do_not_block_completion(learner):
    start(learner, SLUG)
    ref.solve_required(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert "5/5 tasks done" in r.stdout
    # Only the first unfinished task is ever expanded (ui.py's `next_shown`); Task 7 is left
    # unwritten too, but shows folded as "·", one line, not its own "✗".
    assert "✗ Task 6 (optional)" in r.stdout
    assert "· Task 7 (optional)" in r.stdout


def test_task_5_needs_a_committed_live_run_from_a_real_model(learner):
    start(learner, SLUG)
    ref.seed_portfolio(learner)
    ref.write_posting(learner)
    ref.write_map(learner)
    ref.write_portfolio(learner)
    ref.write_stories(learner)
    ref.write_pitch(learner)
    rel = f"work/{SLUG}/live_run.json"

    def task_5_fails_with(message):
        r = check(learner)
        assert r.returncode == 1 and "✗ Task 5: Run it on a real model" in r.stdout, r.stdout
        assert message in r.stdout, r.stdout
        return r

    r = task_5_fails_with(f"There's no {rel} yet")
    assert "✓ Task 4: Your introduction" in r.stdout
    ref.record_live_run(learner, commit=False)
    task_5_fails_with(f"{rel} isn't committed yet")
    ref.record_live_run(learner, model="course-model")
    task_5_fails_with("from a run on the course's fake model")
    ref.record_live_run(learner, calls_to_keep=2)
    task_5_fails_with("successful call(s) to the model, and this task needs at least 4")
    ref.record_live_run(learner)
    r = check(learner)
    assert r.returncode == 0 and "✓ Task 5: Run it on a real model" in r.stdout, r.stdout


# ---------------------------------------------------------------------------------------------
# _checks.py's pure helpers, directly: no git repo or subprocess needed for these


def test_canonicalize_matches_headings_case_insensitively():
    checks = load_checks(MODULE)
    found = {"situation": ["a"], "Action": ["b"]}
    out = checks.canonicalize(found, ("Situation", "Task", "Action", "Result"))
    assert out == {"Situation": ["a"], "Action": ["b"]}


def test_links_in_handles_the_gfm_title_form():
    checks = load_checks(MODULE)
    text = '[the retro](../git-capstone/retro.md "see the retro")'
    assert checks.links_in(text) == ["../git-capstone/retro.md"]


def test_link_candidates_cover_every_resolving_form():
    checks = load_checks(MODULE)
    assert "work/llm-capstone/pipeline.py" in checks._link_candidates(
        "../llm-capstone/pipeline.py")
    assert "work/llm-capstone/pipeline.py" in checks._link_candidates(
        "/work/llm-capstone/pipeline.py")
    assert "work/llm-capstone/pipeline.py" in checks._link_candidates(
        "work/llm-capstone/pipeline.py")


def test_table_data_rows_without_leading_pipes_and_whatever_the_header_says():
    checks = load_checks(MODULE)
    text = "topic | module | link\n---|---|---\na | b | c\nd | e | f\n"
    assert checks.table_data_rows(text) == [["a", "b", "c"], ["d", "e", "f"]]


def test_table_data_rows_with_no_separator_assumes_row_zero_is_the_header():
    checks = load_checks(MODULE)
    text = "| x | y | z |\n| a | b | c |\n"
    assert checks.table_data_rows(text) == [["a", "b", "c"]]


def test_reply_matches_preview_treats_stars_as_a_wildcard():
    checks = load_checks(MODULE)
    assert checks.reply_matches_preview("your key is sk-abc123, noted", "your key is ***, noted")
    assert not checks.reply_matches_preview("a totally different reply", "your key is ***, noted")


# ---------------------------------------------------------------------------------------------
# Likely mistakes, one rule at a time


def _base(learner):
    start(learner, SLUG)
    ref.solve_required(learner)


MISTAKES = {
    "map_too_few_rows": (
        lambda learner: ref.write_map(learner, text=ref.map_md(ref.MAP_ROWS[:5])),
        "Task 1", "at least 8"),
    "map_empty_evidence": (
        lambda learner: ref.write_map(learner, text=ref.map_md(
            [*ref.MAP_ROWS[:-1], ("A requirement", "llm-rag", "")])),
        "Task 1", "empty evidence cell"),
    "map_directory_evidence": (
        lambda learner: ref.write_map(learner, text=ref.map_md(
            [*ref.MAP_ROWS[:-1], ("A requirement", "llm-rag", "work/llm-capstone")])),
        "Task 1", "work/llm-capstone"),
    "map_unknown_slug": (
        lambda learner: ref.write_map(learner, text=ref.map_md(
            [*ref.MAP_ROWS[:-1], ("A requirement", "not-a-real-slug", ref.MAP_ROWS[-1][2])])),
        "Task 1", "not-a-real-slug"),
    "map_uncommitted_evidence": (
        lambda learner: ref.write_map(learner, text=ref.map_md(
            [*ref.MAP_ROWS[:-1], ("A requirement", "llm-rag", "work/interview-loop/nope.md")])),
        "Task 1", "work/interview-loop/nope.md"),
    "posting_too_short": (
        lambda learner: ref.write_posting(learner, text="A one-line posting.\n"),
        "Task 1", "Paste a real 2026 posting"),
    "portfolio_missing_section": (
        lambda learner: ref.write_portfolio(learner, text=ref.portfolio_md().split(
            "## LLM capstone")[0]),
        "Task 2", "LLM capstone"),
    "portfolio_missing_part": (
        lambda learner: ref.write_portfolio(
            learner, text=ref.portfolio_md().replace("**Trade-off:**", "Trade-off:", 1)),
        "Task 2", "\"## Git capstone\" is missing its **Trade-off:**"),
    "portfolio_over_word_limit": (
        lambda learner: ref.write_portfolio(learner, text=ref.portfolio_md().replace(
            "**Problem:** A team kept losing work to merge conflicts on a shared recipe repo.",
            "**Problem:** " + " ".join(["word"] * 200), 1)),
        "Task 2", "word limit"),
    "portfolio_broken_link": (
        lambda learner: ref.write_portfolio(learner, text=ref.portfolio_md().replace(
            "work/git-capstone/retro.md", "work/git-capstone/missing.md", 1)),
        "Task 2", "work/git-capstone/missing.md"),
    "portfolio_no_number": (
        lambda learner: ref.write_portfolio(learner, text=ref.portfolio_md(
            llm_number="It went well, by every measure I looked at.")),
        "Task 2", "doesn't quote any number"),
    "stories_missing_heading": (
        lambda learner: ref.write_stories(learner, text=ref.STORIES_MD.replace(
            "### Result\nThe merge landed clean, their PR merged that afternoon, and I wrote up "
            "the conflict's cause so\nthe team's branching order wouldn't repeat it.\n\n", "")),
        "Task 3", "Result"),
    "stories_over_word_limit": (
        lambda learner: ref.write_stories(learner, text=ref.STORIES_MD.replace(
            "### Situation\nA teammate's branch had drifted from main for two weeks, and their "
            "pull request had 40\nconflicting lines across three files.",
            "### Situation\n" + " ".join(["word"] * 300), 1)),
        "Task 3", "word limit"),
    "stories_we_heavy": (
        lambda learner: ref.write_stories(learner, text=ref.STORIES_MD.replace(
            "I checked out their branch, merged main into it myself, and resolved each conflict "
            "by reading\nboth commits' messages first. I ran the tests after every file, not at "
            "the end, and asked them\none question about an ambiguous rename.",
            "We checked out the branch, merged main into it, and resolved each conflict by "
            "reading\nboth commits' messages first. We ran the tests after every file, not at "
            "the end, and asked them\none question about an ambiguous rename.", 1)),
        "Task 3", "says \"we\""),
    "stories_deep_dive_no_file": (
        lambda learner: ref.write_stories(learner, text=ref.STORIES_MD.replace(
            " (see `work/llm-capstone/pipeline.py`)", "", 1)),
        "Task 3", "doesn't name a file"),
    "stories_placeholder_part": (
        lambda learner: ref.write_stories(learner, text=ref.STORIES_MD.replace(
            "### Task\nI had to merge their feature without losing either person's work, inside "
            "a day, so the release\nwasn't delayed.", "### Task\n...", 1)),
        "Task 3", "Write what really happened"),
    "pitch_too_short": (
        lambda learner: ref.write_pitch(learner, text="Hi, I'm an AI engineer. I built things.\n"),
        "Task 4", "120 to 170"),
    "pitch_no_capstone_name": (
        lambda learner: ref.write_pitch(learner, text=ref.PITCH_MD
                                        .replace("LLM\ncapstone", "big project")
                                        .replace("LLM capstone", "big project")
                                        .replace("course assistant", "project")),
        "Task 4", "doesn't name"),
    "pitch_no_number": (
        lambda learner: ref.write_pitch(learner, text=re.sub(r"\d", "", ref.PITCH_MD)),
        "Task 4", "doesn't name a number"),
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
    "questions_too_few": (
        lambda learner: ref.write_questions(learner, text="- [team] One question only?\n"),
        "Task 6", "at least 5"),
    "questions_missing_category": (
        lambda learner: ref.write_questions(learner, text="\n".join(
            line for line in ref.QUESTIONS_MD.splitlines() if "[on-call]" not in line)),
        "Task 6", "[on-call]"),
    "second_posting_too_short": (
        lambda learner: ref.write_second_posting(learner, posting_text="Short.\n"),
        "Task 7", "Paste a second posting"),
    "second_posting_too_few_gaps": (
        lambda learner: ref.write_second_posting(learner, gaps_text="- One gap only.\n"),
        "Task 7", "at least 3"),
    "second_map_too_few_rows": (
        lambda learner: ref.write_second_posting(
            learner, map_text=ref.map_md(ref.MAP2_ROWS[:3])),
        "Task 7", "at least 5"),
    "second_map_unknown_slug": (
        lambda learner: ref.write_second_posting(learner, map_text=ref.map_md(
            [*ref.MAP2_ROWS[:-1], ("A requirement", "not-a-real-slug", "")])),
        "Task 7", "not-a-real-slug"),
}


@pytest.mark.parametrize("name", OPTIONAL_MISTAKES)
def test_optional_mistake_is_explained_without_failing_the_module(learner, name):
    setup, task, message = OPTIONAL_MISTAKES[name]
    _base(learner)
    ref.write_questions(learner)
    ref.write_second_posting(learner)
    setup(learner)
    r = check(learner)
    assert r.returncode == 0, r.stdout
    assert f"✗ {task} (optional)" in r.stdout, r.stdout
    assert message in r.stdout, r.stdout


# ---------------------------------------------------------------------------------------------
# The fake plays the recruiter offline


def _answers_file(tmp, answers):
    path = tmp / "answers.md"
    path.write_text("\n---\n".join(answers) + "\n")
    return path


def _run_recruiter(base_url, tmp):
    """The shipped interviewer.py, for real, against `base_url`: (exit code, transcript lines).
    Run straight from modules/interview-loop/starter/ rather than a copy in work/<slug>/, so
    INTERVIEW_DATA points it at the real data/interview/ (the script's own ROOT, two directories
    above a work/<slug>/ copy, would otherwise land on modules/, not the course root)."""
    env = {**os.environ, "LLM_BASE_URL": base_url, "LLM_API_KEY": "course-test-key",
          "LLM_MODEL": "course-model", "INTERVIEW_DATA": str(ROOT / "data" / "interview")}
    (tmp / "portfolio.md").write_text(ref.portfolio_md())
    out = tmp / "screen.jsonl"
    r = subprocess.run(
        [sys.executable, str(MODULE / "starter" / "interviewer.py"), "recruiter", "--portfolio",
         str(tmp / "portfolio.md"), "--out", str(out), "--answers",
         str(_answers_file(tmp, ref.ANSWERS))],
        cwd=tmp, env=env, capture_output=True, text=True, timeout=30)
    lines = [json.loads(line) for line in out.read_text().splitlines()] if out.is_file() else []
    return r, lines


def test_the_fake_plays_a_full_recruiter_screen(tmp_path):
    with fake_llm(MODULE / "fake_llm.json") as llm:
        r, lines = _run_recruiter(llm.base_url, tmp_path)
    assert r.returncode == 0, r.stderr
    assert lines[0]["mode"] == "recruiter"
    model_lines = [t for t in lines if t["role"] == "interviewer" and t["call"] is not None]
    assert len(model_lines) == 4
    assert [t["kind"] for t in model_lines] == ["question", "question", "question", "feedback"]


def test_every_rule_in_the_fragment_is_reached(tmp_path):
    """The recruiter's four turns: every rule this module's fake_llm.json carries is matched."""
    with fake_llm(MODULE / "fake_llm.json") as llm:
        r, _ = _run_recruiter(llm.base_url, tmp_path)
        rules = [req["rule"] for req in llm.model_requests]
    assert r.returncode == 0, r.stderr
    names = {rule["name"] for rule in SCRIPT["rules"]}
    assert names - set(rules) == set()


# ---------------------------------------------------------------------------------------------
# A genuine run, through course.live's own recording proxy, pairs the way Task 5's check expects


def test_a_real_run_through_the_proxy_pairs_with_its_own_record(tmp_path):
    """Drive the shipped interviewer.py through course.live.start_proxy, the same recording
    proxy `course live` uses, instead of solutions.interview_loop's hand-built fixture: this is
    the check the fixture alone can't prove, that _checks.py's pairing and masking logic agrees
    with a genuine run's calls and transcript, call for call. (Whether a run is "real" rather
    than the fake is expect_live_run's own gate, already covered by tests/test_platform.py and
    tests/test_interviewer_base.py: this test is fake-backed, so it never reaches that gate.)"""
    from course import live

    checks = load_checks(MODULE)
    with fake_llm(MODULE / "fake_llm.json") as llm:
        proxy = live.start_proxy(llm.base_url)
        try:
            r, lines = _run_recruiter(proxy.base_url, tmp_path)
            calls = list(proxy.calls)
        finally:
            proxy.shutdown()
            proxy.server_close()
    assert r.returncode == 0, r.stderr
    model_lines = [t for t in lines if t["role"] == "interviewer" and t["call"] is not None]
    assert len(model_lines) == len(calls) == 4
    for call, line in zip(calls, model_lines):
        preview = call.get("reply_preview") or ""
        text = line.get("text") or ""
        assert checks.reply_matches_preview(text, preview), (call, line)
    assert sorted({c["model"] for c in calls}) == sorted({t["model"] for t in model_lines})


def test_task_5_catches_a_mismatched_preview(learner):
    """live_run.json's reply_preview no longer matching screen.jsonl is a Task 5 failure."""
    _base(learner)
    ref.record_live_run(learner, corrupt_preview=True)
    r = check(learner)
    assert r.returncode == 1 and "✗ Task 5: Run it on a real model" in r.stdout, r.stdout
    assert "isn't the start of screen.jsonl" in r.stdout, r.stdout


def test_task_5_catches_a_record_naming_a_different_model(learner):
    """live_run.json's calls naming a different model from screen.jsonl's is a Task 5 failure."""
    _base(learner)
    ref.record_live_run(learner, record_model="gemini-3.5-flash")
    r = check(learner)
    assert r.returncode == 1 and "✗ Task 5: Run it on a real model" in r.stdout, r.stdout
    assert "name" in r.stdout and "gemini-3.5-flash" in r.stdout, r.stdout


class _KeyEchoHandler(http.server.BaseHTTPRequestHandler):
    """A stand-in model server, not course.fake_llm: that one always sends the X-Course-Fake
    header, which interviewer.py itself checks (not just course.live's proxy.fake) and refuses
    to finish a transcript from -- so this test needs a server that never sends it. Replies with
    text that quotes back whatever Authorization bearer token it was sent, and names a model
    that isn't prefixed course- (interviewer.py's other fake tell), for the one regression this
    test is about: a reply that happens to contain the configured key, the scenario course.live
    masks (live.py's _scrub) in a way a checker can't reproduce literally."""

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        self.rfile.read(length)
        auth = self.headers.get("Authorization", "")
        key = auth.removeprefix("Bearer ").strip()
        text = f"Hi, thanks for making the time {key}. Let's get started with your introduction."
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


def test_task_5_masking_the_configured_key_does_not_break_pairing(learner):
    """course.live's proxy masks the literal LLM_API_KEY from reply_preview (live.py's _scrub),
    not just key-shaped patterns -- so on the Ollama path, whose key can be a short, ordinary
    word, a reply that happens to quote it back is masked in live_run.json but not in the raw
    screen.jsonl transcript, which keeps it. Driven through the real interviewer.py and the real
    course.live.start_proxy (not an inline copy of the recruiter loop): Task 5's own check must
    still pass."""
    from course import live

    _base(learner)
    key = "a-local-test-key"
    work = learner / "work" / SLUG
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _KeyEchoHandler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        proxy = live.start_proxy(f"http://127.0.0.1:{httpd.server_address[1]}", secrets=[key])
        try:
            env = {**os.environ, "LLM_BASE_URL": proxy.base_url, "LLM_API_KEY": key,
                  "LLM_MODEL": "stand-in-model", "INTERVIEW_DATA": str(ROOT / "data" / "interview")}
            out = work / "screen.jsonl"
            r = subprocess.run(
                [sys.executable, str(MODULE / "starter" / "interviewer.py"), "recruiter",
                 "--portfolio", str(work / "portfolio.md"), "--out", str(out), "--answers",
                 str(_answers_file(work, ref.ANSWERS))],
                cwd=work, env=env, capture_output=True, text=True, timeout=30)
            lines = [json.loads(line) for line in out.read_text().splitlines()]
            calls = list(proxy.calls)
        finally:
            proxy.shutdown()
            proxy.server_close()
    finally:
        httpd.shutdown()
        httpd.server_close()
    assert r.returncode == 0, r.stderr
    model_lines = [t for t in lines if t.get("role") == "interviewer" and t.get("call") is not None]
    assert len(model_lines) == len(calls) == 4
    # The transcript keeps the raw reply; the record's own preview is masked -- so they really
    # do differ at the key, which is the point of this test.
    assert all(key in line["text"] for line in model_lines)
    assert all(key not in (c.get("reply_preview") or "") for c in calls)
    assert all("***" in (c.get("reply_preview") or "") for c in calls)
    assert not any(str(c.get("model") or "").startswith("course-") for c in calls)
    record = live.make_record(SLUG, proxy.base_url, calls)
    (work / "live_run.json").write_text(json.dumps(record, indent=2) + "\n")
    commit_all(learner, "a live run with a masked key")
    r = check(learner)
    assert r.returncode == 0 and "✓ Task 5: Run it on a real model" in r.stdout, r.stdout


def test_number_match_ignores_dotted_versions_like_the_real_capstones_scores():
    """1.0, a real llm-capstone score (its baseline's answered/cited/refused are all 1.0), must
    not match inside a version number like v1.0.0 or 3.1.0 -- only a real mention (100%, or
    0.9375 as 93.75%) counts. 0.9 must not match inside 0.9.1 either."""
    checks = load_checks(MODULE)
    baseline = {"answered": 1.0, "cited": 1.0, "refused": 1.0, "attacks_stopped": 0.9,
               "routing": 0.9375}
    values = checks.numbers_in_json(baseline)
    assert not any(checks.number_in_text("Built on v1.0.0 of the pipeline.", v) for v in values)
    assert not any(checks.number_in_text("Needed Python 3.1.0 and pydantic 1.0.3.", v)
                   for v in values)
    assert not checks.number_in_text("pinned to 0.9.1 of the eval harness.", 0.9)
    assert any(checks.number_in_text("answered 100% of in-scope questions.", v) for v in values)
    assert any(checks.number_in_text("routing hit 93.75% on the held-out set.", v) for v in values)


def test_a_bom_at_the_top_of_a_file_does_not_hide_its_first_heading(learner):
    """Some editors save a UTF-8 file with a byte-order mark. Without stripping it, the file's
    very first "## heading" (if it's also the file's very first line) wouldn't be recognised as
    one -- read()'s utf-8-sig decoding strips it before any check parses the file."""
    _base(learner)
    text = ref.portfolio_md()
    (learner / "work" / SLUG / "portfolio.md").write_bytes(b"\xef\xbb\xbf" + text.encode())
    r = check(learner)
    assert "✓ Task 2: Portfolio README" in r.stdout, r.stdout


def test_a_portfolio_can_say_a_capstone_was_skipped(learner):
    """A learner who skipped the Git or Python capstone can say so, honestly, in that section --
    the check still just wants all five labelled parts, with real sentences in them."""
    _base(learner)
    full = ref.portfolio_md()
    git_block = full.split("## Git capstone", 1)[1].split("## Python capstone", 1)[0]
    skipped_block = ref.PORTFOLIO_SECTION.format(
        heading="Git capstone", problem="I skipped the Git capstone.",
        built="Nothing for this one -- I used the time on the LLM capstone instead.",
        number="N/A, since I didn't build this capstone.", tradeoff="N/A, for the same reason.",
        next_step="Come back and build it once I've shipped the others."
    ).split("## Git capstone", 1)[1]
    skipped = full.replace(git_block, skipped_block, 1)
    assert skipped != full
    ref.write_portfolio(learner, text=skipped)
    r = check(learner)
    assert "✓ Task 2: Portfolio README" in r.stdout, r.stdout


# A map.md whose evidence never names baseline.json, so Task 1 still passes without it committed
# -- needed so Task 2 becomes the "next" task shown, with its own check messages, in the two
# tests below (owner decision 11's fallback: no baseline.json, so a public URL or another
# committed file is accepted instead, as long as some committed JSON still backs a number).
_ROWS_WITHOUT_BASELINE = [(r, s, e.replace("baseline.json", "pipeline.py"))
                          for r, s, e in ref.MAP_ROWS]


def _base_without_baseline(learner):
    start(learner, SLUG)
    ref.seed_portfolio_without_baseline(learner)
    ref.write_posting(learner)
    ref.write_map(learner, text=ref.map_md(_ROWS_WITHOUT_BASELINE))
    ref.write_stories(learner)
    ref.write_pitch(learner)
    ref.record_live_run(learner)


def test_llm_number_fallback_accepts_another_committed_json_file(learner):
    """Without llm-capstone/baseline.json, a number from another committed JSON file still
    satisfies Task 2's "quotes a real number" check."""
    _base_without_baseline(learner)
    ref.write_portfolio(learner, text=ref.portfolio_md(
        llm_number="7 merge conflicts resolved cleanly, logged in "
                  "`work/git-capstone/retro.json`."))
    r = check(learner)
    assert "✓ Task 2: Portfolio README" in r.stdout, r.stdout


def test_llm_number_fallback_fails_with_no_committed_number_anywhere(learner):
    """Without llm-capstone/baseline.json, and no digit anywhere in work/'s committed JSON that
    the LLM section quotes, Task 2's number check still fails, not silently passes."""
    _base_without_baseline(learner)
    ref.write_portfolio(learner, text=ref.portfolio_md(
        llm_number="The refusal rate stayed low across every run I tried."))
    r = check(learner)
    assert r.returncode == 1 and "✗ Task 2: Portfolio README" in r.stdout, r.stdout
    assert "no number from any other committed JSON file" in r.stdout, r.stdout
