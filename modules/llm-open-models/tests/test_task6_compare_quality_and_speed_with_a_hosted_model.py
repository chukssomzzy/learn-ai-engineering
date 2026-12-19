"""Compare quality and speed with a hosted model"""

OPTIONAL = True

import json  # noqa: E402
import tempfile  # noqa: E402
from pathlib import Path  # noqa: E402

from _checks import (  # noqa: E402
    HOSTED, MODELS, SLUG, TASK6, committed_json, get_function, model, run_with, script, solution,
)

from course.testing import fail  # noqa: E402

RUN_IT = f"uv run python work/{SLUG}/golocal.py hosted"


def hosted_expected():
    """The fraction of the fake hosted model's answers that are right: (valid, right) out of 10."""
    from _checks import questions

    qs, _ = questions()
    rules = script()["rules"]
    valid = right = 0
    for q in qs:
        rule = next(r for r in rules if r["when"].get("model") == HOSTED
                    and r["when"].get("last_user") == q["question"])
        answer = json.loads(rule["reply"]["text"])
        valid += 1
        right += answer["lesson"] == q["lesson"]
    return valid / 10, right / 10


def test_compare_hosted_on_the_fake():
    """compare_hosted() measures a hosted model and adds it to the results under "hosted\""""
    s = solution()
    compare_hosted = get_function(s, "compare_hosted")
    earlier = {"questions": ["q001"], "models": [{"name": name} for name in MODELS]}
    with tempfile.TemporaryDirectory() as folder, model() as (llm, client):
        path = Path(folder) / "results.json"
        path.write_text(json.dumps(earlier))
        run = run_with(llm, f"compare_hosted(client, {HOSTED!r}, path=...)", compare_hosted,
                       client, HOSTED, path=path)
        data = json.loads(path.read_text())
    row = run.value
    if not isinstance(row, dict):
        fail(f"compare_hosted() gave back {row!r}, but it should give back the hosted model's "
             "dictionary.", see=TASK6)
    missing = [k for k in ("name", "tokens_per_second", "valid_json", "lesson_accuracy")
               if k not in row]
    if missing:
        fail(f"compare_hosted()'s dictionary has no {', '.join(missing)}: it holds the name, "
             "tokens_per_second(), and quality()'s two fractions.", see=TASK6)
    if row["name"] != HOSTED:
        fail(f"compare_hosted()'s dictionary names {row['name']!r}, not the model it was given.",
             see=TASK6)
    valid, right = hosted_expected()
    if abs(row["valid_json"] - valid) > 1e-9 or abs(row["lesson_accuracy"] - right) > 1e-9:
        fail(f"compare_hosted() scored the hosted model {row['valid_json']} valid and "
             f"{row['lesson_accuracy']} right, but quality() on it gives {valid} and {right}. "
             "Use quality(client, model, questions, examples) with the same questions as "
             "compare().", see=TASK6)
    if data.get("models") != earlier["models"]:
        fail("compare_hosted() should keep what the results file already holds: read it first, "
             "add \"hosted\", and write it all back.", see=TASK6)
    if data.get("hosted") != row:
        fail("compare_hosted() should write its dictionary into the results file, under "
             "\"hosted\".", see=TASK6)


def test_hosted_results_are_committed():
    """results.json, committed, holds a real hosted model's numbers next to SmolLM2's"""
    rel = f"work/{SLUG}/results.json"
    data = committed_json(rel)
    hosted = data.get("hosted") if isinstance(data, dict) else None
    if not isinstance(hosted, dict):
        fail(f"The committed {rel} has no \"hosted\" model yet. Put your provider's settings in "
             f"the course folder's .env as LLM_HOSTED_BASE_URL, LLM_HOSTED_API_KEY and "
             f"LLM_HOSTED_MODEL, run `{RUN_IT}`, and commit {rel}.", see=TASK6)
    name = str(hosted.get("name") or "")
    if name.startswith(("course-", "smollm2")):
        fail(f"The hosted model in the committed {rel} is {name}, not a hosted one. Set "
             f"LLM_HOSTED_MODEL to your provider's model (like gemini-3.5-flash-lite), run "
             f"`{RUN_IT}`, and commit {rel}.", see=TASK6)
    for key in ("valid_json", "lesson_accuracy"):
        value = hosted.get(key)
        if not isinstance(value, (int, float)) or not 0 <= value <= 1:
            fail(f"The hosted model's {key} in the committed {rel} is {value!r}: it should be a "
                 f"fraction from 0 to 1, as compare_hosted() writes it. Run `{RUN_IT}` again.",
                 see=TASK6)
    names = [row.get("name") for row in data.get("models") or [] if isinstance(row, dict)]
    if names != MODELS:
        fail(f"The committed {rel} lost the SmolLM2 rows from Task 5. compare_hosted() should "
             f"keep them: run `uv run course live {SLUG}` again, then `{RUN_IT}`, and commit.",
             see=TASK6)
