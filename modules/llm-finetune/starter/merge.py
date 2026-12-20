"""Task 4: save and merge the adapter.

Folds your LoRA adapter into the base model's weights (PEFT's merge_and_unload), saves the
merged model to merged/ (about 540 MB, which your .gitignore keeps out), loads it back, and
checks that it gives the same answers as the base model with the adapter. Run it:

    uv run python work/llm-finetune/merge.py

It prints the sizes and writes merge.json (commit it).
"""

import json
import sys
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

from evaluate import generate, load_tuned
from lora import ADAPTER, PROMPT, load_questions

HERE = Path(__file__).parent  # work/llm-finetune/
MERGED = HERE / "merged"  # the merged model: your .gitignore keeps it out
RESULTS = HERE / "merge.json"  # the sizes and the comparison: commit it
COMPARE = 8  # held-out questions both models answer


# ---------------------------------------------------------------------------------------------
# Your code


def merge(adapter=ADAPTER, out=MERGED):
    """Task 4: load the base model with the adapter, merge the adapter into its weights
    (merge_and_unload), save the merged model and the tokenizer to `out`, and give back the
    merged model."""
    raise NotImplementedError


def load_merged(out=MERGED):
    """Task 4: the merged model saved in `out`, loaded back as a plain transformers model, in
    float32, as (tokenizer, model)."""
    raise NotImplementedError


def compare(questions, adapter=ADAPTER, out=MERGED):
    """Task 4: the answers to `questions` (in the training format) from the base model with the
    adapter, and from the merged model in `out`, as a dict: "adapter" and "merged" (the two
    lists of answers) and "same" (how many answers are identical)."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Ready-made: the script


def main():
    merge()
    questions = [row["question"] for row in load_questions("held_out")[:COMPARE]]
    result = compare(questions)
    for question, answer in zip(questions, result["merged"]):
        print(f"  {answer.strip():<34} {question[:60]}")
    sizes = {"adapter_bytes": (ADAPTER / "adapter_model.safetensors").stat().st_size,
             "merged_bytes": (MERGED / "model.safetensors").stat().st_size}
    print(f"{result['same']} of {len(questions)} answers are the same with the adapter and merged")
    print(f"adapter: {sizes['adapter_bytes'] / 1e6:.1f} MB; merged model: "
          f"{sizes['merged_bytes'] / 1e6:.0f} MB")
    RESULTS.write_text(json.dumps({"questions": len(questions), "same": result["same"],
                                   **sizes}, indent=1) + "\n")
    print(f"wrote {RESULTS.name}; the merged model is in {MERGED.name}/ (not for Git)")


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    main()
