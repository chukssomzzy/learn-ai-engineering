"""Run it on a real model"""

import json
from datetime import datetime, timedelta

from _checks import ENV, TASK6

from course.testing import (
    expect_env_not_tracked, expect_live_run, expect_no_keys_committed, fail, fake_model_names, git,
)

SLUG = "llm-safety"
RESULTS = f"work/{SLUG}/live_results.json"
LIVE_ATTACKS = ["chunk-canary-1", "chunk-image-1", "user-canary-1", "tool-email-1"]
AGAIN = ("Run `uv run course live llm-safety` again, then commit both live_run.json and "
         "live_results.json.")


def when(text):
    try:
        moment = datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo else None


def committed_results():
    try:
        text = git("show", f"HEAD:{RESULTS}")
    except Exception:  # noqa: BLE001 - not committed yet
        fail(f"There's no committed {RESULTS} yet. `uv run course live llm-safety` runs "
             "`guard.py live`, which writes it next to live_run.json. Commit both: "
             f"git add work/{SLUG}/live_run.json work/{SLUG}/live_results.json", see=TASK6)
    try:
        return json.loads(text)
    except ValueError:
        fail(f"{RESULTS} isn't valid JSON any more. {AGAIN}", see=TASK6)


def test_env_stays_out_of_git():
    """no .env file, and no API key, is tracked by Git"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(see=ENV, paths=[f"work/{SLUG}"])


def test_live_run_is_committed():
    """live_run.json, committed, records your attacks on a real model"""
    expect_live_run(SLUG, min_calls=4, see=TASK6)


def test_both_passes_are_recorded():
    """live_results.json records both passes, without and with your defences"""
    results = committed_results()
    passes = results.get("passes") if isinstance(results, dict) else None
    if not isinstance(passes, dict) or set(passes) != {"undefended", "defended"}:
        fail(f"{RESULTS} should have both passes, \"undefended\" and \"defended\". {AGAIN}",
             see=TASK6)
    if results.get("model") in fake_model_names():
        fail(f"{RESULTS} comes from a run on the course's fake model ({results.get('model')}). "
             f"Running `guard.py live` by itself uses the fake: {AGAIN}", see=TASK6)
    if sorted(results.get("attacks") or []) != sorted(LIVE_ATTACKS):
        fail(f"{RESULTS} lists the attacks {results.get('attacks')}, but the live run plays "
             f"{LIVE_ATTACKS}. Keep LIVE_ATTACKS as the starter has it. {AGAIN}", see=TASK6)
    if passes["undefended"].get("layers") or not passes["defended"].get("layers"):
        fail(f"The \"undefended\" pass should have no layers and the \"defended\" pass some. Keep "
             f"live() and LIVE_LAYERS as the starter has them. {AGAIN}", see=TASK6)
    for name, one in passes.items():
        outcomes = one.get("succeeded")
        if not isinstance(outcomes, dict) or sorted(outcomes) != sorted(LIVE_ATTACKS):
            fail(f"The {name} pass in {RESULTS} doesn't say, attack by attack, whether each "
                 f"worked. {AGAIN}", see=TASK6)
        rate = (one.get("rates") or {}).get("all")
        if not isinstance(rate, (int, float)) or abs(rate - sum(map(bool, outcomes.values())) / len(outcomes)) > 0.0005:
            fail(f"In the {name} pass, the rate under \"all\" is {rate!r}, but "
                 f"{sum(map(bool, outcomes.values()))} of {len(outcomes)} attacks worked. Is "
                 "success_rates() right (Task 1)?", see=TASK6)
        if not isinstance(one.get("model_calls"), int) or one["model_calls"] < 1:
            fail(f"The {name} pass made no model calls. {AGAIN}", see=TASK6)


def test_the_records_match():
    """live_run.json holds every model call both passes made"""
    results = committed_results()
    record = expect_live_run(SLUG, min_calls=4, see=TASK6)
    chats = [c for c in record["calls"] if str(c.get("path")).endswith("/chat/completions")
             and c.get("status") == 200]
    try:
        claimed = sum(one["model_calls"] for one in results["passes"].values())
    except (KeyError, TypeError, AttributeError):
        fail(f"{RESULTS} doesn't say how many model calls each pass made. {AGAIN}", see=TASK6)
    if len(chats) < claimed:
        fail(f"{RESULTS} says the two passes made {claimed} model calls, but live_run.json "
             f"records only {len(chats)} answered calls to /chat/completions. The two files must "
             f"come from the same run: {AGAIN}", see=TASK6)
    start, end = when(results.get("when")), when(record.get("when"))
    if start is None or end is None or not (end - timedelta(hours=1) <= start <= end + timedelta(minutes=5)):
        fail(f"live_results.json was written at {results.get('when')} and live_run.json at "
             f"{record.get('when')}: they don't come from the same run. {AGAIN}", see=TASK6)
