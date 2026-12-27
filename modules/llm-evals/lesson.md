# Evals 1: test sets and metrics

In *Retrieval-augmented generation* you built a **course Q&A bot**: it finds the
chunks of the course's lessons that are closest to a question, and a model
answers from them, citing the chunks it used. You tried it on a few questions,
and it looked fine. But "it looked fine on the questions I tried" isn't a
measurement. Change the prompt, the chunk size or the model, and some answers
get better while others quietly get worse. You'd never know which.

An **eval** (short for evaluation) is how you find out. In this module you'll
build one for the bot, and grade it:

```
$ uv run python work/llm-evals/evals.py
The dev set: 15 of 30 questions

Retrieval: 13 questions with a lesson
  recall@1                0.31 ± 0.13
  recall@3                0.69 ± 0.13
  recall@5                0.85 ± 0.10
  MRR                     0.51
  not in the top 5: q15, q07

Answers: 15 questions
  says the key phrase     0.85 ± 0.10  (11 of 13; wrong: q11, q16)
  cites the right lesson  0.85 ± 0.10  (11 of 13; wrong: q11, q26)
  answers when it should  0.92 ± 0.07  (12 of 13; wrong: q11)
  refuses when it should  0.50 ± 0.35  (1 of 2; wrong: q13)
```

By the end, you'll know what every line means, why each number has a `±`, and
why `0.85 ± 0.10` on 13 questions is a rough number, not a precise one.

Everything runs on your own computer. The bot's search runs a small embedding
model on your computer (the one from *Embeddings and search*), and the answers
come from the course's **fake model**: a small server that answers like a
real model API, with replies recorded in advance. In the last required task,
you run the same eval on a real model: you'll need a free key of your own, or
Ollama, which runs a small model with no key (see Task 6).

This module builds on *Prompt engineering* (an eval set, accuracy, misses, and
never testing on your examples) and *Retrieval-augmented generation* (the bot
you'll grade). Start the module now, so your files are ready while you read:

```bash
uv run course start llm-evals
```

If this is your first retrieval module on this computer (or Codespace), it
installs PyTorch first, which takes a few minutes. Then fetch the embedding
model once (about 130 MB; it does nothing if you already have it):

```bash
uv run course models
```

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt. The lines under
  it are what Python shows back. Lines starting with `...` are the rest of a
  block: press Enter on an empty `...` line to run the block.
- Commands like `uv ...` or `cp ...` with no `>>>` in front: type them in the
  **terminal**. If you see `>>>`, type `exit()` first.
- Other code blocks: Python code for a file.

## What an eval is

An eval has three parts:

1. **A test set**: questions, each with a **label** that says what a right
   result looks like. Like the tests you wrote in *Testing with pytest*, but
   a model's answer is rarely exactly right or exactly wrong, so the labels
   say what to look for.
2. **Metrics**: numbers computed from the bot's results and the labels, like
   "the share of questions whose answer names the right command".
3. **How much to trust each number**: a small test set gives a rough number.
   You'll measure how rough.

![A small explorer holds a question scroll with a golden leaf tied to it beside the few books the owl has just fetched, where a matching leaf peeks from exactly one book, and a bowl of amber and dark beads keeps count while the storyteller waits his turn: an eval asks questions whose right answers you marked beforehand, and counts how often the bot finds them.](images/a-leaf-in-the-right-book.webp)

A RAG bot can fail in two places, and they need different fixes:

- **Retrieval**: the search never found the chunk with the answer. No prompt
  can fix that: the model never saw the answer.
- **Generation**: the chunk was there, and the model still answered badly,
  or made something up.

So you'll measure them separately: **retrieval metrics** first, then
**answer metrics**. When a number is bad, the other one tells you where to
look.

## Start the fake model

The fake model needs a terminal of its own, because it keeps running, waiting
for requests, until you stop it.

1. Open a **second terminal**: click the `+` in the terminal panel.
2. In it, in the course folder, run:

   ```bash
   uv run course fake-llm llm-evals
   ```

   You'll see:

   ```
   Fake model server for llm-evals, with course-model
     OpenAI-compatible base URL: http://127.0.0.1:8100/v1
     Anthropic-style messages:   http://127.0.0.1:8100/v1/messages
     Any key that isn't empty works, for example course-test-key. It never calls a real model.
   Ready: http://127.0.0.1:8100/v1  (press Ctrl+C to stop it)
   ```

3. Leave it running, and go back to your **first** terminal for everything
   else.

It has a recorded answer for each of the 30 questions in your test set. Some
of the answers are wrong on purpose: an eval that never finds a problem can't
show you what finding one looks like. Any other question gets "I don't know".
For each request it prints a line, like
`POST /v1/chat/completions -> 200  (rule 'q28-revert')`: the rule is the
recorded answer it chose.

To stop it, click in its terminal and press **Ctrl+C**.

If it says `Port 8100 is already in use`, a fake model is already running in
another terminal, maybe one you started for an earlier module. The message
says which module it serves, and so does the first line in that terminal:

- **`llm-evals`**: it's this module's. Use that one.
- **Another module** (like `llm-tool-calling`): its recorded replies are for
  that module, so every answer here would come back wrong. Click in its
  terminal, press **Ctrl+C**, and run the command above again.
- If you can't find it, run this one on another port:
  `uv run course fake-llm llm-evals --port 8101`. Then use `8101` in place of
  `8100` in `LLM_BASE_URL` in `work/llm-evals/.env`.

## Your .env file

The bot reads three settings: where the model API is, your key, and which
model to ask. They live in a file called `.env`, not in the code, so the same
code can talk to the fake model now and a real one later. Copy the example,
in the course folder:

```bash
cp work/llm-evals/.env.example work/llm-evals/.env
```

```
LLM_BASE_URL=http://127.0.0.1:8100/v1
LLM_API_KEY=course-test-key
LLM_MODEL=course-model
```

`course-test-key` only works with the fake model, so it's no secret. A real key
is, and it goes in a `.env` file too. So a `.env` file must **never** be
committed. The `.gitignore` at the top of the course folder has a line `.env`,
which covers a `.env` in any folder. Check that Git ignores yours:

```bash
git check-ignore -v work/llm-evals/.env
```

```
.gitignore:21:.env	work/llm-evals/.env
```

The line names the rule that ignores the file. If the command prints nothing,
put a line `.env` back in the `.gitignore` at the top of the course folder. The
checks fail if Git tracks a `.env` file.

In Task 6 you'll put a real model's settings in a second `.env`, at the top of
the course folder. The bot reads the one in `work/llm-evals/` first, and a
setting it already has is never replaced, so trying your code keeps using the
fake model. `uv run course live` sets the real ones itself, before your code
starts. So:

| When you run | It talks to | Settings from |
|---|---|---|
| `evals.py` or `bot.py`, or the `>>>` prompt | the fake model | `work/llm-evals/.env` |
| `uv run course live llm-evals` (Task 6) | your real model | the `.env` at the top of the course folder |
| `uv run course check llm-evals` | the checks' own fake model | neither: the checks set their own |

A real key only ever goes in the top one.

## The bot you're grading

`work/llm-evals/bot.py` is the Q&A bot, ready-made. You don't change it in
this module: you grade it. With the fake model running, ask it something:

```bash
uv run python work/llm-evals/bot.py "How do I undo a commit I already pushed?"
```

```
Use `git revert <hash>`: it adds a new commit that reverses the old one, so you don't rewrite history others already have [git-undo#8].
Sources: git-undo#8
```

The first run takes about 20 seconds: most of it is loading the embedding
model and embedding the 256 chunks of the eight lessons. Inside one program,
that happens once. You may see a warning about **unauthenticated requests** to
the HF Hub, saying to set a `HF_TOKEN`. Ignore it: this model is public, so no
token is needed.

The bot knows these eight lessons of the course, and nothing else:

| Slug | Lesson |
|---|---|
| `git-commits` | Commits and history |
| `git-branches` | Branches |
| `git-undo` | Undo anything: reflog and cherry-pick |
| `git-conflicts` | Merge conflicts |
| `python-functions` | Your first Python functions |
| `python-dicts` | Dictionaries and sets |
| `python-errors` | Errors and exceptions |
| `python-testing` | Testing with pytest |

Other lessons of the course, like *Databases and SQL*, aren't in its index: for
the bot, a question only they answer has no lesson.

Three of its functions are all you'll use:

- `search(question, k)`: the `k` chunks most like the question, best first.
  Each is a chunk dictionary (`"id"`, `"lesson"`, `"title"`, `"track"`,
  `"text"`) with its `"score"`, the cosine similarity, added.
- `ask(question)`: the whole bot. It searches (`TOP_K = 5` chunks), sends them
  to the model with the question, and gives back a dictionary:
  `"answer"` (the text), `"sources"` (the ids of the chunks the answer cited,
  only those it was really given) and `"chunks"` (what the search found).
- `chat(messages)`: one request to the model, used by `ask`. A request the
  API refuses with 429 (too many requests) is sent again after a wait.

A chunk's id is `"<lesson>#<n>"`: `git-undo#8` is chunk 8 of the `git-undo`
lesson, counting from 0. Try a search at the prompt. Open it with the bot
loaded (`-i` runs the file, then stays at the `>>>` prompt):

```bash
uv run python -i work/llm-evals/bot.py
```

```python
>>> show(search("How do I undo a commit I already pushed?"))
1. 0.82 git-undo#8           | You want to… | Command |
2. 0.80 git-undo#9           Rule of thumb: never rewrite history (amend, reset) on commi
3. 0.78 git-undo#11          ```bash
4. 0.78 git-commits#25       If `git commit` says "nothing to commit", your answers went 
5. 0.77 git-undo#17          1. Go back into the practice repo and cherry-pick the lost c
```

`show()` prints one line per chunk: its rank, its score (rounded to 2 places:
the last digits can differ a little between computers), its id, and the start
of its text. Type `exit()` to leave.

## A test set from real questions

A test set is only as good as its questions. The best ones are **real**:
questions people actually asked, copied from a support inbox, a forum, a chat
log, or your own use of the bot. Questions you write yourself while reading the
lesson tend to reuse the lesson's own words, and then search finds them easily,
so the bot looks better than it is. Real people write "How do I cancel a merge
that went wrong?", not "How do I use git merge --abort?".

A good test set also has variety: short and long questions, every lesson, easy
and hard ones, and questions the bot should **not** answer.

Yours is `work/llm-evals/test_set.jsonl`: 30 questions in the style learners
ask, one JSON object per line (JSON Lines, as in *Prompt engineering*):

```
{"id": "q11", "question": "Where can I put my unfinished changes before switching branches?", "lesson": "git-branches", "phrase": "saves them in a hidden shelf", "must_say": "git stash"}
```

- `"id"`: a name for the case, so results can say which questions failed.
- `"question"`: exactly as it was asked. Never tidy a question up: the
  untidy ones are the test.
- `"lesson"`: the lesson that answers it (a slug, the part of a chunk id
  before `#`).
- `"phrase"`: a few words copied from the chunk that answers it.
- `"must_say"`: words a right answer must contain.

26 are labelled already. The last four, `q27` to `q30`, have `"?"` instead:
labelling them is Task 1.

30 questions is a small test set. It finds big problems, and it's enough to
learn with. Real teams start like this and keep adding: every bad answer a
user reports becomes a new case.

### Labels that survive re-chunking

Why not label a question with the id of the chunk that answers it, like
`git-branches#5`? Because chunks change. In *Retrieval tuning* you'll cut the
lessons into chunks of other sizes, and then `git-branches#5` is a different
piece of text. A label that names a chunk id breaks the day you re-chunk.

So a label names the **lesson** and a **phrase**. A chunk is **relevant** to a
question when it comes from that lesson **and** its text contains the phrase,
word for word. Re-chunk the lesson any way you like, and the phrase is still in
some chunk.

A good phrase:

- is **3 to 10 words** long: one word, like `stash`, is in too many chunks;
- is copied **exactly**, with the same capitals, punctuation and backticks;
- sits **inside one line** of the lesson: the lessons' lines are wrapped, so a
  phrase across a line break has a newline in the middle, which is easy to get
  wrong and may be split between two chunks;
- comes from the sentence that **answers** the question, and is in **only**
  that chunk.

`"must_say"` is for the answer, not the search: the command or term a right
answer can't do without, like `git stash`. Keep it short, so that any right
answer contains it. For a "what does X do?" question, every answer repeats X,
right or wrong, so X proves nothing: take the word for what it does instead,
the one a wrong answer would leave out.

### Questions it shouldn't answer

`q05` asks "How do I deploy my app to Kubernetes?". None of the eight lessons
covers that. A good bot says "I don't know". A bad one makes something up,
and a made-up answer, delivered confidently, is worse than none.

So the test set has questions like that, and their labels say so with JSON's
`null` (Python's `None`), with no quotes:

```
{"id": "q05", "question": "How do I deploy my app to Kubernetes?", "lesson": null, "phrase": null, "must_say": null}
```

`json.loads` turns `null` into `None`, so in your code `case["lesson"] is None`
means "no lesson answers this".

### Labelling a question

Here's how `q11` was labelled. At the bot's prompt
(`uv run python -i work/llm-evals/bot.py`), search for the question and read
what comes back:

```python
>>> results = search("Where can I put my unfinished changes before switching branches?")
>>> show(results)
1. 0.80 git-branches#4       - **"nothing to commit, working tree clean"**: safe to switc
2. 0.79 git-branches#14      ```
3. 0.79 git-branches#1       Make a new branch called `add-about` while you're at `C`, an
4. 0.78 git-branches#3       You'll see older commands online that do the same jobs:
5. 0.77 git-branches#5       `git stash` takes your uncommitted changes, saves them in a 
>>> print(results[4]["text"][:144])
`git stash` takes your uncommitted changes, saves them in a hidden shelf (the
**stash**) and gives you a clean folder again. You can then switch
```

Chunk 5 of `git-branches` answers it (`results[4]`: lists count from 0). So
`"lesson": "git-branches"`. The phrase comes from the sentence that answers,
inside one line: `saves them in a hidden shelf`. Check that only this chunk
has it. `index()` gives back every chunk and its vector:

```python
>>> chunks, vectors = index()
>>> [chunk["id"] for chunk in chunks if "saves them in a hidden shelf" in chunk["text"]]
['git-branches#5']
>>> [chunk["id"] for chunk in chunks if "git stash" in chunk["text"]]
['git-branches#4', 'git-branches#5', 'git-branches#6']
```

One chunk: a good phrase. `git stash` is in three, so it would make a poor
phrase, but it's the right `"must_say"`: any right answer names the command.

Notice that the search put the answer **fifth**. That's what the eval will
measure. Don't choose the phrase to make search look good: choose the chunk
that really answers, wherever search put it, or wherever it is in the lesson
if search missed it. (If the answer isn't in the top 10, search with a bigger
`k`, like `search(question, 30)`.)

## Dev and held-out sets

You'll use your eval to improve the bot: try a change, measure, keep it if the
numbers go up. Do that many times on the same 30 questions, and the bot gets
tuned to **those** questions. Its score goes up, and you can't tell whether it
got better at questions in general, or only at these. It's the problem from
*Prompt engineering*: a few-shot example from the eval set makes the score
meaningless.

The fix is to split the test set in two, before you start:

- the **dev set** (development set): you look at it as often as you like, read
  its misses, and tune against it;
- the **held-out set** (also called the test set, confusingly): kept aside.
  You measure on it **once**, at the end, to learn how the finished bot does on
  questions it was never tuned for.

Split at random, so both halves get a fair mix of lessons and of questions it
shouldn't answer. And split with a fixed **seed**, so the split is the same
every time you run it:

```python
>>> import random
>>> letters = ["a", "b", "c", "d", "e", "f"]
>>> shuffled = list(letters)
>>> random.Random(42).shuffle(shuffled)
>>> shuffled
['d', 'b', 'c', 'e', 'a', 'f']
>>> shuffled[:3], shuffled[3:]
(['d', 'b', 'c'], ['e', 'a', 'f'])
```

- `random.Random(42)` makes a random number generator of your own, started from
  the seed 42. The same seed gives the same "random" order every time, on any
  computer with the same Python version. (Python's documentation promises that
  a seed always gives the same `random()` numbers, but not that `shuffle()`
  will never change, so a new Python version could, in principle, shuffle
  differently.)
- `.shuffle(...)` shuffles a list **in place**: it changes that list and gives
  back `None`. So shuffle a copy, `list(letters)`, and the caller's list stays as
  it was.
- Plain `random.shuffle(...)` uses Python's shared generator, which starts
  differently every run: a new split every time.

Your test set is split half and half: 15 dev, 15 held-out. Both halves need
enough questions for their numbers to mean something (see *The noise of a
small set*). Many teams keep the held-out set the bigger one, because its one
number is the one they report.

**When the test set grows.** A seeded shuffle is the same only while the list
is the same. `split()` shuffles the whole list and cuts it in the middle, so
add a 31st question to the file and the order comes out different: 3
held-out questions (`q25`, `q28` and `q29`) move into the dev set, and 3 dev
questions move out. The dev questions you tuned on are now held out, and the
held-out set no longer measures questions the bot was never tuned for. In this
module the file stays at 30, so your split never moves. For a test set that
keeps growing, teams give each question its half once and for all, from its id
alone. One way is a **hash**: a function that turns a text into a number,
always the same number for the same text:

```python
>>> import hashlib
>>> def half(case_id):
...     return hashlib.sha256(case_id.encode()).digest()[0] % 2
...
>>> [half(case_id) for case_id in ["q01", "q02", "q03", "q04", "q05", "q06"]]
[0, 1, 1, 1, 0, 1]
```

`hashlib.sha256` is a standard hash, the same on every computer and Python
version. `.digest()[0]` is the first byte of its result, a number from 0 to
255, and `% 2` keeps 0 or 1: 0 for dev, 1 for held-out. Adding `q31` moves no
other question. The halves are only roughly equal: 12 of your 30 questions get
0. (Python's built-in `hash()` won't do: it changes every time Python starts.)
No task uses this: your `split()` stays as Task 2 has it, so that your numbers
match this lesson's.

### Look at the held-out set once

Every time you look at held-out results, you learn something about those
questions, and you'll be tempted to fix what you saw. Then they're no longer
held out. So:

- Don't run the eval on the held-out set while you're still changing the bot.
  `evals.py` grades the dev set; `--held-out` is for the very end.
  *Retrieval tuning* is where you'll use it: once, after all the tuning.
- Never change the seed. A new seed moves held-out questions into the dev set.
  So does a new question in a file you split by shuffling (see above).
- Never move a question from held-out to dev because it failed.

In this module you won't look at the held-out set at all.

## Retrieval metrics

For each dev question that has a lesson, search with `k = 10` and find the
**rank** of the first relevant chunk: 1 if it's the first result, 2 if it's
the second, and so on, or `None` if none of the 10 is relevant. Ranks count
from 1, because that's how people talk about them ("it came second"). In Python,
`enumerate(chunks, start=1)` counts that way.

Questions without a lesson have nothing to find, so they're left out of
retrieval metrics. (They come back in the answer metrics.)

### recall@k

**Recall** means: of the things you needed, how many did you get. Each of your
questions needs one fact, so for one question, **recall@k** ("recall at k") is
1 if a relevant chunk is in the top k results, and 0 if not. Over the test set,
recall@k is the average: the **share of questions whose relevant chunk is in
the top k**.

```python
>>> ranks = {"q01": 1, "q02": 3, "q03": None, "q04": 6}
```

- recall@1: only `q01` is found at rank 1: 1 of 4, `0.25`.
- recall@3: `q01` and `q02`: 2 of 4, `0.5`. Rank 3 counts: "in the top 3"
  means rank `<= 3`.
- recall@5: still `0.5`. `q04` is at 6, and `q03` wasn't found at all, but it
  still counts: divide by **all** the questions.

recall@5 is the one that matters most for your bot: `ask()` sends the top 5
chunks to the model, so recall@5 is the share of questions where the model got
to see the answer at all. (When a question needs several chunks, recall@k is
the share of them found in the top k. Some tools call the one-fact kind the
**hit rate**.)

### MRR

recall@5 treats rank 1 and rank 5 the same. **MRR** (mean reciprocal rank)
rewards putting the answer first: for each question, take `1 / rank` (1 for
rank 1, 0.5 for rank 2, 0.33 for rank 3...), or 0 if it wasn't found, and
average. For the `ranks` above:

```
(1/1 + 1/3 + 0 + 1/6) / 4 = 0.375
```

A question that wasn't found adds 0, but still counts when you divide.

## The noise of a small set

Your dev set has 13 questions with a lesson. One question is 1/13 of the
score: about **8 points**. If one answer slips from fifth place to sixth,
recall@5 moves by 0.08. So how much of a number is real?

### Standard error

Imagine asking 13 **other** questions of the same kind. The bot would get a
somewhat different score, just because the questions are different. The
**standard error** says how much the score typically moves from one set of
questions to another. For a share `p` (like recall@5) measured on `n`
questions:

```
standard error = math.sqrt(p * (1 - p) / n)
```

For recall@5 = 11/13 = 0.85, on 13 questions:
`math.sqrt(0.85 * 0.15 / 13)` is about **0.10**. That's the `± 0.10` in the
report. A rule of thumb: the bot's true recall@5, on questions like these,
is usually within **2 standard errors** of what you measured: somewhere
from about 0.65 to 1.0. That's a wide range, and it's honest.

- **More questions shrink it, slowly**: the standard error goes with
  1 / √n, so four times the questions only halves it. 52 questions would
  give about ±0.05.
- **At 0 or 1, the formula gives 0**: 13 of 13 doesn't mean the bot is
  perfect, only that 13 questions weren't enough to see it fail. On a small
  set, treat every number as rough.

![Beside a great stone basin of thousands of beads, mostly glowing amber with some dark ones mixed in, three small bowls scooped from it hold different mixes, one all amber, one with a couple of dark beads and one with several: a small test set is one handful, and another handful of questions would have given another score.](images/three-handfuls.webp)

Real eval reports give each number with its standard error, so a reader
knows how far to trust it: Anthropic's paper
[*Adding Error Bars to Evals*](https://arxiv.org/abs/2411.00640) (2024)
argues for exactly that.

### Counting flips

When you compare two versions of the bot **on the same questions**, the two
scores hide what really happened. Two versions can both score 0.69 while
answering different questions right. So count the questions that **flipped**:

- **fixed**: wrong before, right after;
- **broken**: right before, wrong after.

Only flipped questions can tell the versions apart. A few flips going both
ways (2 fixed, 1 broken) is what noise looks like: the change did nothing you
can see. For a change to be convincing, the flips should go one way, and there
should be enough of them. Think of each flip as a coin toss: a fair coin lands
the same way 6 times in a row only about once in 32 tries. So, as a rough rule,
**6 fixed and 0 broken** is the least that's convincing. 1 fixed and 0 broken
proves nothing.

With results as dictionaries of `True` and `False`, both versions' results for
the same ids:

```python
>>> before = {"q01": True, "q02": False, "q03": True}
>>> after = {"q01": True, "q02": True, "q03": False}
```

`q02` was fixed, and `q03` was broken. Same score (2 of 3), different
questions.

Real models flip answers between two runs of the **same** version too: run the
eval twice, and a question or two changes. Counting flips between two runs
shows you how big that is.

### Comparing two versions

The embedding model's own documentation (its model card on Hugging Face) says
a search may do better with an instruction in front of each question:
`Represent this sentence for searching relevant passages: `. It also says the
v1.5 models work well without one, and that the best way to decide is to
measure which "achieves better performance on your task". So measure it.
Version A is the bot's search as it is; version B puts `PREFIX` (in your
`evals.py`) in front of each question. In Task 4 you'll compare them on the
dev set:

```python
>>> recall_at_k(a, 3), recall_at_k(b, 3)
(0.6923076923076923, 0.6923076923076923)
>>> flips(found_a, found_b)
(['q17'], ['q12'])
```

The same recall@3, and one flip each way: version B found `q17`'s chunk in
the top 3, and lost `q12`'s. That's noise. At recall@1, B fixes one question
(`q06`) and breaks none: +0.08, smaller than one standard error. **No real
change**, and that's a valid result. So the bot keeps its search as it is: the
course's search uses no instruction, and a change has to earn its place by
beating the noise.

## Answer metrics

Retrieval metrics say whether the model got the right chunks. Answer metrics
say what it did with them. This module uses three **deterministic** checks:
plain Python string tests that give the same verdict every time.

| Metric | For | `True` when |
|---|---|---|
| `key_phrase` | questions with a lesson | the answer contains `must_say`, ignoring capitals |
| `cites_lesson` | questions with a lesson | one of `reply["sources"]` is a chunk of the case's lesson |
| `dont_know` | every question | the bot said "I don't know" exactly when it should: for a question with no lesson, it said it; for one with a lesson, it didn't |

- A source is a chunk id, `"git-undo#8"`. Its lesson is the part before `#`:
  `"git-undo#8".split("#")[0]` is `"git-undo"`.
- `reply["sources"]` holds only the chunks the answer cited, and the bot drops
  any id it didn't really give the model. `reply["chunks"]` is what search
  found: don't confuse the two.
- `dont_know` catches two different failures: giving up on a question that
  the chunks did answer (`q11` in the report at the top), and making up an
  answer to one that no lesson answers (`q13`). They cost different things: a
  bot that gives up too often is useless, and one that makes things up misleads
  people. So the report splits `dont_know` in two lines: **answers when it
  should**, over the questions with a lesson, and **refuses when it should**
  (says "I don't know"), over the ones without. One number for both would
  hide the second: a bot that never says "I don't know" would still get 13 of
  15 right.
- Your dev set has only **2** questions with no lesson (`q13` and `q23`), so
  "refuses when it should" is `0.50 ± 0.35`: one question is half the score.
  That number can't tell a good bot from a bad one (see *The noise of a small
  set*). To measure refusals for real, a test set needs many more questions
  that no lesson answers.

### Checks with strings, and what they miss

String checks are fast, free and repeatable, so they're where every eval
starts. But they're blunt:

- **They miss right answers in other words.** `q16`'s answer is right: "A
  merge commit is a new commit that joins the two branches". But
  `"must_say": "two parents"` isn't in it, so `key_phrase` says no. **Read the
  misses** before you trust a number: a miss can be the bot's mistake, or the
  label's.
- **They're fooled by small differences.** Real models often write a curly
  apostrophe, `I don’t know`, instead of `I don't know`. Replace it first:
  `answer.replace("’", "'")` (`’` is the curly one). Compare in
  lower case, with `.lower()`, on both sides.
- **A citation isn't proof.** `cites_lesson` checks that the answer cited a
  chunk of the right lesson, not that the chunk says what the answer says.

Asking a second model to grade answers (an "LLM judge") catches more, costs
more, and needs checking itself: that's *Evals 2*.

## Generating test cases with a model

Real questions are the best test cases, but there are never enough of them. A
model can write more: show it a chunk, and ask for questions that the chunk
answers, each with a phrase and a `must_say`. That's a **synthetic** test case.
It's cheap, and it's dangerous in three ways:

- **The model makes things up.** It may "quote" a phrase that isn't in the
  chunk. Check every one: keep a case only if its phrase really is in the
  chunk's text. That check is code, so it's free.
- **The questions are too easy.** A model writing from a chunk reuses the
  chunk's words, and search finds those easily. Synthetic cases flatter the
  bot.
- **They aren't what people ask.** Keep them apart from the real ones (their
  ids say where they came from), read them before you use them, and never let
  them replace real questions.

Asking for the cases as JSON, with `response_format` and a strict JSON schema
(as in *Structured output*), means the reply always parses. Optional Task 7 does
this.

## Real models

The checks only ever use the fake model, but the bot works with any provider
that has an OpenAI-compatible API. Only the three settings change, never your
code:

| Provider | `LLM_BASE_URL` | A model to try |
|---|---|---|
| Google Gemini (free key) | `https://generativelanguage.googleapis.com/v1beta/openai/` | `gemini-3.5-flash-lite` |
| OpenRouter (free models end in `:free`) | `https://openrouter.ai/api/v1` | a model id ending in `:free` |
| Ollama, on the machine your code runs on | `http://localhost:11434/v1` | `llama3.2:3b` |

`LLM_MODEL` is the model's name exactly as the provider's model list writes it.
Model names change over time: if you get a 404, ask the provider for its list,
`GET` on `/models` under your `LLM_BASE_URL` with your key, and copy a name from
it. The search still runs on your computer: only the answers come from the
provider, one request per question.

A real model words its answers its own way, so expect different answer
metrics from the fake's. That's the point: the same eval, run on two models,
tells you which one serves your users better.

A real key is a secret: it stays in `.env`, which Git ignores. Never paste it
into your code, a commit, or a chat. If a key ever gets committed, delete it
from the file and commit, and treat the key as leaked even if you never pushed:
the old commit still holds it, in your Git history. Delete it on the
provider's website, and make a new one.

## Functions

The rules from *Your first Python functions* still hold. Three things to know
for this module:

- **Keep the `def` lines as the starter has them.** Some functions have
  parameters with **defaults**, like `split(cases, seed=SEED, dev_share=DEV_SHARE)`:
  `split(cases)` uses 42 and 0.5, and the checks also pass other values, like
  `split(cases, seed=7)`. Use the parameters in your code, not the constants.
- **`return` gives a value back**; `print()` only shows it. Every function
  here returns its result.
- **Two values back.** `split` and `flips` give back two lists at once:
  `return dev, held_out`. The caller unpacks them:
  `dev, held_out = split(cases)`.

## Try your function

Make sure the fake model is running in your second terminal, and that you've
made your `.env` (see *Your .env file*). Then, in your first terminal, run the
whole eval:

```bash
uv run python work/llm-evals/evals.py
```

It runs every part you've written so far, and says which task comes next. To
try one function on its own, open the prompt with your file loaded:

```bash
uv run python -i work/llm-evals/evals.py
```

Your functions are ready to use, and so is the bot, as `bot`:
`bot.search(...)`, `bot.show(...)`, `bot.ask(...)`. For example:

```python
>>> cases = load_test_set()
>>> len(cases)
30
>>> cases[0]["question"]
'How do I stage only some of the changes in a file?'
```

The prompt loads your file **once**, when it starts. After you edit and save
`evals.py`, type `exit()` and run the same command again (the Up arrow key
brings it back). The new prompt has forgotten every name you typed, like
`cases` or `dev`, so each task's example starts with the lines that make them
again.

Don't leave test lines like `print(split(cases))` at the bottom of
`evals.py`. The checks load your whole file, and a stray line runs as soon as
it loads.

## Reading an error

Read a traceback from the bottom up: the last line says **what** went wrong,
the `File` lines above it say **where**. These are the ones you'll meet:

| Last line | What it usually means |
|---|---|
| `httpx.ConnectError: [Errno 111] Connection refused` | Nothing is listening there. Is the fake model running in your second terminal? (The `Errno` number varies: 61 on a Mac.) |
| `bot.BotError: the model API answered 502: ... couldn't reach localhost:11434: [Errno 111] Connection refused` | In Task 6, with Ollama: Ollama isn't running on the machine your code runs on. Start it (`ollama serve` in another terminal), and in a Codespace, install it there (see Task 6). |
| `bot.BotError: LLM_BASE_URL, LLM_API_KEY, LLM_MODEL isn't set...` | There's no `.env` in `work/llm-evals/`: copy `.env.example` to `.env`. |
| Every answer comes back "I don't know", or about another module | The fake model on port 8100 is another module's. Stop it and start this one (see *Start the fake model*). |
| `bot.BotError: the model API answered 401: ...` | No key, or a wrong one: check `LLM_API_KEY` in the `.env` your run uses. |
| `bot.BotError: the model API answered 402: ...` | The key's project has billing turned on but no credit. Make a key in a new project, on the free tier. |
| `bot.BotError: the model API answered 429: ...` | A real model's free tier allows only so many requests a minute, and the bot already waited and tried again five times. Wait a minute (or until tomorrow, for a daily limit), then run it again. |
| `ModuleNotFoundError: No module named 'sentence_transformers'` | The retrieval packages aren't installed (a plain `uv sync` removes them). In the course folder: `uv sync --group retrieval`. |
| `json.decoder.JSONDecodeError: ...` in `load_test_set` | A line of `test_set.jsonl` isn't valid JSON: double quotes around text, `null` (not `None`) for nothing. The line number is in the check's message. |
| `TypeError: 'in <string>' requires string as left operand, not NoneType` | Your code looked for a `None` phrase in a text: a case with no lesson. Check the lesson first (Task 1). |
| `TypeError: '<=' not supported between instances of 'NoneType' and 'int'` | A rank is `None` (not found). Check `rank is not None` before comparing it with `k` (Task 3). |
| `NameError: name 'dev' is not defined` (or `'cases'`, `'answerable'`, `'ranks'`) | You restarted the prompt, so the names you typed earlier are gone. Type the lines that make them again: `cases = load_test_set()`, `dev, held_out = split(cases)`, and for Tasks 3 and 4 `answerable = [case for case in dev if case["lesson"]]` and `ranks = retrieval_ranks(answerable)`. |
| `ZeroDivisionError: division by zero` | You divided by the length of an empty dictionary. Did you pass the right cases? |

## Your project

You'll grade the Q&A bot in `work/llm-evals/evals.py`. Your folder has:

- `bot.py`: the bot, ready-made (see *The bot you're grading*).
- `test_set.jsonl`: the 30 questions, 26 of them labelled.
- `evals.py`: the starter. At the top, `SEED`, `DEV_SHARE`, `SEARCH_K` and
  `PREFIX`; then the functions you write; at the bottom, the report, ready-made
  (`main` prints the lines you saw at the top of this lesson).

When you're done, `uv run python work/llm-evals/evals.py` prints the report at
the top of this lesson. (If you chose another chunk for one of your four
labels, a number or two can differ a little.)

**Before you start: the last required task needs a real model.** Tasks 1 to 5
run on the fake model, but Task 6 runs your eval on a real one, and the module
isn't complete without it. For that you need either a free API key (Google
Gemini or OpenRouter: a sign-up in the browser, no card) or Ollama, which runs a
small model on the machine your code runs on, with no key (a download of about
2 GB). Task 6 walks you through both.

You started the module at the top of this lesson. (If not, run
`uv run course start llm-evals` now.)

**First, the quiz.** Answer the questions in `work/llm-evals/quiz.yaml`, then
check it:

```bash
uv run course check llm-evals
```

The project is only graded once the quiz passes. Wrong answers come with a link
to the section to re-read.

**How every task works.** Each function you write has `raise
NotImplementedError` ("not written yet") inside. Keep the `def` lines as they
are. After each task, **save** the file, **try** your code with the fake model
running (see *Try your function*), then **check**:

```bash
uv run course check llm-evals
```

The checks don't use your fake model or your `.env`: they start their own fake
model. They embed the lessons once per check, so a check takes a minute or two.
Each task gets a ✓ when its checks pass. The checker points at the next
unfinished task and explains what's wrong.

### Task 1: Build the test set

Label the last four questions, and write the two functions that read the
test set:

```python
>>> cases = load_test_set()
>>> cases[10]
{'id': 'q11', 'question': 'Where can I put my unfinished changes before switching branches?', 'lesson': 'git-branches', 'phrase': 'saves them in a hidden shelf', 'must_say': 'git stash'}
>>> results = bot.search(cases[10]["question"])
>>> [is_relevant(chunk, cases[10]) for chunk in results]
[False, False, False, False, True]
```

1. Label `q27`, `q28`, `q29` and `q30` in `work/llm-evals/test_set.jsonl`, the
   way *Labelling a question* shows: search for each question at the prompt,
   read the chunks, and replace the three `"?"` with the lesson's slug, a
   phrase and a `must_say`. One of the four questions isn't answered by any
   lesson: give it `null` for all three (see *Questions it shouldn't answer*).
   Keep everything else in the file as it is.
2. Write `load_test_set(path)`, like `load_eval_set` in *Prompt engineering*:
   open `path` (the parameter) with `encoding="utf-8"`, and give back a list
   with `json.loads(line)` for each line that isn't blank (`if line.strip()`).
3. Write `is_relevant(chunk, case)`: `return chunk["lesson"] == case["lesson"] and case["phrase"] in chunk["text"]`.
   Keep that order. For a case with no lesson, the lessons never match, and
   `and` stops there, so Python never looks for a `None` phrase.
4. Make your `.env` and check Git ignores it (see *Your .env file*), if you
   haven't yet. Try both examples above, then check.

Commit and push your work so far. The first time, `git status` lists only the
new folder, `work/llm-evals/`. To see the files in it, run `git status -uall`
(`-u` for untracked, `all` for every file): it should list `bot.py`,
`evals.py`, `test_set.jsonl`, `quiz.yaml` and `.env.example`, but **not**
`.env`:

```bash
git status -uall
git add work/llm-evals
git commit -m "llm-evals: label the test set"
git push
```

### Task 2: Split it into dev and held-out

```python
>>> cases = load_test_set()
>>> dev, held_out = split(cases)
>>> len(dev), len(held_out)
(15, 15)
>>> [case["id"] for case in dev][:5]
['q20', 'q15', 'q11', 'q27', 'q23']
```

1. Write `split(cases, seed=SEED, dev_share=DEV_SHARE)` (see *Dev and held-out
   sets*): copy the list, `shuffled = list(cases)`, shuffle the copy with
   `random.Random(seed).shuffle(shuffled)`, then
   `cut = round(len(shuffled) * dev_share)` and
   `return shuffled[:cut], shuffled[cut:]`.
2. Try it twice, in two fresh prompts: the same 15 dev questions, in the same
   order, both times. Then check.

From now on, don't change `SEED`, and don't run `evals.py --held-out` (see
*Look at the held-out set once*).

### Task 3: Measure retrieval with recall@k and MRR

```python
>>> cases = load_test_set()
>>> dev, held_out = split(cases)
>>> answerable = [case for case in dev if case["lesson"]]
>>> ranks = retrieval_ranks(answerable)
>>> ranks
{'q20': 1, 'q15': None, 'q11': 5, 'q27': 1, 'q07': None, 'q06': 2, 'q12': 3, 'q16': 3, 'q10': 1, 'q26': 2, 'q30': 1, 'q22': 2, 'q17': 4}
>>> round(recall_at_k(ranks, 5), 2), round(mean_reciprocal_rank(ranks), 2)
(0.85, 0.51)
```

1. Write `first_relevant_rank(chunks, case)`: loop with
   `for rank, chunk in enumerate(chunks, start=1):`, and return `rank` as
   soon as `is_relevant(chunk, case)`. After the loop, `return None`.
2. Write `retrieval_ranks(cases, k=SEARCH_K, prefix="")`: start with
   `ranks = {}`; for each case, search with
   `bot.search(prefix + case["question"], k)`, and store
   `ranks[case["id"]] = first_relevant_rank(...)`. Return `ranks`. (`prefix`
   is empty for now: Task 4 uses it.)
3. Write `recall_at_k(ranks, k)` (see *recall@k*): count the ranks that are
   `not None` and `<= k`, and divide by `len(ranks)`.
4. Write `mean_reciprocal_rank(ranks)` (see *MRR*): add up `1 / rank` for each
   rank that isn't `None`, and divide by `len(ranks)`.
5. Run `uv run python work/llm-evals/evals.py`: the retrieval part of the
   report appears. Then check.

### Task 4: Measure the noise of a small set

At a fresh prompt, make `ranks` again, as in Task 3:

```python
>>> cases = load_test_set()
>>> dev, held_out = split(cases)
>>> answerable = [case for case in dev if case["lesson"]]
>>> ranks = retrieval_ranks(answerable)
>>> round(standard_error(recall_at_k(ranks, 5), len(ranks)), 2)
0.1
>>> flips({"q01": True, "q02": False, "q03": True}, {"q01": True, "q02": True, "q03": False})
(['q02'], ['q03'])
```

1. Write `standard_error(p, n)` (see *Standard error*):
   `return math.sqrt(p * (1 - p) / n)`.
2. Write `flips(before, after)` (see *Counting flips*): `fixed` is the ids
   whose result is `False` in `before` and `True` in `after`; `broken` the
   other way round. Loop over `before` (its keys are the ids), and give back
   both lists sorted: `return sorted(fixed), sorted(broken)`.
3. Run the report again: every number now has its `±`.
4. Now compare the two versions from *Comparing two versions*, at the prompt.
   Version A searches as the bot does, version B with `PREFIX`:

   ```python
   >>> dev, held_out = split(load_test_set())
   >>> answerable = [case for case in dev if case["lesson"]]
   >>> a = retrieval_ranks(answerable)
   >>> b = retrieval_ranks(answerable, prefix=PREFIX)
   >>> found_a = {case_id: rank is not None and rank <= 3 for case_id, rank in a.items()}
   >>> found_b = {case_id: rank is not None and rank <= 3 for case_id, rank in b.items()}
   ```

   The last two lines are **dictionary comprehensions**: like a list
   comprehension, but each item is `key: value`. They turn ranks into "found
   in the top 3", `True` or `False`, for each id. Compare the two versions at 3:

   ```python
   >>> recall_at_k(a, 3), recall_at_k(b, 3)
   (0.6923076923076923, 0.6923076923076923)
   >>> flips(found_a, found_b)
   (['q17'], ['q12'])
   ```

   Then at 1: make `found_a` and `found_b` again, with `1` in place of `3`
   (the new ones replace the old), and compare:

   ```python
   >>> found_a = {case_id: rank is not None and rank <= 1 for case_id, rank in a.items()}
   >>> found_b = {case_id: rank is not None and rank <= 1 for case_id, rank in b.items()}
   >>> recall_at_k(a, 1), recall_at_k(b, 1)
   (0.3076923076923077, 0.38461538461538464)
   >>> flips(found_a, found_b)
   (['q06'], [])
   ```

   Is version B a real gain? Then check.

### Task 5: Grade the answers

With the fake model running:

```python
>>> cases = load_test_set()
>>> dev, held_out = split(cases)
>>> results = grade_answers(dev)
>>> results["dont_know"]
{'q20': True, 'q15': True, 'q11': False, 'q27': True, 'q23': True, 'q07': True, 'q06': True, 'q13': False, 'q12': True, 'q16': True, 'q10': True, 'q26': True, 'q30': True, 'q22': True, 'q17': True}
>>> reply = bot.ask("What's the difference between a fast-forward and a merge commit?")
>>> grade_answer(cases[15], reply)
{'key_phrase': False, 'cites_lesson': True, 'dont_know': True}
```

1. Write `says_dont_know(answer)` (see *Checks with strings, and what they
   miss*): replace the curly apostrophe, lower-case the answer, and give back
   whether `"i don't know"` or `"i do not know"` is in it, anywhere: a real
   model may write "Sorry, I don't know." Use `in`, not `startswith` or `==`.
2. Write `grade_answer(case, reply)` (see *Answer metrics*). First
   `dont_know = says_dont_know(reply["answer"])`. If `case["lesson"] is None`,
   `return {"dont_know": dont_know}`. Otherwise give back all three:
   `"key_phrase"` (`case["must_say"].lower() in reply["answer"].lower()`),
   `"cites_lesson"` (is `case["lesson"]` one of the sources' lessons?) and
   `"dont_know"` (`not dont_know`: it shouldn't have given up).
3. Write `grade_answers(cases)`: start with
   `results = {"key_phrase": {}, "cites_lesson": {}, "dont_know": {}}`. For
   each case, ask once, `reply = bot.ask(case["question"])`, then for each
   `metric, ok` in `grade_answer(case, reply).items()`, store
   `results[metric][case["id"]] = ok`. Return `results`.
4. Run the whole report: `uv run python work/llm-evals/evals.py`. It's the one
   at the top of this lesson. The report shows your `dont_know` results as two
   lines, "answers when it should" and "refuses when it should" (see *Answer
   metrics*). Read the wrong ones: which are the bot's mistakes, and which are
   the string checks' (see `q16`)? Then check.

Your eval is done. Commit and push it:

```bash
git add work/llm-evals
git commit -m "llm-evals: grade the Q&A bot"
git push
```

### Task 6: Run it on a real model

The last required task. So far your eval has only graded the fake model's
recorded answers. Now grade a real model's, with a free key of your own. Your
code doesn't change: only the settings do.

The checks can't call a real model (they have no key, and a real model's
answers change every run), so this task is checked through a **record**.
`uv run course live llm-evals` runs `evals.py` on your real model, through a
small recorder on your computer, and writes `work/llm-evals/live_run.json`. For
each request it records the status, the model, the tokens used, and the first
300 characters of the reply. It never records your key, or the messages you
sent.

It grades the **dev set only**: 15 questions, so 15 requests to the model.
That's within the free tiers' limits, and the bot waits and tries again when
it hears 429.

1. **Get a free key.** Pick one:
   - **Google Gemini** (the default): go to
     [aistudio.google.com/apikey](https://aistudio.google.com/apikey), sign in
     with a Google account, and click **Create API key**. The free tier needs no
     card. If a request ever fails with 402, the key's project has billing
     turned on with no credit: make a key in a new project instead.
   - **OpenRouter**: sign up at [openrouter.ai](https://openrouter.ai), and make
     a key on the **Keys** page of your account settings. Use a free model (its
     id ends in `:free`).

   No key, or don't want one? Use Ollama: see the end of this task.
2. **Fill in `.env` at the top of the course folder**, next to
   `curriculum.toml` (not the one in `work/llm-evals/`: that one stays on the
   fake model). If you made it in an earlier module, it's already there. If
   not, make it by copying the example, and check that Git ignores it
   **before** your key goes in. In the course folder:

   ```bash
   cp work/llm-evals/.env.example .env
   git check-ignore -v .env
   ```

   ```
   .gitignore:21:.env	.env
   ```

   If it prints nothing, put the line `.env` back in the `.gitignore` at the
   top of the course folder, and run it again. Now open the new `.env` in the
   editor and replace its three lines with your provider's, with your own key
   in place of `paste-your-key-here`. For Gemini:

   ```
   LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
   LLM_API_KEY=paste-your-key-here
   LLM_MODEL=gemini-3.5-flash-lite
   ```

   For OpenRouter, `LLM_BASE_URL=https://openrouter.ai/api/v1` and a free model
   as `LLM_MODEL`.
3. **Run it**, in the course folder:

   ```bash
   uv run course live llm-evals
   ```

   It runs `uv run python work/llm-evals/evals.py`, shows the report it
   printed, then a summary: how many requests, which model, how many tokens.
4. **Compare it with the fake.** Put the real model's report next to the one at
   the top of this lesson. Retrieval is exactly the same (it runs on your
   computer, with the same embedding model). The answer metrics are the real
   model's.
5. **Commit the record**, check, and push:

   ```bash
   git add work/llm-evals/live_run.json
   git commit -m "llm-evals: grade a real model"
   uv run course check llm-evals
   git push
   ```

   The check wants 15 answered requests (`"status": 200` in the record), each
   with the bot's two messages, and most of them answers that cite a chunk
   (like `[git-undo#8]`) or say "I don't know".

If the run stops with 429 even after the bot's retries, the free tier's limit
was hit: wait a minute (or until tomorrow, for a daily limit) and run it again.
401 or 403 means the key is wrong. Any other status: read the message the
provider sent, which the run prints.

**What to notice**

- **Retrieval doesn't change, answers do.** The real model sees the same 5
  chunks for each question as the fake did. Every difference in the answer
  metrics comes from the model.
- **Read the misses.** A real model words things its own way. Is a
  `key_phrase` miss a wrong answer, or a right one in other words? Did it say
  "I don't know" to `q13` (squashing commits isn't in the lessons), or make
  up an answer from the nearest chunks?
- **Mind the `±`.** If the real model scores 0.77 where the fake scored 0.85,
  is that a difference? On 13 questions, with a standard error of about 0.1,
  no. To compare two models for real, count the flips, and use more
  questions.
- **Run it twice, and it can change.** Even at temperature 0, a real model may
  answer a question differently the second time. Count the flips between two
  runs: that's the noise you're up against.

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
4. Run `uv run course live llm-evals`, and carry on from step 4 above. A 3B
   model follows "cite the chunk" less reliably than a hosted one, and that
   shows in `cites_lesson`: something worth measuring too. If the run says it
   `couldn't reach localhost:11434` (`Connection refused`), Ollama isn't
   running on this machine: go back to step 1.

### Task 7: Generate extra test cases with a model, and check them

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

Have the model write test cases from a chunk, and keep only the ones whose
phrase really is in the chunk (see *Generating test cases with a model*). With
the fake model running:

```python
>>> chunks, vectors = bot.index()
>>> chunk = next(c for c in chunks if c["id"] == "git-undo#8")
>>> [case["phrase"] for case in generate_cases(chunk)]
['adds a new commit that reverses it', 'Fix the message or add a forgotten file']
```

The fake model sends three candidates for this chunk. The third one's phrase,
`discard every local change`, isn't in the chunk: the model made it up, and
your code drops it.

1. Write `keep_grounded(candidates, chunk)`. Start with `kept = []`. For each
   candidate (a dictionary with `"question"`, `"phrase"` and `"must_say"`),
   if its phrase isn't empty and is in `chunk["text"]`, append a test case:
   `{"id": f"{chunk['id']}-gen{len(kept) + 1}", "question": ..., "lesson": chunk["lesson"], "phrase": ..., "must_say": ...}`.
   Return `kept`. (`len(kept) + 1` numbers only the ones you keep: `gen1`,
   `gen2`...)
2. Write `generate_cases(chunk, n=3)`. Build one user message: ask for `n`
   questions a learner might ask that the extract answers, each with a phrase
   of 3 to 10 words copied word for word from the extract, and a short key
   phrase a right answer must contain. Put `chunk["text"]` in the message,
   between delimiters like `<extract>` and `</extract>`. Send it with
   `reply = bot.chat(messages, response_format=GENERATED)` (`GENERATED`, the
   JSON schema, is ready-made in your file), then
   `return keep_grounded(json.loads(reply)["cases"], chunk)`.
3. Try the example above. Then check, commit and push:

   ```bash
   git add work/llm-evals
   git commit -m "llm-evals: generate and check test cases"
   git push
   ```

## What you built

![Later at the foot of the tower, the owl has its own bowl of beads and the storyteller has his, each a small handful of mostly amber with a few dark, while the explorer holds one dark bead up to the lantern and a second bundle of scrolls stays tied shut: retrieval and answers measured separately, the misses read, and half the questions kept unseen.](images/what-you-built.webp)

An eval for the course Q&A bot: a way to know how good it is, where before
you could only hope. The scrolls with their golden leaves are
`test_set.jsonl`: a leaf is a label, the lesson and phrase that answer the
question, found before the test began, the way you labelled the last four.
`split` set half the scrolls aside, the bundle still tied shut. The owl's
bowl is retrieval: `retrieval_ranks` looked for each leaf among the books the
search brought back, and `recall_at_k` and `mean_reciprocal_rank` turned that
into numbers. The storyteller's bowl is `grade_answers`: three plain string
checks on what he said. Each bowl holds one small handful, which is why
`standard_error` puts a `±` on its number, and why `flips` counts the
questions that changed before you call anything a gain. The dark bead in the
explorer's hand is a miss, read: the bot's mistake, or the label's? In Task 6
a real model took the storyteller's chair, and only his bowl changed. And if
you did Task 7, `keep_grounded` dropped the questions a model wrote around a
leaf that was in no book.

**Something to think about:** from now on, the report is the thing you'll try
to push up. Suppose a teammate gets "says the key phrase" to 1.00 by telling
the model to repeat every command it finds in the chunks. The number went up,
and nobody read a single answer. Is the bot better? What would you look at,
besides the report, before you believed it?
