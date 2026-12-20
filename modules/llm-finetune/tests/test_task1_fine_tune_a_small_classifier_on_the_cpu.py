"""Fine-tune a small classifier on the CPU"""

from _checks import (
    CLASSIFIER, COMMIT, LABELS, LOSS, TASK1, check_kept_out, committed_json, function, learner,
    need_keys, numbers, questions, run, share, torch, windows,
)

from course.testing import fail

MIN_GAIN = 0.25  # after - before, on the held-out questions (the course's run: 9 % -> 66 %)
MIN_AFTER = 0.4
MIN_DROP = 0.2  # the last quarter of the loss log against the first


def test_weights_stay_out_of_git():
    """work/llm-finetune/.gitignore keeps the classifier's weights out of Git"""
    check_kept_out("classifier", "the classifier's weights (about 90 MB)", COMMIT)


def test_load_classifier():
    """load_classifier() gives MiniLM a new head with one output per lesson, named, in float32"""
    t = torch()
    module = learner("classifier.py")
    got = run(function(module, "load_classifier"), "load_classifier()")
    if not isinstance(got, tuple) or len(got) != 2:
        fail(f"load_classifier() gave back {type(got).__name__}, but it should give back two "
             "things: return tokenizer, model.", see=TASK1)
    tokenizer, model = got
    config = getattr(model, "config", None)
    if config is None or not hasattr(tokenizer, "__call__"):
        fail("load_classifier() should give back (tokenizer, model), in that order.", see=TASK1)
    if getattr(config, "num_labels", None) != len(LABELS):
        fail(f"Your classifier has {getattr(config, 'num_labels', '?')} outputs, but it needs one "
             f"per lesson: num_labels=len(LABELS), which is {len(LABELS)}.", see=CLASSIFIER)
    names = [config.id2label.get(i) for i in range(len(LABELS))]
    if names != LABELS:
        fail(f"Your classifier's outputs are named {names}, not after LABELS. Pass "
             "id2label=dict(enumerate(LABELS)) and label2id={label: i for i, label in "
             "enumerate(LABELS)}, so its predictions read as lesson names.", see=CLASSIFIER)
    dtype = next(model.parameters()).dtype
    if dtype != t.float32:
        fail(f"Your classifier loaded in {dtype}, not float32. Pass dtype=torch.float32 to "
             "from_pretrained.", see=CLASSIFIER)


def test_encode_and_predict():
    """encode() pads and cuts a batch of questions, and predict() names a lesson for each"""
    module = learner("classifier.py")
    tokenizer, model = run(function(module, "load_classifier"), "load_classifier()")
    long = " ".join(["why"] * 200) + "?"
    batch = run(function(module, "encode"), "encode(tokenizer, [a short and a very long question])",
                tokenizer, ["What is a branch?", long])
    ids = batch.get("input_ids") if hasattr(batch, "get") else None
    if ids is None or not hasattr(ids, "shape"):
        fail("encode() should give back the tokenizer's batch of tensors: call the tokenizer with "
             "return_tensors=\"pt\".", see=TASK1)
    if ids.shape[0] != 2:
        fail(f"encode() on 2 questions gave back {ids.shape[0]} rows: one row per question.",
             see=TASK1)
    if ids.shape[1] > module.MAX_LENGTH:
        fail(f"encode() kept {ids.shape[1]} tokens of a 200-word question: cut it at MAX_LENGTH "
             "with truncation=True, max_length=MAX_LENGTH.", see=TASK1)
    if int(batch["attention_mask"][0].sum()) >= ids.shape[1]:
        fail("encode() didn't pad the short question to the long one's length: pass "
             "padding=True.", see=TASK1)
    picked = run(function(module, "predict"), "predict(model, tokenizer, [2 questions])",
                 model, tokenizer, ["What is a branch?", "How do I fix a KeyError?"])
    if not isinstance(picked, list) or len(picked) != 2 or any(p not in LABELS for p in picked):
        fail(f"predict() on 2 questions gave back {picked!r:.200}, but it should give back a "
             "list of 2 lesson names: model.config.id2label[i] for each row's highest logit "
             "(argmax).", see=TASK1)


def test_accuracy():
    """accuracy() is the share of rows whose lesson the model picks"""
    module = learner("classifier.py")
    tokenizer, model = run(function(module, "load_classifier"), "load_classifier()")
    rows = questions("held_out")[:40]
    picked = run(function(module, "predict"), "predict(...)", model, tokenizer,
                 [r["question"] for r in rows])
    # The first 10 rows are labelled with the model's own pick, so at least 10 are right.
    rows = [{**row, "lesson": picked[i]} if i < 10 else row for i, row in enumerate(rows)]
    want = sum(p == r["lesson"] for p, r in zip(picked, rows)) / len(rows)
    got = run(function(module, "accuracy"), "accuracy(model, tokenizer, <40 rows>)", model,
              tokenizer, rows)
    if not share(got) or abs(got - want) > 1e-6:
        fail(f"accuracy() on 40 rows gave back {got!r}, but the model picks {want * 40:.0f} of "
             f"them right: {want}. Count the rows where predict() names row[\"lesson\"], and "
             "divide by how many rows there are (every row, in batches if you like).", see=TASK1)


def test_train_classifier_runs():
    """train_classifier() trains on the rows it's given and gives back the model and its results"""
    module = learner("classifier.py")
    # 24 train rows (all one lesson: the file is sorted), and one held-out row of each lesson, so
    # an accuracy measured on the wrong rows gives another number.
    train = questions("train")[:24]
    held_out = [next(r for r in questions("held_out") if r["lesson"] == lesson) for lesson in LABELS]
    got = run(function(module, "train_classifier"),
              "train_classifier(<24 train rows>, <8 held-out rows>, epochs=1, batch_size=8)",
              train, held_out, epochs=1, batch_size=8)
    if not isinstance(got, tuple) or len(got) != 3 or not isinstance(got[2], dict):
        fail("train_classifier() should give back three things: return model, tokenizer, "
             "results (a dictionary).", see=TASK1)
    results = got[2]
    missing = [k for k in ("before", "after", "epochs", "steps", "loss_log", "seconds")
               if k not in results]
    if missing:
        fail(f"train_classifier()'s results have no {', '.join(missing)}.", see=TASK1)
    if not numbers(results["loss_log"]) or len(results["loss_log"]) != 3:
        fail(f"train_classifier() on 24 rows, 1 epoch, batch 8 logged {results['loss_log']!r:.120}: "
             "it should log 3 losses, one per step (24 / 8), as numbers: "
             "losses.append(loss.item()).", see=TASK1)
    if results["steps"] != 3 or results["epochs"] != 1:
        fail(f"train_classifier() on 24 rows, 1 epoch, batch 8 says steps={results['steps']!r} "
             f"and epochs={results['epochs']!r}: it took 3 steps in 1 epoch. Use the epochs and "
             "batch_size you're given, not the constants.", see=TASK1)
    if not share(results["before"]) or not share(results["after"]):
        fail("train_classifier()'s \"before\" and \"after\" should be accuracies, from 0 to 1.",
             see=TASK1)
    t = torch()
    model, tokenizer = got[0], got[1]
    model.eval()
    with t.no_grad():
        batch = tokenizer([row["question"] for row in held_out], padding=True, truncation=True,
                          max_length=module.MAX_LENGTH, return_tensors="pt")
        picks = model(**batch).logits.argmax(dim=-1).tolist()
    right = sum(model.config.id2label[i] == row["lesson"] for i, row in zip(picks, held_out))
    if abs(results["after"] - right / len(held_out)) > 0.01:
        fail(f"train_classifier()'s \"after\" is {results['after']}, but the model it gives back "
             f"names the right lesson for {right} of the 8 held-out rows ({right / 8:.3f}). "
             "Measure both accuracies on the held-out rows, the second argument: "
             "after = accuracy(model, tokenizer, held_out).", see=TASK1)


def test_results_are_committed():
    """classifier.json, committed, shows the loss falling and held-out accuracy rising"""
    data = committed_json("classifier.json", TASK1)
    need_keys(data, "classifier.json", {"labels": list, "epochs": int, "steps": int,
                                         "before": (int, float), "after": (int, float),
                                         "loss_log": list}, TASK1)
    if data["labels"] != LABELS:
        fail(f"classifier.json names the labels {data['labels']}, not LABELS. Keep LABELS as the "
             "starter has it.", see=TASK1)
    losses = data["loss_log"]
    if not numbers(losses) or len(losses) != data["steps"]:
        fail(f"classifier.json has {len(losses) if isinstance(losses, list) else 0} losses for "
             f"{data['steps']} steps: log every step's loss, as a number.", see=TASK1)
    if data["steps"] < 20:
        fail(f"classifier.json records only {data['steps']} training steps. Train on all the "
             "train questions, for EPOCHS epochs: uv run python work/llm-finetune/classifier.py",
             see=TASK1)
    n, first, last = windows(losses)
    if not last < first * (1 - MIN_DROP):
        fail(f"In classifier.json the loss didn't fall: the last {n} steps average {last:.3f}, "
             f"against {first:.3f} for the first {n}. Check that you call loss.backward(), "
             "optimizer.step() and optimizer.zero_grad() in every step.", see=LOSS)
    if not (share(data["before"]) and share(data["after"])):
        fail("classifier.json's \"before\" and \"after\" should be accuracies, from 0 to 1.",
             see=TASK1)
    if data["after"] < max(MIN_AFTER, data["before"] + MIN_GAIN):
        fail(f"In classifier.json the classifier gets {data['after']:.0%} of the held-out "
             f"questions right, against {data['before']:.0%} before training. Trained for "
             f"{data['epochs']} epochs, it should reach at least {MIN_AFTER:.0%} and gain "
             f"{MIN_GAIN * 100:.0f} points. Train with every train question and the starter's "
             "settings, and score the held-out ones.", see=TASK1)
