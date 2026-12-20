"""Task 3: evaluate base vs tuned on the held-out questions, in exactly the training format.

Scores three models on every held-out question: the base model with no examples (zero-shot),
the base model with three examples in the prompt (3-shot, the honest baseline) and the base
model with your adapter (tuned). Then the tuned model again, asked in other words. Run it:

    uv run python work/llm-finetune/evaluate.py

It prints a table and writes eval.json (commit it). `--limit 10` scores 10 questions only, to
try it quickly (it doesn't write eval.json then).
"""

import argparse
import json
import sys
from pathlib import Path

import torch
from peft import PeftModel

from lora import ADAPTER, PROMPT, load_base, load_questions

HERE = Path(__file__).parent  # work/llm-finetune/
RESULTS = HERE / "eval.json"  # the scores, and every answer: commit it

MAX_NEW_TOKENS = 16  # the longest right answer, {"lesson": "python-functions"}, is 11 tokens
BATCH_SIZE = 16  # questions generated at once
SHOTS = 3  # examples in the base model's few-shot prompt
# The same question, worded differently from the format the adapter was trained on.
OTHER_PROMPT = "Which lesson answers this question? {question}\nAnswer in JSON:"


# ---------------------------------------------------------------------------------------------
# Ready-made: generating answers


def generate(model, tokenizer, prompts, max_new_tokens=MAX_NEW_TOKENS):
    """What the model writes after each prompt (greedy: always the likeliest next token), as a
    list of texts. Prompts are padded on the left, so each one ends where its answer starts."""
    model.eval()
    tokenizer.padding_side = "left"
    texts = []
    for start in range(0, len(prompts), BATCH_SIZE):
        batch = tokenizer(prompts[start:start + BATCH_SIZE], return_tensors="pt", padding=True)
        with torch.no_grad():
            out = model.generate(**batch, max_new_tokens=max_new_tokens, do_sample=False,
                                 pad_token_id=tokenizer.pad_token_id)
        new = out[:, batch["input_ids"].shape[1]:]  # only the tokens after the prompt
        texts += tokenizer.batch_decode(new, skip_special_tokens=True)
    tokenizer.padding_side = "right"
    return texts


def load_tuned(adapter=ADAPTER):
    """The base model with your adapter on top, as (tokenizer, model)."""
    tokenizer, base = load_base()
    return tokenizer, PeftModel.from_pretrained(base, adapter)


# ---------------------------------------------------------------------------------------------
# Your code


def few_shot_prefix(train, shots=SHOTS):
    """Task 3: `shots` worked examples in the training format, for the base model's prompt: for
    each of the first `shots` lessons (sorted), the first train row with that lesson, as the
    prompt, then its completion (with no end-of-text token), then a blank line."""
    raise NotImplementedError


def parse_lesson(text):
    """Task 3: the lesson named by a generated answer, or None. Only the first line counts; it
    must be a JSON object with a "lesson" text."""
    raise NotImplementedError


def score(model, tokenizer, rows, prefix="", prompt=PROMPT):
    """Task 3: ask the model about each row, and give back a dict: "valid_json" and
    "lesson_accuracy" (shares of the rows, 0 to 1, rounded to 3 places) and "answers" (the
    lesson parse_lesson() read for each row's id, or None)."""
    raise NotImplementedError


def evaluate(train, held_out, adapter=ADAPTER):
    """Task 3: score base zero-shot, base 3-shot, tuned, and tuned with OTHER_PROMPT on
    held_out, and give back a dict of the four scores under "base_zero_shot",
    "base_three_shot", "tuned" and "tuned_other_prompt"."""
    raise NotImplementedError


# ---------------------------------------------------------------------------------------------
# Ready-made: the script


def main():
    parser = argparse.ArgumentParser(description="Score base and tuned SmolLM2 on held-out data.")
    parser.add_argument("--limit", type=int, help="score only this many held-out questions")
    args = parser.parse_args()
    train, held_out = load_questions("train"), load_questions("held_out")
    held_out = held_out[:args.limit] if args.limit else held_out
    results = evaluate(train, held_out)
    print(f"{len(held_out)} held-out questions    valid JSON   right lesson")
    for name, result in results.items():
        print(f"  {name:<22} {result['valid_json']:>10.1%} {result['lesson_accuracy']:>14.1%}")
    if args.limit:
        print("(only some questions: eval.json not written)")
        return
    record = {"held_out_ids": [row["id"] for row in held_out], **results}
    RESULTS.write_text(json.dumps(record, indent=1) + "\n")
    print(f"wrote {RESULTS.name}")


if __name__ == "__main__" and not sys.flags.interactive:  # `python -i` just loads the file
    main()
