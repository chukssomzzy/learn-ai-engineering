# Retrieval tuning

In *Evals 1: test sets and metrics* you measured the course Q&A bot's search:
recall@5 of 0.85 ± 0.10 on the dev set. Two of its 13 questions never got the
right chunk, and on most questions the right chunk wasn't first. Now you'll try
to make it better, the way a professional does: change one thing, measure it on
the dev set, and keep only what the numbers support.

You'll try the changes that people reach for first when a RAG bot can't find
things: smaller or bigger chunks, chunks cut at the lessons' headings, a
heading-based **contextual header** on each chunk, **keyword search** (BM25,
written by you), **hybrid search** that combines it with vector search, a
**reranker** that reads each candidate with the question, and a model that
**rewrites the question** into a better search query. At the end you'll run
this report:

```
$ uv run python work/llm-retrieval-tuning/tune.py
The dev set: 13 questions with a lesson

baseline           recall@5 0.85 ± 0.10   recall@1 0.31   MRR 0.51   256 chunks

words 100/0        recall@5 0.46 ± 0.14   recall@1 0.38   MRR 0.44   284 chunks
                   fixed none; broken q06, q10, q17, q20, q26: no real change
                   no chunk holds the whole phrase of q26
words 100/25       recall@5 0.62 ± 0.13   recall@1 0.23   MRR 0.39   373 chunks
                   fixed none; broken q06, q10, q26: no real change
words 200/50       recall@5 0.69 ± 0.13   recall@1 0.15   MRR 0.40   188 chunks
                   fixed q07; broken q10, q26, q30: no real change

sections           recall@5 0.69 ± 0.13   recall@1 0.46   MRR 0.57   300 chunks
                   fixed q15; broken q06, q16, q26: no real change
sections + header  recall@5 0.69 ± 0.13   recall@1 0.54   MRR 0.64   300 chunks
                   fixed q15; broken q06, q16, q26: no real change

BM25               recall@5 0.54 ± 0.14   recall@1 0.46   MRR 0.51   300 chunks
                   fixed q15; broken q06, q16, q20, q22, q26: no real change
hybrid             recall@5 0.62 ± 0.13   recall@1 0.54   MRR 0.59   300 chunks
                   fixed q15; broken q06, q16, q20, q26: no real change

rerank             recall@5 0.92 ± 0.07   recall@1 0.54   MRR 0.66   300 chunks
                   fixed q07, q15; broken q06: no real change

Task 7 (optional) isn't written yet.
```

Look at the last word of every comparison: **no real change**. That's not a
failed module. It's the most important result in it: on 13 questions, not one
of these changes can be told apart from luck, and you'll see exactly why.
You'll still pick a final pipeline, for reasons you can say out loud, and score
it once on the held-out set.

Everything runs on your own computer: three small models (an embedding model,
a second one to compare, and a reranker), and the course's **fake model** for
the query rewriting. In the last required task you rewrite the questions with
a real model: you'll need a free key of your own, or Ollama, which runs a
small model with no key (see Task 6).

It's a long module: plan on about an hour of reading and a few hours for the
tasks, some of it waiting while your computer embeds the lessons. Two sections
are marked **Optional reading**: background for later, which no task or quiz
question needs. Skip them on a first pass.

This module builds on *Retrieval-augmented generation (RAG)* (the chunker and
the search) and *Evals 1: test sets and metrics* (the test set, the dev and
held-out split, the metrics and the flips). Start the module now, so your files
are ready while you read:

```bash
uv run course start llm-retrieval-tuning
```

If this is your first retrieval module on this computer (or Codespace), it
installs PyTorch first, which takes a few minutes. Then fetch the three models
once (about 320 MB in all; it skips any you already have):

```bash
uv run course models llm-retrieval-tuning
```

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt. The lines under
  it are what Python shows back. Lines starting with `...` are the rest of a
  block: press Enter on an empty `...` line to run the block.
- Commands like `uv ...` or `git ...` with no `>>>` in front: type them in the
  **terminal**. If you see `>>>`, type `exit()` first.
- Other code blocks: Python code for a file.

## Tuning needs a dev set

Every change in this module is a guess: "smaller chunks will be more precise",
"keyword search will catch exact command names". Some guesses help, some hurt,
and most do a bit of both. The only way to know is to measure, so every
experiment here is the same three steps:

1. Change **one** thing.
2. Measure it on the **dev set**: recall@1, recall@5 and MRR, from
   *Evals 1: test sets and metrics*.
3. Compare it with the **baseline**, the search as it was, on the same
   questions, and write down a verdict.

You measure on the dev set only. The held-out set stays untouched until the
very end: every time you look at a set's numbers and change something because
of them, your choices fit that set a little more, and its numbers get a little
too good. After a dozen experiments, the dev set's numbers flatter your
pipeline. The held-out set, looked at once, is the honest number.

![A tiny explorer in a green cloak tries one tool at a time at a workbench under a row of question slips, each with its own lamp, where one lamp has just lit and one has gone dark, while a second bundle of questions waits sealed under a glass bell: change one thing, see which dev questions flip, and keep the held-out set for the end.](images/one-change-at-a-time.webp)

Your test set is the 30 questions from *Evals 1: test sets and metrics*, with
all their labels filled in. A label is a lesson and a phrase, not a chunk id:
a chunk is relevant if it comes from that lesson and contains the phrase. That
is what makes this module possible. When you cut the lessons a new way, every
chunk id changes, but the phrase is still in some chunk, so the same labels
grade every chunking.

### A real gain, or noise?

Your dev set has 13 questions with a lesson. One question is about 8 points of
recall, and the standard error of recall@5 = 0.85 is 0.10. A change that moves
recall@5 by 0.08 has moved **one question**. So a difference in the scores
alone tells you very little. The **flips** tell you more: the questions a
change fixed (not found before, found after) and the ones it broke.

In *Evals 1: test sets and metrics* you learned the rough rule: think of each
flip as a coin toss. If a change did nothing, each flipped question would be
as likely to go one way as the other, like a fair coin. `coin_chance(fixed,
broken)`, given in your `evals.py`, says how often a fair coin splits that many
tosses at least that unevenly, either way. Try it at the prompt (in the
course folder; `-i` loads the file, then stays at the `>>>` prompt):

```bash
uv run python -i work/llm-retrieval-tuning/tune.py
```

```python
>>> coin_chance(6, 0), coin_chance(5, 0), coin_chance(1, 5)
(0.03125, 0.0625, 0.21875)
```

6 fixed and 0 broken: a fair coin does that about 3 times in 100. That's rare
enough to believe the change did something. 5 and 0: 6 times in 100, so luck
does it about once in 16 tries. 1 fixed and 5 broken: 22 times in 100.
Statisticians call this the **sign test**, and the usual line is 5 in 100. So
your verdict for each experiment:

| `coin_chance(fixed, broken)` | More fixed than broken | More broken than fixed |
|---|---|---|
| below 0.05 | **beats the noise** | **worse** |
| 0.05 or more | **no real change** | **no real change** |

"No real change" is a valid result, and the most common one. It doesn't mean
the change did nothing: it means 13 questions can't tell. Here's what that
means for your dev set. The baseline already finds 11 of the 13 chunks in the
top 5, so at recall@5 a change can fix **at most 2** questions. Even 2 fixed
and 0 broken gives `coin_chance(2, 0)` = 0.5. So no change can beat the noise
at recall@5 on this dev set, whatever it does. To see a real gain, you'd need
more questions: that's the first thing a professional would ask for, and
you'll see why again and again in this module.

## Start the fake model

Only Task 6 talks to a model. Start the fake model when you get there, or now.
It needs a terminal of its own, because it keeps running, waiting for
requests, until you stop it.

1. Open a **second terminal**: click the `+` in the terminal panel.
2. In it, in the course folder, run:

   ```bash
   uv run course fake-llm llm-retrieval-tuning
   ```

   You'll see:

   ```
   Fake model server for llm-retrieval-tuning, with course-model
     OpenAI-compatible base URL: http://127.0.0.1:8100/v1
     Anthropic-style messages:   http://127.0.0.1:8100/v1/messages
     Any key that isn't empty works, for example course-test-key. It never calls a real model.
   Ready: http://127.0.0.1:8100/v1  (press Ctrl+C to stop it)
   ```

3. Leave it running, and go back to your **first** terminal for everything
   else.

It has a recorded search query for each of the 13 dev questions with a
lesson. The first request for one of them is refused with 429 (too many
requests), as a free tier does, so you'll see your code wait and try again.
For each request it prints a line, like
`POST /v1/chat/completions -> 200  (rule 'q15-own-exception')`: the rule is the
recorded reply it chose.

To stop it, click in its terminal and press **Ctrl+C**.

If it says `Port 8100 is already in use`, a fake model is already running in
another terminal, maybe one you started for an earlier module. The message
says which module it serves, and so does the first line in that terminal:

- **`llm-retrieval-tuning`**: it's this module's. Use that one.
- **Another module** (like `llm-evals`): its recorded replies are for that
  module, so every query would come back wrong. Click in its terminal, press
  **Ctrl+C**, and run the command above again.
- If you can't find it, run this one on another port:
  `uv run course fake-llm llm-retrieval-tuning --port 8101`. Then use `8101`
  in place of `8100` in `LLM_BASE_URL` in `work/llm-retrieval-tuning/.env`.

## Your .env file

`tune.py` reads three settings for the model: where its API is, your key, and
which model to ask. They live in a file called `.env`, not in the code, so the
same code can talk to the fake model now and a real one later. Copy the
example, in the course folder:

```bash
cp work/llm-retrieval-tuning/.env.example work/llm-retrieval-tuning/.env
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
git check-ignore -v work/llm-retrieval-tuning/.env
```

```
.gitignore:21:.env	work/llm-retrieval-tuning/.env
```

The line names the rule that ignores the file. If the command prints nothing,
put a line `.env` back in the `.gitignore` at the top of the course folder. The
checks fail if Git tracks a `.env` file.

In Task 6 you'll put a real model's settings in a second `.env`, at the top of
the course folder. `tune.py` reads the one in `work/llm-retrieval-tuning/`
first, and a setting it already has is never replaced, so trying your code
keeps using the fake model. `uv run course live` sets the real ones itself,
before your code starts. So:

| When you run | It talks to | Settings from |
|---|---|---|
| `tune.py`, or the `>>>` prompt | the fake model | `work/llm-retrieval-tuning/.env` |
| `uv run course live llm-retrieval-tuning` (Task 6) | your real model | the `.env` at the top of the course folder |
| `uv run course check llm-retrieval-tuning` | the checks' own fake model | neither: the checks set their own |

A real key only ever goes in the top one.

## The search you're tuning

Your folder has two files of **given code** that you don't change:

- `index.py`: the search from *Retrieval-augmented generation (RAG)*, with
  three changes for tuning. `build_index(chunks)` takes the chunks to index, so
  you can cut the lessons any way you like. A chunk may carry a `"header"`
  (Task 3). And every vector is kept on disk, so a chunk that didn't change is
  never embedded twice, even in a new run.
- `evals.py`: the eval from *Evals 1: test sets and metrics*:
  `load_test_set()`, `split()`, `first_relevant_rank()`, `recall_at_k()`,
  `mean_reciprocal_rank()`, `standard_error()`, `flips()`, and the new
  `coin_chance()`.

The functions of `index.py` you'll use:

| Function | What it does |
|---|---|
| `load_lessons()` | The eight lessons, as dictionaries with `"slug"`, `"title"`, `"track"` and `"text"` (the lesson's whole Markdown). |
| `chunk_lesson(lesson)` | The **baseline** chunker: the lesson's paragraphs, packed into chunks of at most 800 characters. 256 chunks in all. |
| `chunk_all(chunker, **settings)` | Every lesson, cut with `chunker`, as one list: `chunk_all(chunk_lesson)`. Settings go to the chunker. |
| `make_chunks(lesson, texts)` | One chunk dictionary per text, with ids `"<slug>#0"`, `"<slug>#1"`... |
| `pack(pieces, size, sep)` | Joins pieces of text with `sep`, in order, into texts of at most `size` characters. |
| `split_sentences(text)` | Cuts a text into sentences. |
| `search_text(chunk)` | The text search sees for a chunk: its header and its text (Task 3), or just its text. |
| `build_index(chunks)` | Embeds every chunk's `search_text()`. Gives back `{"chunks", "vectors", "model"}`. |
| `search(index, query, k)` | The `k` chunks closest in meaning to the query, best first, as `(score, chunk)` pairs. |
| `show(chunks)` | Prints chunks one per line: rank, id (and score, for pairs), the start of the text. |

The bot knows eight lessons:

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

Open the prompt with your files loaded (`-i` runs the file, then stays at the
`>>>` prompt), and search:

```bash
uv run python -i work/llm-retrieval-tuning/tune.py
```

```python
>>> index = build_index(chunk_all(chunk_lesson))
>>> show(search(index, "How do I make my own exception type?", 3))
1. 0.75 python-errors#13     The rule: **catch only the errors you expect, and know w
2. 0.70 python-errors#19     `class` makes a new kind of thing (you'll learn much mor
3. 0.69 python-errors#39     ```python
```

The first time, this takes about half a minute: loading the embedding model
and embedding the 256 chunks. You may see a warning about **unauthenticated
requests** to the HF Hub, saying to set a `HF_TOKEN`. Ignore it: the models are
public, so no token is needed. Scores are rounded to 2 places: the last digits
can differ a little between computers. Type `exit()` to leave.

This is dev question `q15`, and the search misses it. Its label is the lesson
`python-errors` and the phrase `You can make your own kind of error`. That
phrase is in `python-errors#18`, at the very end: the chunk is mostly about
`raise NotImplementedError`, and the section `## Your own kind of error`
starts in its last lines, then carries on in `#19`. The chunker cut the
section in two, because it packs paragraphs by size and never looks at
headings. That's the kind of failure tuning can fix.

## Chunk size and overlap

How big should a chunk be? There's a trade-off:

- **Small chunks** are precise: a chunk about one thing has a vector about one
  thing, and a question about that thing finds it. But a small chunk can lose
  its context ("Run it again." Run what?), and the answer to a question can be
  cut across two chunks.
- **Big chunks** keep context together, but their vector is an average of many
  things, so a question about one of them matches less well. And the bot sends
  the chunks it finds to a model: bigger chunks cost more tokens per question.

So people try a few sizes, and measure. Chunkers often count in **words** (or
tokens) instead of characters, and add **overlap**: each chunk starts a few
words before the end of the one before, so a sentence cut at the end of one
chunk is whole at the start of the next. With chunks of 4 words and an overlap
of 1:

```
one two three four five six seven eight nine ten
[one two three four]
               [four five six seven]
                              [seven eight nine ten]
```

Each chunk starts `size - overlap` words after the one before (3 here). The
last chunk stops at the last word: once a chunk reaches the end, there's no
next one.

Overlap has a cost: the same words are embedded twice, and the index grows
(373 chunks for 100 words with 25 of overlap, against 284 with none). And
cutting by count ignores the lesson's structure: a cut can still fall in the
middle of a code example or a sentence. Your report prints the questions whose
labelled phrase no chunk holds whole: those questions can never be found.

## Structure-aware chunks

The lessons are Markdown, with headings: `## Your own kind of error`,
`## Common exception types`. A heading marks where one topic ends and the next
begins: the author already chunked the lesson for you. A **structure-aware**
chunker cuts at the headings: one chunk per section. A section that's too long
(over 800 characters here) is cut into pieces of whole sentences, packed
together with `pack()`.

### Headings, not code comments

A line starting with `#` is a heading in Markdown, except inside a **code
block** (between two lines of three backticks), where it's a comment:

````
## Saving work

Commit often.

```bash
# a comment, not a heading
git commit
```
````

So the chunker keeps track of whether it's inside a code block: every line that
starts with three backticks opens one or closes one. Some code blocks are
indented, inside a numbered step, so look for the backticks after removing the
spaces at the start of the line: `line.lstrip().startswith("```")`. A heading
is one to six `#`, then a space, at the start of the line:
`re.match(r"#{1,6} ", line)`.

The text before the first `##` heading, under the lesson's `#` title, is a
section too: its heading is the lesson's title.

### Contextual headers

A chunk cut from the middle of a lesson often doesn't say what it's about. Take
this one, chunk `git-undo#8` when cut by sections:

```
(`--no-edit` stops Git from opening a text editor to change it.)

Changed your mind? ...
```

What is "it"? A text editor for what? The section's heading and the lesson's
title say it: this is about a cherry-pick that hit a conflict. So you put them
in front of the chunk, as a **contextual header**:

```
Undo anything: reflog and cherry-pick › If a cherry-pick hits a conflict

(`--no-edit` stops Git from opening a text editor to change it.)
```

The header is what gets **searched**, together with the text: it's embedded,
and in Task 4 it's counted by keyword search too. But the chunk's own text
doesn't change: the header is kept under its own key, `chunk["header"]`, and
`search_text(chunk)` puts the two together. That way, a label's phrase is
still looked for in the lesson's text alone, and the bot could still show the
plain text to a model.

Anthropic's
[*Introducing Contextual Retrieval*](https://www.anthropic.com/engineering/contextual-retrieval)
(September 2024) takes this further: it asks a model (Claude 3 Haiku) to write
50 to 100 tokens of context for each chunk, from the whole document, and puts
that in front of the chunk before embedding it and before building the keyword
index. On their tests, the share of questions whose chunk wasn't in the top 20
fell from 5.7% to 3.7% with contextual embeddings, to 2.9% with contextual
keyword search as well, and to 1.9% with a reranker on top. A heading is a free,
cruder version of that context: the author already wrote it.

### Parent and child chunks

*Optional reading: no task or quiz question needs it.*

Small chunks are found more precisely; big chunks give the model more to answer
from. **Parent and child** chunking does both: you index small **child** chunks
(a few sentences each), and each remembers the bigger **parent** it came from
(the whole section). Search finds the best children, and the bot sends their
parents to the model, each parent once. You won't build it in this module, but
it's a few lines on top of Task 3: give each child chunk a `"parent"` key with
its section's id, and after the search, swap each child for its section. Like
everything else, it's worth it only if your eval says so: it sends more tokens
per question.

## Keyword search: BM25

Vector search finds chunks with a similar **meaning**, even in other words.
But it can miss an **exact** word that matters, like `--abort`, `tmp_path` or
an error's name: to an embedding model, a rare command is just a little part
of a chunk's meaning. Keyword search is the opposite: it only finds chunks
that share words with the question, and the rarer the shared word, the more it
counts. The standard scoring for that is **BM25** ("best match 25"). Search
engines like Elasticsearch and Lucene use it by default.

BM25 gives each chunk a score for a query: for each word of the query that's
in the chunk, it adds a number, bigger when that word tells more. It's built
from a few counts, all made once, before any search:

- `n`: how many chunks there are.
- `df` (**document frequency**), for one word: how many chunks contain it.
- `tf` (**term frequency**), for one word and one chunk: how many times the
  word is in that chunk.
- `length`, for one chunk: how many words it has. `average`: the average
  length of all the chunks.

It puts them together in three steps.

1. **How rare is the word?** A word that's in every chunk ("the", "git") tells
   you nothing; a word in few chunks tells you a lot. That's the **inverse
   document frequency**:

   ```
   IDF = ln(1 + (n − df + 0.5) / (df + 0.5))
   ```

   `ln` is the natural logarithm, `math.log()` in Python. It grows more and
   more slowly, so a word in 1 chunk out of 300 counts more than a word in 10,
   but not 10 times more. The `1 +` inside keeps it above 0, even for a word in
   every chunk (the original formula could go negative).
2. **How often is it in this chunk?** More is better, with diminishing
   returns: the second "stash" adds less than the first. `k1` sets how fast it
   levels off (k1 = 0 counts only whether the word is there):

   ```
   tf × (k1 + 1) / (tf + k1)
   ```

3. **How long is this chunk?** A long chunk contains more words just by being
   long, so its counts are scaled down: the `k1` at the bottom of step 2 is
   multiplied by `1 − b + b × length / average`, which is more than 1 for a
   chunk longer than the average, and less than 1 for a shorter one. `b = 1`
   scales fully, `b = 0` not at all.

All together, each word of the query that's in the chunk adds:

```
IDF × tf × (k1 + 1) / (tf + k1 × (1 − b + b × length / average))
```

You'll use k1 = 1.5 and b = 0.75: conventional defaults, not magic numbers.
b = 0.75 is everywhere; for k1, Python's `rank_bm25` package uses 1.5, and
Lucene and Elasticsearch use 1.2. Both are fine starting points, and on a
bigger test set you could tune them like anything else.

A word is a run of lower-case letters and digits: `tokenize()`, ready-made in
your file, cuts a text that way. `git reset --hard` gives
`['git', 'reset', 'hard']`. It's deliberately simple, and that costs matches:
there's no **stemming**, so `stashed` and `stash` are two different words; the
punctuation goes, so `tmp_path` becomes `tmp` and `path`, and `--abort` just
`abort`; and common words like `the` stay in (their IDF is low, so they add
little). Real search engines run an **analyzer** instead, which can reduce
words to their stems, drop common words, and keep code names whole.

### BM25 on three documents

Three short documents, 5, 10 and 6 words long (7 on average):

| Doc | Text | Words |
|---|---|---|
| d1 | git stash saves your changes | 5 |
| d2 | git commit saves a snapshot of your changes in history | 10 |
| d3 | the stash is a hidden shelf | 6 |

The query `stash my changes` has three words. `my` is in no document, so it
adds nothing. `stash` is in 2 of the 3 documents, and so is `changes`, so both
have the same IDF: `ln(1 + (3 − 2 + 0.5) / (2 + 0.5)) = ln(1.6) ≈ 0.47`.

**d1** has `stash` once and `changes` once (tf = 1), and it's short (5 words):

```
1 × 2.5 / (1 + 1.5 × (1 − 0.75 + 0.75 × 5/7)) = 2.5 / 2.18 ≈ 1.15
```

for each word, so d1 scores `0.47 × 1.15 + 0.47 × 1.15 ≈ 1.08`. **d2** has only
`changes`, and it's long (10 words): `0.47 × 2.5 / 2.98 ≈ 0.39`. **d3** has
only `stash`, in 6 words: `0.47 × 2.5 / 2.34 ≈ 0.50`. So d1 comes first, then d3
(shorter than d2, so its one match counts more), then d2. In Task 4 you'll get
the same with your own code:

```python
>>> bm25_scores(bm25, "stash my changes")   # rounded
[1.08, 0.39, 0.5]
```

### BM25 in Postgres

*Optional reading: no task or quiz question needs it.*

In production you rarely write BM25 yourself. If your chunks live in Postgres
(as in *Vector databases*), its built-in **full-text search** does the keyword
side: `to_tsvector('english', text)` turns a text into a `tsvector` (its words,
reduced to their stems, with positions), a query becomes a `tsquery` (with
`plainto_tsquery` or `websearch_to_tsquery`, which never fails on odd input),
`@@` keeps the rows that match, and `ts_rank` (or `ts_rank_cd`, which also
rewards the words being close together) scores them. A **GIN index** on the
`tsvector` column makes it fast. It isn't exactly BM25: the
[Postgres documentation](https://www.postgresql.org/docs/current/textsearch-controls.html)
says its ranking functions "do not use any global information", so there's no
IDF, and length normalisation is an option you choose. Extensions add true
BM25 to Postgres. Either way, you'd fuse its ranking with pgvector's the same
way you're about to.

## Hybrid search: reciprocal rank fusion

**Hybrid search** runs both searches and combines their rankings. But a cosine
similarity (0.75) and a BM25 score (1.08) aren't on the same scale, so you can't
just add them. **Reciprocal rank fusion** (RRF) ignores the scores and uses only
the **ranks**: each chunk gets, from each ranking it's in,

```
1 / (k + rank)
```

with ranks counting from 1, and the fused ranking sorts by the sum. k = 60 is
the constant from the paper that introduced RRF (Cormack, Clarke and Büttcher,
2009), and the usual default: their pilot runs showed "that k = 60 was
near-optimal, but that the choice was not critical". A big k makes rank 1 and
rank 5 worth almost the same, so a chunk that both searches rank fairly high
beats a chunk that only one search ranks first. Two rankings of four ids:

```python
>>> rrf([["a", "b", "c"], ["c", "a", "d"]])
['a', 'c', 'b', 'd']
```

`a` gets 1/61 + 1/62, `c` gets 1/63 + 1/61, `b` only 1/62, `d` only 1/63. `a`
and `c` are in both, so they come first.

Your `hybrid_search` takes the top 50 (`DEPTH`) of each search, and fuses them.
BM25 leaves out chunks that score 0 (they share no word with the question), so
a question with few matching words doesn't pull random chunks into the fusion.

## Reranking with a cross-encoder

Your embedding model is a **bi-encoder**: it turns the question into a vector,
and each chunk into a vector, **separately**. The chunks' vectors are computed
once, ahead of time, so a search only embeds the question and compares
vectors: very fast, even over millions of chunks. But the model never sees the
question and the chunk together.

A **cross-encoder** reads the question and one chunk **together**, as one
input, and gives back one score: how well this chunk answers this question.
Reading them together, it can tell "how do I undo a pushed commit" from "how do
I undo a commit I haven't pushed". It's more accurate, and much slower: it
needs one run of the model per (question, chunk) pair, at search time, and
nothing can be computed ahead. Scoring all 300 chunks for every question would
be 300 model runs per question.

So you use both, in two stages:

1. The **first stage**, vector search, quickly picks 20 candidates
   (`CANDIDATES`).
2. The **reranker**, the cross-encoder, scores those 20, and you keep the best
   5.

The reranker can only reorder what the first stage found: if the right chunk
isn't in the 20, it's lost. That's why the first stage should be good at
**recall** at 20, and the reranker at the order of the top.

![The owl librarian has just dropped a quick, rough stack of books on a table, and a careful reader at a lectern reads each one with the question and stands the best five in order, while one book the owl never fetched glows unseen on a high shelf: the reranker reads the candidates closely, but it can only reorder what the first search found.](images/the-careful-reader.webp)

Your reranker is `cross-encoder/ms-marco-MiniLM-L6-v2`, a small model (22.7
million parameters) trained on MS MARCO, a big set of real search queries and
the passages that answer them. `load_reranker()` loads it, and `.predict()`
scores a list of (question, text) pairs:

```python
>>> load_reranker().predict([
...     ("How do I undo a commit I already pushed?", "Use git revert: it adds a new commit that reverses the old one."),
...     ("How do I undo a commit I already pushed?", "A branch is a label that points at a commit."),
... ])   # rounded
[-3.83, -9.31]
```

The scores aren't probabilities, and they're often negative: only their
**order** matters. Higher is a better answer.

## The held-out set, once

After Task 5, you've chosen a pipeline, and you score the held-out set: the 13
other questions, never looked at during tuning. You score it **once**, and you
don't change anything because of it. If you tuned again and scored again, it
would become a second dev set, and you'd have no honest number left.

`tune.py --held-out` scores both the baseline and your final pipeline on it,
records them in `results.json`, and refuses to run a second time. (The one
exception: if a bug in your code, not a wish to tune more, spoiled the run,
delete the `"held_out"` part of `results.json`, fix the bug, and run it again.)

## Query rewriting

Learners ask in their own words: "Where can I put my unfinished changes before
switching branches?" The lesson that answers says `git stash`. Vector search
bridges some of that gap; a model can bridge more. **Query rewriting** asks a
model to turn the question into a search query, in the words a lesson that
answers it would use:

```
Where can I put my unfinished changes before switching branches?
  -> git stash save uncommitted changes before switching branch
```

It costs one model call per question, before the search: time and tokens. And
watch out for what it really does. The model adds words it **already knows**
belong to the answer (`git stash`), so rewriting works best for questions the
model could answer anyway, and it can add a wrong word just as confidently. A
model's reply also needs cleaning: some put the query in quotes, or add a
sentence of explanation, whatever the prompt says. You keep the first line
that isn't blank, without quotes, and fall back to the question if the reply
is empty.

## Choosing an embedding model

Your search uses `BAAI/bge-small-en-v1.5`. In Task 7 (optional) you'll try
`sentence-transformers/all-MiniLM-L6-v2` instead. How do you choose one?

- **Benchmarks.** [MTEB](https://github.com/embeddings-benchmark/mteb), the
  Massive Text Embedding Benchmark, scores models on many tasks, retrieval
  among them, and its leaderboard ranks them. Look at the **retrieval** scores,
  not the average. A benchmark is other people's data, though: the only
  numbers that decide are your own eval's.
- **Size.** Both models here are small (about 22 to 33 million parameters),
  and run on a laptop's CPU. Bigger models usually score better, and are
  slower and need more memory, at indexing and for every question.
- **Dimensions.** Both give 384 numbers per text. More dimensions can hold more
  meaning, and cost more storage and slower comparisons: a million chunks of
  384 float32 numbers take about 1.5 GB.
- **Input length.** A model reads only so much of each text: bge-small reads
  512 tokens, all-MiniLM-L6-v2 256 word pieces, and silently ignores the rest.
  Your chunks must fit.
- **Licence.** bge-small is MIT, all-MiniLM-L6-v2 is Apache 2.0: both allow
  commercial use. Check every model's licence on its model card before you
  ship it.
- **Cost and privacy.** A local model costs only your hardware, and your text
  never leaves your machine. An API model costs per token, sends your text to
  the provider, and can be retired by them: and changing the model means
  embedding every chunk again, because two models' vectors can't be compared.

## Real models

The checks only ever use the fake model, but your code works with any provider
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
it. Only the rewriting uses the model: the search, the reranker and the
metrics all run on your computer.

A real key is a secret: it stays in `.env`, which Git ignores. Never paste it
into your code, a commit, or a chat. If a key ever gets committed, delete it
from the file and commit, and treat the key as leaked even if you never pushed:
the old commit still holds it, in your Git history. Delete it on the
provider's website, and make a new one.

## Functions

The rules from *Your first Python functions* still hold. Three things to know
for this module:

- **Keep the `def` lines as the starter has them.** Some functions have
  parameters with **defaults**, like
  `measure(index, cases, search_fn=vector_search, k=SEARCH_K)`. The checks pass
  other values too, like `k=3`: use the parameters in your code, not the
  constants. Don't change the constants at the top of the file either: the
  lesson's numbers depend on them.
- **A function can be a value.** `search_fn` is a search function, passed in:
  `measure(index, dev, bm25_search)` measures BM25. Inside `measure`, you call
  it like any function: `search_fn(index, question, k)`. Note there are no
  brackets after `bm25_search` when you pass it: you pass the function, not its
  result.
- **`return` gives a value back**; `print()` only shows it. Every function
  here returns its result.

## Try your function

Run every experiment you've written so far:

```bash
uv run python work/llm-retrieval-tuning/tune.py
```

It runs each task's experiments in order, prints their lines, saves every
result in `results.json`, and says which task comes next. The first run of each
new chunking embeds its chunks, which takes a while (a few minutes for
everything, on a Codespace). After that, every chunk's vector comes from the
cache, in `.cache/course-embeddings/` in the course folder, and a run takes
seconds. (The cache is safe to delete: it fills up again.)

To try one function on its own, open the prompt with your file loaded:

```bash
uv run python -i work/llm-retrieval-tuning/tune.py
```

Everything in `tune.py` is ready to use, and so is everything it imports from
`index.py` and `evals.py`. For example:

```python
>>> lessons = load_lessons()
>>> [lesson["slug"] for lesson in lessons][:3]
['git-commits', 'git-branches', 'git-undo']
```

The prompt loads your file **once**, when it starts. After you edit and save
`tune.py`, type `exit()` and run the same command again (the Up arrow key brings
it back). The new prompt has forgotten every name you typed, like `index` or
`dev`, so each task's example starts with the lines that make them again.

Don't leave test lines like `print(chunk_words(...))` at the bottom of
`tune.py`. The checks load your whole file, and a stray line runs as soon as it
loads.

## Reading an error

Read a traceback from the bottom up: the last line says **what** went wrong,
the `File` lines above it say **where**. These are the ones you'll meet:

| Last line | What it usually means |
|---|---|
| `NotImplementedError` | A function you call isn't written yet. The traceback's last `File` line names it. |
| `TypeError: vector_search() missing 1 required positional argument: 'k'` | Pass all three: `search_fn(index, question, k)`. |
| `ValueError: too many values to unpack (expected 2)` | You unpacked chunks as `(score, chunk)` pairs. Only `search()` gives pairs; your searches give chunks. |
| `TypeError: '<' not supported between instances of 'dict' and 'dict'` | You sorted `(score, chunk)` pairs, and two scores tied, so Python compared the chunks. Sort the positions by score instead: `sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)` (Task 4, step 3). |
| `KeyError: 'bm25'` | `bm25_search` needs `index["bm25"]`, which only the Task 4 indexes have: `index["bm25"] = bm25_index(index["chunks"])`. |
| `NameError: name 'index' is not defined` (or `'dev'`) | You restarted the prompt, so the names you typed earlier are gone. Type the task's setup lines again. |
| `httpx.ConnectError: [Errno 111] Connection refused` | In Task 6: nothing is listening there. Is the fake model running in your second terminal? (The `Errno` number varies: 61 on a Mac.) |
| `The model call failed: the model API answered 502: ... course live couldn't reach localhost:11434: [Errno 111] Connection refused` | Connection refused on port 11434, in Task 6 with Ollama: Ollama isn't running on the machine your code runs on. Start it (`ollama serve` in another terminal), and in a Codespace, install it there (see Task 6). |
| `LLM_BASE_URL, LLM_API_KEY, LLM_MODEL isn't set` | There's no `.env` in `work/llm-retrieval-tuning/`: copy `.env.example` to `.env`. |
| Every rewritten query is `course lessons search` | The fake model on port 8100 is another module's, or your system prompt isn't `REWRITE`. Stop the other one and start this one (see *Start the fake model*). |
| `the model API answered 401: ...` | No key, or a wrong one: check `LLM_API_KEY` in the `.env` your run uses. |
| `the model API answered 402: ...` | The key's project has billing turned on but no credit. Make a key in a new project, on the free tier. |
| `the model API answered 429: ...` | A free tier allows only so many requests a minute, and `chat()` already waited and tried again five times. Wait a minute (or until tomorrow, for a daily limit), then run it again. |
| `ModuleNotFoundError: No module named 'sentence_transformers'` | The retrieval packages aren't installed (a plain `uv sync` removes them). In the course folder: `uv sync --group retrieval`. |

## Your project

You'll tune the search in `work/llm-retrieval-tuning/tune.py`. Your folder has:

- `index.py` and `evals.py`: given code (see *The search you're tuning*).
- `test_set.jsonl`: the 30 questions, all labelled.
- `tune.py`: the starter. At the top, the settings (`SEARCH_K`,
  `WORD_SETTINGS`, `K1`, `B`, `RRF_K`, `CANDIDATES`...) and the `REWRITE`
  prompt; then the functions you write; at the bottom, ready-made code: the
  model call, the experiment log, and the report.

`tune.py` records every result in `work/llm-retrieval-tuning/results.json`: the
**experiment log**. Each result has its recall@1, @3 and @5, its MRR, the rank
of each question's chunk, and, for an experiment, its flips and its verdict.
The checks read it, so commit it with your code, and never edit it by hand: run
`tune.py` again instead.

**Before you start: the last required task needs a real model.** Tasks 1 to 5
run on your computer only, and Task 6 rewrites the questions with a real model:
the module isn't complete without it. For that you need either a free API key
(Google Gemini or OpenRouter: a sign-up in the browser, no card) or Ollama,
which runs a small model on the machine your code runs on, with no key (a
download of about 2 GB). Task 6 walks you through both.

You started the module at the top of this lesson. (If not, run
`uv run course start llm-retrieval-tuning` now.)

**First, the quiz.** Answer the questions in
`work/llm-retrieval-tuning/quiz.yaml`, then check it:

```bash
uv run course check llm-retrieval-tuning
```

The project is only graded once the quiz passes. Wrong answers come with a link
to the section to re-read.

**How every task works.** Each function you write has `raise
NotImplementedError` ("not written yet") inside. Keep the `def` lines as they
are. After each task, **save** the file, **run** `tune.py` (see *Try your
function*), then **check**:

```bash
uv run course check llm-retrieval-tuning
```

The checks don't use your fake model or your `.env`: they start their own fake
model. They embed the baseline's chunks once per check (from your cache, after
your first run), so a check takes a minute or two. Each task gets a ✓ when its
checks pass. The checker points at the next unfinished task and explains what's
wrong.

### Task 1: A baseline

Before you change anything, measure the search as it is. Write two functions.

1. `vector_search(index, question, k)`: the search you're tuning, as a
   **search function**. Every search function in this module takes the same
   three arguments, and gives back a list of chunks, best first, **without**
   scores. So: `search(index, question, k)`, and keep only the chunks:
   `[chunk for score, chunk in search(index, question, k)]`.
2. `measure(index, cases, search_fn=vector_search, k=SEARCH_K)`: for each
   case, search with `search_fn(index, case["question"], k)`, and find the rank
   of its first relevant chunk with `first_relevant_rank(chunks, case)`. Keep
   the ranks in a dictionary, `ranks[case["id"]] = rank`. Then give back:

   ```python
   {"recall@1": recall_at_k(ranks, 1), "recall@3": recall_at_k(ranks, 3),
    "recall@5": recall_at_k(ranks, 5), "mrr": mean_reciprocal_rank(ranks),
    "ranks": ranks}
   ```

Try them:

```bash
uv run python -i work/llm-retrieval-tuning/tune.py
```

```python
>>> index = build_index(chunk_all(chunk_lesson))
>>> dev, held_out = split(load_test_set())
>>> dev = answerable(dev)
>>> show(vector_search(index, "How do I make my own exception type?", 3))
1. python-errors#13     The rule: **catch only the errors you expect, and know w
2. python-errors#19     `class` makes a new kind of thing (you'll learn much mor
3. python-errors#39     ```python
>>> result = measure(index, dev)
>>> round(result["recall@5"], 2), round(result["mrr"], 2)
(0.85, 0.51)
>>> result["ranks"]
{'q20': 1, 'q15': None, 'q11': 5, 'q27': 1, 'q07': None, 'q06': 2, 'q12': 3, 'q16': 3, 'q10': 1, 'q26': 2, 'q30': 1, 'q22': 2, 'q17': 4}
```

(`answerable` keeps the cases that have a lesson: the questions with no lesson
can't be found by any search.) The same numbers as in *Evals 1: test sets and
metrics*: the same search, the same questions. Now run the report:

```bash
uv run python work/llm-retrieval-tuning/tune.py
```

```
The dev set: 13 questions with a lesson

baseline           recall@5 0.85 ± 0.10   recall@1 0.31   MRR 0.51   256 chunks

Task 2 isn't written yet.
```

It saved the baseline in `results.json`. Check, commit and push:

```bash
uv run course check llm-retrieval-tuning
git add work/llm-retrieval-tuning
git commit -m "llm-retrieval-tuning: measure the baseline"
git push
```

(`git add` on the folder adds your code and `results.json`. Git skips the
`.env`, because `.gitignore` covers it.)

### Task 2: Chunk size and overlap

Cut the lessons into chunks of a number of words, with overlap, and compare
three settings with the baseline. Write two functions.

1. `chunk_words(lesson, size, overlap)` (see *Chunk size and overlap*):
   - `words = lesson["text"].split()` (any spaces or new lines between words).
   - Start at `start = 0`. Take `" ".join(words[start:start + size])` as a
     chunk's text.
   - If `start + size >= len(words)`, that chunk reached the last word: stop.
     Otherwise move on: `start += size - overlap`, and take the next.
   - Give back `make_chunks(lesson, texts)`.
2. `verdict(before, after, k=5)` (see *A real gain, or noise?*). `before` and
   `after` are two results' `"ranks"`, on the same questions.
   - `fixed, broken = flips(found(before, k), found(after, k))`. (`found()` is
     ready-made: `{id: True if found in the top k}`.)
   - If `coin_chance(len(fixed), len(broken)) < 0.05`, give back
     `"beats the noise"` when more were fixed than broken, else `"worse"`.
   - Otherwise, `"no real change"`.

Try them:

```bash
uv run python -i work/llm-retrieval-tuning/tune.py
```

```python
>>> mini = {"slug": "mini", "title": "Mini", "track": "Test", "text": "one two three four five six seven eight nine ten"}
>>> [chunk["text"] for chunk in chunk_words(mini, 4, 1)]
['one two three four', 'four five six seven', 'seven eight nine ten']
>>> before = {"q01": 1, "q02": 7, "q03": 2, "q04": None, "q05": 4, "q06": 9, "q07": None, "q08": 3}
>>> after = {"q01": 1, "q02": 2, "q03": 2, "q04": 5, "q05": 1, "q06": 3, "q07": 4, "q08": 2}
>>> flips(found(before, 5), found(after, 5))
(['q02', 'q04', 'q06', 'q07'], [])
>>> verdict(before, after)
'no real change'
```

4 fixed and none broken, and still no real change: `coin_chance(4, 0)` is
0.125, so a change that does nothing gives that one time in 8. Now run the
report (the first run embeds three new chunkings, so give it a few minutes):

```bash
uv run python work/llm-retrieval-tuning/tune.py
```

```
The dev set: 13 questions with a lesson

baseline           recall@5 0.85 ± 0.10   recall@1 0.31   MRR 0.51   256 chunks

words 100/0        recall@5 0.46 ± 0.14   recall@1 0.38   MRR 0.44   284 chunks
                   fixed none; broken q06, q10, q17, q20, q26: no real change
                   no chunk holds the whole phrase of q26
words 100/25       recall@5 0.62 ± 0.13   recall@1 0.23   MRR 0.39   373 chunks
                   fixed none; broken q06, q10, q26: no real change
words 200/50       recall@5 0.69 ± 0.13   recall@1 0.15   MRR 0.40   188 chunks
                   fixed q07; broken q10, q26, q30: no real change

Task 3 isn't written yet.
```

**What to notice**

- **Every setting looks worse, and none is "worse".** 100 words with no
  overlap broke 5 questions and fixed none: `coin_chance(0, 5)` is 0.0625,
  just above the line. Close, but the rule is the rule: you set it before you
  looked, so that you can't bend it afterwards.
- **A cut through the label.** With 100 words and no overlap, the phrase of
  `q26` (`Some files should never be committed`) is cut across two chunks, so
  no search can ever find it. Overlap of 25 words fixes that: the phrase is
  whole in the next chunk.
- **Word windows ignore the lessons' structure.** The baseline packs whole
  paragraphs; a window of words cuts through paragraphs, code examples and
  sentences. That's the next task's idea.

So the baseline stays. Check, commit and push:

```bash
uv run course check llm-retrieval-tuning
git add work/llm-retrieval-tuning
git commit -m "llm-retrieval-tuning: chunk size and overlap"
git push
```

### Task 3: Structure-aware chunks

Cut the lessons at their headings, and give each chunk a contextual header.
Write two functions.

1. `split_sections(lesson)` (see *Headings, not code comments*): give back a
   list of `(heading, text)` pairs, in order.
   - Start with `heading = lesson["title"]`, an empty list of lines, and
     `in_code = False`.
   - For each line of `lesson["text"].splitlines()`:
     - if `line.lstrip().startswith("```")`, flip `in_code`;
     - if you're not in a code block and `re.match(r"#{1,6} ", line)`, a new
       section starts: if the lines so far hold any text, add
       `(heading, "\n".join(lines).strip())`; then the new heading is the line
       without its `#`s, `line.lstrip("#").strip()`, and the lines start over,
       empty;
     - add the line to the lines (the heading's own line too: it's the first
       line of its section).
   - At the end, add the last section the same way.
2. `chunk_sections(lesson, max_chars=SECTION_CHARS, header=False)`:
   - Keep two lists, side by side: `texts`, the chunks' texts, and
     `headings`, the heading of each text's section.
   - For each `(heading, text)` of `split_sections(lesson)`: if the text has at
     most `max_chars` characters, it's one piece; if it's longer, its pieces
     are `pack(split_sentences(text), max_chars, " ")`. For each piece, add the
     piece to `texts`, and the section's heading to `headings`.
   - `chunks = make_chunks(lesson, texts)` (it takes plain texts). With
     `header=True`, go through the chunks and their headings together,
     `for chunk, heading in zip(chunks, headings):`, and give each chunk
     `chunk["header"] = lesson["title"] + SEPARATOR + heading`.
   - Give back the chunks.

Try them:

```bash
uv run python -i work/llm-retrieval-tuning/tune.py
```

````python
>>> sample = {"slug": "sample", "title": "A sample lesson", "track": "Test",
...           "text": "# A sample lesson\n\nThe intro.\n\n## Saving work\n\nCommit often.\n\n```bash\n# a comment, not a heading\ngit commit\n```\n\n## Undoing work\n\nUse git revert."}
>>> split_sections(sample)
[('A sample lesson', '# A sample lesson\n\nThe intro.'), ('Saving work', '## Saving work\n\nCommit often.\n\n```bash\n# a comment, not a heading\ngit commit\n```'), ('Undoing work', '## Undoing work\n\nUse git revert.')]
>>> [chunk["header"] for chunk in chunk_sections(sample, header=True)]
['A sample lesson › A sample lesson', 'A sample lesson › Saving work', 'A sample lesson › Undoing work']
>>> undo = next(lesson for lesson in load_lessons() if lesson["slug"] == "git-undo")
>>> chunks = chunk_sections(undo, header=True)
>>> chunks[8]["id"], chunks[8]["header"]
('git-undo#8', 'Undo anything: reflog and cherry-pick › If a cherry-pick hits a conflict')
````

Three sections, and `# a comment, not a heading` stayed inside its code block.
Run the report:

```bash
uv run python work/llm-retrieval-tuning/tune.py
```

```
...
sections           recall@5 0.69 ± 0.13   recall@1 0.46   MRR 0.57   300 chunks
                   fixed q15; broken q06, q16, q26: no real change
sections + header  recall@5 0.69 ± 0.13   recall@1 0.54   MRR 0.64   300 chunks
                   fixed q15; broken q06, q16, q26: no real change

Task 4 isn't written yet.
```

(The `...` stands for the lines of Tasks 1 and 2, which every run prints
again.)

**What to notice**

- **Sections fixed `q15`**: `## Your own kind of error` is one chunk now, the
  phrase and the example together. They broke three others at recall@5.
- **The first place may have got better.** recall@1 went from 0.31 to 0.54
  with headers (3 more of the 13 questions found first), and MRR from 0.51 to
  0.64. The headers alone account for one of those questions (sections
  without them: 0.46). One question is noise until more questions say
  otherwise, so read it as a hypothesis: a header tells the search what a
  chunk is about.
- **Still no real change**, at recall@5. The baseline finds 11 of the 13, so
  there's little room to gain there (see *A real gain, or noise?*). You'll keep
  sections with headers for the next tasks: they have the best MRR so far, and
  in Task 5 the reranker reads them. That's a judgement, and the held-out set
  will test it.

Check, commit and push:

```bash
uv run course check llm-retrieval-tuning
git add work/llm-retrieval-tuning
git commit -m "llm-retrieval-tuning: structure-aware chunks"
git push
```

### Task 4: Hybrid search

Write BM25 by hand, and fuse it with vector search. Five short functions.

1. `bm25_index(chunks)`: count everything once, for every search after.
   - For each chunk: `Counter(tokenize(search_text(chunk)))` (the header's
     words count too), and its length, the sum of its counts.
   - `df`: a `Counter` of how many chunks each word is in. Update it with each
     chunk's words, **once** per chunk: `df.update(counts.keys())`.
   - Give back `{"counts": [...], "lengths": [...], "average": sum(lengths) / len(lengths), "df": df, "n": len(chunks)}`.
2. `bm25_scores(bm25, query, k1=K1, b=B)`: one score per chunk, in chunk
   order (see *Keyword search: BM25*). For each chunk, add up, for each word in
   `set(tokenize(query))` that's in the chunk (`tf = counts[word]`, more than
   0): `idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * length / average))`,
   with `idf = math.log(1 + (n - df + 0.5) / (df + 0.5))`. The `set` counts a
   word that's twice in the query once.
3. `bm25_search(index, question, k)`: score every chunk with
   `scores = bm25_scores(index["bm25"], question)`, sort the chunks by score,
   highest first, leave out the ones that score 0, and give back the first
   `k`. The scores are in a list of their own, so sort the chunks' **positions**
   by their scores:
   `order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)`,
   then `[index["chunks"][i] for i in order if scores[i] > 0][:k]`. (Sorting
   `(score, chunk)` pairs instead crashes as soon as two scores tie: Python
   then compares the chunks, and can't put two dictionaries in order. Sorting
   positions keeps tied chunks in their first order.)
4. `rrf(rankings, k=RRF_K)` (see *Hybrid search: reciprocal rank fusion*): a
   dictionary `fused` of scores; for each ranking,
   `for rank, chunk_id in enumerate(ranking, start=1):` add `1 / (k + rank)` to
   that id's score (`fused.get(chunk_id, 0)` for the first time). Give back the
   ids sorted by score, best first:
   `sorted(fused, key=lambda chunk_id: fused[chunk_id], reverse=True)`.
5. `hybrid_search(index, question, k)`: `vector_search` and `bm25_search`, each
   with `DEPTH` results; their ids, fused with `rrf([vector_ids, bm25_ids])`;
   give back the chunks of the first `k` ids (a dictionary
   `{chunk["id"]: chunk}` finds a chunk by its id).

Try them, with the three documents of *BM25 on three documents*:

```bash
uv run python -i work/llm-retrieval-tuning/tune.py
```

```python
>>> docs = [{"id": "d1", "text": "git stash saves your changes"},
...         {"id": "d2", "text": "git commit saves a snapshot of your changes in history"},
...         {"id": "d3", "text": "the stash is a hidden shelf"}]
>>> bm25 = bm25_index(docs)
>>> bm25["lengths"], bm25["average"], bm25["df"]["stash"], bm25["df"]["changes"]
([5, 10, 6], 7.0, 2, 2)
>>> [round(score, 2) for score in bm25_scores(bm25, "stash my changes")]
[1.08, 0.39, 0.5]
>>> rrf([["a", "b", "c"], ["c", "a", "d"]])
['a', 'c', 'b', 'd']
```

Run the report:

```bash
uv run python work/llm-retrieval-tuning/tune.py
```

```
...
BM25               recall@5 0.54 ± 0.14   recall@1 0.46   MRR 0.51   300 chunks
                   fixed q15; broken q06, q16, q20, q22, q26: no real change
hybrid             recall@5 0.62 ± 0.13   recall@1 0.54   MRR 0.59   300 chunks
                   fixed q15; broken q06, q16, q20, q26: no real change

Task 5 isn't written yet.
```

Both run on the sections with headers, so compare them with that line too
(recall@5 0.69, MRR 0.64).

**What to notice**

- **Keyword search alone is weak here.** The questions are in a learner's
  words ("cancel a merge that went wrong"), and the lessons in the course's
  ("`git merge --abort`"): few rare words in common. BM25 shines on questions
  that name the exact thing: an error message, a command, a function name.
- **Part of it may be the tokenizer.** `tokenize()` has no stemming, so a
  question that says "stashing" never matches a lesson's "stash" (see
  *Keyword search: BM25*). A stemmer would be the next experiment for BM25.
- **Hybrid didn't beat vector search** on these chunks: MRR 0.59 against
  0.64, a difference 13 questions can't tell from noise either. One likely
  reason: fusion helps when both searches are good in different places, and
  here BM25 is weak almost everywhere. That's a lead about **this** data, not
  a rule: on a corpus of code, logs or product names, hybrid often wins.
- So, on this thin evidence, vector search on the sections with headers stays
  the first stage. Task 5 builds on that.

Check, commit and push:

```bash
uv run course check llm-retrieval-tuning
git add work/llm-retrieval-tuning
git commit -m "llm-retrieval-tuning: BM25 and hybrid search"
git push
```

### Task 5: Rerank

Rerank the first stage's 20 candidates with the cross-encoder and keep the
best; look at a question it still misses; pick your final pipeline; then score
the held-out set, once. Write two functions: `rerank_search` first, and
`final_choice` (two lines) when you've looked.

`rerank_search(index, question, k, first_stage=vector_search)` (see
*Reranking with a cross-encoder*):

- `candidates = first_stage(index, question, CANDIDATES)`.
- Score each candidate:
  `scores = load_reranker().predict([(question, search_text(chunk)) for chunk in candidates])`.
  The reranker reads `search_text(chunk)`, so it sees the header too.
  (`load_reranker()` loads the model the first time only, and hands back the
  same one after that.)
- Sort the candidates by their scores, highest first, and give back the first
  `k`. One way: `order = sorted(range(len(candidates)), key=lambda i: scores[i], reverse=True)`,
  then `[candidates[i] for i in order[:k]]`.

Try it:

```bash
uv run python -i work/llm-retrieval-tuning/tune.py
```

```python
>>> index = final_index()
>>> show(vector_search(index, "How do I make my own exception type?", 3))
1. python-errors#9      And every one of them is a kind of `Exception`.
2. python-errors#21     ## Your own kind of error
3. python-errors#7      ## Common exception types
>>> show(rerank_search(index, "How do I make my own exception type?", 3))
1. python-errors#21     ## Your own kind of error
2. python-errors#7      ## Common exception types
3. python-errors#3      ## Errors so far
```

`final_index()` is ready-made: the sections with headers, and their BM25
counts. The first time, the reranker loads (a few seconds; the `HF_TOKEN`
warning is harmless here too). It moved the section that answers the question
to the top. Run the report:

```bash
uv run python work/llm-retrieval-tuning/tune.py
```

```
...
rerank             recall@5 0.92 ± 0.07   recall@1 0.54   MRR 0.66   300 chunks
                   fixed q07, q15; broken q06: no real change

Task 7 (optional) isn't written yet.
```

The best recall@5 and MRR in the report (recall@1 ties with sections and a
header), and still no real change: 2 fixed and 1 broken.

Does the reranker need the sections? Try it on the baseline's chunks. Open the
prompt again (`exit()` first, if it's still open from before):

```bash
uv run python -i work/llm-retrieval-tuning/tune.py
```

```python
>>> dev, held_out = split(load_test_set())
>>> dev = answerable(dev)
>>> baseline = build_index(chunk_all(chunk_lesson))
>>> result = measure(baseline, dev, rerank_search)
>>> round(result["recall@5"], 2), round(result["mrr"], 2)
(0.77, 0.45)
```

Lower than the baseline without the reranker (0.85 and 0.51), by one question
at recall@5: a lead, not a result. One hypothesis: the reranker reads a whole
topic with a header that names it better than a chunk cut from the middle of
one. Thirteen questions can't tell that from luck; more questions could.

**Look at a miss.** Your reranked pipeline still misses one dev question at
recall@5, `q06`. Before you pick anything, look at what it finds instead. At
the same prompt:

```python
>>> index = final_index()
>>> case = next(case for case in dev if case["id"] == "q06")
>>> case["question"], case["lesson"], case["phrase"]
('I ran git reset --hard and lost a commit. How do I get it back?', 'git-undo', "Git's flight recorder")
>>> show(rerank_search(index, case["question"], 5))
1. git-undo#2           ## git reset --hard moves the pointer
2. git-undo#22          ### Task 2: Rescue the secret sauce
3. git-undo#18          ## Your project
4. git-undo#13          Run:
5. git-undo#21          You're still inside
>>> first_relevant_rank(vector_search(index, case["question"], 50), case)
22
```

The right lesson, the wrong sections. The question names what went wrong
(`reset --hard`, a lost commit), and the section about `reset --hard` comes
first. The answer is in the section *The reflog: Git's flight recorder*, and
the first stage ranks it 22nd: the reranker only reads the top 20, so it never
saw it. Two hypotheses you could test next: more candidates for the reranker,
or a query in the answer's words, like "git reflog" (Task 6 tries that). Each
miss you read like this suggests the next experiment.

**Pick your final pipeline.** Write the second function:

`final_choice()`: give back the name of the experiment you pick, exactly as
the report writes it (`"baseline"`, `"sections + header"`, `"hybrid"`...), and
one line on why: `return "...", "..."`. Nothing beat the noise, so weigh what
you have: which line is best or tied on each measure, whether each part has a
reason you can state, and what published work says. Write the reason for
someone reading `results.json` later, you included. `tune.py --held-out`
scores the pipeline you pick, records your choice and your reason, and Task 6
runs on it too.

This lesson picks `"rerank"`: sections with headers, vector search for 20
candidates, the reranker for the top 5. Not because it beat the noise (nothing
did), but because it's the best or tied on every measure of the dev set, each
part has a reason you can state, and published work points the same way. The
outputs below and in Task 6 are for that pick: with another, your `final`
lines will differ, and that's fine. The held-out set is where your judgement
meets questions you've never tuned on. **Score it, once**:

```bash
uv run python work/llm-retrieval-tuning/tune.py --held-out
```

```
The held-out set: 13 questions with a lesson, scored once
Your final pipeline: rerank

baseline           recall@5 0.62 ± 0.13   recall@1 0.15   MRR 0.35
final              recall@5 0.85 ± 0.10   recall@1 0.46   MRR 0.62
                   fixed q09, q14, q18, q19; broken q04: no real change
```

**What to notice**

- **The held-out baseline is lower** than the dev one (0.62 against 0.85): a
  different 13 questions, and the noise you've been measuring all along.
- **The same direction**: the reranked pipeline gained on every measure, on
  questions it was never tuned on. 4 fixed and 1 broken is still no real
  change (`coin_chance(4, 1)` is 0.375), so 26 questions in all can't prove
  it. The honest summary: "promising, not proven; we need more questions". On
  a real project, that's your next task: label 100 more questions.

Run it a second time, and it refuses: you've had your one look. (The report
of `tune.py` names Task 7 as the next one, because it's the next experiment in
the file. It's optional: the next required step is Task 6.)

Check, commit and push:

```bash
uv run course check llm-retrieval-tuning
git add work/llm-retrieval-tuning
git commit -m "llm-retrieval-tuning: rerank, and score the held-out set"
git push
```

### Task 6: Run it on a real model

The last required task: query rewriting (see *Query rewriting*), first on the
fake model, then on a real one. Write two functions.

1. `rewrite_query(question)`:
   - Send two messages with the ready-made `chat(messages)`: a system message
     with `REWRITE` (the prompt at the top of your file), and a user message
     with the question. `chat()` gives back the reply's text, and already
     waits and tries again when the API answers 429.
   - Clean the reply: keep its first line that isn't blank, `.strip()` the
     spaces, then `.strip('"')` the quotes.
   - Give back the query, or the question itself if nothing is left.
2. `rewritten_cases(cases)`: for each case, a copy, `new = dict(case)`, with
   `new["question"] = rewrite_query(case["question"])`. Give back the list of
   copies. (Copies, so the original questions stay as they were: you compare
   the two.)

With the fake model running (see *Start the fake model*) and your `.env`
made:

```bash
uv run python -i work/llm-retrieval-tuning/tune.py
```

```python
>>> rewrite_query("How do I make my own exception type?")
'custom exception class inherits from Exception, raise'
>>> rewrite_query("Where can I put my unfinished changes before switching branches?")
'git stash save uncommitted changes before switching branch'
```

The fake sends the second one in quotes, and your code took them off. Now
rewrite every dev question, and measure your final pipeline (the one
`final_choice()` picks) with and without:

```bash
uv run python work/llm-retrieval-tuning/tune.py --rewrite
```

```
rate-limited (429): waiting 1 seconds, then trying again
q20: How do I cancel a merge that went wrong?
     -> git merge --abort cancel a merge with conflicts
q15: How do I make my own exception type?
     -> custom exception class inherits from Exception, raise
...
q17: When should I use a set instead of a list?
     -> set vs list unique items fast membership test

as asked           recall@5 0.92 ± 0.07   recall@1 0.54   MRR 0.66
rewritten          recall@5 0.92 ± 0.07   recall@1 0.69   MRR 0.81
                   fixed none; broken none: no real change
```

The first request was rate-limited, and `chat()` waited and tried again.
(Started the fake earlier and already ran this? Then the 429 was used up, and
you won't see that line.) The rewritten queries put the right chunk first more
often: recall@1 from 0.54 to 0.69, two questions, so a lead rather than proof.
Look at why: `git merge --abort`, `git stash`, `isinstance`. The model wrote
the **answer's** words into the query, words the learner didn't know. That's
the strength of rewriting, and its risk: a model that knows the wrong answer
searches for it.

Check, commit and push your code:

```bash
uv run course check llm-retrieval-tuning
git add work/llm-retrieval-tuning
git commit -m "llm-retrieval-tuning: query rewriting"
git push
```

Now run it on a real model. The checks can't call one (they have no key, and a
real model's replies change every run), so this part is checked through a
**record**. `uv run course live llm-retrieval-tuning` runs
`tune.py --rewrite` on your real model, through a small recorder on your
computer, and writes `work/llm-retrieval-tuning/live_run.json`. For each request
it records the status, the model, the tokens used, and the first 300
characters of the reply. It never records your key, or the messages you sent.

It rewrites the 13 dev questions: 13 short requests, within the free tiers'
limits, and `chat()` waits and tries again when it hears 429.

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
   `curriculum.toml` (not the one in `work/llm-retrieval-tuning/`: that one
   stays on the fake model). If you made it in an earlier module, it's already
   there. If not, make it by copying the example, and check that Git ignores it
   **before** your key goes in. In the course folder:

   ```bash
   cp work/llm-retrieval-tuning/.env.example .env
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
   uv run course live llm-retrieval-tuning
   ```

   It runs `uv run python work/llm-retrieval-tuning/tune.py --rewrite`, shows
   what it printed, then a summary: how many requests, which model, how many
   tokens.
4. **Compare it with the fake.** Read the real model's queries next to the
   fake's. Are they the words a lesson would use? Did any add a wrong command?
   Did recall@1 and MRR move, and is it a real change?
5. **Commit the record**, check, and push. The run also saved the real
   model's result in `results.json`, so add the whole folder (Git still skips
   your `.env`):

   ```bash
   git add work/llm-retrieval-tuning
   git commit -m "llm-retrieval-tuning: rewrite queries with a real model"
   uv run course check llm-retrieval-tuning
   git push
   ```

   The check wants 13 answered requests (`"status": 200` in the record), each
   with your two messages.

If the run stops with 429 even after `chat()`'s retries, the free tier's limit
was hit: wait a minute (or until tomorrow, for a daily limit) and run it again.
401 or 403 means the key is wrong. Any other status: read the message the
provider sent, which the run prints.

**What to notice**

- **Real models talk more.** Some add a line of explanation, or quotes, or
  "Search query:" in front, whatever the prompt says. Your cleaning handles
  the first two; read the record's replies to see what else you'd need.
- **Each question costs a call.** In a real bot, rewriting adds a model call,
  and its wait, before every search. Measure whether it's worth it, like any
  other change.
- **Run it twice, and it can change.** A real model may rewrite a question
  differently the second time, even at temperature 0, and the ranks move with
  it.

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
4. Run `uv run course live llm-retrieval-tuning`, and carry on from step 4
   above. If the run says it `couldn't reach localhost:11434`
   (`Connection refused`), Ollama isn't running on this machine: go back to
   step 1.

### Task 7: Try a second embedding model

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

Run the reranked pipeline with another embedding model,
`sentence-transformers/all-MiniLM-L6-v2` (`SECOND_MODEL` in your file), and
compare it with the reranked pipeline on bge (see *Choosing an embedding
model*). Write one function.

`second_model_result(chunks, cases)`: embed the chunks with the second model,
`index = build_index(chunks, model=SECOND_MODEL)`, and give back
`measure(index, cases, rerank_search)`. (The questions are embedded with the
index's model too: `search()` uses `index["model"]`. Vectors from two models
can never be mixed.)

Run the report. The first run embeds the 300 chunks with the new model (the
`HF_TOKEN` warning is harmless here too):

```bash
uv run python work/llm-retrieval-tuning/tune.py
```

```
...
second model       recall@5 0.92 ± 0.07   recall@1 0.54   MRR 0.67
                   fixed none; broken none: no real change
                   compared with rerank
```

The same questions found, nearly the same MRR. A hypothesis, from 13
questions: with a reranker on top, the first stage's model matters less, as
long as it gets the right chunk into the 20. Check, commit and push:

```bash
uv run course check llm-retrieval-tuning
git add work/llm-retrieval-tuning
git commit -m "llm-retrieval-tuning: try a second embedding model"
git push
```

## What you built

![Later in the library workroom, every book has a ribbon at each chapter, a logbook of experiments lies open, a magnifying glass rests set aside, and the explorer reads the question slips from a bell jar lifted only once, under a row of lamps where most glow and two stay dark: a tuned search, measured honestly.](images/what-you-built.webp)

A search you tuned the way a professional does, with a log to show for it.
The ribbons in the books are `chunk_sections` with a contextual header on each
section, and behind them runs the careful reader's pipeline: `vector_search`
fetching `CANDIDATES`, then `rerank_search` keeping the best five. The open
logbook is `results.json`: every experiment, its flips and its verdict, even
BM25 and hybrid search, the magnifying glass you tried and set aside. And the
empty bell jar is the held-out set, opened once by `tune.py --held-out`: most
lamps lit, two still dark, so promising, not proven. (If your `final_choice()`
picked another line, your shelves look a little different; the logbook and
the bell jar don't.)

**Something to think about:** your 30 questions were written by people who
knew the lessons. Real learners ask in words nobody on the team would think
of, and some ask about things no lesson covers. How would you collect your
next 100 questions so that the test set sounds like them, and not like you?
