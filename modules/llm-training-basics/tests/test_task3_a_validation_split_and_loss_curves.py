"""A validation split and loss curves"""

from collections import Counter

import torch
from _checks import (CURVES, LABELS, SEEDS, SLUG, SPLITS, TASK3, committed, is_number, new_model,
                     ref_split, run, small_data, solution, train_rows)

from course.testing import expect, fail


def ids(rows):
    return [row["id"] for row in rows]


def test_stratified_split():
    """stratified_split() keeps the same share of each lesson for validation"""
    s = solution()
    rows = train_rows()
    given = list(rows)
    got = run(s, "stratified_split", rows, task="Task 3", see=TASK3)
    expect(isinstance(got, (tuple, list)) and len(got) == 2,
           f"stratified_split(rows) should give back two lists, (train, val), but gave "
           f"{type(got).__name__}. End with `return train, val`.", see=SPLITS)
    train, val = got
    expect(ids(rows) == ids(given),
           "stratified_split changed the list it was given. Shuffle a new list per lesson: "
           "mine = [row for row in rows if row[\"lesson\"] == lesson], then rng.shuffle(mine).",
           see=SPLITS)
    expect(not set(ids(train)) & set(ids(val)),
           "Some questions are in both train and val. Each question goes to one side only: "
           "val += mine[:cut] and train += mine[cut:].", see=SPLITS)
    expect(sorted(ids(train) + ids(val)) == sorted(ids(rows)),
           f"train and val together have {len(train) + len(val)} questions, but rows had "
           f"{len(rows)}. Every row goes to train or val, and nothing else comes in.", see=SPLITS)
    want_train, want_val = ref_split(rows)
    counts = Counter(row["lesson"] for row in val)
    want_counts = Counter(row["lesson"] for row in want_val)
    expect(counts == want_counts,
           f"Validation should hold round(n * 0.2) questions of each lesson ({dict(sorted(want_counts.items()))}), "
           f"but holds {dict(sorted(counts.items()))}. Split each lesson's rows on its own: "
           "cut = round(len(mine) * val_share).", see=SPLITS)
    other_train, other_val = run(s, "stratified_split", rows, 0.2, 1, task="Task 3", see=TASK3)
    expect(ids(other_val) != ids(val),
           "stratified_split gave the same validation set with seed=0 and seed=1. Make the "
           "generator from the parameter: rng = random.Random(seed).", see=SEEDS)
    expect(ids(val) == ids(want_val) and ids(train) == ids(want_train),
           "Your split has the right sizes, but not the questions the lesson's steps give. Make ONE "
           "rng = random.Random(seed) before the loop, go through the lessons in LABELS order, and "
           "for each: mine = its rows, rng.shuffle(mine), val += mine[:cut], train += mine[cut:].",
           see=SPLITS)
    half_train, half_val = run(s, "stratified_split", rows, 0.5, task="Task 3", see=TASK3)
    expect(abs(len(half_val) - len(rows) / 2) <= len(LABELS),
           f"stratified_split(rows, val_share=0.5) put {len(half_val)} of {len(rows)} questions in "
           "val. Use the parameter val_share, not VAL_SHARE.", see=SPLITS)


def test_evaluate():
    """evaluate() gives the loss and the accuracy, in eval mode"""
    s = solution()
    _, (x, y), _ = small_data()
    model = new_model(s, x.shape[1], hidden=16, dropout=0.5, task="Task 3")
    model.train()
    got = run(s, "evaluate", model, x, y, task="Task 3", see=TASK3)
    expect(isinstance(got, (tuple, list)) and len(got) == 2,
           f"evaluate(model, x, y) should give back two numbers, (loss, accuracy), but gave "
           f"{type(got).__name__}.", see=CURVES)
    loss, accuracy = got
    expect(is_number(loss) and is_number(accuracy),
           f"evaluate gave back ({type(loss).__name__}, {type(accuracy).__name__}). Give back plain "
           "numbers: loss.item(), and the share right as a float (.float().mean().item()).",
           see=CURVES)
    expect(not model.training,
           "After evaluate, the model is still in training mode. Start evaluate with model.eval(): "
           "dropout (Task 4) must be off when you measure.", see=CURVES)
    with torch.no_grad():
        scores = model(x)
    want_loss = torch.nn.functional.cross_entropy(scores, y).item()
    want_acc = (scores.argmax(dim=1) == y).float().mean().item()
    expect(abs(loss - want_loss) < 1e-4,
           f"evaluate's loss is {loss:.4f}, but the model's cross-entropy loss on x and y is "
           f"{want_loss:.4f}. Use nn.CrossEntropyLoss() on model(x) and y.", see=CURVES)
    expect(abs(accuracy - want_acc) < 1e-6,
           f"evaluate's accuracy is {accuracy:.4f}, but the share of questions whose highest score "
           f"is the right lesson is {want_acc:.4f}: (scores.argmax(dim=1) == y).float().mean().",
           see=CURVES)


def test_fit_logs_validation():
    """fit() logs train and validation loss and accuracy for every epoch"""
    s = solution()
    train, val, _ = small_data()
    model = new_model(s, train[0].shape[1], hidden=16, task="Task 3")
    opt = torch.optim.AdamW(model.parameters(), lr=0.01)
    history = run(s, "fit", model, opt, train, val, epochs=4, batch_size=16, patience=None, seed=3,
                  task="Task 3", see=TASK3)
    expect(isinstance(history, list) and len(history) == 4,
           f"fit(..., epochs=4) should give back 4 entries, one per epoch, but gave "
           f"{len(history) if isinstance(history, list) else type(history).__name__}.", see=CURVES)
    for entry in history:
        missing = [k for k in ("epoch", "train_loss", "train_acc", "val_loss", "val_acc")
                   if not (k == "epoch" or is_number(entry.get(k)))]
        expect(not missing,
               f"Epoch {entry.get('epoch')}'s entry has no {', '.join(missing)}: {entry!r:.150}. With "
               "val, add entry[\"train_acc\"] = evaluate(model, x, y)[1] and "
               "entry[\"val_loss\"], entry[\"val_acc\"] = evaluate(model, *val).", see=CURVES)
    loss, accuracy = s.evaluate(model, *val)
    expect(abs(history[-1]["val_loss"] - loss) < 1e-4 and abs(history[-1]["val_acc"] - accuracy) < 1e-6,
           f"The last epoch's val_loss is {history[-1]['val_loss']:.4f}, but the trained model's "
           f"loss on val is {loss:.4f}. Evaluate on val (not on the training data) after each "
           "epoch's train_epoch.", see=CURVES)
    tx, ty = train
    expect(abs(history[-1]["train_acc"] - s.evaluate(model, tx, ty)[1]) < 1e-6,
           "train_acc should be evaluate(model, x, y)[1] on the training data, after the epoch.",
           see=CURVES)
    expect(history[-1]["train_acc"] > history[-1]["val_acc"] - 0.05,
           "Your training accuracy is lower than your validation accuracy: are train and val "
           "swapped somewhere?", see=CURVES)


def test_loss_log_has_validation():
    """loss_log.json is committed from a run with a validation set"""
    log = committed("loss_log.json")
    if log is None:
        fail(f"There's no committed work/{SLUG}/loss_log.json. Run "
             "`uv run python work/llm-training-basics/train.py`, then git add and commit it.",
             see=TASK3)
    keys = ("train_loss", "val_loss", "train_acc", "val_acc")
    if not all(isinstance(h, dict) and all(is_number(h.get(k)) for k in keys) for h in log):
        fail("Your committed loss_log.json has no validation numbers (val_loss, val_acc). It's from "
             "a run before Task 3: run `uv run python work/llm-training-basics/train.py` again, "
             "then commit the new loss_log.json.", see=TASK3)
    expect(all(0 <= h["val_acc"] <= 1 and 0 <= h["train_acc"] <= 1 for h in log),
           "The accuracies in loss_log.json should be shares between 0 and 1. Run train.py again "
           "and commit the new file.", see=CURVES)
    window = max(3, len(log) // 4)
    first = sum(h["val_loss"] for h in log[:window]) / window
    lowest = min(h["val_loss"] for h in log)
    expect(lowest < 0.8 * first,
           f"In your loss_log.json the validation loss never goes down much (from about {first:.2f} "
           f"to at best {lowest:.2f}). Check fit, run train.py again and commit the new file.",
           see=CURVES)
