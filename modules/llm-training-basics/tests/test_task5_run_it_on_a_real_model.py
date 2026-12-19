"""Run it on a real model"""

import contextlib
import io
import json

import torch
from _checks import (ENV, FAKE_LABELS, LABELLING, LABELS, SLUG, TASK5, fake, new_model,
                     new_questions, run, solution)

from course.testing import expect, expect_env_not_tracked, expect_live_run, expect_no_keys_committed, fail

TOY = [{"id": "a1", "question": "How do I undo a commit?"},
       {"id": "a2", "question": "What is a KeyError?"},
       {"id": "a3", "question": "How do I write a test?"}]


def test_predict():
    """predict() gives the tiny model's lesson for each question"""
    s = solution()
    vocab = {"commit": 0, "test": 1, "undo": 2}
    model = new_model(s, 3, hidden=8, dropout=0.5, task="Task 5")
    model.train()
    texts = ["Undo a commit", "A test", "Nothing known"]
    got = run(s, "predict", model, vocab, texts, task="Task 5", see=TASK5)
    model.eval()
    with torch.no_grad():
        want = [LABELS[i] for i in model(s.bag_of_words(texts, vocab)).argmax(dim=1).tolist()]
    expect(isinstance(got, list) and len(got) == 3 and all(isinstance(g, str) for g in got),
           f"predict(model, vocab, texts) should give back a list of lesson slugs, one per text, but "
           f"gave {got!r:.120}. Turn each number into its slug: LABELS[i].", see=TASK5)
    expect(got == want,
           f"predict gave {got}, but the model's highest scores are for {want}. Use model.eval() "
           "(dropout off), then the argmax of model(bag_of_words(texts, vocab)).", see=TASK5)


def test_label_with_model_asks_in_batches():
    """label_with_model() asks for 10 questions at a time, with LABEL_PROMPT and LABEL_SCHEMA"""
    s = solution()
    questions = new_questions()
    with fake() as llm:
        try:
            got = s.label_with_model(questions)
        except NotImplementedError:
            fail("label_with_model() isn't written yet. Task 5 asks you to write it.", see=TASK5)
        except Exception as err:  # noqa: BLE001 - explained below
            sent = llm.model_requests
            refused = [r for r in sent if r["status"] == 400]
            if refused:
                fail(f"The fake model had no recorded answer for {len(refused)} of your {len(sent)} "
                     "request(s) (it answered 400), the first of them with "
                     f"{refused[0]['body']['messages'][-1]['content'][:200]!r}. Send the questions 10 "
                     "at a time, questions[start:start + batch_size], each on its own line as "
                     "\"<id>: <question>\", inside LABEL_PROMPT.", see=TASK5)
            fail(f"label_with_model(questions) crashed with {type(err).__name__}: {err}. Is the "
                 "reply parsed with parse_json(reply)?", see=TASK5)
        sent = llm.model_requests
    expect(len(sent) == 2,
           f"Labelling the 20 new questions sent {len(sent)} requests. With LABEL_BATCH = 10, it's 2: "
           "one request per batch of 10, not one per question (free tiers allow only a few "
           "requests a minute).", see=LABELLING)
    for number, request in enumerate(sent, start=1):
        body = request["body"]
        expect(body.get("response_format") == s.LABEL_SCHEMA,
               f"Request {number} didn't send LABEL_SCHEMA as its response format. Call "
               "chat(messages, response_format=LABEL_SCHEMA).", see=LABELLING)
        text = body["messages"][-1]["content"]
        batch = questions[(number - 1) * 10:number * 10]
        missing = [q["id"] for q in batch if f"{q['id']}: {q['question']}" not in text]
        expect(not missing,
               f"Request {number} should list its 10 questions, one per line as \"<id>: <question>\", "
               f"but these aren't there: {', '.join(missing)}.", see=TASK5)
        expect(all(lesson in text for lesson in LABELS),
               f"Request {number} doesn't name all eight lessons. Fill in LABEL_PROMPT with "
               "lessons=\", \".join(LABELS).", see=TASK5)
    if isinstance(got, dict) and got.get("n16") == "python-sets":
        fail("label_with_model kept n16's label \"python-sets\", which isn't one of the eight "
             "lessons: the fake model, like real ones sometimes, ignored the schema. Keep a label "
             "only if its lesson is in LABELS (and its id is one you asked about).", see=LABELLING)
    expect(got == FAKE_LABELS,
           f"label_with_model should give back {{id: lesson}} for the 19 valid labels the fake model "
           f"sent, but gave {got!r:.200}.", see=TASK5)


def test_label_with_model_keeps_only_valid_labels():
    """label_with_model() drops labels for unknown ids, and reads ```json replies"""
    s = solution()
    reply = {"labels": [{"id": "a1", "lesson": "git-undo"}, {"id": "zz9", "lesson": "git-undo"},
                        {"id": "a3", "lesson": "Testing"}, {"id": "a2", "lesson": "python-dicts"}]}
    script = {"rules": [], "default": {"text": "```json\n" + json.dumps(reply) + "\n```"}}
    with fake(script):
        try:
            got = s.label_with_model(TOY)
        except json.JSONDecodeError:
            fail("label_with_model crashed reading a reply wrapped in ```json ... ``` fences, as "
                 "models without a schema often send. Read the reply with parse_json(reply).",
                 see=LABELLING)
        except Exception as err:  # noqa: BLE001
            fail(f"label_with_model crashed with {type(err).__name__}: {err} on a reply with an "
                 "unknown id and a wrong lesson in it.", see=LABELLING)
    expect(got == {"a1": "git-undo", "a2": "python-dicts"},
           f"From a reply with labels for a1 (git-undo), zz9 (not asked about), a3 (\"Testing\", not "
           f"a lesson) and a2 (python-dicts), label_with_model gave {got!r}. Keep a label only if its "
           "id is in the batch and its lesson is in LABELS.", see=LABELLING)


def test_agreement_and_add_labelled():
    """agreement() compares labels; add_labelled() makes new training rows"""
    s = solution()
    ours = {"a1": "git-undo", "a2": "python-dicts", "a3": "python-testing"}
    theirs = {"a1": "git-undo", "a2": "python-errors", "a9": "git-undo"}
    got = run(s, "agreement", ours, theirs, task="Task 5", see=TASK5)
    expect(isinstance(got, float) and abs(got - 0.5) < 1e-9,
           f"agreement(ours, theirs) with a1 the same, a2 different and a9 labelled only by the model "
           f"gave {got!r}. It's the share of the questions in both that agree: 1 of 2, 0.5.",
           see=LABELLING)
    rows = [{"id": "q003", "question": "Old question?", "lesson": "git-commits", "split": "train"}]
    given = list(rows)
    more = run(s, "add_labelled", rows, TOY, {"a1": "git-undo", "a3": "python-testing"},
               task="Task 5", see=TASK5)
    expect(rows == given,
           "add_labelled changed the rows it was given. Give back a new list: rows + new_rows.",
           see=TASK5)
    expect(isinstance(more, list) and len(more) == 3 and more[0] == rows[0],
           f"add_labelled(rows, questions, labels) with 1 row and 2 labelled questions should give "
           f"back 3 rows, the old one first, but gave {more!r:.200}.", see=TASK5)
    new = {row.get("id"): (row.get("question"), row.get("lesson")) for row in more[1:]}
    expect(new == {"a1": ("How do I undo a commit?", "git-undo"),
                   "a3": ("How do I write a test?", "python-testing")},
           f"The new rows should each have the question's id, its question and the model's lesson, "
           f"only for questions with a label, but they are {more[1:]!r:.200}.", see=TASK5)


def test_label_run_compares_before_and_after():
    """train.py --label prints the agreement and validation accuracy before and after"""
    s = solution()
    out = io.StringIO()
    with fake() as llm, contextlib.redirect_stdout(out):
        try:
            code = s.main(["--label", "--epochs", "8"])
        except Exception as err:  # noqa: BLE001
            fail(f"`train.py --label` crashed with {type(err).__name__}: {err}. Run it yourself, with "
                 "the fake model running, to see the whole traceback.", see=TASK5)
        sent = llm.model_requests
    text = out.getvalue()
    expect(code == 0 and "before" in text and "after training on 19 more questions" in text,
           f"`train.py --label` should end with the validation accuracy before and after training on "
           f"the model's 19 labels, but printed: {text[-400:]!r}", see=TASK5)
    expect(len(sent) <= 4,
           f"`train.py --label` sent {len(sent)} requests to the model. Keep it to 4 at most: free "
           "tiers allow only a few a minute.", see=LABELLING)


def test_no_key_is_committed():
    """no .env file and no key is committed"""
    expect_env_not_tracked(see=ENV)
    expect_no_keys_committed(paths=[f"work/{SLUG}"], see=ENV)


def test_live_run_is_committed():
    """live_run.json is committed: a real model labelled the new questions"""
    record = expect_live_run(SLUG, min_calls=2, see=TASK5)
    chats = [c for c in record["calls"] if c.get("status") == 200
             and str(c.get("path", "")).endswith("/chat/completions")]
    expect(len(chats) >= 2,
           f"Your live run has {len(chats)} successful chat call(s), and labelling 20 questions 10 at "
           "a time makes 2. Run `uv run course live llm-training-basics` again, and commit the new "
           "live_run.json.", see=TASK5)
    previews = " ".join(str(c.get("reply_preview") or "") for c in chats)
    expect(any(lesson in previews for lesson in LABELS),
           f"None of the live run's replies names a lesson: {previews[:200]!r}. The run should be "
           "train.py --label, which asks the model for lesson labels. Run "
           "`uv run course live llm-training-basics` again and commit the new live_run.json.",
           see=TASK5)
