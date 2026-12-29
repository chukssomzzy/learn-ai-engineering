"""Static checks on every real module: quizzes are well-formed and answerable,
and every lesson link points at a heading that exists."""

from __future__ import annotations

import hashlib
import itertools
import json
import re
import tomllib
from pathlib import Path

import pytest

from course import quiz
from course.config import load_curriculum

ROOT = Path(__file__).resolve().parents[1]
MODULES = [m.slug for m in load_curriculum(ROOT)]
# A bank module is authored across several stacked PRs (section 6) before its curriculum.toml
# entry lands, so the hash, explanation and well-formedness checks also sweep any
# modules/*/quiz.yaml folder that isn't registered yet. Today every folder is registered, so
# this adds nothing; MODULES (registered only) still gates the full-module checks (lesson.md,
# hints.md, tests/) that an in-progress bank PR may not have yet.
MODULES_ALL = list(dict.fromkeys(
    MODULES + sorted(p.name for p in (ROOT / "modules").iterdir() if (p / "quiz.yaml").is_file())
))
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


def assert_bank_well_formed(bank: dict, questions: list[dict], *, check_draws: bool = True) -> None:
    """Shared by the real-module sweep below and tests/test_quiz_bank.py's fixture."""
    latest = quiz.rule_for_revision(bank["rules"], bank["revision"])
    by_area: dict[str, list[dict]] = {}
    for q in questions:
        assert q.get("area") in latest["draw"], f"{q['id']}: area {q.get('area')!r} isn't drawn by the latest rule"
        assert q.get("added", 1) <= bank["revision"], f"{q['id']}: added {q['added']} is after the bank's own revision"
        assert q.get("explain") and len(q["explain"]) == len(q["answers"]), (
            f"{q['id']}: explain must have one entry per accepted answer"
        )
        by_area.setdefault(q["area"], []).append(q)
    if check_draws:
        for area, n in latest["draw"].items():
            live = sum(1 for q in by_area.get(area, []) if not q.get("retired"))
            assert live >= n, f"area {area!r} has only {live} live questions but draws {n}"
    froms = [r["from"] for r in bank["rules"]]
    assert froms == sorted(froms) and len(froms) == len(set(froms)), "bank.rules.from must be strictly increasing"


def assert_rules_append_only(prior: list[dict], current: list[dict]) -> None:
    """A committed snapshot of a bank's past `rules` entries never changes underneath a sheet
    drawn against them; new entries only ever append (5.2: draw counts and the pass mark are
    frozen per sheet)."""
    assert current[: len(prior)] == prior, "bank.rules entries must never be edited, only appended to"


def assert_bank_snapshot_consistent(snapshot: dict, bank: dict, questions: list[dict]) -> None:
    """Compares a released bank's committed `bank_snapshot.json` (quiz.bank_snapshot(), updated
    only once a revision is final - AUTHORING.md, "Keeping a bank honest") against its live
    quiz.yaml. Enforces "an upgrade never turns a passed module red" (S3): a shipped question
    can be retired, but never edited, deleted, back-dated/forward-dated, or added below the
    snapshot's revision, and a past `rules` entry can never change."""
    assert_rules_append_only(snapshot["rules"], bank["rules"])
    assert bank["revision"] >= snapshot["revision"], (
        f"bank.revision went from {snapshot['revision']} to {bank['revision']}: it can only grow"
    )
    for r in bank["rules"][len(snapshot["rules"]) :]:
        # rule_for_revision() picks the *highest* applicable `from` <= a sheet's own revision:
        # an appended rule with `from` at or below the snapshot's revision could outrank the
        # rule an already-shipped sheet was actually drawn under, changing its pass mark/draw
        # counts after the fact - exactly what freezing rules per sheet is supposed to prevent.
        assert r["from"] > snapshot["revision"], (
            f"a new rules entry has from={r['from']}, at or before the snapshot's revision "
            f"{snapshot['revision']}: it could re-govern an already-shipped sheet"
        )
    by_id = {q["id"]: q for q in questions}
    for qid, (salt, answers, added) in snapshot["questions"].items():
        assert qid in by_id, f"{qid}: a bank question was deleted"
        q = by_id[qid]
        current_added = q.get("added", 1)
        if current_added != added:
            kind = "back-dated" if current_added < added else "changed"
            raise AssertionError(f"{qid}: added was {kind} ({added} -> {current_added})")
        assert q["salt"] == salt and sorted(q["answers"]) == answers, f"{qid}: a bank question was edited"
    for q in questions:
        if q["id"] not in snapshot["questions"]:
            assert q.get("added", 1) > snapshot["revision"], (
                f"{q['id']}: added without bumping the bank's revision past {snapshot['revision']}"
            )


@pytest.mark.parametrize("slug", MODULES)
def test_module_has_required_files(slug):
    d = ROOT / "modules" / slug
    for name in ("lesson.md", "quiz.yaml", "hints.md"):
        assert (d / name).is_file(), f"modules/{slug}/{name} is missing"
    assert list((d / "tests").glob("test_*.py")), f"modules/{slug}/tests has no test files"


@pytest.mark.parametrize("slug", MODULES_ALL)
def test_quiz_is_well_formed(slug):
    quiz_obj = quiz.load_quiz(ROOT / "modules" / slug)
    questions = quiz_obj.questions
    assert questions, "a module needs at least one quiz question"
    ids = [q["id"] for q in questions]
    assert len(ids) == len(set(ids)), "question ids must be unique"
    for q in questions:
        assert q.get("salt"), f"{q['id']} has no salt"
        assert q.get("answers"), f"{q['id']} has no answer hashes"
        if q["type"] in ("choice", "multi"):
            assert len(q.get("options") or {}) >= 2, f"{q['id']} needs options"
        since = q.get("since")
        if since is not None:
            # S2: an unquoted `since: 1.1` is a YAML float, not a string, and crashes
            # parse_version with a TypeError instead of the kind message it deserves.
            assert isinstance(since, str) and re.fullmatch(r"\d+(\.\d+)*", since), (
                f"{q['id']}: since must be a quoted version like \"1.1.0\" (got {since!r})"
            )
    if quiz_obj.bank is not None:
        # "each area meets its draw" only binds a module that's live (registered): a bank
        # authored across stacked PRs a-c is allowed to be short of its full draw until PR d.
        assert_bank_well_formed(quiz_obj.bank, questions, check_draws=slug in MODULES)
        # A released (registered) bank must have a committed snapshot to check against (S3); a
        # bank still being drafted across stacked PRs doesn't have one yet.
        snapshot_path = ROOT / "modules" / slug / "bank_snapshot.json"
        if slug in MODULES:
            assert snapshot_path.is_file(), f"{slug}: a registered bank module needs a committed bank_snapshot.json"
        if snapshot_path.is_file():
            snapshot = json.loads(snapshot_path.read_text())
            assert_bank_snapshot_consistent(snapshot, quiz_obj.bank, questions)


@pytest.mark.parametrize("slug", MODULES_ALL)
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
@pytest.mark.parametrize("slug", MODULES_ALL)
def test_local_answer_key_matches(slug):
    keys = tomllib.loads(LOCAL_KEYS.read_text()).get(slug, {})
    for q in quiz.load_questions(ROOT / "modules" / slug):
        assert q["id"] in keys, f"answers.local.toml has no [{slug}] {q['id']}"
        decrypted = False
        for answer in keys[q["id"]]:
            norm = quiz.normalise(q["type"], answer)
            h = quiz.answer_hash(q["salt"], q["id"], norm)
            assert h in q["answers"], f"{slug} {q['id']}: {answer!r} doesn't match a stored hash"
            if quiz.explanation(q, answer) is not None:
                decrypted = True
        if q.get("explain"):
            assert decrypted, f"{slug} {q['id']}: no local answer decrypts its explain token"


def _sheet_value(answer: object) -> str:
    """A `q1: answer` line's value, from an answers.local.toml entry: a `multi` answer may be
    stored as a list there (quiz.normalise accepts either); the sheet format is a comma-joined
    string, same as question_block's own documented example ("several letters -> qN: a, c")."""
    return ", ".join(str(a) for a in answer) if isinstance(answer, list) else str(answer)


@pytest.mark.skipif(not LOCAL_KEYS.exists(), reason="needs plaintext answers, authors' machines only")
@pytest.mark.parametrize("slug", MODULES)
def test_grade_passes_all_correct_and_fails_one_wrong(slug, tmp_path):
    """Spec 5.6's real sweep, on every registered module: grade() on a sheet built from
    answers.local.toml's accepted answers passes, and fails the moment one is wrong. Skipped
    without local keys, same as today's other authors'-machines-only checks; a bank module
    draws its own sheet (tested in test_quiz_bank.py), so it's out of scope here."""
    if quiz.load_quiz(ROOT / "modules" / slug).bank is not None:
        pytest.skip(f"{slug}: a bank quiz draws its own sheet, not a plain answer sheet")
    keys = tomllib.loads(LOCAL_KEYS.read_text()).get(slug, {})
    questions = quiz.load_questions(ROOT / "modules" / slug)
    lines = []
    for q in questions:
        answer = next(iter(keys.get(q["id"], [])), None)
        assert answer is not None, f"answers.local.toml has no [{slug}] {q['id']}"
        lines.append(f"{q['id']}: {_sheet_value(answer)}")
    work_dir = tmp_path / "work" / slug
    work_dir.mkdir(parents=True)
    (work_dir / "quiz.yaml").write_text("\n".join(lines) + "\n")
    result = quiz.grade(ROOT / "modules" / slug, work_dir)
    assert result.passed, f"{slug}: an all-correct sheet should pass ({result.error})"

    lines[0] = f"{questions[0]['id']}: definitely-not-the-right-answer-zzz"
    (work_dir / "quiz.yaml").write_text("\n".join(lines) + "\n")
    result = quiz.grade(ROOT / "modules" / slug, work_dir)
    assert not result.passed, f"{slug}: one wrong answer should fail"


# Hashes of answer_sheet(title, slug, load_questions(module_dir)) - no bank, no `since` - for
# every registered module, so this test never skips (unlike the gated checks above) and
# catches a regression even without answers.local.toml. Generated once, from main's quiz.py
# (git show main:src/course/quiz.py), against this branch's unchanged modules/*/quiz.yaml:
#
#   spec = importlib.util.spec_from_file_location("quiz_main", "/tmp/quiz_main.py")  # main's quiz.py
#   quiz_main = importlib.util.module_from_spec(spec); sys.modules["quiz_main"] = quiz_main
#   spec.loader.exec_module(quiz_main)
#   for m in load_curriculum(ROOT):
#       sheet = quiz_main.answer_sheet(m.title, m.slug, quiz_main.load_questions(ROOT / "modules" / m.slug))
#       baseline[m.slug] = hashlib.sha256(sheet.encode()).hexdigest()
ANSWER_SHEET_BASELINE = {
    'docker': '77eb05bd2cc28f5c9887cc0d03bbeaba30825fd5719025b8f853bcf908ee120a',
    'docker-compose': '7c29cb929cd9a70903dc7c4f3c9180f6a12d23ff7f7652b4ea503244b3759344',
    'git-bisect': 'c96ebd4fdaf8f8c98477c0248884cedb6d5d16226ef631d27e18f616d13e3acf',
    'git-branches': '4564c7d02a431dab93e75f66e963dfe392a8f8b32ebc18c24299065499fb6e36',
    'git-capstone': '6b69d33cf53cdc2ce2cffe70132d9fbd5ff2bfdef921b7f4f871476d96e95df8',
    'git-commits': 'e8f61ff2589750396372e6442cd9b0adb290f3e96c8560f766afe40ebe6e223e',
    'git-conflicts': '55d7f88e586f539a8f39c9f58e519977da9e9fccecf505efc1386aa813f0493e',
    'git-pull-requests': 'f2998044565acba4bc049e518dcbeb787fbe30e21cd40e429df14a20de9f8a73',
    'git-rebase': '76639234dc4dd24c55dbfae139b21e42f2b66cf0755511336669bb5571469032',
    'git-releases': '885bb11eb53dbeba5cdd503590a3cd53c877aff2159e6d5b5424e7061b35a1fd',
    'git-remotes': '61244cb28d2da9ab0a4453491493223e8b3072741062cd9cb1c5f475311db856',
    'git-undo': '39e91a0b6562403f65a207a621b39483f9582ae76c4ac1f7c151337a82622779',
    'llm-agent-frameworks': '82afe771d72b874cc15b96aa41d5b4db58ccfe2b06a3225e216f42496da9063c',
    'llm-agents': 'b06ada79370f7d33c94b54fed2968d4c7508af654a35dcc1975495023eee2078',
    'llm-api': '910c5a95fbe8c8feb5be7917ed4f780da2f2603fff166c61eedb748b14ae4d5e',
    'llm-basics': '6d6b91dd8662e1e6d12199f985407b9f0190c59bca2751fea33bbea3c1899d80',
    'llm-capstone': '75ab4a7c2da638238f4758765eff3724c8283015740e26b2229c667b40d0f1c9',
    'llm-context': 'ed92723295eb53df1bb7293b05d732ff7fcac7711afddeb2ad289a35922c3cf4',
    'llm-deployment': '6a5a95eed66d1648de1fdf4ea53a386184796b86894198f9d919888c60f4cbaf',
    'llm-embeddings': '3659a5373cb0e91e85ecabbb2cb19fdde7ab3432fee4b8723b9340ca5a668d6a',
    'llm-evals': '9dab8bf4ffea68980c7eb7e526db2c7fb2ceb1b966605a5eedfa4ce9f44bf837',
    'llm-finetune': '69c0b7ea773e9fc0889e566700ed7983fad93711b7a15d66a9db4937dcad3672',
    'llm-finetune-data': 'cbcc5dbe9db7f570f80ab54a7d9fb59147b82fc8a415342595bc4d4ff74fcb3d',
    'llm-first-call': '782e3e06d65d5b114c45f7240e4ed51427fbf2648c28764e9ff2a3e2283a3907',
    'llm-judges': '6f5d46520a3ec26913500523fac1815d09b5687d1c5fe16afe5a4712083c1bbf',
    'llm-mcp': '1cc01ad1f08822e9bb2352cbef90c8140655409c5de3c8bb38b3ad9db55b4076',
    'llm-model-serving': '1f9954eed5a55d908b7abcfc1c278266d83d0ba75774be426babf9196bbb9fb0',
    'llm-multimodal': '3df3c2683266a4b4af641f3c3faeb2a3adaa3eed2489d6cd5b0e6222ae92ed54',
    'llm-observability': '19a1f751c33910de79232cbf0419138b9c478c8a187bdea8a007efe92f96f760',
    'llm-open-models': '631cc9a6e1fcebac0a4d6f4e043d5f71095d123b293001cf85b04e53453d78ec',
    'llm-prompting': '1d61d523f92c59ffecc0cee15aa0e896ac6e5b87c0b686a5ba868e5b50af5083',
    'llm-rag': '3dc09ae00ddb1c1e5a6468f04a52ee5bdc5bfb9b64893e21241bf53e0b479428',
    'llm-reliability': '4aa047f2e9034929639fbe8ec09c5922051c8668bb9dbac536ee90c4f0939a53',
    'llm-retrieval-tuning': '632ea2d591a8515cb582142d985519be3ee0f91c9c1b3c33ca0d8ea0b56b527a',
    'llm-safety': '7f68dc582a27c9c205ba40c8fe394d79f6e1db98c33dffca3e020bc3c6fc918b',
    'llm-structured-output': '7019491a16dd95ba43cda26e2259a54c08c262275f47ee62e9cdb8ea1b13a9fc',
    'llm-tool-calling': 'b7138fcff872a04faef0851922d025e711fd97daff4e3ef6861552a30001dc24',
    'llm-training-basics': '464818be244a83d3f308a596065e3fc877d21ac10539b1828227bd7f7d63eaa7',
    'llm-vector-db': '3ece7152c3e84cfd1440f106cf4fac3eef2b62faec5c3e35549ddfa7fe4a2212',
    'python-async': 'bf7df4a44a2234f30248bc36bb84c4b45c5215ffd7521611ed72545d3957b4fa',
    'python-capstone': '026005dc724f9fca2428fa39c8812588f31d6e3719fa5345ab63148c4e6c582e',
    'python-classes': '2fe39c6d2cc6ae23ed86cf62ca0379dfc2942588d223917c5df782373d7dc333',
    'python-dicts': '4c2dfee392b1db3bd265db827a990985059b19055a8720e07d713878ff78273d',
    'python-errors': 'c137721409157bb5a69f66e58edbabfd56d1134d782b0d82b78a7364432d5267',
    'python-files': '0e9e290e38862e483a6692ded825fd92d2be8a0510bce83576300ad1f8fa99d4',
    'python-functions': '35312fa24006a47e61d65a49ee44e8bace5f345ef92e90c24237e2eb88d660a1',
    'python-http': '5063df34b7107e51622324b6b194bf3b246e3f3834e5e10a4c5f8a8fbe9ba5ac',
    'python-lists': '866af06e530514f239842aa69df1cb3609c751a1b7331397e3a0d35086d6f299',
    'python-packages': '3d2ffe2bff87c1b19231302e5eb02c1b02430f3eade8d5cfbc4e4fdd1d8d8268',
    'python-pydantic': 'b1f7b38abd28da64885f7117056013fbdcf1801904475f848ec07566166c8afa',
    'python-sql': 'ea71e975b556f82dfd6db78a096ea23dfe267632df6c42c95dcd433d9f4b7d80',
    'python-testing': 'ef868145cfd1cd3ac9a251afaed2e64fe4027210399e5feee3cac7e1f1b63867',
    'python-text': 'f8f0a37d3974f5c3f903d9ca79142626b72f3a50bd3422d8a46c0914b2328fbb',
    'workspace': 'f8e9bc8ed52c53cac4fbef691e184251117db7d8c584350c22571e6731abc2ec',
}


@pytest.mark.parametrize("slug", sorted(ANSWER_SHEET_BASELINE))
def test_answer_sheet_text_is_unchanged_for_a_plain_quiz(slug):
    """Never skips (unlike test_grade_passes_all_correct_and_fails_one_wrong above): every
    module in the baseline's answer_sheet(title, slug, questions) - no bank, no `since` - must
    still produce exactly the text main's quiz.py wrote (P4). Parametrized on the baseline's
    own keys, not MODULES: a module registered *after* the baseline was generated has nothing
    to compare against yet, and must not KeyError here - regenerate the baseline (see the
    comment above) and add it instead. Editing an existing module's quiz.yaml (e.g. decision
    4's `since` additions) means regenerating that slug's hash the same way."""
    module = next(m for m in load_curriculum(ROOT) if m.slug == slug)
    questions = quiz.load_questions(ROOT / "modules" / slug)
    sheet = quiz.answer_sheet(module.title, module.slug, questions)
    h = hashlib.sha256(sheet.encode()).hexdigest()
    assert h == ANSWER_SHEET_BASELINE[slug], f"{slug}: answer_sheet() text changed from main's"


def _multi_share(questions: list[dict]) -> float:
    return sum(1 for q in questions if q["type"] == "multi") / len(questions)


def _right_answer_longest_share(questions: list[dict], keys: dict[str, list[str]]) -> float:
    """A build-time, plaintext-only check (rubric item 4, AUTHORING.md): the right option
    shouldn't usually be the longest, or "pick the longest" becomes a winning strategy.
    Choice questions only: a `multi` question has several right options, so "the longest"
    doesn't single one out. `keys`: the answers.local.toml shape, {qid: [accepted answers]}."""
    choices = [q for q in questions if q["type"] == "choice"]
    if not choices:
        return 0.0
    longest = 0
    for q in choices:
        answer = next(iter(keys.get(q["id"], [])), None)
        if answer is None:
            continue
        letter = quiz.normalise(q["type"], answer)
        text = q["options"].get(letter, "")
        if text and len(text) == max(len(v) for v in q["options"].values()):
            longest += 1
    return longest / len(choices)


def assert_bank_statistics_healthy(questions: list[dict], keys: dict[str, list[str]]) -> None:
    """The actual thresholds (rubric item 4, AUTHORING.md): `multi` questions are 35-40% of
    the bank, and the right option isn't the longest more than ~25% of the time. Called by
    both the production sweep below and test_quiz_bank.py's fixture test (P7), so the code
    that gates a real bank is the code that's tested, not a second copy of the numbers."""
    multi_share = _multi_share(questions)
    assert 0.35 <= multi_share <= 0.40, f"multi questions are {multi_share:.0%} of the bank"
    longest_share = _right_answer_longest_share(questions, keys)
    assert longest_share <= 0.25, f"the right answer is the longest too often ({longest_share:.0%})"


@pytest.mark.skipif(not LOCAL_KEYS.exists(), reason="needs plaintext answers, authors' machines only")
def test_bank_statistics_are_healthy():
    """A build-time, plaintext-only check on any real bank (rubric item 4, AUTHORING.md). A
    no-op today: no bank module exists yet."""
    keys_all = tomllib.loads(LOCAL_KEYS.read_text())
    for slug in MODULES_ALL:
        quiz_obj = quiz.load_quiz(ROOT / "modules" / slug)
        if quiz_obj.bank is None or not quiz_obj.questions:
            continue
        try:
            assert_bank_statistics_healthy(quiz_obj.questions, keys_all.get(slug, {}))
        except AssertionError as err:
            raise AssertionError(f"{slug}: {err}") from err


@pytest.mark.parametrize("slug", MODULES)
def test_lesson_links_point_at_real_headings(slug):
    """A normal quiz's `see` tests only its own lesson (AUTHORING.md). A bank quiz may point at
    any module's lesson, written as `<slug>/lesson.md#anchor`."""
    quiz_obj = quiz.load_quiz(ROOT / "modules" / slug)
    d = ROOT / "modules" / slug
    known = anchors(d / "lesson.md")
    sources = [d / "quiz.yaml", *(d / "tests").glob("*.py")]
    for src in sources:
        for prefix, anchor in re.findall(r"([\w-]+/)?lesson\.md#([\w\-]+)", src.read_text()):
            if not prefix:
                assert anchor in known, f"{src.relative_to(ROOT)} links to lesson.md#{anchor}, which doesn't exist"
                continue
            assert quiz_obj.bank is not None, (
                f"{src.relative_to(ROOT)} links to {prefix}lesson.md#{anchor}, a cross-module see, "
                "which only a question-bank quiz may use"
            )
            other_known = anchors(ROOT / "modules" / prefix.rstrip("/") / "lesson.md")
            assert anchor in other_known, (
                f"{src.relative_to(ROOT)} links to {prefix}lesson.md#{anchor}, which doesn't exist"
            )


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


def _write_quiz(module_dir: Path, questions: list[dict]) -> None:
    import yaml

    module_dir.mkdir(parents=True, exist_ok=True)
    (module_dir / "quiz.yaml").write_text(yaml.safe_dump({"questions": questions}))


def _two_question_quiz() -> list[dict]:
    return [
        {"id": "q1", "type": "choice", "prompt": "a?", "options": {"a": "x", "b": "y"}, "salt": "s1",
         "answers": [quiz.answer_hash("s1", "q1", "a")]},
        {"id": "q2", "type": "choice", "prompt": "b?", "options": {"a": "x", "b": "y"}, "salt": "s2",
         "answers": [quiz.answer_hash("s2", "q2", "b")]},
    ]


def test_normal_quiz_requires_every_answer_correct(tmp_path: Path):
    """Pins today's rule, independent of answers.local.toml (which isn't on this machine):
    a normal quiz without `since` passes only when every question is right."""
    module_dir, work_dir = tmp_path / "modules" / "m", tmp_path / "work" / "m"
    _write_quiz(module_dir, _two_question_quiz())
    work_dir.mkdir(parents=True)

    (work_dir / "quiz.yaml").write_text("q1: a\nq2: b\n")
    result = quiz.grade(module_dir, work_dir)
    assert result.passed and result.required == 2 and not result.extras

    (work_dir / "quiz.yaml").write_text("q1: a\nq2: wrong\n")
    assert not quiz.grade(module_dir, work_dir).passed


def test_since_question_is_optional_on_a_sheet_that_predates_it(tmp_path: Path):
    """A learner who started before a `since` release stays green without answering it; a
    learner who started at or after that release must answer it, exactly like any other
    question."""
    module_dir, work_dir = tmp_path / "modules" / "m", tmp_path / "work" / "m"
    questions = _two_question_quiz()
    questions.append({
        "id": "q3", "type": "choice", "prompt": "new?", "options": {"a": "x", "b": "y"}, "salt": "s3",
        "answers": [quiz.answer_hash("s3", "q3", "b")], "since": "1.1.0",
    })
    _write_quiz(module_dir, questions)
    work_dir.mkdir(parents=True)

    # No version stamp at all (every sheet written before this feature): before every `since`.
    (work_dir / "quiz.yaml").write_text("q1: a\nq2: b\n")
    result = quiz.grade(module_dir, work_dir)
    assert result.passed and result.required == 2
    assert [e.qid for e in result.extras] == ["q3"]

    # Stamped at a version before the release: still optional.
    (work_dir / "quiz.yaml").write_text("version: v1.0.0\nq1: a\nq2: b\n")
    assert quiz.grade(module_dir, work_dir).passed

    # Stamped at or after the release: now required, like any other question.
    (work_dir / "quiz.yaml").write_text("version: v1.1.0\nq1: a\nq2: b\n")
    result = quiz.grade(module_dir, work_dir)
    assert not result.passed and result.required == 3
    (work_dir / "quiz.yaml").write_text("version: v1.1.0\nq1: a\nq2: b\nq3: b\n")
    assert quiz.grade(module_dir, work_dir).passed


def test_an_unreleased_or_non_numeric_stamp_is_newer_than_every_since(tmp_path: Path):
    """P8: a stamp that isn't a release number (course.toml's "unreleased", a contributor
    running from main, or anything stray) must be treated as newer than every `since`, so the
    question is required - not permanently optional because there's no release number yet.
    Only a missing stamp (None: no `version:` line at all) is "before every since"."""
    module_dir, work_dir = tmp_path / "modules" / "m", tmp_path / "work" / "m"
    questions = _two_question_quiz() + [{
        "id": "q3", "type": "choice", "prompt": "new?", "options": {"a": "x", "b": "y"}, "salt": "s3",
        "answers": [quiz.answer_hash("s3", "q3", "b")], "since": "1.1.0",
    }]
    _write_quiz(module_dir, questions)
    work_dir.mkdir(parents=True)

    for stamp in ("unreleased", "local", "garbage"):
        (work_dir / "quiz.yaml").write_text(f"version: {stamp}\nq1: a\nq2: b\n")
        result = quiz.grade(module_dir, work_dir)
        assert not result.passed and result.required == 3, f"stamp {stamp!r} should require q3"

    (work_dir / "quiz.yaml").write_text("q1: a\nq2: b\n")  # no stamp at all: still optional
    result = quiz.grade(module_dir, work_dir)
    assert result.passed and result.required == 2


def test_an_unquoted_since_is_a_kind_error_not_a_traceback(tmp_path: Path):
    """S2: `since: 1.1` (unquoted in YAML) parses as the float 1.1, not a string. Caught at
    grading time with a QuizResult.error, never an uncaught TypeError."""
    module_dir, work_dir = tmp_path / "modules" / "m", tmp_path / "work" / "m"
    questions = _two_question_quiz()
    questions[1]["since"] = 1.1  # as if authored `since: 1.1` with no quotes
    _write_quiz(module_dir, questions)
    work_dir.mkdir(parents=True)
    (work_dir / "quiz.yaml").write_text("q1: a\nq2: b\n")

    result = quiz.grade(module_dir, work_dir)
    assert result.error and "since" in result.error


def test_add_missing_questions_keeps_a_since_extra_optional(tmp_path: Path):
    """The interaction with `add_missing_questions` and `course upgrade`: a question added
    after a learner started, with a `since` later than their sheet, never blocks their pass."""
    module_dir, work_dir = tmp_path / "modules" / "m", tmp_path / "work" / "m"
    work_dir.mkdir(parents=True)
    _write_quiz(module_dir, _two_question_quiz())
    (work_dir / "quiz.yaml").write_text("version: v1.0.0\nq1: a\nq2: b\n")
    assert quiz.grade(module_dir, work_dir).passed

    # The course adds a since-tagged question in an update (simulating `course upgrade`).
    with_since = _two_question_quiz() + [{
        "id": "q3", "type": "choice", "prompt": "new?", "options": {"a": "x", "b": "y"}, "salt": "s3",
        "answers": [quiz.answer_hash("s3", "q3", "b")], "since": "1.1.0",
    }]
    _write_quiz(module_dir, with_since)
    added = quiz.add_missing_questions(module_dir, work_dir)
    assert added == ["q3"]

    result = quiz.grade(module_dir, work_dir)
    assert result.passed, "a learner who already passed must stay green after the upgrade"
    assert [e.qid for e in result.extras] == ["q3"]
