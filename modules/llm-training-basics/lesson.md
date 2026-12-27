# Training basics

Every model you've called so far was trained by someone else. In this module,
you train one yourself: a tiny one, from nothing, on your own computer, in
PyTorch. Training an LLM works the same way, only bigger. When you fine-tune
an open model later in the course, you'll recognise every step.

Your model is a **lesson finder**. It reads a beginner's question, like *"How
do I undo my last commit?"*, and guesses which of the course's eight lessons
answers it. It starts out guessing at random, and learns from 348 questions
that someone labelled with their lesson. By the end of the module, you'll have
trained it, watched it learn, caught it **overfitting** (learning its training
questions by heart instead of learning what makes a question about a lesson),
fixed that, and scored it once on questions it has never seen:

```
Stopped early: the validation loss hadn't improved for 5 epochs. Kept the weights of epoch 52 (val loss 0.99).

Validation accuracy: 0.70 (69 questions)
Held-out accuracy:   0.57 (50 of 87 questions), scored once
```

Guessing gets 1 question in 8 right (0.12), so 0.57 is real learning, from a
model that knows nothing but which words a question uses. You'll see why the
two numbers differ, and why the second is the honest one.

Then a real model helps: it labels 20 new questions for you, the way teams
often make training data today, and you'll measure how far to trust it.

This module builds on *Open models: Hugging Face and Ollama* (models you run
yourself), *Structured output* (a JSON schema in the request) and *Evals 1:
test sets and metrics* (dev and held-out sets, and the noise of a small set).
Start the module now, so your files are ready while you read:

```bash
uv run course start llm-training-basics
```

It installs PyTorch first if this computer (or Codespace) doesn't have it yet,
which takes a few minutes.

**The last required task needs a real model.** Tasks 1 to 4 run only on your
computer, and Task 5 asks a real model to label questions. For that you need
either a free API key (Google Gemini or OpenRouter: a sign-up in the browser,
no card) or Ollama, which runs a small model on your computer with no key.
Task 5 walks you through both.

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt. The lines under
  it are what Python shows back. Lines starting with `...` are the rest of a
  block: press Enter on an empty `...` line to run the block.
- Commands like `uv ...` or `git ...` with no `>>>` in front: type them in the
  **terminal**. If you see `>>>`, type `exit()` first. A block that starts with
  `$ ` shows a command and what it printed.
- Other code blocks: Python code for a file.

## What a model is

A model is a **function with adjustable numbers in it**. Your lesson finder
takes a question (turned into numbers) and gives back eight scores, one per
lesson; the highest score is its guess. What it computes depends on about
43,000 numbers inside it, called its **weights** (or parameters). At the start
they're random, so the guesses are random.

**Training** is finding weights that make the function right, by trial and
correction:

1. Give the model some questions whose lessons you know.
2. Measure how wrong its scores are, with one number: the **loss**.
3. Work out which way to nudge every weight to make the loss a little smaller:
   the **gradients**.
4. Nudge them all a little. Repeat, thousands of times.

That's all of it, for your 43,000 weights and for an LLM's billions. The rest
of this lesson is each step in turn, with code.

![At the table in their hut, a tiny explorer in a green cloak holds a question scroll with a golden leaf tied to it up to a little potted tree and works round its copper-wired twigs with small pliers, bending each a hair, while the tree holds out a few glowing leaves of different shapes, its guesses, and the brightest of them is not yet the scroll's leaf: training shows the model a question whose answer is known, sees how far off its guess is, nudges every weight a little, and does it again.](images/a-twig-at-a-time.webp)

## Tensors

PyTorch keeps numbers in **tensors**: grids of numbers, all of one type. A
tensor has a **shape** (how many numbers along each side) and a **dtype** (what
kind of number). Open a Python prompt in the course folder, with
`uv run python`:

```python
>>> import torch
>>> x = torch.tensor([[1.0, 0.0, 2.0]])
>>> W = torch.tensor([[0.5, -1.0, 0.25], [1.0, 1.0, 1.0]])
>>> b = torch.tensor([0.1, -0.2])
>>> x.shape, W.shape, b.shape
(torch.Size([1, 3]), torch.Size([2, 3]), torch.Size([2]))
```

`x` has 1 row of 3 numbers, `W` has 2 rows of 3, and `b` is a plain list of 2.
In this module, a tensor's first side is almost always "one row per
question": `(348, 737)` means 348 questions, 737 numbers each.

Whole numbers make an `int64` tensor; numbers with a decimal point make a
`float32` one. Weights and inputs are floats. The lessons' numbers (0 to 7)
are `int64`, because they name a **class** (one of the categories the model
chooses between, here a lesson) rather than measure something.

### float32 and bfloat16

A `float32` number takes 4 bytes and keeps about 7 significant digits.
`bfloat16` takes 2 bytes and keeps only 2 to 3:

```python
>>> torch.tensor(1 / 3)
tensor(0.3333)
>>> torch.tensor(1 / 3).to(torch.bfloat16)
tensor(0.3340, dtype=torch.bfloat16)
>>> torch.tensor(1000.5).to(torch.bfloat16)
tensor(1000., dtype=torch.bfloat16)
```

Half the bytes means half the memory, so big models are often stored and run
in bfloat16 on GPUs, which have fast bfloat16 hardware. On a CPU it's
different. The course measured it, in a test run before this module was
written: training a LoRA (a small add-on to an LLM's weights) on SmolLM2-135M in
bfloat16 was **3.7 to 35 times slower** than in float32 on the CPUs tried, and
float32 managed about 180 to 220 tokens a second on a free 2-core Codespace.
Most CPUs have no fast bfloat16 arithmetic, so they convert every number back
and forth. And with 8 bits of precision, a tiny weight update can round away
to nothing (as the `.5` did above).

So on a CPU: **load and train in float32**. Your lesson finder does.

## The data: questions and their lessons

The course's `data/finetune-questions.jsonl` has 435 beginner questions about
the course's lessons, each labelled with the lesson that answers it: 348 for
training (`"split": "train"`), and 87 **held out** (`"split": "held_out"`).
The held-out questions are the course's fixed test set: never trained on,
never changed. Later modules use the same file, so you'll be able to compare
your tiny model with a fine-tuned LLM on exactly the same 87 questions.

The eight lessons, in `LABELS`, sorted:

| Number | Lesson | Number | Lesson |
|---|---|---|---|
| 0 | `git-branches` | 4 | `python-dicts` |
| 1 | `git-commits` | 5 | `python-errors` |
| 2 | `git-conflicts` | 6 | `python-functions` |
| 3 | `git-undo` | 7 | `python-testing` |

The model's output number `i` means `LABELS[i]`.

## A bag of words

A model only takes numbers. The simplest way to turn a question into numbers
is a **bag of words**: make a **vocabulary**, every word in the training
questions numbered from 0, then describe each question by how many times it
uses each word. Word order is lost (it's a "bag"), but the words are often
enough: a question with "merge" and "conflict" in it is probably about
conflicts.

`words()` is ready-made in your `train.py`: lower case, letters, digits and
`_` only. After Task 1, in the course folder, run
`uv run python -i work/llm-training-basics/train.py`:

```python
>>> rows = load_questions("train")
>>> rows[0]["question"]
'Which git command do you use the most to see changed, staged, and untracked files?'
>>> words(rows[0]["question"])
['which', 'git', 'command', 'do', 'you', 'use', 'the', 'most', 'to', 'see', 'changed', 'staged', 'and', 'untracked', 'files']
>>> vocab = build_vocab(rows)
>>> len(vocab)
737
>>> x = bag_of_words([row["question"] for row in rows], vocab)
>>> y = encode_labels(rows)
>>> x.shape, x.dtype, y.shape, y.dtype
(torch.Size([348, 737]), torch.float32, torch.Size([348]), torch.int64)
>>> x[0].sum().item()
15.0
>>> rows[0]["lesson"], y[0].item()
('git-commits', 1)
```

The training questions use 737 different words, so every question becomes 737
numbers, almost all of them 0: the first question's 15 words add up to 15.0.
`.item()` turns a one-number tensor into a plain Python number. `y` holds each
question's lesson as a number: `git-commits` is 1 in `LABELS`.

A word the vocabulary has never seen is simply left out. That's a real limit of
this model: if a new question says "stash" and no training question did, the
model can't use it.

## A linear layer by hand

The basic building block of a neural network is a **linear layer**: each
output is a weighted sum of all the inputs, plus a number of its own (the
**bias**). With the small tensors from *Tensors*:

```python
>>> import torch
>>> x = torch.tensor([[1.0, 0.0, 2.0]])
>>> W = torch.tensor([[0.5, -1.0, 0.25], [1.0, 1.0, 1.0]])
>>> b = torch.tensor([0.1, -0.2])
>>> x @ W.T + b
tensor([[1.1000, 2.8000]])
```

`@` is matrix multiplication. The first output is
`1×0.5 + 0×(−1) + 2×0.25 + 0.1 = 1.1`, and the second
`1×1 + 0×1 + 2×1 − 0.2 = 2.8`. A layer from 3 inputs to 2 outputs has a
weight for every pair (2 × 3 = 6) and a bias per output (2).

PyTorch stores a layer's weight as **(outputs, inputs)**: `W` is `(2, 3)`.
`x` is `(questions, inputs)`, `(1, 3)`. To multiply them, the inputs must line
up, so you turn `W` round with `.T` (its transpose, `(3, 2)`). Forget the `.T`
and PyTorch says `mat1 and mat2 shapes cannot be multiplied`.

`nn.Linear` is the same thing, with its own random starting weights. In
Task 1, you write `linear_by_hand` and check that it agrees with it:

```python
>>> rows = load_questions("train")
>>> vocab = build_vocab(rows)
>>> x, y = features(rows, vocab)
>>> layer = nn.Linear(len(vocab), 8)
>>> layer.weight.shape
torch.Size([8, 737])
>>> torch.allclose(linear_by_hand(x, layer.weight, layer.bias), layer(x))
True
```

(`features(rows, vocab)` is ready-made: it's your `bag_of_words` and
`encode_labels` together.) `torch.allclose` compares two tensors with a
little room for rounding: adding the same numbers in another order can change
the last digit.

## A model in PyTorch

One linear layer straight from words to lessons can only add up word
evidence. Your lesson finder has a **hidden layer** between: 737 words → 64
hidden numbers → 8 lesson scores. Between the two layers sits a **ReLU**, which
turns every negative number into 0. Without it, two linear layers in a row are
just one bigger linear layer; with it, the model can learn combinations, like
"'branch' means `git-branches`, unless 'merge' and 'conflict' are there too".

In PyTorch, a model is a class that inherits from `nn.Module`. Its layers are
made in `__init__`, and `forward` says what happens to an input:

```python
class Tiny(nn.Module):
    def __init__(self):
        super().__init__()
        self.layer = nn.Linear(3, 2)

    def forward(self, x):
        return self.layer(x)
```

`super().__init__()` comes first: it sets up the machinery that finds every
layer's weights. You call the model like a function, `model(x)`, and PyTorch
runs `forward`. `model.parameters()` gives every weight tensor. With a
vocabulary of 737 words, your LessonFinder has 737 × 64 + 64 + 64 × 8 + 8 =
47,752 weights. (From Task 3, the vocabulary comes from fewer questions, 664
words, so 43,080.)

The model gives back raw scores, called **logits**: any numbers, not
probabilities. That's on purpose, as the next section shows.

## Loss: how wrong is it

The loss turns "how wrong are these scores" into one number, small when the
model is right and sure of it. For choosing one class out of several, the
standard loss is **cross-entropy**. It first turns the scores into
probabilities with **softmax** (bigger score, bigger share; all positive,
adding up to 1), then takes minus the logarithm of the probability given to
the right answer:

```python
>>> import torch
>>> from torch import nn
>>> scores = torch.tensor([[2.0, 0.5, -1.0]])
>>> torch.softmax(scores, dim=1)
tensor([[0.7856, 0.1753, 0.0391]])
>>> round(nn.functional.cross_entropy(scores, torch.tensor([0])).item(), 2)
0.24
>>> round(nn.functional.cross_entropy(scores, torch.tensor([2])).item(), 2)
3.24
```

If the right class is 0, the model gave it 79%, and the loss is small, 0.24.
If it's class 2, which got 4%, the loss is 3.24. A confident wrong answer
costs a lot, so the loss pushes the model to be right *and* honest about how
sure it is. Loss for a batch is the average over its questions.

`nn.CrossEntropyLoss()` does the softmax itself, which is why the model
gives back raw scores: put a softmax at the end of `forward` and it happens
twice, and training crawls. The right answers go in as class numbers
(`int64`), like your `y`.

A model that guesses evenly among 8 lessons gives each 1/8, a loss of
−log(1/8) ≈ **2.08**. Watch for that number: it's where your first epoch
starts.

## Gradients and autograd

To make the loss smaller, you need to know, for every weight, which way to
move it and how much that matters: its **gradient**, the slope of the loss
with that weight. PyTorch works them all out for you. It records every
calculation made with a tensor that has `requires_grad=True` (every weight of
a layer does), and `loss.backward()` goes back through the record and fills
in each weight's `.grad`. This is **autograd**:

```python
>>> import torch
>>> w = torch.tensor(3.0, requires_grad=True)
>>> loss = (w * 2 - 10) ** 2
>>> loss.backward()
>>> loss.item(), w.grad.item()
(16.0, -16.0)
```

The loss is (3 × 2 − 10)² = 16. The gradient, −16, says: "raise `w` a little
and the loss falls, steeply". (The best `w` is 5, where the loss is 0.) For a
model, `backward()` does this for all 43,000 weights at once, from a single
loss.

One catch: `backward()` **adds** to `.grad`, it doesn't replace it. So before
each new batch you clear the old gradients with `optimizer.zero_grad()`.

## Gradient descent and the learning rate

With the gradients known, **gradient descent** takes a small step against
each one: `weight = weight − learning_rate × gradient`. The **learning rate**
sets how small:

- **Too small**: the loss falls, but painfully slowly.
- **Too big**: each step overshoots the low point, landing somewhere worse;
  the loss jumps around or grows.
- **About right**: the loss falls quickly at first, then levels out.

An **optimiser** does the stepping. You'll use **AdamW**, the usual choice,
and the one LLM fine-tuning uses too: it keeps running averages of each
weight's recent gradients and of their squares, so each weight gets a sensible
step size of its own. `torch.optim.AdamW(model.parameters(), lr=0.001)`, then
`optimizer.step()` after each `backward()`. The starter's `LR = 0.001`: on
this data, larger rates learned faster but in jumps. Try others with
`--lr` once your loop works.

## Mini-batches and epochs

You could compute the loss on all 348 questions before each step, but that's
slow for big data, and one step per pass is few. Instead you take a
**mini-batch** of questions (32 here), compute their loss, step, and take the
next 32. One **epoch** is one pass through every training question; with 348
questions and batches of 32, that's 11 steps (the last batch has 28).

Shuffle the questions at the start of every epoch, so the batches are
different each time. Otherwise the model sees the same questions in the same
order, and may learn the order. `torch.randperm(len(x))` gives the numbers 0
to n−1 in a random order: take them 32 at a time, and `x[batch]` picks those
rows.

## The training loop

Put together, one epoch is this, the loop at the heart of every model
training, from yours to an LLM's:

```python
loss_fn = nn.CrossEntropyLoss()
model.train()
order = torch.randperm(len(x))
for start in range(0, len(x), batch_size):
    batch = order[start:start + batch_size]
    optimizer.zero_grad()                     # clear the last batch's gradients
    loss = loss_fn(model(x[batch]), y[batch]) # how wrong, on these questions
    loss.backward()                           # the gradients
    optimizer.step()                          # nudge every weight
```

`model.train()` puts the model in training mode (it matters once dropout is
in, in Task 4). Your `train_epoch` also adds up each batch's loss, weighted by
its size (`loss.item() * len(batch)`), and gives back the average over the
epoch: the number you watch go down.

## Seeds and reproducibility

The starting weights, the shuffling and dropout are all random. Run training
twice and you get two slightly different models, and two different losses,
which makes it hard to tell whether a change helped. A **seed** fixes the
random numbers: `torch.manual_seed(0)` at the start, and the same code gives
the same numbers every run on your computer. `fit` starts with it, and
`train.py` seeds before it makes the model.

"On your computer" matters: another CPU, or another number of threads, adds
up the same numbers in another order, and the last digits change. Over many
epochs those differences grow a little. So your numbers can differ from this
lesson's by a few hundredths, and the checks allow for that. A seed makes a run
repeatable, not universal. When you compare two settings, a difference smaller
than what a different seed gives is noise.

Keep `SEED = 0` and `VAL_SHARE = 0.2` in `train.py` as the starter has them.
A new seed or share makes a new validation set, and the checks rely on this
one, so changing either one fails every task's checks.

## Model files stay out of Git

A trained model is its weights, saved to a file: `.pt` for PyTorch's own
format, `.safetensors` for the safer format the Hugging Face Hub uses. They're
big (an LLM's are gigabytes), they change completely each time you train, and
Git keeps every version forever. So weights don't go in Git: they go on the
Hugging Face Hub, in Git LFS, or in an "artifact store", and Git keeps the
code and the small results that say how they were made.

In Task 2 you make a `.gitignore` in your own folder,
`work/llm-training-basics/.gitignore`:

```
# Model files: weights go to the Hub, Git LFS or an artifact store, not Git.
checkpoints/
*.pt
*.safetensors
```

A `.gitignore` in a folder applies to that folder and everything below it.
`checkpoints/` ignores the whole folder; `*.pt` any file ending in `.pt`.
Check it:

```bash
git check-ignore -v work/llm-training-basics/checkpoints/lesson_finder.pt
```

```
work/llm-training-basics/.gitignore:2:checkpoints/	work/llm-training-basics/checkpoints/lesson_finder.pt
```

It names the file and line whose rule ignores the path. If it prints nothing,
the file isn't ignored.

## Train, validation and test

How good is the model? Not on its training questions: it has seen their
answers. You need questions it hasn't trained on, and you need them for two
different jobs:

- **Validation** questions are for making choices: how many epochs, how big a
  hidden layer, which learning rate. You look at them as often as you like.
- **Test** questions (here, the held-out set) are for the final, honest
  number. You look at them **once**, when every choice is made.

Why once? Every choice you make by looking at validation results fits the
model a little to those particular questions. Make enough choices and the
validation number flatters you. That's what you'll see at the end of Task 4:
0.70 on validation, 0.57 on held-out. If you also chose by the held-out
score, you'd have no honest number left. The `--final` run refuses to score
held-out a second time.

Your validation set comes out of the 348 training questions: 20% of them,
kept out of training. Take 20% of **each lesson's** questions, not 20% of all
of them: that's a **stratified** split, so every lesson is in validation in
the same share as in training, and no lesson is missing by bad luck.
`random.Random(seed)` makes a random-number generator of its own, with its own
seed, so the split is the same every run:

```python
>>> rows = load_questions("train")
>>> train_rows, val_rows = stratified_split(rows)
>>> len(train_rows), len(val_rows)
(279, 69)
```

The vocabulary is built from the 279 training questions only (664 words). A
word that appears only in validation questions is unknown to the model, as it
would be for a real new question.

To measure, `evaluate` puts the model in **eval mode** (`model.eval()`) and
turns gradients off (`with torch.no_grad():`), since nothing is learned while
measuring. **Accuracy** is the share of questions whose highest score is the
right lesson: `scores.argmax(dim=1)` gives each row's biggest score's number.

## Loss curves

Log the training and validation loss after every epoch, and plot them: the
**loss curves**. No plotting library is installed in the course, so `train.py`
draws them with text, in `show_history`: `t` for the training loss, `v` for
validation, `*` where they meet, 0 at the left. It shows about 20 epochs, plus
the first, the last and the one with the lowest validation loss.

Read them like this:

- **Both falling**: still learning. More epochs may help.
- **Training falling, validation flat**: it has learned what generalises;
  more epochs only memorise.
- **Training falling, validation rising**: overfitting. Stop.
- **Neither falling**: the learning rate is wrong, or there's a bug.

Accuracy is useful too, but jumpier: one question more or less is a step of
1/69 ≈ 0.014 on your validation set.

## Underfitting and overfitting

A model **underfits** when it's too simple, or trained too little, to learn
the pattern: both losses stay high. It **overfits** when it learns the
training questions too well, word for word, including what's special about
each one, and gets worse on questions it hasn't seen. A model with many
weights and few examples overfits easily: your lesson finder has 43,080
weights for 279 questions.

![The little wired tree holds out the same blazing star-shaped leaf over two scrolls of teal paper: one lies on the heap it has practised on and has a star-shaped leaf tied to it, the other is new and has a fan-shaped leaf, and the explorer holds a fan-shaped leaf like it up beside the tree's leaf to see that they differ: a model that has learned its training questions by heart, down to what happened to be special about each, is perfect on those and just as sure of itself on a new one it gets wrong.](images/the-same-bright-leaf.webp)

### Seeing it overfit

Make it worse on purpose: a hidden layer of 256 (172,296 weights) and 100
epochs, with the Task 3 version of `train.py`:

```
$ uv run python work/llm-training-basics/train.py --hidden 256 --epochs 100
348 training questions (87 more are held out, untouched until Task 4's --final)
Vocabulary: 664 words, from the 279 questions it trains on
x: (279, 664) torch.float32, y: (279,) torch.int64
Validation: 69 questions, kept out of training
Model: 664 words -> 256 hidden -> 8 lessons, 172,296 weights. Trained 100 epochs in 4.2 seconds.

epoch  train loss  val loss  train acc  val acc   0                            2.1
    1        2.07      2.05       0.52     0.20   |                             *|
    5        1.55      1.77       0.97     0.58   |                      t  v    |
   10        0.45      1.20       0.99     0.61   |      t          v            |
   15        0.13      1.06       1.00     0.64   |  t            v              |
   20        0.06      1.04       1.00     0.64   | t             v              |
   21        0.05      1.04       1.00     0.65   | t             v              |  <- lowest val loss
   25        0.04      1.05       1.00     0.65   |t              v              |
   30        0.02      1.05       1.00     0.65   |t              v              |
   35        0.02      1.07       1.00     0.65   |t              v              |
   40        0.01      1.08       1.00     0.65   |t              v              |
   45        0.01      1.09       1.00     0.65   |t              v              |
   50        0.01      1.10       1.00     0.65   |t              v              |
   55        0.01      1.11       1.00     0.65   |t              v              |
   60        0.01      1.12       1.00     0.65   |t               v             |
   65        0.00      1.13       1.00     0.65   |t               v             |
   70        0.00      1.13       1.00     0.65   |t               v             |
   75        0.00      1.14       1.00     0.65   |t               v             |
   80        0.00      1.15       1.00     0.65   |t               v             |
   85        0.00      1.16       1.00     0.67   |t               v             |
   90        0.00      1.17       1.00     0.67   |t               v             |
   95        0.00      1.17       1.00     0.67   |t               v             |
  100        0.00      1.18       1.00     0.67   |t                v            |
(t = training loss, v = validation loss, * = both)
Saved the loss for every epoch to work/llm-training-basics/loss_log.json
```

By epoch 15, it gets every training question right (train acc 1.00), and the
training loss keeps falling towards 0. The validation loss is lowest at epoch
21, 1.04, then climbs for the other 79 epochs, to 1.18. That's overfitting:
past epoch 21, every epoch makes the model *more sure* of its answers,
including its wrong ones, and the loss punishes confident mistakes.

Notice that validation **accuracy** barely moves (0.65, then 0.67): the
model's top guesses stay about the same, only their confidence grows. Loss sees
overfitting sooner and more clearly than accuracy, which is why early stopping
watches the validation loss.

(The run took a few seconds on an Apple M1 Mac. Your time will differ: the
course's test runs found a free 2-core Codespace about 3 times slower than a
Mac.)

## Early stopping

The simplest fix: stop training when the validation loss stops improving,
and keep the weights from the best epoch. Since validation loss jumps around a
little, you don't stop at the first epoch that's worse; you wait a few epochs,
the **patience**, for a new best. With a patience of 5:

- After each epoch, compare its validation loss with the best so far.
- Better: remember it, save a copy of the weights, and reset the count to 0.
- Not better: add 1 to the count. When it reaches 5, stop.
- After the loop, put the best weights back.

So with patience 5, training ends 5 epochs after the best one, and the model
you keep is the best one's.

`model.state_dict()` gives all of a model's weights, in a dict, and
`model.load_state_dict(state)` puts them back. But a state dict holds the
model's **own** tensors: when training changes them, your "saved" dict changes
too. Make a real copy: `copy.deepcopy(model.state_dict())`.

## Regularisation: dropout and weight decay

**Regularisation** means anything that makes it harder for a model to memorise,
so it has to learn patterns that hold more widely. Two common ones:

- **Dropout**: while training, zero a random share of the hidden numbers
  (half, with `nn.Dropout(0.5)`) in every batch, and scale up the rest to make
  up for it. The model can't rely on any one hidden number, or on one exact
  word, so it learns several reasons for each answer. In eval mode, dropout
  does nothing: every number is used. That's why `train_epoch` starts with
  `model.train()` and `evaluate` with `model.eval()`.
- **Weight decay**: every step also shrinks every weight a little towards 0.
  Big weights are how a model memorises single examples, so this pushes it to
  spread its evidence over many words. With AdamW, it's
  `weight_decay=0.01` (or so).

In Task 4, you add dropout to LessonFinder and use one of the two. On this
data, the gain is modest: with dropout 0.5 and early stopping, the best
validation loss was 0.99, against 1.03 to 1.04 without either, and accuracy
moved by a question or two. That's typical of a small model on a little data:
regularisation slows the overfitting more than it lifts the score. With LLMs,
which have far more weights than examples, both matter more.

## Checkpoints

A **checkpoint** is a training run saved to a file, so you can stop and carry
on later, or use the model without training it again. It holds the model's
`state_dict()`, the optimiser's `state_dict()` (AdamW's running averages for
every weight: without them, a resumed run starts its averages from zero and
trains differently), the epoch, and anything else you need to use the model,
like the vocabulary.

`torch.save(checkpoint, path)` writes it; `torch.load(path, weights_only=True)`
reads it. `weights_only=True` loads only tensors, numbers, text, lists and
dicts. It's the default in recent PyTorch, but write it anyway, so the code
says what it relies on: with `weights_only=False` (older code and tutorials
use it), `torch.load` runs Python's `pickle` in full, which can run any code
hidden in the file. Never load a checkpoint someone sent you that way.
It also means you save state dicts, not whole model objects. That's what
Task 6 (optional) does. The checkpoint goes in `checkpoints/`, which Git
ignores.

## Labelling data with a model

Your model learned from 348 labelled questions. Someone had to label them,
and labelling by hand is slow and dull. So teams often ask a big model to
label data for a small one: a few hundred labels for a few cents, in minutes.
It's how many fine-tuning datasets are made today.

The catch is **label noise**: the big model is sometimes wrong, sure of itself,
and consistent about it. Its mistakes become training data, and your small
model learns them. And you can't measure that with more of its own labels.
So:

- **Check a sample by hand**: read 20 or 50 of its labels yourself.
- **Measure on data a person labelled.** Your validation and held-out sets
  stay human-labelled.
- **Keep only labels that make sense**: a lesson not in `LABELS`, or an id you
  never asked about, is dropped. A JSON schema in the request makes those
  rarer, but not impossible.
- **Measure agreement**: the share of questions where the big model and your
  small one give the same lesson. Where they disagree, one of them is wrong,
  and those are the questions worth reading.
- **Mind the cost and the limits**: batch the questions, 10 per request here,
  rather than one request per question. Free tiers allow only a few requests a
  minute.

How much training data, and how clean, is the subject of *Fine-tuning vs RAG,
and the data*.

## Start the fake model

Task 5 talks to a model, and so does `train.py --label`. While you write it,
use the course's **fake model**: a small server that answers like a real model
API, with replies recorded in advance. It needs a terminal of its own, because
it keeps running, waiting for requests, until you stop it.

1. Open a **second terminal**: click the `+` in the terminal panel.
2. In it, in the course folder, run:

   ```bash
   uv run course fake-llm llm-training-basics
   ```

   You'll see:

   ```
   Fake model server for llm-training-basics, with course-model
     OpenAI-compatible base URL: http://127.0.0.1:8100/v1
     Anthropic-style messages:   http://127.0.0.1:8100/v1/messages
     Any key that isn't empty works, for example course-test-key. It never calls a real model.
   Ready: http://127.0.0.1:8100/v1  (press Ctrl+C to stop it)
   ```

3. Leave it running, and go back to your **first** terminal for everything
   else.

It has recorded labels for the 20 new questions, sent 10 at a time. Two of
its labels are wrong on purpose, and one names a lesson that doesn't exist:
labelling code that trusts a model blindly should get caught here. For each
request it prints a line, like
`POST /v1/chat/completions -> 200  (rule 'labels-n01-n10')`.

To stop it, click in its terminal and press **Ctrl+C**.

If it says `Port 8100 is already in use`, a fake model is already running in
another terminal, maybe one you started for an earlier module. The message
says which module it serves, and so does the first line in that terminal:

- **`llm-training-basics`**: it's this module's. Use that one.
- **Another module** (like `llm-evals`): its recorded replies are for that
  module, so every request here would fail. Click in its terminal, press
  **Ctrl+C**, and run the command above again.
- If you can't find it, run this one on another port:
  `uv run course fake-llm llm-training-basics --port 8101`. Then use `8101` in
  place of `8100` in `LLM_BASE_URL` in `work/llm-training-basics/.env`.

## Your .env file

`train.py` reads three settings: where the model API is, your key, and which
model to ask. They live in a file called `.env`, not in the code, so the same
code can talk to the fake model now and a real one later. Copy the example, in
the course folder:

```bash
cp work/llm-training-basics/.env.example work/llm-training-basics/.env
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
git check-ignore -v work/llm-training-basics/.env
```

```
.gitignore:21:.env	work/llm-training-basics/.env
```

If the command prints nothing, put a line `.env` back in the `.gitignore` at
the top of the course folder. The checks fail if Git tracks a `.env` file.

In Task 5 you'll put a real model's settings in a second `.env`, at the top of
the course folder. `train.py` reads the one in `work/llm-training-basics/`
first, and a setting it already has is never replaced, so trying your code
keeps using the fake model. `uv run course live` sets the real ones itself,
before your code starts. So:

| When you run | It talks to | Settings from |
|---|---|---|
| `train.py --label`, or the `>>>` prompt | the fake model | `work/llm-training-basics/.env` |
| `uv run course live llm-training-basics` (Task 5) | your real model | the `.env` at the top of the course folder |
| `uv run course check llm-training-basics` | the checks' own fake model | neither: the checks set their own |

A real key only ever goes in the top one.

## Real models

The checks only ever use the fake model, but `train.py` works with any
provider that has an OpenAI-compatible API. Only the three settings change,
never your code:

| Provider | `LLM_BASE_URL` | A model to try |
|---|---|---|
| Google Gemini (free key) | `https://generativelanguage.googleapis.com/v1beta/openai/` | `gemini-3.5-flash-lite` |
| OpenRouter (free models end in `:free`) | `https://openrouter.ai/api/v1` | a model id ending in `:free` |
| Ollama, on the machine your code runs on | `http://localhost:11434/v1` | `llama3.2:3b` |

`LLM_MODEL` is the model's name exactly as the provider's model list writes it.
Model names change over time: if you get a 404, ask the provider for its list,
`GET` on `/models` under your `LLM_BASE_URL` with your key, and copy a name
from it.

A real model writes more than the fake: it may wrap its JSON in ` ```json `
fences (`parse_json` handles those), and a model that doesn't take a JSON
schema answers 400 to one; `chat()` then asks once more without it, and
prints that it did. Its labels are its own, so expect a different agreement,
and different numbers after retraining, from the fake's.

A real key is a secret: it stays in `.env`, which Git ignores. Never paste it
into your code, a commit, or a chat. If a key ever gets committed, delete it
from the file and commit, and treat the key as leaked even if you never
pushed: the old commit still holds it, in your Git history. Delete it on the
provider's website, and make a new one.

## Functions

The rules from *Your first Python functions* still hold. Three things to know
for this module:

- **Keep the `def` lines as the starter has them.** Many functions have
  parameters with **defaults**, like
  `stratified_split(rows, val_share=VAL_SHARE, seed=SEED)`:
  `stratified_split(rows)` uses 0.2 and 0, and the checks also pass other
  values, like `stratified_split(rows, seed=4)`. Use the parameters in your
  code, not the constants.
- **`return` gives a value back**; `print()` only shows it. Every function
  here returns its result.
- **Two values back.** `stratified_split` and `evaluate` give back two values
  at once: `return train, val`. The caller unpacks them:
  `train_rows, val_rows = stratified_split(rows)`.

`LessonFinder` is a class: keep its `__init__` and `forward` lines, and
`super().__init__()` first in `__init__`.

## Try your function

Run the whole thing, in the course folder:

```bash
uv run python work/llm-training-basics/train.py
```

It runs every part you've written so far, and says which comes next, like
`build_vocab() isn't written yet (Task 1).` To try one function on its own,
open the prompt with your file loaded:

```bash
uv run python -i work/llm-training-basics/train.py
```

Your functions are ready to use, with `torch`, `nn` and everything else at the
top of `train.py`. The prompt loads your file **once**, when it starts. After
you edit and save `train.py`, type `exit()` and run the same command again
(the Up arrow key brings it back). The new prompt has forgotten every name you
typed, like `rows` or `vocab`, so each example in this lesson starts with the
lines that make them again.

Don't leave test lines like `print(build_vocab(rows))` at the bottom of
`train.py`. The checks load your whole file, and a stray line runs as soon as
it loads.

## Reading an error

Read a traceback from the bottom up: the last line says **what** went wrong,
the `File` lines above it say **where**. These are the ones you'll meet:

| Last line | What it usually means |
|---|---|
| `ModuleNotFoundError: No module named 'torch'` | PyTorch isn't installed (a plain `uv sync` removes it). In the course folder: `uv sync --group retrieval`. |
| `NameError: name 'rows' is not defined` (or `'vocab'`, `'x'`) | You restarted the prompt, so the names you typed are gone. Type the example's first lines again: `rows = load_questions("train")`, `vocab = build_vocab(rows)`, `x, y = features(rows, vocab)`. |
| `KeyError: 'stash'` in `bag_of_words` | A word that isn't in the vocabulary. Leave it out: `if word in vocab:`. |
| `RuntimeError: mm: mat1 and mat2 shapes cannot be multiplied (4x5 and 3x5)` | The weight is stored (outputs, inputs). Turn it round: `x @ weight.T` (Task 1). |
| `RuntimeError: mat1 and mat2 must have the same dtype, but got Long and Float` | The model got whole numbers (`Long` is PyTorch's name for `int64`). Make the bag of words a float tensor: `torch.zeros(...)` makes float32. |
| `RuntimeError: expected target dtype to be Long or Byte, but got Float` | The lessons given to the loss are floats. `encode_labels` should give `int64`: `torch.tensor([...whole numbers...])`. |
| `IndexError: Target 8 is out of bounds.` | A lesson number is 8 or more, but there are 8 lessons, 0 to 7. The model's output layer has `len(LABELS)` outputs. |
| `RuntimeError: Trying to backward through the graph a second time ...` | `backward()` ran twice on the same loss. Compute a fresh loss for each batch, inside the loop. |
| `RuntimeError: a Tensor with 2 elements cannot be converted to Scalar` | `.item()` on a tensor with more than one number. Call it on the loss (one number), not on the scores. |
| `_pickle.UnpicklingError: Weights only load failed. ...` | The checkpoint holds a whole model or optimiser object. Save their `state_dict()`s instead (Task 6). |
| `httpx.ConnectError: [Errno 111] Connection refused` | Nothing is listening there. Is the fake model running in your second terminal? (The `Errno` number varies: 61 on a Mac.) |
| `ModelAPIError: the model API answered 400: ...` with the fake model | The fake has no recorded reply for that request. It answers the requests that list 10 questions as `n01: ...` lines inside `LABEL_PROMPT` (Task 5). Or the fake on port 8100 is another module's (see *Start the fake model*). |
| `ModelAPIError: LLM_BASE_URL, LLM_API_KEY, LLM_MODEL isn't set...` | There's no `.env` in `work/llm-training-basics/`: copy `.env.example` to `.env`. |
| `ModelAPIError: the model API answered 401: ...` | No key, or a wrong one: check `LLM_API_KEY` in the `.env` your run uses. |
| `ModelAPIError: the model API answered 402: ...` | The key's project has billing turned on but no credit. Make a key in a new project, on the free tier. |
| `ModelAPIError: the model API answered 429: ...` | A real model's free tier allows only so many requests a minute, and `train.py` already waited and tried again. Wait a minute (or until tomorrow, for a daily limit), then run it again. |
| `httpx.ConnectError: ... Connection refused` on port 11434 | In Task 5, with Ollama: Ollama isn't running on the machine your code runs on. Start it (`ollama serve` in another terminal), and in a Codespace, install it there (see Task 5). |
| `httpx.ReadTimeout: ...` | One request took longer than `train.py`'s 2 minutes. With Ollama on a slow computer or a free Codespace, a small model can take that long for 10 questions, most of all the first time, while it loads. Run it again; if it keeps timing out, use a hosted model. |
| `json.decoder.JSONDecodeError: ...` in `label_with_model` | The reply isn't plain JSON. Read it with `parse_json(reply)`, which also takes ` ```json ` fences. |

## Your project

You'll train the lesson finder in `work/llm-training-basics/train.py`. Your
folder has:

- `train.py`: the starter. At the top, the settings (`SEED`, `HIDDEN`,
  `EPOCHS`, `BATCH_SIZE`, `LR`, `WEIGHT_DECAY`, `VAL_SHARE`, `DROPOUT`,
  `PATIENCE`, `LABEL_BATCH`). `SEED` must stay 0 and `VAL_SHARE` 0.2:
  changing either one fails every task's checks. Then the functions you
  write; then, ready-made, the model API code for Task 5 and the code that
  runs it all and prints the tables in this lesson.
- `new_questions.jsonl`: 20 questions with no lesson yet, for Task 5.
- `.env.example`: the fake model's settings (see *Your .env file*).

The data is `data/finetune-questions.jsonl`, at the top of the course folder.
Don't change it: the held-out questions in it are the course's fixed test set.

**Before you start: the last required task needs a real model.** Tasks 1 to 4
run only on your computer, but Task 5 has a real model label questions, and
the module isn't complete without it. For that you need either a free API key
(Google Gemini or OpenRouter: a sign-up in the browser, no card) or Ollama,
which runs a small model on the machine your code runs on, with no key (a
download of about 2 GB). Task 5 walks you through both.

You started the module at the top of this lesson. (If not, run
`uv run course start llm-training-basics` now.)

**First, the quiz.** Answer the questions in
`work/llm-training-basics/quiz.yaml`, then check it:

```bash
uv run course check llm-training-basics
```

The project is only graded once the quiz passes. Wrong answers come with a link
to the section to re-read.

**How every task works.** Each function you write has `raise
NotImplementedError` ("not written yet") inside. Keep the `def` lines as they
are. After each task, **save** the file, **try** your code (see *Try your
function*), then **check**:

```bash
uv run course check llm-training-basics
```

Some checks read your last commit (your `.gitignore`, `loss_log.json`,
`results.json` and `live_run.json`), so when a task says to commit, commit
first, then check.

The checks train small models of their own with your code, so a check takes a
minute or two. Each task gets a ✓ when its checks pass. The checker points at
the next unfinished task and explains what's wrong.

**About the numbers.** Every number in this lesson came from running the
course's own solution on an Apple M1 Mac (8 cores). Yours should match to
about two decimal places; another computer can differ by a few hundredths, or
stop early an epoch or two apart (see *Seeds and reproducibility*). Timings
depend on the computer, and on what else it's doing: the runs printed here
took 4 to 9 seconds of training while other programs kept that Mac busy, and
the course's test runs found a free 2-core Codespace about 3 times slower than
a Mac. Anything under a minute is fine.

### Task 1: Tensors

Turn questions into tensors, and compute a linear layer by hand. Read
*Tensors*, *A bag of words* and *A linear layer by hand* first. Write four
functions:

1. **`build_vocab(rows)`**: a dict, `{word: number}`, for every word in the
   rows' questions. Collect the words with `words(row["question"])` into a
   set, then number them in sorted order, from 0:
   `{word: number for number, word in enumerate(sorted(found))}`.
2. **`bag_of_words(texts, vocab)`**: a float32 tensor of shape
   `(len(texts), len(vocab))`. Start from `torch.zeros(len(texts), len(vocab))`,
   then for each text's words that are in the vocabulary, add 1 at
   `[i, vocab[word]]`. A word used twice counts 2.
3. **`encode_labels(rows)`**: `torch.tensor` of `LABELS.index(row["lesson"])`
   for each row. Whole numbers make an `int64` tensor on their own.
4. **`linear_by_hand(x, weight, bias)`**: `x @ weight.T + bias`. Write it with
   `@`, not `nn.Linear` or `nn.functional.linear`: that's the point.

Try them with the examples in *A bag of words* and *A linear layer by hand*.

Then make your `.env` (see *Your .env file*): the checks for this task also
make sure Git doesn't track a `.env` file. Commit, and check:

```bash
git add work/llm-training-basics
git commit -m "llm-training-basics: tensors"
uv run course check llm-training-basics
git push
```

### Task 2: A training loop

Train the model. Read *A model in PyTorch* to *Model files stay out of Git*
first.

1. **The `.gitignore`.** Make `work/llm-training-basics/.gitignore` with the
   lines in *Model files stay out of Git*, before anything writes a model
   file.
2. **`LessonFinder`**: in `__init__`, after `super().__init__()`,
   `self.hidden = nn.Linear(vocab_size, hidden)` and
   `self.output = nn.Linear(hidden, len(LABELS))`. In `forward`, the hidden
   layer, then `torch.relu`, then the output layer. Use the parameter
   `hidden`, not `HIDDEN`. No softmax at the end (see *Loss: how wrong is
   it*).
3. **`make_optimizer(model, lr, weight_decay)`**:
   `torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=weight_decay)`.
4. **`train_epoch(model, optimizer, x, y, batch_size)`**: one epoch, as in
   *The training loop*, with `nn.CrossEntropyLoss()`. Give back the average
   loss over the epoch's questions, as a plain number.
5. **`fit(model, optimizer, train, val, epochs, batch_size, patience,
   seed)`**: start with `torch.manual_seed(seed)`. `x, y = train`. Then for
   each epoch from 1 to `epochs`, run `train_epoch` and append
   `{"epoch": epoch, "train_loss": loss}` to a list, the history, which you
   give back. Ignore `val` and `patience` for now: Tasks 3 and 4 use them.

Then train it:

```bash
uv run python work/llm-training-basics/train.py
```

#### What Task 2 prints

```
$ uv run python work/llm-training-basics/train.py
348 training questions (87 more are held out, untouched until Task 4's --final)
Vocabulary: 737 words, from the 348 questions it trains on
x: (348, 737) torch.float32, y: (348,) torch.int64
Model: 737 words -> 64 hidden -> 8 lessons, 47,752 weights. Trained 30 epochs in 8.9 seconds.

epoch  train loss   0                            2.1
    1        2.08   |                             t|
    2        2.03   |                            t |
    4        1.90   |                          t   |
    6        1.66   |                       t      |
    8        1.34   |                   t          |
   10        1.00   |              t               |
   12        0.71   |          t                   |
   14        0.51   |       t                      |
   16        0.37   |     t                        |
   18        0.28   |    t                         |
   20        0.22   |   t                          |
   22        0.17   |  t                           |
   24        0.14   |  t                           |
   26        0.12   |  t                           |
   28        0.10   | t                            |
   30        0.08   | t                            |
(t = training loss)
Saved the loss for every epoch to work/llm-training-basics/loss_log.json
```

The first epoch's loss is 2.08, a random guess among 8 (see *Loss: how wrong
is it*). It falls slowly at first, fast around epochs 6 to 14, then levels out
near 0. Run it again: the same numbers, thanks to the seed. Try
`--lr 0.01` or `--lr 0.0001` and watch the curve change, then run it once more
with no options, so `loss_log.json` is from the starter's settings.

The loss is low, but this is the training questions' loss, the ones the model
learned from. Is it any good on new questions? Task 3 finds out.

Check that Git ignores model files (see *Model files stay out of Git*), then
commit, `loss_log.json` included, and check. The checks read your last commit,
so commit first:

```bash
git check-ignore -v work/llm-training-basics/checkpoints/lesson_finder.pt
git add work/llm-training-basics
git commit -m "llm-training-basics: a training loop"
uv run course check llm-training-basics
git push
```

### Task 3: A validation split and loss curves

Keep some questions out of training, and watch both curves. Read *Train,
validation and test* and *Loss curves* first.

1. **`stratified_split(rows, val_share, seed)`**: make **one**
   `rng = random.Random(seed)`. For each lesson in `LABELS`, take that lesson's
   rows, `rng.shuffle` them, and put the first `round(len(mine) * val_share)`
   in validation and the rest in training. Give back `train, val`. Don't
   change `rows` itself.
2. **`evaluate(model, x, y)`**: `model.eval()`, then inside
   `with torch.no_grad():`, the scores, the cross-entropy loss, and the
   accuracy, `(scores.argmax(dim=1) == y).float().mean()`. Give back
   `(loss, accuracy)` as plain numbers.
3. **`fit`, with `val`**: when `val` isn't `None`, each epoch's dict also gets
   `"train_acc"` (evaluate on the training data), and `"val_loss"` and
   `"val_acc"` (evaluate on `val`). After `train_epoch`, so they measure the
   weights as they are at the end of the epoch.

`train.py` now splits the training questions, and draws both curves.

#### What Task 3 prints

```
$ uv run python work/llm-training-basics/train.py
348 training questions (87 more are held out, untouched until Task 4's --final)
Vocabulary: 664 words, from the 279 questions it trains on
x: (279, 664) torch.float32, y: (279,) torch.int64
Validation: 69 questions, kept out of training
Model: 664 words -> 64 hidden -> 8 lessons, 43,080 weights. Trained 30 epochs in 6.8 seconds.

epoch  train loss  val loss  train acc  val acc   0                            2.1
    1        2.08      2.07       0.15     0.12   |                             *|
    2        2.03      2.05       0.22     0.14   |                            tv|
    4        1.93      1.99       0.59     0.33   |                           tv |
    6        1.75      1.89       0.84     0.51   |                        t v   |
    8        1.50      1.75       0.95     0.58   |                     t  v     |
   10        1.20      1.59       0.96     0.58   |                 t    v       |
   12        0.92      1.45       0.99     0.62   |             t      v         |
   14        0.69      1.33       0.99     0.64   |          t        v          |
   16        0.51      1.24       0.99     0.62   |       t         v            |
   18        0.39      1.17       0.99     0.62   |     t          v             |
   20        0.30      1.13       0.99     0.62   |    t           v             |
   22        0.24      1.10       0.99     0.65   |   t           v              |
   24        0.19      1.07       1.00     0.65   |   t           v              |
   26        0.16      1.05       1.00     0.65   |  t            v              |
   28        0.13      1.04       1.00     0.67   |  t            v              |
   30        0.11      1.03       1.00     0.70   |  t           v               |  <- lowest val loss
(t = training loss, v = validation loss, * = both)
Saved the loss for every epoch to work/llm-training-basics/loss_log.json
```

Now you can see the gap. By epoch 12 the model gets 99% of its training
questions right, but only 62% of the validation questions. The training loss
falls to 0.11; the validation loss only to 1.03, and it's flattening: the
model is learning less and less that helps on new questions. Training
accuracy is a poor guide to how good a model is; validation is the one to
watch.

Then see what too big a model does (see *Seeing it overfit*):

```bash
uv run python work/llm-training-basics/train.py --hidden 256 --epochs 100
```

and run `train.py` once more with no options, so the committed
`loss_log.json` is from the starter's settings. Commit the new
`loss_log.json`, then check. The checks read your last commit, so commit first:

```bash
git add work/llm-training-basics
git commit -m "llm-training-basics: a validation split and loss curves"
uv run course check llm-training-basics
git push
```

### Task 4: Spot and fix overfitting

Stop at the best epoch, add a regulariser, and score held-out once. Read
*Underfitting and overfitting*, *Early stopping* and *Regularisation: dropout
and weight decay* first.

1. **Dropout in `LessonFinder`**: in `__init__`,
   `self.dropout = nn.Dropout(dropout)` (the parameter); in `forward`, apply
   it to the hidden layer's output, after the ReLU and before the output
   layer.
2. **Early stopping in `fit`**: when `patience` isn't `None` (and there's a
   `val`), follow the steps in *Early stopping*: keep the best validation
   loss, `copy.deepcopy(model.state_dict())` at each new best, count the epochs
   without one, `break` at `patience`, and `model.load_state_dict(...)` with
   the best weights after the loop. With `patience=None`, train every epoch,
   as before.
3. **The settings** at the top of `train.py`: `PATIENCE = 5`, `EPOCHS = 100`
   (the limit; early stopping decides), and one regulariser: `DROPOUT = 0.5`
   (or `WEIGHT_DECAY = 0.01`).

Try it with `train.py`, and change the settings if you like (`HIDDEN`,
`EPOCHS`, `BATCH_SIZE`, `LR`, `WEIGHT_DECAY`, `DROPOUT`, `PATIENCE`): this is
what the validation set is for. Leave `SEED = 0` and `VAL_SHARE = 0.2` as they
are: the checks need that exact validation set, so changing either one fails
every task's checks. When you're happy with them, score the held-out
questions, **once**:

```bash
uv run python work/llm-training-basics/train.py --final
```

#### What --final prints

```
$ uv run python work/llm-training-basics/train.py --final
348 training questions (87 more are held out, untouched until Task 4's --final)
Vocabulary: 664 words, from the 279 questions it trains on
x: (279, 664) torch.float32, y: (279,) torch.int64
Validation: 69 questions, kept out of training
Model: 664 words -> 64 hidden -> 8 lessons, 43,080 weights. Trained 57 epochs in 5.4 seconds.

epoch  train loss  val loss  train acc  val acc   0                            2.1
    1        2.08      2.07       0.14     0.12   |                             *|
    3        2.03      2.05       0.25     0.14   |                            tv|
    6        1.89      1.97       0.70     0.42   |                          t v |
    9        1.67      1.84       0.88     0.55   |                       t  v   |
   12        1.37      1.66       0.95     0.61   |                   t   v      |
   15        1.07      1.49       0.98     0.62   |               t     v        |
   18        0.78      1.35       0.99     0.62   |           t       v          |
   21        0.60      1.24       0.99     0.62   |        t        v            |
   24        0.51      1.17       0.99     0.64   |       t        v             |
   27        0.37      1.11       0.99     0.64   |     t         v              |
   30        0.32      1.07       0.99     0.62   |    t          v              |
   33        0.27      1.05       0.99     0.65   |    t          v              |
   36        0.25      1.03       1.00     0.65   |   t          v               |
   39        0.19      1.01       1.00     0.65   |   t          v               |
   42        0.17      1.01       1.00     0.65   |  t           v               |
   45        0.15      1.00       1.00     0.67   |  t           v               |
   48        0.12      1.00       1.00     0.65   |  t           v               |
   51        0.11      1.00       1.00     0.68   |  t           v               |
   52        0.12      0.99       1.00     0.70   |  t           v               |  <- lowest val loss
   54        0.11      0.99       1.00     0.68   | t            v               |
   57        0.09      1.00       1.00     0.68   | t            v               |
(t = training loss, v = validation loss, * = both)
Saved the loss for every epoch to work/llm-training-basics/loss_log.json
Stopped early: the validation loss hadn't improved for 5 epochs. Kept the weights of epoch 52 (val loss 0.99).

Validation accuracy: 0.70 (69 questions)
Held-out accuracy:   0.57 (50 of 87 questions), scored once
Saved in work/llm-training-basics/results.json
```

With dropout, training learns more slowly (the training loss is 0.32 at epoch
30, against 0.11 without), and the validation loss gets a little lower, 0.99.
It stops at epoch 57, 5 epochs after the best, and keeps epoch 52's weights.

**What to notice**

- **Held-out is lower than validation**: 0.57 against 0.70. Part of it is
  luck: on 69 and 87 questions, a few questions either way is several
  hundredths. The standard error of 0.57 on 87 questions is
  √(0.57 × 0.43 / 87) ≈ 0.05 (see *Evals 1: test sets and metrics*). Part of
  it is that you chose the settings, and when to stop, by the validation set,
  so they fit it a little. The held-out number played no part in any choice,
  so it's the honest one. That's why it's scored once.
- **For scale**: guessing gets 0.12. In the course's test runs, a classifier on
  top of a small embedding model (MiniLM) reached 74% on held-out questions,
  because embeddings know that "undo" and "revert" are related, and a bag of
  words doesn't.
- **Don't run `--final` again for a better number.** It refuses while
  `results.json` exists. If you find a real bug in your code, delete
  `results.json`, fix it, and run `--final` once more, but changing settings
  until held-out looks good is choosing by the test set.

Commit `results.json` (the checks retrain with its settings and your code, and
expect about the same scores), check, and push:

```bash
git add work/llm-training-basics
git commit -m "llm-training-basics: early stopping, dropout, and the held-out score"
uv run course check llm-training-basics
git push
```

### Task 5: Run it on a real model

The last required task. A real model labels 20 new questions, you compare its
labels with your tiny model's guesses, and you train on them. Read *Labelling
data with a model*, *Start the fake model* and *Your .env file* first, and
start the fake model.

`new_questions.jsonl` has 20 questions with only an `id` (`n01` to `n20`) and
the question. Write four functions:

1. **`predict(model, vocab, texts)`**: `model.eval()`, then, with no
   gradients, the bag of words of the texts, the model's scores, and each
   row's `argmax`. `scores.argmax(dim=1).tolist()` turns that tensor into a
   list of plain numbers (`.item()` works only on one). Give back a list of
   lesson slugs: `LABELS[i]` for each.
2. **`label_with_model(questions, batch_size)`**: for each batch of
   `batch_size` questions (`questions[start:start + batch_size]`):
   - one line per question, `f"{q['id']}: {q['question']}"`, joined with
     `"\n"`;
   - the prompt, `LABEL_PROMPT.format(lessons=", ".join(LABELS), questions=lines)`;
   - one request,
     `chat([{"role": "user", "content": prompt}], response_format=LABEL_SCHEMA)`;
   - the reply read with `parse_json(reply)`: its `"labels"` list has
     `{"id": ..., "lesson": ...}` items. Keep one only if its id is in this
     batch and its lesson is in `LABELS`.

   Give back `{id: lesson}` for every label kept. 20 questions, 10 at a time:
   2 requests.
3. **`agreement(ours, theirs)`**: of the ids in both dicts, the share given the
   same lesson, as a float (0.0 if there are none).
4. **`add_labelled(rows, questions, labels)`**: a **new** list: `rows`, then,
   for each question with a label,
   `{"id": ..., "question": ..., "lesson": labels[id], "split": "train"}`.

Then run it on the fake model:

```bash
uv run python work/llm-training-basics/train.py --label
```

It trains your model (with your Task 4 settings), predicts the 20 questions,
asks the model for its labels, prints both, then trains again with the
model's labels added to the training questions, and compares the validation
accuracy before and after.

#### What --label prints

```
$ uv run python work/llm-training-basics/train.py --label
Asking the model to label 20 new questions, 10 at a time...

id   your tiny model   the model         question
n01  git-commits       git-commits       Before staging, how do I check which lines of a fi
n02  git-commits       git-commits       What makes a commit message good?
n03  git-conflicts     git-commits       How do I make Git stop showing my .tmp files as un  <- differ
n04  git-branches      git-branches      Git won't let me switch branches because of my unc
n05  git-branches      git-branches      I'm done with a feature branch that's already in m
n06  git-undo          git-undo          I ran git reset --hard and my last commit is gone.
n07  git-branches      git-undo          How do I copy a single commit from another branch   <- differ
n08  git-commits       git-commits       There's a spelling mistake in the message of the c
n09  git-conflicts     git-conflicts     After a merge, my file has a line of equals signs 
n10  git-conflicts     git-conflicts     I'm halfway through a merge with conflicts everywh
n11  git-conflicts     git-conflicts     Why can't Git combine two branches that edited the
n12  python-functions  python-functions  My function prints the right number but the variab
n13  python-testing    python-functions  How do I run the same code for every name in a lis  <- differ
n14  python-dicts      python-errors     How do I look up a key that might not be there wit  <- differ
n15  python-dicts      python-dicts      How can I count how often each word shows up in a 
n16  python-dicts      (no label)        How do I find the items that two collections have   <- differ
n17  python-errors     python-errors     How do I stop my program from crashing when someon
n18  python-errors     python-errors     I want some code to run whether or not my try bloc
n19  python-testing    python-testing    My function should refuse a negative price. How do
n20  python-testing    python-testing    I want to check my function against ten pairs of i

Labels the model gave: 19 of 20. Agreement with your tiny model: 0.79
Validation accuracy (69 questions): 0.70 before, 0.67 after training on 19 more questions
```

**What to notice**

- **Read the disagreements.** Open `new_questions.jsonl` and judge the five
  `<- differ` rows yourself. On three of them, the model is right and your
  tiny model is wrong: `n03` (`.gitignore` is in the commits lesson), `n07`
  (cherry-pick is in the undo lesson) and `n13` (a loop is in the functions
  lesson). The words misled it. On `n14` the fake model is wrong (a key that
  might be missing, with `.get()`, is the dicts lesson). And `n16`'s label
  was a lesson that doesn't exist, which your code dropped.
- **Agreement isn't accuracy.** On `n08` (fixing a commit message is in the
  undo lesson) both say `git-commits`: they agree, and both are wrong.
  Agreement only finds the questions worth reading.
- **Before and after: no real change.** 0.70 to 0.67 is 2 questions out of 69,
  within the noise of a set this small (see the standard error in *Evals 1:
  test sets and metrics*). 19 more questions, two of them mislabelled, on top
  of 279, were never going to move it much. Never conclude "the labels helped"
  or "hurt" from a difference this size.

Check that the code passes:

```bash
uv run course check llm-training-basics
```

The checks can't call a real model (they have no key, and a real model's
answers change every run), so the rest of this task is checked through a
**record**. `uv run course live llm-training-basics` runs `--label` on your
real model, through a small recorder on your computer, and writes
`work/llm-training-basics/live_run.json`. For each request it records the
status, the model, the tokens used, and the first 300 characters of the reply.
It never records your key, or the messages you sent. It makes **2 requests**
(20 questions, 10 at a time), within any free tier's limits, and `train.py`
waits and tries again when it hears 429.

1. **Get a free key.** Pick one:
   - **Google Gemini** (the default): go to
     [aistudio.google.com/apikey](https://aistudio.google.com/apikey), sign in
     with a Google account, and click **Create API key**. The free tier needs
     no card. If a request ever fails with 402, the key's project has billing
     turned on with no credit: make a key in a new project instead.
   - **OpenRouter**: sign up at [openrouter.ai](https://openrouter.ai), and
     make a key on the **Keys** page of your account settings. Use a free model
     (its id ends in `:free`).

   No key, or don't want one? Use Ollama: see the end of this task.
2. **Fill in `.env` at the top of the course folder**, next to
   `curriculum.toml` (not the one in `work/llm-training-basics/`: that one
   stays on the fake model). If you made it in an earlier module, it's already
   there. If not, make it by copying the example, and check that Git ignores it
   **before** your key goes in. In the course folder:

   ```bash
   cp work/llm-training-basics/.env.example .env
   git check-ignore -v .env
   ```

   ```
   .gitignore:21:.env	.env
   ```

   If it prints nothing, put the line `.env` back in the `.gitignore` at the
   top of the course folder, and run it again. Now open the new `.env` in the
   editor and replace everything in it (the comment lines and the three
   `LLM_` lines, which are the fake model's) with your provider's three lines,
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
   uv run course live llm-training-basics
   ```

   It runs `uv run python work/llm-training-basics/train.py --label`, shows
   what it printed, then a summary: how many requests, which model, how many
   tokens. Training runs twice on your computer, so it takes a little while.
4. **Compare it with the fake.** Which questions does the real model label
   differently from your tiny model? Read them: who's right? A good model
   should get most of the 20 right, but expect a few differences: some
   questions fall between two lessons (`n03`, `n04`, `n07`, `n08`, `n13`,
   `n16`), and the prompt gives the model only the lessons' names, not their
   text. (On 2026-12-20, `gemini-3.5-flash-lite` matched 18 of the 20; it put
   `n04` under `git-undo` and `n07` under `git-commits`.)
   Agreement and the "after" number will differ from the fake's.
5. **Commit your code and the record**, check, and push:

   ```bash
   git add work/llm-training-basics
   git commit -m "llm-training-basics: a real model labels questions"
   uv run course check llm-training-basics
   git push
   ```

   The check wants at least 2 answered requests (`"status": 200` in the
   record), from a real model, with lesson labels in the replies.

If the run stops with 429 even after the retries, the free tier's limit was
hit: wait a minute (or until tomorrow, for a daily limit) and run it again.
401 or 403 means the key is wrong. Any other status: read the message the
provider sent, which the run prints.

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
   - **Already running Ollama in Docker**, from *Open models: Hugging Face
     and Ollama*? That works too: start it (`docker compose up -d` in that
     project's folder), and run the next step's command inside it, with
     `docker compose exec ollama` in front.
2. Pull a small model: `ollama pull llama3.2:3b` (about 2.0 GB).
3. In the `.env` at the top of the course folder (make it and check Git
   ignores it as in step 2, if you haven't yet):

   ```
   LLM_BASE_URL=http://localhost:11434/v1
   LLM_API_KEY=ollama
   LLM_MODEL=llama3.2:3b
   ```

   Ollama ignores the key, but it can't be empty.
4. Run `uv run course live llm-training-basics`, and carry on from step 4
   above. A 3B model labels less reliably than a hosted one: count its
   mistakes, it's the label noise this task is about. If the run says
   `Connection refused` on port 11434, Ollama isn't running on this machine:
   go back to step 1.

### Task 6: Save and reload a checkpoint

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page. Read *Checkpoints* first.

1. **`save_checkpoint(path, model, optimizer, epoch, vocab)`**: make the
   folder (`Path(path).parent.mkdir(parents=True, exist_ok=True)`), then
   `torch.save` a dict with `"model": model.state_dict()`,
   `"optimizer": optimizer.state_dict()`, `"epoch"` and `"vocab"`.
2. **`load_checkpoint(path, hidden, dropout)`**:
   `torch.load(path, weights_only=True)`; a new
   `LessonFinder(len(vocab), hidden, dropout)` with the saved weights loaded
   in (`model.load_state_dict(checkpoint["model"])`); a new optimiser,
   `optimizer = make_optimizer(model)` (its defaults are fine: the saved state
   brings the rest), with its saved state loaded in
   (`optimizer.load_state_dict(checkpoint["optimizer"])`). Give back
   `(model, optimizer, epoch, vocab)`.

Then:

```bash
uv run python work/llm-training-basics/train.py --save
```

It trains, saves, loads the checkpoint back into a fresh model, and compares
the two models' predictions for the 20 new questions. The end of what it
prints:

```
Saved a checkpoint after epoch 57 to work/llm-training-basics/checkpoints/lesson_finder.pt (522 KB).
Loaded it back: the same predictions for the 20 new questions: True
```

The weights are epoch 52's (early stopping put them back); 57 is where
training stopped. 522 KB for 43,080 weights, 4 bytes each in float32, and
AdamW's two running averages for each, plus the vocabulary. Check that Git
ignores it (`git status` shouldn't list it), then commit and check:

```bash
git status
git add work/llm-training-basics
git commit -m "llm-training-basics: save and reload a checkpoint"
uv run course check llm-training-basics
git push
```

## What you built

![Later in the hut the little tree stands neat and well shaped on the table and bends a twig toward the explorer, holding out one softly glowing fan-shaped leaf; the explorer holds up beside it a scroll from a basket sent over from the library tower, with a star-shaped leaf tied on by a blue cord. Further along the table a bundle of scrolls lies with its cord untied, and a cutting of the tree stands in a jar on the windowsill, with the tower far off in the window: a model you trained yourself, scored once on questions it had never seen, and set beside a bigger model's labels.](images/what-you-built.webp)

A lesson finder trained from random weights, on your own computer. The little
tree is `LessonFinder`: each twig is one of its weights, about 43,000 with the
starter's settings, and they started out pointing every which way. The scrolls
are the questions and the leaf tied to each is its label, as in *Evals 1: test
sets and metrics*; here the kind of leaf says which of the eight lessons.
`build_vocab`, `bag_of_words` and `encode_labels` turned scrolls and leaves
into tensors, and `train_epoch` is the pliers from the first picture: a batch
of scrolls, a small bend to every twig, and on to the next batch.
`stratified_split` kept 69 scrolls out of the practising, and `evaluate` on
those is how you saw the tree begin to learn its practice scrolls by heart,
and how early stopping in `fit` knew when to put the pliers down. The bundle
with its cord untied is the 87 held-out questions, opened once by `--final`.
The basket from the tower is Task 5: 20 new scrolls whose leaves a real model
tied on with blue cord, through `label_with_model`. The two leaves side by
side, the tree's glowing one and the tower's, are `agreement`. And if you did
Task 6, the cutting in the jar is your checkpoint: `load_checkpoint` grows
the same tree from it.

**Something to think about:** your tree can only ever hold out one of its
eight kinds of leaf. Next year the course adds a ninth lesson, and learners
start asking about it, in words your vocabulary has never seen. Every one of
those questions will still get one of the eight leaves, and some of them a
bright one. Nothing in `train.py` will tell you. How would you find out, when
nobody is labelling the new questions, and what would you change so the
lesson finder could say "none of mine"?
