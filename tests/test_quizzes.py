"""Static checks on every real module: quizzes are well-formed and answerable,
and every lesson link points at a heading that exists."""

from __future__ import annotations

import itertools
import re
import tomllib
from pathlib import Path

import pytest

from course import quiz
from course.config import load_curriculum

ROOT = Path(__file__).resolve().parents[1]
MODULES = [m.slug for m in load_curriculum(ROOT)]
LOCAL_KEYS = ROOT / "answers.local.toml"


def github_anchor(heading: str) -> str:
    """How GitHub turns a Markdown heading into a link anchor."""
    text = heading.strip().lower()
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def anchors(lesson: Path) -> set[str]:
    return {
        github_anchor(m.group(1))
        for m in re.finditer(r"^#{1,6}\s+(.+)$", lesson.read_text(), re.MULTILINE)
    }


@pytest.mark.parametrize("slug", MODULES)
def test_module_has_required_files(slug):
    d = ROOT / "modules" / slug
    for name in ("lesson.md", "quiz.yaml", "hints.md"):
        assert (d / name).is_file(), f"modules/{slug}/{name} is missing"
    assert list((d / "tests").glob("test_*.py")), f"modules/{slug}/tests has no test files"


@pytest.mark.parametrize("slug", MODULES)
def test_quiz_is_well_formed(slug):
    questions = quiz.load_questions(ROOT / "modules" / slug)
    assert questions, "a module needs at least one quiz question"
    ids = [q["id"] for q in questions]
    assert len(ids) == len(set(ids)), "question ids must be unique"
    for q in questions:
        assert q.get("salt"), f"{q['id']} has no salt"
        assert q.get("answers"), f"{q['id']} has no answer hashes"
        if q["type"] in ("choice", "multi"):
            assert len(q.get("options") or {}) >= 2, f"{q['id']} needs options"


@pytest.mark.parametrize("slug", MODULES)
def test_choice_questions_are_answerable(slug):
    """Some combination of options must match. (Doesn't reveal which.)"""
    for q in quiz.load_questions(ROOT / "modules" / slug):
        if q["type"] == "token":
            continue
        letters = list(q["options"])
        sizes = [1] if q["type"] == "choice" else range(1, len(letters) + 1)
        combos = (",".join(c) for n in sizes for c in itertools.combinations(letters, n))
        matches = [c for c in combos if quiz.answer_hash(q["salt"], q["id"], quiz.normalise(q["type"], c)) in q["answers"]]
        assert matches, f"{slug} {q['id']}: no combination of options matches the stored hashes"


@pytest.mark.skipif(not LOCAL_KEYS.exists(), reason="answers.local.toml is only on authors' machines")
@pytest.mark.parametrize("slug", MODULES)
def test_local_answer_key_matches(slug):
    keys = tomllib.loads(LOCAL_KEYS.read_text()).get(slug, {})
    for q in quiz.load_questions(ROOT / "modules" / slug):
        assert q["id"] in keys, f"answers.local.toml has no [{slug}] {q['id']}"
        for answer in keys[q["id"]]:
            h = quiz.answer_hash(q["salt"], q["id"], quiz.normalise(q["type"], answer))
            assert h in q["answers"], f"{slug} {q['id']}: {answer!r} doesn't match a stored hash"


@pytest.mark.parametrize("slug", MODULES)
def test_lesson_links_point_at_real_headings(slug):
    d = ROOT / "modules" / slug
    known = anchors(d / "lesson.md")
    sources = [d / "quiz.yaml", *(d / "tests").glob("*.py")]
    for src in sources:
        for anchor in re.findall(r"lesson\.md#([\w\-]+)", src.read_text()):
            assert anchor in known, f"{src.relative_to(ROOT)} links to lesson.md#{anchor}, which doesn't exist"


def test_normalise():
    assert quiz.normalise("multi", "c, a") == "a,c"
    assert quiz.normalise("multi", ["C", "a", "a"]) == "a,c"
    assert quiz.normalise("token", "  `Git   Status` ") == "git status"
    assert quiz.normalise("choice", None) == ""


def test_the_answer_sheet_header_names_no_real_question():
    # The format examples sit above every module's questions. If they used
    # real ids, "q1: b" would read as a hint for whichever quiz's q1 is b.
    sheet = quiz.answer_sheet("T", "t", [])
    header = [line for line in sheet.splitlines() if line.startswith("#")]
    assert any("qN:" in line for line in header)
    assert not any(re.search(r"\bq\d+:", line) for line in header)


def test_answers_survive_beginner_typing():
    text = """
# q1. a comment with a colon: ignored
q1: b
q2:   `git status`
q3: [c, a]
q4: "--force-with-lease"
q5: git log --oneline   # I think this is right
q6:
q7: a: b
"""
    a = quiz.parse_answers(text)
    assert quiz.normalise("choice", a["q1"]) == "b"
    assert quiz.normalise("token", a["q2"]) == "git status"
    assert quiz.normalise("multi", a["q3"]) == "a,c"
    assert quiz.normalise("token", a["q4"]) == "--force-with-lease"
    assert quiz.normalise("token", a["q5"]) == "git log --oneline"
    assert a["q6"] == ""
    assert a["q7"] == "a: b"
