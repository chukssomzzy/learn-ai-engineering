# CPU training spike (modules 41–43)

Times real training on the CPU of a 2-core and a 4-core Codespace, so modules 41–43 can set
their training sizes (examples, steps, batch, sequence length) from measurements. See the
docstring in `spike.py` for what it runs.

## Run it

Run this in two Codespaces on this branch: a 2-core one (`basicLinux32gb`, 8 GB) and a 4-core
one (`standardLinux32gb`, 16 GB).

```bash
gh codespace create -R chukssomzzy/learn-ai-engineering -b spike/cpu-training -m basicLinux32gb
```

```bash
gh codespace create -R chukssomzzy/learn-ai-engineering -b spike/cpu-training -m standardLinux32gb
```

Or create them on the GitHub site: **Code → Codespaces → ⋯ → New with options**, branch
`spike/cpu-training`, machine type 2-core or 4-core.

In each Codespace's terminal, run this (it downloads about 500 MB of models and takes 15–45
minutes):

```bash
uv run --group retrieval --with peft==0.22.0 python spikes/cpu-training/spike.py --out spike-$(nproc)core.json
```

Then send back `spike-2core.json` and `spike-4core.json`, or paste the summary printed at the
end. Stop or delete both Codespaces afterwards, so they stop using your free hours.

## Options

- `--quick`: tiny sizes, about 3 minutes, to check the script runs.
- `--steps N`: timed LoRA steps per setting (default 6).
- `--resume`: keep the stages already in `--out` and run only the rest (after a crash, or
  to retry stages that were killed or skipped).
- `--budget M`: minutes. Bigger LoRA settings that would run past M are skipped and recorded
  as skipped (default 45).

Each stage runs in its own process and the results file is saved after every stage. If a
stage runs out of memory, Linux's out-of-memory killer stops only that process: it's
recorded as `killed` and the rest go on. Each stage's `peak_mb` is its own peak.

## Already found (on a Mac, 2 threads)

transformers 5 loads SmolLM2-135M in the dtype it was saved in, bfloat16. On a CPU without
native bfloat16 maths that is about 50 times slower to train: 47 s against 0.8 s a step for
LoRA at batch 4, 128 tokens. The script asks for float32, and times bfloat16 separately.
Module 43's lesson must load the model in float32.

## Results (2026-12-19)

`spike-2core.json` (Intel Xeon 8573C, 8 GB, torch uses 1 thread) and `spike-4core.json` (AMD
EPYC 7763, 16 GB, 2 threads). Torch uses one thread per physical core, so the "4-core"
machine is only about 1.15× faster.

- LoRA on SmolLM2-135M, float32: about 180–220 tokens a second at any batch size. Batch 4 ×
  128 tokens: 2.8 s a step on 2 cores (200 steps ≈ 9 min, 2.7 GB).
- Memory: batch 8 × 256 peaks at 6.9 GB, so it was killed on the 8 GB machine. Batch 16 × 256
  was killed on both. Keep a step to about 1,000 tokens on the 2-core machine.
- bfloat16 trains 3.7× slower on the Intel CPU and 35× slower on the AMD one.
- A full fine-tune of SmolLM2 takes 4.1 s a step (3.7 GB), only 1.5× slower than LoRA.
- Classifier, full fine-tune, 3 epochs of 16 steps: MiniLM 1.5 s a step, bge-small 2.8 s.
  Both reached 100% held-out accuracy: Git vs Python is too easy a task.
- Generation: about 21 tokens a second, so evaluating base vs tuned is cheap.

## Quality (2026-12-19, `quality.py`, on a Mac with 2 threads)

The task: `questions.jsonl`, 544 beginner questions written by Gemini from the eight corpus
lessons, each labelled with its lesson. A stratified split (seed 0) holds out 109; LoRA is
scored on the first 64 of them. The labels are noisy, because the Git lessons overlap.

| Run | Held-out result |
|---|---|
| Classifier, MiniLM full fine-tune, 3 epochs (12 s) | 8% → 57% accuracy |
| Classifier, 8 epochs (about 30 s) | 8% → 74%, still rising |
| SmolLM2-135M base, zero-shot | 0% valid JSON |
| SmolLM2-135M base, 3 examples in the prompt | 88–95% valid JSON, 23–25% right lesson |
| LoRA, `{"lesson", "answer"}`, 150 steps | 92% valid, 28%: no real gain |
| LoRA, `{"lesson", "answer"}`, 400 steps (5.1 min) | 94% valid, 48% |
| LoRA, `{"lesson"}` only, 300 steps (3.3 min) | 100% valid, 48%; training loss 0.06, so it overfits |

What it means for module 43: LoRA needs about 300 steps (about 2–3 epochs of 435 examples) to beat
a 3-shot base clearly (48% against 25%, about 6 points of standard error each at 64 questions).
The free-text answer is made up: 135M learns the format, not the facts. On routing, the
classifier wins (74%), more cheaply. A Codespace is about 3 times slower than this Mac: 300
steps take about 10 minutes there.

## GPU: QLoRA on a free Colab T4 (2026-12-19, `qlora_spike.ipynb`)

SmolLM2-1.7B (ungated, Apache 2.0) in 4 bits, LoRA r=16 on all linear layers, TRL `SFTTrainer`
with a prompt/completion dataset (loss on the completion only), 2 epochs = 110 steps at batch 8.
Loading took 1 minute, training 2.2 minutes, scoring 48 s per model, peak GPU memory 2 GB.
Held-out (109): base zero-shot 0% right lesson; base 3-shot 11%; **tuned 62%**, 99% valid JSON.
Pinned versions that work together on Colab's torch 2.14.1: transformers 5.27.1, peft 0.22.0,
trl 1.20.0, bitsandbytes 0.51.0, accelerate 1.16.0. `datasets` pulls pyarrow 26, which pip
reports as a conflict with Colab's cudf: harmless, but pin `pyarrow<24` in the course notebook.
Full record: `qlora-t4-results.json`.
