"""Task 2: LoRA on SmolLM2-135M, with the loss on the completion only, in your own PyTorch loop.

The model stays frozen; PEFT adds small LoRA matrices beside its attention layers, and only
those train. Run it (about 1.5 minutes on the course's Mac, 5 on a free 2-core Codespace):

    uv run python work/llm-finetune/lora.py

Try it on a few steps first: `--steps 10`. It writes adapter/ (the LoRA weights, about 3.7 MB,
which you commit), lora_config.json (the settings) and lora_log.json (the loss of every step).
"""

import argparse
import json
import random
import sys
import time
from pathlib import Path

import torch
from peft import LoraConfig, get_peft_model
from transformers import AutoModelForCausalLM, AutoTokenizer

HERE = Path(__file__).parent  # work/llm-finetune/
ROOT = HERE.parent.parent  # the course folder
DATA = ROOT / "data" / "finetune-questions.jsonl"  # the lesson finder's questions
ADAPTER = HERE / "adapter"  # the trained LoRA weights: commit them
CONFIG_FILE = HERE / "lora_config.json"  # the settings of the run: commit it
LOG_FILE = HERE / "lora_log.json"  # the loss of every step: commit it

MODEL = "HuggingFaceTB/SmolLM2-135M"
REVISION = "93efa2f097d58c2a74874c7e644dbc9b0cee75a2"

# The training format, character for character as "Fine-tuning vs RAG, and the data" saved it.
PROMPT = "Question: {question}\nReply with JSON naming the lesson that answers it.\nJSON:"

STEPS = 300  # training steps
BATCH_SIZE = 4  # examples per step
LEARNING_RATE = 5e-4
LORA_R = 8  # the rank: how many columns each LoRA matrix has
LORA_ALPHA = 16  # LoRA's output is scaled by alpha / r
LORA_DROPOUT = 0.05
TARGET_MODULES = ["q_proj", "k_proj", "v_proj", "o_proj"]  # the attention layers
MAX_LENGTH = 128  # tokens; the longest example has 68
SEED = 0
IGNORE = -100  # a label PyTorch's loss skips


# ---------------------------------------------------------------------------------------------
# Ready-made: reading the data, and putting examples together into a batch


def load_questions(split):
    """The rows of data/finetune-questions.jsonl whose split is "train" or "held_out"."""
    with open(DATA, encoding="utf-8") as f:
        rows = [json.loads(line) for line in f if line.strip()]
    return [row for row in rows if row["split"] == split]


def make_batch(examples):
    """Examples from build_example(), stacked into tensors, without the padding columns that no
    example in the batch needs (so a batch of short examples trains faster)."""
    batch = {key: torch.tensor([example[key] for example in examples])
             for key in ("input_ids", "attention_mask", "labels")}
    width = int(batch["attention_mask"].sum(dim=1).max())
    return {key: value[:, :width] for key, value in batch.items()}


# ---------------------------------------------------------------------------------------------
# Your code


def load_base():
    """Task 2: SmolLM2-135M at REVISION, in float32, as (tokenizer, model). SmolLM2 has no pad
    token: use its end-of-text token."""
    raise NotImplementedError


def completion_for(tokenizer, lesson):
    """Task 2: what the model should write after the prompt: a space, the lesson as JSON, and
    the end-of-text token."""
    raise NotImplementedError


def build_example(tokenizer, question, lesson, max_length=MAX_LENGTH):
    """Task 2: one training example, as a dict of three lists of max_length numbers:
    "input_ids" (the prompt's tokens, the completion's, then padding), "attention_mask" (1 for
    a real token, 0 for padding) and "labels" (the completion's tokens; IGNORE for the prompt
    and the padding, so the loss counts the completion only)."""
    raise NotImplementedError


def add_lora(model, r=LORA_R, alpha=LORA_ALPHA, dropout=LORA_DROPOUT):
    """Task 2: the model with LoRA matrices on TARGET_MODULES (PEFT's get_peft_model)."""
    raise NotImplementedError


def train_lora(train, steps=STEPS, batch_size=BATCH_SIZE, learning_rate=LEARNING_RATE, seed=SEED):
    """Task 2: LoRA-train SmolLM2 on the `train` rows for `steps` steps, and give back
    (model, tokenizer, losses): the trained model, and the loss of every step."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Ready-made: the script


def main():
    parser = argparse.ArgumentParser(description="LoRA-train SmolLM2-135M as a lesson finder.")
    parser.add_argument("--steps", type=int, default=STEPS, help=f"default {STEPS}")
    args = parser.parse_args()
    train = load_questions("train")
    config = {"model": MODEL, "revision": REVISION, "train_rows": len(train),
              "steps": args.steps, "batch_size": BATCH_SIZE, "learning_rate": LEARNING_RATE,
              "r": LORA_R, "alpha": LORA_ALPHA, "dropout": LORA_DROPOUT,
              "target_modules": TARGET_MODULES, "max_length": MAX_LENGTH, "seed": SEED}
    print(f"{len(train)} train questions, {args.steps} steps of {BATCH_SIZE}")
    start = time.perf_counter()
    model, tokenizer, losses = train_lora(train, steps=args.steps)
    seconds = round(time.perf_counter() - start, 1)
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    total = sum(p.numel() for p in model.parameters())
    model.save_pretrained(ADAPTER, save_embedding_layers=False)
    CONFIG_FILE.write_text(json.dumps(config, indent=1) + "\n")
    LOG_FILE.write_text(json.dumps({"steps": len(losses), "seconds": seconds,
                                    "trainable_parameters": trainable,
                                    "all_parameters": total, "loss_log": losses}, indent=1) + "\n")
    size = (ADAPTER / "adapter_model.safetensors").stat().st_size
    print(f"trained in {seconds} s; adapter saved to {ADAPTER.name}/ ({size / 1e6:.1f} MB)")


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    main()
