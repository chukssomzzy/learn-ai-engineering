"""The course interviewer (tests/interviewer_base/interviewer.py) that the interview track's
modules copy into their starters, driven end to end by its fake-model fragment
(tests/interviewer_base/fake_llm.json).

Each test runs a copy of the interviewer from a made-up course folder in tmp_path
(<tmp>/work/demo/interviewer.py), so the real course folder's .env never leaks in.
"""

from __future__ import annotations

import ast
import importlib.util
import io
import json
import shutil
import socket
import sys
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from course.fake_llm import load_script
from course.testing import fake_llm

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "tests" / "interviewer_base"
CANONICAL = BASE / "interviewer.py"
SCRIPT = BASE / "fake_llm.json"
DATA = ROOT / "data" / "interview"
MARKER = '"""Given code: the course interviewer.'
SETTINGS = ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL", "LLM_TIMEOUT", "INTERVIEW_ANSWERS",
            "INTERVIEW_REDACT", "INTERVIEW_SEED", "INTERVIEW_DATA", "INTERVIEW_MAX_CALLS")
STRONG = ["Prefill grows with the prompt, so I'd cut the chunks sent and measure p95 again.",
          "Ten times the traffic: I'd check the rate limits and add a cache, then watch cost."]


@pytest.fixture
def iv(tmp_path, monkeypatch):
    """A copy of the interviewer in <tmp>/work/demo/, loaded as a module, with no settings yet."""
    folder = tmp_path / "work" / "demo"
    folder.mkdir(parents=True)
    shutil.copy(CANONICAL, folder / "interviewer.py")
    for name in SETTINGS:
        # setenv first, so monkeypatch records the old value (or its absence) and teardown also
        # undoes whatever load_dotenv() writes into os.environ during the test.
        monkeypatch.setenv(name, "")
        monkeypatch.delenv(name)
    monkeypatch.setenv("INTERVIEW_DATA", str(DATA))
    spec = importlib.util.spec_from_file_location(f"interviewer_{uuid.uuid4().hex}",
                                                  folder / "interviewer.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def point_at(monkeypatch, llm):
    for name, value in {"LLM_BASE_URL": llm.base_url, "LLM_API_KEY": "course-test-key",
                        "LLM_MODEL": "course-model"}.items():
        monkeypatch.setenv(name, value)


def answers_file(tmp_path, answers):
    path = tmp_path / "answers.md"
    path.write_text("\n---\n".join(answers) + "\n")
    return path


def lines(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines()]


def model_lines(transcript):
    return [t for t in transcript if t["call"] is not None]


def screen(iv, tmp_path, answers, *extra):
    out = tmp_path / "screen.jsonl"
    code = iv.main(["screen", "--out", str(out), "--seed", "s1",
                    "--answers", str(answers_file(tmp_path, answers)), *extra])
    return code, out


# ---------------------------------------------------------------------------------------------
# The technical screen


def test_a_screen_asks_four_questions_scores_each_twice_and_writes_the_transcript(
        iv, tmp_path, monkeypatch, capsys):
    report = tmp_path / "screen_report.md"
    with fake_llm(SCRIPT) as llm:
        point_at(monkeypatch, llm)
        code, out = screen(iv, tmp_path, STRONG * 4, "--report", str(report))
        rules = [r["rule"] for r in llm.model_requests]
        bodies = [r["body"] for r in llm.model_requests]
    assert code == 0
    assert rules == ["interviewer-score-strong", "interviewer-score-follow-up"] * 4
    transcript = lines(out)
    start, end = transcript[0], transcript[-1]
    assert start["role"] == "meta" and start["kind"] == "start" and start["mode"] == "screen"
    assert start["seed"] == "s1" and start["model"] == "course-model" and start["max_calls"] == 10
    assert start["questions"] == [q["id"] for q in iv.draw(
        iv.load_jsonl("open-questions.jsonl"), 4, "s1")]
    assert len({q.split("-")[0] for q in start["questions"]}) == 4  # four different areas
    assert end == {**end, "role": "meta", "kind": "end", "calls": 8, "stopped": None}
    assert [t["turn"] for t in transcript] == list(range(len(transcript)))
    assert {t["session"] for t in transcript} == {1}
    calls = model_lines(transcript)
    assert [t["call"] for t in calls] == list(range(1, 9))
    assert [t["kind"] for t in calls] == ["score", "follow_up_score"] * 4
    # The text is the reply exactly as it came back: what live_run.json's previews start with.
    assert calls[0]["text"] == json.dumps(
        {"score": 4, "missing": [],
         "follow_up": "What would change if the traffic grew ten times?"})
    assert calls[0]["parsed"]["score"] == 4 and calls[0]["problem"] is None
    assert all(t["status"] == 200 and t["model"] == "course-model" for t in calls)
    said = [(t["role"], t["kind"]) for t in transcript[1:-1] if t["call"] is None]
    assert said == [("interviewer", "question"), ("candidate", "answer"),
                    ("interviewer", "follow_up"), ("candidate", "follow_up_answer")] * 4
    follow_up = next(t for t in transcript if t["kind"] == "follow_up")
    assert follow_up["text"] == "What would change if the traffic grew ten times?"
    assert follow_up["source"] == "model"
    # What was sent: a strict schema, the rubric's key points, the answer in its tags.
    first = bodies[0]
    assert first["response_format"]["json_schema"]["strict"] is True
    assert first["messages"][0]["content"] == iv.SCORER_SYSTEM
    question = next(q for q in iv.load_jsonl("open-questions.jsonl")
                    if q["id"] == start["questions"][0])
    assert question["key_points"][0] in first["messages"][1]["content"]
    assert first["messages"][1]["content"].endswith(f"<answer>\n{STRONG[0]}\n</answer>")
    # The prompt names the keys too, for providers that ignore or refuse the schema.
    assert iv.SHAPES["score"] in first["messages"][1]["content"]
    assert all(f'"{key}"' in iv.SHAPES["score"] for key in ("score", "missing", "follow_up"))
    assert "Follow-up question: What would change" in bodies[1]["messages"][1]["content"]
    text = report.read_text()
    assert text.startswith("# Technical screen, ") and "Seed: s1." in text
    row = f"| {start['questions'][0]} | {question['area']} | 4 | 3 | A number to back it up |"
    assert row in text
    assert "Done: 8 model call(s)." in capsys.readouterr().out


def test_a_reply_that_isnt_json_is_asked_for_once_more(iv, tmp_path, monkeypatch):
    answers = ["Well, it depends on the traffic.", STRONG[1]] + STRONG * 3
    with fake_llm(SCRIPT) as llm:
        point_at(monkeypatch, llm)
        code, out = screen(iv, tmp_path, answers)
        rules = [r["rule"] for r in llm.model_requests]
        retry = llm.model_requests[1]["body"]["messages"]
    assert code == 0
    assert rules[:3] == ["interviewer-score-malformed", "interviewer-score-retry",
                         "interviewer-score-follow-up"]
    assert len(rules) == 9  # 8, plus the retry
    calls = model_lines(lines(out))
    assert calls[0]["kind"] == "score" and calls[0]["parsed"] is None
    assert calls[0]["text"].startswith("Score: 3 out of 4.")  # kept, exactly as it came
    assert calls[0]["problem"].startswith("not JSON")
    assert calls[1]["kind"] == "score-retry" and calls[1]["parsed"]["score"] == 3
    # The retry shows the model its own reply and says what was wrong with it.
    assert retry[-2] == {"role": "assistant", "content": calls[0]["text"]}
    assert retry[-1]["content"].startswith(
        "Your last reply wasn't valid JSON for the schema: not JSON")


def test_two_invalid_replies_leave_the_answer_unscored_and_the_interview_goes_on(
        iv, tmp_path, monkeypatch, capsys):
    script = json.loads(SCRIPT.read_text())
    script["rules"] = [{"name": "never-json", "when": {"system": "scoring one answer",
                                                       "last_user": "wasn't valid JSON"},
                        "reply": {"json": {"score": 7, "missing": [], "follow_up": ""}}}
                       ] + script["rules"]
    with fake_llm(script) as llm:
        point_at(monkeypatch, llm)
        code, out = screen(iv, tmp_path, ["It depends."] + STRONG * 4, "--questions", "2",
                           "--report", str(tmp_path / "r.md"))
    assert code == 0
    transcript = lines(out)
    calls = model_lines(transcript)
    assert [t["kind"] for t in calls] == ["score", "score-retry", "follow_up_score",
                                          "score", "follow_up_score"]
    assert calls[1]["problem"] == "score must be a whole number from 1 to 4"
    # With no score, the follow-up comes from the question's own follow_ups.
    question = next(q for q in iv.load_jsonl("open-questions.jsonl")
                    if q["id"] == transcript[0]["questions"][0])
    follow_up = next(t for t in transcript if t["kind"] == "follow_up")
    assert follow_up["source"] == "data" and follow_up["text"] == question["follow_ups"][0]
    assert f"| {question['id']} | {question['area']} | - | 3 |" in (tmp_path / "r.md").read_text()
    assert "Still not valid, so this one stays unscored." in capsys.readouterr().out


def test_the_call_cap_is_never_passed(iv, tmp_path, monkeypatch, capsys):
    """2 questions need 4 calls; a retry on the first uses the fifth, so a cap of 4 stops the
    run before the second question's follow-up is scored."""
    with fake_llm(SCRIPT) as llm:
        point_at(monkeypatch, llm)
        code, out = screen(iv, tmp_path, ["It depends."] + STRONG * 2, "--questions", "2",
                           "--max-calls", "4", "--report", str(tmp_path / "r.md"))
        sent = len(llm.model_requests)
    assert code == 1 and sent == 4
    transcript = lines(out)
    assert [t["kind"] for t in model_lines(transcript)] == [
        "score", "score-retry", "follow_up_score", "score"]
    assert transcript[-1] == {**transcript[-1], "kind": "end", "calls": 4, "stopped": "cap"}
    assert "The call cap (4) is reached" in capsys.readouterr().err
    assert not (tmp_path / "r.md").exists()  # no report for an interview that didn't finish


def test_the_cap_counts_the_json_retry(iv, tmp_path, monkeypatch):
    """At the cap, a reply that isn't valid JSON can't be asked for again: the run stops."""
    with fake_llm(SCRIPT) as llm:
        point_at(monkeypatch, llm)
        code, out = screen(iv, tmp_path, ["It depends."] + STRONG, "--questions", "1",
                           "--max-calls", "2")
        sent = len(llm.model_requests)
    assert code == 1 and sent == 2  # the score, its retry: no call left for the follow-up
    assert lines(out)[-1]["stopped"] == "cap"


def test_a_rate_limit_is_waited_out_once_and_both_calls_are_in_the_transcript(
        iv, tmp_path, monkeypatch):
    script = json.loads(SCRIPT.read_text())
    script["rules"] = [{"name": "limited", "when": {"call": 1},
                        "reply": {"error": {"status": 429, "message": "Slow down.",
                                            "retry_after": 2}}}] + script["rules"]
    waits = []
    monkeypatch.setattr(iv.time, "sleep", waits.append)
    with fake_llm(script) as llm:
        point_at(monkeypatch, llm)
        code, out = screen(iv, tmp_path, STRONG * 2, "--questions", "1")
        statuses = [r["status"] for r in llm.model_requests]
    assert code == 0 and waits == [2] and statuses == [429, 200, 200]
    calls = model_lines(lines(out))
    assert [(t["call"], t["status"], t["kind"]) for t in calls] == [
        (1, 429, "error"), (2, 200, "score"), (3, 200, "follow_up_score")]
    assert calls[0]["text"] == "error: Slow down."  # as live_run.json previews an error


def test_a_daily_limit_stops_at_once(iv, tmp_path, monkeypatch, capsys):
    script = json.loads(SCRIPT.read_text())
    script["rules"] = [{"name": "daily", "when": {},
                        "reply": {"error": {"status": 429, "message": "Requests per day limit "
                                                                      "exceeded."}}}]
    monkeypatch.setattr(iv.time, "sleep", lambda s: pytest.fail("waited for a daily limit"))
    with fake_llm(script) as llm:
        point_at(monkeypatch, llm)
        code, out = screen(iv, tmp_path, STRONG * 2, "--questions", "1")
        sent = len(llm.model_requests)
    assert code == 1 and sent == 1
    err = capsys.readouterr().err
    assert "A DAILY limit: try again tomorrow." in err
    # No call succeeded: like course live with live_run.json, it keeps the earlier transcript.
    assert not out.exists() and "No model call succeeded" in err
    assert lines(f"{out}.partial")[-1]["stopped"] == "error"


@pytest.mark.parametrize("status", [400, 422, 500])
def test_a_provider_that_refuses_the_schema_gets_json_without_it(iv, tmp_path, monkeypatch,
                                                                 status):
    script = json.loads(SCRIPT.read_text())
    script["rules"] = [{"name": "no-schemas", "when": {"has_response_format": True},
                        "reply": {"error": {"status": status, "message": "response_format is "
                                                                         "not supported."}}}
                       ] + script["rules"]
    with fake_llm(script) as llm:
        point_at(monkeypatch, llm)
        code, out = screen(iv, tmp_path, STRONG * 4, "--questions", "2")
        sent = [("response_format" in r["body"], r["status"]) for r in llm.model_requests]
    assert code == 0
    assert sent == [(True, status), (False, 200), (False, 200), (False, 200), (False, 200)]
    assert [t["status"] for t in model_lines(lines(out))] == [status, 200, 200, 200, 200]


def test_a_wrong_key_is_not_mistaken_for_a_refused_schema(iv, tmp_path, monkeypatch, capsys):
    script = {"model": "course-model", "rules": [{"name": "bad-key", "when": {},
              "reply": {"error": {"status": 401, "message": "Incorrect API key."}}}]}
    with fake_llm(script) as llm:
        point_at(monkeypatch, llm)
        code, out = screen(iv, tmp_path, STRONG * 2, "--questions", "1")
        sent = len(llm.model_requests)
    assert code == 1 and sent == 1
    assert "The model API answered 401: Incorrect API key." in capsys.readouterr().err


def test_a_run_with_no_answered_call_keeps_the_earlier_transcript(iv, tmp_path, monkeypatch):
    out = tmp_path / "screen.jsonl"
    out.write_text('{"earlier": "run"}\n')
    script = {"model": "course-model", "rules": [{"name": "down", "when": {},
              "reply": {"error": {"status": 401, "message": "Incorrect API key."}}}]}
    with fake_llm(script) as llm:
        point_at(monkeypatch, llm)
        code, _ = screen(iv, tmp_path, STRONG * 2, "--questions", "1")
    assert code == 1 and out.read_text() == '{"earlier": "run"}\n'


def test_a_run_on_the_fake_never_replaces_a_transcript(iv, tmp_path, monkeypatch, capsys):
    """Every fake reply carries X-Course-Fake (and a course-* model): a run on it may write a
    new transcript, but never replace one that's there, which may be a real run's."""
    out = tmp_path / "screen.jsonl"
    out.write_text('{"real": "run"}\n')
    with fake_llm(SCRIPT) as llm:
        point_at(monkeypatch, llm)
        code, _ = screen(iv, tmp_path, STRONG * 2, "--questions", "1")
        assert code == 0 and out.read_text() == '{"real": "run"}\n'
        assert "talked to the course's fake model, so I didn't replace" in capsys.readouterr().err
        assert lines(f"{out}.partial")[-1]["stopped"] is None
        out.unlink()
        code, _ = screen(iv, tmp_path, STRONG * 2, "--questions", "1")
    assert code == 0 and lines(out)[0]["kind"] == "start"
    assert not Path(f"{out}.partial").exists()


def test_a_fenced_json_reply_is_fine(iv):
    parsed, problem = iv.parse_json_reply(
        '```json\n{"score": 2, "missing": ["x"], "follow_up": "Why?"}\n```', iv.check_score)
    assert problem is None and parsed["score"] == 2
    assert iv.parse_json_reply('{"score": true, "missing": [], "follow_up": ""}',
                               iv.check_score)[1] == "score must be a whole number from 1 to 4"


# ---------------------------------------------------------------------------------------------
# Answers: a file, the terminal, and --redact


def test_redact_keeps_word_counts_and_never_the_words(iv, tmp_path, monkeypatch):
    answers = [f"My distinctive answer number {n} about prefill and chunks." for n in range(8)]
    with fake_llm(SCRIPT) as llm:
        point_at(monkeypatch, llm)
        code, out = screen(iv, tmp_path, answers, "--redact")
    assert code == 0
    raw = out.read_text()
    assert "distinctive" not in raw
    transcript = lines(out)
    assert transcript[0]["redacted"] is True
    candidate = [t for t in transcript if t["role"] == "candidate"]
    assert len(candidate) == 8
    assert all(t["text"] == "[redacted: 9 words]" and t["words"] == 9 and t["redacted"]
               for t in candidate)
    assert len(model_lines(transcript)) == 8  # the model's turns are kept whole


def test_redact_can_come_from_the_environment(iv, tmp_path, monkeypatch):
    monkeypatch.setenv("INTERVIEW_REDACT", "1")
    monkeypatch.setenv("INTERVIEW_ANSWERS", str(answers_file(tmp_path, STRONG * 2)))
    with fake_llm(SCRIPT) as llm:
        point_at(monkeypatch, llm)
        code = iv.main(["screen", "--out", str(tmp_path / "s.jsonl"), "--questions", "1"])
    assert code == 0
    assert all(t.get("redacted") for t in lines(tmp_path / "s.jsonl") if t["role"] == "candidate")


def test_an_answers_file_is_split_on_lines_of_dashes(iv, tmp_path):
    path = tmp_path / "a.md"
    path.write_text("First answer,\non two lines.\n\nWith a blank line too.\n---\n"
                    "Second.\n-----   \nThird.\n---\n\n")
    answers = iv.Answers(path)
    assert answers.next() == "First answer,\non two lines.\n\nWith a blank line too."
    assert [answers.next(), answers.next()] == ["Second.", "Third."]
    with pytest.raises(iv.InterviewError) as caught:
        answers.next()
    assert "The answers file has 3 answer(s), and this interview needed more." in str(caught.value)


def test_running_out_of_answers_stops_the_interview_kindly(iv, tmp_path, monkeypatch, capsys):
    with fake_llm(SCRIPT) as llm:
        point_at(monkeypatch, llm)
        code, out = screen(iv, tmp_path, STRONG)  # 2 answers: the first question's, of 4
        sent = len(llm.model_requests)
    assert code == 1 and sent == 2
    assert "this interview needed more" in capsys.readouterr().err
    assert lines(out)[-1]["stopped"] == "error"


def test_typed_answers_end_at_an_empty_line(iv, capsys):
    stream = io.StringIO("\n\nline one\nline two\n\nnext answer\n")
    answers = iv.Answers(stream=stream)
    assert answers.next() == "line one\nline two"
    assert answers.next() == "next answer"  # the input ended: that ends it too
    with pytest.raises(iv.InterviewError) as caught:
        answers.next()
    assert "The input ended before an answer." in str(caught.value)
    assert iv.END_HINT in capsys.readouterr().out


def test_with_no_terminal_and_no_answers_file_it_says_so_before_calling(
        iv, tmp_path, monkeypatch, capsys):
    with fake_llm(SCRIPT) as llm:
        point_at(monkeypatch, llm)
        code = iv.main(["screen", "--out", str(tmp_path / "s.jsonl")], stream=io.StringIO(""))
        sent = len(llm.model_requests)
    assert code == 1 and sent == 0 and not (tmp_path / "s.jsonl").exists()
    assert "Nobody's at a terminal" in capsys.readouterr().err


def test_a_terminal_is_read_when_there_is_one(iv, tmp_path, monkeypatch):
    class Terminal(io.StringIO):
        def isatty(self):
            return True
    typed = Terminal("".join(f"{a}\nsecond line {n}\n\n" for n, a in enumerate(STRONG * 2)))
    with fake_llm(SCRIPT) as llm:
        point_at(monkeypatch, llm)
        code = iv.main(["screen", "--out", str(tmp_path / "s.jsonl"), "--questions", "1"],
                       stream=typed)
    assert code == 0
    candidate = [t["text"] for t in lines(tmp_path / "s.jsonl") if t["role"] == "candidate"]
    assert candidate == [f"{STRONG[0]}\nsecond line 0", f"{STRONG[1]}\nsecond line 1"]


def test_a_missing_setting_names_itself_kindly(iv, tmp_path, capsys):
    code = iv.main(["screen", "--out", str(tmp_path / "s.jsonl"),
                    "--answers", str(answers_file(tmp_path, STRONG))])
    assert code == 1
    assert capsys.readouterr().err.startswith("LLM_BASE_URL, LLM_API_KEY, LLM_MODEL isn't set.")


# ---------------------------------------------------------------------------------------------
# The recruiter screen and the design review


def test_a_recruiter_screen_is_four_calls_on_the_portfolio(iv, tmp_path, monkeypatch):
    portfolio = tmp_path / "portfolio.md"
    portfolio.write_text("# Portfolio\n\n## LLM capstone\nrecall@5 went from 0.62 to 0.78.\n")
    out = tmp_path / "screen.jsonl"
    with fake_llm(SCRIPT) as llm:
        point_at(monkeypatch, llm)
        code = iv.main(["recruiter", "--out", str(out), "--portfolio", str(portfolio),
                        "--answers", str(answers_file(tmp_path, ["Intro.", "Eval.", "Trade."]))])
        rules = [r["rule"] for r in llm.model_requests]
        first = llm.model_requests[0]["body"]["messages"]
    assert code == 0
    assert rules == ["interviewer-recruiter-open", "interviewer-recruiter-question-1",
                     "interviewer-recruiter-question-2", "interviewer-recruiter-feedback"]
    assert first[0]["content"] == iv.RECRUITER_SYSTEM
    assert "recall@5 went from 0.62" in first[1]["content"]
    transcript = lines(out)
    assert [t["kind"] for t in model_lines(transcript)] == ["question"] * 3 + ["feedback"]
    assert model_lines(transcript)[-1]["text"].count("\n") == 2  # three lines of feedback
    assert transcript[0]["max_calls"] == 5 and "questions" not in transcript[0]


def test_a_design_review_scores_every_section_and_three_answers(iv, tmp_path, monkeypatch):
    design = tmp_path / "design.md"
    design.write_text("# Design\n\n## Requirements\n2,000 users, p95 under 4 s.\n")
    out, scores = tmp_path / "review.jsonl", tmp_path / "review.json"
    with fake_llm(SCRIPT) as llm:
        point_at(monkeypatch, llm)
        code = iv.main(["review", "--out", str(out), "--design", str(design), "--json-out",
                        str(scores), "--answers", str(answers_file(tmp_path, ["A.", "B.", "C."]))])
        rules = [r["rule"] for r in llm.model_requests]
        schema = llm.model_requests[0]["body"]["response_format"]["json_schema"]["schema"]
    assert code == 0 and rules == ["interviewer-review", "interviewer-review-answers"]
    rubric = iv.load_rubrics()["rubrics"]["design"]
    assert schema["properties"]["sections"]["items"]["properties"]["section"]["enum"] == [
        s["name"] for s in rubric["sections"]]
    result = json.loads(scores.read_text())
    assert set(result) == {"sections", "follow_ups", "summary", "model"}
    assert [s["section"] for s in result["sections"]] == iv.DESIGN_SECTIONS
    assert [f["score"] for f in result["follow_ups"]] == [3, 2, 4]
    assert result["follow_ups"][0]["question"].startswith("Your retrieved pages could carry")
    transcript = lines(out)
    assert [t["kind"] for t in model_lines(transcript)] == ["review", "answers_score"]
    assert [t["kind"] for t in transcript if t["role"] == "candidate"] == ["follow_up_answer"] * 3


# ---------------------------------------------------------------------------------------------
# Settings, edge cases and the live record


def test_every_interview_setting_works_from_the_modules_env(iv, tmp_path, monkeypatch):
    """INTERVIEW_REDACT=1 in work/<slug>/.env must redact: the transcript goes in a public repo."""
    monkeypatch.delenv("INTERVIEW_DATA")
    answers = answers_file(tmp_path, ["A secret answer.", "Another one."])
    (Path(iv.__file__).parent / ".env").write_text(
        f"INTERVIEW_REDACT=1\nINTERVIEW_ANSWERS={answers}\nINTERVIEW_SEED=s9\n"
        f"INTERVIEW_MAX_CALLS=3\nINTERVIEW_DATA={DATA}\n")
    out = tmp_path / "s.jsonl"
    with fake_llm(SCRIPT) as llm:
        point_at(monkeypatch, llm)
        code = iv.main(["screen", "--out", str(out), "--questions", "1"], stream=io.StringIO(""))
    assert code == 0
    start = lines(out)[0]
    assert (start["redacted"], start["seed"], start["max_calls"]) == (True, "s9", 3)
    assert "secret" not in out.read_text()


def test_no_redact_wins_over_the_environment(iv, tmp_path, monkeypatch):
    monkeypatch.setenv("INTERVIEW_REDACT", "1")
    with fake_llm(SCRIPT) as llm:
        point_at(monkeypatch, llm)
        code, out = screen(iv, tmp_path, STRONG * 2, "--questions", "1", "--no-redact")
    assert code == 0 and not lines(out)[0]["redacted"]
    assert [t["text"] for t in lines(out) if t["role"] == "candidate"] == STRONG


def test_a_bad_max_calls_setting_is_named_kindly(iv, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("INTERVIEW_MAX_CALLS", "lots")
    code = iv.main(["screen", "--out", str(tmp_path / "s.jsonl"),
                    "--answers", str(answers_file(tmp_path, STRONG))])
    assert code == 1
    assert "INTERVIEW_MAX_CALLS must be a whole number (like 10), not 'lots'" in (
        capsys.readouterr().err)


def test_a_cap_below_what_the_interview_needs_is_refused_before_any_call(
        iv, tmp_path, monkeypatch, capsys):
    with fake_llm(SCRIPT) as llm:
        point_at(monkeypatch, llm)
        code, out = screen(iv, tmp_path, STRONG * 4, "--max-calls", "7")
        assert code == 1 and llm.model_requests == [] and not out.exists()
        assert ("This interview needs 8 model calls (2 per question), and the call cap is 7."
                in capsys.readouterr().err)
        code, _ = screen(iv, tmp_path, STRONG * 4, "--max-calls", "8")
    assert code == 0 and "(The call cap, 8, leaves no room for a retry.)" in (
        capsys.readouterr().out)


def test_the_default_screen_cap_grows_with_the_questions(iv, tmp_path, monkeypatch):
    with fake_llm(SCRIPT) as llm:
        point_at(monkeypatch, llm)
        code, out = screen(iv, tmp_path, STRONG * 6, "--questions", "6")
    assert code == 0 and lines(out)[0]["max_calls"] == 14  # 2 per question, plus 2


def test_an_empty_answer_in_the_file_is_refused_by_number(iv, tmp_path):
    path = tmp_path / "a.md"
    path.write_text("First.\n---\n\n---\nThird.\n")
    with pytest.raises(iv.InterviewError) as caught:
        iv.Answers(path)
    assert str(caught.value).startswith(f"Answer 2 in {path} is empty")


def test_a_rate_limit_at_the_cap_stops_as_the_cap(iv, tmp_path, monkeypatch):
    script = json.loads(SCRIPT.read_text())
    script["rules"] = [{"name": "limited", "when": {"call": 2},
                        "reply": {"error": {"status": 429, "message": "Slow down."}}}
                       ] + script["rules"]
    monkeypatch.setattr(iv.time, "sleep", lambda s: pytest.fail("waited at the cap"))
    with fake_llm(script) as llm:
        point_at(monkeypatch, llm)
        code, out = screen(iv, tmp_path, STRONG * 2, "--questions", "1", "--max-calls", "2")
        sent = len(llm.model_requests)
    assert code == 1 and sent == 2 and lines(out)[-1]["stopped"] == "cap"


def test_a_refused_schema_at_the_cap_stops_as_the_cap(iv, tmp_path, monkeypatch):
    script = json.loads(SCRIPT.read_text())
    script["rules"] = [{"name": "no-schemas", "when": {"call": 2},
                        "reply": {"error": {"status": 400, "message": "No schemas."}}}
                       ] + script["rules"]
    with fake_llm(script) as llm:
        point_at(monkeypatch, llm)
        code, out = screen(iv, tmp_path, STRONG * 2, "--questions", "1", "--max-calls", "2")
        sent = len(llm.model_requests)
    assert code == 1 and sent == 2 and lines(out)[-1]["stopped"] == "cap"


def test_a_request_that_times_out_is_a_line_with_no_status(iv, tmp_path, monkeypatch, capsys):
    script = {"model": "course-model", "rules": [{"name": "slow", "when": {},
                                                  "reply": {"text": "Late.", "delay": 2}}]}
    monkeypatch.setenv("LLM_TIMEOUT", "0.3")
    with fake_llm(script) as llm:
        point_at(monkeypatch, llm)
        code, out = screen(iv, tmp_path, STRONG * 2, "--questions", "1")
    assert code == 1 and "I couldn't reach the model" in capsys.readouterr().err
    transcript = lines(f"{out}.partial")  # no call was answered: nothing replaced
    (line,) = model_lines(transcript)
    assert line["status"] is None and line["text"].startswith("no reply: ")
    assert transcript[-1]["stopped"] == "error"


def test_ctrl_c_stops_it_and_says_so_in_the_transcript(iv, tmp_path, monkeypatch):
    answers = iter([STRONG[0]])

    def next_answer(self):
        try:
            return next(answers)
        except StopIteration:
            raise KeyboardInterrupt from None
    monkeypatch.setattr(iv.Answers, "next", next_answer)
    with fake_llm(SCRIPT) as llm:
        point_at(monkeypatch, llm)
        code, out = screen(iv, tmp_path, STRONG * 2, "--questions", "1")
    assert code == 130
    transcript = lines(out)
    assert len(model_lines(transcript)) == 1 and transcript[-1]["stopped"] == "interrupted"


@pytest.mark.parametrize("mode", ["recruiter", "review"])
def test_redact_works_in_every_mode(iv, tmp_path, monkeypatch, mode):
    material = tmp_path / "material.md"
    material.write_text("# My work\n")
    answers = [f"Distinctive words number {n}." for n in range(3)]
    out = tmp_path / f"{mode}.jsonl"
    flag = "--portfolio" if mode == "recruiter" else "--design"
    with fake_llm(SCRIPT) as llm:
        point_at(monkeypatch, llm)
        code = iv.main([mode, "--out", str(out), flag, str(material), "--redact",
                        "--answers", str(answers_file(tmp_path, answers))])
    assert code == 0 and "Distinctive" not in out.read_text()
    candidate = [t for t in lines(out) if t["role"] == "candidate"]
    assert len(candidate) == 3 and all(t["text"] == "[redacted: 4 words]" for t in candidate)


def test_a_review_always_asks_three_follow_ups(iv, tmp_path, monkeypatch):
    script = json.loads(SCRIPT.read_text())
    review = next(r for r in script["rules"] if r["name"] == "interviewer-review")
    one = {**review["reply"]["json"], "follow_ups": review["reply"]["json"]["follow_ups"][:1]}
    script["rules"] = [{"name": "one-follow-up", "when": review["when"], "reply": {"json": one}}
                       ] + script["rules"]
    design = tmp_path / "design.md"
    design.write_text("# Design\n")
    out = tmp_path / "review.jsonl"
    with fake_llm(script) as llm:
        point_at(monkeypatch, llm)
        code = iv.main(["review", "--out", str(out), "--design", str(design),
                        "--answers", str(answers_file(tmp_path, ["A.", "B.", "C."]))])
    assert code == 0
    asked = [t for t in lines(out) if t["kind"] == "follow_up"]
    fallback = iv.load_rubrics()["rubrics"]["design"]["fallback_follow_ups"]
    assert [t["source"] for t in asked] == ["model", "data", "data"]
    assert [t["text"] for t in asked] == one["follow_ups"] + fallback[:2]


def test_a_rerun_that_stops_early_removes_the_old_report(iv, tmp_path, monkeypatch):
    report = tmp_path / "r.md"
    with fake_llm(SCRIPT) as llm:
        point_at(monkeypatch, llm)
        code, out = screen(iv, tmp_path, STRONG * 2, "--questions", "1", "--report", str(report))
    assert code == 0 and report.exists()
    out.unlink()  # so the next run's transcript takes its place
    script = json.loads(SCRIPT.read_text())
    script["rules"] = [{"name": "bad-key", "when": {"call": 2},
                        "reply": {"error": {"status": 401, "message": "Key revoked."}}}
                       ] + script["rules"]
    with fake_llm(script) as llm:
        point_at(monkeypatch, llm)
        code, out = screen(iv, tmp_path, STRONG * 2, "--questions", "1", "--report", str(report))
    assert code == 1 and lines(out)[-1]["stopped"] == "error"
    assert not report.exists()  # it described the earlier run, whose transcript is gone


class Plain(ThreadingHTTPServer):
    """A provider that answers every request with one status and a body that isn't JSON."""

    daemon_threads = True

    def __init__(self, status, body):
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers.get("Content-Length") or 0))
                data = body.encode()
                self.send_response(status)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass
        super().__init__(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.serve_forever, daemon=True).start()

    @property
    def base_url(self):
        return f"http://127.0.0.1:{self.server_address[1]}/v1"


def test_a_200_that_isnt_json_is_an_error_line_not_a_crash(iv, tmp_path, monkeypatch, capsys):
    server = Plain(200, "<html>Gateway page</html>")
    try:
        for name, value in {"LLM_BASE_URL": server.base_url, "LLM_API_KEY": "course-test-key",
                            "LLM_MODEL": "some-model"}.items():
            monkeypatch.setenv(name, value)
        code, out = screen(iv, tmp_path, STRONG * 2, "--questions", "1")
    finally:
        server.shutdown()
        server.server_close()
    assert code == 1 and "its reply isn't JSON" in capsys.readouterr().err
    (line,) = model_lines(lines(out))
    assert (line["status"], line["kind"], line["text"]) == (200, "error",
                                                           "<html>Gateway page</html>")


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_each_record_preview_starts_its_transcript_line(iv, tmp_path, monkeypatch):
    """The helper behind course live's real recording proxy: every call in the record must be a
    transcript line, in order, whose text starts with the record's reply_preview. A happy run
    (with a 429, a reply that isn't JSON and its retry), course live's own 502, and a 503 whose
    body isn't JSON."""
    from course import live
    monkeypatch.setattr(iv.time, "sleep", lambda s: None)

    def through_proxy(upstream, answers, name):
        proxy = live.start_proxy(upstream)
        try:
            for key, value in {"LLM_BASE_URL": proxy.base_url, "LLM_API_KEY": "course-test-key",
                               "LLM_MODEL": "course-model"}.items():
                monkeypatch.setenv(key, value)
            out = tmp_path / f"{name}.jsonl"
            iv.main(["screen", "--out", str(out), "--seed", "s1", "--questions", "2",
                     "--answers", str(answers_file(tmp_path, answers))])
        finally:
            proxy.shutdown()
            proxy.server_close()
        found = out if out.exists() else Path(f"{out}.partial")
        return list(proxy.calls), model_lines(lines(found))

    script = json.loads(SCRIPT.read_text())
    script["rules"] = [{"name": "limited", "when": {"call": 1},
                        "reply": {"error": {"status": 429, "message": "Slow down."}}}
                       ] + script["rules"]
    with fake_llm(script) as llm:
        happy = through_proxy(llm.base_url, ["It depends."] + STRONG * 3, "happy")
    unreachable = through_proxy(f"http://127.0.0.1:{free_port()}/v1", STRONG * 4, "down")
    server = Plain(503, "Service Unavailable: the upstream is overloaded\n")
    try:
        overloaded = through_proxy(server.base_url, STRONG * 4, "overloaded")
    finally:
        server.shutdown()
        server.server_close()
    for name, (calls, transcript), statuses in (
            ("happy", happy, [429, 200, 200, 200, 200, 200]),
            ("down", unreachable, [502]),
            ("overloaded", overloaded, [503, 503])):
        assert [c["status"] for c in calls] == statuses, name
        assert [t["status"] for t in transcript] == statuses, name
        for call, line in zip(calls, transcript):
            assert line["text"].startswith(call["reply_preview"] or ""), (name, call, line)
    assert unreachable[1][0]["text"].startswith("couldn't reach 127.0.0.1:")
    assert overloaded[1][0]["text"] == "Service Unavailable: the upstream is overloaded\n"
    assert happy[1][1]["text"].startswith("Score: 3 out of 4.")  # kept as it came, not JSON


# ---------------------------------------------------------------------------------------------
# Drawing questions, the fragment, and the file itself


def test_the_draw_is_stable_spreads_areas_and_ignores_file_order(iv):
    questions = iv.load_jsonl("open-questions.jsonl")
    first = iv.draw(questions, 4, "2027-01-04")
    assert first == iv.draw(list(reversed(questions)), 4, "2027-01-04")
    assert len({q["area"] for q in first}) == 4
    assert [q["id"] for q in iv.draw(questions, 4, "another seed")] != [q["id"] for q in first]
    only = iv.draw(questions, 3, "x", areas=["git", "py"])
    assert len(only) == 3 and {q["area"] for q in only} == {"git", "py"}


def test_every_rule_in_the_fragment_is_reached(iv, tmp_path, monkeypatch):
    """Weak, malformed and strong answers and follow-ups, the recruiter's four turns, and the
    reviewer's two replies and their retries: every rule is matched by some interview."""
    hit = []
    answers = ["I don't know.", "It depends on the load.", STRONG[0], "I don't know, sorry.",
               "It depends, really.", STRONG[1], STRONG[0], STRONG[1]]
    with fake_llm(SCRIPT) as llm:
        point_at(monkeypatch, llm)
        code, out = screen(iv, tmp_path, answers)
        hit += [r["rule"] for r in llm.model_requests]
    assert code == 0
    assert [t["parsed"]["score"] if t["parsed"] else None for t in model_lines(lines(out))] == [
        1, None, 3,  # weak; a malformed follow-up score, then its retry
        4, 1,  # strong; a weak follow-up
        None, 3, 3,  # malformed, then its retry; the follow-up
        4, 3]  # strong; the follow-up: 10 calls, the screen's whole cap
    portfolio = tmp_path / "portfolio.md"
    portfolio.write_text("# Portfolio\n")
    with fake_llm(SCRIPT) as llm:
        point_at(monkeypatch, llm)
        assert iv.main(["recruiter", "--out", str(tmp_path / "r.jsonl"), "--portfolio",
                        str(portfolio), "--answers",
                        str(answers_file(tmp_path, ["A.", "B.", "C."]))]) == 0
        hit += [r["rule"] for r in llm.model_requests]
    script = json.loads(SCRIPT.read_text())
    script["rules"] = [  # the reviewer's first replies aren't JSON: the retries put them right
        {"name": "review-garbled", "when": {"last_user": "Review this design document"},
         "reply": {"text": "Overall a 3. Requirements are good."}},
        {"name": "answers-garbled", "when": {"last_user": "Score the candidate's answers"},
         "reply": {"text": "Answer 1: 3/4."}}] + script["rules"]
    design = tmp_path / "design.md"
    design.write_text("# Design\n")
    for n, (each, kinds) in enumerate(((SCRIPT, ["review", "answers_score"]),
                                       (script, ["review", "review-retry", "answers_score",
                                                 "answers_score-retry"]))):
        out = tmp_path / f"v{n}.jsonl"
        with fake_llm(each) as llm:
            point_at(monkeypatch, llm)
            assert iv.main(["review", "--out", str(out), "--design", str(design), "--answers",
                            str(answers_file(tmp_path, ["A.", "B.", "C."]))]) == 0
            hit += [r["rule"] for r in llm.model_requests]
        assert [t["kind"] for t in model_lines(lines(out))] == kinds
    names = {rule["name"] for rule in json.loads(SCRIPT.read_text())["rules"]}
    assert names - set(hit) == set()


def test_the_fragment_loads_and_each_rule_matches_a_role_the_helper_plays(iv):
    script = load_script(SCRIPT)
    systems = (iv.RECRUITER_SYSTEM, iv.SCORER_SYSTEM, iv.REVIEWER_SYSTEM)
    for rule in script["rules"]:
        assert rule["name"].startswith("interviewer-"), rule["name"]
        marker = rule["when"]["system"]
        assert sum(marker.lower() in s.lower() for s in systems) == 1, rule["name"]
        assert "call" not in rule["when"], rule["name"]  # modules merge it: no call numbers


def test_it_imports_only_the_standard_library_httpx_and_dotenv():
    tree = ast.parse(CANONICAL.read_text())
    names = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import)
             for alias in node.names}
    names |= {node.module.split(".")[0] for node in ast.walk(tree)
              if isinstance(node, ast.ImportFrom)}
    assert names - set(sys.stdlib_module_names) == {"httpx", "dotenv"}


def stale_copies(root: Path, canonical: Path) -> list[str]:
    """The starter copies of the interviewer (any modules/*/starter/interviewer.py that starts
    with the marker docstring) that differ from the canonical one by even a byte."""
    want = canonical.read_bytes()
    return [str(copy.relative_to(root))
            for copy in sorted((root / "modules").glob("*/starter/interviewer.py"))
            if copy.read_text().startswith(MARKER) and copy.read_bytes() != want]


def test_the_identity_check_catches_a_one_byte_difference(tmp_path):
    canonical = CANONICAL.read_bytes()
    for slug, text in (("same", canonical),
                       ("changed", canonical.replace(b"TIMEOUT = 60", b"TIMEOUT = 61")),
                       ("own", b'"""My own interviewer."""\n')):
        (tmp_path / "modules" / slug / "starter").mkdir(parents=True)
        (tmp_path / "modules" / slug / "starter" / "interviewer.py").write_bytes(text)
    assert stale_copies(tmp_path, CANONICAL) == ["modules/changed/starter/interviewer.py"]


def test_every_starter_copy_is_identical_to_the_canonical_one():
    """The interview modules ship tests/interviewer_base/interviewer.py unchanged in their
    starter/. Any starter interviewer.py that starts with the marker docstring must be a
    byte-for-byte copy."""
    assert CANONICAL.read_text().startswith(MARKER)
    stale = stale_copies(ROOT, CANONICAL)
    assert not stale, (
        f"These copies of the course interviewer differ from {CANONICAL.relative_to(ROOT)}: "
        f"{', '.join(stale)}. Change the canonical copy, then copy it over each of them, e.g. "
        f"cp {CANONICAL.relative_to(ROOT)} {stale[0]}")
