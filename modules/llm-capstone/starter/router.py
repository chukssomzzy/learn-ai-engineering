"""Task 3: train the router, a small classifier that names the lesson a question is about.

MiniLM (all-MiniLM-L6-v2, 22 million parameters) gets a new head with one output per lesson,
and every weight is trained (a full fine-tune) on the lesson finder's train questions, on the
CPU. Run it once:

    uv run python work/llm-capstone/router.py

It prints the held-out accuracy before and after, and writes three things:

- router.json: the loss log and the results. Commit it.
- router_eval.json: the router's pick for every question in evalset.jsonl. Commit it: CI scores
  routing from it (Task 9), because CI has no weights.
- router/: the weights (about 90 MB). Your .gitignore keeps them out of Git.

pipeline.py never imports this file at the top: only when routing is on, so the API you serve
(and its image) never needs PyTorch unless it routes.
"""

import argparse
import json
import random
import sys
import time
from pathlib import Path

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

HERE = Path(__file__).resolve().parent  # work/llm-capstone/
ROOT = HERE.parent.parent  # the course folder
DATA = ROOT / "data" / "finetune-questions.jsonl"  # the lesson finder's questions
EVALSET = HERE / "evalset.jsonl"  # the eval set (Task 9)
RESULTS = HERE / "router.json"  # the loss log and the results: commit it
EVAL_RESULTS = HERE / "router_eval.json"  # the router's picks on the eval set: commit it
WEIGHTS = HERE / "router"  # the trained weights: your .gitignore keeps them out

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
LABELS = ["git-branches", "git-commits", "git-conflicts", "git-undo",
          "python-dicts", "python-errors", "python-functions", "python-testing"]
EPOCHS = 8  # passes over the train questions
BATCH_SIZE = 16  # questions per training step
LEARNING_RATE = 5e-5  # small: every weight of the model moves
MAX_LENGTH = 64  # tokens; the longest question is shorter
SEED = 0


# ---------------------------------------------------------------------------------------------
# Ready-made: reading the data


def load_questions(split):
    """The rows of data/finetune-questions.jsonl whose split is "train" or "held_out"."""
    with open(DATA, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    return [row for row in rows if row["split"] == split]


def load_evalset(path=None):
    """The eval set's questions that have a lesson (the off-topic ones have none)."""
    with open(path or EVALSET, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    return [row for row in rows if row["lesson"]]


# ---------------------------------------------------------------------------------------------
# Your code


def load_router():
    """Task 3: MiniLM with a new head of len(LABELS) outputs, named by LABELS, in float32.
    Give back (tokenizer, model)."""
    raise NotImplementedError


def encode(tokenizer, questions):
    """Task 3: the questions as one batch of tensors, padded to the longest, cut at MAX_LENGTH."""
    raise NotImplementedError


def predict(model, tokenizer, questions):
    """Task 3: for each question, (the lesson the model picks, its confidence): the confidence is
    the softmax probability of that lesson, from 0 to 1."""
    raise NotImplementedError


def accuracy(model, tokenizer, rows):
    """Task 3: the share of rows (0 to 1) whose lesson the model picks."""
    raise NotImplementedError


def train_router(train, held_out, epochs=EPOCHS, batch_size=BATCH_SIZE,
                 learning_rate=LEARNING_RATE, seed=SEED):
    """Task 3: fine-tune a fresh router on `train`, and give back (model, tokenizer, results):
    results has "before" and "after" (accuracy on held_out), "epochs", "steps", "loss_log" (the
    loss of every step) and "seconds"."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Ready-made: the eval set's record, loading the router again, and the script


def evaluate_evalset(model, tokenizer, rows):
    """The router's pick for each eval question, and the share it gets right."""
    picks = predict(model, tokenizer, [row["question"] for row in rows])
    predictions = [{"id": row["id"], "question": row["question"], "lesson": row["lesson"],
                    "predicted": lesson, "confidence": round(float(confidence), 4)}
                   for row, (lesson, confidence) in zip(rows, picks)]
    right = sum(p["predicted"] == p["lesson"] for p in predictions)
    return {"model": MODEL, "revision": REVISION, "accuracy": round(right / len(rows), 4),
            "predictions": predictions}


def predictor(folder=WEIGHTS):
    """The trained router, loaded from `folder`, as a function: predict(question) gives back
    (lesson, confidence). pipeline.py's answer() takes it as `predict`."""
    torch.set_num_threads(2)
    tokenizer = AutoTokenizer.from_pretrained(folder)
    model = AutoModelForSequenceClassification.from_pretrained(folder, dtype=torch.float32)
    model.eval()

    def predict_one(question):
        return predict(model, tokenizer, [question])[0]

    return predict_one


def main():
    parser = argparse.ArgumentParser(description="Train MiniLM to name a question's lesson.")
    parser.add_argument("--epochs", type=int, default=EPOCHS, help=f"default {EPOCHS}")
    args = parser.parse_args()
    train, held_out = load_questions("train"), load_questions("held_out")
    print(f"{len(train)} train questions, {len(held_out)} held out, {len(LABELS)} lessons")
    model, tokenizer, results = train_router(train, held_out, epochs=args.epochs)
    print(f"held-out accuracy: {results['before']:.1%} before, {results['after']:.1%} after "
          f"{results['steps']} steps ({results['seconds']} s)")
    RESULTS.write_text(json.dumps(results, indent=1) + "\n")
    record = {**evaluate_evalset(model, tokenizer, load_evalset()),
              "held_out_accuracy": results["after"]}
    EVAL_RESULTS.write_text(json.dumps(record, indent=1) + "\n")
    print(f"eval set: {record['accuracy']:.1%} of {len(record['predictions'])} questions routed "
          "to their lesson")
    model.save_pretrained(WEIGHTS)
    tokenizer.save_pretrained(WEIGHTS)
    print(f"wrote {RESULTS.name} and {EVAL_RESULTS.name}; the weights are in {WEIGHTS.name}/ "
          "(not for Git)")


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    main()
