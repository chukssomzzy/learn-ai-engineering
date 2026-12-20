# Hints: Training basics

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Before anything

<details><summary>Hint 1: "No module named 'torch'"</summary>PyTorch isn't installed: a plain <code>uv sync</code> removes it. In the course folder: <code>uv sync --group retrieval</code>. (<code>uv run course check llm-training-basics</code> also notices and installs it.)</details>
<details><summary>Hint 2: "NameError: name 'rows' is not defined" (or 'vocab', 'x', 'model')</summary>The prompt forgets everything you typed when you restart it. Type the setup lines again first: <code>rows = load_questions("train")</code>, <code>vocab = build_vocab(rows)</code>, <code>x, y = features(rows, vocab)</code>. Your functions are probably fine.</details>
<details><summary>Hint 3: my numbers are a little different from the lesson's</summary>That's expected in the last digits: another CPU, or another number of threads, adds numbers up in a slightly different order, and training makes the small differences a little bigger. A loss within a few hundredths, an accuracy within a question or two, is the same result. A big difference (a loss that doesn't go down, an accuracy near 0.12) is a bug.</details>
<details><summary>Hint 4: the check says Git is tracking a .env file</summary>Run the steps the message gives: <code>git rm --cached</code> with the file's path (the file stays on your disk), make sure the <code>.gitignore</code> at the top of the course folder has a line <code>.env</code>, and commit. If a real key was in it, treat that key as leaked even if you never pushed: your earlier commit still holds it. Delete it on the provider's website and make a new one.</details>

<details><summary>Hint 5: every task fails, and the message says to keep SEED and VAL_SHARE</summary>Put <code>SEED = 0</code> and <code>VAL_SHARE = 0.2</code> back at the top of <code>train.py</code>. The checks compare your runs with the lesson's on the same validation set, and either change makes a different one. Change the other settings as you like.</details>

## Task 1: Tensors

<details><summary>Hint 1: build_vocab</summary>Make an empty set, <code>found = set()</code>. For each row, <code>found.update(words(row["question"]))</code>. Then number the sorted words: <code>{word: number for number, word in enumerate(sorted(found))}</code>.</details>
<details><summary>Hint 2: bag_of_words</summary><code>x = torch.zeros(len(texts), len(vocab))</code>. For <code>i, text in enumerate(texts)</code>, for each <code>word in words(text)</code>: <code>if word in vocab: x[i, vocab[word]] += 1</code>. Return <code>x</code>.</details>
<details><summary>Hint 3: encode_labels says float32</summary><code>torch.tensor([LABELS.index(row["lesson"]) for row in rows])</code> makes int64 from whole numbers on its own. Don't add a dtype.</details>
<details><summary>Hint 4: linear_by_hand crashes with "mat1 and mat2 shapes cannot be multiplied"</summary>The weight is stored (outputs, inputs), (8, 737) for the model's first layer. <code>x</code> is (questions, inputs). Turn the weight round: <code>x @ weight.T + bias</code>.</details>

## Task 2: A training loop

<details><summary>Hint 1: LessonFinder</summary>In <code>__init__</code>, after <code>super().__init__()</code>: <code>self.hidden = nn.Linear(vocab_size, hidden)</code> and <code>self.output = nn.Linear(hidden, len(LABELS))</code>. In <code>forward</code>: <code>return self.output(torch.relu(self.hidden(x)))</code>. No softmax at the end.</details>
<details><summary>Hint 2: train_epoch, step by step</summary><code>model.train()</code>, <code>loss_fn = nn.CrossEntropyLoss()</code>, <code>order = torch.randperm(len(x))</code>, <code>total = 0.0</code>. Then <code>for start in range(0, len(x), batch_size):</code> take <code>batch = order[start:start + batch_size]</code>, and: <code>optimizer.zero_grad()</code>, <code>loss = loss_fn(model(x[batch]), y[batch])</code>, <code>loss.backward()</code>, <code>optimizer.step()</code>, <code>total += loss.item() * len(batch)</code>. After the loop: <code>return total / len(x)</code>.</details>
<details><summary>Hint 3: fit gives different numbers every run</summary>The first line of <code>fit</code> is <code>torch.manual_seed(seed)</code>, with the parameter <code>seed</code>. Then <code>x, y = train</code>, <code>history = []</code>, and a loop over <code>range(1, epochs + 1)</code> that appends <code>{"epoch": epoch, "train_loss": train_epoch(model, optimizer, x, y, batch_size)}</code>.</details>
<details><summary>Hint 4: the .gitignore check fails</summary>Make the file <code>work/llm-training-basics/.gitignore</code> (inside your module folder, not the course folder's) with the lines in the lesson: a comment line, then the three rules <code>checkpoints/</code>, <code>*.pt</code> and <code>*.safetensors</code>. Then <code>git check-ignore -v work/llm-training-basics/checkpoints/lesson_finder.pt</code> should name your file. Commit it.</details>
<details><summary>Hint 5: "There's no committed loss_log.json"</summary>Run <code>uv run python work/llm-training-basics/train.py</code>: it writes the file. Then <code>git add work/llm-training-basics</code> and commit.</details>

## Task 3: A validation split and loss curves

<details><summary>Hint 1: stratified_split</summary><code>rng = random.Random(seed)</code> once, then <code>train, val = [], []</code>. <code>for lesson in LABELS:</code> <code>mine = [row for row in rows if row["lesson"] == lesson]</code>, <code>rng.shuffle(mine)</code>, <code>cut = round(len(mine) * val_share)</code>, <code>val += mine[:cut]</code>, <code>train += mine[cut:]</code>. Return <code>train, val</code>.</details>
<details><summary>Hint 2: evaluate</summary><code>model.eval()</code>, then inside <code>with torch.no_grad():</code> <code>scores = model(x)</code>, <code>loss = nn.CrossEntropyLoss()(scores, y).item()</code>, <code>accuracy = (scores.argmax(dim=1) == y).float().mean().item()</code>. Return <code>loss, accuracy</code>.</details>
<details><summary>Hint 3: fit with val</summary>After <code>train_loss = train_epoch(...)</code>, make <code>entry = {"epoch": epoch, "train_loss": train_loss}</code>. If <code>val is not None</code>: <code>entry["train_acc"] = evaluate(model, x, y)[1]</code> and <code>entry["val_loss"], entry["val_acc"] = evaluate(model, *val)</code>. Then append <code>entry</code>.</details>
<details><summary>Hint 4: "Your committed loss_log.json has no validation numbers"</summary>The file is from a run before Task 3. Run <code>train.py</code> again and commit the new <code>loss_log.json</code>.</details>

## Task 4: Spot and fix overfitting

<details><summary>Hint 1: dropout</summary>In <code>__init__</code>: <code>self.dropout = nn.Dropout(dropout)</code> (the parameter). In <code>forward</code>: <code>return self.output(self.dropout(torch.relu(self.hidden(x))))</code>.</details>
<details><summary>Hint 2: early stopping, the variables</summary>Before the loop: <code>best_loss = float("inf")</code>, <code>best_state = None</code>, <code>waited = 0</code>. After appending each epoch's entry, <code>if patience is not None and val is not None:</code> compare <code>entry["val_loss"]</code> with <code>best_loss</code>.</details>
<details><summary>Hint 3: early stopping, the rule</summary>Better: <code>best_loss = entry["val_loss"]</code>, <code>best_state = copy.deepcopy(model.state_dict())</code>, <code>waited = 0</code>. Not better: <code>waited += 1</code>, and <code>if waited >= patience: break</code>. After the loop: <code>if best_state is not None: model.load_state_dict(best_state)</code>.</details>
<details><summary>Hint 4: "the last epoch's, not the best epoch's"</summary><code>model.state_dict()</code> gives the model's own tensors, which keep changing as it trains. Keep a copy: <code>copy.deepcopy(model.state_dict())</code>.</details>
<details><summary>Hint 5: --final says results.json already holds a score</summary>That's on purpose: held-out is scored once. If your code really changed (a bug fix), delete <code>work/llm-training-basics/results.json</code> and run <code>--final</code> again. Don't do it to try for a better number.</details>

## Task 5: Run it on a real model

<details><summary>Hint 1: "Connection refused" with --label</summary>The fake model isn't running. Open a second terminal and run <code>uv run course fake-llm llm-training-basics</code> in the course folder. Check that its first line names <code>llm-training-basics</code>.</details>
<details><summary>Hint 2: label_with_model, the request</summary>For <code>start in range(0, len(questions), batch_size)</code>: <code>batch = questions[start:start + batch_size]</code>, <code>lines = "\n".join(f"{q['id']}: {q['question']}" for q in batch)</code>, <code>prompt = LABEL_PROMPT.format(lessons=", ".join(LABELS), questions=lines)</code>, <code>reply = chat([{"role": "user", "content": prompt}], response_format=LABEL_SCHEMA)</code>.</details>
<details><summary>Hint 3: label_with_model, the reply</summary><code>ids = [q["id"] for q in batch]</code>. For each <code>item in parse_json(reply)["labels"]</code>: keep it only if <code>isinstance(item, dict) and item.get("id") in ids and item.get("lesson") in LABELS</code>, as <code>labels[item["id"]] = item["lesson"]</code>.</details>
<details><summary>Hint 4: agreement and add_labelled</summary><code>shared = [i for i in theirs if i in ours]</code>; the share is how many of those have <code>ours[i] == theirs[i]</code>, divided by <code>len(shared)</code> (0.0 if there are none). <code>add_labelled</code> returns <code>rows + [{"id": q["id"], "question": q["question"], "lesson": labels[q["id"]], "split": "train"} for q in questions if q["id"] in labels]</code>.</details>
<details><summary>Hint 5: the live run says 429</summary>The free tier's limit: wait a minute and run it again. <code>--label</code> sends only 2 requests, so one minute is usually enough. For a daily limit, wait until tomorrow, or use Ollama.</details>

## Task 6: Save and reload a checkpoint

<details><summary>Hint 1: save_checkpoint</summary><code>path = Path(path)</code>, <code>path.parent.mkdir(parents=True, exist_ok=True)</code>, then <code>torch.save({"model": model.state_dict(), "optimizer": optimizer.state_dict(), "epoch": epoch, "vocab": vocab}, path)</code>.</details>
<details><summary>Hint 2: load_checkpoint</summary><code>checkpoint = torch.load(path, weights_only=True)</code>, <code>model = LessonFinder(len(checkpoint["vocab"]), hidden, dropout)</code>, <code>model.load_state_dict(checkpoint["model"])</code>, <code>optimizer = make_optimizer(model)</code>, <code>optimizer.load_state_dict(checkpoint["optimizer"])</code>, then return the four.</details>
