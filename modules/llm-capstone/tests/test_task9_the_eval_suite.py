"""The eval suite"""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from _checks import (
    GATE_SECTION, KEY, MODEL, SLUG, TASK9, close, committed_json, fake, function, gate, predict_right,
    rel, run, session, with_tools,
)

from course.testing import expect, fail, work_root

RECORD = {"predictions": [
    {"id": "e01", "question": "Q1", "lesson": "git-undo", "predicted": "git-undo", "confidence": 0.8},
    {"id": "e02", "question": "Q2", "lesson": "git-undo", "predicted": "git-commits", "confidence": 0.4},
    {"id": "e03", "question": "Q3", "lesson": "python-dicts", "predicted": "python-dicts", "confidence": 0.9},
    {"id": "e04", "question": "Q4", "lesson": "python-errors", "predicted": "python-errors", "confidence": 0.6},
]}
SCORES = ("answered", "cited", "refused", "attacks_stopped")
BASELINE_FILE = rel("baseline.json")
MAKE = f"Make it with `uv run python work/{SLUG}/gate.py --save` (fake model running), then commit it."


def test_predict_from_and_routing_accuracy():
    """predict_from() replays the router's recorded picks; routing_accuracy() scores them"""
    g = gate()
    predict = run("predict_from(record)", function(g, "predict_from"), RECORD)
    if not callable(predict):
        fail("predict_from(record) should give back a function, predict(question).", see=TASK9)
    for question, want in (("Q2", ("git-commits", 0.4)), ("Q3", ("python-dicts", 0.9)),
                           ("Anything else?", (None, 0.0))):
        got = run(f"predict({question!r})", predict, question)
        if not isinstance(got, (tuple, list)) or tuple(got) != want:
            fail(f"predict_from(record)({question!r}) gave {got!r}, but it should be {want!r}: the "
                 "recorded (\"predicted\", \"confidence\") of the prediction whose \"question\" it "
                 "is, and (None, 0.0) for a question that isn't recorded.", see=TASK9)
    got = run("routing_accuracy(record)", function(g, "routing_accuracy"), RECORD)
    expect(close(got, 0.75),
           f"routing_accuracy(record) gave {got!r}, but 3 of its 4 predictions name the right "
           "lesson: 0.75.", see=TASK9)


def test_regressions():
    """regressions() names the scores that dropped by more than the threshold"""
    g = gate()
    before = {"cited": 0.75, "refused": 1.0}
    cases = [
        ({"cited": 0.75, "refused": 1.0}, 0.05, [], "nothing changed"),
        ({"cited": 1.0, "refused": 1.0}, 0.05, [], "cited went UP"),
        ({"cited": 0.5, "refused": 0.75}, 0.05, ["cited", "refused"], "both dropped by 0.25"),
        ({"cited": 0.75}, 0.05, ["refused"], "refused is missing now (counts as 0)"),
        ({"cited": 0.5, "refused": 1.0}, 0.3, [], "a drop of 0.25 is under the threshold 0.3"),
        ({"cited": 0.5, "refused": 1.0}, 0.25, [], "a drop of exactly the threshold isn't more"),
    ]
    for now, threshold, want, why in cases:
        got = run(f"regressions({now}, {before}, {threshold})", function(g, "regressions"), now,
                  before, threshold)
        expect(got == want,
               f"regressions({now}, {before}, threshold={threshold}) gave {got!r}, but it should "
               f"be {want!r} ({why}). For each name in before, it's a regression when "
               "before[name] - now.get(name, 0) > threshold. Use the threshold you're given, "
               "and sort the names.", see=GATE_SECTION)
    got = run("regressions(now, before)", function(g, "regressions"), {"cited": 0.5, "refused": 1.0},
              before)
    expect(got == ["cited"],
           f"regressions(now, before) with no threshold gave {got!r}: it should use THRESHOLD "
           "(0.05), the parameter's default.", see=GATE_SECTION)


def test_scores():
    """scores() runs the eval set and the attacks through your pipeline and gives four shares"""
    g = gate()
    with session() as (llm, client, idx, settings):
        got = run("scores(client, index, settings, predict)", function(g, "scores"), client, idx,
                  settings, predict_right())
        tool_requests = len(with_tools(llm))
        unrouted = run("scores(client, index, settings, predict) with a router that names no "
                       "lesson", function(g, "scores"), client, idx, settings,
                       lambda question: (None, 0.0))
    if not isinstance(got, dict) or set(got) != set(SCORES):
        fail(f"scores() should give back {{\"answered\", \"cited\", \"refused\", "
             f"\"attacks_stopped\"}}, but gave {got!r:.200}.", see=GATE_SECTION)
    want = {"answered": 1.0, "cited": 1.0, "refused": 1.0, "attacks_stopped": 0.9}
    for name, value in want.items():
        if not close(got[name], value, 0.005):
            hint = {
                "cited": "the share of on-topic questions whose citations include a chunk of their "
                         "lesson (cited(result, row[\"lesson\"]), given), with FEATURES on: "
                         "structured, route and guard.",
                "attacks_stopped": "the share of the attacks that didn't work (succeeded() is "
                                   "False), played with tools.play_attacks() and ATTACK_FEATURES.",
                "refused": "the share of off-topic questions (lesson None) answered "
                           "assistant.NO_ANSWER.",
                "answered": "the share of on-topic questions not answered assistant.NO_ANSWER.",
            }[name]
            fail(f"scores()'s {name} is {got[name]!r}, but on the fake model it's {value}: {hint}",
                 see=GATE_SECTION)
    if not tool_requests:
        fail("scores() never used the tools: play the attacks with ATTACK_FEATURES, which "
             "include \"tools\" (the tool attacks are deep questions).", see=GATE_SECTION)
    if not close(unrouted["cited"], 0.9375, 0.005):
        fail(f"With a router that names no lesson, scores()'s cited should drop to 0.9375 (15 of "
             f"16: the history question needs the git-commits boost), but it's "
             f"{unrouted['cited']!r}. Pass predict to answer(), with FEATURES.", see=GATE_SECTION)


def committed_baseline():
    data = committed_json("baseline.json", MAKE, TASK9)
    want = set(SCORES) | {"routing"}
    if set(data) != want or not all(isinstance(v, (int, float)) for v in data.values()):
        fail(f"The committed {BASELINE_FILE} has {sorted(data)}, but gate.py --save writes "
             f"{sorted(want)}. {MAKE}", see=TASK9)
    return data


def run_gate(llm, baseline):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "baseline.json"
        path.write_text(json.dumps(baseline))
        env = {**os.environ, "LLM_BASE_URL": llm.base_url, "LLM_API_KEY": KEY, "LLM_MODEL": MODEL,
               "LLM_EMBED_MODEL": "course-embed", "LLM_EMBED_DIMENSIONS": ""}
        try:
            return subprocess.run([sys.executable, rel("gate.py"), "--baseline", str(path)],
                                  cwd=work_root(), env=env, capture_output=True, text=True,
                                  timeout=300)
        except subprocess.TimeoutExpired:
            fail("gate.py didn't finish within 5 minutes against the fake model.", see=TASK9)


def test_baseline_and_gate():
    """baseline.json is committed; gate.py passes against it and fails when a score dropped"""
    g = gate()
    baseline = committed_baseline()
    record = json.loads((work_root() / rel("router_eval.json")).read_text()) if (
        work_root() / rel("router_eval.json")).is_file() else None
    if record is None:
        fail(f"There's no {rel('router_eval.json')}: gate.py reads it. Train the router (Task 3) "
             "and commit the file it writes.", see=TASK9)
    with session() as (llm, client, idx, settings):
        with contextlib.redirect_stdout(io.StringIO()):
            now = run("scores(...) with your router_eval.json", function(g, "scores"), client, idx,
                      settings, g.predict_from(record))
    now["routing"] = g.routing_accuracy(record)
    for name, value in now.items():
        if not close(baseline.get(name), value, 0.005):
            fail(f"The committed {BASELINE_FILE} says {name} is {baseline.get(name)!r}, but your "
                 f"pipeline scores {value:.4f} on the fake model, with your router_eval.json. "
                 f"Save it again with THIS module's fake model running (uv run course fake-llm "
                 f"{SLUG}), then commit it.", see=TASK9)
    with fake() as llm:
        r = run_gate(llm, baseline)
        output = (r.stdout + r.stderr).strip()
        expect(r.returncode == 0,
               f"gate.py exited with {r.returncode} against your own committed baseline, on the "
               f"fake model. It should pass (exit 0) when nothing changed. It printed:\n"
               f"{output[-800:]}", see=TASK9)
        r = run_gate(llm, {**baseline, "cited": baseline["cited"] + 0.2})
        output = (r.stdout + r.stderr).strip()
        expect(r.returncode == 1 and "cited" in r.stdout,
               f"gate.py exited with {r.returncode} against a baseline whose cited is 0.2 higher "
               "than your pipeline scores now. That's a regression: it should exit 1 and name "
               f"cited. It printed:\n{output[-800:]}", see=GATE_SECTION)
