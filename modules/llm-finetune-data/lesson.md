# Fine-tuning vs RAG, and the data

In *Training basics* you trained a tiny model of your own on the course's
labelled questions. In *Fine-tune an open model* you'll fine-tune a real
language model on the same kind of data. This module comes in between, and
it answers two questions every fine-tuning project starts with:

1. **Should you fine-tune at all?** Often a better prompt, or retrieval (RAG,
   from *Retrieval-augmented generation*), does the job for less.
2. **If you do, what goes in the training data?** A model learns what its
   data shows it, mistakes included. Most of a fine-tuning project is making
   the data right.

The model you'll prepare data for is the **lesson finder**: it reads a
beginner's question and names the lesson of the course that answers it. In
this module's project you'll take a messy file of examples, clean it, split
it, add examples a model writes, and save it in the exact format that
*Fine-tune an open model* trains with:

```
$ uv run python work/llm-finetune-data/prepare.py
Task 1: c1 rag, c2 fine-tune, c3 prompting

Cleaning raw.jsonl: 593 rows
  too_short                20
  unknown_lesson           20
  markup                   20
  personal_data            15
  held_out                 40
  exact_duplicate          65
  normalised_duplicate     65
  kept                    348

Splitting: 316 train, 32 validation (seed 42)
  no leakage between train, validation and the held-out set

Generating for git-branches, git-commits, python-testing: 3 requests
  schema                    2
  wrong_lesson              1
  length                    2
  held_out                  2
  duplicate                 2
  kept 15 of 24 (62%)

Saved train.jsonl (331 rows, 15 of them generated) and validation.jsonl (32 rows)
  lesson               train  validation
  git-branches            42           4
  git-commits             43           4
  git-conflicts           41           4
  git-undo                41           4
  python-dicts            41           4
  python-errors           40           4
  python-functions        40           4
  python-testing          43           4
```

By the end, you'll know why each of those 245 rows had to go, and why it
matters which rows go where.

Everything here is plain Python: no model to download, no PyTorch. The
examples a model writes come from the course's **fake model**: a small server
that answers like a real model API, with replies recorded in advance. In the
last required task, you ask a real model for them: you'll need a free key of
your own, or Ollama, which runs a small model with no key (see Task 6).

Start the module now, so your files are ready while you read:

```bash
uv run course start llm-finetune-data
```

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt. The lines under
  it are what Python shows back. Lines starting with `...` are the rest of a
  block: press Enter on an empty `...` line to run the block.
- Commands like `uv ...` or `cp ...` with no `>>>` in front: type them in the
  **terminal**. If you see `>>>`, type `exit()` first.
- Other code blocks: Python code for a file.

## Fine-tune, RAG or a better prompt?

There are three ways to make a model do better at your job, and they fix
different problems:

| Way | What changes | Good for |
|---|---|---|
| A better **prompt** | the words you send | clear instructions, examples, a format |
| **RAG** | the text the model reads, picked for each question | facts: what's true today, with sources |
| **Fine-tuning** | the model's own weights, by training on examples | a skill: a format, a style, a narrow task, done reliably |

### What fine-tuning changes

**Fine-tuning** means taking a model that's already trained and training it
a little more, on examples of exactly your job. Each example is an input and
the output you want. The model's weights move, so the new behaviour is built
in: you don't have to ask for it in every prompt.

That makes fine-tuning good at **how** a model answers:

- **A format**: always one line of JSON, with no chat around it.
- **A style or a behaviour**: a tone, a length, refusing what it should.
- **A narrow task done reliably**: sorting questions into eight lessons,
  labelling tickets, pulling fields out of an email.
- **Latency and cost**: a small fine-tuned model can do one narrow job as
  well as a big general one, faster and much more cheaply, on your own
  server.

It's bad at **what** a model knows. The course tested this on SmolLM2-135M, a
small open model (in a spike, a quick experiment before building these
modules, run on a Mac). Trained to reply with the lesson **and** a one-sentence
answer, the model learned the shape of the answers, and made the facts
up. Trained on the lesson alone, it went from 25 % right (with three
examples in the prompt) to 48 %. (*Fine-tune an open model* trains on the
final dataset with the course's settings, so its numbers differ; the lesson
is the same.) A small model learns a format and a narrow skill from a few
hundred examples. It doesn't learn facts that way.

### When RAG is better

RAG puts the facts in the prompt: search for the text that answers the
question, and give it to the model with the question. Choose it when:

- **The facts change.** Edit a lesson and RAG uses the new text on the next
  question. A fine-tuned model knows what was true when it was trained, until
  you train it again.
- **You need sources.** RAG can cite the chunk an answer came from. A
  fine-tuned model can't say where it learned something, so you can't check
  it.
- **There are too many facts to learn.** A few hundred examples teach a
  skill, not a library. Pasting every fact into the prompt doesn't scale
  either: it works for a page or two, but for a whole course every question
  pays for all of the text, in tokens and time, and a model finds the one
  fact it needs less reliably in a long prompt than in the few passages RAG
  picks.

The two work together, too: a model fine-tuned to answer in your format,
given retrieved text to answer from.

### Prompting first

Before either, **try a better prompt**. It takes minutes, costs nothing to
change, and you can measure it on an eval set (as in *Prompt engineering*).
Fine-tuning costs examples you have to collect and check, training time, and
a model to keep up to date. So the order is:

1. A clear prompt, with a few examples in it. Measure it.
2. RAG, if what's missing is facts.
3. Fine-tuning, if what's missing is a skill the prompt can't get reliably:
   a format, a narrow task, a small model that must be fast and cheap.

The lesson finder is a fine-tuning job. It's a narrow task with one fixed
answer format, it runs on every question, and a small model with a few
examples in its prompt gets only about 1 question in 4 right.

## The lesson finder

The course has a dataset for it: `data/finetune-questions.jsonl`, in the
course folder. Each line is one labelled question:

```
{"id": "q001", "question": "What are the three places where Git keeps your work?", "lesson": "git-commits", "answer": "Git keeps your work in the working folder, the staging area, and the history.", "split": "held_out"}
```

There are eight lessons, the ones the Q&A bot searched in *Retrieval-augmented
generation*: `git-branches`, `git-commits`, `git-conflicts`, `git-undo`,
`python-dicts`, `python-errors`, `python-functions` and `python-testing`.

Its `"split"` says what each question is for. 348 are `"train"`: questions to
learn from. 87 are `"held_out"`: the **test set**. *Fine-tune an open model*
scores every model on those 87, and they must never be trained on, or the
scores mean nothing (see *Leakage*).

(The `>>>` examples in this reading show the finished functions at Python's
prompt. You'll open that prompt with your own `prepare.py` loaded, and try
each one, as you write it: see *Try your function*.)

Your project doesn't start from this tidy file. It starts from `raw.jsonl`,
in your module folder: 593 rows built from the 348 train questions with the
problems real data has. Data collected from a forum, a support inbox or a
chat log looks like this:

```python
>>> raw = load_jsonl(RAW)
>>> raw[0]
{'id': 'r001', 'question': 'How do I undo my last commit but keep its changes sitting in my staging area?', 'lesson': 'git-undo'}
```

## Quality over quantity

A model learns everything its data shows it, including the mistakes. A
duplicate counts twice, so the model leans towards it. A wrong label teaches
the wrong answer. A question with HTML in it teaches the model that questions
have HTML in them. A test question in the training data teaches the model
the test.

![At dusk outside the hut a great sack of two-tile pieces, each a teal question joined to an amber answer, lies tipped out on a cloth, many of them muddy, cracked, cobwebbed or stuck together in stacks of copies; the explorer holds one clean piece up to a lantern and keeps only a few neat rows in a small box, while the big blue book waits closed inside the door: the book will learn whatever goes in the box, so most of the work is choosing what does.](images/few-clean-from-many.webp)

So for fine-tuning, a few hundred clean examples beat thousands of messy
ones. The work in this module is the work that makes those few hundred
examples clean.

## Cleaning

You'll drop each bad row for **one** reason, the first that applies, and
count the reasons. The counts are your record of what the data was like: if
one source gives 40 % duplicates, you want to know.

### Rows no good on their own

Some rows can be judged alone, without looking at any other row:

- **Too short**: fewer than `MIN_WORDS` (4) words, empty ones included.
  `"help"` or `"merge"` don't say enough to learn from. Count words with
  `len(question.split())`: `split()` with nothing in the brackets cuts on any
  run of spaces, and gives `[]` for an empty or all-space text.
- **Unknown lesson**: a label that isn't one of the eight, like
  `"Git-Commits"`, `"python_dicts"` or `None`. Check
  `row["lesson"] not in LESSONS`. You could repair an obvious one, but when you
  have plenty of rows, dropping is safer than guessing.
- **Markup**: HTML tags (`<p>`, `</div>`), HTML entities (`&amp;`), Markdown
  bold (`**`) or links (`[docs](https://...)`), left over from a web page. The
  starter has a pattern for these, `MARKUP`: `MARKUP.search(question)` finds
  one anywhere in the question, or gives `None`.
- **Personal data**: an email address or a phone number. People paste them
  into questions, and a model can learn and repeat them. The starter's
  `PERSONAL` pattern finds them the same way.

`MARKUP` and `PERSONAL` are **regular expressions**: small patterns for text,
from Python's `re` module. You don't need to write any: use the two ready-made
ones. They're tuned to this dataset: Git's `<<<<<<<` conflict markers,
Python's `>>>` prompt and `HEAD@{5}` are all fine.

```python
>>> print(drop_reason({"question": "help", "lesson": "python-errors"}))
too_short
>>> print(drop_reason({"question": "How do I undo a commit?", "lesson": "Git-Undo"}))
unknown_lesson
>>> print(drop_reason({"question": "<p>What is a tuple?</p>", "lesson": "python-dicts"}))
markup
>>> print(drop_reason({"question": "What does HEAD@{5} mean?", "lesson": "git-undo"}))
None
```

`print()` shows `None`: at the prompt, a function that gives back `None`
shows nothing at all.

Tuned to this dataset means they can go wrong on others. On code-heavy
questions they catch things that aren't markup or personal data (a **false
positive**): `**` is Python's power operator, `<class 'int'>` looks like an
HTML tag, and `git@github.com:sam/notes.git` looks like an email address. And
they miss personal data that isn't an email or a phone number (a **miss**),
like a name and a street address:

```python
>>> print(drop_reason({"question": "Why does 2**10 give 1024?", "lesson": "python-functions"}))
markup
>>> print(drop_reason({"question": "I'm Sam Lee, 12 Mill Road, Leeds: how do I undo a commit?", "lesson": "git-undo"}))
None
```

Here, with plenty of rows, dropping a flagged row is cheap. When every row
counts, **redact** instead: replace what the pattern found with a
placeholder, like `[EMAIL]`, and keep the row. Either way, a regex is only a
first pass. Real projects check a sample by hand, and use a tool built for
finding personal data, which also knows names and addresses.

### Duplicates: exact, normalised and near

A question that's in the data twice is worth one example, not two. There are
three kinds of duplicate, from easy to find to hard:

- **Exact**: the very same text. A set of the questions you've kept finds
  these: `question in seen`.
- **Normalised**: the same once you ignore case, punctuation and spacing.
  `"How do I make a new branch?"` and `"how do i make a NEW branch"` are one
  question. To find these, **normalise** each question to a plain form, and
  compare those:

  ```python
  >>> normalise("  What IS a   Tuple?? ")
  'what is a tuple'
  >>> normalise("Don't stage it!")
  'dont stage it'
  ```

  Lower case; keep only letters, digits and spaces (`ch.isalnum()` is True for
  a letter or a digit, `ch.isspace()` for a space or a tab); then
  `" ".join(text.split())` turns every run of spaces into one, and removes the
  ones at the ends. A removed character leaves nothing behind, so `"Don't"`
  becomes `"dont"`, and `"merge-conflict"` becomes `"mergeconflict"`. That's a
  choice: what matters is that every question goes through the same
  function.
- **Near**: the same question in other words. `"Does making a new branch copy
  all my files?"` and `"Is a branch just a pointer to a commit, or a copy of
  the whole project?"` ask nearly the same thing, and no normalising makes them
  equal. Finding these takes a measure of how alike two texts are. **MinHash**
  estimates how many words (or word groups) two texts share, fast enough for
  millions of rows (the `datasketch` library has it). **Embeddings**, from
  *Embeddings and search*, compare meaning: two questions whose vectors have a
  cosine similarity above a threshold, say 0.9, are flagged, and a person
  decides. The course's own dataset was deduplicated like that, with word
  overlap scores and a person checking each pair. A study of large text
  datasets (Lee et al., 2021) found them full of near-duplicates, and that
  removing them made models repeat memorised text about ten times less often.
  Your project finds exact and normalised duplicates; near ones stay a known
  issue of the data (see *Data cards*).

Of each group of duplicates, keep the **first**, in file order, exactly as it
was. Check for the exact copy before the normalised one, so each is counted
under its own name. And only a row you **keep** counts as seen: a copy of a
row that was dropped (for a bad label, say) isn't a duplicate of anything
kept.

## Leakage

**Leakage** is when examples from the test set get into the training data.
The model then sees some test questions, with their answers, while it trains.
When you score it on the test set, it gets those right from memory, and the
score is higher than what it will really do on new questions. The model looks
better than it is, and you only find out once real users ask it things.

![Inside the hut a locked chest sits apart in a niche in the wall, and beside the open box of practice pieces set down in front of it one piece flares coral while the same coral light shines from the chest's keyhole and the seam of its lid; the explorer lifts that piece out and the chest stays shut: a test question had a twin hiding in the training data, and it was caught before the book could learn from it.](images/a-twin-in-the-chest.webp)

`raw.jsonl` has 40 held-out questions in it, some exactly, some with other
capitals or punctuation. Copies like that happen all the time: the same
question gets collected twice, from two places, and one copy ends up in each
set. So clean against the test set too: normalise the held-out questions, and
drop every row whose normalised question is one of them. Do it **before** the
duplicate checks: a test question is leakage even the first time it appears.

Then check again at the end, loudly. Cleaning removes leaks from `raw.jsonl`,
but later steps add rows (a model writes some), and a bug can slip one back
in. A **check that raises** stops the pipeline:

```python
>>> held_out = load_held_out()
>>> check_leakage([{"question": "what are the THREE places where Git keeps your work",
...                 "lesson": "git-commits"}], held_out)
Traceback (most recent call last):
  ...
ValueError: leakage: 1 question(s) are in both sets, like 'what are the THREE places where Git keeps your work'
```

A check that only printed a warning would scroll past. One that raises can't
be missed: nothing is saved until the leak is fixed. (Near-duplicates of test
questions leak too. Papers on large models often search for them with
word-overlap measures before they report a score. Your check catches exact
and normalised copies.)

## Splits: train, validation and held-out

You now have three sets, each with its own job:

| Set | Used for | Rows |
|---|---|---|
| **train** | the examples the model learns from | 316 real + 15 written by a model |
| **validation** | checking the model **while** you train: the loss on it, and choices like when to stop | 32 |
| **held-out** (test) | scoring the finished model, **once** | the course's 87 |

You met dev and held-out sets in *Evals 1*; validation is the dev set of
training. You'll look at its numbers often and make decisions with them, so
they slowly stop being a fair measure. The held-out set stays a fair measure
because nothing is decided with it.

Your split is **stratified**: each lesson gives the same share of its rows to
validation (`VALIDATION_SHARE`, 10 %), so validation has every lesson, in the
same proportions as train. A plain random cut of 348 rows could give
validation 7 questions of one lesson and 1 of another, and the validation loss
would mostly measure the first. Do it lesson by lesson:

1. Make one random generator from the seed, `rng = random.Random(seed)`,
   before you start (seeded, so the split is the same every run, as in
   *Evals 1*).
2. For each lesson, in sorted order: take its rows into a new list, shuffle
   that list with `rng.shuffle(...)`, and cut it at
   `round(len(group) * validation_share)`. The first part goes to validation,
   the rest to train.

Every lesson has 41 to 45 clean rows, and 10 % of those rounds to 4. (Python's
`round()` rounds a half to the even number: `round(4.5)` is 4.)

```python
>>> raw = load_jsonl(RAW)
>>> held_out = load_held_out()
>>> rows, dropped = clean(raw, held_out)
>>> train, validation = split(rows)
>>> len(train), len(validation)
(316, 32)
>>> [row["lesson"] for row in validation[:6]]
['git-branches', 'git-branches', 'git-branches', 'git-branches', 'git-commits', 'git-commits']
```

Validation holds only **real** questions. Examples a model writes go to train
only: validation should measure the model on the kind of question real
learners ask.

That's why the pipeline runs in this order: **clean, then split, then
generate**. Cleaning first means duplicates can't land on both sides of the
split. Splitting before generating means the generated questions can only go
to train, and the filters can check them against validation too.

32 rows is a small validation set: one question more or less right moves its
score by 3 points. Read small changes in it as noise, and compare runs on
the same split.

## Synthetic data

**Synthetic data** is training data a model writes. It's cheap, and it fills
gaps: after cleaning, `git-branches` has the fewest train rows (37), so the
model would see the least of it. You can ask a model for more questions like
the ones you have.

The recipe:

1. Find the **weakest** lessons: the ones with the fewest train rows.
2. For each, show a model a few real questions of that lesson (the
   **seeds**), and ask for new ones, as JSON. (These seed questions,
   `SEEDS` of them, have nothing to do with `SEED`, the random seed of the
   split.)
3. **Filter** everything it sends back. Keep only what passes every check.

### Filtering what the model wrote

A model asked for 8 questions as JSON can send back anything: JSON wrapped in
a Markdown fence (` ```json ... ``` `), a missing key, the wrong lesson, a
one-word question, a question you already have, even one of your test
questions. Asking for a JSON schema with `response_format` (as in *Structured
output*) makes a bad reply rarer, not impossible: a small model may ignore
it. So every item goes through filters, in order, and is dropped for the
first it fails:

| Reason | Dropped when |
|---|---|
| `schema` | it isn't a dictionary with a text `"question"` and a text `"lesson"` |
| `wrong_lesson` | its `"lesson"` isn't the lesson you asked for |
| `length` | its question has fewer than `MIN_WORDS` or more than `MAX_WORDS` (30) words |
| `held_out` | its normalised question is a held-out one |
| `duplicate` | its normalised question is already in your data, or was kept earlier in this reply |

A whole reply that isn't the JSON asked for counts once, as `not_json`.

Keep counting what each filter drops. The **keep rate**, kept divided by
asked for, says how much a model's output is worth: on the fake model, 15 of
24 (62 %). A low keep rate on a real model means a better prompt or another
model would pay off.

### The risks

Synthetic data is useful, and risky in three ways:

- **It's narrow.** A model writing from three seeds writes questions like the
  seeds, in its own favourite words. Real learners ask in many more ways. Too
  much synthetic data, and your model gets good at the generator's style and
  no better at real questions. Keep it a small share, and keep validation real
  so you'd see it.
- **Its errors get copied.** The filters catch a question labelled with
  another lesson, but not one that **says** `git-branches` and is really about
  `git-undo`. A wrong label the model is sure of passes every filter, and your
  model learns it. Read a sample of what you keep.
- **The generating model's terms.** Read the terms of the model that writes
  your data. Google's Gemini API terms say you may not use the service to
  develop models that compete with it. OpenAI's business terms say the same
  of using its output. Meta's Llama 3.2 licence lets you train on its output,
  but a model you share must then have "Llama" at the start of its name. A
  small lesson finder for your own course competes with nobody, but at work,
  check before you train on another model's output.

## Training formats

Training code needs every example in the same shape. There are two common
ones.

### Prompt and completion

Each example is two texts: the **prompt**, what the model is given, and the
**completion**, what it should write next. The lesson finder's format is
fixed by the course, and *Fine-tune an open model* uses it character for
character, so it's in your starter as a constant:

```python
PROMPT = "Question: {question}\nReply with JSON naming the lesson that answers it.\nJSON:"
```

The completion is one space, then the lesson as JSON:

```python
>>> raw = load_jsonl(RAW)
>>> held_out = load_held_out()
>>> rows, dropped = clean(raw, held_out)
>>> train, validation = split(rows)
>>> example = to_example(train[0])
>>> example
{'prompt': 'Question: How do I bring the commits from a finished branch into another branch?\nReply with JSON naming the lesson that answers it.\nJSON:', 'completion': ' {"lesson": "git-branches"}'}
>>> print(example["prompt"] + example["completion"])
Question: How do I bring the commits from a finished branch into another branch?
Reply with JSON naming the lesson that answers it.
JSON: {"lesson": "git-branches"}
```

- `PROMPT.format(question=...)` puts the question where `{question}` is.
- `json.dumps({"lesson": ...})` writes real JSON, with double quotes. Python's
  own `str()` of a dictionary uses single quotes, which isn't JSON.
- The **space** at the start of the completion matters. The prompt ends with
  `JSON:`, and the model learns to write everything after it, space included.
  Leave it out, and the model learns `JSON:{"lesson"...`, a different
  sequence of tokens from the one it will see when it's used.
- The completion has no end marker. The training code in *Fine-tune an open
  model* adds the model's end-of-text token, so the model learns to stop.

Hugging Face's TRL library, which *Fine-tune an open model* uses on a GPU,
takes exactly this: rows with a `"prompt"` and a `"completion"`. By default it
trains on the completion only: the model learns to write the answer, not to
repeat the question.

How big is one example? The course's tokenizer (SmolLM2's, from *How LLMs
work, for builders*) can count:

```python
>>> from course.tokenizer import count_tokens
>>> count_tokens(example["prompt"] + example["completion"])
41
```

Your longest example is 53 tokens. That's worth knowing before you train: the
memory a training step needs grows with the length of its examples.

### Chat messages and chat templates

The other common shape is a conversation, a list of messages, like the ones
you've sent to chat APIs since *Your first model call*:

```json
{"messages": [{"role": "user", "content": "Which lesson answers: What does git stash do?"},
              {"role": "assistant", "content": "{\"lesson\": \"git-branches\"}"}]}
```

A model doesn't read messages, though: it reads one long text. A **chat
template** turns the list into that text, with special tokens to mark who
says what. Every chat model has its own. SmolLM2-135M-Instruct, the chat
version of SmolLM2, uses one called ChatML:

```
<|im_start|>user
Which lesson answers: What does git stash do?<|im_end|>
<|im_start|>assistant
{"lesson": "git-branches"}<|im_end|>
```

(Its template also puts in a system message, `You are a helpful AI assistant
named SmolLM, trained by Hugging Face`, when you don't send one.) TRL and
the transformers library apply a model's chat template for you. The base
SmolLM2-135M, the one *Fine-tune an open model* trains, has no chat template
at all: that's why the lesson finder uses plain prompt and completion.

### The same format in training and use

Whatever format you choose, use **exactly** the same one when you train and
when you use the model. A fine-tuned model has learned one pattern of text:
`Question: ...`, a new line, `Reply with JSON...`, `JSON:`. Ask it in other
words, or through a chat template it never saw, and it's back to guessing.
Hugging Face's guide to chat templates puts it plainly: the template should
always match the format the model was trained with. That's why the format is
a constant in your starter, and why *Fine-tune an open model* scores its
models with the very same `PROMPT`.

## Data cards

A **data card** is a short document that travels with a dataset: what's in
it, where it came from, how it was cleaned, what's wrong with it, and what
it's for. On the Hugging Face Hub, it's the dataset's `README.md`. The idea
comes from research on documenting machine-learning work: *Model Cards for
Model Reporting* (Mitchell et al., 2018), which Hugging Face names as the
inspiration for its dataset cards, and *Datasheets for Datasets* (Gebru et
al., 2018).

A data card answers the questions the next person will ask, including you in
six months:

- **Source**: where did the rows come from?
- **Size**: how many rows in each split, and of each label?
- **Cleaning**: what was dropped, and why? How many?
- **Synthetic data**: which rows did a model write, which model, and how
  were they checked?
- **Known issues**: noisy labels, near-duplicates nobody removed, gaps.
- **Licence**: who may use it, and under what terms?
- **Intended use**: what it's for, and what it isn't for.

Its numbers must match the files. A card that says 300 rows when the file has
331 is worse than none. Optional Task 7 writes one, and its check compares the
numbers with your files.

## Start the fake model

Task 4 asks a model for new questions. The fake model needs a terminal of
its own, because it keeps running, waiting for requests, until you stop it.

1. Open a **second terminal**: click the `+` in the terminal panel.
2. In it, in the course folder, run:

   ```bash
   uv run course fake-llm llm-finetune-data
   ```

   You'll see:

   ```
   Fake model server for llm-finetune-data, with course-model
     OpenAI-compatible base URL: http://127.0.0.1:8100/v1
     Anthropic-style messages:   http://127.0.0.1:8100/v1/messages
     Any key that isn't empty works, for example course-test-key. It never calls a real model.
   Ready: http://127.0.0.1:8100/v1  (press Ctrl+C to stop it)
   ```

3. Leave it running, and go back to your **first** terminal for everything
   else.

It has 8 new questions recorded for each of the three weakest lessons, with
the kinds of problem real models send planted among them, so your filters
have something to catch. For each request it prints a line, like
`POST /v1/chat/completions -> 200  (rule 'git-branches')`: the rule is the
lesson whose recorded reply it sent.

To stop it, click in its terminal and press **Ctrl+C**.

If it says `Port 8100 is already in use`, a fake model is already running in
another terminal, maybe one you started for an earlier module. The message
says which module it serves, and so does the first line in that terminal:

- **`llm-finetune-data`**: it's this module's. Use that one.
- **Another module** (most often `llm-training-basics`, from *Training
  basics*, the module before): its recorded replies are for that
  module, so your requests would get answers that don't fit. Click in its
  terminal, press **Ctrl+C**, and run the command above again.
- If you can't find it, run this one on another port:
  `uv run course fake-llm llm-finetune-data --port 8101`. Then use `8101` in
  place of `8100` in `LLM_BASE_URL` in `work/llm-finetune-data/.env`.

## Your .env file

`prepare.py` reads three settings: where the model API is, your key, and
which model to ask. They live in a file called `.env`, not in the code, so
the same code can talk to the fake model now and a real one later. Copy the
example, in the course folder:

```bash
cp work/llm-finetune-data/.env.example work/llm-finetune-data/.env
```

```
LLM_BASE_URL=http://127.0.0.1:8100/v1
LLM_API_KEY=course-test-key
LLM_MODEL=course-model
```

`course-test-key` only works with the fake model, so it's no secret. A real
key is, and it goes in a `.env` file too. So a `.env` file must **never** be
committed. The `.gitignore` at the top of the course folder has a line `.env`,
which covers a `.env` in any folder. Check that Git ignores yours:

```bash
git check-ignore -v work/llm-finetune-data/.env
```

```
.gitignore:21:.env	work/llm-finetune-data/.env
```

The line names the rule that ignores the file. If the command prints nothing,
put a line `.env` back in the `.gitignore` at the top of the course folder.
The checks fail if Git tracks a `.env` file.

In Task 6 you'll put a real model's settings in a second `.env`, at the top of
the course folder. `prepare.py` reads the one in `work/llm-finetune-data/`
first, and a setting it already has is never replaced, so running your code
keeps using the fake model. `uv run course live` sets the real ones itself,
before your code starts. So:

| When you run | It talks to | Settings from |
|---|---|---|
| `prepare.py`, or the `>>>` prompt | the fake model | `work/llm-finetune-data/.env` |
| `uv run course live llm-finetune-data` (Task 6) | your real model | the `.env` at the top of the course folder |
| `uv run course check llm-finetune-data` | the checks' own fake model | neither: the checks set their own |

A real key only ever goes in the top one.

## Functions

The rules from *Your first Python functions* still hold. A few things to know
for this module:

- **Keep the `def` lines as the starter has them.** Some have parameters with
  **defaults**, like `split(rows, seed=SEED, validation_share=VALIDATION_SHARE)`:
  `split(rows)` uses 42 and 0.1, and the checks also pass other values, like
  `split(rows, seed=7, validation_share=0.25)`. Use the parameters in your
  code, not the constants.
- **`return` gives a value back**; `print()` only shows it. Every function
  here returns its result, except `check_leakage()` (which raises or gives
  back nothing) and `save_jsonl()` (which writes a file).
- **Two values back.** `clean`, `split`, `filter_generated` and `generate`
  give back two values at once: `return kept, dropped`. The caller unpacks
  them: `rows, dropped = clean(raw, held_out)`.
- **Counting in a dictionary.** `dropped[reason] = dropped.get(reason, 0) + 1`
  adds one to a count, starting from 0 the first time a reason appears (as in
  *Dictionaries and sets*).
- **Don't change the starter's constants and ready-made parts** (`PROMPT`,
  `GENERATE_PROMPT`, `SEED` and the others): the checks compare your results
  with what those values give.

## Try your function

Run the whole pipeline at any point:

```bash
uv run python work/llm-finetune-data/prepare.py
```

It runs every step you've written so far, and says which task comes next.
(Task 4's step needs the fake model running.) To try one function on its own,
open the prompt with your file loaded:

```bash
uv run python -i work/llm-finetune-data/prepare.py
```

Your functions are ready to use, with the starter's constants and its
`load_jsonl()`, `load_held_out()` and `chat()`. For example:

```python
>>> raw = load_jsonl(RAW)
>>> len(raw), len(load_held_out())
(593, 87)
```

The prompt loads your file **once**, when it starts. After you edit and save
`prepare.py`, type `exit()` and run the same command again (the Up arrow key
brings it back). The new prompt has forgotten every name you typed, like
`raw` or `train`, so each task's example starts with the lines that make them
again.

Don't leave test lines like `print(clean(raw, held_out))` at the bottom of
`prepare.py`. The checks load your whole file, and a stray line runs as soon
as it loads.

## Reading an error

Read a traceback from the bottom up: the last line says **what** went wrong,
the `File` lines above it say **where**. These are the ones you'll meet:

| Last line | What it usually means |
|---|---|
| `The model call failed: [Errno 111] Connection refused` | Nothing is listening there. Is the fake model running in your second terminal? (The `Errno` number varies: 61 on a Mac.) |
| `The model call failed: the model API answered 502: ... couldn't reach localhost:11434` (or `Connection refused` on port 11434) | In Task 6, with Ollama: Ollama isn't running on the machine your code runs on. Start it (`ollama serve` in another terminal), and in a Codespace, install it there (see Task 6). |
| `The model call failed: LLM_BASE_URL, LLM_API_KEY, LLM_MODEL isn't set...` | There's no `.env` in `work/llm-finetune-data/`: copy `.env.example` to `.env`. |
| `The model call failed: the model API answered 400: ... no_matching_rule`, or every reply dropped as `not_json` | The fake model on port 8100 is another module's. Stop it and start this one (see *Start the fake model*). |
| `The model call failed: the model API answered 400: ... response_format ...` | In Task 6: this model doesn't take a JSON schema. Pick another (see *Real models*). |
| `The model call failed: the model API answered 401: ...` | No key, or a wrong one: check `LLM_API_KEY` in the `.env` your run uses. |
| `The model call failed: the model API answered 402: ...` | The key's project has billing turned on but no credit. Make a key in a new project, on the free tier. |
| `The model call failed: the model API answered 429: ...` | A real model's free tier allows only so many requests a minute, and the code already waited and tried again five times. Wait a minute (or until tomorrow, for a daily limit), then run it again. |
| `ValueError: leakage: ...` | `check_leakage()` found a question in two sets. That's your check working: find where the row came from (the message names it). |
| `KeyError: 'question'` | Your code read `item["question"]` from an item that has no such key. Check the item's shape first (Task 4's `schema` filter). |
| `TypeError: 'NoneType' object is not iterable` | A function you call gave back `None`: it has no `return`, or returns inside a loop too early. |
| `AttributeError: 'NoneType' object has no attribute 'split'` | A question is `None`: in Task 4, check that it's a text, `isinstance(item.get("question"), str)`, before using it. |
| `NameError: name 'train' is not defined` (or `'raw'`, `'rows'`, `'held_out'`) | You restarted the prompt, so the names you typed earlier are gone. Type the lines that make them again: `raw = load_jsonl(RAW)`, `held_out = load_held_out()`, `rows, dropped = clean(raw, held_out)`, `train, validation = split(rows)`. |

## Real models

The checks only ever use the fake model, but `prepare.py` works with any
provider that has an OpenAI-compatible API. Only the three settings change,
never your code:

| Provider | `LLM_BASE_URL` | A model to try |
|---|---|---|
| Google Gemini (free key) | `https://generativelanguage.googleapis.com/v1beta/openai/` | `gemini-3.5-flash-lite` |
| OpenRouter (free models end in `:free`) | `https://openrouter.ai/api/v1` | a model id ending in `:free` |
| Ollama, on the machine your code runs on | `http://localhost:11434/v1` | `llama3.2:3b` |

`LLM_MODEL` is the model's name exactly as the provider's model list writes
it. Model names change over time: if you get a 404, ask the provider for its
list, `GET` on `/models` under your `LLM_BASE_URL` with your key, and copy a
name from it.

A real model writes its own questions, so expect a different keep rate from
the fake's, and different reasons. Some wrap the JSON in a fence; a small one
may ignore the schema, or repeat your seed questions back to you. That's what
the filters are for.

`chat()` sends `QUESTIONS` as `response_format`. Gemini's OpenAI-compatible
API supports structured output, and so does Ollama's. On OpenRouter, only some
models do: pick one from
[openrouter.ai/models?supported_parameters=structured_outputs](https://openrouter.ai/models?supported_parameters=structured_outputs).

A real key is a secret: it stays in `.env`, which Git ignores. Never paste it
into your code, a commit, or a chat. If a key ever gets committed, treat it
as leaked even if you never pushed: the old commit still holds it, in your
Git history. So first delete the key on the provider's website and make a
new one, then take it out of the file and commit.

What you send a free tier may not stay private: some providers, Google's
Gemini API among them, may use what free-tier users send to improve their
models. Send a free tier only data you'd be happy to share, like this
module's practice questions, never your users' messages.

## Your project

You'll build the training set in `work/llm-finetune-data/prepare.py`. Your
folder has:

- `raw.jsonl`: the 593 rows you start from. Your code cleans it; don't edit
  the file itself.
- `prepare.py`: the starter. At the top, the constants (`MIN_WORDS`, `SEED`,
  `PROMPT`...), the three cases for Task 1, the prompt and schema for Task 4;
  then the ready-made helpers; then the functions you write; at the bottom,
  the pipeline, ready-made (`main()` prints the report at the top of this
  lesson).
- `.env.example`: the fake model's settings, for your `.env`.

When you're done, `uv run python work/llm-finetune-data/prepare.py` prints the
report at the top of this lesson, and writes `train.jsonl` and
`validation.jsonl`.

**Before you start: the last required task needs a real model.** Tasks 1 to 5
run on the fake model, but Task 6 asks a real one for new questions, and the
module isn't complete without it. For that you need either a free API key
(Google Gemini or OpenRouter: a sign-up in the browser, no card) or Ollama,
which runs a small model on the machine your code runs on, with no key (a
download of about 2 GB). Task 6 walks you through both.

You started the module at the top of this lesson. (If not, run
`uv run course start llm-finetune-data` now.)

**First, the quiz.** Answer the questions in `work/llm-finetune-data/quiz.yaml`,
then check it:

```bash
uv run course check llm-finetune-data
```

The project is only graded once the quiz passes. Wrong answers come with a
link to the section to re-read.

**How every task works.** Each function you write has `raise
NotImplementedError` ("not written yet") inside. Keep the `def` lines as they
are. After each task, **save** the file, **try** your code (see *Try your
function*), then **check**:

```bash
uv run course check llm-finetune-data
```

The checks don't use your fake model or your `.env`: they start their own
fake model, and try your functions on small examples of their own as well as
on `raw.jsonl`. Each task gets a ✓ when its checks pass. The checker points at
the next unfinished task and explains what's wrong.

### Task 1: Decide RAG or fine-tune for three cases

The starter's `CASES` are three plans. Read each one, and decide what it
needs: `"rag"`, `"fine-tune"` or `"prompting"` (a better prompt, no
training). Read *Fine-tune, RAG or a better prompt?* first.

1. Write `decisions()`. It gives back a dictionary with one entry per case,
   under the case's id, each with your choice (spelled as in `CHOICES`) and
   your reason, a sentence of your own:

   ```python
   def decisions():
       """Task 1: ..."""
       return {
           "c1": {"choice": "...", "reason": "..."},
           "c2": {"choice": "...", "reason": "..."},
           "c3": {"choice": "...", "reason": "..."},
       }
   ```

   In each reason, say what in the case decides it: someone reading your
   choice later should understand why. For a plan to give a support bot the
   team's tone, "Fine-tuning works best for this one" is a poor reason, and
   "Tone is a style, and the team has 2,000 replies written in it to train
   on" is a good one: it names the facts that decide.

   The check grades your **choices**. It doesn't judge your wording, so
   there's no list of words to hit. It asks only two things of the reasons:
   each is **6 words or more**, and the three are **different** texts, one
   for each case.
2. Run `uv run python work/llm-finetune-data/prepare.py`: its first line shows
   your three choices. Then check.

Commit and push your work so far. The first time, `git status` lists only the
new folder, `work/llm-finetune-data/`. To see the files in it, run
`git status -uall`: it should list `prepare.py`, `raw.jsonl`, `quiz.yaml` and
`.env.example`, but **not** `.env`:

```bash
git status -uall
git add work/llm-finetune-data
git commit -m "llm-finetune-data: RAG or fine-tune"
git push
```

### Task 2: Clean and deduplicate

```python
>>> raw = load_jsonl(RAW)
>>> held_out = load_held_out()
>>> rows, dropped = clean(raw, held_out)
>>> len(rows)
348
>>> dropped
{'markup': 20, 'too_short': 20, 'held_out': 40, 'normalised_duplicate': 65, 'unknown_lesson': 20, 'exact_duplicate': 65, 'personal_data': 15}
```

The counts come in the order each reason was first met in the file;
`prepare.py` prints them in the order of `REASONS`. 348 is exactly the number
of train questions `raw.jsonl` was built from: every planted row is gone, and
every real one is kept.

1. Write `normalise(text)` (see *Duplicates: exact, normalised and near*):
   `kept = "".join(ch for ch in text.lower() if ch.isalnum() or ch.isspace())`,
   then `return " ".join(kept.split())`.
2. Write `drop_reason(row)` (see *Rows no good on their own*). Take
   `question = row["question"]`, then check, in this order, and return the
   first that applies:
   - `"too_short"` if `len(question.split()) < MIN_WORDS`;
   - `"unknown_lesson"` if `row["lesson"] not in LESSONS`;
   - `"markup"` if `MARKUP.search(question)`;
   - `"personal_data"` if `PERSONAL.search(question)`.

   After the four checks, `return None`.
3. Write `clean(rows, held_out)`:
   - Before the loop: `held_out_keys`, a set of every held-out row's
     normalised question; `kept = []`; `dropped = {}`; and two empty sets,
     `seen_questions` and `seen_keys`.
   - For each row: `reason = drop_reason(row)`. If that's `None`, work out
     `key = normalise(row["question"])` and check, in this order:
     `key in held_out_keys` gives `"held_out"`; `row["question"] in
     seen_questions` gives `"exact_duplicate"`; `key in seen_keys` gives
     `"normalised_duplicate"`.
   - If there's still no reason, keep the row: append it to `kept`, and add
     its question to `seen_questions` and its key to `seen_keys`. Otherwise,
     count it: `dropped[reason] = dropped.get(reason, 0) + 1`.
   - `return kept, dropped`.
4. Try the examples here and in *Rows no good on their own*, then run
   `prepare.py`: the cleaning report appears. Then check.

Commit and push:

```bash
git add work/llm-finetune-data
git commit -m "llm-finetune-data: clean and deduplicate"
git push
```

### Task 3: Split them

At a fresh prompt:

```python
>>> raw = load_jsonl(RAW)
>>> held_out = load_held_out()
>>> rows, dropped = clean(raw, held_out)
>>> train, validation = split(rows)
>>> len(train), len(validation)
(316, 32)
```

1. Write `split(rows, seed=SEED, validation_share=VALIDATION_SHARE)` (see
   *Splits: train, validation and held-out*): `rng = random.Random(seed)`,
   `train = []` and `validation = []`. Then
   `for lesson in sorted({row["lesson"] for row in rows}):` take
   `group = [row for row in rows if row["lesson"] == lesson]`, shuffle it with
   `rng.shuffle(group)`, work out
   `cut = round(len(group) * validation_share)`, and add `group[:cut]` to
   validation and `group[cut:]` to train (`validation += group[:cut]`). After
   the loop, `return train, validation`.
2. Write `check_leakage(rows, others)` (see *Leakage*): make a set of the
   normalised questions of `others`, and a list, `leaks`, of the questions in
   `rows` whose normalised text is in that set. If there are any,
   `raise ValueError(f"leakage: {len(leaks)} question(s) are in both sets, like {leaks[0]!r}")`.
   If there are none, the function just ends: it gives back `None`.
3. Try both examples (the one in *Leakage* too), then run `prepare.py`: it
   splits, and checks for leakage three ways (train against held-out,
   validation against held-out, train against validation). Then check.

From now on, don't change `SEED`. Commit and push:

```bash
git add work/llm-finetune-data
git commit -m "llm-finetune-data: split"
git push
```

### Task 4: Generate and filter extra examples

Start the fake model in your second terminal (see *Start the fake model*),
and make your `.env` (see *Your .env file*), if you haven't yet. Then, at a
fresh prompt:

```python
>>> raw = load_jsonl(RAW)
>>> held_out = load_held_out()
>>> rows, dropped = clean(raw, held_out)
>>> train, validation = split(rows)
>>> weakest_lessons(train)
['git-branches', 'git-commits', 'python-testing']
>>> examples = [row for row in train if row["lesson"] == "git-branches"][:SEEDS]
>>> [row["question"] for row in examples]
['How do I bring the commits from a finished branch into another branch?', 'What does git stash do?', 'What is a merge commit?']
>>> messages = generation_messages("git-branches", examples)
>>> print(messages[0]["content"])
You write practice data for a model that finds which lesson of a programming course answers a beginner's question.

Lesson: git-branches

Here are questions this lesson answers:
- How do I bring the commits from a finished branch into another branch?
- What does git stash do?
- What is a merge commit?

Write 8 new questions that a beginner might ask, which this lesson answers. Make each one different from the examples and from each other, in a beginner's own words.

Reply with JSON only, in this shape:
{"questions": [{"question": "...", "lesson": "git-branches"}]}
```

That's the request. Send it, and look at the start of the reply:

````python
>>> reply = chat(messages, response_format=QUESTIONS)
>>> print(reply[:120])
```json
{
  "questions": [
    {
      "question": "Is a branch just a pointer to a commit, or a copy of the whole proje
>>> items = parse_questions(reply)
>>> len(items), items[0]
(8, {'question': 'Is a branch just a pointer to a commit, or a copy of the whole project?', 'lesson': 'git-branches'})
>>> known = {normalise(row["question"]) for row in train + validation}
>>> kept, why = filter_generated(items, "git-branches", known, held_out)
>>> len(kept), why
(5, {'wrong_lesson': 1, 'length': 1, 'duplicate': 1})
>>> generated, gen_dropped = generate(train, validation, held_out)
>>> len(generated), gen_dropped
(15, {'wrong_lesson': 1, 'length': 2, 'duplicate': 2, 'schema': 2, 'held_out': 2})
````

The fake model wrapped this reply in a ` ```json ` fence, as real models
often do: `parse_questions` removes it.

1. Write `weakest_lessons(rows, n=WEAKEST)`: count each lesson's rows,
   starting every lesson in `LESSONS` at 0,
   `counts = {lesson: 0 for lesson in LESSONS}` (a lesson with no rows at all
   is the weakest of all), then `counts[row["lesson"]] += 1` for each row.
   Give back
   `sorted(LESSONS, key=lambda lesson: (counts[lesson], lesson))[:n]`.
   `key=` tells `sorted` what to compare: here a pair, the count first, then
   the name, so a tie goes to the name that comes first. (`lambda lesson: ...`
   is a function with no name, written in one line: it takes a lesson and
   gives back its pair.)
2. Write `generation_messages(lesson, examples, n=PER_LESSON)`: the example
   questions, one per line, each starting with `- `:
   `lines = "\n".join(f"- {row['question']}" for row in examples)`. Then
   `content = GENERATE_PROMPT.format(lesson=lesson, examples=lines, n=n)`, and
   give back one user message: `[{"role": "user", "content": content}]`.
   (In `GENERATE_PROMPT`, the doubled braces `{{` and `}}` are how `.format()`
   writes a single brace.)
3. Write `parse_questions(reply)`: remove any fence,
   `text = reply.strip().removeprefix("```json").removeprefix("```").removesuffix("```")`,
   then `data = json.loads(text)`. If `data` isn't a dictionary, or
   `data.get("questions")` isn't a list (check with `isinstance`), raise
   `ValueError`. Otherwise `return data["questions"]`. (`json.loads` already
   raises a `ValueError` for text that isn't JSON.)
4. Write `filter_generated(items, lesson, known, held_out)` (see *Filtering
   what the model wrote*). Make a set of the held-out normalised questions,
   then for each item, find its reason, in the table's order:
   - `"schema"` unless `isinstance(item, dict)` and both
     `item.get("question")` and `item.get("lesson")` are texts (`str`). Check
     this first, so nothing below can crash on a strange item.
   - `"wrong_lesson"` if `item["lesson"] != lesson`.
   - `"length"` unless `MIN_WORDS <= len(item["question"].split()) <= MAX_WORDS`.
   - `"held_out"`, then `"duplicate"` (in `known`), on its normalised question.

   An item with no reason is kept: append
   `{"question": item["question"].strip(), "lesson": lesson}`, and add its
   normalised question to `known`, `known.add(...)`, so a repeat later in the
   reply counts as a duplicate. Count the others in `dropped`, and
   `return kept, dropped`.
5. Write `generate(train, validation, held_out)`. Start `known` with the
   normalised questions of `train + validation` (a generated question that
   copies a validation one would be leakage), `kept = []` and `dropped = {}`.
   Then for each lesson in `weakest_lessons(train)`:
   - `examples = [row for row in train if row["lesson"] == lesson][:SEEDS]`;
   - `reply = chat(generation_messages(lesson, examples), response_format=QUESTIONS)`;
   - `items = parse_questions(reply)` inside `try:`, with
     `except ValueError:` counting `"not_json"` once and going on to the next
     lesson with `continue`;
   - `new, why = filter_generated(items, lesson, known, held_out)`; add `new`
     to `kept` (`kept += new`), and each count in `why` to `dropped`:

     ```python
     for reason, count in why.items():
         dropped[reason] = dropped.get(reason, 0) + count
     ```

   `return kept, dropped`.
6. Try the examples above, then run `prepare.py` with the fake model running:
   the generating report appears. Then check.

Look at what you kept, `[row["question"] for row in generated]`. The first,
"Is a branch just a pointer to a commit, or a copy of the whole project?",
asks nearly what a question you already have asks ("Does making a new branch
copy all my files?"), in other words. Your filters can't see that: it's a
near-duplicate (see *Duplicates: exact, normalised and near*).

Commit and push (`git status` shouldn't list `.env`: Git ignores it):

```bash
git status
git add work/llm-finetune-data
git commit -m "llm-finetune-data: generate and filter"
git push
```

### Task 5: Save the data in one training format

```python
>>> raw = load_jsonl(RAW)
>>> rows, dropped = clean(raw, load_held_out())
>>> train, validation = split(rows)
>>> to_example(train[0])
{'prompt': 'Question: How do I bring the commits from a finished branch into another branch?\nReply with JSON naming the lesson that answers it.\nJSON:', 'completion': ' {"lesson": "git-branches"}'}
```

1. Write `to_example(row)` (see *Prompt and completion*): give back
   `{"prompt": PROMPT.format(question=row["question"]), "completion": " " + json.dumps({"lesson": row["lesson"]})}`.
2. Write `save_jsonl(rows, path)`: open `path` for writing,
   `with open(path, "w", encoding="utf-8") as f:`, and write each row as one
   line, `f.write(json.dumps(row, ensure_ascii=False) + "\n")`.
   (`ensure_ascii=False` writes a character like `✓` as itself, not as
   `\u2713`; both are valid JSON.)
3. With the fake model running, run the whole pipeline:

   ```bash
   uv run python work/llm-finetune-data/prepare.py
   ```

   It prints the report at the top of this lesson, and writes
   `work/llm-finetune-data/train.jsonl` (the 316 real train rows, then the 15
   generated ones) and `validation.jsonl` (32 real rows). Open
   `train.jsonl` in the editor. Its first line:

   ```
   {"prompt": "Question: How do I bring the commits from a finished branch into another branch?\nReply with JSON naming the lesson that answers it.\nJSON:", "completion": " {\"lesson\": \"git-branches\"}"}
   ```

   The completion is JSON inside JSON, so its quotes are written `\"`:
   `json.loads` of the line gives back the completion as you made it.
4. Commit both files, then check:

   ```bash
   git add work/llm-finetune-data
   git commit -m "llm-finetune-data: the training data"
   uv run course check llm-finetune-data
   git push
   ```

   The check reads your **committed** files. It checks every row: the prompt
   must be `PROMPT` with a question in it, the completion exactly one of the
   eight lessons in the format above, no question in both files or in the
   held-out set, and the rows the ones your functions make. If you change a
   function later, run `prepare.py` again and commit the files again.

### Task 6: Run it on a real model

The last required task. So far, the extra questions came from the fake
model's recorded replies. Now ask a real model, with the same prompt and the
same filters, and see how much of what it writes you'd keep.

The checks can't call a real model (they have no key, and a real model writes
something new every run), so this task is checked through a **record**.
`uv run course live llm-finetune-data` runs your pipeline on your real model,
through a small recorder on your computer, and writes
`work/llm-finetune-data/live_run.json`. For each request it records the
status, the model, the tokens used, and the first 300 characters of the
reply. It never records your key, or the messages you sent.

It runs `prepare.py --live`: everything up to generating, then the keep rate
and three of the questions it kept. That's 3 requests to the model, one for
each weakest lesson: well within free tiers' limits, and `chat()` waits and
tries again when it hears 429. With `--live`, nothing is saved: your
`train.jsonl` and `validation.jsonl` stay as the fake model made them, so the
checks of Task 5 still match.

1. **Get a free key.** Pick one:
   - **Google Gemini** (the default): go to
     [aistudio.google.com/apikey](https://aistudio.google.com/apikey), sign in
     with a Google account, and click **Create API key**. The free tier needs
     no card. If a request ever fails with 402, the key's project has billing
     turned on with no credit: make a key in a new project instead.
   - **OpenRouter**: sign up at [openrouter.ai](https://openrouter.ai), and
     make a key on the **Keys** page of your account settings. Use a free
     model (its id ends in `:free`).

   No key, or don't want one? Use Ollama: see the end of this task.
2. **Fill in `.env` at the top of the course folder**, next to
   `curriculum.toml` (not the one in `work/llm-finetune-data/`: that one
   stays on the fake model). If you made it in an earlier module, it's already
   there. If not, make it by copying the example, and check that Git ignores
   it **before** your key goes in. The command starts with
   `[ -f .env ] ||`, "unless `.env` is already there": it copies only when
   there's no file yet, so a key you saved in an earlier module is never
   overwritten. In the course folder:

   ```bash
   [ -f .env ] || cp work/llm-finetune-data/.env.example .env
   git check-ignore -v .env
   ```

   ```
   .gitignore:21:.env	.env
   ```

   If it prints nothing, put the line `.env` back in the `.gitignore` at the
   top of the course folder, and run it again. Now open that `.env` in the
   editor. If it already holds your provider's three lines and your key,
   leave it as it is. If not, replace its three lines with your provider's,
   with your own key in place of `paste-your-key-here`. For Gemini:

   ```
   LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
   LLM_API_KEY=paste-your-key-here
   LLM_MODEL=gemini-3.5-flash-lite
   ```

   For OpenRouter, `LLM_BASE_URL=https://openrouter.ai/api/v1` and a free
   model as `LLM_MODEL`.
3. **Run it**, in the course folder:

   ```bash
   uv run course live llm-finetune-data
   ```

   It runs `uv run python work/llm-finetune-data/prepare.py --live`, shows
   what it printed, then a summary: how many requests, which model, how many
   tokens. The end of the printout looks like this, with your model's own
   numbers and questions (here, the fake model's):

   ```
     kept 15 of 24 (62%)

   Three kept examples:
     git-branches      Is a branch just a pointer to a commit, or a copy of the whole project?
     git-branches      How can I go back to the branch I was on a minute ago?
     git-branches      Why should I check git status before switching to another branch?

   Nothing saved: train.jsonl and validation.jsonl stay as the fake model made them.
   ```

4. **Read what it kept.** Are the three questions really about their lesson?
   Would a beginner ask them like that? Which filter dropped the most, and
   why?
5. **Commit the record**, check, and push:

   ```bash
   git add work/llm-finetune-data/live_run.json
   git commit -m "llm-finetune-data: generate on a real model"
   uv run course check llm-finetune-data
   git push
   ```

   The check wants 3 answered requests (`"status": 200` in the record), each
   with one message (the request for questions), and most of the replies
   looking like the JSON asked for.

If the run stops with 429 even after the retries, the free tier's limit was
hit: wait a minute (or until tomorrow, for a daily limit) and run it again.
401 or 403 means the key is wrong. A 400 that mentions `response_format`: this
model doesn't take a schema, so pick another (see *Real models*). 502 means
`course live` couldn't reach your provider at all: `LLM_BASE_URL` is wrong, the
provider is down, or, with Ollama, Ollama isn't running on this machine. Any
other status: read the message the provider sent, which the run prints.

**What to notice**

- **The keep rate.** A real model's questions fail other filters than the
  fake's. A big model rarely breaks the schema, but may still repeat your
  seeds (`duplicate`) or write long questions (`length`).
- **The style.** Put a real model's questions next to the real ones in
  `raw.jsonl`. They're often tidier and longer than what beginners type: the
  narrowness from *The risks*.
- **Run it twice, and it changes.** A real model writes new questions every
  run. In a real project you'd save the ones you keep, with a note in the data
  card saying which model wrote them and when.

**No key? Run a model with Ollama.** Ollama runs small open models, with an
OpenAI-compatible API and no account. It needs a few GB of disk, and runs
slower than a hosted model. `localhost` in `LLM_BASE_URL` means the machine
your code runs on, so Ollama must run **there**:

1. Install it and start it.
   - **In a GitHub Codespace**, install it inside the Codespace. In a
     terminal: `curl -fsSL https://ollama.com/install.sh | sh`. Then open
     another terminal (the `+`), run `ollama serve` in it, and leave it
     running, like the fake model.
   - **On your own computer** (Mac, Windows or Linux), use the normal
     installer from [ollama.com/download](https://ollama.com/download). It
     starts Ollama for you.
2. Pull a small model: `ollama pull llama3.2:3b` (about 2.0 GB).
3. In the `.env` at the top of the course folder (make it and check Git
   ignores it as in step 2, if you haven't yet):

   ```
   LLM_BASE_URL=http://localhost:11434/v1
   LLM_API_KEY=ollama
   LLM_MODEL=llama3.2:3b
   ```

   Ollama ignores the key, but it can't be empty.
4. Run `uv run course live llm-finetune-data`, and carry on from step 4
   above. Expect a lower keep rate than a hosted model's: that's worth
   measuring too. If the run says `couldn't reach localhost:11434`
   (`Connection refused`), Ollama isn't running on this machine: go back to
   step 1.

### Task 7: Write a data card

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

Write `work/llm-finetune-data/DATA_CARD.md` (see *Data cards*). Start from
this template: it's filled in with the numbers the fake model's run gives, so
check each one against your own `prepare.py` report, and write the prose
sections in your own words if you like. Keep every `##` heading, the two
tables' layout, and the words "N of the M train rows":

```markdown
# Data card: lesson-finder training data

## Source

Beginner questions about eight of the course's lessons, each labelled with the lesson that
answers it. They come from raw.jsonl, which was built from the course's own fine-tuning
questions (data/finetune-questions.jsonl): questions Gemini wrote from the lessons.

## Size

| Lesson | train | validation |
|---|---:|---:|
| git-branches | 42 | 4 |
| git-commits | 43 | 4 |
| git-conflicts | 41 | 4 |
| git-undo | 41 | 4 |
| python-dicts | 41 | 4 |
| python-errors | 40 | 4 |
| python-functions | 40 | 4 |
| python-testing | 43 | 4 |
| All | 331 | 32 |

The test set is the course's 87 held-out questions, kept out of both files.

## Cleaning

raw.jsonl had 593 rows. Each dropped row was dropped for one reason, checked in this order:

| Reason | Rows |
|---|---:|
| too_short | 20 |
| unknown_lesson | 20 |
| markup | 20 |
| personal_data | 15 |
| held_out | 40 |
| exact_duplicate | 65 |
| normalised_duplicate | 65 |
| kept | 348 |

The 348 rows were split by lesson, 10 % of each lesson to validation, with seed 42.

## Synthetic data

15 of the 331 train rows were written by a model (the course's fake model here), for the three
lessons with the fewest rows: git-branches, git-commits and python-testing. Each passed the
schema, lesson, length, held-out and duplicate filters. Validation has no synthetic rows.

## Known issues

The labels are somewhat noisy: the Git lessons overlap, so some questions could fairly carry
another label. Duplicates are found only exactly and after normalising, so questions that ask
the same thing in other words can still be in the data, even one close to a held-out question.

## Licence

The questions were written from the course's lessons, which are under CC BY-SA 4.0. Rows a
model writes also fall under that model provider's terms.

## Intended use

Training and checking a model that names the lesson answering a beginner's question, in the
prompt and completion format of "Fine-tune an open model". Not for answering the questions.
```

The check compares the size table with your committed `train.jsonl` and
`validation.jsonl`, lesson by lesson, the cleaning table with what `clean()`
drops from `raw.jsonl`, and "N of the M train rows" with your generated rows.
Commit it, check, and push:

```bash
git add work/llm-finetune-data/DATA_CARD.md
git commit -m "llm-finetune-data: a data card"
uv run course check llm-finetune-data
git push
```

## What you built

![Inside the hut the work is done: a box stands full of neat rows of two-tile pieces, all turned the same way, with a small tray of a few more beside it, and the explorer ties a blank label to the box; the locked chest sits dark in its niche in the wall, the heap of spoiled pieces lies outside on the grass with the library tower far across the valley beyond it, and the big blue book is still closed on the table: a clean training set, a small validation set, a test set nobody touched, and a record of what was thrown away.](images/what-you-built.webp)

The lesson finder's training set, and the record of how it was made. The heap
left out on the grass is the 245 rows `clean` dropped from `raw.jsonl`, each
for one reason, counted. The box is `train.jsonl`, 331 pieces all turned the
same way: `to_example` gave every row the same prompt and the same shape of
completion, and `save_jsonl` set them down one to a line. The small tray is
`validation.jsonl`, the 32 that `split` put aside with its seed. The chest in
the wall is the course's 87 held-out questions. It was never opened:
`check_leakage` only compared against it, and it's dark because nothing in the
box or on the tray has a twin inside. Fifteen of the pieces are ones a model
wrote and `filter_generated` let through. By looking, you can't tell them from
the others, and that's what the label is for: if you did Task 7, it's your
`DATA_CARD.md`. The tower across the valley still holds the facts. A box this
size teaches the book one knack, and in `decisions` you asked of three plans
whether they needed a box at all, the tower, or only better words. The book is
still closed: *Fine-tune an open model* opens it.

**Something to think about:** `check_leakage` only catches a twin: the same
question, give or take capitals and punctuation. A piece in your box that asks
what a piece in the chest asks, in other words, sets nothing off, and you've
already met a pair like that inside your own training data, in Task 4. When a
model is scored on those 87 questions, how much of its score could be memory of
a near-twin, and what would you do to find out before you trusted the number?
