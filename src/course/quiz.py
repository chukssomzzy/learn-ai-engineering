"""Quizzes: questions live in modules/<slug>/quiz.yaml, answers in work/<slug>/quiz.yaml.

Answer keys are stored as salted SHA-256 hashes. That stops casual peeking, not a
determined learner, and that's fine for a self-paced course.

Two kinds of quiz.yaml:
- **Normal** (today's only kind): a short list of `questions:`, all of them required to pass.
  A question may carry `since: "1.1.0"`: it counts toward passing only for answer sheets
  started at or after that course release. On an older sheet it's an optional extra, shown and
  gradable, never required, so a learner who already passed stays green after `course upgrade`.
- **Bank** (`bank:` present): a large pool of `questions:`, each with an `area`. Every sheet
  draws a fixed-size, deterministic sample and passes at a percentage, not all-correct.

Every new key is optional, and its default reproduces today's behaviour: a quiz.yaml with no
`bank:` and no question's `since:` behaves exactly as before.
"""

from __future__ import annotations

import base64
import hashlib
import re
import secrets
import textwrap
from dataclasses import dataclass, field
from pathlib import Path

import yaml

TYPES = ("choice", "multi", "token")

# The small bank areas, pooled together as "other" in area-band feedback (decision 6).
SMALL_BANK_AREAS = ("safety", "tune", "py", "git")

_VERSION_RE = re.compile(r"(?m)^version:\s*(\S+)\s*$")
_DRAW_RE = re.compile(r"(?m)^draw:\s*(\S+)\s+r(\d+)\s*$")
_DRAWN_RE = re.compile(r"(?m)^drawn:\s*(.+)$")
_SINCE_RE = re.compile(r"\d+(\.\d+)*")


@dataclass
class QuestionResult:
    qid: str
    prompt: str
    correct: bool
    answered: bool
    see: str | None
    in_sheet: bool = True  # False: the learner's quiz.yaml has no line for it (e.g. added later)
    area: str | None = None  # bank mode only


@dataclass
class QuizResult:
    questions: list[QuestionResult]  # the graded set: every question in a normal quiz, the
    # drawn ids in a bank quiz. Never includes a `since` extra the sheet predates (see `extras`).
    error: str | None = None
    extras: list[QuestionResult] = field(default_factory=list)  # `since` questions this sheet
    # predates: shown, gradable, never required, and never counted in `questions`/`passed`.
    required: int = 0  # correct answers needed to pass. Normal mode: len(questions), today's
    # all-correct rule. Bank mode: ceil(pass_percent * total / 100).
    areas: dict[str, tuple[int, int]] | None = None  # {area: (correct, total)}; bank mode only
    pass_percent: int | None = None  # bank mode only
    feedback: str | None = None  # "areas" | "questions"; bank mode only

    @property
    def passed(self) -> bool:
        if self.error is not None:
            return False
        return sum(q.correct for q in self.questions) >= self.required


@dataclass
class Quiz:
    questions: list[dict]
    bank: dict | None = None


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


def load_quiz(module_dir: Path) -> Quiz:
    path = module_dir / "quiz.yaml"
    if not path.is_file():
        return Quiz([])
    data = yaml.safe_load(path.read_text()) or {}
    questions = data.get("questions", [])
    for q in questions:
        if q.get("type") not in TYPES:
            raise ValueError(f"{path}: question {q.get('id')} has unknown type {q.get('type')!r}")
    return Quiz(questions, data.get("bank"))


def load_questions(module_dir: Path) -> list[dict]:
    return load_quiz(module_dir).questions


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


def _sheet_text(work_dir: Path) -> str:
    path = work_dir / "quiz.yaml"
    return path.read_text() if path.is_file() else ""


def sheet_version(work_dir: Path) -> str | None:
    """The course version recorded in work/<slug>/quiz.yaml's `version:` line, or None if the
    sheet has none (every sheet written before this feature, and every sheet of a module whose
    quiz has no `since` question yet). A sheet with no record counts as before every `since`."""
    m = _VERSION_RE.search(_sheet_text(work_dir))
    return m.group(1) if m else None


def parse_version(v: str | None) -> tuple[float, ...]:
    """'v1.1.0' -> (1, 1, 0): comparable per component.

    - `None` (no `version:` line at all: every sheet written before this feature, and every
      sheet of a module with no `since` question yet) -> (), the oldest possible, so "before
      every `since`" (an upgrade must never turn a passed sheet red).
    - A present but non-numeric string (course.toml's "unreleased", a contributor's "local",
      anything stray) -> infinitely new, so a `since` question is required (P8): a contributor
      running unreleased, bleeding-edge content should see its newest state, not one that's
      permanently optional because there's no release number yet.
    """
    if v is None:
        return ()
    nums = re.findall(r"\d+", v)
    return tuple(int(n) for n in nums) if nums else (float("inf"),)


def validate_since(q: dict) -> None:
    """A question's `since` must be a string, not a bare YAML number: a three-part version
    like `1.1.0`, with two dots, is never valid float/int syntax, so YAML already loads it as
    a string even unquoted - but `since: 1.1` (one dot) parses as the float 1.1, and `since:
    1` as the int 1, either silently dropping components `parse_version` then can't find.
    Raise a kind, specific error instead of letting that reach a learner as a traceback (S2)."""
    since = q.get("since")
    if since is None:
        return
    if not isinstance(since, str) or not _SINCE_RE.fullmatch(since):
        raise ValueError(
            f"{q.get('id', '?')}: since must be a quoted version like \"1.1.0\" (got {since!r}; "
            "an unquoted number in YAML is parsed as int or float, not text)"
        )


def is_required_for_sheet(q: dict, version: str | None) -> bool:
    """Whether a normal-quiz question counts toward passing for a sheet recorded at `version`
    (None: no record, treated as the oldest possible). No `since`: always required, today's
    rule."""
    since = q.get("since")
    if not since:
        return True
    validate_since(q)
    return parse_version(version) >= parse_version(since)


def rule_for_revision(rules: list[dict], revision: int) -> dict:
    """The last `rules` entry whose `from` <= revision: draw counts and pass mark are frozen
    per sheet at the revision it was drawn at."""
    applicable = [r for r in rules if r["from"] <= revision]
    if not applicable:
        raise ValueError(f"no bank rule applies to revision {revision}")
    return max(applicable, key=lambda r: r["from"])


def draw(questions: list[dict], rules: list[dict], seed: str, revision: int) -> list[str]:
    """counts = the rules entry for `revision`. Per area (sorted), rank the area's questions with
    added <= revision (retired included) by sha256(f"{seed}:{qid}").hexdigest(), and take the
    first counts[area]."""
    counts = rule_for_revision(rules, revision)["draw"]
    by_area: dict[str, list[dict]] = {}
    for q in questions:
        if q.get("added", 1) <= revision:
            by_area.setdefault(q["area"], []).append(q)
    drawn: list[str] = []
    for area in sorted(counts):
        ranked = sorted(
            by_area.get(area, []),
            key=lambda q: hashlib.sha256(f"{seed}:{q['id']}".encode()).hexdigest(),
        )
        drawn.extend(q["id"] for q in ranked[: counts[area]])
    return drawn


def read_draw(text: str) -> tuple[str, int, list[str]] | None:
    """Read a bank sheet's `draw: <seed> r<revision>` and `drawn: <ids>` lines. None if either
    is missing (a corrupted or pre-bank sheet)."""
    dm, wm = _DRAW_RE.search(text), _DRAWN_RE.search(text)
    if not dm or not wm:
        return None
    return dm.group(1), int(dm.group(2)), wm.group(1).split()


def bank_snapshot(questions: list[dict], bank: dict) -> dict:
    """The committed `bank_snapshot.json` a released bank module keeps next to its quiz.yaml
    (AUTHORING.md, "Keeping a bank honest"): every question's salt, sorted answer hashes and
    `added`, plus the bank's `revision` and `rules` at the time of the snapshot. A sweep in
    test_quizzes.py (`assert_bank_snapshot_consistent`) compares this against the live
    quiz.yaml, so a shipped question can never be silently edited, deleted, back-dated, or
    added without bumping the revision, and a past `rules` entry can never change: spec 5.6's
    "an upgrade never turns a passed module red" depends on all of that staying true."""
    return {
        "revision": bank["revision"],
        "rules": bank["rules"],
        "questions": {
            q["id"]: [q["salt"], sorted(q["answers"]), q.get("added", 1)] for q in questions
        },
    }


def grade(module_dir: Path, work_dir: Path) -> QuizResult:
    quiz_obj = load_quiz(module_dir)
    if quiz_obj.bank is None:
        return _grade_normal(quiz_obj.questions, work_dir)
    return _grade_bank(quiz_obj.questions, quiz_obj.bank, work_dir)


def _grade_normal(questions: list[dict], work_dir: Path) -> QuizResult:
    text = _sheet_text(work_dir)
    answers = parse_answers(text)
    version = sheet_version(work_dir)
    counted: list[QuestionResult] = []
    extras: list[QuestionResult] = []
    for q in questions:
        try:
            required_here = is_required_for_sheet(q, version)
        except ValueError as err:
            # A course-authoring mistake (an unquoted `since`), not a learner mistake: a kind
            # message, never a traceback (S2).
            return QuizResult([], error=f"This module's quiz.yaml has a problem: {err}")
        raw = answers.get(q["id"])
        norm = normalise(q["type"], raw)
        correct = bool(norm) and answer_hash(q["salt"], q["id"], norm) in q["answers"]
        qr = QuestionResult(
            qid=q["id"], prompt=q["prompt"], correct=correct, answered=bool(norm), see=q.get("see"),
            in_sheet=q["id"] in answers,
        )
        (counted if required_here else extras).append(qr)
    return QuizResult(counted, extras=extras, required=len(counted))


def _bank_redraw_error(work_dir: Path, message: str) -> QuizResult:
    return QuizResult([], error=f"{message}  Run:  uv run course redraw {work_dir.name}")


def _grade_bank(questions: list[dict], bank: dict, work_dir: Path) -> QuizResult:
    text = _sheet_text(work_dir)
    info = read_draw(text)
    if info is None:
        return _bank_redraw_error(work_dir, "Your sheet is missing its draw information.")
    seed, revision, drawn_sheet = info
    if revision > bank["revision"]:
        # Claims a bank state newer than the course currently has. Harmless by itself (draw()
        # would just see today's full content), but nonsensical, so it's refused rather than
        # silently accepted. A learner can still *under*-claim an older revision, same as
        # choosing their own seed (DESIGN.md, "Trust is deterrence").
        return _bank_redraw_error(
            work_dir, f"This sheet claims bank revision {revision}, newer than the course's {bank['revision']}."
        )
    try:
        rule = rule_for_revision(bank["rules"], revision)
    except ValueError:
        return _bank_redraw_error(
            work_dir, f"This sheet's bank revision ({revision}) isn't one the course knows."
        )
    by_id = {q["id"]: q for q in questions}
    # Real, reachable check: a drawn id that's no longer in the bank at all (deleted rather
    # than retired - an authoring mistake). `expected` below is built only from `by_id`, so a
    # check inside that loop could never trigger (S5): this is the only place it actually can.
    gone = [qid for qid in drawn_sheet if qid not in by_id]
    if gone:
        return _bank_redraw_error(
            work_dir,
            f"{'This question isn' if len(gone) == 1 else 'These questions aren'}'t in the bank "
            f"any more: {', '.join(gone)}.",
        )
    expected = draw(questions, bank["rules"], seed, revision)
    if drawn_sheet != expected:
        return _bank_redraw_error(work_dir, "Your drawn questions don't match your draw.")

    answers = parse_answers(text)
    results: list[QuestionResult] = []
    area_totals: dict[str, list[int]] = {}
    for qid in expected:
        q = by_id[qid]
        retired = bool(q.get("retired"))
        raw = answers.get(qid)
        norm = normalise(q["type"], raw)
        correct = retired or (bool(norm) and answer_hash(q["salt"], qid, norm) in q["answers"])
        results.append(QuestionResult(
            qid=qid, prompt=q["prompt"], correct=correct, answered=bool(norm), see=q.get("see"),
            in_sheet=qid in answers, area=q["area"],
        ))
        c, t = area_totals.setdefault(q["area"], [0, 0])
        area_totals[q["area"]][0] = c + int(correct)
        area_totals[q["area"]][1] = t + 1

    total = len(results)
    required = -(-rule["pass_percent"] * total // 100)  # ceil, integers: 0.8 * 30 is inexact
    return QuizResult(
        results, required=required,
        areas={a: (c, t) for a, (c, t) in area_totals.items()},
        pass_percent=rule["pass_percent"], feedback=bank.get("feedback", "areas"),
    )


def answer_sheet(
    title: str, slug: str, questions: list[dict], *, bank: dict | None = None,
    seed: str | None = None, revision: int | None = None, course_version: str | None = None,
) -> str:
    """The quiz.yaml a learner gets in work/<slug>/ when they start a module (or redraws a bank
    one). `course_version`, non-bank only: stamps the sheet with the release it was started at,
    so a later `since` question knows whether it's required for this learner."""
    if bank is not None:
        return _bank_answer_sheet(title, slug, questions, bank, seed, revision)
    lines = [
        f"# Quiz: {title}",
        "#",
        "# Read the lesson first:  modules/%s/lesson.md" % slug,
        "# Write each answer after the colon, then run:  uv run course check %s" % slug,
        "#",
        "#   one letter      ->  qN: b",
        "#   several letters ->  qN: a, c",
        "#   a command/word  ->  qN: git status",
        "",
    ]
    if course_version:
        lines += [f"version: {course_version}", ""]
    for q in questions:
        lines.append("")
        lines.extend(question_block(q))
    return "\n".join(lines) + "\n"


def _bank_answer_sheet(
    title: str, slug: str, questions: list[dict], bank: dict, seed: str | None, revision: int | None,
) -> str:
    rule = rule_for_revision(bank["rules"], revision)
    drawn = draw(questions, bank["rules"], seed, revision)
    required = -(-rule["pass_percent"] * len(drawn) // 100)
    by_id = {q["id"]: q for q in questions}
    lines = [
        f"# Quiz: {title}",
        f"# {len(drawn)} questions drawn for you from a bank of {len(questions)}. "
        f"Pass: {required} of {len(drawn)} ({rule['pass_percent']}%).",
        f"# Explanations unlock for questions you answer right:  uv run course explain {slug}",
        f"draw: {seed} r{revision}",
        f"drawn: {' '.join(drawn)}",
        "",
    ]
    for qid in drawn:
        lines.append("")
        lines.extend(question_block(by_id[qid]))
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
    the sheet are never changed. No sheet (module not started): nothing to do.

    Bank mode: the sheet's own frozen draw decides what's missing (in practice nothing: a draw
    never changes), never the bank's current revision."""
    path = work_dir / "quiz.yaml"
    if not path.is_file():
        return []
    text = path.read_text()
    have = parse_answers(text)
    quiz_obj = load_quiz(module_dir)
    if quiz_obj.bank is not None:
        info = read_draw(text)
        if info is None:  # no draw recorded: `redraw` is the fix, not a silent append
            return []
        seed, revision, drawn = info
        by_id = {q["id"]: q for q in quiz_obj.questions}
        missing = [by_id[qid] for qid in drawn if qid not in have and qid in by_id]
        header = "# Added in a course update: answer these too."
    else:
        missing = [q for q in quiz_obj.questions if q["id"] not in have]
        # Every missing question needs a `since` later than this sheet's record to be purely
        # optional; only say so when that's true of all of them, so a mixed batch still reads
        # as "answer these" (some of them do matter). A malformed `since` (S2) defaults to "not
        # optional": `course check`/`course upgrade` would otherwise crash here, before grade()
        # gets a chance to give its own kind error.
        try:
            optional_only = bool(missing) and all(
                not is_required_for_sheet(q, sheet_version(work_dir)) for q in missing
            )
        except ValueError:
            optional_only = False
        header = (
            "# Added in a course update: optional for your version, never required. Answer if you like."
            if optional_only else "# Added in a course update: answer these too."
        )
    if not missing:
        return []
    lines = ["", "", header]
    for q in missing:
        lines.append("")
        lines.extend(question_block(q))
    path.write_text(text.rstrip("\n") + "\n".join(lines) + "\n")
    return [q["id"] for q in missing]


# --------------------------------------------------------------------------- explanations

_EXPLAIN_NONCE_LEN = 8  # bytes


def _explain_key(salt: str, qid: str, norm: str, nonce: bytes) -> bytes:
    return hashlib.sha256(f"explain:{salt}:{qid}:{norm}:".encode() + nonce).digest()


def _keystream(key: bytes, length: int) -> bytes:
    out = bytearray()
    i = 0
    while len(out) < length:
        out += hashlib.sha256(key + i.to_bytes(4, "big")).digest()
        i += 1
    return bytes(out[:length])


def encrypt_explanation(salt: str, qid: str, norm: str, text: str) -> str:
    """Encrypt `text` so it only decrypts back out for someone who already typed the right
    (normalised) answer. Never store a plaintext explanation in the repo.

    A random nonce is mixed into the key and stored alongside the ciphertext: without it, the
    same (salt, qid, norm) always derives the same keystream, so re-encrypting an edited
    explanation (the only time a token is regenerated) would XOR away to the XOR of the two
    plaintexts, across the committed history. Token tag `v2`; `v1` (nonce-less) is dropped
    outright, since no real token has ever been authored."""
    nonce = secrets.token_bytes(_EXPLAIN_NONCE_LEN)
    key = _explain_key(salt, qid, norm, nonce)
    payload = b"OK" + text.encode()
    xored = bytes(a ^ b for a, b in zip(payload, _keystream(key, len(payload))))
    return base64.b64encode(b"v2" + nonce + xored).decode()


def _decrypt_token(token: str, salt: str, qid: str, norm: str) -> str | None:
    try:
        raw = base64.b64decode(token.encode())
    except Exception:
        return None
    if not raw.startswith(b"v2") or len(raw) < 2 + _EXPLAIN_NONCE_LEN:
        return None
    nonce = raw[2 : 2 + _EXPLAIN_NONCE_LEN]
    xored = raw[2 + _EXPLAIN_NONCE_LEN :]
    key = _explain_key(salt, qid, norm, nonce)
    payload = bytes(a ^ b for a, b in zip(xored, _keystream(key, len(xored))))
    if not payload.startswith(b"OK"):
        return None
    try:
        return payload[2:].decode()
    except UnicodeDecodeError:
        return None


def explanation(q: dict, raw_answer: object) -> str | None:
    """The explanation for `raw_answer`, only if it normalises to one of `q`'s accepted
    answers (one of `q["explain"]` decrypts). None for a wrong, empty, or unanswered question."""
    norm = normalise(q["type"], raw_answer)
    if not norm:
        return None
    for token in q.get("explain") or []:
        text = _decrypt_token(token, q["salt"], q["id"], norm)
        if text is not None:
            return text
    return None
