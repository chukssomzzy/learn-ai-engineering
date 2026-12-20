"""Task 6 (optional): DPO on preference pairs, on top of your tuned adapter.

Each pair is a train question with two answers: the right lesson (chosen) and a wrong one
(rejected). DPO trains the model to prefer the chosen answer more than a frozen copy of the
tuned model (the reference) does. Run it (about 1.5 minutes on a laptop):

    uv run python work/llm-finetune/dpo.py

`--steps 5` tries it quickly. It writes dpo_log.json (commit it). The DPO adapter itself isn't
saved: this task is about seeing what DPO does.
"""

import argparse
import json
import random
import sys
import time
from pathlib import Path

import torch
import torch.nn.functional as F
from peft import PeftModel

from evaluate import score
from lora import ADAPTER, build_example, load_base, load_questions, make_batch

HERE = Path(__file__).parent  # work/llm-finetune/
LOG_FILE = HERE / "dpo_log.json"  # the loss and reward accuracy of every step: commit it

STEPS = 100  # training steps
BATCH_SIZE = 4  # pairs per step
LEARNING_RATE = 1e-5  # fifty times smaller than LoRA's: DPO only nudges a tuned model
BETA = 0.1  # how far the model may move from the reference: smaller lets it move further
SEED = 0
LESSONS = ["git-branches", "git-commits", "git-conflicts", "git-undo",
           "python-dicts", "python-errors", "python-functions", "python-testing"]


# ---------------------------------------------------------------------------------------------
# Ready-made: the pairs, and the model to train


def make_pairs(rows, seed=SEED):
    """One preference pair per row: its question, the right lesson (chosen) and another lesson
    picked at random (rejected)."""
    rng = random.Random(seed)
    return [{"question": row["question"], "chosen": row["lesson"],
             "rejected": rng.choice([lesson for lesson in LESSONS if lesson != row["lesson"]])}
            for row in rows]


def load_trainable_tuned(adapter=ADAPTER):
    """The base model with your adapter, whose LoRA weights train again, as (tokenizer, model)."""
    tokenizer, base = load_base()
    return tokenizer, PeftModel.from_pretrained(base, adapter, is_trainable=True)


def pair_batch(tokenizer, pairs):
    """The pairs as one batch: every chosen example first, then every rejected one."""
    examples = [build_example(tokenizer, p["question"], p["chosen"]) for p in pairs]
    examples += [build_example(tokenizer, p["question"], p["rejected"]) for p in pairs]
    return make_batch(examples)


# ---------------------------------------------------------------------------------------------
# Your code


def sequence_logprob(model, batch):
    """Task 6: for each example in the batch, the sum of the log-probabilities the model gives
    the completion's tokens (where labels isn't -100), as a tensor of one number per example."""
    raise NotImplementedError


def dpo_loss(policy_chosen, policy_rejected, ref_chosen, ref_rejected, beta=BETA):
    """Task 6: DPO's loss for a batch of pairs, from four tensors of log-probabilities, and the
    share of pairs whose chosen answer gained more than the rejected one. Give back
    (loss, reward_accuracy): loss a tensor, reward_accuracy a float."""
    raise NotImplementedError


def train_dpo(pairs, steps=STEPS, batch_size=BATCH_SIZE, learning_rate=LEARNING_RATE,
              beta=BETA, seed=SEED):
    """Task 6: DPO-train the tuned model on the pairs, and give back (model, tokenizer, log):
    log has "loss_log" and "reward_accuracy_log", one number per step."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Ready-made: the script


def main():
    parser = argparse.ArgumentParser(description="DPO on lesson-finder preference pairs.")
    parser.add_argument("--steps", type=int, default=STEPS, help=f"default {STEPS}")
    args = parser.parse_args()
    pairs = make_pairs(load_questions("train"))
    print(f"{len(pairs)} pairs; {args.steps} steps of {BATCH_SIZE}, beta {BETA}")
    start = time.perf_counter()
    model, tokenizer, log = train_dpo(pairs, steps=args.steps)
    seconds = round(time.perf_counter() - start, 1)
    held_out = load_questions("held_out")
    after = score(model, tokenizer, held_out)
    print(f"held-out after DPO: valid JSON {after['valid_json']:.1%}, right lesson "
          f"{after['lesson_accuracy']:.1%} ({seconds} s of training)")
    LOG_FILE.write_text(json.dumps({
        "steps": len(log["loss_log"]), "batch_size": BATCH_SIZE, "learning_rate": LEARNING_RATE,
        "beta": BETA, "pairs": len(pairs), "seconds": seconds,
        "held_out_after": {k: after[k] for k in ("valid_json", "lesson_accuracy")}, **log},
        indent=1) + "\n")
    print(f"wrote {LOG_FILE.name}")


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    main()
