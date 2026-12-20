"""LoRA on SmolLM2-135M, with loss on the completion only"""

import json

from _checks import (
    BFLOAT16, COMMIT, COMPLETION, FORMAT, IGNORE, LOOP, LOSS, PROMPT, SMOLLM2, SMOLLM2_REVISION,
    TASK2, WHAT_LORA, Swap, committed, committed_json, function, git, ignore_rule, learner,
    need_keys, numbers, questions, reference_example, rel, run, smollm2, torch, windows,
    work_dir,
)

from course.testing import fail

MIN_STEPS = 50
MIN_DROP = 0.5  # LoRA's loss falls fast: the course's run went from 3.5 to under 0.1
ADAPTER_FILE = "adapter/adapter_model.safetensors"


def test_load_base():
    """load_base() loads SmolLM2-135M in float32, with a pad token"""
    t = torch()
    module = learner("lora.py")
    got = run(function(module, "load_base"), "load_base()")
    if not isinstance(got, tuple) or len(got) != 2 or not hasattr(got[1], "generate"):
        fail("load_base() should give back two things, the tokenizer first: return tokenizer, "
             "model.", see=TASK2)
    tokenizer, model = got
    dtype = next(model.parameters()).dtype
    if dtype != t.float32:
        fail(f"load_base() loaded SmolLM2 in {dtype}. Pass dtype=torch.float32 to "
             "from_pretrained: on most CPUs bfloat16 trains many times slower.", see=BFLOAT16)
    if tokenizer.pad_token is None:
        fail("load_base()'s tokenizer has no pad token, so it can't pad a batch. SmolLM2 has "
             "none of its own: tokenizer.pad_token = tokenizer.eos_token.", see=TASK2)


def test_build_example_masks_the_prompt_and_the_padding():
    """build_example() counts the completion only: the prompt and the padding are labelled -100"""
    module = learner("lora.py")
    tokenizer, _ = smollm2()
    completion = run(function(module, "completion_for"), "completion_for(tokenizer, \"git-undo\")",
                     tokenizer, "git-undo")
    want_completion = " " + json.dumps({"lesson": "git-undo"}) + tokenizer.eos_token
    if completion != want_completion:
        hint = ("It needs the end-of-text token at the end, tokenizer.eos_token, so the model "
                "learns to stop." if completion == want_completion[:-len(tokenizer.eos_token)]
                else "It starts with a space: the prompt ends with JSON: and the model writes "
                "everything after it." if completion == want_completion[1:]
                else "Use json.dumps({\"lesson\": lesson}): real JSON, with double quotes.")
        fail(f"completion_for(tokenizer, \"git-undo\") gave back {completion!r}, but it should "
             f"be {want_completion!r}. {hint}", see=FORMAT)
    build = function(module, "build_example")
    row = questions("train")[0]
    for max_length in (128, 20):
        got = run(build, f"build_example(tokenizer, <a question>, {row['lesson']!r}, max_length={max_length})",
                  tokenizer, row["question"], row["lesson"], max_length=max_length)
        want = reference_example(tokenizer, row["question"], row["lesson"], max_length)
        shown = f"build_example(..., max_length={max_length})"
        if not isinstance(got, dict) or set(got) < {"input_ids", "attention_mask", "labels"}:
            fail(f"{shown} gave back {type(got).__name__}, but it should give back a dictionary "
                 "with \"input_ids\", \"attention_mask\" and \"labels\".", see=TASK2)
        got = {k: list(map(int, got[k])) if hasattr(got[k], "__iter__") else got[k]
               for k in ("input_ids", "attention_mask", "labels")}
        lengths = {k: len(v) for k, v in got.items()}
        if set(lengths.values()) != {max_length}:
            fail(f"{shown} gave back lists of {lengths}: each should hold exactly max_length "
                 f"({max_length}) numbers. Cut them with [:max_length], then pad.", see=TASK2)
        prompt_len = len(tokenizer(PROMPT.format(question=row["question"]))["input_ids"])
        if max_length == 128 and got["input_ids"] != want["input_ids"]:
            fail(f"{shown}'s input_ids aren't the prompt's tokens, then the completion's, then "
                 "pad tokens. Tokenize PROMPT.format(question=question) and "
                 "completion_for(tokenizer, lesson) separately, add the two lists, then pad with "
                 "tokenizer.pad_token_id.", see=COMPLETION)
        if got["attention_mask"] != want["attention_mask"]:
            fail(f"{shown}'s attention_mask should be 1 for each real token and 0 for each pad "
                 "token.", see=COMPLETION)
        if any(label != IGNORE for label in got["labels"][:prompt_len]):
            fail(f"{shown} labels the prompt's tokens. They must be {IGNORE}, so the loss counts "
                 "only the completion: the model learns to write the answer, not the question.",
                 see=COMPLETION)
        if got["labels"] != want["labels"]:
            pad_labels = [label for label, mask in zip(got["labels"], got["attention_mask"]) if not mask]
            if any(label != IGNORE for label in pad_labels):
                fail(f"{shown} labels the padding. Pad tokens must be labelled {IGNORE} too, or "
                     "the model learns to write end-of-text tokens forever.", see=COMPLETION)
            fail(f"{shown}'s labels should be {IGNORE} for each prompt token, then the "
                 f"completion's own token numbers, then {IGNORE} for each pad token.",
                 see=COMPLETION)


def test_add_lora_trains_only_the_lora_matrices():
    """add_lora() puts LoRA on the attention layers; only those weights train"""
    module = learner("lora.py")
    _, model = smollm2()
    total = sum(p.numel() for p in model.parameters())
    wrapped = run(function(module, "add_lora"), "add_lora(model)", model)
    if wrapped is None or not hasattr(wrapped, "parameters"):
        fail("add_lora() should give back the model get_peft_model() makes.", see=WHAT_LORA)
    trainable = {n for n, p in wrapped.named_parameters() if p.requires_grad}
    count = sum(p.numel() for p in wrapped.parameters() if p.requires_grad)
    if not trainable or any("lora_" not in n for n in trainable):
        fail("After add_lora(), weights other than the LoRA matrices are trainable. Use "
             "get_peft_model(model, LoraConfig(...)): it freezes the model and adds LoRA.",
             see=WHAT_LORA)
    layers = {n.split(".lora_")[0].rsplit(".", 1)[-1] for n in trainable}
    if layers != set(module.TARGET_MODULES):
        fail(f"Your LoRA matrices sit on {sorted(layers)}, not on TARGET_MODULES "
             f"({module.TARGET_MODULES}): pass target_modules=TARGET_MODULES.", see=WHAT_LORA)
    if count != 921_600 and module.LORA_R == 8 and set(module.TARGET_MODULES) == {
            "q_proj", "k_proj", "v_proj", "o_proj"}:
        fail(f"add_lora() made {count:,} trainable parameters, but rank 8 on the four attention "
             "layers makes 921,600. Pass r=r (the parameter) to LoraConfig.", see=WHAT_LORA)
    if count > total * 0.02:
        fail(f"add_lora() made {count:,} trainable parameters, {count / total:.0%} of the "
             "model: LoRA should train well under 1 %.", see=WHAT_LORA)


def test_train_lora_runs_and_changes_only_lora():
    """train_lora() trains only LoRA, with the loss on build_example()'s labels (the completion)"""
    t = torch()
    module = learner("lora.py")
    used = []
    real_build = function(module, "build_example")

    def recording_build(*args, **kwargs):
        used.append(args[1] if len(args) > 1 else kwargs.get("question"))
        return real_build(*args, **kwargs)

    # Eight copies of one row: every batch is that row, whatever order the loop draws them in,
    # so the first step's loss is the base model's loss on it (LoRA's B starts at zero).
    row = questions("train")[0]
    with Swap(module, {"build_example": recording_build}):
        got = run(function(module, "train_lora"), "train_lora(<8 train rows>, steps=2)",
                  [row] * 8, steps=2)
    if not isinstance(got, tuple) or len(got) != 3:
        fail("train_lora() should give back three things: return model, tokenizer, losses.",
             see=TASK2)
    model, _, losses = got
    if not used:
        fail("train_lora() didn't make its examples with build_example(): call it for each "
             "train row, so the loss counts the completion only.", see=COMPLETION)
    if not numbers(losses) or len(losses) != 2:
        fail(f"train_lora(<8 rows>, steps=2) gave back the losses {losses!r:.120}: one number "
             "per step, so 2 numbers (losses.append(loss.item())). Use the steps you're given.",
             see=LOOP)
    tokenizer, fresh = smollm2()
    example = reference_example(tokenizer, row["question"], row["lesson"])
    length = sum(example["attention_mask"])
    ids = t.tensor([example["input_ids"][:length]])
    fresh.eval()
    with t.no_grad():
        labels = t.tensor([example["labels"][:length]])
        completion_loss = fresh(input_ids=ids, labels=labels).loss.item()
        whole_loss = fresh(input_ids=ids, labels=ids).loss.item()
    first = losses[0]
    if abs(first - completion_loss) > 0.05:
        if abs(first - whole_loss) < abs(first - completion_loss):
            fail(f"train_lora()'s first loss was {first:.3f}: that's the loss on the whole text, "
                 f"question included ({whole_loss:.3f}), not on the completion only "
                 f"({completion_loss:.3f}). Give the model the labels build_example() made, "
                 "with -100 on the prompt: loss = model(**batch).loss, not "
                 "labels=batch[\"input_ids\"].", see=COMPLETION)
        fail(f"train_lora()'s first loss was {first:.3f}, but before any step the model is the "
             f"base model, whose loss on the completion only is {completion_loss:.3f} for that "
             "example. Compute it as in *The training loop*: loss = model(**batch).loss, with "
             "the batch make_batch() makes from build_example()'s examples.", see=LOOP)
    lora_b = [p for n, p in model.named_parameters() if "lora_B" in n]
    if not lora_b:
        fail("The model train_lora() gives back has no LoRA weights: use add_lora(model).",
             see=TASK2)
    if all(float(p.detach().abs().sum()) == 0 for p in lora_b):
        fail("After 2 steps of train_lora(), the LoRA weights haven't changed. In each step: "
             "loss.backward(), optimizer.step(), optimizer.zero_grad(), with an optimizer over "
             "the trainable parameters.", see=LOOP)
    name = "model.layers.0.self_attn.q_proj.weight"
    before = dict(fresh.named_parameters())[name]
    after = next((p for n, p in model.named_parameters()
                  if n.endswith("layers.0.self_attn.q_proj.base_layer.weight")), None)
    if after is not None and not t.equal(before, after.detach()):
        fail("train_lora() changed SmolLM2's own weights, not just LoRA's. LoRA keeps the model "
             "frozen: train only the parameters with requires_grad.", see=WHAT_LORA)


def test_adapter_is_committed_and_not_ignored():
    """the adapter (about 3.7 MB) is committed; your .gitignore doesn't keep it out"""
    rule = ignore_rule(rel(ADAPTER_FILE))
    if rule is not None and not rule[1].startswith("!"):
        fail(f"{rel(ADAPTER_FILE)} is ignored by the rule {rule[1]!r} in {rule[0]}. The small "
             "adapter is the one model file you commit: add a line "
             "!adapter/adapter_model.safetensors to work/llm-finetune/.gitignore, after the "
             "rule that ignores it.", see=COMMIT)
    for name in (ADAPTER_FILE, "adapter/adapter_config.json"):
        if committed(name):
            continue
        if (work_dir() / name).is_file():
            fail(f"{rel(name)} isn't committed yet, and the check reads what you committed. Run: "
                 f"git add {rel('adapter')} && git commit -m \"LoRA adapter\"", see=TASK2)
        fail(f"There's no {rel(name)} yet. Run `uv run python work/llm-finetune/lora.py`: it "
             "saves the adapter there. Then commit it.", see=TASK2)
    size = int(git("cat-file", "-s", f"HEAD:{rel(ADAPTER_FILE)}").strip())
    if size > 50_000_000:
        fail(f"The committed {rel(ADAPTER_FILE)} is {size / 1e6:.0f} MB: that's a whole model, "
             "not a LoRA adapter (about 3.7 MB). Save the PEFT model, "
             "model.save_pretrained(ADAPTER), not a merged one.", see=COMMIT)


def test_config_and_loss_log_are_committed():
    """lora_config.json and lora_log.json, committed, match the adapter, and the loss falls"""
    config = committed_json("lora_config.json", TASK2)
    log = committed_json("lora_log.json", TASK2)
    need_keys(config, "lora_config.json", {"model": str, "revision": str, "steps": int,
                                           "batch_size": int, "learning_rate": (int, float),
                                           "r": int, "alpha": int, "target_modules": list}, TASK2)
    need_keys(log, "lora_log.json", {"steps": int, "loss_log": list, "trainable_parameters": int,
                                     "all_parameters": int}, TASK2)
    if (config["model"], config["revision"]) != (SMOLLM2, SMOLLM2_REVISION):
        fail(f"lora_config.json says you trained {config['model']} at {config['revision']}: the "
             f"task trains {SMOLLM2} at revision {SMOLLM2_REVISION}.", see=TASK2)
    adapter = committed_json("adapter/adapter_config.json", TASK2)
    if (adapter.get("r"), adapter.get("lora_alpha")) != (config["r"], config["alpha"]) or set(
            adapter.get("target_modules") or []) != set(config["target_modules"]):
        fail("The committed adapter wasn't made with the settings in lora_config.json (its "
             f"adapter_config.json has r={adapter.get('r')}, lora_alpha={adapter.get('lora_alpha')}, "
             f"target_modules={adapter.get('target_modules')}). Run lora.py once more and commit "
             "the adapter and both JSON files together.", see=TASK2)
    losses = log["loss_log"]
    if not numbers(losses) or len(losses) != log["steps"] or log["steps"] != config["steps"]:
        fail(f"lora_log.json has {len(losses) if isinstance(losses, list) else 0} losses, "
             f"{log['steps']} steps, and lora_config.json asked for {config['steps']}: train_lora() "
             "should log one loss per step. Run lora.py again and commit what it writes.",
             see=TASK2)
    if log["steps"] < MIN_STEPS:
        fail(f"lora_log.json records {log['steps']} steps: too few to learn the task. Train for "
             f"the starter's {300} steps: uv run python work/llm-finetune/lora.py", see=TASK2)
    if not 0 < log["trainable_parameters"] < log["all_parameters"] * 0.02:
        fail(f"lora_log.json says {log['trainable_parameters']:,} of {log['all_parameters']:,} "
             "parameters trained: with LoRA, well under 1 % should.", see=WHAT_LORA)
    n, first, last = windows(losses)
    if not last < first * (1 - MIN_DROP):
        fail(f"In lora_log.json the loss didn't fall enough: the last {n} steps average "
             f"{last:.3f}, against {first:.3f} for the first {n}. Check the learning rate, and "
             "that each step calls loss.backward() and optimizer.step().", see=LOSS)
