"""The interview track's shared data (data/interview/): open questions, design prompts and
rubrics. Required fields, unique ids, and every lesson reference pointing at a real heading."""

from __future__ import annotations

import ast
import json
import re
from collections import Counter
from pathlib import Path

import pytest

from course.config import load_curriculum
from course.testing import KEY_PATTERNS

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "interview"
SLUGS = {m.slug for m in load_curriculum(ROOT)}
# The interview-knowledge bank's areas, with its weights (240 questions): the open questions
# follow the same areas, in about the same proportions (a quarter of the bank's numbers).
AREAS = {"llm": 10, "rag": 10, "evals": 10, "agents": 9, "prod": 10, "safety": 4, "tune": 3,
         "py": 2, "git": 2}
ESTIMATES = {"tokens_per_request", "daily_cost", "peak_concurrency", "index_bytes",
             "tokens_per_second_needed"}
DESIGN_SECTIONS = ["Requirements", "Estimates", "Architecture", "Data and retrieval", "Models",
                   "Evals", "Failure modes", "Cost", "Security", "Rollout", "What I'd cut"]
# Written like a real interviewer or customer: never "the lesson", "the course", "module", or
# the course's own fake model.
JARGON = re.compile(r"\b(lesson|course|module)s?\b|\bthe fake\b", re.IGNORECASE)


def rows(name):
    text = (DATA / name).read_text(encoding="utf-8")
    assert text.endswith("\n") and "\n\n" not in text, f"{name}: one object per line, no blanks"
    return [json.loads(line) for line in text.splitlines()]


def github_anchor(heading: str) -> str:
    """How GitHub turns a Markdown heading into a link anchor (as tests/test_quizzes.py does)."""
    text = heading.strip().lower()
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def anchors(slug: str) -> set[str]:
    """The anchors of a lesson's headings, leaving out # lines inside code fences."""
    found, fence = set(), None
    for line in (ROOT / "modules" / slug / "lesson.md").read_text().splitlines():
        opened = re.match(r"^(`{3,}|~{3,})", line)
        if opened:
            if fence is None:
                fence = opened.group(1)
            elif line.strip() == fence:
                fence = None
            continue
        heading = re.match(r"^#{1,6}\s+(.+)$", line)
        if heading and fence is None:
            found.add(github_anchor(heading.group(1)))
    return found


def check_see(where: str, see) -> None:
    assert isinstance(see, list) and 1 <= len(see) <= 3, f"{where}: see is 1-3 references"
    for ref in see:
        m = re.fullmatch(r"([a-z0-9-]+)/lesson\.md#([\w-]+)", ref)
        assert m, f"{where}: {ref!r} isn't <slug>/lesson.md#<anchor>"
        slug, anchor = m.groups()
        assert slug in SLUGS, f"{where}: no module {slug!r}"
        assert anchor in anchors(slug), f"{where}: {slug}/lesson.md has no heading #{anchor}"


def words(text: str) -> int:
    return len(text.split())


# ---------------------------------------------------------------------------------------------
# open-questions.jsonl


QUESTIONS = rows("open-questions.jsonl")


def test_open_questions_have_unique_ids_numbered_by_area():
    ids = [q["id"] for q in QUESTIONS]
    assert len(ids) == len(set(ids))
    for area in AREAS:
        mine = [q["id"] for q in QUESTIONS if q["area"] == area]
        assert mine == [f"{area}-{n:02d}" for n in range(1, len(mine) + 1)], area


def test_open_questions_cover_the_banks_areas_in_its_proportions():
    assert Counter(q["area"] for q in QUESTIONS) == AREAS
    assert len(QUESTIONS) == 60


@pytest.mark.parametrize("q", QUESTIONS, ids=lambda q: q["id"])
def test_an_open_question_is_a_rubric_with_lesson_references(q):
    assert list(q) == ["id", "area", "prompt", "key_points", "follow_ups", "see"]
    assert isinstance(q["prompt"], str) and 20 <= words(q["prompt"]) <= 80
    points = q["key_points"]
    assert isinstance(points, list) and 3 <= len(points) <= 5
    assert all(isinstance(p, str) and 5 <= words(p) <= 40 for p in points)
    assert len(set(points)) == len(points)
    ups = q["follow_ups"]
    assert isinstance(ups, list) and len(ups) == 2
    assert all(isinstance(u, str) and u.strip().endswith("?") for u in ups)
    check_see(q["id"], q["see"])
    assert not JARGON.search(q["prompt"]), q["prompt"]


def test_no_two_open_questions_share_a_prompt():
    prompts = [re.sub(r"\W+", " ", q["prompt"].lower()).strip() for q in QUESTIONS]
    assert len(prompts) == len(set(prompts))


# ---------------------------------------------------------------------------------------------
# design-prompts.jsonl


PROMPTS = rows("design-prompts.jsonl")


@pytest.mark.parametrize("p", PROMPTS, ids=lambda p: p["id"])
def test_a_design_prompt_reads_like_a_customer_wrote_it(p):
    for text in [p["title"], p["prompt"], *p["constraints"], *p["follow_ups"]]:
        assert not JARGON.search(text), text


def monthly_cost(p):
    """What a prompt's numbers cost a month, by the convention in data/README.md."""
    n = p["numbers"]
    if p["id"] == "dp-03":  # an agent: step k resends the system prompt and k steps of context
        steps = n["agent_steps_per_claim"]
        tokens_in = steps * n["system_prompt_tokens"] + n["context_tokens_added_per_step"] * (
            steps * (steps + 1) // 2)
        tokens_out = steps * n["output_tokens"]
        per_day = n["claims_per_day"]
    elif p["id"] == "dp-08":  # per pull request: each case, then its judge call
        tokens_in = n["eval_cases"] * (n["system_prompt_tokens"] + n["case_tokens"]
                                       + n["judge_calls_per_case"] * n["judge_input_tokens"])
        tokens_out = n["eval_cases"] * (n["output_tokens"]
                                        + n["judge_calls_per_case"] * n["judge_output_tokens"])
        per_day = n["pull_requests_per_day"]
    else:  # a question over retrieved chunks
        tokens_in = (n["system_prompt_tokens"] + n["question_tokens"] + n.get("history_tokens", 0)
                     + n["chunks_per_request"] * n["tokens_per_chunk"])
        tokens_out = n["output_tokens"]
        per_day = n["users"] * n["requests_per_user_per_day"]
    per_request = (tokens_in * n["price_input_per_million_usd"]
                   + tokens_out * n["price_output_per_million_usd"]) / 1_000_000
    return per_request * per_day * n["days_per_month"]


def test_the_prompts_built_to_strain_run_over_their_budget():
    """data/README.md names these; the rest of the hosted RAG prompts fit."""
    by_id = {p["id"]: p for p in PROMPTS}
    expected = {"dp-01": 727.65, "dp-02": 203.62, "dp-03": 1921.50, "dp-08": 737.10,
                "dp-06": 652.05}
    for pid, cost in expected.items():
        assert monthly_cost(by_id[pid]) == pytest.approx(cost, abs=0.01), pid
    for pid in ["dp-01", "dp-02", "dp-03", "dp-08"]:
        assert monthly_cost(by_id[pid]) > by_id[pid]["numbers"]["monthly_budget_usd"], pid
    assert monthly_cost(by_id["dp-06"]) < by_id["dp-06"]["numbers"]["monthly_budget_usd"]


def test_design_prompts_have_unique_ids():
    assert [p["id"] for p in PROMPTS] == [f"dp-{n:02d}" for n in range(1, len(PROMPTS) + 1)]
    assert 8 <= len(PROMPTS) <= 12
    assert len({p["title"] for p in PROMPTS}) == len(PROMPTS)


@pytest.mark.parametrize("p", PROMPTS, ids=lambda p: p["id"])
def test_a_design_prompt_gives_the_numbers_a_design_must_address(p):
    assert list(p) == ["id", "title", "prompt", "constraints", "numbers", "must_address",
                       "follow_ups", "see"]
    assert isinstance(p["prompt"], str) and 30 <= words(p["prompt"]) <= 90
    assert isinstance(p["constraints"], list) and 3 <= len(p["constraints"]) <= 6
    numbers = p["numbers"]
    assert isinstance(numbers, dict) and len(numbers) >= 6
    for key, value in numbers.items():
        assert re.fullmatch(r"[a-z][a-z0-9_]*", key), key
        assert isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0, key
    assert "output_tokens" in numbers
    if "price_input_per_million_usd" in numbers:  # a hosted API: both prices, and a budget
        assert {"price_output_per_million_usd", "monthly_budget_usd"} <= set(numbers)
    if "monthly_budget_usd" in numbers:  # a month is 30 days, written out so nobody guesses
        assert numbers.get("days_per_month") == 30
    must = p["must_address"]
    assert must and set(must) <= ESTIMATES and len(set(must)) == len(must)
    if "index_bytes" in must:
        assert {"corpus_chunks", "embedding_dimensions"} <= set(numbers)
    if "daily_cost" in must:
        assert "price_input_per_million_usd" in numbers
    assert len(p["follow_ups"]) == 2 and all(u.endswith("?") for u in p["follow_ups"])
    check_see(p["id"], p["see"])


# ---------------------------------------------------------------------------------------------
# rubrics.json


RUBRICS = json.loads((DATA / "rubrics.json").read_text(encoding="utf-8"))


def test_every_rubric_scores_1_to_4():
    assert set(RUBRICS) == {"description", "version", "rubrics"}
    assert set(RUBRICS["rubrics"]) == {"answer", "recruiter", "design", "deep_dive", "behavioural"}
    for name, rubric in RUBRICS["rubrics"].items():
        assert isinstance(rubric["use"], str) and rubric["use"], name
        assert list(rubric["scale"]) == ["1", "2", "3", "4"], name
        assert all(isinstance(v, str) and v for v in rubric["scale"].values()), name


def test_the_design_rubric_has_the_design_docs_sections_in_order():
    design = RUBRICS["rubrics"]["design"]
    assert [s["name"] for s in design["sections"]] == DESIGN_SECTIONS
    assert all(s["looks_for"] and all(isinstance(x, str) for x in s["looks_for"])
               for s in design["sections"])
    assert len(design["fallback_follow_ups"]) == 3


def test_the_interviewer_uses_the_same_design_sections():
    """interviewer.py can't import anything of the course's, so it keeps its own copy."""
    tree = ast.parse((ROOT / "tests" / "interviewer_base" / "interviewer.py").read_text())
    found = [ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign)
             and [getattr(t, "id", None) for t in node.targets] == ["DESIGN_SECTIONS"]]
    assert found == [DESIGN_SECTIONS]


# ---------------------------------------------------------------------------------------------
# All of it


def test_no_keys_or_personal_data_in_the_interview_data():
    for path in sorted(DATA.iterdir()):
        text = path.read_text(encoding="utf-8")
        for what, pattern in KEY_PATTERNS:
            assert not pattern.search(text), f"{path.name} holds what looks like {what}"
        assert not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text), f"{path.name}: an email address"
    assert sorted(p.name for p in DATA.iterdir()) == [
        "design-prompts.jsonl", "open-questions.jsonl", "rubrics.json"]
