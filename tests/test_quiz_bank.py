"""Question-bank quizzes: drawing, grading, explanations, redraw and upgrade.

No real bank module exists yet (it ships module by module, section 6 of the design). Every
fixture here is built at runtime with throwaway, made-up content: never a real course answer,
and nothing committed in plaintext."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

from course import quiz

SEED = "abc123"

# A golden vector, computed independently of quiz.draw() (plain sha256(f"{seed}:{qid}")
# ranking, exactly as the docstring in 5.2 describes) so a future change to the ranking
# algorithm itself trips this test, not just a change that happens to agree with itself.
BIG_RANKED = ["q_big_4", "q_big_10", "q_big_8", "q_big_5", "q_big_7", "q_big_2", "q_big_9", "q_big_1", "q_big_6", "q_big_3"]
SAFETY_RANKED = ["q_safety_3", "q_safety_1", "q_safety_2"]
EXPECTED_DRAW = BIG_RANKED[:8] + SAFETY_RANKED[:2]


def _question(qid: str, area: str, *, added: int = 1, answer: str = "a", explain: str | None = "why",
              qtype: str = "choice", retired: bool = False) -> dict:
    salt = f"salt-{qid}"
    options = {"a": "Option A", "b": "Option B", "c": "Option C"}
    norm = quiz.normalise(qtype, answer)
    q = {
        "id": qid, "area": area, "added": added, "type": qtype, "prompt": f"Prompt for {qid}?",
        "options": options, "see": f"lesson.md#{area}", "salt": salt,
        "answers": [quiz.answer_hash(salt, qid, norm)],
    }
    if explain is not None:
        q["explain"] = [quiz.encrypt_explanation(salt, qid, norm, explain)]
    if retired:
        q["retired"] = True
    return q


def _pool() -> list[dict]:
    return (
        [_question(f"q_big_{i}", "big") for i in range(1, 11)]
        + [_question(f"q_safety_{i}", "safety") for i in range(1, 4)]
    )


def _bank(rules: list[dict] | None = None) -> dict:
    return {
        "revision": 1,
        "rules": rules or [{"from": 1, "draw": {"big": 8, "safety": 2}, "pass_percent": 80}],
    }


def _write_bank(module_dir: Path, questions: list[dict], bank: dict) -> None:
    module_dir.mkdir(parents=True, exist_ok=True)
    (module_dir / "quiz.yaml").write_text(yaml.safe_dump({"questions": questions, "bank": bank}))


@pytest.fixture
def module_dir(tmp_path: Path) -> Path:
    d = tmp_path / "modules" / "bank-fixture"
    _write_bank(d, _pool(), _bank())
    return d


@pytest.fixture
def work_dir(tmp_path: Path) -> Path:
    return tmp_path / "work" / "bank-fixture"


def _sheet(drawn: list[str], correct: dict[str, str] | None = None, *, seed: str = SEED, revision: int = 1) -> str:
    correct = correct or {}
    lines = [f"draw: {seed} r{revision}", f"drawn: {' '.join(drawn)}", ""]
    for qid in drawn:
        lines.append(f"{qid}: {correct.get(qid, '')}")
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------- draw


def test_draw_is_a_pinned_golden_vector():
    assert quiz.draw(_pool(), _bank()["rules"], SEED, 1) == EXPECTED_DRAW


def test_a_higher_added_question_never_changes_an_old_draw():
    pool = _pool() + [_question("q_big_11", "big", added=2)]
    assert quiz.draw(pool, _bank()["rules"], SEED, 1) == EXPECTED_DRAW


def test_appending_a_rules_entry_leaves_old_sheets_draws_and_pass_marks_unchanged():
    rules = _bank()["rules"] + [{"from": 2, "draw": {"big": 9, "safety": 3}, "pass_percent": 90}]
    assert quiz.draw(_pool(), rules, SEED, 1) == EXPECTED_DRAW
    assert quiz.rule_for_revision(rules, 1)["pass_percent"] == 80


# --------------------------------------------------------------------------- pass mark


def test_pass_mark_32_of_40_shape_scaled_down(module_dir, work_dir):
    """8 of 10 (80%) passes; 7 of 10 fails. (The real bank draws 40 at 80%: 32 of 40. This
    fixture draws 10 at 80%: 8 of 10, same arithmetic.)"""
    work_dir.mkdir(parents=True)
    correct = {qid: "a" for qid in EXPECTED_DRAW}  # every drawn question's accepted answer is "a"
    (work_dir / "quiz.yaml").write_text(_sheet(EXPECTED_DRAW, correct))
    result = quiz.grade(module_dir, work_dir)
    assert result.required == 8
    assert result.passed and sum(q.correct for q in result.questions) == 10

    wrong_two = dict(correct)
    wrong_two[EXPECTED_DRAW[0]] = "b"
    wrong_two[EXPECTED_DRAW[1]] = "b"
    (work_dir / "quiz.yaml").write_text(_sheet(EXPECTED_DRAW, wrong_two))
    result = quiz.grade(module_dir, work_dir)
    assert sum(q.correct for q in result.questions) == 8 and result.passed

    wrong_three = dict(wrong_two)
    wrong_three[EXPECTED_DRAW[2]] = "b"
    (work_dir / "quiz.yaml").write_text(_sheet(EXPECTED_DRAW, wrong_three))
    result = quiz.grade(module_dir, work_dir)
    assert sum(q.correct for q in result.questions) == 7 and not result.passed


def test_retired_counts_as_correct_and_can_only_help(module_dir, work_dir):
    work_dir.mkdir(parents=True)
    correct = {qid: "a" for qid in EXPECTED_DRAW}
    correct[EXPECTED_DRAW[0]] = "b"  # wrong, so the sheet is at 9/10: still a pass
    (work_dir / "quiz.yaml").write_text(_sheet(EXPECTED_DRAW, correct))
    before = quiz.grade(module_dir, work_dir)
    assert before.passed and sum(q.correct for q in before.questions) == 9

    pool = _pool()
    retired_pool = [dict(q, retired=True) if q["id"] == EXPECTED_DRAW[0] else q for q in pool]
    _write_bank(module_dir, retired_pool, _bank())
    after = quiz.grade(module_dir, work_dir)
    assert after.passed  # retiring the one wrong question can't flip a pass to a fail
    assert sum(q.correct for q in after.questions) == 10  # it only raised the score


# --------------------------------------------------------------------------- tampering


def test_a_tampered_drawn_line_is_an_error(module_dir, work_dir):
    work_dir.mkdir(parents=True)
    tampered = [EXPECTED_DRAW[0]] + EXPECTED_DRAW[2:]  # one hard id swapped out
    (work_dir / "quiz.yaml").write_text(_sheet(tampered))
    result = quiz.grade(module_dir, work_dir)
    assert result.error and "redraw" in result.error
    assert not result.passed


def test_a_sheet_with_no_draw_information_is_an_error(module_dir, work_dir):
    work_dir.mkdir(parents=True)
    (work_dir / "quiz.yaml").write_text("q_big_1: a\n")
    result = quiz.grade(module_dir, work_dir)
    assert result.error and "redraw" in result.error


def test_a_drawn_id_gone_from_the_bank_names_it_kindly(module_dir, work_dir):
    """S5: a real, reachable check (the old one, looping over the recomputed `expected` draw,
    could never trigger: every id in `expected` comes from the very same `questions` list it's
    checked against). A drawn id truly gone from the bank (deleted, not retired - an
    authoring mistake) gets a kind message naming it, not the generic mismatch message."""
    work_dir.mkdir(parents=True)
    (work_dir / "quiz.yaml").write_text(_sheet(EXPECTED_DRAW))
    gone_id = EXPECTED_DRAW[0]
    shrunk_pool = [q for q in _pool() if q["id"] != gone_id]
    _write_bank(module_dir, shrunk_pool, _bank())
    result = quiz.grade(module_dir, work_dir)
    assert result.error and gone_id in result.error and "redraw" in result.error


def test_a_sheet_claiming_a_newer_revision_than_the_bank_is_refused(module_dir, work_dir):
    """A sheet can under-claim an older revision (same as choosing a seed - DESIGN.md), but
    over-claiming a revision the course doesn't have yet is refused outright."""
    work_dir.mkdir(parents=True)
    (work_dir / "quiz.yaml").write_text(_sheet(EXPECTED_DRAW, revision=99))
    result = quiz.grade(module_dir, work_dir)
    assert result.error and "99" in result.error
    assert not result.passed


# --------------------------------------------------------------------------- locked bank feedback (P1/S1)


def _locked_result(wrong: set[str]) -> "quiz.QuizResult":
    """8 'big' questions (>=6: shown as a band, not pooled), each with its own `see`, plus one
    'py' and one 'git' (both pooled into 'other'). `wrong`: which drawn ids are wrong."""
    from course.quiz import QuestionResult, QuizResult

    questions = []
    for i in range(1, 9):
        qid = f"q_big_{i}"
        questions.append(QuestionResult(
            qid=qid, prompt=f"p{i}", correct=qid not in wrong, answered=True,
            see=f"lesson.md#big{i}", area="big",
        ))
    for area in ("py", "git"):
        qid = f"q_{area}"
        questions.append(QuestionResult(
            qid=qid, prompt="p", correct=qid not in wrong, answered=True,
            see=f"lesson.md#{area}", area=area,
        ))
    areas: dict[str, list[int]] = {}
    for x in questions:
        c, t = areas.get(x.area, [0, 0])
        areas[x.area] = [c + int(x.correct), t + 1]
    return QuizResult(questions, required=8, areas={a: tuple(v) for a, v in areas.items()},
                       pass_percent=80, feedback="areas")


def test_locked_bank_feedback_pools_small_areas_and_never_prints_exact_counts(capsys):
    """P1/S1: a fixture with a real (>=6) area plus two pooled ones (py: 1, git: 1 - a single
    wrong/right question there would otherwise be a per-question verdict)."""
    from course import ui

    ui.print_locked_bank_feedback(_locked_result({"q_big_1", "q_big_2", "q_py"}), "bank-fixture")
    out = capsys.readouterr().out
    assert "py:" not in out and "git:" not in out  # pooled, never shown on their own
    assert "other:" in out
    assert not re.search(r"\d+/\d+", out)  # no exact count anywhere, pooled or not


def test_locked_bank_feedback_regex_actually_matches_the_passed_view(capsys):
    """Control for the two tests above: the same `\\d+/\\d+` pattern they assert is *absent*
    before passing must actually appear once it passes (ui._print_bank_quiz's own exact-count
    branch) - otherwise an absent-pattern assertion that can never match proves nothing."""
    from course import ui

    result = _locked_result({"q_big_1"})
    result.required = 7  # 9 of 10 right: passes, with one wrong question to name
    ui._print_bank_quiz(result, "bank-fixture")
    out = capsys.readouterr().out
    assert re.search(r"\d+/\d+", out)
    assert "q_big_1" in out  # passed view also names the wrong question itself


def test_locked_bank_feedback_links_never_depend_on_which_answers_were_wrong(capsys):
    """S1: the same aggregate score in 'big' (6 of 8), but a different pair of individual
    questions wrong, must print byte-identical output - the links shown are every drawn
    question's `see` in the weakest area, not just the wrong ones'."""
    from course import ui

    ui.print_locked_bank_feedback(_locked_result({"q_big_1", "q_big_2"}), "bank-fixture")
    out_a = capsys.readouterr().out
    ui.print_locked_bank_feedback(_locked_result({"q_big_7", "q_big_8"}), "bank-fixture")
    out_b = capsys.readouterr().out
    assert out_a == out_b
    assert out_a.count("re-read") == 8  # every drawn "big" question's link, not just the 2 wrong


# --------------------------------------------------------------------------- explanations


def test_explanation_decrypts_only_for_the_right_answer():
    q = _question("q1", "big", answer="a", explain="because a")
    assert quiz.explanation(q, "a") == "because a"
    assert quiz.explanation(q, "b") is None
    assert quiz.explanation(q, q["answers"][0]) is None  # the stored hash itself isn't a key
    assert quiz.explanation(q, None) is None


def test_re_encrypting_an_explanation_does_not_leak_through_the_xor():
    """Without a nonce, encryption is deterministic: two committed versions of an edited
    explanation would XOR to the XOR of the two plaintexts, across the committed history
    (S8). The random nonce (mixed into the key, stored in the token) means re-encrypting the
    same (salt, qid, norm, text) never produces the same token twice, and an edit's new token
    reveals nothing when XORed against the old one."""
    import base64

    salt, qid, norm = "a-salt", "q1", "a"
    text = "because reasons"
    t1 = quiz.encrypt_explanation(salt, qid, norm, text)
    t2 = quiz.encrypt_explanation(salt, qid, norm, text)
    # t1 != t2 alone can't fail here: the nonce prefix always differs even if it were stored
    # but never mixed into the key. Compare the ciphertext *bodies* (everything after the 2
    # tag bytes + 8 nonce bytes) - if the nonce didn't change the keystream, these would match.
    body1, body2 = base64.b64decode(t1)[10:], base64.b64decode(t2)[10:]
    assert body1 != body2
    q = {"id": qid, "type": "choice", "salt": salt, "answers": []}
    assert quiz.explanation({**q, "explain": [t1]}, "a") == text
    assert quiz.explanation({**q, "explain": [t2]}, "a") == text


def test_a_v1_token_no_longer_decrypts():
    """v1 (no nonce) is dropped outright, not kept for backward compatibility - no real token
    has ever been authored under it."""
    import base64
    import hashlib

    def _v1_token(salt, qid, norm, text):
        key = hashlib.sha256(f"explain:{salt}:{qid}:{norm}".encode()).digest()
        payload = b"OK" + text.encode()
        ks = bytearray()
        i = 0
        while len(ks) < len(payload):
            ks += hashlib.sha256(key + i.to_bytes(4, "big")).digest()
            i += 1
        xored = bytes(a ^ b for a, b in zip(payload, bytes(ks[: len(payload)])))
        return base64.b64encode(b"v1" + xored).decode()

    token = _v1_token("a-salt", "q1", "a", "because reasons")
    q = {"id": "q1", "type": "choice", "salt": "a-salt", "answers": [], "explain": [token]}
    assert quiz.explanation(q, "a") is None


# --------------------------------------------------------------------------- upgrade / add_missing_questions


def test_add_missing_questions_does_not_flood_a_full_bank_sheet(module_dir, work_dir):
    work_dir.mkdir(parents=True)
    correct = {qid: "a" for qid in EXPECTED_DRAW}
    (work_dir / "quiz.yaml").write_text(_sheet(EXPECTED_DRAW, correct))
    assert quiz.add_missing_questions(module_dir, work_dir) == []


def test_add_missing_questions_uses_the_sheets_own_frozen_draw_never_the_current_revision(module_dir, work_dir):
    """Even if the bank's current revision has moved on, a sheet drawn at an old revision is
    topped up from its own draw, never re-graded against a new one (5.5)."""
    work_dir.mkdir(parents=True)
    partial = {qid: "a" for qid in EXPECTED_DRAW[:-1]}  # one drawn id has no answer line yet
    text = _sheet(EXPECTED_DRAW, partial)
    text = "\n".join(line for line in text.splitlines() if not line.startswith(f"{EXPECTED_DRAW[-1]}:")) + "\n"
    (work_dir / "quiz.yaml").write_text(text)

    bumped = _bank([{"from": 1, "draw": {"big": 8, "safety": 2}, "pass_percent": 80},
                     {"from": 2, "draw": {"big": 9, "safety": 3}, "pass_percent": 90}])
    bumped["revision"] = 2
    _write_bank(module_dir, _pool(), bumped)

    added = quiz.add_missing_questions(module_dir, work_dir)
    assert added == [EXPECTED_DRAW[-1]]


# --------------------------------------------------------------------------- answer_sheet / redraw plumbing


def test_bank_answer_sheet_writes_the_draw_and_drawn_lines_and_only_drawn_blocks():
    sheet = quiz.answer_sheet("The knowledge round", "bank-fixture", _pool(), bank=_bank(), seed=SEED, revision=1)
    assert f"draw: {SEED} r1" in sheet
    assert f"drawn: {' '.join(EXPECTED_DRAW)}" in sheet
    for qid in EXPECTED_DRAW:
        assert f"{qid}:" in sheet
    for qid in set(q["id"] for q in _pool()) - set(EXPECTED_DRAW):
        assert f"{qid}:" not in sheet  # undrawn questions never appear on the sheet
    assert "Pass: 8 of 10 (80%)" in sheet


def test_redrawing_a_bank_sheet_grades_against_the_new_draw(module_dir, work_dir):
    work_dir.mkdir(parents=True)
    old_sheet = quiz.answer_sheet("T", "bank-fixture", _pool(), bank=_bank(), seed=SEED, revision=1)
    (work_dir / "quiz.yaml").write_text(old_sheet)
    assert not quiz.grade(module_dir, work_dir).passed  # nothing answered yet

    fresh = quiz.answer_sheet("T", "bank-fixture", _pool(), bank=_bank(), seed="different-seed", revision=1)
    (work_dir / "quiz.yaml").write_text(fresh)
    new_drawn = quiz.read_draw(fresh)[2]
    assert new_drawn != EXPECTED_DRAW  # a different seed draws differently (almost certainly)
    result = quiz.grade(module_dir, work_dir)
    assert result.error is None  # the fresh draw matches its own draw/drawn lines


# --------------------------------------------------------------------------- well-formedness and bank statistics


def test_assert_bank_well_formed_accepts_the_fixture_and_catches_real_problems():
    from test_quizzes import assert_bank_well_formed, assert_rules_append_only

    assert_bank_well_formed(_bank(), _pool())

    broken = [dict(q, area="no-such-area") for q in _pool()]
    with pytest.raises(AssertionError):
        assert_bank_well_formed(_bank(), broken)

    too_few = _pool()[:5]  # fewer "big" questions than the rule draws
    with pytest.raises(AssertionError):
        assert_bank_well_formed(_bank(), too_few)
    assert_bank_well_formed(_bank(), too_few, check_draws=False)  # not yet registered: allowed

    assert_rules_append_only(_bank()["rules"], _bank()["rules"] + [{"from": 2, "draw": {}, "pass_percent": 90}])
    with pytest.raises(AssertionError):
        assert_rules_append_only([{"from": 1, "draw": {}, "pass_percent": 80}],
                                  [{"from": 1, "draw": {}, "pass_percent": 99}])


def test_bank_statistics_helpers_on_a_fixture_built_to_pass_them():
    """The real 240-question bank's own statistics are checked once it exists, gated behind
    answers.local.toml like test_local_answer_key_matches (authors' machines only), using the
    very same helpers as test_quizzes.py's production sweep (P7) - not a second copy of the
    logic. This pins the two statistics themselves against known, made-up data."""
    from test_quizzes import _multi_share, _right_answer_longest_share, assert_bank_statistics_healthy

    questions = [_question(f"m{i}", "big", qtype="multi", answer="a,b") for i in range(4)]
    questions += [_question(f"c{i}", "big", qtype="choice", answer="a") for i in range(6)]
    for q in questions:
        if q["type"] == "choice":  # the right answer ("a") is always the shortest: share 0.0
            q["options"] = {"a": "Yes", "b": "A rather longer option than the others, by far", "c": "Also long"}
    keys = {q["id"]: ["a"] for q in questions if q["type"] == "choice"}  # answers.local.toml shape

    assert _multi_share(questions) == pytest.approx(0.4)
    assert _right_answer_longest_share(questions, keys) == pytest.approx(0.0)
    assert_bank_statistics_healthy(questions, keys)  # the actual thresholds, not just the shares

    unhealthy = [_question(f"c{i}", "big", qtype="choice", answer="a") for i in range(10)]  # 0% multi
    with pytest.raises(AssertionError, match="multi"):
        assert_bank_statistics_healthy(unhealthy, {})


# --------------------------------------------------------------------------- bank_snapshot (S3)


def test_bank_snapshot_accepts_the_fixture_and_catches_real_problems():
    """No real bank module ships a bank_snapshot.json yet (there is no real bank module), so
    this exercises the no-op sweep (test_quizzes.assert_bank_snapshot_consistent) on fixtures
    built to fail each of its specific ways."""
    from test_quizzes import assert_bank_snapshot_consistent

    pool, bank = _pool(), _bank()
    snapshot = quiz.bank_snapshot(pool, bank)
    assert_bank_snapshot_consistent(snapshot, bank, pool)  # the snapshot of itself is consistent

    edited = [dict(q, salt="a-different-salt") if q["id"] == "q_big_1" else q for q in pool]
    with pytest.raises(AssertionError, match="edited"):
        assert_bank_snapshot_consistent(snapshot, bank, edited)

    deleted = [q for q in pool if q["id"] != "q_big_1"]
    with pytest.raises(AssertionError, match="deleted"):
        assert_bank_snapshot_consistent(snapshot, bank, deleted)

    back_dated = [dict(q, added=0) if q["id"] == "q_big_1" else q for q in pool]
    with pytest.raises(AssertionError, match="back-dated"):
        assert_bank_snapshot_consistent(snapshot, bank, back_dated)

    # A new question, added at or before the snapshot's revision instead of after it.
    sneaked_in = pool + [_question("q_big_11", "big", added=bank["revision"])]
    with pytest.raises(AssertionError, match="without bumping"):
        assert_bank_snapshot_consistent(snapshot, bank, sneaked_in)

    edited_rule = dict(bank, rules=[dict(bank["rules"][0], pass_percent=50)])
    with pytest.raises(AssertionError):
        assert_bank_snapshot_consistent(snapshot, edited_rule, pool)

    downgraded_revision = dict(bank, revision=bank["revision"] - 1)
    with pytest.raises(AssertionError, match="revision"):
        assert_bank_snapshot_consistent(snapshot, downgraded_revision, pool)

    # A new rule at or before the snapshot's own revision could outrank the rule an
    # already-shipped sheet was actually drawn under (rule_for_revision picks the highest
    # applicable `from`), silently re-governing it.
    early_new_rule = dict(
        bank, revision=2,
        rules=bank["rules"] + [{"from": bank["revision"], "draw": bank["rules"][0]["draw"], "pass_percent": 50}],
    )
    with pytest.raises(AssertionError, match="re-govern"):
        assert_bank_snapshot_consistent(snapshot, early_new_rule, pool)

    # A real new question (added past the snapshot's revision) and a retired one: both allowed.
    grown_bank = dict(bank, revision=2, rules=bank["rules"] + [{"from": 2, "draw": bank["rules"][0]["draw"], "pass_percent": 80}])
    retired = [dict(q, retired=True) if q["id"] == "q_big_1" else q for q in pool]
    grown = retired + [_question("q_big_11", "big", added=2)]
    assert_bank_snapshot_consistent(snapshot, grown_bank, grown)

    # The snapshot itself must round-trip through JSON (it's committed as bank_snapshot.json).
    import json

    round_tripped = json.loads(json.dumps(snapshot))
    assert_bank_snapshot_consistent(round_tripped, bank, pool)


# --------------------------------------------------------------------------- rebuild_explanations.py (S6)


def _load_rebuild_script(repo: Path):
    """Imports scripts/rebuild_explanations.py with REPO pointed at a throwaway tree, instead
    of the real repo (S6)."""
    import importlib.util

    script = Path(__file__).resolve().parents[1] / "scripts" / "rebuild_explanations.py"
    spec = importlib.util.spec_from_file_location("rebuild_explanations_under_test", script)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.REPO = repo
    return mod


def test_rebuild_explanations_handles_both_block_style_and_flow_style_fields(tmp_path):
    """A real module writes `answers:`/`- id:` at column 0, block-style; AUTHORING.md's own
    bank template indents `- id:` under `questions:` and shows `answers: [<hash>]` flow-style.
    Both must be found and rewritten in place, with everything else byte-identical (S6)."""
    salt = "aaaa1111"
    good_hash = quiz.answer_hash(salt, "q_rag_1", quiz.normalise("choice", "a"))
    before = (
        "bank:\n  revision: 1\n  rules:\n    - from: 1\n      draw: {rag: 1}\n"
        "      pass_percent: 80\nquestions:\n  - id: q_rag_1\n    area: rag\n    added: 1\n"
        "    type: choice\n    prompt: Example?\n    options: {a: foo, b: bar}\n"
        f"    see: lesson.md#x\n    salt: {salt}\n    answers: [{good_hash}]\n    retired: false\n"
    )
    module_dir = tmp_path / "modules" / "fake-bank"
    module_dir.mkdir(parents=True)
    (module_dir / "quiz.yaml").write_text(before)
    (tmp_path / "answers.local.toml").write_text(
        '["fake-bank".explain]\nq_rag_1 = [["a", "Because a is right."]]\n'
    )

    mod = _load_rebuild_script(tmp_path)
    assert mod.main() == 0

    after = (module_dir / "quiz.yaml").read_text()
    assert after.startswith(before.split("answers:")[0] + f"answers: [{good_hash}]\n")
    assert "explain:\n    - " in after  # inserted right after `answers:`, same indent as `- id:`
    q = yaml.safe_load(after)["questions"][0]
    assert quiz.explanation(q, "a") == "Because a is right."
    # Nothing but the explain block changed: the line after it is untouched.
    assert after.rstrip().endswith("retired: false")


def test_rebuild_explanations_refuses_a_bad_hash_and_writes_nothing(tmp_path):
    before = (
        "questions:\n- id: q1\n  type: token\n  salt: s\n  prompt: p\n"
        f"  answers:\n  - {quiz.answer_hash('s', 'q1', 'yes')}\n"
    )
    module_dir = tmp_path / "modules" / "fake-mod"
    module_dir.mkdir(parents=True)
    (module_dir / "quiz.yaml").write_text(before)
    (tmp_path / "answers.local.toml").write_text(
        '["fake-mod".explain]\nq1 = [["no", "wrong, should be refused"]]\n'
    )

    mod = _load_rebuild_script(tmp_path)
    assert mod.main() == 1  # refused, not a silent success
    assert (module_dir / "quiz.yaml").read_text() == before  # nothing written


def test_rebuild_explanations_reports_a_qid_missing_from_the_file(tmp_path):
    before = (
        "questions:\n- id: q1\n  type: token\n  salt: s\n  prompt: p\n"
        f"  answers:\n  - {quiz.answer_hash('s', 'q1', 'yes')}\n"
    )
    module_dir = tmp_path / "modules" / "fake-mod"
    module_dir.mkdir(parents=True)
    (module_dir / "quiz.yaml").write_text(before)
    (tmp_path / "answers.local.toml").write_text(
        '["fake-mod".explain]\nq_does_not_exist = [["yes", "never matches a question"]]\n'
    )

    mod = _load_rebuild_script(tmp_path)
    assert mod.main() == 1  # a qid with no matching block must be reported, not skipped
    assert (module_dir / "quiz.yaml").read_text() == before


def test_rebuild_explanations_is_a_no_op_diff_on_a_second_run(tmp_path):
    """Encryption has a random nonce (S8), so re-encrypting unconditionally would churn the
    diff on every run even when nothing changed. An unchanged explanation keeps its token."""
    salt = "aaaa1111"
    good_hash = quiz.answer_hash(salt, "q1", quiz.normalise("choice", "a"))
    before = (
        "questions:\n- id: q1\n  type: choice\n  prompt: p\n  options: {a: foo, b: bar}\n"
        f"  salt: {salt}\n  answers:\n  - {good_hash}\n"
    )
    module_dir = tmp_path / "modules" / "fake-mod"
    module_dir.mkdir(parents=True)
    (module_dir / "quiz.yaml").write_text(before)
    (tmp_path / "answers.local.toml").write_text(
        '["fake-mod".explain]\nq1 = [["a", "Because a is right."]]\n'
    )

    mod = _load_rebuild_script(tmp_path)
    assert mod.main() == 0
    after_first = (module_dir / "quiz.yaml").read_text()
    assert after_first != before  # it did write something

    assert mod.main() == 0
    after_second = (module_dir / "quiz.yaml").read_text()
    assert after_second == after_first  # same token reused: byte-identical, no diff
