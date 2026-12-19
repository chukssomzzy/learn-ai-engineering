"""CPU training spike for modules 41-43: how long does real training take in a Codespace?

Run it once in a 2-core and once in a 4-core Codespace (see README.md next to this file). It
measures, on the CPU only:

1. Module 41: a tiny PyTorch training loop (an MLP on 2,000 points).
2. Module 43, part 1: a full fine-tune of a small text classifier (the course's pinned
   bge-small and MiniLM models, with a classification head), on lesson chunks labelled Git or
   Python, with held-out accuracy before and after.
3. Module 43, part 2: LoRA on SmolLM2-135M with loss on the completion only, at several batch
   sizes and sequence lengths, plus one full fine-tune of SmolLM2 for comparison.
4. What evaluating and saving cost: generation speed, merging the adapter, its size on disk.

It prints a summary and writes everything to a JSON file (--out). Paste that file back.
Nothing here is graded or shipped: it sets the training sizes the modules will use.
"""

from __future__ import annotations

import argparse
import json
import math
import multiprocessing
import os
import queue
import platform
import random
import resource
import shutil
import sys
import tempfile
import time
from pathlib import Path

import torch

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "data" / "course-lessons.jsonl"

# Pinned revisions (the repos' commit, from https://huggingface.co/api/models/<repo>).
SMOLLM = ("HuggingFaceTB/SmolLM2-135M", "93efa2f097d58c2a74874c7e644dbc9b0cee75a2")
CLASSIFIERS = [  # the course's own pinned embedding models (src/course/embeddings.py)
    ("BAAI/bge-small-en-v1.5", "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"),
    ("sentence-transformers/all-MiniLM-L6-v2", "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"),
]

RESULTS: dict = {"stages": {}}


def peak_mb() -> float:
    """This process's peak resident memory so far, in MB (Linux reports KB, macOS bytes)."""
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(peak / (1024 * 1024 if sys.platform == "darwin" else 1024), 1)


def log(text: str) -> None:
    print(text, flush=True)


def machine() -> dict:
    info = {
        "python": platform.python_version(),
        "torch": torch.__version__,
        "cpu_count": os.cpu_count(),
        "cpus_usable": len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None,
        "torch_threads": torch.get_num_threads(),
        "platform": platform.platform(),
        "codespace_machine": os.environ.get("CODESPACE_NAME", ""),
    }
    try:
        import transformers
        info["transformers"] = transformers.__version__
        import peft
        info["peft"] = peft.__version__
    except ImportError as err:
        info["import_error"] = str(err)
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():
        models = [line.split(":", 1)[1].strip() for line in cpuinfo.read_text().splitlines()
                  if line.startswith("model name")]
        info["cpu_model"] = models[0] if models else ""
    meminfo = Path("/proc/meminfo")
    if meminfo.exists():
        for line in meminfo.read_text().splitlines():
            if line.startswith("MemTotal"):
                info["ram_gb"] = round(int(line.split()[1]) / 1024 / 1024, 1)
            if line.startswith("MemAvailable"):
                info["ram_available_gb"] = round(int(line.split()[1]) / 1024 / 1024, 1)
    return info


def lesson_chunks(words: int = 90) -> list[tuple[str, str]]:
    """(text, label) pairs: every lesson cut into pieces of about `words` words, labelled by
    track, Git or Python."""
    pieces = []
    for line in CORPUS.read_text().splitlines():
        lesson = json.loads(line)
        label = "Git" if lesson["track"].startswith("Git") else "Python"
        tokens = lesson["text"].split()
        for start in range(0, len(tokens), words):
            piece = " ".join(tokens[start:start + words])
            if len(piece.split()) >= 30:
                pieces.append((piece, label))
    random.Random(0).shuffle(pieces)
    return pieces


def timed_steps(step, warmup: int, steps: int) -> dict:
    """Run step() warmup + steps times; time only the last `steps`."""
    losses = []
    for _ in range(warmup):
        losses.append(step())
    start = time.perf_counter()
    for _ in range(steps):
        losses.append(step())
    elapsed = time.perf_counter() - start
    per_step = elapsed / max(steps, 1)
    return {"seconds_per_step": round(per_step, 3), "timed_steps": steps,
            "first_loss": round(losses[0], 4), "last_loss": round(losses[-1], 4),
            "minutes_for_100_steps": round(per_step * 100 / 60, 1),
            "minutes_for_200_steps": round(per_step * 200 / 60, 1)}


# ---------------------------------------------------------------------------------------------
# 1. Module 41: a tiny training loop


def tiny_loop(quick: bool) -> dict:
    torch.manual_seed(0)
    n = 2000
    t = torch.rand(n) * 4 * math.pi
    labels = (torch.rand(n) > 0.5).long()
    r = t / (4 * math.pi)
    angle = t + labels * math.pi
    x = torch.stack([r * torch.cos(angle), r * torch.sin(angle)], dim=1) + 0.02 * torch.randn(n, 2)
    model = torch.nn.Sequential(torch.nn.Linear(2, 64), torch.nn.ReLU(), torch.nn.Linear(64, 64),
                                torch.nn.ReLU(), torch.nn.Linear(64, 2))
    opt = torch.optim.Adam(model.parameters(), lr=0.01)
    epochs = 20 if quick else 500
    start = time.perf_counter()
    for _ in range(epochs):
        opt.zero_grad()
        loss = torch.nn.functional.cross_entropy(model(x), labels)
        loss.backward()
        opt.step()
    seconds = time.perf_counter() - start
    accuracy = (model(x).argmax(1) == labels).float().mean().item()
    return {"epochs": epochs, "seconds": round(seconds, 2), "final_loss": round(loss.item(), 4),
            "train_accuracy": round(accuracy, 3)}


# ---------------------------------------------------------------------------------------------
# 2. Module 43, part 1: full fine-tune of a small classifier


def classifier(repo: str, revision: str, quick: bool) -> dict:
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    start = time.perf_counter()
    tokenizer = AutoTokenizer.from_pretrained(repo, revision=revision)
    # Name the labels rather than only counting them: an embedding model's saved config has one
    # placeholder label, and naming both replaces it without a warning.
    model = AutoModelForSequenceClassification.from_pretrained(
        repo, revision=revision, id2label={0: "Git", 1: "Python"},
        label2id={"Git": 0, "Python": 1}, dtype=torch.float32)
    load = time.perf_counter() - start
    params = sum(p.numel() for p in model.parameters())

    pieces = lesson_chunks()
    names = ["Git", "Python"]
    cut = int(len(pieces) * 0.8)
    train, held_out = pieces[:cut], pieces[cut:]
    batch, max_len = 16, 128

    def encode(rows):
        enc = tokenizer([text for text, _ in rows], truncation=True, max_length=max_len,
                        padding="max_length", return_tensors="pt")
        enc["labels"] = torch.tensor([names.index(label) for _, label in rows])
        return enc

    def accuracy():
        model.eval()
        right = 0
        with torch.no_grad():
            for i in range(0, len(held_out), 32):
                enc = encode(held_out[i:i + 32])
                labels = enc.pop("labels")
                right += (model(**enc).logits.argmax(1) == labels).sum().item()
        model.train()
        return round(right / len(held_out), 3)

    before = accuracy()
    eval_start = time.perf_counter()
    accuracy()
    eval_seconds = time.perf_counter() - eval_start
    opt = torch.optim.AdamW(model.parameters(), lr=5e-5)
    batches = [encode(train[i:i + batch]) for i in range(0, len(train), batch)]
    epochs = 1 if quick else 3
    position = {"i": 0}

    def step():
        enc = batches[position["i"] % len(batches)]
        position["i"] += 1
        loss = model(**enc).loss
        loss.backward()
        opt.step()
        opt.zero_grad()
        return loss.item()

    total = 2 if quick else epochs * len(batches)
    timing = timed_steps(step, warmup=1, steps=total - 1)
    return {"repo": repo, "parameters_m": round(params / 1e6, 1), "load_seconds": round(load, 1),
            "train_examples": len(train), "held_out": len(held_out), "batch": batch,
            "max_len": max_len, "epochs": epochs if not quick else "quick",
            "steps_per_epoch": len(batches), "accuracy_before": before,
            "accuracy_after": accuracy(), "held_out_eval_seconds": round(eval_seconds, 2),
            **timing, "peak_mb": peak_mb()}


# ---------------------------------------------------------------------------------------------
# 3. Module 43, part 2: LoRA on SmolLM2-135M, loss on the completion only


def completion_batches(tokenizer, batch: int, seq_len: int, count: int):
    """Batches of exactly seq_len tokens: a prompt (an instruction and a lesson passage) and a
    completion (the passage's first sentence). Labels are -100 on the prompt and the padding,
    so the loss counts only the completion's tokens."""
    pieces = lesson_chunks(words=seq_len)  # long enough to fill seq_len after tokenizing
    examples = []
    for text, _ in pieces:
        first = text.split(". ")[0][:200]
        prompt_ids = tokenizer("Summarise this passage in one line:\n" + text + "\nSummary:")["input_ids"]
        completion_ids = tokenizer(" " + first + tokenizer.eos_token)["input_ids"]
        completion_ids = completion_ids[: max(8, seq_len // 4)]
        prompt_ids = prompt_ids[: seq_len - len(completion_ids)]
        ids = prompt_ids + completion_ids
        labels = [-100] * len(prompt_ids) + completion_ids
        pad = seq_len - len(ids)
        examples.append((ids + [tokenizer.pad_token_id] * pad, labels + [-100] * pad,
                         [1] * len(ids) + [0] * pad))
    out = []
    for b in range(count):
        rows = [examples[(b * batch + j) % len(examples)] for j in range(batch)]
        out.append({"input_ids": torch.tensor([r[0] for r in rows]),
                    "labels": torch.tensor([r[1] for r in rows]),
                    "attention_mask": torch.tensor([r[2] for r in rows])})
    return out


def load_smollm():
    from transformers import AutoModelForCausalLM, AutoTokenizer

    repo, revision = SMOLLM
    tokenizer = AutoTokenizer.from_pretrained(repo, revision=revision)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    # transformers 5 loads a model in the dtype it was saved in, and SmolLM2 is saved in
    # bfloat16, which many CPUs train slowly. Ask for float32; the bf16 run converts on purpose.
    model = AutoModelForCausalLM.from_pretrained(repo, revision=revision, dtype=torch.float32)
    return tokenizer, model


def lora_run(batch: int, seq_len: int, steps: int, full: bool = False, bf16: bool = False) -> dict:
    from peft import LoraConfig, get_peft_model

    tokenizer, model = load_smollm()
    if bf16:
        model = model.to(torch.bfloat16)
    if full:
        trainable = model
        lr = 5e-5
    else:
        config = LoraConfig(r=8, lora_alpha=16, lora_dropout=0.05, task_type="CAUSAL_LM",
                            target_modules=["q_proj", "k_proj", "v_proj", "o_proj"])
        trainable = model = get_peft_model(model, config)
        lr = 2e-4
    params = [p for p in trainable.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=lr)
    model.train()
    batches = completion_batches(tokenizer, batch, seq_len, count=steps + 2)
    position = {"i": 0}

    def step():
        enc = batches[position["i"]]
        position["i"] += 1
        loss = model(**enc).loss
        loss.backward()
        opt.step()
        opt.zero_grad()
        return loss.item()

    timing = timed_steps(step, warmup=1, steps=steps)
    tokens = batch * seq_len
    mode = "full fine-tune" if full else "LoRA r=8 on q,k,v,o"
    return {"mode": mode + (", bfloat16" if bf16 else ", float32"), "dtype": str(model.dtype),
            "batch": batch,
            "seq_len": seq_len, "trainable_m": round(sum(p.numel() for p in params) / 1e6, 2),
            "tokens_per_second": round(tokens / timing["seconds_per_step"], 1), **timing,
            "peak_mb": peak_mb()}


def generate_and_merge(quick: bool) -> dict:
    """Generation speed (what evaluating base vs tuned costs), then merge and save an adapter."""
    from peft import LoraConfig, get_peft_model

    tokenizer, model = load_smollm()
    model.eval()
    prompts = ["Summarise this passage in one line:\nA commit records a snapshot of your files.\nSummary:",
               "Question: what does git status show?\nAnswer:",
               "Question: what is a Python dictionary?\nAnswer:"]
    new_tokens = 8 if quick else 48
    start = time.perf_counter()
    made = 0
    with torch.no_grad():
        for prompt in prompts:
            enc = tokenizer(prompt, return_tensors="pt")
            out = model.generate(**enc, max_new_tokens=new_tokens, do_sample=False,
                                 pad_token_id=tokenizer.pad_token_id)
            made += out.shape[1] - enc["input_ids"].shape[1]
    gen_seconds = time.perf_counter() - start

    config = LoraConfig(r=8, lora_alpha=16, task_type="CAUSAL_LM",
                        target_modules=["q_proj", "k_proj", "v_proj", "o_proj"])
    peft_model = get_peft_model(model, config)
    folder = Path(tempfile.mkdtemp(prefix="spike-"))
    try:
        start = time.perf_counter()
        peft_model.save_pretrained(folder / "adapter")
        adapter_seconds = time.perf_counter() - start
        adapter_mb = sum(f.stat().st_size for f in (folder / "adapter").rglob("*") if f.is_file()) / 1e6
        start = time.perf_counter()
        merged = peft_model.merge_and_unload()
        merged.save_pretrained(folder / "merged")
        merge_seconds = time.perf_counter() - start
        merged_mb = sum(f.stat().st_size for f in (folder / "merged").rglob("*") if f.is_file()) / 1e6
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    return {"generated_tokens": made, "generation_seconds": round(gen_seconds, 2),
            "generation_tokens_per_second": round(made / gen_seconds, 1),
            "adapter_save_seconds": round(adapter_seconds, 2), "adapter_mb": round(adapter_mb, 1),
            "merge_and_save_seconds": round(merge_seconds, 2), "merged_mb": round(merged_mb, 1),
            "peak_mb": peak_mb()}


# ---------------------------------------------------------------------------------------------


def _child(results, fn, args, kwargs):
    """Run one stage in its own process: its peak_mb is then that stage's own peak."""
    try:
        result = fn(*args, **kwargs)
    except Exception as err:
        result = {"error": f"{type(err).__name__}: {err}"}
    results.put(result)


def stage(name: str, fn, *args, **kwargs):
    """Run fn in a child process, record its result, and save the results file at once. If the
    out-of-memory killer stops the child, that stage is recorded as killed and the rest go on."""
    done = RESULTS["stages"].get(name)
    if done and not any(key in done for key in ("error", "killed", "skipped")):
        log(f"\n== {name}: already measured (--resume)")
        return done
    log(f"\n== {name}")
    start = time.perf_counter()
    context = multiprocessing.get_context("spawn")
    results = context.Queue()
    child = context.Process(target=_child, args=(results, fn, args, kwargs))
    child.start()
    child.join()
    try:
        result = results.get(timeout=10)
    except queue.Empty:
        code = child.exitcode
        why = " (signal 9: most likely out of memory)" if code == -9 else ""
        result = {"killed": f"the process ended with code {code}{why}"}
    result["wall_seconds"] = round(time.perf_counter() - start, 1)
    RESULTS["stages"][name] = result
    save()
    for key, value in result.items():
        log(f"   {key}: {value}")
    return result


OUT = Path("spike-results.json")


def save() -> None:
    OUT.write_text(json.dumps(RESULTS, indent=2) + "\n")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default="spike-results.json", help="where to write the JSON")
    parser.add_argument("--quick", action="store_true", help="tiny sizes: check the script runs")
    parser.add_argument("--steps", type=int, default=6, help="timed LoRA steps per setting")
    parser.add_argument("--budget", type=float, default=45,
                        help="minutes: skip bigger LoRA settings that would run past this")
    parser.add_argument("--resume", action="store_true",
                        help="keep the stages already measured in --out, run only the rest")
    args = parser.parse_args(argv)

    global OUT
    OUT = Path(args.out)
    if args.resume and OUT.exists():
        RESULTS["stages"] = json.loads(OUT.read_text()).get("stages", {})

    steps = 2 if args.quick else args.steps
    RESULTS["machine"] = machine()
    RESULTS["quick"] = args.quick
    log("Machine: " + json.dumps(RESULTS["machine"]))
    total = time.perf_counter()

    stage("module 41: tiny training loop", tiny_loop, args.quick)
    for repo, revision in CLASSIFIERS:
        stage(f"classifier full fine-tune: {repo.split('/')[-1]}", classifier, repo, revision, args.quick)
    stage("SmolLM2-135M generation, adapter save and merge", generate_and_merge, args.quick)
    # Smallest first. Each setting's time is estimated from the last one's seconds per token, and
    # skipped (and recorded as skipped) if it would run past the budget.
    runs = [("LoRA", 1, 128, {}), ("LoRA", 4, 128, {}), ("LoRA bfloat16", 4, 128, {"bf16": True}),
            ("full fine-tune", 4, 128, {"full": True}), ("LoRA", 8, 128, {}), ("LoRA", 4, 256, {}),
            ("LoRA", 8, 256, {}), ("LoRA", 16, 256, {})]
    if args.quick:
        runs = runs[:3]
    per_token = None
    for label, batch, seq_len, extra in runs:
        name = f"SmolLM2-135M {label}, batch {batch}, seq {seq_len}"
        used = (time.perf_counter() - total) / 60
        if per_token is not None:
            estimate = per_token * batch * seq_len * (steps + 1) / 60 + 0.3
            if used + estimate > args.budget:
                RESULTS["stages"][name] = {"skipped": f"estimated {estimate:.1f} min, "
                                           f"{used:.1f} of {args.budget:g} min used"}
                save()
                log(f"\n== {name}: skipped (estimated {estimate:.1f} min)")
                continue
        # bfloat16 can be ~50x slower on CPUs without native bf16 maths: time only 2 steps of it
        result = stage(name, lora_run, batch, seq_len, min(steps, 2) if extra.get("bf16") else steps,
                       **extra)
        if "seconds_per_step" in result and not extra:
            per_token = result["seconds_per_step"] / (batch * seq_len)

    RESULTS["total_minutes"] = round((time.perf_counter() - total) / 60, 1)
    save()
    log(f"\nDone in {RESULTS['total_minutes']} min. Results: {args.out}")
    log("\nSummary (seconds per step -> minutes for 100 / 200 steps):")
    for name, result in RESULTS["stages"].items():
        if "seconds_per_step" in result:
            log(f"  {name}: {result['seconds_per_step']} s -> {result['minutes_for_100_steps']} / "
                f"{result['minutes_for_200_steps']} min, peak {result.get('peak_mb')} MB")
        elif "error" in result or "killed" in result:
            log(f"  {name}: {'ERROR ' + result['error'] if 'error' in result else 'KILLED ' + result['killed']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
