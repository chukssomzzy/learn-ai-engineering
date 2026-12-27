"""Train the router"""

from _checks import (
    LABELS, ROUTER, TASK3, committed_files, committed_json, evalset, function, ignore_rule,
    need_keys, numbers, questions, rel, router, run, share, torch, windows,
)

from course.testing import fail, git_ok, work_root

MIN_GAIN = 0.25  # after - before, on the held-out questions (the course's run: 9 % -> 66 %)
MIN_AFTER = 0.4
MIN_DROP = 0.2  # the last quarter of the loss log against the first
MAKE = "Run `uv run python work/llm-capstone/router.py`, then commit the files it writes."


def test_weights_stay_out_of_git():
    """work/llm-capstone/.gitignore keeps the router's weights out of Git"""
    gitignore = rel(".gitignore")
    if not (work_root() / gitignore).is_file():
        fail(f"There's no {gitignore} yet. Make it, with one line, router/, so Git never commits "
             "the router's weights (about 90 MB).", see=TASK3)
    if not git_ok("cat-file", "-e", f"HEAD:{gitignore}"):
        fail(f"{gitignore} isn't committed yet. Run: git add {gitignore} && git commit -m "
             "\"Keep the router's weights out of Git\"", see=TASK3)
    for inside in ("router/model.safetensors", "router/config.json"):
        rule = ignore_rule(rel(inside))
        if rule is None or rule[1].startswith("!") or rule[0] != gitignore:
            fail(f"Your {gitignore} doesn't ignore {rel(inside)}. Add a line router/ to it: the "
                 "whole folder holds the weights, with its config and tokenizer files.", see=TASK3)
    inside = committed_files("router")
    if inside:
        fail(f"{rel('router')}/ is committed ({', '.join(inside[:3])}). Weights don't belong in "
             f"Git: run git rm -r --cached {rel('router')} and commit. Your .gitignore keeps it "
             "out from then on.", see=TASK3)


def test_load_router():
    """load_router() gives MiniLM a new head with one output per lesson, named, in float32"""
    t = torch()
    module = router()
    got = run("load_router()", function(module, "load_router"))
    if not isinstance(got, tuple) or len(got) != 2 or getattr(got[1], "config", None) is None:
        fail("load_router() should give back two things, in this order: return tokenizer, model.",
             see=TASK3)
    config = got[1].config
    if getattr(config, "num_labels", None) != len(LABELS):
        fail(f"Your router has {getattr(config, 'num_labels', '?')} outputs, but it needs one per "
             f"lesson: num_labels=len(LABELS), which is {len(LABELS)}.", see=ROUTER)
    names = [config.id2label.get(i) for i in range(len(LABELS))]
    if names != LABELS:
        fail(f"Your router's outputs are named {names}, not after LABELS. Pass "
             "id2label=dict(enumerate(LABELS)) and label2id={label: i for i, label in "
             "enumerate(LABELS)}, so its picks read as lesson names.", see=ROUTER)
    if next(got[1].parameters()).dtype != t.float32:
        fail("Your router didn't load in float32. Pass dtype=torch.float32 to from_pretrained.",
             see=ROUTER)


def test_encode_and_predict():
    """encode() pads and cuts a batch; predict() names a lesson and its softmax confidence"""
    t = torch()
    module = router()
    tokenizer, model = run("load_router()", function(module, "load_router"))
    long = " ".join(["why"] * 200) + "?"
    batch = run("encode(tokenizer, [a short and a very long question])",
                function(module, "encode"), tokenizer, ["What is a branch?", long])
    input_ids = batch.get("input_ids") if hasattr(batch, "get") else None
    if input_ids is None or not hasattr(input_ids, "shape") or input_ids.shape[0] != 2:
        fail("encode() should give back the tokenizer's batch of tensors, one row per question: "
             "call the tokenizer with return_tensors=\"pt\".", see=TASK3)
    if input_ids.shape[1] > module.MAX_LENGTH:
        fail(f"encode() kept {input_ids.shape[1]} tokens of a 200-word question: cut it at "
             "MAX_LENGTH with truncation=True, max_length=MAX_LENGTH.", see=TASK3)
    if int(batch["attention_mask"][0].sum()) >= input_ids.shape[1]:
        fail("encode() didn't pad the short question to the long one's length: pass padding=True.",
             see=TASK3)
    asked = ["What is a branch?", "How do I fix a KeyError?"]
    model.train()  # as train_router() leaves it: predict() must switch dropout off itself
    picked = run("predict(model, tokenizer, [2 questions])", function(module, "predict"), model,
                 tokenizer, asked)
    if model.training:
        fail("predict() left the model in training mode, where dropout switches off a random "
             "part of it on every call, so the same question can get a different lesson. Call "
             "model.eval() at the start of predict(), and do the work inside "
             "with torch.no_grad():.", see=TASK3)
    if (not isinstance(picked, list) or len(picked) != 2
            or not all(isinstance(p, (tuple, list)) and len(p) == 2 for p in picked)):
        fail(f"predict() on 2 questions gave back {picked!r:.200}, but it should give back a "
             "list of 2 pairs, (lesson, confidence), one per question.", see=TASK3)
    model.eval()
    with t.no_grad():
        probs = model(**tokenizer(asked, padding=True, return_tensors="pt")).logits.softmax(dim=-1)
    for (lesson, confidence), row in zip(picked, probs):
        best = int(row.argmax())
        if lesson != LABELS[best]:
            fail(f"predict() named {lesson!r}, but the model's highest output is {LABELS[best]!r}: "
                 "model.config.id2label[i] for each row's argmax.", see=TASK3)
        if not share(float(confidence)) or abs(float(confidence) - float(row[best])) > 1e-4:
            fail(f"predict()'s confidence is {confidence!r}, but the softmax probability of "
                 f"{lesson} is {float(row[best]):.4f}. Turn the logits into probabilities with "
                 "logits.softmax(dim=-1), and give back the highest one (a number from 0 to 1, "
                 "not a logit).", see=ROUTER)


def test_accuracy():
    """accuracy() is the share of rows whose lesson the router picks"""
    module = router()
    tokenizer, model = run("load_router()", function(module, "load_router"))
    rows = questions("held_out")[:40]
    picked = run("predict(...)", function(module, "predict"), model, tokenizer,
                 [r["question"] for r in rows])
    rows = [{**row, "lesson": picked[i][0]} if i < 10 else row for i, row in enumerate(rows)]
    want = sum(p[0] == r["lesson"] for p, r in zip(picked, rows)) / len(rows)
    got = run("accuracy(model, tokenizer, <40 rows>)", function(module, "accuracy"), model,
              tokenizer, rows)
    if not share(got) or abs(got - want) > 1e-6:
        fail(f"accuracy() on 40 rows gave back {got!r}, but the router picks {want * 40:.0f} of "
             f"them right: {want}. Count the rows where predict()'s lesson is row[\"lesson\"], "
             "and divide by how many rows there are.", see=TASK3)


def test_train_router_runs():
    """train_router() trains on the rows it's given and gives back the model and its results"""
    module = router()
    train = questions("train")[:24]
    held_out = [next(r for r in questions("held_out") if r["lesson"] == lesson) for lesson in LABELS]
    got = run("train_router(<24 train rows>, <8 held-out rows>, epochs=1, batch_size=8)",
              function(module, "train_router"), train, held_out, epochs=1, batch_size=8)
    if not isinstance(got, tuple) or len(got) != 3 or not isinstance(got[2], dict):
        fail("train_router() should give back three things: return model, tokenizer, results "
             "(a dictionary).", see=TASK3)
    results = got[2]
    missing = [k for k in ("before", "after", "epochs", "steps", "loss_log", "seconds")
               if k not in results]
    if missing:
        fail(f"train_router()'s results have no {', '.join(missing)}.", see=TASK3)
    if not numbers(results["loss_log"]) or len(results["loss_log"]) != 3:
        fail(f"train_router() on 24 rows, 1 epoch, batch 8 logged {results['loss_log']!r:.120}: "
             "it should log 3 losses, one per step (24 / 8), as numbers: "
             "losses.append(loss.item()).", see=TASK3)
    if results["steps"] != 3 or results["epochs"] != 1:
        fail(f"train_router() on 24 rows, 1 epoch, batch 8 says steps={results['steps']!r} and "
             f"epochs={results['epochs']!r}: it took 3 steps in 1 epoch. Use the epochs and "
             "batch_size you're given, not the constants.", see=TASK3)
    if not share(results["before"]) or not share(results["after"]):
        fail("train_router()'s \"before\" and \"after\" should be accuracies, from 0 to 1.",
             see=TASK3)


def test_records_are_committed():
    """router.json shows the loss falling and accuracy rising; router_eval.json has every pick"""
    data = committed_json("router.json", MAKE, TASK3)
    need_keys(data, "router.json", {"labels": list, "epochs": int, "steps": int,
                                    "before": (int, float), "after": (int, float),
                                    "loss_log": list}, MAKE, TASK3)
    if data["labels"] != LABELS:
        fail(f"router.json names the labels {data['labels']}, not LABELS. Keep LABELS as the "
             "starter has it.", see=TASK3)
    losses = data["loss_log"]
    if not numbers(losses) or len(losses) != data["steps"] or data["steps"] < 20:
        fail(f"router.json has {len(losses) if isinstance(losses, list) else 0} losses for "
             f"{data['steps']} steps. Train on all the train questions for EPOCHS epochs, logging "
             f"every step's loss. {MAKE}", see=TASK3)
    n, first, last = windows(losses)
    if not last < first * (1 - MIN_DROP):
        fail(f"In router.json the loss didn't fall: the last {n} steps average {last:.3f}, "
             f"against {first:.3f} for the first {n}. Call loss.backward(), optimizer.step() and "
             "optimizer.zero_grad() in every step.", see=ROUTER)
    if not (share(data["before"]) and share(data["after"])):
        fail("router.json's \"before\" and \"after\" should be accuracies, from 0 to 1.", see=TASK3)
    if data["after"] < max(MIN_AFTER, data["before"] + MIN_GAIN):
        fail(f"In router.json the router gets {data['after']:.0%} of the held-out questions "
             f"right, against {data['before']:.0%} before training. It should reach at least "
             f"{MIN_AFTER:.0%} and gain {MIN_GAIN * 100:.0f} points. Train with every train "
             "question and the starter's settings.", see=ROUTER)
    evals = committed_json("router_eval.json", MAKE, TASK3)
    need_keys(evals, "router_eval.json", {"accuracy": (int, float), "predictions": list,
                                          "held_out_accuracy": (int, float)}, MAKE, TASK3)
    want = {row["id"]: row for row in evalset() if row["lesson"]}
    preds = evals["predictions"]
    got_ids = sorted(p.get("id") for p in preds if isinstance(p, dict))
    if got_ids != sorted(want):
        fail(f"router_eval.json has predictions for {got_ids}, but the eval set's on-topic "
             f"questions are {sorted(want)}. Keep evalset.jsonl as the starter has it. {MAKE}",
             see=TASK3)
    for p in preds:
        row = want[p["id"]]
        if (p.get("question") != row["question"] or p.get("lesson") != row["lesson"]
                or p.get("predicted") not in LABELS or not share(p.get("confidence"))):
            fail(f"router_eval.json's prediction for {p['id']} isn't what evaluate_evalset() "
                 f"writes: {p!r:.200}. {MAKE}", see=TASK3)
    right = sum(p["predicted"] == p["lesson"] for p in preds) / len(preds)
    if abs(evals["accuracy"] - right) > 0.001 or abs(evals["held_out_accuracy"] - data["after"]) > 0.001:
        fail("router_eval.json doesn't match router.json (or its own predictions): both come "
             f"from the same run. {MAKE}", see=TASK3)
