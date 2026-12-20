"""Reference solution for llm-finetune: fine-tune for real, in 6 tasks (Tasks 1-5 required, 6
optional). Task 5 runs on a free GPU notebook, graded by expect_gpu_run from the committed
notebook and gpu_run.json.

The learner's five scripts are the starters with each function written. `build(file, **parts)`
swaps a function for other code (a part is named after its function), so a module test can
plant one mistake and keep everything else right.

`make_artifacts(work)` runs the reference scripts with short settings (3 classifier epochs, 60
LoRA steps, 30 DPO steps), enough for every check's thresholds; the lesson's numbers come from
the full-length runs. The GPU run can't happen here: `gpu_record()` is the spike's real Colab T4
run (spikes/cpu-training/qlora-t4-results.json, 2026-12-19) in the course's record schema, with
the cleaned dataset's held-out ids, and `ran_notebook()` fills in the starter's TODOs and gives
each code cell the output its own print lines make from that record.
"""

import json
import re
import runpy
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SLUG = "llm-finetune"
MODULE = ROOT / "modules" / SLUG
STARTER = MODULE / "starter"
FILES = ("classifier.py", "lora.py", "evaluate.py", "merge.py", "dpo.py")
STARTERS = {name: (STARTER / name).read_text() for name in FILES}
GITIGNORE = "# Model files stay out of Git; the small LoRA adapter goes in.\nclassifier/\nmerged/\n"
ARTIFACTS = ("adapter", "classifier.json", "lora_config.json", "lora_log.json", "eval.json",
             "merge.json", "dpo_log.json")
TASKS = {1: ["classifier.py"], 2: ["lora.py"], 3: ["evaluate.py"], 4: ["merge.py"], 6: ["dpo.py"]}


def stubs(text: str) -> dict:
    """Each function's stub in a starter: its def line, docstring and `raise NotImplementedError`."""
    return {m.group(1): m.group(0) for m in re.finditer(
        r"^def (\w+)\((?:(?!\ndef ).)*?\n    raise NotImplementedError\n", text,
        re.MULTILINE | re.DOTALL)}


STUBS = {name: stubs(text) for name, text in STARTERS.items()}


# Each function, written: the reference code.
CODE = {
    'classifier.py': {
        'load_classifier': r'''def load_classifier():
    """Task 1: MiniLM with a new head of len(LABELS) outputs, named by LABELS, in float32.
    Give back (tokenizer, model)."""
    tokenizer = AutoTokenizer.from_pretrained(MODEL, revision=REVISION)
    model = AutoModelForSequenceClassification.from_pretrained(
        MODEL, revision=REVISION, dtype=torch.float32, num_labels=len(LABELS),
        id2label=dict(enumerate(LABELS)), label2id={label: i for i, label in enumerate(LABELS)})
    return tokenizer, model
''',
        'encode': r'''def encode(tokenizer, questions):
    """Task 1: the questions as one batch of tensors, padded to the longest, cut at MAX_LENGTH."""
    return tokenizer(questions, padding=True, truncation=True, max_length=MAX_LENGTH,
                     return_tensors="pt")
''',
        'predict': r'''def predict(model, tokenizer, questions):
    """Task 1: the lesson the model picks for each question (a list of LABELS names)."""
    model.eval()
    with torch.no_grad():
        logits = model(**encode(tokenizer, questions)).logits
    return [model.config.id2label[i] for i in logits.argmax(dim=-1).tolist()]
''',
        'accuracy': r'''def accuracy(model, tokenizer, rows):
    """Task 1: the share of rows (0 to 1) whose lesson the model picks."""
    picked = []
    for start in range(0, len(rows), 32):
        part = rows[start:start + 32]
        picked += predict(model, tokenizer, [row["question"] for row in part])
    right = sum(p == row["lesson"] for p, row in zip(picked, rows))
    return right / len(rows)
''',
        'train_classifier': r'''def train_classifier(train, held_out, epochs=EPOCHS, batch_size=BATCH_SIZE,
                     learning_rate=LEARNING_RATE, seed=SEED):
    """Task 1: fine-tune a fresh classifier on `train`, and give back (model, tokenizer, results):
    results has "before" and "after" (accuracy on held_out), "epochs", "steps", "loss_log" (the
    loss of every step) and "seconds"."""
    torch.manual_seed(seed)
    tokenizer, model = load_classifier()
    before = accuracy(model, tokenizer, held_out)
    optimizer = torch.optim.AdamW(model.parameters(), lr=learning_rate)
    rng = random.Random(seed)
    losses = []
    start = time.perf_counter()
    for epoch in range(epochs):
        model.train()
        rows = list(train)
        rng.shuffle(rows)
        first = len(losses)  # where this epoch's losses start
        for i in range(0, len(rows), batch_size):
            part = rows[i:i + batch_size]
            batch = encode(tokenizer, [row["question"] for row in part])
            labels = torch.tensor([LABELS.index(row["lesson"]) for row in part])
            loss = model(**batch, labels=labels).loss
            loss.backward()
            optimizer.step()
            optimizer.zero_grad()
            losses.append(round(loss.item(), 4))
        mine = losses[first:]
        print(f"epoch {epoch + 1}: mean loss {sum(mine) / len(mine):.3f}")
    seconds = round(time.perf_counter() - start, 1)
    after = accuracy(model, tokenizer, held_out)
    results = {"model": MODEL, "revision": REVISION, "labels": LABELS, "epochs": epochs,
               "batch_size": batch_size, "learning_rate": learning_rate, "steps": len(losses),
               "seconds": seconds, "before": round(before, 3), "after": round(after, 3),
               "loss_log": losses}
    return model, tokenizer, results
''',
    },
    'lora.py': {
        'load_base': r'''def load_base():
    """Task 2: SmolLM2-135M at REVISION, in float32, as (tokenizer, model). SmolLM2 has no pad
    token: use its end-of-text token."""
    tokenizer = AutoTokenizer.from_pretrained(MODEL, revision=REVISION)
    tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(MODEL, revision=REVISION, dtype=torch.float32)
    model.generation_config.pad_token_id = tokenizer.pad_token_id
    return tokenizer, model
''',
        'completion_for': r'''def completion_for(tokenizer, lesson):
    """Task 2: what the model should write after the prompt: a space, the lesson as JSON, and
    the end-of-text token."""
    return " " + json.dumps({"lesson": lesson}) + tokenizer.eos_token
''',
        'build_example': r'''def build_example(tokenizer, question, lesson, max_length=MAX_LENGTH):
    """Task 2: one training example, as a dict of three lists of max_length numbers:
    "input_ids" (the prompt's tokens, the completion's, then padding), "attention_mask" (1 for
    a real token, 0 for padding) and "labels" (the completion's tokens; IGNORE for the prompt
    and the padding, so the loss counts the completion only)."""
    prompt_ids = tokenizer(PROMPT.format(question=question))["input_ids"]
    completion_ids = tokenizer(completion_for(tokenizer, lesson))["input_ids"]
    input_ids = (prompt_ids + completion_ids)[:max_length]
    labels = ([IGNORE] * len(prompt_ids) + completion_ids)[:max_length]
    padding = max_length - len(input_ids)
    return {"input_ids": input_ids + [tokenizer.pad_token_id] * padding,
            "attention_mask": [1] * len(input_ids) + [0] * padding,
            "labels": labels + [IGNORE] * padding}
''',
        'add_lora': r'''def add_lora(model, r=LORA_R, alpha=LORA_ALPHA, dropout=LORA_DROPOUT):
    """Task 2: the model with LoRA matrices on TARGET_MODULES (PEFT's get_peft_model)."""
    config = LoraConfig(r=r, lora_alpha=alpha, lora_dropout=dropout,
                        target_modules=TARGET_MODULES, task_type="CAUSAL_LM")
    return get_peft_model(model, config)
''',
        'train_lora': r'''def train_lora(train, steps=STEPS, batch_size=BATCH_SIZE, learning_rate=LEARNING_RATE, seed=SEED):
    """Task 2: LoRA-train SmolLM2 on the `train` rows for `steps` steps, and give back
    (model, tokenizer, losses): the trained model, and the loss of every step."""
    torch.manual_seed(seed)
    tokenizer, model = load_base()
    model = add_lora(model)
    model.print_trainable_parameters()
    examples = [build_example(tokenizer, row["question"], row["lesson"]) for row in train]
    optimizer = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad],
                                  lr=learning_rate)
    rng = random.Random(seed)
    order = []
    losses = []
    model.train()
    for step in range(steps):
        if len(order) < batch_size:  # a new epoch: every example again, in a new order
            more = list(range(len(examples)))
            rng.shuffle(more)
            order += more
        batch = make_batch([examples[i] for i in order[:batch_size]])
        order = order[batch_size:]
        loss = model(**batch).loss
        loss.backward()
        optimizer.step()
        optimizer.zero_grad()
        losses.append(round(loss.item(), 4))
        if (step + 1) % 25 == 0:
            print(f"step {step + 1}: mean loss of the last 25 steps {sum(losses[-25:]) / 25:.3f}")
    return model, tokenizer, losses
''',
    },
    'evaluate.py': {
        'few_shot_prefix': r'''def few_shot_prefix(train, shots=SHOTS):
    """Task 3: `shots` worked examples in the training format, for the base model's prompt: for
    each of the first `shots` lessons (sorted), the first train row with that lesson, as the
    prompt, then its completion (with no end-of-text token), then a blank line."""
    lessons = sorted({row["lesson"] for row in train})[:shots]
    prefix = ""
    for lesson in lessons:
        row = next(r for r in train if r["lesson"] == lesson)
        prefix += PROMPT.format(question=row["question"]) + " " + json.dumps({"lesson": lesson})
        prefix += "\n\n"
    return prefix
''',
        'parse_lesson': r'''def parse_lesson(text):
    """Task 3: the lesson named by a generated answer, or None. Only the first line counts; it
    must be a JSON object with a "lesson" text."""
    line = text.strip().split("\n")[0]
    try:
        answer = json.loads(line)
    except json.JSONDecodeError:
        return None
    if isinstance(answer, dict) and isinstance(answer.get("lesson"), str):
        return answer["lesson"]
    return None
''',
        'score': r'''def score(model, tokenizer, rows, prefix="", prompt=PROMPT):
    """Task 3: ask the model about each row, and give back a dict: "valid_json" and
    "lesson_accuracy" (shares of the rows, 0 to 1, rounded to 3 places) and "answers" (the
    lesson parse_lesson() read for each row's id, or None)."""
    prompts = [prefix + prompt.format(question=row["question"]) for row in rows]
    answers = {}
    for row, text in zip(rows, generate(model, tokenizer, prompts)):
        answers[row["id"]] = parse_lesson(text)
    valid = sum(lesson is not None for lesson in answers.values())
    right = sum(answers[row["id"]] == row["lesson"] for row in rows)
    return {"valid_json": round(valid / len(rows), 3),
            "lesson_accuracy": round(right / len(rows), 3), "answers": answers}
''',
        'evaluate': r'''def evaluate(train, held_out, adapter=ADAPTER):
    """Task 3: score base zero-shot, base 3-shot, tuned, and tuned with OTHER_PROMPT on
    held_out, and give back a dict of the four scores under "base_zero_shot",
    "base_three_shot", "tuned" and "tuned_other_prompt"."""
    tokenizer, base = load_base()
    results = {"base_zero_shot": score(base, tokenizer, held_out),
               "base_three_shot": score(base, tokenizer, held_out, prefix=few_shot_prefix(train))}
    tokenizer, tuned = load_tuned(adapter)
    results["tuned"] = score(tuned, tokenizer, held_out)
    results["tuned_other_prompt"] = score(tuned, tokenizer, held_out, prompt=OTHER_PROMPT)
    return results
''',
    },
    'merge.py': {
        'merge': r'''def merge(adapter=ADAPTER, out=MERGED):
    """Task 4: load the base model with the adapter, merge the adapter into its weights
    (merge_and_unload), save the merged model and the tokenizer to `out`, and give back the
    merged model."""
    tokenizer, tuned = load_tuned(adapter)
    merged = tuned.merge_and_unload()
    merged.save_pretrained(out)
    tokenizer.save_pretrained(out)
    return merged
''',
        'load_merged': r'''def load_merged(out=MERGED):
    """Task 4: the merged model saved in `out`, loaded back as a plain transformers model, in
    float32, as (tokenizer, model)."""
    tokenizer = AutoTokenizer.from_pretrained(out)
    model = AutoModelForCausalLM.from_pretrained(out, dtype=torch.float32)
    return tokenizer, model
''',
        'compare': r'''def compare(questions, adapter=ADAPTER, out=MERGED):
    """Task 4: the answers to `questions` (in the training format) from the base model with the
    adapter, and from the merged model in `out`, as a dict: "adapter" and "merged" (the two
    lists of answers) and "same" (how many answers are identical)."""
    prompts = [PROMPT.format(question=q) for q in questions]
    tokenizer, tuned = load_tuned(adapter)
    with_adapter = generate(tuned, tokenizer, prompts)
    tokenizer, merged = load_merged(out)
    from_merged = generate(merged, tokenizer, prompts)
    same = sum(a == b for a, b in zip(with_adapter, from_merged))
    return {"adapter": with_adapter, "merged": from_merged, "same": same}
''',
    },
    'dpo.py': {
        'sequence_logprob': r'''def sequence_logprob(model, batch):
    """Task 6: for each example in the batch, the sum of the log-probabilities the model gives
    the completion's tokens (where labels isn't -100), as a tensor of one number per example."""
    logits = model(input_ids=batch["input_ids"], attention_mask=batch["attention_mask"]).logits
    logits = logits[:, :-1]  # the prediction at position i is for the token at i + 1
    labels = batch["labels"][:, 1:]
    mask = labels != -100
    logprobs = torch.log_softmax(logits, dim=-1)
    picked = torch.gather(logprobs, 2, labels.clamp(min=0).unsqueeze(-1)).squeeze(-1)
    return (picked * mask).sum(dim=-1)
''',
        'dpo_loss': r'''def dpo_loss(policy_chosen, policy_rejected, ref_chosen, ref_rejected, beta=BETA):
    """Task 6: DPO's loss for a batch of pairs, from four tensors of log-probabilities, and the
    share of pairs whose chosen answer gained more than the rejected one. Give back
    (loss, reward_accuracy): loss a tensor, reward_accuracy a float."""
    chosen_reward = beta * (policy_chosen - ref_chosen)
    rejected_reward = beta * (policy_rejected - ref_rejected)
    margin = chosen_reward - rejected_reward
    loss = -F.logsigmoid(margin).mean()
    return loss, (margin > 0).float().mean().item()
''',
        'train_dpo': r'''def train_dpo(pairs, steps=STEPS, batch_size=BATCH_SIZE, learning_rate=LEARNING_RATE,
              beta=BETA, seed=SEED):
    """Task 6: DPO-train the tuned model on the pairs, and give back (model, tokenizer, log):
    log has "loss_log" and "reward_accuracy_log", one number per step."""
    torch.manual_seed(seed)
    tokenizer, model = load_trainable_tuned()
    batches = [pair_batch(tokenizer, pairs[i:i + batch_size])
               for i in range(0, len(pairs), batch_size)]
    model.eval()  # the reference: the tuned model before DPO, with no dropout
    with torch.no_grad():
        reference = [sequence_logprob(model, batch) for batch in batches]
    optimizer = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad],
                                  lr=learning_rate)
    order = []
    rng = random.Random(seed)
    log = {"loss_log": [], "reward_accuracy_log": []}
    model.train()
    for step in range(steps):
        if not order:
            order = list(range(len(batches)))
            rng.shuffle(order)
        i = order.pop()
        n = len(batches[i]["input_ids"]) // 2  # pairs in this batch
        policy = sequence_logprob(model, batches[i])
        loss, reward_accuracy = dpo_loss(policy[:n], policy[n:], reference[i][:n],
                                         reference[i][n:], beta)
        loss.backward()
        optimizer.step()
        optimizer.zero_grad()
        log["loss_log"].append(round(loss.item(), 4))
        log["reward_accuracy_log"].append(round(reward_accuracy, 4))
        if (step + 1) % 25 == 0:
            print(f"step {step + 1}: mean loss {sum(log['loss_log'][-25:]) / 25:.3f}, reward "
                  f"accuracy {sum(log['reward_accuracy_log'][-25:]) / 25:.0%}")
    return model, tokenizer, log
''',
    },
}


def build(file: str, **parts: str) -> str:
    """The learner's `file` with every function written, except the parts given (code to use
    instead; "" leaves the starter's stub)."""
    text = STARTERS[file]
    for name, stub in STUBS[file].items():
        code = parts.get(name, CODE[file][name])
        text = text.replace(stub, code if code else stub)
    return text


SOLUTION = {file: build(file) for file in FILES}


def git(learner: Path, *args: str) -> None:
    import subprocess

    subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", *args],
                   cwd=learner, check=True, capture_output=True)


def work(learner: Path) -> Path:
    return learner / "work" / SLUG


def write_code(learner: Path, files: dict | None = None) -> None:
    """The reference scripts (or the versions given, by file name) and the .gitignore."""
    folder = work(learner)
    for name, text in {**SOLUTION, **(files or {})}.items():
        (folder / name).write_text(text)
    (folder / ".gitignore").write_text(GITIGNORE)


def run_script(folder: Path, name: str, *args: str) -> None:
    """Run one of the learner's scripts in this process, as `python <folder>/<name> <args>`."""
    saved_argv, saved_path = sys.argv, list(sys.path)
    for module in ("classifier", "lora", "evaluate", "merge", "dpo"):
        sys.modules.pop(module, None)
    sys.argv = [str(folder / name), *args]
    sys.path.insert(0, str(folder))
    try:
        runpy.run_path(str(folder / name), run_name="__main__")
    finally:
        sys.argv, sys.path[:] = saved_argv, saved_path
        for module in ("classifier", "lora", "evaluate", "merge", "dpo"):
            sys.modules.pop(module, None)


def make_artifacts(folder: Path) -> None:
    """Train and score for real in `folder` (a work/llm-finetune/ with the course's data two
    levels up), with short settings, leaving only what a learner commits."""
    run_script(folder, "classifier.py", "--epochs", "3")
    run_script(folder, "lora.py", "--steps", "60")
    run_script(folder, "evaluate.py")
    run_script(folder, "merge.py")
    run_script(folder, "dpo.py", "--steps", "60")  # 30 left the loss only 0.012 below the bar
    for weights in ("classifier", "merged"):
        shutil.rmtree(folder / weights, ignore_errors=True)


def copy_artifacts(source: Path, learner: Path, names=ARTIFACTS) -> None:
    for name in names:
        src, dst = source / name, work(learner) / name
        if src.is_dir():
            shutil.copytree(src, dst, dirs_exist_ok=True)
        else:
            shutil.copy(src, dst)


# ---------------------------------------------------------------------------------------------
# Task 5: the notebook, its TODOs filled in, and the spike's real T4 run as its record

FILLED = [
    ("quant = ...  # TODO 1",
     'quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",\n'
     "                           bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float16)"),
    ('    # TODO 2: build each row\'s prompt (prefix + PROMPT with its question), generate() them all,\n'
     "    # parse_lesson() each answer, and count the valid ones and the right ones.\n"
     '    raise NotImplementedError("TODO 2: write score()")',
     '    prompts = [prefix + PROMPT.format(question=row["question"]) for row in rows]\n'
     "    lessons = [parse_lesson(text) for text in generate(model, prompts)]\n"
     "    valid = sum(lesson is not None for lesson in lessons)\n"
     '    right = sum(lesson == row["lesson"] for lesson, row in zip(lessons, rows))\n'
     '    return {"valid_json": round(valid / len(rows), 3),\n'
     '            "lesson_accuracy": round(right / len(rows), 3)}'),
    ("lora = ...  # TODO 3",
     'lora = LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05, task_type="CAUSAL_LM",\n'
     '                  target_modules=["q_proj", "k_proj", "v_proj", "o_proj",\n'
     '                                  "gate_proj", "up_proj", "down_proj"])'),
    ("trainer = ...  # TODO 4",
     'config = SFTConfig(output_dir="qlora-out", num_train_epochs=2, per_device_train_batch_size=8,\n'
     '                   learning_rate=2e-4, lr_scheduler_type="cosine", warmup_steps=0.05,\n'
     '                   logging_steps=5, save_strategy="no", report_to="none", fp16=True,\n'
     "                   max_length=256, gradient_checkpointing=True, completion_only_loss=True,\n"
     "                   seed=0)\n"
     "trainer = SFTTrainer(model=model, args=config, train_dataset=data, processing_class=tokenizer,\n"
     "                     peft_config=lora)"),
]

# The spike's Colab T4 run (qlora-t4-results.json): its numbers, in this record's schema.
SPIKE_LOSSES = [2.2031, 1.9012, 1.4951, 1.3079, 1.2276, 1.153, 1.2252, 1.1314, 1.1486, 1.2271,
                1.1523, 1.0197, 0.9507, 1.0641, 0.8792, 0.9312, 0.8885, 1.1587, 0.9852, 0.9025,
                0.9556, 0.8894]


def held_out_ids() -> list[str]:
    text = (ROOT / "data/finetune-questions.jsonl").read_text(encoding="utf-8")
    rows = [json.loads(line) for line in text.splitlines() if line.strip()]
    return [row["id"] for row in rows if row["split"] == "held_out"]


def gpu_record(**changes) -> dict:
    record = {
        "gpu": "Tesla T4",
        "model": "HuggingFaceTB/SmolLM2-1.7B",
        "revision": "effd688a12921b4cc83e3312b6feb579f70f9c71",
        "parameters": 1711376384,
        "versions": {"torch": "2.14.1+cu130", "transformers": "5.27.1", "peft": "0.22.0",
                     "trl": "1.20.0", "bitsandbytes": "0.51.0", "accelerate": "1.16.0"},
        "steps": 110,
        "train_seconds": 133.4,
        "peak_gpu_gb": 2.02,
        "loss_log": SPIKE_LOSSES,
        "held_out_ids": held_out_ids(),
        "base": {"valid_json": 0.963, "lesson_accuracy": 0.11},
        "tuned": {"valid_json": 0.991, "lesson_accuracy": 0.624},
        "base_zero_shot": {"valid_json": 0.174, "lesson_accuracy": 0.0},
        "load_seconds": 61.0,
        "eval_seconds_per_model": 48.4,
    }
    record.update(changes)
    return record


def filled_notebook(fills=FILLED) -> dict:
    """The starter notebook with its TODOs filled in (no outputs yet)."""
    notebook = json.loads((STARTER / "qlora.ipynb").read_text())
    for cell in notebook["cells"]:
        text = "".join(cell["source"])
        for old, new in fills:
            text = text.replace(old, new)
        cell["source"] = text.splitlines(keepends=True)
    return notebook


def cell_outputs(r: dict) -> dict:
    """What each code cell (by its "# N." number) prints for record r: the cells' own print
    lines (the module test checks every format string here is in the starter notebook)."""
    def pct(score, key):
        return f"{score[key]:.1%}"

    b0, b, tu = r["base_zero_shot"], r["base"], r["tuned"]
    summary = json.dumps({k: v for k, v in r.items() if k not in ("loss_log", "held_out_ids")},
                         indent=1)
    return {
        1: ["name, memory.total [MiB]", f"{r['gpu']}, 15360 MiB", "",
            f"GPU: {r['gpu']} | torch {r['versions']['torch']}"],
        2: [],
        3: [f"435 questions: 348 train, {len(r['held_out_ids'])} held out"],
        4: [f"loaded in {r['load_seconds']} s; GPU memory 1.04 GB"],
        5: [f"base, zero-shot: valid JSON {pct(b0, 'valid_json')}, right lesson {pct(b0, 'lesson_accuracy')}",
            f"base, 3-shot:    valid JSON {pct(b, 'valid_json')}, right lesson {pct(b, 'lesson_accuracy')}"],
        6: [f"trained {r['steps']} steps in {r['train_seconds']} s; peak GPU memory {r['peak_gpu_gb']} GB",
            f"losses: {r['loss_log']}", f"last loss: {r['loss_log'][-1]}"],
        7: [f"tuned:           valid JSON {pct(tu, 'valid_json')}, right lesson {pct(tu, 'lesson_accuracy')}"],
        8: [summary],
    }


def ran_notebook(record: dict | None = None, fills=FILLED) -> dict:
    """The filled notebook as Colab saves it after a run: every code cell with its outputs."""
    r = record or gpu_record()
    notebook = filled_notebook(fills)
    outputs = cell_outputs(r)
    number = 0
    for cell in notebook["cells"]:
        if cell["cell_type"] != "code":
            continue
        number += 1
        lines = outputs[number]
        text = [line + "\n" for line in lines]
        cell["execution_count"] = number
        cell["outputs"] = ([{"output_type": "stream", "name": "stdout", "text": text}]
                           if lines else [])
    return notebook


def write_gpu_run(learner: Path, record: dict | None = None, notebook: dict | None = None) -> None:
    folder = work(learner)
    record = record or gpu_record()
    (folder / "gpu_run.json").write_text(json.dumps(record, indent=1) + "\n")
    (folder / "qlora.ipynb").write_text(json.dumps(notebook or ran_notebook(record), indent=1))


def commit(learner: Path, message: str = "llm-finetune") -> None:
    git(learner, "add", "-A")
    git(learner, "commit", "-q", "-m", message)


def solve(learner: Path, artifacts: Path) -> None:
    """Every task done: the code, the .gitignore, the short runs' artifacts and the GPU run."""
    write_code(learner)
    copy_artifacts(artifacts, learner)
    write_gpu_run(learner)
    commit(learner, "llm-finetune: done")
