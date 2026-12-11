"""Run it on a real model"""

import re

from _checks import LABELS, TASK5, fail

from course.testing import expect_live_run

EVAL_SIZE = 20
MIN_LABELS = 10  # answers that must be one of the four labels: proof it was the classifier's run


def _as_label(preview) -> str:
    text = (preview or "").strip().lower()
    text = re.sub(r"^label:\s*", "", text)
    return text.strip(" .\"'`*")


def test_live_run_is_committed():
    """live_run.json is committed, with 20 answers from a real model"""
    expect_live_run("llm-prompting", min_calls=EVAL_SIZE, see=TASK5)


def test_live_run_labelled_the_tickets():
    """the live run scored the eval set with your classifier"""
    record = expect_live_run("llm-prompting", min_calls=EVAL_SIZE, see=TASK5)
    answers = [_as_label(call.get("reply_preview")) for call in record["calls"]
               if call.get("status") == 200]
    labels = sum(answer in LABELS for answer in answers)
    if labels < MIN_LABELS:
        shown = ", ".join(repr(a[:40]) for a in answers[:5])
        fail(f"Your live run has {len(answers)} answers, but only {labels} of them are one of the "
             f"four labels ({', '.join(LABELS)}). The first few were: {shown}. The live run should "
             "score your TEMPLATE on the 20 eval tickets: finish Task 4 first, then run "
             "`uv run course live llm-prompting` again and commit the new live_run.json. If the "
             "model really answers in sentences, try another model: some small ones ignore "
             "\"Answer with the label only\".", see=TASK5)
