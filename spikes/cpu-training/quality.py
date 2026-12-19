"""Quality spike: does CPU fine-tuning give a clear, gradeable gain on a real task?

Task: a beginner's question about one of the eight corpus lessons -> which lesson answers it.
- Classifier: full fine-tune of MiniLM, 8 labels. Held-out accuracy before and after.
- LoRA on SmolLM2-135M: the question -> {"lesson": ..., "answer": ...} as JSON, loss on the
  completion only. Held-out: valid JSON rate and lesson accuracy for base (zero-shot), base
  (3-shot) and tuned.

  uv run --group retrieval --with peft==0.22.0 python spikes/cpu-training/quality.py
"""
import argparse
import json
import random
import time
from pathlib import Path

import torch

HERE = Path(__file__).resolve().parent
SMOLLM = ("HuggingFaceTB/SmolLM2-135M", "93efa2f097d58c2a74874c7e644dbc9b0cee75a2")
MINILM = ("sentence-transformers/all-MiniLM-L6-v2", "1110a243fdf4706b3f48f1d95db1a4f5529b4d41")


def split(rows, held_share=0.2, seed=0):
    """Stratified by lesson, so every lesson is in both halves."""
    rng = random.Random(seed)
    train, held = [], []
    for lesson in sorted({r["lesson"] for r in rows}):
        mine = [r for r in rows if r["lesson"] == lesson]
        rng.shuffle(mine)
        cut = round(len(mine) * held_share)
        held += mine[:cut]
        train += mine[cut:]
    rng.shuffle(train)
    return train, held


def classifier(train, held, labels, epochs, batch=16):
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    repo, rev = MINILM
    tok = AutoTokenizer.from_pretrained(repo, revision=rev)
    model = AutoModelForSequenceClassification.from_pretrained(
        repo, revision=rev, dtype=torch.float32,
        id2label=dict(enumerate(labels)), label2id={l: i for i, l in enumerate(labels)})

    def accuracy():
        model.eval()
        right = 0
        with torch.no_grad():
            for i in range(0, len(held), 32):
                part = held[i:i + 32]
                enc = tok([r["question"] for r in part], padding=True, truncation=True,
                          max_length=64, return_tensors="pt")
                pred = model(**enc).logits.argmax(-1).tolist()
                right += sum(labels[p] == r["lesson"] for p, r in zip(pred, part))
        return right / len(held)

    before = accuracy()
    opt = torch.optim.AdamW(model.parameters(), lr=5e-5)
    start, steps, losses = time.perf_counter(), 0, []
    for epoch in range(epochs):
        model.train()
        rows = train[:]
        random.Random(epoch).shuffle(rows)
        for i in range(0, len(rows), batch):
            part = rows[i:i + batch]
            enc = tok([r["question"] for r in part], padding=True, truncation=True,
                      max_length=64, return_tensors="pt")
            y = torch.tensor([labels.index(r["lesson"]) for r in part])
            loss = model(**enc, labels=y).loss
            loss.backward()
            opt.step()
            opt.zero_grad()
            losses.append(round(loss.item(), 4))
            steps += 1
        print(f"  classifier epoch {epoch + 1}: held-out {accuracy():.3f}", flush=True)
    return {"accuracy_before": round(before, 3), "accuracy_after": round(accuracy(), 3),
            "steps": steps, "minutes": round((time.perf_counter() - start) / 60, 1),
            "first_losses": losses[:5], "last_losses": losses[-5:]}


PROMPT = "Question: {q}\nReply with JSON naming the lesson that answers it.\nJSON:"


FIELDS = ["lesson", "answer"]


def target(row):
    return " " + json.dumps({k: row[k] for k in FIELDS}, ensure_ascii=False)


def lora(train, held, labels, steps, batch, lr, seq_len, eval_n):
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModelForCausalLM, AutoTokenizer

    repo, rev = SMOLLM
    tok = AutoTokenizer.from_pretrained(repo, revision=rev)
    tok.pad_token = tok.pad_token or tok.eos_token
    model = AutoModelForCausalLM.from_pretrained(repo, revision=rev, dtype=torch.float32)
    held = held[:eval_n]
    shots = "".join(PROMPT.format(q=r["question"]) + target(r) + "\n\n"
                    for r in [next(t for t in train if t["lesson"] == l) for l in labels[:3]])

    def score(m, prefix=""):
        m.eval()
        valid = right = 0
        outs = []
        with torch.no_grad():
            for r in held:
                ids = tok(prefix + PROMPT.format(q=r["question"]), return_tensors="pt")
                out = m.generate(**ids, max_new_tokens=60, do_sample=False,
                                 pad_token_id=tok.pad_token_id, eos_token_id=tok.eos_token_id)
                text = tok.decode(out[0, ids["input_ids"].shape[1]:], skip_special_tokens=True)
                line = text.strip().split("\n")[0]
                outs.append(line[:120])
                try:
                    got = json.loads(line)
                    if isinstance(got, dict) and "lesson" in got:
                        valid += 1
                        right += got["lesson"] == r["lesson"]
                except json.JSONDecodeError:
                    pass
        return {"valid_json": round(valid / len(held), 3), "lesson_accuracy": round(right / len(held), 3),
                "examples": outs[:3]}

    t0 = time.perf_counter()
    base_zero = score(model)
    base_few = score(model, shots)
    eval_minutes = (time.perf_counter() - t0) / 60 / 2
    print(f"  base zero-shot {base_zero}\n  base 3-shot {base_few}", flush=True)

    examples = []
    for r in train:
        p = tok(PROMPT.format(q=r["question"]))["input_ids"]
        c = tok(target(r) + tok.eos_token)["input_ids"]
        ids = (p + c)[:seq_len]
        lab = ([-100] * len(p) + c)[:seq_len]
        examples.append((ids, lab))
    longest = max(len(e[0]) for e in examples)
    model = get_peft_model(model, LoraConfig(r=8, lora_alpha=16, lora_dropout=0.05,
                                             target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
                                             task_type="CAUSAL_LM"))
    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=lr)
    model.train()
    losses, start = [], time.perf_counter()
    for step in range(steps):
        rows = [examples[(step * batch + j) % len(examples)] for j in range(batch)]
        width = max(len(r[0]) for r in rows)
        ids = torch.tensor([r[0] + [tok.pad_token_id] * (width - len(r[0])) for r in rows])
        lab = torch.tensor([r[1] + [-100] * (width - len(r[1])) for r in rows])
        att = torch.tensor([[1] * len(r[0]) + [0] * (width - len(r[0])) for r in rows])
        loss = model(input_ids=ids, attention_mask=att, labels=lab).loss
        loss.backward()
        opt.step()
        opt.zero_grad()
        losses.append(round(loss.item(), 4))
        if (step + 1) % 25 == 0:
            print(f"  step {step + 1}: mean loss of last 25 {sum(losses[-25:]) / 25:.3f}", flush=True)
    train_minutes = (time.perf_counter() - start) / 60
    tuned = score(model)
    print(f"  tuned {tuned}", flush=True)
    return {"steps": steps, "batch": batch, "lr": lr, "longest_example_tokens": longest,
            "train_minutes": round(train_minutes, 1), "eval_minutes_per_model": round(eval_minutes, 1),
            "held_out": len(held), "base_zero_shot": base_zero, "base_three_shot": base_few,
            "tuned": tuned, "loss_first_25_mean": round(sum(losses[:25]) / 25, 3),
            "loss_last_25_mean": round(sum(losses[-25:]) / 25, 3)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(HERE / "questions.jsonl"))
    ap.add_argument("--out", default="quality-results.json")
    ap.add_argument("--steps", type=int, default=150)
    ap.add_argument("--batch", type=int, default=4)
    ap.add_argument("--lr", type=float, default=5e-4)
    ap.add_argument("--epochs", type=int, default=3)
    ap.add_argument("--eval-n", type=int, default=64)
    ap.add_argument("--skip-classifier", action="store_true")
    ap.add_argument("--skip-lora", action="store_true")
    ap.add_argument("--lesson-only", action="store_true", help="the completion is just the lesson")
    args = ap.parse_args()
    torch.manual_seed(0)
    if args.lesson_only:
        FIELDS[:] = ["lesson"]
    rows = [json.loads(l) for l in open(args.data, encoding="utf-8")]
    labels = sorted({r["lesson"] for r in rows})
    train, held = split(rows)
    results = {"rows": len(rows), "train": len(train), "held_out": len(held),
               "threads": torch.get_num_threads()}
    if not args.skip_classifier:
        print("classifier (MiniLM, full fine-tune, 8 lessons)", flush=True)
        results["classifier"] = classifier(train, held, labels, args.epochs)
        Path(args.out).write_text(json.dumps(results, indent=2) + "\n")
    if args.skip_lora:
        return
    print(f"LoRA (SmolLM2-135M, question -> JSON with {FIELDS})", flush=True)
    results["fields"] = FIELDS
    results["lora"] = lora(train, held, labels, args.steps, args.batch, args.lr, 128, args.eval_n)
    Path(args.out).write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
