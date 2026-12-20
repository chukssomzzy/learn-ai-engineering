"""Train a tiny model: a bag-of-words lesson finder, in PyTorch.

It reads a beginner's question and guesses which of the course's eight lessons answers it.
Train it, and watch its loss, in the course folder:

    uv run python work/llm-training-basics/train.py                 # train, and show the curves
    uv run python work/llm-training-basics/train.py --epochs 100    # try other settings (--help)
    uv run python work/llm-training-basics/train.py --final         # Task 4: score held-out, once
    uv run python work/llm-training-basics/train.py --label         # Task 5: a model labels questions
    uv run python work/llm-training-basics/train.py --save          # Task 6: save and reload

--label talks to a model: start the fake model first, in a second terminal:

    uv run course fake-llm llm-training-basics
"""

import argparse
import copy
import json
import math
import os
import random
import re
import sys
import time
import traceback
from pathlib import Path

import httpx
import torch
from dotenv import load_dotenv
from torch import nn

HERE = Path(__file__).parent  # work/llm-training-basics/
ROOT = HERE.parent.parent  # the course folder
load_dotenv(HERE / ".env")  # this module's settings: the course's fake model
load_dotenv(ROOT / ".env")  # the course folder's: your real model (Task 5)

DATA = ROOT / "data" / "finetune-questions.jsonl"  # 435 questions, each labelled with its lesson
NEW_QUESTIONS = HERE / "new_questions.jsonl"  # Task 5: 20 questions with no label yet
LOSS_LOG = HERE / "loss_log.json"  # every training run writes its loss for every epoch here
RESULTS = HERE / "results.json"  # Task 4: the held-out score, written once
CHECKPOINT = HERE / "checkpoints" / "lesson_finder.pt"  # Task 6 (Git must ignore it)

# The eight lessons, sorted: the model's output number i means LABELS[i].
LABELS = ["git-branches", "git-commits", "git-conflicts", "git-undo",
          "python-dicts", "python-errors", "python-functions", "python-testing"]

SEED = 0  # the seed for everything random: the split, the starting weights, the batches
HIDDEN = 64  # Task 2: how many numbers the hidden layer has
EPOCHS = 30  # Task 2: how many times training goes through every training question
BATCH_SIZE = 32  # Task 2: how many questions in one mini-batch
LR = 0.001  # Task 2: the learning rate
WEIGHT_DECAY = 0.0  # Task 2 passes it on; Task 4 may raise it
VAL_SHARE = 0.2  # Task 3: the share of each lesson's training questions kept for validation
DROPOUT = 0.0  # Task 4: the share of hidden numbers dropout zeroes while training
PATIENCE = None  # Task 4: stop after this many epochs without a better validation loss
LABEL_BATCH = 10  # Task 5: how many questions go to the model in one request
TRIES = 6  # how many times chat() sends a rate-limited (429) request before giving up


# ---------------------------------------------------------------------------------------------
# Ready-made: reading the data


def words(text):
    """The words of a text: lower case, letters, digits and _ only."""
    return re.findall(r"[a-z0-9_]+", text.lower())


def load_questions(split, path=DATA):
    """The rows of data/finetune-questions.jsonl in one split, "train" or "held_out". Each row is
    a dict: id, question, lesson, answer, split."""
    with open(path, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    return [row for row in rows if row["split"] == split]


def load_new_questions(path=NEW_QUESTIONS):
    """Task 5: the questions in new_questions.jsonl, dicts with id and question (no lesson)."""
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


# ---------------------------------------------------------------------------------------------
# Your code. Replace each `raise NotImplementedError` with your own.


def build_vocab(rows):
    """Task 1: {word: number} for every word in the rows' questions, the words sorted, numbered
    from 0."""
    raise NotImplementedError


def bag_of_words(texts, vocab):
    """Task 1: a float32 tensor of shape (len(texts), len(vocab)): row i counts how many times
    each word of the vocabulary is in texts[i]. Words not in vocab are left out."""
    raise NotImplementedError


def encode_labels(rows):
    """Task 1: a tensor of the rows' lessons as numbers, LABELS.index(lesson) for each row."""
    raise NotImplementedError


def linear_by_hand(x, weight, bias):
    """Task 1: what nn.Linear computes, written by hand: x @ weight.T + bias."""
    raise NotImplementedError


class LessonFinder(nn.Module):
    """Task 2: bag of words -> a hidden layer of `hidden` numbers (ReLU) -> one score per
    lesson. Task 4 adds dropout."""

    def __init__(self, vocab_size, hidden=HIDDEN, dropout=DROPOUT):
        super().__init__()
        raise NotImplementedError

    def forward(self, x):
        raise NotImplementedError


def make_optimizer(model, lr=LR, weight_decay=WEIGHT_DECAY):
    """Task 2: an AdamW optimiser for the model's weights."""
    raise NotImplementedError


def train_epoch(model, optimizer, x, y, batch_size=BATCH_SIZE):
    """Task 2: one epoch: every question once, in a random order, in mini-batches of
    batch_size. Give back the average loss over the epoch's questions."""
    raise NotImplementedError


def fit(model, optimizer, train, val=None, epochs=EPOCHS, batch_size=BATCH_SIZE,
        patience=PATIENCE, seed=SEED):
    """Task 2: train for `epochs` epochs. train (and val) are (x, y) pairs of tensors. Give back
    the history: one dict per epoch, {"epoch": 1, "train_loss": ...}.
    Task 3: with val, each dict also has "train_acc", "val_loss" and "val_acc".
    Task 4: with patience, stop early, and keep the best epoch's weights."""
    raise NotImplementedError


def stratified_split(rows, val_share=VAL_SHARE, seed=SEED):
    """Task 3: (train, val): for each lesson in LABELS, shuffle its rows with one
    random.Random(seed), and put the first round(len * val_share) of them in val."""
    raise NotImplementedError


def evaluate(model, x, y):
    """Task 3: (loss, accuracy) of the model on x and y, in eval mode, with no gradients."""
    raise NotImplementedError


def predict(model, vocab, texts):
    """Task 5: the model's lesson (a slug from LABELS) for each text."""
    raise NotImplementedError


def label_with_model(questions, batch_size=LABEL_BATCH):
    """Task 5: ask the model which lesson answers each question, batch_size questions per
    request. Give back {question id: lesson}, keeping only valid labels."""
    raise NotImplementedError


def agreement(ours, theirs):
    """Task 5: the share of the questions in both {id: lesson} dicts given the same lesson."""
    raise NotImplementedError


def add_labelled(rows, questions, labels):
    """Task 5: a new list: rows, then one training row for each question that has a label."""
    raise NotImplementedError


def save_checkpoint(path, model, optimizer, epoch, vocab):
    """Task 6 (optional): save the model's and the optimiser's state, the epoch and the
    vocabulary to path, with torch.save."""
    raise NotImplementedError


def load_checkpoint(path, hidden=HIDDEN, dropout=DROPOUT):
    """Task 6 (optional): load what save_checkpoint saved. Give back
    (model, optimizer, epoch, vocab)."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Ready-made: the model API (Task 5)

# Task 5: the request's text. Fill in {lessons} and {questions} with str.format.
LABEL_PROMPT = (
    "Which of these lessons answers each question below? The lessons: {lessons}.\n"
    "Reply with JSON only, a label for every question, with the question's id, like this:\n"
    '{{"labels": [{{"id": "n01", "lesson": "git-commits"}}]}}\n\n'
    "{questions}")

# Task 5: the JSON schema the reply must follow, sent as response_format.
LABEL_SCHEMA = {
    "type": "json_schema",
    "json_schema": {
        "name": "lesson_labels",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "labels": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "id": {"type": "string"},
                            "lesson": {"type": "string", "enum": LABELS},
                        },
                        "required": ["id", "lesson"],
                        "additionalProperties": False,
                    },
                },
            },
            "required": ["labels"],
            "additionalProperties": False,
        },
    },
}


class ModelAPIError(Exception):
    """The settings are missing, or the model API said no."""


def settings():
    """LLM_BASE_URL, LLM_API_KEY and LLM_MODEL, from the environment (.env, see above)."""
    missing = [name for name in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")
               if not os.environ.get(name)]
    if missing:
        raise ModelAPIError(f"{', '.join(missing)} isn't set. Copy .env.example to .env in "
                            "work/llm-training-basics/ (see the lesson).")
    return os.environ["LLM_BASE_URL"].rstrip("/"), os.environ["LLM_API_KEY"], os.environ["LLM_MODEL"]


def post(body):
    """One request to the model API. A rate-limited request (429) is sent again, after the wait
    the API asks for (Retry-After), or 2, 4, 8... seconds."""
    base_url, key, _ = settings()
    for attempt in range(1, TRIES + 1):
        response = httpx.post(f"{base_url}/chat/completions", json=body, timeout=120,
                              headers={"Authorization": f"Bearer {key}"})
        if response.status_code != 429 or attempt == TRIES:
            return response
        try:
            wait = float(response.headers["Retry-After"])
        except (KeyError, ValueError):
            wait = 2 ** attempt
        print(f"rate-limited (429): waiting {wait:g} seconds, then trying again", file=sys.stderr)
        time.sleep(wait)


def chat(messages, response_format=None):
    """Send messages to the model; give back the reply's text. If the API refuses the
    response_format (400), it asks once more without it: the prompt asks for JSON anyway."""
    body = {"model": settings()[2], "messages": messages, "temperature": 0}
    if response_format is not None:
        body["response_format"] = response_format
    response = post(body)
    if response.status_code == 400 and response_format is not None:
        print("The API answered 400 to the request with the JSON schema (some models don't take "
              "one): asking again without it.", file=sys.stderr)
        del body["response_format"]
        response = post(body)
    if response.is_error:
        raise ModelAPIError(f"the model API answered {response.status_code}: {response.text}")
    return response.json()["choices"][0]["message"]["content"] or ""


def parse_json(text):
    """The JSON in a reply, also when a model wraps it in ```json ... ``` fences."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        text = text.rsplit("```", 1)[0]
    return json.loads(text)


# ---------------------------------------------------------------------------------------------
# Ready-made: running it

TASK_OF = {"build_vocab": 1, "bag_of_words": 1, "encode_labels": 1, "linear_by_hand": 1,
           "__init__": 2, "forward": 2, "make_optimizer": 2, "train_epoch": 2, "fit": 2,
           "stratified_split": 3, "evaluate": 3, "predict": 5, "label_with_model": 5,
           "agreement": 5, "add_labelled": 5, "save_checkpoint": 6, "load_checkpoint": 6}


def not_written(err):
    """Which of your functions raised NotImplementedError, for the message."""
    name = traceback.extract_tb(err.__traceback__)[-1].name
    shown = "LessonFinder" if name in ("__init__", "forward") else f"{name}()"
    return f"{shown} isn't written yet (Task {TASK_OF.get(name, '?')})."


def features(rows, vocab):
    """(x, y) for some rows: their bags of words and their lessons as numbers."""
    return bag_of_words([row["question"] for row in rows], vocab), encode_labels(rows)


def show_history(history, width=30):
    """The loss for each epoch as a table and a text chart: t marks the training loss, v the
    validation loss, on a line from 0 (left) to the highest loss (right)."""
    has_val = "val_loss" in history[0]
    top = max(max(h["train_loss"], h.get("val_loss", 0)) for h in history)
    best = min(history, key=lambda h: h["val_loss"])["epoch"] if has_val else None
    step = max(1, math.ceil(len(history) / 20))
    shown = {1, len(history), best} | set(range(step, len(history) + 1, step))
    head = "epoch  train loss" + ("  val loss  train acc  val acc" if has_val else "")
    print(f"{head}   0{' ' * (width - 2)}{top:.1f}")
    for h in history:
        if h["epoch"] not in shown:
            continue
        line = [" "] * width
        spots = {"t": h["train_loss"]} | ({"v": h["val_loss"]} if has_val else {})
        for mark, loss in spots.items():
            spot = min(width - 1, round(loss / top * (width - 1)))
            line[spot] = "*" if line[spot] != " " else mark
        numbers = f"{h['epoch']:5d}  {h['train_loss']:10.2f}"
        if has_val:
            numbers += f"  {h['val_loss']:8.2f}  {h['train_acc']:9.2f}  {h['val_acc']:7.2f}"
        note = "  <- lowest val loss" if h["epoch"] == best else ""
        print(f"{numbers}   |{''.join(line)}|{note}")
    print("(t = training loss, v = validation loss, * = both)" if has_val else "(t = training loss)")


def train_model(train_rows, val_rows, args):
    """Build the vocabulary and the model, and fit it. Gives back (model, optimizer, vocab,
    history, val), where val is None before Task 3."""
    vocab = build_vocab(train_rows)
    train = features(train_rows, vocab)
    val = features(val_rows, vocab) if val_rows else None
    torch.manual_seed(SEED)  # the same starting weights every run
    model = LessonFinder(len(vocab), args.hidden, args.dropout)
    optimizer = make_optimizer(model, args.lr, args.weight_decay)
    history = fit(model, optimizer, train, val, epochs=args.epochs, batch_size=args.batch_size,
                  patience=args.patience, seed=SEED)
    return model, optimizer, vocab, history, val


def split_rows(rows):
    """(train, val), or (rows, []) before Task 3."""
    try:
        return stratified_split(rows, VAL_SHARE, SEED)
    except NotImplementedError:
        return rows, []


def train_and_report(args):
    rows = load_questions("train")
    held_out = load_questions("held_out")
    print(f"{len(rows)} training questions ({len(held_out)} more are held out, "
          "untouched until Task 4's --final)")
    train_rows, val_rows = split_rows(rows)
    vocab = build_vocab(train_rows)
    x, y = features(train_rows, vocab)
    print(f"Vocabulary: {len(vocab)} words, from the {len(train_rows)} questions it trains on")
    print(f"x: {tuple(x.shape)} {x.dtype}, y: {tuple(y.shape)} {y.dtype}")
    if val_rows:
        print(f"Validation: {len(val_rows)} questions, kept out of training")
    start = time.perf_counter()
    model, optimizer, vocab, history, val = train_model(train_rows, val_rows, args)
    seconds = time.perf_counter() - start
    weights = sum(p.numel() for p in model.parameters())
    print(f"Model: {len(vocab)} words -> {args.hidden} hidden -> {len(LABELS)} lessons, "
          f"{weights:,} weights. Trained {len(history)} epochs in {seconds:.1f} seconds.")
    print()
    show_history(history)
    LOSS_LOG.write_text(json.dumps([{k: round(v, 4) for k, v in h.items()} for h in history],
                                   indent=1) + "\n")
    print(f"Saved the loss for every epoch to work/llm-training-basics/{LOSS_LOG.name}")
    if val is not None and args.patience is not None and len(history) < args.epochs:
        best = min(history, key=lambda h: h["val_loss"])
        print(f"Stopped early: the validation loss hadn't improved for {args.patience} epochs. "
              f"Kept the weights of epoch {best['epoch']} (val loss {best['val_loss']:.2f}).")
    return model, optimizer, vocab, history, val, held_out


def final(args):
    """Task 4: train with your settings, then score the held-out questions, once."""
    if args.patience is None:
        print("Task 4: set PATIENCE (early stopping) at the top of train.py before --final.")
        return 1
    if RESULTS.exists():
        print("results.json already holds a held-out score. The held-out questions are scored "
              "once: scoring again after a change, and keeping the better number, is tuning on "
              "them. If you really must start over, delete results.json first.")
        return 1
    model, optimizer, vocab, history, val, held_out = train_and_report(args)
    if val is None:
        print("Task 3 isn't written yet: --final needs a validation set.")
        return 1
    val_loss, val_acc = evaluate(model, *val)
    _, held_out_acc = evaluate(model, *features(held_out, vocab))
    best = min(history, key=lambda h: h["val_loss"])["epoch"]
    record = {"config": {"hidden": args.hidden, "epochs": args.epochs, "batch_size": args.batch_size,
                         "lr": args.lr, "weight_decay": args.weight_decay, "dropout": args.dropout,
                         "patience": args.patience, "seed": SEED, "val_share": VAL_SHARE},
              "vocab_size": len(vocab), "epochs_run": len(history), "best_epoch": best,
              "val_loss": round(val_loss, 4), "val_acc": round(val_acc, 4),
              "held_out_acc": round(held_out_acc, 4),
              "held_out_right": round(held_out_acc * len(held_out)),
              "held_out_questions": len(held_out)}
    RESULTS.write_text(json.dumps(record, indent=2) + "\n")
    print()
    print(f"Validation accuracy: {val_acc:.2f} ({len(val[1])} questions)")
    print(f"Held-out accuracy:   {held_out_acc:.2f} ({record['held_out_right']} of "
          f"{len(held_out)} questions), scored once")
    print(f"Saved in work/llm-training-basics/{RESULTS.name}")
    return 0


def label(args):
    """Task 5: a model labels the new questions; compare, add them to training, retrain."""
    rows = load_questions("train")
    train_rows, val_rows = split_rows(rows)
    if not val_rows:
        print("Task 3 isn't written yet: --label needs a validation set.")
        return 1
    model, _, vocab, _, val = train_model(train_rows, val_rows, args)
    _, before = evaluate(model, *val)
    questions = load_new_questions()
    ours = dict(zip([q["id"] for q in questions], predict(model, vocab, [q["question"] for q in questions])))
    print(f"Asking the model to label {len(questions)} new questions, {LABEL_BATCH} at a time...")
    theirs = label_with_model(questions)
    print()
    print(f"{'id':<5}{'your tiny model':<18}{'the model':<18}question")
    for q in questions:
        mark = "" if ours[q["id"]] == theirs.get(q["id"]) else "  <- differ"
        print(f"{q['id']:<5}{ours[q['id']]:<18}{theirs.get(q['id'], '(no label)'):<18}"
              f"{q['question'][:50]}{mark}")
    print()
    print(f"Labels the model gave: {len(theirs)} of {len(questions)}. "
          f"Agreement with your tiny model: {agreement(ours, theirs):.2f}")
    more = add_labelled(train_rows, questions, theirs)
    model, _, vocab, _, val = train_model(more, val_rows, args)
    _, after = evaluate(model, *val)
    print(f"Validation accuracy ({len(val_rows)} questions): {before:.2f} before, {after:.2f} "
          f"after training on {len(more) - len(train_rows)} more questions")
    return 0


def save(args):
    """Task 6 (optional): train, save a checkpoint, load it back, and compare predictions."""
    model, optimizer, vocab, history, val, _ = train_and_report(args)
    texts = [q["question"] for q in load_new_questions()]
    save_checkpoint(CHECKPOINT, model, optimizer, len(history), vocab)
    loaded, _, epoch, loaded_vocab = load_checkpoint(CHECKPOINT, args.hidden, args.dropout)
    same = predict(model, vocab, texts) == predict(loaded, loaded_vocab, texts)
    print()
    print(f"Saved a checkpoint after epoch {epoch} to work/llm-training-basics/checkpoints/"
          f"{CHECKPOINT.name} ({CHECKPOINT.stat().st_size // 1024} KB).")
    print(f"Loaded it back: the same predictions for the {len(texts)} new questions: {same}")
    return 0


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Train the bag-of-words lesson finder.")
    parser.add_argument("--epochs", type=int, default=EPOCHS)
    parser.add_argument("--hidden", type=int, default=HIDDEN)
    parser.add_argument("--batch-size", type=int, default=BATCH_SIZE)
    parser.add_argument("--lr", type=float, default=LR)
    parser.add_argument("--weight-decay", type=float, default=WEIGHT_DECAY)
    parser.add_argument("--dropout", type=float, default=DROPOUT)
    parser.add_argument("--patience", type=int, default=PATIENCE)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--final", action="store_true", help="Task 4: score held-out, once")
    mode.add_argument("--label", action="store_true", help="Task 5: a model labels new questions")
    mode.add_argument("--save", action="store_true", help="Task 6: save and reload a checkpoint")
    return parser.parse_args(argv)


def main(argv):
    args = parse_args(argv)
    try:
        if args.final:
            return final(args)
        if args.label:
            return label(args)
        if args.save:
            return save(args)
        train_and_report(args)
        return 0
    except NotImplementedError as err:
        print(not_written(err))
        return 1


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    sys.exit(main(sys.argv[1:]))
