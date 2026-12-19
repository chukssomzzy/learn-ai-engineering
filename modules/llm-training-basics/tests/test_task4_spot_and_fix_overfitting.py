"""Spot and fix overfitting"""

import torch
from _checks import (EARLY, OVERFIT, REGULARISE, SLUG, SPLITS, TASK4, args_from, committed,
                     held_out_rows, is_number, new_model, run, small_data, solution, train_rows)

from course.testing import expect, fail

KEYS = ("config", "vocab_size", "epochs_run", "best_epoch", "val_loss", "val_acc", "held_out_acc",
        "held_out_questions")


def test_dropout():
    """LessonFinder uses dropout while training, and not in eval mode"""
    s = solution()
    model = new_model(s, 20, hidden=64, dropout=0.5, task="Task 4")
    x = torch.rand(4, 20)
    model.train()
    with torch.no_grad():
        a, b = model(x), model(x)
    expect(not torch.equal(a, b),
           "LessonFinder(..., dropout=0.5) gives the same scores twice in training mode, so no "
           "dropout happens. In __init__, self.dropout = nn.Dropout(dropout); in forward, apply it "
           "to the hidden layer's output, after the ReLU.", see=REGULARISE)
    model.eval()
    with torch.no_grad():
        a, b = model(x), model(x)
    expect(torch.equal(a, b),
           "In eval mode your LessonFinder still changes its scores from run to run. Use "
           "nn.Dropout (it turns itself off in eval mode), not your own random zeroing.",
           see=REGULARISE)
    plain = new_model(s, 20, hidden=64, dropout=0.0, task="Task 4")
    plain.train()
    with torch.no_grad():
        expect(torch.equal(plain(x), plain(x)),
               "LessonFinder(..., dropout=0.0) should drop nothing, but its scores change. Use the "
               "parameter: nn.Dropout(dropout), not nn.Dropout(0.5) or DROPOUT.", see=REGULARISE)


def overfit(s, patience):
    """A setting that overfits fast: few questions, a big hidden layer, a high learning rate."""
    train, val, _ = small_data()
    model = new_model(s, train[0].shape[1], hidden=64, task="Task 4")
    opt = torch.optim.AdamW(model.parameters(), lr=0.01)
    history = run(s, "fit", model, opt, train, val, epochs=40, batch_size=16, patience=patience,
                  seed=0, task="Task 4", see=TASK4)
    return model, history, val


def test_early_stopping():
    """fit() with patience stops once validation loss stops improving, and keeps the best weights"""
    s = solution()
    model, history, val = overfit(s, 3)
    losses = [h["val_loss"] for h in history]
    best = losses.index(min(losses)) + 1
    if len(history) == 40:
        fail("fit(..., epochs=40, patience=3) ran all 40 epochs on a setting whose validation loss "
             f"was lowest at epoch {best}. Keep the best validation loss so far; when an epoch "
             "doesn't beat it, count it, and `break` once the count reaches patience.", see=EARLY)
    expect(len(history) == best + 3,
           f"With patience=3, training should stop 3 epochs after the best one (epoch {best}), at "
           f"epoch {best + 3}, but it stopped at epoch {len(history)}. Reset the count to 0 whenever "
           "the validation loss improves, and stop when it reaches patience.", see=EARLY)
    now, _ = s.evaluate(model, *val)
    if abs(now - losses[-1]) < 1e-6 and abs(losses[-1] - losses[best - 1]) > 1e-4:
        fail(f"After fit, the model's validation loss is {now:.4f}, the last epoch's, not the best "
             f"epoch's ({losses[best - 1]:.4f}). Keep a copy of the best weights, "
             "best_state = copy.deepcopy(model.state_dict()), and after the loop "
             "model.load_state_dict(best_state). Without deepcopy, the \"copy\" keeps changing with "
             "the model.", see=EARLY)
    expect(abs(now - losses[best - 1]) < 1e-4,
           f"After fit, the model's validation loss is {now:.4f}, but the best epoch's was "
           f"{losses[best - 1]:.4f}. Load the best epoch's weights back when training ends.",
           see=EARLY)
    _, full, _ = overfit(s, None)
    expect(len(full) == 40,
           f"fit(..., patience=None) stopped after {len(full)} of 40 epochs. Without patience, "
           "there's no early stopping: `if patience is not None and val is not None:`.", see=EARLY)


def test_patience_counts_from_the_best_epoch():
    """with patience, fit() counts only the epochs since the best one"""
    s = solution()
    train, val, _ = small_data(40, 16)
    script = [1.0, 0.9, 0.95, 0.8, 0.85, 0.86, 0.7, 0.75, 0.76, 0.77, 0.78, 0.79, 0.8, 0.81]
    real_evaluate, real_train_epoch = s.evaluate, s.train_epoch
    epochs = []

    def counting_train_epoch(*args, **kwargs):
        epochs.append(len(epochs) + 1)
        return real_train_epoch(*args, **kwargs)

    def scripted_evaluate(model, x, y):
        # The validation loss of epoch n is script[n - 1], however often evaluate is called in
        # an epoch; the training data is measured for real.
        if x is val[0]:
            return script[min(len(epochs), len(script)) - 1], 0.5
        return real_evaluate(model, x, y)

    s.evaluate, s.train_epoch = scripted_evaluate, counting_train_epoch
    try:
        model = new_model(s, train[0].shape[1], hidden=8, task="Task 4")
        opt = torch.optim.AdamW(model.parameters(), lr=0.001)
        history = run(s, "fit", model, opt, train, val, epochs=14, batch_size=16, patience=3,
                      seed=0, task="Task 4", see=TASK4)
    finally:
        s.evaluate, s.train_epoch = real_evaluate, real_train_epoch
    expect(len(history) == 10,
           "With validation losses 1.0, 0.9, 0.95, 0.8, 0.85, 0.86, 0.7, 0.75, 0.76, 0.77, ... and "
           f"patience=3, training should stop at epoch 10 (3 epochs after the best, 0.7 at epoch 7), "
           f"but it stopped at epoch {len(history)}. Reset the count to 0 whenever the validation "
           "loss improves: patience counts the epochs since the best one, not every worse epoch.",
           see=EARLY)


def test_settings_use_early_stopping_and_a_regulariser():
    """train.py's settings stop early and use a regulariser"""
    s = solution()
    expect(isinstance(s.PATIENCE, int) and s.PATIENCE > 0,
           f"PATIENCE at the top of train.py is {s.PATIENCE!r}. Set it to a small whole number, like "
           "5, so every run stops early.", see=TASK4)
    expect((is_number(s.DROPOUT) and s.DROPOUT > 0) or (is_number(s.WEIGHT_DECAY) and s.WEIGHT_DECAY > 0),
           f"DROPOUT is {s.DROPOUT!r} and WEIGHT_DECAY is {s.WEIGHT_DECAY!r}. Choose one regulariser: "
           "DROPOUT = 0.5, for example.", see=REGULARISE)


def test_results_are_committed():
    """results.json is committed: early stopping, a regulariser, and held-out scored once"""
    results = committed("results.json")
    if results is None:
        fail(f"There's no committed work/{SLUG}/results.json yet. When your settings are chosen, run "
             "`uv run python work/llm-training-basics/train.py --final` (once), then git add and "
             "commit results.json.", see=TASK4)
    missing = [k for k in KEYS if k not in results] if isinstance(results, dict) else list(KEYS)
    expect(not missing,
           f"results.json has no {', '.join(missing)}. train.py --final writes it: don't edit it by "
           "hand.", see=TASK4)
    config = results["config"]
    expect(config.get("patience") is not None,
           "results.json comes from a run without early stopping (patience is null). Set PATIENCE, "
           "delete results.json, and run --final again.", see=EARLY)
    expect(config.get("dropout", 0) > 0 or config.get("weight_decay", 0) > 0,
           "results.json comes from a run with no regulariser (dropout and weight_decay are both "
           "0). Set DROPOUT, delete results.json, and run --final again.", see=REGULARISE)
    expect(results["epochs_run"] < config["epochs"],
           f"Training ran all {config['epochs']} epochs, so the epoch limit stopped it, not early "
           "stopping. Raise EPOCHS (100 is plenty) and let PATIENCE decide.", see=EARLY)
    expect(results["best_epoch"] == results["epochs_run"] - config["patience"],
           f"results.json says the best epoch was {results['best_epoch']} and training stopped at "
           f"epoch {results['epochs_run']}, but with patience {config['patience']} it stops "
           f"{config['patience']} epochs after the best one.", see=EARLY)
    expect(results["held_out_questions"] == len(held_out_rows()),
           f"results.json scored {results['held_out_questions']} held-out questions, but there are "
           f"{len(held_out_rows())}.", see=SPLITS)
    expect(results["held_out_acc"] > 0.3,
           f"Held-out accuracy is {results['held_out_acc']:.2f}, near guessing (1 in 8 is 0.12). "
           "Something is wrong in training: check Tasks 2 to 4.", see=OVERFIT)


def test_results_come_from_your_code():
    """retraining with results.json's settings gives about the same scores"""
    results = committed("results.json")
    if results is None or "config" not in results:
        fail(f"There's no committed work/{SLUG}/results.json yet (see the check above).", see=TASK4)
    s = solution()
    rows = train_rows()
    train, val_rows = run(s, "stratified_split", rows, s.VAL_SHARE, s.SEED, task="Task 3", see=TASK4)
    model, _, vocab, history, val = run(s, "train_model", train, val_rows, args_from(results["config"]),
                                        task="Task 4", see=TASK4)
    _, val_acc = s.evaluate(model, *val)
    _, held_out_acc = s.evaluate(model, *s.features(held_out_rows(), vocab))
    expect(abs(val_acc - results["val_acc"]) <= 0.06 and abs(held_out_acc - results["held_out_acc"]) <= 0.06,
           f"Training again with the settings in results.json gives validation accuracy "
           f"{val_acc:.2f} and held-out {held_out_acc:.2f}, but results.json says "
           f"{results['val_acc']:.2f} and {results['held_out_acc']:.2f}. Was results.json made by "
           "your code as it is now? (A little difference between computers is fine.) If you changed "
           "the code since, delete results.json, run --final again and commit it.", see=TASK4)
