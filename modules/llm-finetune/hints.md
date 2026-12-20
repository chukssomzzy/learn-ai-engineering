# Hints: Fine-tune an open model

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Before anything: the models and the checks

<details><summary>Hint 1: "We couldn't connect to huggingface.co", or a model downloads every time</summary>The models have to be on your computer: run <code>uv run course models</code> once, while you're online. It fetches SmolLM2-135M (272 MB) and MiniLM (92 MB) at the revisions the course pins. Keep <code>revision=REVISION</code> in your <code>from_pretrained</code> calls: without it, transformers asks for the newest version, which may not be the one downloaded.</details>
<details><summary>Hint 2: a warning about HF_TOKEN</summary>Harmless. The models here are public: no Hugging Face token is needed.</details>
<details><summary>Hint 3: the check says a file "isn't committed yet"</summary>The checks read what you committed, not what's on your disk, because that's what GitHub sees. After each run, <code>git add work/llm-finetune</code> and commit, then check again.</details>
<details><summary>Hint 4: "Killed", or the computer freezes while training</summary>It ran out of memory. Close other programs (a browser with many tabs counts). Keep <code>BATCH_SIZE</code> and <code>MAX_LENGTH</code> as the starter has them: a free Codespace has about 4 GB to spare.</details>

## Task 1: Fine-tune a small classifier on the CPU

<details><summary>Hint 1: load_classifier</summary>Copy the <code>from_pretrained</code> call from <em>A classifier: the small, fast option</em>, and load the tokenizer with <code>AutoTokenizer.from_pretrained(MODEL, revision=REVISION)</code>. <code>return tokenizer, model</code>: the tokenizer first.</details>
<details><summary>Hint 2: predict gives back numbers, not names</summary><code>logits.argmax(dim=-1).tolist()</code> gives output numbers, like <code>[3, 0]</code>. Turn each into its name: <code>[model.config.id2label[i] for i in ...]</code>.</details>
<details><summary>Hint 3: accuracy</summary>Loop over the rows in slices of 32 (<code>rows[start:start + 32]</code>), predict each slice's questions, and keep all the picks in one list. Then count the picks equal to their row's lesson, and divide by <code>len(rows)</code>: a share from 0 to 1, not a percentage.</details>
<details><summary>Hint 4: the training loop</summary>Two loops: <code>for epoch in range(epochs):</code>, and inside it <code>for i in range(0, len(rows), batch_size):</code> over the shuffled copy. Each step: encode, labels as a tensor of numbers (<code>LABELS.index(row["lesson"])</code>), <code>loss = model(**batch, labels=labels).loss</code>, then <code>loss.backward()</code>, <code>optimizer.step()</code>, <code>optimizer.zero_grad()</code>.</details>
<details><summary>Hint 5: the check says classifier/ isn't ignored</summary>Make the file <code>work/llm-finetune/.gitignore</code> (next to <code>classifier.py</code>), with the line <code>classifier/</code>, and commit it. <code>git check-ignore -v work/llm-finetune/classifier/model.safetensors</code> should name your file.</details>

## Task 2: LoRA on SmolLM2-135M, with loss on the completion only

<details><summary>Hint 1: build_example's lists</summary>Three lists, each exactly <code>max_length</code> long. <code>input_ids</code>: the prompt's ids, then the completion's, then pad ids. <code>attention_mask</code>: <code>[1] * len(input_ids) + [0] * padding</code>. <code>labels</code>: <code>[IGNORE] * len(prompt_ids)</code>, then the completion's ids, then <code>[IGNORE] * padding</code>. Cut the first two lists with <code>[:max_length]</code> before you pad.</details>
<details><summary>Hint 2: completion_for</summary><code>" " + json.dumps({"lesson": lesson}) + tokenizer.eos_token</code>: the space first, the end-of-text token last.</details>
<details><summary>Hint 3: train_lora's batches</summary>Keep a list <code>order</code> of example numbers. At the start of each step, if it holds fewer than <code>batch_size</code>, add a shuffled <code>list(range(len(examples)))</code> to it. Take <code>order[:batch_size]</code> for this step, then <code>order = order[batch_size:]</code>.</details>
<details><summary>Hint 4: the loss doesn't fall</summary>Check the optimiser gets the trainable parameters (<code>[p for p in model.parameters() if p.requires_grad]</code>), and that each step calls <code>loss.backward()</code>, <code>optimizer.step()</code> and <code>optimizer.zero_grad()</code>, in that order.</details>
<details><summary>Hint 5: training takes many seconds a step</summary>The model loaded in bfloat16. Pass <code>dtype=torch.float32</code> to <code>from_pretrained</code> in <code>load_base()</code>.</details>
<details><summary>Hint 6: the check says the loss is on the whole text</summary>The batch already holds the labels <code>build_example()</code> made, with -100 on the prompt. Pass them all: <code>loss = model(**batch).loss</code>. With <code>labels=batch["input_ids"]</code> the loss counts the question and the padding too.</details>

## Task 3: Evaluate base vs tuned on held-out data

<details><summary>Hint 1: few_shot_prefix</summary>For each lesson in <code>sorted({row["lesson"] for row in train})[:shots]</code>: <code>row = next(r for r in train if r["lesson"] == lesson)</code>, then add <code>PROMPT.format(question=row["question"]) + " " + json.dumps({"lesson": lesson}) + "\n\n"</code>.</details>
<details><summary>Hint 2: score</summary>Build all the prompts first, then call <code>generate(model, tokenizer, prompts)</code> once: it gives back one text per prompt, in order. <code>zip(rows, texts)</code> pairs them up.</details>
<details><summary>Hint 3: the check says the adapter gives other answers than eval.json</summary>eval.json must come from the adapter you committed. Run <code>evaluate.py</code> after your last <code>lora.py</code> run, and commit <code>adapter/</code> and <code>eval.json</code> together.</details>
<details><summary>Hint 4: tuned doesn't beat the base by enough</summary>Train the full 300 steps (no <code>--steps</code>). Check that <code>build_example()</code> and <code>score()</code> both use <code>PROMPT</code>, and that the completion starts with a space.</details>

## Task 4: Save and merge the adapter

<details><summary>Hint 1: merge</summary><code>tokenizer, tuned = load_tuned(adapter)</code>, <code>merged = tuned.merge_and_unload()</code>, then <code>save_pretrained(out)</code> on both the merged model and the tokenizer. Give back <code>merged</code>.</details>
<details><summary>Hint 2: load_merged</summary>As <code>load_base()</code>, with the folder <code>out</code> in place of <code>MODEL</code> and no revision: <code>AutoModelForCausalLM.from_pretrained(out, dtype=torch.float32)</code>.</details>

## Task 5: QLoRA on a free GPU

<details><summary>Hint 1: "No GPU"</summary>Colab: Runtime → Change runtime type → T4 GPU → Save, then Runtime → Run all. Kaggle: Settings → Accelerator → GPU T4 x2. If Colab says no GPU is available, try Kaggle, or again later.</details>
<details><summary>Hint 2: Kaggle has no Internet switch, or no GPU</summary>Kaggle turns both on only for accounts with a verified phone number: verify yours in your account settings.</details>
<details><summary>Hint 3: the check says the notebook has no outputs</summary>Download it again after running every cell. In Colab, Edit → Notebook settings must not have "Omit code cell output when saving" ticked.</details>
<details><summary>Hint 4: the check says the record doesn't match the notebook</summary>Both files must come from the same run. Download the notebook and <code>gpu_run.json</code> at the end of one run, and commit them together, unedited.</details>

## Task 6: DPO on preference pairs

<details><summary>Hint 1: sequence_logprob's shapes</summary><code>logits</code> is (examples, positions, vocabulary). After the shift, <code>logits[:, :-1]</code> and <code>labels[:, 1:]</code> have the same number of positions. <code>torch.gather(logprobs, 2, labels.clamp(min=0).unsqueeze(-1)).squeeze(-1)</code> gives (examples, positions); multiply by the mask and <code>.sum(dim=-1)</code>.</details>
<details><summary>Hint 2: the first loss isn't near 0.693</summary>The reference log-probabilities must come from the same tuned model, before any DPO step, inside <code>torch.no_grad()</code>. Compute them all before the training loop.</details>
