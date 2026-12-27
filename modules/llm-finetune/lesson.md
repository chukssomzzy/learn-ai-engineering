# Fine-tune an open model

In *Fine-tuning vs RAG, and the data* you built a training set for the
**lesson finder**: a beginner's question goes in, and out comes the lesson of
the course that answers it, as JSON. In this module you train models on it,
for real:

- a small **classifier**, fully fine-tuned on your computer's processor (the
  CPU), in about 20 seconds;
- a real language model, SmolLM2-135M, with **LoRA**, in a training loop you
  write yourself, in a few minutes on the CPU;
- a model twelve times bigger, SmolLM2-1.7B, with **QLoRA**, on a free GPU in
  Google Colab or Kaggle.

You measure every one of them on questions they never trained on. This is
what you'll see at the end of Task 3:

```
$ uv run python work/llm-finetune/evaluate.py
87 held-out questions    valid JSON   right lesson
  base_zero_shot               0.0%           0.0%
  base_three_shot             79.3%           6.9%
  tuned                      100.0%          65.5%
  tuned_other_prompt          65.5%          40.2%
wrote eval.json
```

The base model, even with three worked examples in its prompt, names the
right lesson for 7 questions in 100. After five minutes of training, it's 66
in 100. You'll also see why that last line, the same model asked in other
words, drops to 40.

This module calls no model API, so there is no fake model and no `.env` file
here: every model runs on your own machine (or on the free GPU). Start the
module now, so your files are ready while you read:

```bash
uv run course start llm-finetune
```

The first start downloads the two models it trains, SmolLM2-135M (272 MB)
and MiniLM (92 MB), and PyTorch with the libraries around it, if an earlier
module hasn't already.

**The last required task needs a free GPU notebook**: a Google account for
Colab, or a Kaggle account with a verified phone number. Nothing to pay, and
nothing to install. Task 5 walks you through it.

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt. The lines under
  it are what Python shows back. Lines starting with `...` are the rest of a
  block: press Enter on an empty `...` line to run the block.
- Commands like `uv ...` or `git ...` with no `>>>` in front: type them in the
  **terminal**. If you see `>>>`, type `exit()` first.
- Other code blocks: Python code for a file.

## Three ways to fine-tune

**Fine-tuning** means taking a model that has already been trained (a
**pretrained** model) and training it some more, on your own examples, so it
gets better at your task. A model is a function with **weights**: millions of
numbers that decide what it outputs. Training nudges those numbers, step by
step, so the model's output gets closer to the examples (you did this by hand
in *Training basics*).

There are three common ways to do it, and they differ in which weights move.

**Full fine-tuning** trains every weight. That's the strongest, and the most
expensive: the computer has to hold the model, a gradient for every weight
(how to nudge it), and the optimiser's own numbers for every weight (Adam
keeps two per weight). For a model of a billion parameters in 32-bit numbers,
that's 4 GB for the weights and three times as much again for training.

**LoRA** (Low-Rank Adaptation) freezes the model and trains a few small extra
matrices beside some of its layers. Only those train, so the gradients and the
optimiser's numbers are tiny. The result is an **adapter**: a few megabytes
that you add to the unchanged model.

![At the table in their hut a tiny explorer paints a coral lantern path on a thin clear leaf laid over one page of the great blue book, whose own painted hills stay dry and untouched, with no path where the leaf ends, while the big paint chest stands shut and the corners of two more leaves peek from between later pages: LoRA leaves the whole model as it was and trains only a few thin additions laid beside its layers.](images/a-leaf-over-the-page.webp)

**QLoRA** is LoRA on a model whose frozen weights are stored in 4 bits instead
of 16 or 32. The model takes a quarter of the memory or less, so a model with
billions of parameters fits on a free GPU.

The course's CPU spike (a quick experiment, run before this module was
built) measured the difference on SmolLM2-135M, batch 4 of 128 tokens, on a
free 2-core Codespace:

| | Memory at its peak | Time per step |
|---|---|---|
| Full fine-tune | 3.7 GB | 4.1 s |
| LoRA | 2.7 GB | 2.8 s |

On a model this small, the saving looks modest, because the frozen model
itself takes most of the memory. The bigger the model, the bigger the
saving: on a 7-billion-parameter model, full fine-tuning needs a large GPU of
its own, while LoRA's extra matrices still weigh only tens of megabytes.

## A classifier: the small, fast option

Look at the task again: a question goes in, and one of eight lesson names comes
out. That's **classification**, and it doesn't need a model that writes text
at all.

A **classifier** reads the whole question and gives back one score per lesson
(eight numbers called **logits**); the highest score wins. You'll build one
from MiniLM (`sentence-transformers/all-MiniLM-L6-v2`), the
22-million-parameter model behind your second embedder in *Retrieval tuning*.
MiniLM turns text into vectors, one per token; transformers can put a
**classification head** on top: one small new layer that turns the vector of
the first token (`[CLS]`, which training teaches to stand for the whole
question) into eight logits. Your embedder averaged the vectors instead; the
head doesn't.

```python
model = AutoModelForSequenceClassification.from_pretrained(
    MODEL, revision=REVISION, dtype=torch.float32, num_labels=len(LABELS),
    id2label=dict(enumerate(LABELS)), label2id={label: i for i, label in enumerate(LABELS)})
```

- `revision` pins the exact version of the model on the Hub, so everyone
  trains the same weights; `dtype=torch.float32` loads them as 32-bit numbers
  (see *The bfloat16 trap on a CPU* for why that matters on a CPU).
- `num_labels=8` makes the head with eight outputs.
- `id2label` names them: output 0 is `git-branches`, output 1 is
  `git-commits`, and so on. Predictions then read as lesson names.
- The head is new, so it starts with random weights. When the model loads,
  transformers prints a **load report** that lists `classifier.weight` and
  `classifier.bias` as `MISSING`, "newly initialized". That's expected:
  training fills them in.

Then you train every weight (a full fine-tune: the model is small enough).
Each step takes 16 questions, asks the model for its logits, and measures how
wrong they are with **cross-entropy loss**, as your tiny model did in
*Training basics*: low when the right lesson gets the highest score, high when
it doesn't. One pass over all 348 train questions is an **epoch**.

On this course's Mac (2 threads), 8 epochs (176 steps) took 16.8 seconds,
and held-out accuracy went from 9.2 % (a random head, about 1 in 8) to
**65.5 %**. After 3 epochs it was already 62.1 %. A free 2-core Codespace is
about three times slower, so expect about a minute.

## What LoRA trains

SmolLM2-135M is a language model: it predicts the next token, over and over,
to write text. Inside, it has 30 layers, and each layer has an **attention**
block with four big matrices of weights, called `q_proj`, `k_proj`, `v_proj`
and `o_proj` (q, k and v for query, key and value, o for output). Each is a
`Linear` layer: it multiplies its input by a weight matrix `W`.

LoRA leaves `W` frozen and adds a detour beside it, made of two thin matrices,
`A` and `B`:

```
output = W·x  +  (alpha / r) · B·(A·x)
```

- `A` squeezes the input (576 numbers, for SmolLM2) down to `r` numbers, and
  `B` widens them back. `r` is the **rank**: 8 here. So instead of training
  576 × 576 = 331,776 numbers, LoRA trains 576 × 8 + 8 × 576 = 9,216.
- `B` starts at zero, so at first the detour adds nothing: the model starts
  out exactly as it was, and training grows the detour from there.
- `alpha` scales the detour: the output is multiplied by `alpha / r`, here
  16 / 8 = 2. People usually set alpha to twice r and leave it.
- The **target modules** are the layers that get a detour. This module puts
  LoRA on the four attention matrices; the GPU task puts it on every linear
  layer, which trains more and usually learns a little more.
- `lora_dropout` (0.05) switches off a random 5 % of the detour's inputs at
  each step, a small guard against learning the train questions by heart.

PEFT (Hugging Face's Parameter-Efficient Fine-Tuning library) adds all of
that for you:

```python
config = LoraConfig(r=8, lora_alpha=16, lora_dropout=0.05,
                    target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
                    task_type="CAUSAL_LM")
model = get_peft_model(model, config)
```

`get_peft_model` freezes the model (every weight gets `requires_grad=False`)
and adds the `A` and `B` matrices, which train. After Task 2 you can count
them:

```python
>>> tokenizer, model = load_base()
>>> model = add_lora(model)
>>> model.print_trainable_parameters()
trainable params: 921,600 || all params: 135,436,608 || trainable%: 0.6805
```

Under 1 % of the weights train: 9,216 for each `q_proj` and `o_proj`, 6,144
for each `k_proj` and `v_proj` (SmolLM2's key and value matrices are
narrower: 192 outputs, not 576), in 30 layers. At 4 bytes each, the adapter
file is 3.7 MB, against 540 MB for the whole model.

## Loss on the completion only

A language model trains on **next-token prediction**: at each position, it
predicts the next token, and the loss measures how much probability it gave
the right one. Each training example here is the prompt followed by the
completion, in the training format from *Fine-tuning vs RAG, and the data*:

```
Question: How do I undo my last commit?
Reply with JSON naming the lesson that answers it.
JSON: {"lesson": "git-undo"}<|endoftext|>
```

You don't want the model to learn to write questions: you want it to learn
the answer. So the loss should count only the **completion**, the part after
`JSON:`. That's done with the **labels**: for each token, the label is the
token the model should predict there, or **-100**, a number PyTorch's loss
skips. Every prompt token gets -100; every completion token gets its own
number.

```python
>>> tokenizer, model = load_base()
>>> example = build_example(tokenizer, "How do I undo my last commit?", "git-undo")
>>> example["input_ids"][:35]
[17872, 42, 1073, 536, 339, 40178, 957, 1596, 2793, 47, 198, 9302, 318, 351, 20110, 19492, 260, 5040, 338, 5360, 357, 30, 198, 27936, 42, 9583, 1325, 258, 1799, 476, 16422, 29, 43535, 23597, 0]
>>> example["labels"][:35]
[-100, -100, -100, -100, -100, -100, -100, -100, -100, -100, -100, -100, -100, -100, -100, -100, -100, -100, -100, -100, -100, -100, -100, -100, -100, 9583, 1325, 258, 1799, 476, 16422, 29, 43535, 23597, 0]
>>> [tokenizer.decode([i]) for i in example["input_ids"][23:35]]
['JSON', ':', ' {"', 'less', 'on', '":', ' "', 'git', '-', 'undo', '"}', '<|endoftext|>']
```

- The prompt is 25 tokens, all labelled -100. The completion is 10: ` {"`,
  `less`, `on`... and the last one, token 0, `<|endoftext|>`.
- The **end-of-text token** at the end teaches the model to stop after the
  JSON. Without it, a tuned model writes the JSON, then keeps going, with
  whatever comes next in its imagination.
- The model itself shifts the labels by one place (the prediction at
  position *i* is scored against the label at *i* + 1): you give it labels
  lined up with the input, and transformers does the rest.

### Padding

A **batch** trains several examples in one step, as a table of numbers with
one row per example. Rows must be the same length, so short examples get
**padding**: extra tokens at the end. SmolLM2 has no padding token of its
own, so it pads with its end-of-text token (token 0). Two more lists say what
padding is:

- `attention_mask`: 1 for a real token, 0 for padding. The model ignores the
  zeros.
- the labels of padding: -100 too. Otherwise the model learns to write
  end-of-text tokens forever.

`build_example()` pads every example to `MAX_LENGTH` (128 tokens; the longest
example in the data has 68). The starter's `make_batch()` then cuts off the
padding columns that no example in the batch needs, so a batch of short
questions doesn't waste time on 128 columns:

```python
>>> other = build_example(tokenizer, "What is a dictionary in Python, and how do I make one?", "python-dicts")
>>> batch = make_batch([example, other])
>>> {key: tuple(value.shape) for key, value in batch.items()}
{'input_ids': (2, 41), 'attention_mask': (2, 41), 'labels': (2, 41)}
```

TRL, the library you'll use on the GPU, does all of this itself when you give
it `prompt` and `completion` columns. Writing it once by hand is how you know
what it does.

## The same format in training and use

A fine-tuned model has learned one pattern of text, character for character.
Ask it in that pattern and it does what it learned; ask in other words and
it's back to guessing. So the prompt is a constant, `PROMPT`, in `lora.py`,
and `evaluate.py` imports that same constant to score with.

Task 3 measures what other words cost. `OTHER_PROMPT` asks the same question
differently:

```python
PROMPT = "Question: {question}\nReply with JSON naming the lesson that answers it.\nJSON:"
OTHER_PROMPT = "Which lesson answers this question? {question}\nAnswer in JSON:"
```

The tuned model's right answers fell from 65.5 % to 40.2 %, and a third of its
answers weren't valid JSON any more.

Chat models have the same rule in another form: a **chat template**. A chat
model reads one long text in which special tokens mark who says what (the
ChatML template of SmolLM2's instruct version writes `<|im_start|>user`,
then the message, then `<|im_end|>`). If you fine-tune a chat model, train
with its own template (`tokenizer.apply_chat_template()` writes it), and use
it in exactly the same way afterwards. TRL applies the template for you when
you give it a `messages` column. The base SmolLM2 has no chat template: plain
prompt and completion it is.

## The training loop

`train_lora()` is the loop from *Training basics*, with a language model:

```python
optimizer = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad],
                              lr=learning_rate)
model.train()
for step in range(steps):
    batch = make_batch(...)            # the next batch_size examples
    loss = model(**batch).loss         # labels in the batch: transformers computes the loss
    loss.backward()                    # a gradient for each trainable weight
    optimizer.step()                   # nudge those weights
    optimizer.zero_grad()              # clear the gradients for the next step
    losses.append(round(loss.item(), 4))
```

- The optimiser gets only the weights with `requires_grad`: the LoRA
  matrices.
- `model.train()` turns dropout on; `model.eval()` (before scoring) turns it
  off.
- The examples come in a new random order each epoch, from a seeded
  `random.Random(seed)`, so a run can be repeated exactly.

The **hyperparameters**, the settings you choose rather than learn, are the
spike's, at the top of `lora.py`:

| Setting | Value | What it does |
|---|---|---|
| `STEPS` | 300 | training steps: 300 × 4 = 1,200 examples, about 3.4 epochs |
| `BATCH_SIZE` | 4 | examples per step |
| `LEARNING_RATE` | 5e-4 | how big each nudge is; LoRA takes a bigger one than a full fine-tune (5e-5 for the classifier) |
| `LORA_R`, `LORA_ALPHA` | 8, 16 | the rank and the scale |
| `MAX_LENGTH` | 128 | tokens per example, at most |

The spike found that a step of about 1,000 tokens (4 × 256) is the most a
free 2-core Codespace's memory (4.3 GB free) can take: 8 × 256 was killed.
These examples are short, so 4 × 128 at most is far below that.

Every script takes `--steps` (the classifier: `--epochs`), so you can try a
few steps first. On this course's Mac, 300 steps took 95 seconds; the
spike measured a free 2-core Codespace at about three times slower, so about
5 minutes there.

## Reading the loss

`lora.py` prints the average loss of each 25 steps. This is the course's run:

```
step 25: mean loss of the last 25 steps 1.661
step 50: mean loss of the last 25 steps 0.288
step 75: mean loss of the last 25 steps 0.137
step 100: mean loss of the last 25 steps 0.141
...
step 275: mean loss of the last 25 steps 0.088
step 300: mean loss of the last 25 steps 0.043
```

The first steps' loss was about 3.5: the model hadn't seen the format. Within
50 steps it learned the JSON shape (the easy part: the same 7 tokens around
every answer), and the loss fell fast. After that it falls slowly, and ends
near 0.04: the model is almost certain of every train question's answer.

That's **overfitting**. A loss of 0.04 means the model knows the 348 train
questions nearly by heart, but it gets only 66 % of the held-out ones right.
The training loss tells you the model learned *the train set*; only held-out
questions tell you whether it learned *the task*. The spike saw the same: loss
0.06, 48 % held-out.

Three ways to read a loss log:

- **Use averages over windows**, not single steps: one step's loss depends on
  which four questions it drew. The checks compare the mean of the first
  quarter of the log with the mean of the last quarter.
- **A loss that doesn't fall** means nothing trains: a missing
  `optimizer.step()`, a learning rate far too small, or no trainable weights.
- **A loss that jumps up, or becomes `nan`**, usually means the learning rate
  is too big.

More steps aren't always better. On held-out questions, 40 steps gave 39 %,
60 steps 56 %, 100 steps 56 % and 300 steps 66 %: most of the gain comes
early, and a little more after. (That comparison was made on the held-out
questions to show you the curve, after the settings were fixed. To choose the
number of steps in a real project, compare on a validation split cut from the
train questions, and keep the held-out ones for the final score; see
*Evaluating fairly*.)

## Evaluating fairly

To know what fine-tuning bought you, compare the tuned model with the **base
model** (the same model without the adapter) on the same held-out questions,
asked the same way. But asked how? A base model has never seen your format.
Ask it cold (**zero-shot**) and it writes anything:

- base, zero-shot: 0 % valid JSON. It continues the text as if it were a web
  page.

That comparison flatters the tuned model. The honest baseline gives the base
model a few worked examples in its prompt (**few-shot**), so it can at least
copy the format. Your `few_shot_prefix()` writes three, one for each of the
first three lessons, in exactly the training format, each followed by a blank
line:

```python
>>> train = load_questions("train")
>>> print(few_shot_prefix(train))
Question: What is a git branch?
Reply with JSON naming the lesson that answers it.
JSON: {"lesson": "git-branches"}

Question: Which git command do you use the most to see changed, staged, and untracked files?
Reply with JSON naming the lesson that answers it.
JSON: {"lesson": "git-commits"}

Question: what is a merge conflict
Reply with JSON naming the lesson that answers it.
JSON: {"lesson": "git-conflicts"}

```

- base, 3-shot: 79.3 % valid JSON, 6.9 % right lesson. It copies the format,
  and makes the lessons up: `git-staging`, `git-changes`, `dictionary`...
- With one example of each of the eight lessons (8-shot), it was 100 % valid
  JSON and still 8.0 % right. The base model can't do this task from
  examples; it needs training.

**Score once, on held-out questions only.** The held-out split is the course's
test set: never trained on, never tuned against. If you change your settings
until the held-out score looks good, the held-out set has become part of
training, and the score is no longer honest (a validation split is for tuning,
as in *Training basics*).

**Know the noise.** With 87 questions, a score of 66 % has a standard error of
about 5 points (√(0.66 × 0.34 / 87) ≈ 0.05, as in *Evals 1: test sets and
metrics*). A change of 2 or 3 points means nothing at this size; 59 points
(7 % → 66 %) is real.

**Greedy and short.** Scoring generates with `do_sample=False` (always the
likeliest token, so the same model gives the same answers every time) and
`max_new_tokens=16`: the longest right answer, `{"lesson": "python-functions"}`,
is 11 tokens. Only the first line counts, so a base model that writes the
JSON and then another question still scores.

## Adapters: small, swappable, merged or not

`model.save_pretrained(ADAPTER)` on a PEFT model saves only the adapter: its
`A` and `B` matrices (`adapter_model.safetensors`, 3.7 MB) and its settings
(`adapter_config.json`, which names the base model, the rank, alpha and the
target modules). To use it, load the base model and put the adapter on top:

```python
tokenizer, base = load_base()
tuned = PeftModel.from_pretrained(base, ADAPTER)
```

That's what `load_tuned()` in `evaluate.py` does. Adapters are why LoRA is
popular in production:

- **Small**: 3.7 MB instead of 540 MB here; for a 7B model, tens of
  megabytes instead of 14 GB.
- **Swappable**: one copy of the base model in memory, and an adapter per task
  or per customer, switched in milliseconds. Inference servers such as vLLM
  can serve many adapters on one base model at once.

Or you **merge** it. `merge_and_unload()` adds each `(alpha / r) · B·A` into
its frozen `W` and removes the detours, leaving a plain transformers model
with the same layers as the base. It gives the same answers as the base with
the adapter (its numbers differ only by rounding; Task 4 checks the answers),
runs a little faster (no detour), and works with tools that know nothing
about PEFT, like a conversion to GGUF for Ollama (*Open models: Hugging Face
and Ollama*). But it's a whole model again: 538 MB in float32.

## When a classifier beats an LLM

Put your two CPU results side by side:

| | Classifier (MiniLM) | LoRA (SmolLM2-135M) |
|---|---|---|
| Held-out accuracy | 65.5 % | 65.5 % |
| Parameters | 22 million | 135 million |
| Training on this Mac | 17 s (8 epochs) | 95 s (300 steps) |
| An answer | one forward pass, always one of the 8 lessons | up to 16 generated tokens, then parse the JSON |

The same accuracy, for a sixth of the model and a fifth of the training, and
it can never answer with a lesson that doesn't exist or with broken JSON. The
spike, on the uncleaned data, found the classifier ahead (74 % against 48 %).
For a fixed set of labels, try a classifier first.

A language model earns its cost when the output is open: free text, a summary,
a JSON object with many fields, a label set that changes without retraining,
or when one model must do several jobs. Choosing the smaller tool when it's
enough is part of the job.

## What to commit, and where weights go

A Git repository is for code and small files. Model weights are big binary
files that change completely each time you train; they'd bloat the history
forever. So:

- **Commit**: the scripts, the settings (`lora_config.json`), the logs and
  results (`lora_log.json`, `eval.json`...), and small adapters like this
  one (3.7 MB).
- **Don't commit**: full models (`merged/`, 538 MB), the classifier's weights
  (`classifier/`), checkpoints. Their place is the **Hugging Face Hub** (a
  Git repository built for model files), **Git LFS** (large files kept
  outside the history), or an **artifact store** (cloud storage that keeps
  each training run's outputs, as MLflow or Weights & Biases do).

The course's own `.gitignore` already ignores `*.safetensors`, `*.bin`,
`*.gguf`, `*.pt` and checkpoint folders, except your adapter's file,
`work/llm-finetune/adapter/adapter_model.safetensors`. In Task 1 you write
your module's own `work/llm-finetune/.gitignore`, as you would in a project of
your own:

```
classifier/
merged/
```

A folder name with a slash ignores the whole folder: the weights, and the
config and tokenizer files that go with them. Rules in a deeper `.gitignore`
win over the root's. If you add `*.safetensors` to yours, it would ignore your
adapter too: add `!adapter/adapter_model.safetensors` on a line after it (a
`!` un-ignores). To see which rule decides a file, ask Git:

```bash
git check-ignore -v work/llm-finetune/classifier/model.safetensors
```

It prints the file, the line number and the rule (and nothing for a file no
rule ignores).

**A professional habit: push your adapter to the Hub.** On a real project,
you'd publish the adapter so others (and your deployment) can load it by name:
`model.push_to_hub("your-name/smollm2-lesson-finder")` on the PEFT model, after
logging in with `hf auth login` and a Hugging Face token with write access.
The adapter's model card (PEFT writes `adapter/README.md`) is where you'd
record the data, the settings and the held-out score. It's not part of this
module's checks.

## GPU notebooks: Colab and Kaggle

A **GPU** (graphics processing unit) does thousands of multiplications at
once: what takes minutes on a CPU takes seconds on a GPU. You don't need to
own one. Two services lend you one for free, in a **notebook**: a page of
code cells you run one by one in the browser, on their machine.

- **Google Colab** (colab.research.google.com): sign in with a Google account.
  Runtime → Change runtime type → **T4 GPU**. The free tier makes no promises:
  Google says GPUs are "heavily restricted" for free users, a notebook runs for
  at most 12 hours, and an idle one is stopped sooner. Some days there's no GPU
  for you; try again later, or use Kaggle.
- **Kaggle** (kaggle.com): sign in, and verify your phone number (Settings →
  Phone verification): Kaggle turns on GPUs and internet access only for
  verified accounts. In a notebook: Settings → Accelerator → **GPU T4 x2**,
  and Settings → Internet → on. Kaggle gives a weekly GPU quota, shown in
  your account.

Both give an **NVIDIA T4**: 16 GB of memory, a card from 2018. One thing
matters about it here: **a T4 has no bfloat16**. Train in **float16**
(`fp16=True`, and `bnb_4bit_compute_dtype=torch.float16`); asking for bfloat16
fails or crawls.

![At first light a flat-topped cloud with a small workshop on it, an enormous blue book still open on its bench, lifts off the hillside and drifts away, its mooring rope hanging loose from the post and its ladder swinging clear of the grass, while the tiny explorer stands safely below hugging one logbook: a free GPU notebook is a lent machine, and when its session ends everything left on it goes with it, so you bring your results down first.](images/a-borrowed-cloud.webp)

A notebook's machine is temporary. When the session ends (you close the tab
for too long, it runs out of time, or it drops), **every file on it is gone**:
the model, the results, `gpu_run.json`. So:

- download what you need as soon as the run finishes (the notebook's last
  cell starts the download of `gpu_run.json` for you in Colab);
- if the session drops in the middle, nothing is lost but time: Runtime → Run
  all again;
- for long runs, save checkpoints somewhere that lasts (your Google Drive, or
  the Hub). This one takes about 10 minutes, so a rerun is cheaper.

## QLoRA: 4-bit weights

QLoRA (Dettmers and others, 2023) made fine-tuning big models on one GPU
practical. It's LoRA, with three tricks for the frozen model:

- **4-bit NormalFloat (NF4)**: each frozen weight is stored in 4 bits, one of
  16 levels. The levels aren't evenly spaced: they're placed where a model's
  weights usually are (they cluster around zero, in a bell curve), so 4 bits
  lose less than you'd think. The weights are stored in blocks of 64, each
  with its own scale.
- **Double quantisation**: those scales are quantised as well, to 8 bits
  each, saving about another 0.4 bits per weight.
- **A compute dtype**: for each multiplication, the 4-bit weights are turned
  back into 16-bit numbers (`float16` on a T4), used, and dropped.

The LoRA matrices stay in full precision and train as before. In
transformers, bitsandbytes does the 4-bit part:

```python
quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                           bnb_4bit_use_double_quant=True,
                           bnb_4bit_compute_dtype=torch.float16)
model = AutoModelForCausalLM.from_pretrained(REPO, revision=REVISION, quantization_config=quant,
                                             device_map={"": 0}, dtype=torch.float16)
```

SmolLM2-1.7B has 1.71 billion parameters: 3.4 GB in 16 bits. The spike's
QLoRA run on a free T4 peaked at **2.0 GB** of GPU memory, training included
(this module's notebook: 1.66 GB). The notebook runs bitsandbytes' 4-bit
layers on an NVIDIA GPU (CUDA), the setup it's tested on: this part isn't for
your CPU.

On the GPU you don't write the loop: **TRL**'s `SFTTrainer` (supervised
fine-tuning) does it, from a dataset with `prompt` and `completion` columns.
It tokenizes, masks the prompt with -100 (`completion_only_loss=True`), adds
the end-of-text token if the completion lacks one, pads, batches, and runs the
same loop you wrote, with extras: a learning-rate schedule
(`lr_scheduler_type="cosine"` lowers it smoothly to zero, after a short
`warmup_steps` climb), **gradient checkpointing** (recomputes some numbers
instead of storing them, to save memory) and mixed precision. You give it the
`LoraConfig` as `peft_config`, and it adds LoRA to the 4-bit model.

This module's notebook on a free Colab T4 (2026-12-20, SmolLM2-1.7B, LoRA r=16
on every linear layer, 2 epochs at batch 8 on the 348 training questions):
load 53 s, training 99 s (88 steps), peak GPU memory 1.66 GB, scoring 16 s per
model; base 3-shot **5.7 %** right lesson, tuned **60.9 %**. The twelve times
bigger model learned the task in under two minutes.

## DPO: learning from preferences

Fine-tuning on examples (**SFT**, supervised fine-tuning) shows the model one
right answer per prompt. Often you have something else: two answers, and a
judgement of which is better. That's a **preference pair**:

```json
{"question": "How do I undo my last commit?", "chosen": "git-undo", "rejected": "python-dicts"}
```

**DPO** (Direct Preference Optimization, Rafailov and others, 2023) trains on
pairs directly. For each pair, it compares how much more likely the model
makes the chosen answer than the rejected one, against a **reference model**:
a frozen copy of the model before DPO (here, your tuned adapter).

```
margin = beta · [ (log p(chosen) − log p_ref(chosen)) − (log p(rejected) − log p_ref(rejected)) ]
loss = −log sigmoid(margin)
```

- `log p(chosen)` is the sum of the log-probabilities of the chosen
  completion's tokens: `sequence_logprob()` adds them up, using the same -100
  labels as training.
- The **reward** of an answer is how far its log-probability moved from the
  reference's, times `beta`. The loss pushes the chosen answer's reward above
  the rejected one's.
- At the start the model *is* the reference, every margin is 0, and the loss
  is −log(0.5) = log 2 ≈ 0.693.
- **beta** (0.1 here) limits how far the model may drift from the reference:
  a smaller beta lets it move further.
- The **reward accuracy** is the share of pairs whose margin is above 0.

```python
>>> import torch
>>> loss, reward_accuracy = dpo_loss(torch.tensor([-0.5, -1.0]), torch.tensor([-6.0, -0.5]),
...                                  torch.tensor([-1.0, -1.0]), torch.tensor([-4.0, -1.0]))
>>> round(loss.item(), 4), reward_accuracy
(0.6472, 0.5)
```

In the first pair, the chosen answer gained 0.5 against the reference and the
rejected one lost 2.0: margin 0.1 × (0.5 + 2.0) = 0.25. In the second, the
chosen didn't move and the rejected gained 0.5: margin -0.05. One of the two
pairs goes the right way, and the loss, 0.647, is a little below log 2.

In the course's run (100 steps of 4 pairs, learning rate 1e-5), the loss went
from 0.684 (the first 25 steps) to 0.615 (the last 25), and the reward
accuracy from 73 % to 90 %. Held-out accuracy: 67.8 %, against 65.5 % before:
two questions, inside the noise. Almost all of the change was pushing the
rejected answers down (their log-probability fell by 3.6 on average) while the
chosen ones barely moved (+0.05). With a learning rate of 5e-5, the loss fell
further (0.46), and held-out accuracy fell to 48.3 %: DPO pulled the model
away from what SFT taught it.

DPO shines where there is no single right answer to copy: tone, length,
helpfulness, refusing what it should refuse. That's how chat models are
tuned on human preferences. For a task with one right label, SFT already
says everything a pair would. Measure, and keep what helps.

## The bfloat16 trap on a CPU

**bfloat16** is a 16-bit number format with the range of float32 and less
precision. GPUs made since 2020 (not the T4) compute in it fast, and many
models are saved in it. transformers 5 loads a model in the type its weights
were saved in, and SmolLM2's are bfloat16.

On most CPUs that's a trap: they have no fast bfloat16 maths, so every
operation is converted step by step. The course's spike measured LoRA
training in bfloat16 at **3.7 to 35 times slower** than in float32, on the
CPUs of free Codespaces (on a Mac, about 50 times slower). So every CPU load
here says `dtype=torch.float32`:

```python
model = AutoModelForCausalLM.from_pretrained(MODEL, revision=REVISION, dtype=torch.float32)
```

float32 takes twice the memory (540 MB for SmolLM2-135M), which a CPU has.

## Functions

The rules from *Your first Python functions* still hold. A few things to know
for this module:

- **Five files, one per task**, each with its own functions to write:
  `classifier.py` (Task 1), `lora.py` (Task 2), `evaluate.py` (Task 3),
  `merge.py` (Task 4) and `dpo.py` (Task 6). Task 5 is the notebook,
  `qlora.ipynb`.
- **Later files import earlier ones.** `evaluate.py` starts with
  `from lora import ADAPTER, PROMPT, load_base, load_questions`, so it uses
  your `load_base()`. Keep the files in `work/llm-finetune/`, side by side.
- **Keep the `def` lines as the starter has them.** Some parameters have
  defaults, like `train_lora(train, steps=STEPS, ...)`: `train_lora(train)`
  trains 300 steps, and the checks call `train_lora(rows, steps=2)`. Use the
  parameters in your code, not the constants.
- **Two or three values back.** `load_base()` gives back
  `(tokenizer, model)`, `train_lora()` gives back `(model, tokenizer, losses)`:
  `return model, tokenizer, losses`.
- **Don't change the starter's constants and ready-made parts** (`PROMPT`,
  `MODEL`, `REVISION`, `make_batch()`, `generate()`...): the checks compare
  your results with what those give.

## Try your function

Run a script at any point, with few steps first:

```bash
uv run python work/llm-finetune/lora.py --steps 10
```

To try one function on its own, open the prompt with your file loaded:

```bash
uv run python -i work/llm-finetune/lora.py
```

`-i` loads the file and opens the prompt without running `main()`: the line
`if __name__ == "__main__" and not sys.flags.interactive:` at the bottom of
each script skips it under `-i`, so nothing trains and no results file changes.

Your functions are ready to use, with the starter's constants and helpers.
Each row of the data is a dictionary; the code uses its `"id"`, `"question"`
and `"lesson"`:

```python
>>> train = load_questions("train")
>>> len(train), len(load_questions("held_out"))
(348, 87)
>>> train[0]
{'id': 'q003', 'question': 'Which git command do you use the most to see changed, staged, and untracked files?', 'lesson': 'git-commits', 'answer': 'You use git status to see which files have changed, are staged, or are untracked.', 'split': 'train'}
```

The prompt loads your file **once**, when it starts. After you edit and save,
type `exit()` and run the same command again (the Up arrow key brings it
back). The new prompt has forgotten every name you typed, so each example
starts with the lines that make them again.

The first time a model loads, you may see a warning that `HF_TOKEN` isn't
set. It's harmless: the models here are public, and no token is needed.

Don't leave test lines like `print(build_example(...))` at the bottom of a
file. The checks load your whole file, and a stray line runs as soon as it
loads.

## Reading an error

Read a traceback from the bottom up: the last line says **what** went wrong,
the `File` lines above it say **where**. These are the ones you'll meet:

| Last line | What it usually means |
|---|---|
| `NotImplementedError` | You called a function that isn't written yet (maybe one from an earlier task: `evaluate.py` uses `lora.py`'s). |
| `ModuleNotFoundError: No module named 'lora'` | You ran a copy of `evaluate.py` from another folder, or renamed `lora.py`. Keep the five files together in `work/llm-finetune/`. |
| `OSError: We couldn't connect to 'https://huggingface.co' ...` | The model isn't downloaded and there's no network. Run `uv run course models` once while you're online. |
| `ValueError: Expected input batch_size (...) to match target batch_size (...)` | Your labels aren't the same length as your input ids. In `build_example()`, cut and pad all three lists to `max_length`. |
| `RuntimeError: ... must have the same length` or `ValueError: expected sequence of length 128 at dim 1 (got 35)` | One of your examples isn't padded: every list `build_example()` gives back holds exactly `max_length` numbers. |
| `Killed` (and nothing else) | The computer ran out of memory, and the system stopped Python. Close other programs; don't raise `BATCH_SIZE` or `MAX_LENGTH` on a Codespace. |
| Training is very slow (many seconds a step) | The model loaded in bfloat16. Pass `dtype=torch.float32` (see *The bfloat16 trap on a CPU*). |
| `FileNotFoundError: ... adapter/adapter_config.json` or `Can't find 'adapter_config.json'` | There's no adapter yet: run `lora.py` (Task 2) before `evaluate.py`, `merge.py` or `dpo.py`. |
| `AssertionError: No GPU: Runtime > Change runtime type > T4 GPU` | In the notebook: the session has no GPU. Change the runtime type (Colab) or the accelerator (Kaggle), then Run all. |
| `torch.OutOfMemoryError: CUDA out of memory` | In the notebook: something else holds the GPU's memory. Runtime → Restart session, then Run all. |
| `ERROR: pip's dependency resolver ... cudf ... pyarrow` | In Colab, while installing: a warning about a package this notebook doesn't use. Harmless. |
| `AssertionError: That isn't the course's questions file.` | In the notebook: the file downloaded (or uploaded) isn't the course's `data/finetune-questions.jsonl`. Upload the one from your course folder. |
| `KeyError: 'label'` (or another name) | A row has no such key. Each row's keys are `"id"`, `"question"`, `"lesson"`, `"answer"` and `"split"`: see `train[0]` in *Try your function*. |
| `NameError: name 'train' is not defined` (or `'tokenizer'`, `'model'`) | You restarted the prompt, so the names you typed earlier are gone. Type the lines that make them again. |

## Your project

You'll fine-tune the lesson finder four ways. Your folder,
`work/llm-finetune/`, has:

- `classifier.py`: Task 1, the MiniLM classifier.
- `lora.py`: Task 2, LoRA on SmolLM2-135M, with the training format, the
  settings, `load_questions()` and `make_batch()` ready-made.
- `evaluate.py`: Task 3, scoring, with `generate()` and `load_tuned()`
  ready-made.
- `merge.py`: Task 4, merging the adapter.
- `qlora.ipynb`: Task 5, the GPU notebook, with four TODOs.
- `dpo.py`: Task 6 (optional), DPO.

Each script's `main()` is ready-made: it runs your functions and writes the
results files. Everything trains on `data/finetune-questions.jsonl`, the
course's 348 train questions, and is scored on its 87 held-out ones, so your
numbers compare with the lesson's and with everyone else's. (To train on the
`train.jsonl` you built in *Fine-tuning vs RAG, and the data* instead, change
`load_questions()`; keep scoring on the course's held-out questions, which
your data never touched.)

**First, the quiz.** Answer the questions in `work/llm-finetune/quiz.yaml`,
then check it:

```bash
uv run course check llm-finetune
```

The project is only graded once the quiz passes. Wrong answers come with a
link to the section to re-read.

**How every task works.** Each function you write has `raise
NotImplementedError` ("not written yet") inside. After each task, **save**,
**run** the script (it trains or scores for real and writes its results),
**commit**, then **check**:

```bash
uv run course check llm-finetune
```

The checks never train for long. They read the results files and the adapter
you **committed**, try your functions on a few examples, and score your
committed adapter on 16 held-out questions to see that it gives the answers
your `eval.json` records. The checks read your last commit, so commit first,
then check, as each task's last step does. If a check says a file "isn't
committed yet", commit it and check again. A check run takes a minute or two.

### Task 1: Fine-tune a small classifier on the CPU

Read *A classifier: the small, fast option* first. In `classifier.py`:

1. Write `load_classifier()`: the tokenizer,
   `AutoTokenizer.from_pretrained(MODEL, revision=REVISION)`, and the model,
   with the call in *A classifier: the small, fast option*.
   `return tokenizer, model`.
2. Write `encode(tokenizer, questions)`: call the tokenizer on the list of
   questions with `padding=True, truncation=True, max_length=MAX_LENGTH,
   return_tensors="pt"`, and return what it gives.
3. Write `predict(model, tokenizer, questions)`:
   - `model.eval()`, then, inside `with torch.no_grad():` (no gradients
     needed to predict), `logits = model(**encode(tokenizer, questions)).logits`;
   - `logits.argmax(dim=-1).tolist()` gives each question's best output
     number; return the list of `model.config.id2label[i]` for each.
4. Write `accuracy(model, tokenizer, rows)`: predict the lesson of every row
   (in slices of 32 rows, to keep memory small), count the rows where the
   prediction equals `row["lesson"]`, and return that count divided by
   `len(rows)`.
5. Write `train_classifier(train, held_out, epochs=EPOCHS, ...)`:
   - `torch.manual_seed(seed)` (the new head starts random: the seed makes
     it the same every run), then load the classifier, and
     `before = accuracy(model, tokenizer, held_out)`;
   - `optimizer = torch.optim.AdamW(model.parameters(), lr=learning_rate)`,
     `rng = random.Random(seed)`, `losses = []`, and
     `start = time.perf_counter()`;
   - for each epoch: `model.train()`, copy the train rows and
     `rng.shuffle()` the copy; then for each slice of `batch_size` rows:
     encode their questions, make `labels = torch.tensor([LABELS.index(row["lesson"]) for row in part])`,
     `loss = model(**batch, labels=labels).loss`, then `loss.backward()`,
     `optimizer.step()`, `optimizer.zero_grad()`, and
     `losses.append(round(loss.item(), 4))`. Print the epoch's mean loss.
   - afterwards: `after = accuracy(model, tokenizer, held_out)`, and return
     `model, tokenizer, results`, where `results` is a dictionary with
     `"model"`, `"revision"`, `"labels"` (LABELS), `"epochs"`,
     `"batch_size"`, `"learning_rate"`, `"steps"` (`len(losses)`),
     `"seconds"` (rounded to 1 place), `"before"` and `"after"` (rounded to 3
     places) and `"loss_log"` (`losses`).
6. Make `work/llm-finetune/.gitignore`, with one line: `classifier/` (see
   *What to commit, and where weights go*).
7. Run it:

   ```bash
   uv run python work/llm-finetune/classifier.py
   ```

   ```
   348 train questions, 87 held out, 8 lessons
   [transformers] BertForSequenceClassification LOAD REPORT from: sentence-transformers/all-MiniLM-L6-v2
   ...
   classifier.weight | MISSING |
   classifier.bias   | MISSING |
   ...
   epoch 1: mean loss 2.029
   epoch 2: mean loss 1.779
   ...
   epoch 8: mean loss 0.360
   held-out accuracy: 9.2% before, 65.5% after 176 steps (16.8 s)
   wrote classifier.json; the weights are in classifier/ (not for Git)
   ```

   The `MISSING` lines are the new head (see *A classifier: the small, fast
   option*). Your time will differ; the accuracies should match, since the
   seed fixes everything.
8. Commit, then check and push. `git status -uall` should list
   `classifier.json` and `.gitignore`, but nothing inside `classifier/`. The
   checks read your last commit, so commit first:

   ```bash
   git status -uall
   git add work/llm-finetune
   git commit -m "llm-finetune: a classifier"
   uv run course check llm-finetune
   git push
   ```

### Task 2: LoRA on SmolLM2-135M, with loss on the completion only

Read *What LoRA trains*, *Loss on the completion only* and *The training
loop* first. In `lora.py`:

1. Write `load_base()`: the tokenizer from `MODEL` at `REVISION`, with
   `tokenizer.pad_token = tokenizer.eos_token`; the model,
   `AutoModelForCausalLM.from_pretrained(MODEL, revision=REVISION, dtype=torch.float32)`;
   then `model.generation_config.pad_token_id = tokenizer.pad_token_id` (so
   generating doesn't warn about it). `return tokenizer, model`.
2. Write `completion_for(tokenizer, lesson)`: a space,
   `json.dumps({"lesson": lesson})`, then `tokenizer.eos_token`.
3. Write `build_example(tokenizer, question, lesson, max_length=MAX_LENGTH)`:
   - `prompt_ids = tokenizer(PROMPT.format(question=question))["input_ids"]`,
     and `completion_ids` the same way from `completion_for(tokenizer, lesson)`;
   - `input_ids = (prompt_ids + completion_ids)[:max_length]`, and
     `labels = ([IGNORE] * len(prompt_ids) + completion_ids)[:max_length]`;
   - `padding = max_length - len(input_ids)`; return a dictionary:
     `"input_ids"` is `input_ids` plus `padding` times
     `[tokenizer.pad_token_id]`, `"attention_mask"` is `[1]` for each real
     token plus `[0]` for each pad, and `"labels"` is `labels` plus `padding`
     times `[IGNORE]`.

   Try it with the example in *Loss on the completion only*: the lists must
   match.
4. Write `add_lora(model, r=LORA_R, alpha=LORA_ALPHA, dropout=LORA_DROPOUT)`:
   the `LoraConfig` from *What LoRA trains*, with your parameters and
   `target_modules=TARGET_MODULES`, then `return get_peft_model(model, config)`.
   Try `model.print_trainable_parameters()`: 921,600.
5. Write `train_lora(train, steps=STEPS, ...)`:
   - `torch.manual_seed(seed)`, load the base, `model = add_lora(model)` and
     `model.print_trainable_parameters()`;
   - `examples`: `build_example()` for each train row;
   - the optimiser over the trainable parameters (see *The training loop*),
     `rng = random.Random(seed)`, `order = []`, `losses = []`, `model.train()`;
   - for each step: if fewer than `batch_size` indexes are left in `order`,
     add a new shuffled list of every index, `list(range(len(examples)))`
     (a new epoch); take the first `batch_size` indexes,
     `batch = make_batch([examples[i] for i in order[:batch_size]])`, and
     remove them from `order`; then the step itself, as in *The training
     loop*. Every 25 steps, print the mean of the last 25 losses.
   - `return model, tokenizer, losses`.
6. Try a short run, then the real one:

   ```bash
   uv run python work/llm-finetune/lora.py --steps 10
   uv run python work/llm-finetune/lora.py
   ```

   ```
   348 train questions, 300 steps of 4
   trainable params: 921,600 || all params: 135,436,608 || trainable%: 0.6805
   step 25: mean loss of the last 25 steps 1.661
   step 50: mean loss of the last 25 steps 0.288
   ...
   step 300: mean loss of the last 25 steps 0.043
   trained in 95.0 s; adapter saved to adapter/ (3.7 MB)
   ```

   The losses should match these closely; the time is this course's Mac
   (expect about 5 minutes on a free Codespace). It writes `adapter/`,
   `lora_config.json` and `lora_log.json`.
7. Commit, adapter included (it's the one model file you commit), then check
   and push. The checks read your last commit, so commit first:

   ```bash
   git status -uall
   git add work/llm-finetune
   git commit -m "llm-finetune: LoRA on SmolLM2"
   uv run course check llm-finetune
   git push
   ```

### Task 3: Evaluate base vs tuned on held-out data

Read *Evaluating fairly* and *The same format in training and use* first. In
`evaluate.py`:

1. Write `few_shot_prefix(train, shots=SHOTS)`: start from `""`; for each of
   the first `shots` lessons in `sorted({row["lesson"] for row in train})`,
   take the first train row with that lesson
   (`next(r for r in train if r["lesson"] == lesson)`), and add
   `PROMPT.format(question=...)`, a space, `json.dumps({"lesson": lesson})`
   and `"\n\n"`. No end-of-text token: in a prompt, examples are separated by
   a blank line. Compare with the example in *Evaluating fairly*.
2. Write `parse_lesson(text)`: take the first line,
   `text.strip().split("\n")[0]`, and `json.loads()` it; give back `None` if
   that raises `json.JSONDecodeError`, or if the result isn't a dictionary
   whose `"lesson"` is a text; else give back the lesson:

   ```python
   >>> parse_lesson(' {"lesson": "git-undo"}')
   'git-undo'
   >>> parse_lesson(' {"lesson": "python-dicts"}\n\nQuestion: What is a key?')
   'python-dicts'
   >>> print(parse_lesson(' git-undo, I think'))
   None
   ```

3. Write `score(model, tokenizer, rows, prefix="", prompt=PROMPT)`:
   - `prompts`: `prefix + prompt.format(question=row["question"])` for each
     row;
   - one call, `generate(model, tokenizer, prompts)`, gives back the texts;
   - `answers`: a dictionary of each row's id to `parse_lesson()` of its text;
   - `valid`: how many answers aren't `None`; `right`: how many equal the
     row's lesson;
   - return `{"valid_json": round(valid / len(rows), 3), "lesson_accuracy":
     round(right / len(rows), 3), "answers": answers}`.
4. Write `evaluate(train, held_out, adapter=ADAPTER)`: load the base model
   (`load_base()`) and score it twice, with no prefix (`"base_zero_shot"`) and
   with `few_shot_prefix(train)` (`"base_three_shot"`); then
   `load_tuned(adapter)` and score it twice, with `PROMPT` (`"tuned"`) and
   with `prompt=OTHER_PROMPT` (`"tuned_other_prompt"`). Return the dictionary
   of the four scores.
5. Try it on 10 questions, then all of them:

   ```bash
   uv run python work/llm-finetune/evaluate.py --limit 10
   uv run python work/llm-finetune/evaluate.py
   ```

   You should see the table at the top of this lesson (about 30 seconds on
   this course's Mac).
6. Commit, then check and push. The checks read your last commit, so commit
   first:

   ```bash
   git add work/llm-finetune
   git commit -m "llm-finetune: base vs tuned"
   uv run course check llm-finetune
   git push
   ```

If you change `lora.py` or train again later, run `evaluate.py` again and
commit the adapter and `eval.json` together: the check scores the committed
adapter and compares.

### Task 4: Save and merge the adapter

Read *Adapters: small, swappable, merged or not* first. In `merge.py`:

1. Write `merge(adapter=ADAPTER, out=MERGED)`: `tokenizer, tuned =
   load_tuned(adapter)`, `merged = tuned.merge_and_unload()`, then
   `merged.save_pretrained(out)` and `tokenizer.save_pretrained(out)`, and
   return `merged`.
2. Write `load_merged(out=MERGED)`: the tokenizer and the model from the
   folder `out`, as `load_base()` does from the Hub, in float32 (a saved
   folder loads like a model name: `AutoTokenizer.from_pretrained(out)`).
   No pad-token lines: `merge()` saved the tokenizer and the model with
   theirs already set. `return tokenizer, model`.
3. Write `compare(questions, adapter=ADAPTER, out=MERGED)`: the prompts
   (`PROMPT.format(question=q)` for each question); the answers of
   `load_tuned(adapter)` and of `load_merged(out)`, each from `generate()`;
   `same`, how many pairs are equal; return
   `{"adapter": ..., "merged": ..., "same": same}`.
4. Add a line `merged/` to `work/llm-finetune/.gitignore`.
5. Run it:

   ```bash
   uv run python work/llm-finetune/merge.py
   ```

   ```
     {"lesson": "git-commits"}          What are the three places where Git keeps your work?
     {"lesson": "git-commits"}          Why does Git have a staging area instead of committing strai
     {"lesson": "git-undo"}             How can I see exact lines that I changed but have not staged
   ...
   8 of 8 answers are the same with the adapter and merged
   adapter: 3.7 MB; merged model: 538 MB
   wrote merge.json; the merged model is in merged/ (not for Git)
   ```

   Same answers, 145 times the size.
6. Commit, then check and push (`git status -uall` lists `merge.json`, not
   `merged/`). The checks read your last commit, so commit first:

   ```bash
   git status -uall
   git add work/llm-finetune
   git commit -m "llm-finetune: merge the adapter"
   uv run course check llm-finetune
   git push
   ```

### Task 5: QLoRA on a free GPU

Read *GPU notebooks: Colab and Kaggle* and *QLoRA: 4-bit weights* first. This
task runs in your browser, on a free GPU, and the check grades what you bring
back: the notebook **with its outputs**, and the `gpu_run.json` it writes.

**1. Open the notebook on a GPU.** Your copy of the course is on GitHub (you
push to it), so Colab can open the notebook straight from there. Push first,
then open this address in your browser, with your GitHub name and your
repository's name in it:

```
https://colab.research.google.com/github/<your-name>/<your-repo>/blob/main/work/llm-finetune/qlora.ipynb
```

If your repository is private, Colab asks to connect to GitHub; you can also
download `qlora.ipynb` from your folder and upload it instead (Colab: File →
Upload notebook; Kaggle: File → Import Notebook). Then choose the GPU:
Runtime → Change runtime type → T4 GPU (Kaggle: Settings → Accelerator → GPU
T4 x2, and Internet on).

The notebook downloads the course's questions from the course's public
repository, and checks they're exactly the file in your `data/` folder (a
SHA-256 hash: any other file fails the check). If the download fails, upload
`data/finetune-questions.jsonl` from your course folder (Colab: the folder
icon on the left, then the upload button) and run the cell again.

**2. Fill in the four TODOs.**

- **TODO 1** (cell 4): the `BitsAndBytesConfig` in *QLoRA: 4-bit weights*,
  with `torch.float16` for the compute dtype.
- **TODO 2** (cell 5): `score(model, rows, prefix="")`, as you wrote it in
  Task 3, without the tokenizer parameter (the notebook's `generate(model,
  prompts)` uses its own) and without `"answers"`: the prompts, the
  generated texts, `parse_lesson()`, then
  `return {"valid_json": round(valid / len(rows), 3), "lesson_accuracy":
  round(right / len(rows), 3)}`.
- **TODO 3** (cell 6): `lora = LoraConfig(r=16, lora_alpha=32,
  lora_dropout=0.05, task_type="CAUSAL_LM", target_modules=[...])`, with all
  seven linear layers of each block in the list: `"q_proj"`, `"k_proj"`,
  `"v_proj"`, `"o_proj"`, `"gate_proj"`, `"up_proj"`, `"down_proj"`.
- **TODO 4** (cell 6): the settings, then the trainer:

  ```python
  config = SFTConfig(output_dir="qlora-out", num_train_epochs=2, per_device_train_batch_size=8,
                     learning_rate=2e-4, lr_scheduler_type="cosine", warmup_steps=0.05,
                     logging_steps=5, save_strategy="no", report_to="none", fp16=True,
                     max_length=256, gradient_checkpointing=True, completion_only_loss=True,
                     seed=0)
  trainer = SFTTrainer(model=model, args=config, train_dataset=data, processing_class=tokenizer,
                       peft_config=lora)
  ```

  `logging_steps=5` records the loss every 5 steps (the check needs at least
  10 of them), `save_strategy="no"` saves no checkpoints (you'd lose them with
  the session anyway), `report_to="none"` sends the logs nowhere, and
  `warmup_steps=0.05` warms up over the first 5 % of the steps.

**3. Run every cell**: Runtime → Run all. It takes about 10 minutes: the
libraries install, the model downloads (3.4 GB), the base model is scored,
LoRA trains for about 90 steps, and the tuned model is scored. The trainer's
own progress table may not show in the saved file, so the cells print the
losses and the scores themselves. A tuned model well above the 3-shot base
(on a free T4: 5.7 % → 60.9 %) means it worked.

**4. Bring the results back.** In Colab, the last cell downloads
`gpu_run.json` (if your browser asks, allow the download). Then File →
Download → Download .ipynb. (In Kaggle: download `gpu_run.json` from the
notebook's Output panel, and File → Download notebook.) The notebook must be
saved **with its outputs**: in Colab, check that Edit → Notebook settings
doesn't have "Omit code cell output when saving" ticked.

Put both files into `work/llm-finetune/` in your course folder, the notebook
replacing the starter's `qlora.ipynb` (in a Codespace, drag them from your
computer into the folder in the file explorer). Don't edit either file: the
check compares the record's numbers with the notebook's printed outputs.

**5. Commit, then check and push.** The check reads your last commit, so
commit first:

```bash
git add work/llm-finetune/qlora.ipynb work/llm-finetune/gpu_run.json
git commit -m "llm-finetune: QLoRA on a free GPU"
uv run course check llm-finetune
git push
```

The check wants: a GPU that's an NVIDIA one;
SmolLM2-1.7B; at least 10 logged losses, falling; all 87 held-out questions
scored; the tuned model at least 20 points above the 3-shot base; and every
number in the record printed in the notebook's outputs.

**No GPU, or the session dropped?** Colab sometimes has no GPU for free users:
try Kaggle, or again a few hours later. If a session drops mid-run, reconnect
and Run all again: the files of the old session are gone, but a run takes only
10 minutes.

### Task 6: DPO on preference pairs

This task is optional. Read *DPO: learning from preferences* first. In
`dpo.py` (the pairs, the trainable tuned model and the batches are
ready-made):

1. Write `sequence_logprob(model, batch)`:
   - `logits = model(input_ids=batch["input_ids"], attention_mask=batch["attention_mask"]).logits`;
   - shift by one: `logits[:, :-1]` predicts `batch["labels"][:, 1:]`;
   - `mask = labels != -100`, and `logprobs = torch.log_softmax(logits, dim=-1)`;
   - each label's log-probability: `torch.gather(logprobs, 2,
     labels.clamp(min=0).unsqueeze(-1)).squeeze(-1)` (`clamp` turns -100 into
     0 so it's a valid index; the mask drops it);
   - return `(picked * mask).sum(dim=-1)`: one number per example.
2. Write `dpo_loss(policy_chosen, policy_rejected, ref_chosen, ref_rejected,
   beta=BETA)`: the rewards, `beta * (policy_chosen - ref_chosen)` and the
   same for rejected; `margin` their difference;
   `loss = -F.logsigmoid(margin).mean()`; return
   `loss, (margin > 0).float().mean().item()`. Try the example in *DPO:
   learning from preferences*.
3. Write `train_dpo(pairs, steps=STEPS, ...)`:
   - `torch.manual_seed(seed)`, `tokenizer, model = load_trainable_tuned()`,
     and `batches`: `pair_batch(tokenizer, ...)` for each slice of
     `batch_size` pairs;
   - the reference: `model.eval()`, then with `torch.no_grad()`, the
     `sequence_logprob()` of every batch, kept in a list (the model before
     any DPO step *is* the reference);
   - the optimiser over the trainable parameters, `order = []`,
     `rng = random.Random(seed)`, `model.train()`, and for each step: if
     `order` is empty, `order = list(range(len(batches)))` and
     `rng.shuffle(order)`; then `i = order.pop()` and `batch = batches[i]`;
     `n` = half its rows (chosen first, then rejected), `policy =
     sequence_logprob(model, batch)`, then `dpo_loss(policy[:n], policy[n:],
     reference[i][:n], reference[i][n:], beta)`, `backward()`, `step()`,
     `zero_grad()`, and log the loss and the reward accuracy (rounded to 4
     places) in `log["loss_log"]` and `log["reward_accuracy_log"]`. Every 25
     steps, print the mean of the last 25 of each, as below;
   - `return model, tokenizer, log`.
4. Run it (about a minute and a half on this course's Mac):

   ```bash
   uv run python work/llm-finetune/dpo.py
   ```

   ```
   348 pairs; 100 steps of 4, beta 0.1
   step 25: mean loss 0.684, reward accuracy 73%
   ...
   step 100: mean loss 0.615, reward accuracy 90%
   held-out after DPO: valid JSON 100.0%, right lesson 67.8% (...)
   wrote dpo_log.json
   ```

5. Commit, then check and push. The checks read your last commit, so commit
   first:

   ```bash
   git add work/llm-finetune
   git commit -m "llm-finetune: DPO"
   uv run course check llm-finetune
   git push
   ```

Try `LEARNING_RATE = 5e-5` and run it again: the loss falls further, and the
held-out score falls with it. Put it back to `1e-5` before you commit. (This
is an experiment to see DPO overshoot, not a way to pick the learning rate:
for that, compare on a validation split, never on the held-out questions.)

## What you built

![Inside the hut at dawn the tiny explorer lifts the finished clear leaf, its coral path and little lanterns glowing, off the page of the great blue book, where the hills beneath are as bare as ever, and compares the two, while the opened chest of teal tiles, a small pointer board ringed with eight stones and a logbook lie on the table and the borrowed cloud drifts away in the window: a small trained addition on an unchanged model, measured with it and without it on questions kept aside.](images/what-you-built.webp)

The lesson finder, tuned four ways and measured every time. The great blue
book is SmolLM2-135M as `load_base` loads it, and the clear leaf is your
adapter: `add_lora` laid it over the page, `build_example` decided which
tokens each example is marked on, and `train_lora` painted for 300 steps
while the book's own paint stayed dry. The chest of teal tiles is the 87
held-out questions, opened only when the painting was done. Lifting the leaf
is `evaluate`: the same book, asked the same way, with the leaf and without
it, and `few_shot_prefix` gave the bare book its three worked examples first.
The pointer board is your classifier from Task 1: it can only ever point at
one of its eight stones. `merge` and `compare` are Task 4: the path painted
into a copy of the book, and checked against the leaf. The cloud in the
window is the free GPU, which carried a book twelve times bigger; what came
down the ladder with you is the logbook, `gpu_run.json`, and the notebook
with its outputs. And if you did Task 6, `dpo_loss` nudged the leaf once
more, from pairs of a better and a worse answer.

**Something to think about:** next month the course adds a ninth lesson, and
learners will ask about it from the first day, long before anyone has
collected forty questions on it. What will each of your finders do with those
questions, the pointer board and the book with its leaf? And for a list of
lessons that keeps growing, what would you rather look after: a new leaf
every month, or something that needs no training at all?
