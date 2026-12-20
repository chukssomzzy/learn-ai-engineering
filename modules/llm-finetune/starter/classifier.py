"""Task 1: fine-tune a small classifier on the CPU.

MiniLM (all-MiniLM-L6-v2, 22 million parameters) gets a new head with one output per lesson,
and every weight is trained (a full fine-tune) on the lesson finder's train questions. Run it:

    uv run python work/llm-finetune/classifier.py

It prints the held-out accuracy before and after, and writes classifier.json (the loss log and
the results, which you commit) and classifier/ (the weights, which your .gitignore keeps out).
"""

import argparse
import json
import random
import sys
import time
from pathlib import Path

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

HERE = Path(__file__).parent  # work/llm-finetune/
ROOT = HERE.parent.parent  # the course folder
DATA = ROOT / "data" / "finetune-questions.jsonl"  # the lesson finder's questions
RESULTS = HERE / "classifier.json"  # the loss log and the results: commit it
WEIGHTS = HERE / "classifier"  # the fine-tuned weights: your .gitignore keeps them out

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


# ---------------------------------------------------------------------------------------------
# Your code


def load_classifier():
    """Task 1: MiniLM with a new head of len(LABELS) outputs, named by LABELS, in float32.
    Give back (tokenizer, model)."""
    raise NotImplementedError


def encode(tokenizer, questions):
    """Task 1: the questions as one batch of tensors, padded to the longest, cut at MAX_LENGTH."""
    raise NotImplementedError


def predict(model, tokenizer, questions):
    """Task 1: the lesson the model picks for each question (a list of LABELS names)."""
    raise NotImplementedError


def accuracy(model, tokenizer, rows):
    """Task 1: the share of rows (0 to 1) whose lesson the model picks."""
    raise NotImplementedError


def train_classifier(train, held_out, epochs=EPOCHS, batch_size=BATCH_SIZE,
                     learning_rate=LEARNING_RATE, seed=SEED):
    """Task 1: fine-tune a fresh classifier on `train`, and give back (model, tokenizer, results):
    results has "before" and "after" (accuracy on held_out), "epochs", "steps", "loss_log" (the
    loss of every step) and "seconds"."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Ready-made: the script


def main():
    parser = argparse.ArgumentParser(description="Fine-tune MiniLM to name a question's lesson.")
    parser.add_argument("--epochs", type=int, default=EPOCHS, help=f"default {EPOCHS}")
    args = parser.parse_args()
    train, held_out = load_questions("train"), load_questions("held_out")
    print(f"{len(train)} train questions, {len(held_out)} held out, {len(LABELS)} lessons")
    model, tokenizer, results = train_classifier(train, held_out, epochs=args.epochs)
    print(f"held-out accuracy: {results['before']:.1%} before, {results['after']:.1%} after "
          f"{results['steps']} steps ({results['seconds']} s)")
    RESULTS.write_text(json.dumps(results, indent=1) + "\n")
    model.save_pretrained(WEIGHTS)
    tokenizer.save_pretrained(WEIGHTS)
    print(f"wrote {RESULTS.name}; the weights are in {WEIGHTS.name}/ (not for Git)")


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    main()
