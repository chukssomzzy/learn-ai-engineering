"""Quizzes: questions live in modules/<slug>/quiz.yaml, answers in work/<slug>/quiz.yaml.

Answer keys are stored as salted SHA-256 hashes. That stops casual peeking, not a
determined learner, and that's fine for a self-paced course.
"""

from __future__ import annotations

import hashlib
import re
import textwrap
from dataclasses import dataclass
from pathlib import Path

import yaml

TYPES = ("choice", "multi", "token")


@dataclass
class QuestionResult:
    qid: str
    prompt: str
    correct: bool
    answered: bool
    see: str | None
    in_sheet: bool = True  # False: the learner's quiz.yaml has no line for it (e.g. added later)


@dataclass
class QuizResult:
    questions: list[QuestionResult]
    error: str | None = None

    @property
    def passed(self) -> bool:
        return self.error is None and all(q.correct for q in self.questions)


def normalise(qtype: str, answer: object) -> str:
    """Turn whatever the learner typed into one canonical string."""
    if answer is None:
        return ""
    if qtype == "multi":
        if isinstance(answer, list):
            parts = [str(a) for a in answer]
        else:
            parts = re.split(r"[\s,]+", str(answer).strip("[]"))
        letters = sorted({p.strip().strip("`'\"().").lower() for p in parts if p.strip().strip("`'\"().")})
        return ",".join(letters)
    if qtype == "choice":  # accept "b", "b)", "(b)", "b."
        return str(answer).strip().strip("`'\"().").strip().lower()
    text = str(answer).strip().lower()
    text = text.strip("`'\"").strip()  # people often paste `git log` with backticks
    return re.sub(r"\s+", " ", text)


def answer_hash(salt: str, qid: str, normalised: str) -> str:
    return hashlib.sha256(f"{salt}:{qid}:{normalised}".encode()).hexdigest()


def load_questions(module_dir: Path) -> list[dict]:
    path = module_dir / "quiz.yaml"
    if not path.is_file():
        return []
    data = yaml.safe_load(path.read_text()) or {}
    questions = data.get("questions", [])
    for q in questions:
        if q.get("type") not in TYPES:
            raise ValueError(f"{path}: question {q.get('id')} has unknown type {q.get('type')!r}")
    return questions


def parse_answers(text: str) -> dict[str, str]:
    """Read `q1: answer` lines. Deliberately not strict YAML: beginners type
    backticks, colons and quotes, and none of that should break their quiz.

    Everything after the first colon is the answer. Lines starting with # are
    comments, and so is anything after ` #` on an answer line.
    """
    answers: dict[str, str] = {}
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or ":" not in stripped:
            continue
        key, _, value = stripped.partition(":")
        key = key.strip()
        if not re.fullmatch(r"q\w*", key):
            continue
        value = re.split(r"\s+#", value, maxsplit=1)[0]
        answers[key] = value.strip()
    return answers


def load_answers(work_dir: Path) -> dict[str, str]:
    path = work_dir / "quiz.yaml"
    return parse_answers(path.read_text()) if path.is_file() else {}


def grade(module_dir: Path, work_dir: Path) -> QuizResult:
    questions = load_questions(module_dir)
    answers = load_answers(work_dir)
    results = []
    for q in questions:
        raw = answers.get(q["id"])
        norm = normalise(q["type"], raw)
        correct = bool(norm) and answer_hash(q["salt"], q["id"], norm) in q["answers"]
        results.append(
            QuestionResult(
                qid=q["id"], prompt=q["prompt"], correct=correct, answered=bool(norm), see=q.get("see"),
                in_sheet=q["id"] in answers,
            )
        )
    return QuizResult(results)


def answer_sheet(title: str, slug: str, questions: list[dict]) -> str:
    """The quiz.yaml a learner gets in work/<slug>/ when they start a module."""
    lines = [
        f"# Quiz: {title}",
        "#",
        "# Read the lesson first:  modules/%s/lesson.md" % slug,
        "# Write each answer after the colon, then run:  uv run course check %s" % slug,
        "#",
        "#   one letter      ->  q1: b",
        "#   several letters ->  q2: a, c",
        "#   a command/word  ->  q3: git status",
        "",
    ]
    for q in questions:
        lines.append("")
        lines.extend(question_block(q))
    return "\n".join(lines) + "\n"


def question_block(q: dict) -> list[str]:
    """One question in an answer sheet: the prompt and options as comments, then `qN:`."""
    wrapped = textwrap.wrap(q["prompt"], 76) or [""]
    lines = [f"# {q['id']}. {wrapped[0]}"]
    lines.extend(f"#     {w}" for w in wrapped[1:])
    for letter, text in (q.get("options") or {}).items():
        lines.append(f"#     {letter}) {text}")
    if q["type"] == "multi":
        lines.append("#     (choose ALL that are true)")
    elif q["type"] == "token":
        lines.append("#     (type the exact answer)")
    lines.append(f"{q['id']}:")
    return lines


def add_missing_questions(module_dir: Path, work_dir: Path) -> list[str]:
    """Add the questions a learner's answer sheet doesn't have yet to its end, and return their
    ids. A sheet is written once, by `course start`, so a question the course added later (in an
    upgrade) would otherwise be graded as wrong with no line to answer it on. Answers already in
    the sheet are never changed. No sheet (module not started): nothing to do."""
    path = work_dir / "quiz.yaml"
    if not path.is_file():
        return []
    text = path.read_text()
    have = parse_answers(text)
    missing = [q for q in load_questions(module_dir) if q["id"] not in have]
    if not missing:
        return []
    lines = ["", "", "# Added in a course update: answer these too."]
    for q in missing:
        lines.append("")
        lines.extend(question_block(q))
    path.write_text(text.rstrip("\n") + "\n".join(lines) + "\n")
    return [q["id"] for q in missing]
