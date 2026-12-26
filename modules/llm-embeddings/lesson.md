# Embeddings and search

Search with keywords finds the words you typed. Ask it "How do I take back a
commit?" and it misses a page that says "git revert undoes an old commit",
because "take back" isn't on it. **Embeddings** search by **meaning** instead.
An embedding model turns a text into a list of numbers, and texts that mean
similar things get similar numbers, whatever words they use.

In this module you'll build a search over this course's own lessons:

```
$ uv run python work/llm-embeddings/search.py "How do I catch an exception?"
Embedded 256 chunks in 9 seconds.
0.81  python-errors#13     The rule: **catch only the errors you expect, and know wh...
0.77  python-errors#2      An error that stops the program is called an **exception*...
0.75  python-errors#26     A catch that just prints "something went wrong", or retur...
```

Each line is a piece of a lesson (a **chunk**), with a score: the higher, the
closer its meaning to the question. The later modules *Vector databases*,
*Retrieval-augmented generation (RAG)* and *Evals 1: test sets and metrics*
(a vector database, a question-answering bot, and measuring it) all start from
the search you build here.

The model runs **on your own computer**: a small open model, downloaded once,
free to run, no key. In the last required task you'll also ask a **hosted**
embedding model, at a provider, and compare the two. For that you need a free
key of your own, or Ollama (see Task 4).

This module builds on *Your first model call* (httpx, `.env`, keys) and
*Context engineering and memory*. Start the module now, so your files are ready
while you read:

```bash
uv run course start llm-embeddings
```

The first time, it installs **PyTorch** (CPU-only) and
**sentence-transformers**, the packages that run the model: about 300 MB to
download and 1 GB on disk, once. It takes a few minutes. (PyTorch makes no
builds for Intel Macs any more, so on an Intel Mac, `course start` explains how
to use a free GitHub Codespace instead.) Then download the model itself, once:

```bash
uv run course models
```

```
Downloading the embedding model BAAI/bge-small-en-v1.5 (about 130 MB, once)...
✓ Saved BAAI/bge-small-en-v1.5 to ... (135 MB). Checks use it from there, with no network.
```

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt (run
  `uv run python` in the terminal to get it, and `exit()` to leave). The lines
  under it are what Python shows back. Lines starting with `...` are the rest
  of a block: press Enter on an empty `...` line to run the block.
- Commands like `uv ...` with no `>>>` in front: type them in the
  **terminal**. If you see `>>>`, type `exit()` first.
- Other code blocks: Python code for a file.

## What an embedding is

An **embedding** is a list of numbers that stands for the meaning of a text.
The list is also called a **vector**. An **embedding model** is a neural
network trained to make these vectors: it reads a text and gives back its
vector. The same text gets the same vector every time, on the same computer
with the same version of the model (another computer can differ in the last
few digits: see *Why the scores are rounded*).

The model was trained on millions of pairs of texts that belong together, like
a question and its answer, so that their vectors end up close, while texts
that don't belong together end up far apart. So:

- "How do I undo a commit?" and "git revert makes a new commit" get vectors
  that are **close**: they're about the same thing.
- "How do I undo a commit?" and "A dictionary maps keys to values." get
  vectors that are **far apart**.

"Close" is measured with a **similarity score**, a number that's 1 for
vectors pointing the same way and smaller the further apart they point (see
*Cosine similarity and the dot product*). To search, you embed every piece of
your documents once, then embed the question, and keep the pieces whose
vectors are closest to the question's. That's **semantic search**: search by
meaning.

An embedding model is not a chat model. It writes no text at all: text goes in,
numbers come out.

![In a domed library observatory, stars gather in amber, teal and coral clusters, and a small explorer sends up a slip of paper that becomes a new star in the amber cluster it belongs with: every text becomes a point, and texts that mean similar things land close together.](images/sky-of-meaning.webp)

## Dimensions

Each number in the vector is one **dimension**. A model always gives vectors
of the same length, whatever the text's length: a three-word question and a
whole paragraph both become 384 numbers with this module's model.

| Model | Where it runs | Numbers per vector |
|---|---|---|
| `BAAI/bge-small-en-v1.5` (this module's) | your computer | 384 |
| `nomic-embed-text` | Ollama, on your computer | 768 |
| `gemini-embedding-001` | Google, hosted | 3,072 (you can ask for fewer) |

No single number means anything you could name ("this one is about Git"). The
meaning is in the whole pattern. More dimensions can hold finer differences,
but each vector takes more memory and more time to compare. 384 is plenty for
a few hundred chunks of lessons.

The model also has a limit on its input: this one reads at most 512 tokens of
a text (about 2,000 characters of English), and silently ignores the rest. One
more reason to cut long documents into chunks.

## The model: downloaded once, pinned, on the CPU

This module's model is **BAAI/bge-small-en-v1.5**, an open model on
[Hugging Face](https://huggingface.co/BAAI/bge-small-en-v1.5), the website
where most open models are shared. Its name is the account (`BAAI`, the Beijing
Academy of Artificial Intelligence) and the model (`bge-small-en-v1.5`: small,
English, version 1.5). You run it with the **sentence-transformers** package:

```python
from sentence_transformers import SentenceTransformer

model = SentenceTransformer("BAAI/bge-small-en-v1.5",
                            revision="5c38ec7c405ec4b44b94cc5a9bb96e735b38267a", device="cpu")
```

Three things in that line matter:

- **Downloaded once, then cached.** The model is about 130 MB of numbers,
  its **weights**. The first time it's needed, sentence-transformers downloads
  it into the **Hugging Face cache**, a folder on your computer
  (`~/.cache/huggingface/hub` unless the `HF_HOME` setting says otherwise).
  Every later run reads it from there, with no network. `uv run course models`
  did that download for you. Loading it still takes a few seconds each time a
  program starts, because PyTorch and the weights must be read into memory.
  You may see a warning about **unauthenticated requests** to the HF Hub,
  saying to set a `HF_TOKEN`. Ignore it: this model is public, so no token is
  needed.
- **`revision=...` pins it.** A model on Hugging Face is a Git repository, and
  its owners can push new commits. Without `revision`, you get whatever its
  main branch holds today, and if the weights ever change, every score and
  every ranking in your project moves with them, without a word of warning.
  The revision is one commit's id, so you get exactly that version, forever:
  the same one the course's checks use. (The checks run offline, with only
  that revision downloaded, so code that doesn't pin it can't load the model
  there.) Pinning is the same idea as the lock file that pins your packages.
- **`device="cpu"`** runs it on the processor. Without it, sentence-transformers
  picks a graphics chip if it finds one (`"mps"` on an Apple-silicon Mac,
  `"cuda"` with an NVIDIA card). That's faster for big jobs, but the last
  digits come out a little different from everyone else's, and a small model
  like this one is quick enough on the CPU.

## Embedding a sentence

Try it. Start the Python prompt in the course folder, `uv run python`, and load
the model (copy the three lines; the prompt waits a few seconds while PyTorch
loads, and you may see a short `Loading weights` progress bar):

```python
>>> from sentence_transformers import SentenceTransformer
>>> model = SentenceTransformer("BAAI/bge-small-en-v1.5", revision="5c38ec7c405ec4b44b94cc5a9bb96e735b38267a", device="cpu")
>>> texts = ["How do I undo a commit?", "git revert makes a new commit", "A dictionary maps keys to values."]
>>> vectors = model.encode(texts, normalize_embeddings=True)
```

`model.encode(texts, ...)` embeds every text in the list, in one go, and gives
back one vector per text. `normalize_embeddings=True` makes each vector exactly
1 long (see *Cosine similarity and the dot product*). This model's last layer
already does that, but say it anyway: then it's true for any model you swap in.

```python
>>> type(vectors)
<class 'numpy.ndarray'>
>>> vectors.shape
(3, 384)
>>> vectors[0][:4].round(2)
array([-0.07,  0.02,  0.06, -0.03], dtype=float32)
```

The vectors come back as a **NumPy array**, not a list: the next section shows
what that is. Its **shape** says 3 rows (one per text) of 384 numbers.
`vectors[0]` is the first text's vector, and `[:4]` its first four numbers,
rounded to 2 places. (`float32` is how NumPy stores them: a decimal number in 4
bytes.)

Now compare. `@` multiplies two vectors in a way you'll meet in a moment, and
gives back their similarity:

```python
>>> round(float(vectors[0] @ vectors[1]), 2)
0.8
>>> round(float(vectors[0] @ vectors[2]), 2)
0.47
```

"How do I undo a commit?" is much closer to the sentence about git revert
(0.80) than to the one about dictionaries (0.47), though the first two share
only the word "commit". That's the whole trick.

## NumPy arrays in five minutes

**NumPy** is Python's package for working with lots of numbers at once. Its
**array** is like a list of numbers, or a list of lists, but much faster for
maths, and maths on a whole array happens to every number in it. At the same
prompt:

```python
>>> import numpy as np
>>> a = np.array([3.0, 4.0])
>>> b = np.array([4.0, 3.0])
>>> a * 2
array([6., 8.])
>>> a * b
array([12., 12.])
>>> float((a * b).sum())
24.0
>>> float(a @ b)
24.0
>>> float(np.linalg.norm(a))
5.0
```

- `np.array([...])` makes an array from a list. (`import numpy as np` is how
  everyone imports it: `np` is a short name for the same module.)
- `a * 2` doubles every number. `a * b` multiplies the numbers in the same
  places: 3×4 and 4×3.
- `a @ b` is the **dot product**: multiply the numbers in the same places, then
  add them up. 3×4 + 4×3 = 24.
- `np.linalg.norm(a)` is the vector's **length**: the square root of the sum of
  its squares, √(3² + 4²) = 5. (It's Pythagoras, in any number of dimensions.)
- `float(...)` turns a NumPy number into a plain Python float, which prints
  more simply.

A **2-D** array (rows of numbers, like `vectors` above) works the same way:

```python
>>> m = np.array([[1.0, 0.0], [0.0, 2.0], [3.0, 4.0]])
>>> m.shape
(3, 2)
>>> m[2]
array([3., 4.])
>>> m @ np.array([1.0, 1.0])
array([1., 2., 7.])
```

`m[2]` is the row at index 2. And `m @ v`, a 2-D array times a vector, is the
dot product of **every row** with `v`, in one step: one number per row. That's
how you'll score every chunk against a question at once.

## Cosine similarity and the dot product

Picture each vector as an arrow. Two arrows that point the same way mean the
same thing; arrows at right angles have nothing in common. The **cosine
similarity** measures exactly that: the angle between them, as a number.

![An owl at the centre of a library observatory sends out three beams of light from one point: a short amber beam and a long coral beam point the same way, while a teal beam points off at a wide angle, the way cosine similarity cares only about the direction two vectors point, not how long they are.](images/pointing-the-same-way.webp)

```
cosine(a, b) = (a @ b) / (length of a × length of b)
```

| Angle between them | Cosine | Meaning |
|---|---|---|
| 0° (same direction) | 1 | the same meaning |
| 90° (right angle) | 0 | unrelated |
| 180° (opposite) | -1 | opposite (rare with text) |

Dividing by the lengths is what makes it about the **direction** only.
`np.array([1.0, 0.0])` and `np.array([5.0, 0.0])` point the same way, so their
cosine is 1, though their dot product is 5. With the `a` and `b` above:

```python
>>> float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))
0.96
```

**Normalised vectors make cosine and dot product the same.** A vector of
length 1 is **normalised** (or a **unit vector**). Divide any vector by its own
length, and it's normalised: it keeps its direction, and its length becomes 1.

```python
>>> unit = a / np.linalg.norm(a)
>>> unit
array([0.6, 0.8])
>>> float(np.linalg.norm(unit))
1.0
```

When both vectors are 1 long, the bottom of the cosine is 1 × 1 = 1, so the
cosine is just `a @ b`, the dot product. That's why you embed with
`normalize_embeddings=True`: from then on, **the dot product is the cosine
similarity**, and scoring a whole array of chunks is one `@`. Every vector
database (the next module, *Vector databases*) has a choice between these two
for the same reason.

With this model, real scores are rarely below 0.3: unrelated texts land around
0.4 to 0.6, and a good match around 0.7 to 0.9. Only the **order** matters, not
the size: 0.75 isn't "75% right". Each model has its own range.

### Why the scores are rounded

Every score in this lesson is rounded to 2 places. The full numbers differ in
their last digits from one computer to another: the order the processor adds
up hundreds of numbers in depends on the chip and on how many threads PyTorch
uses, and floats don't add up exactly (see *What a call costs* in *How LLMs
work, for builders*). Yours might be 0.80375 where the lesson's was 0.80376.
Rounded to 2 places, they're the same, and the ranking is the same. That's
also why the checks compare **rankings** (which chunk comes first), never
exact scores.

## Ranking chunks

Search, then, is three steps:

1. Embed every chunk once: `vectors`, one row per chunk, in the same order as
   the chunks.
2. Embed the question: `query_vector`, one row.
3. Score every chunk with `vectors @ query_vector` (one number per chunk), and
   keep the highest.

To keep the k best, pair each score with its chunk, sort the pairs by score,
highest first, and keep the first k:

```python
scores = vectors @ query_vector
pairs = []
for score, chunk in zip(scores, chunks):
    pairs.append((float(score), chunk))
pairs.sort(key=get_score, reverse=True)
best = pairs[:k]
```

(Read, don't type: it's the heart of Task 2.)

- `zip(scores, chunks)` walks the two side by side: the first score with the
  first chunk, and so on. That only works if row i of `vectors` belongs to
  chunk i, so always embed the chunks' texts in the chunks' order.
- Each pair is a **tuple** `(score, chunk)`, the score first. The chunk is the
  whole dictionary, so the caller can print its id, its lesson or its text.
- `pairs.sort(key=get_score, reverse=True)` sorts by score, highest first, as
  *Sorting by value* in *Dictionaries and sets* did with `key=`. `get_score` is
  a small function you write: `def get_score(pair): return pair[0]`.
- `pairs[:k]` keeps the first k.

### What embeddings are bad at

A vector holds a text's gist, not its exact words, so semantic search is weak
where the exact words matter: an error code, a version number, a name, a
command's flag. It's also weak on **negation**: "commands that don't change
the history" and "commands that change the history" mean opposite things but
use the same words, so their vectors land close. And search **always** gives
back k chunks: ask something no lesson answers, and you still get the nearest
three, with ordinary-looking scores. That's why the *Retrieval-augmented
generation (RAG)* module adds a threshold, below which the bot says "I don't
know". Real systems often add keyword search to vector search (**hybrid
search**) for the exact words; *Retrieval tuning* tries it.

## Chunking a lesson

A lesson is far too long to be one vector: the model reads only its first 512
tokens, and one vector for a whole lesson would be a blur of every topic in it.
So you cut it into **chunks**, pieces of a few paragraphs, and embed each one.
A search then finds the chunk that answers the question, not just the lesson.

The course's lessons are in `data/course-lessons.jsonl`, at the top of the
course folder: eight lessons, one JSON object per line, each with its `slug`
(like `git-undo`), `title`, `track` and `text` (the whole lesson, in Markdown).
It's a **frozen** copy: it never changes when the lessons do, so the results in
this lesson stay true. Your starter's `load_lessons()` reads it.

There are many ways to chunk. This course uses one, the same in this module
and the retrieval modules after it, so that every module agrees on what chunk
`git-undo#3` is:

1. **Split the text into paragraphs** on blank lines:
   `lesson["text"].split("\n\n")`. A blank line is two line breaks in a row,
   `"\n\n"`.
2. **Pack paragraphs into chunks.** Start a chunk with the first paragraph.
   Add each next paragraph to it, as long as the chunk stays at most **800
   characters**, counting the `"\n\n"` that joins them back. When the next
   paragraph would take it **past** 800, the chunk is done: start a new one
   with that paragraph. Exactly 800 is allowed.
3. **Never cut a paragraph.** A paragraph longer than 800 characters (a long
   code example, say) becomes a chunk on its own.
4. **Join a chunk's paragraphs** with `"\n\n".join(...)`, exactly as they were.
   Don't trim (`strip()`) them: put every chunk back together with `"\n\n"`,
   and you get the lesson's text back, exactly.

Each chunk becomes a dictionary:

```python
{"id": "git-undo#3", "lesson": "git-undo", "title": "Undo anything: reflog and cherry-pick",
 "track": "Git, going deeper", "text": "The 7 characters at the start of each line ..."}
```

`id` is the lesson's slug, `#`, and the chunk's number **within** that lesson,
counting from 0. The other keys copy the lesson's, so a search result can say
where it came from.

Why paragraphs? A paragraph is usually about one thing, so cutting between
paragraphs keeps each chunk's meaning whole. Why 800 characters? About 200
tokens: small enough to be about one thing, big enough to hold an answer.
Other common choices cut every N characters, often with an **overlap** (the
end of one chunk repeated at the start of the next, so an idea cut in two still
appears whole somewhere), or cut at headings or sentences. *Retrieval tuning*,
later in the course, measures these against each other. Here, keep it simple:
paragraphs, packed up to 800.

This simple chunker has two weak spots. A code example with a blank line in it
gets split like any other paragraphs. And a chunk carries none of the lesson's
headings, so a chunk that says "run it again" doesn't say what "it" is. Real
pipelines split on the Markdown's structure (headings, whole code blocks) and
add each chunk's heading to its text.

The eight lessons give **256 chunks**.

## What embeddings cost

On your computer, embedding is free: it costs time (all 256 chunks take a few
seconds to a minute, depending on the computer) but no money.

At a provider, embedding models are priced like chat models, per million
tokens of input, and there's no output to pay for. They're also much cheaper.
On OpenAI's price list on 2026-12-12:

| Model | $ per million input tokens |
|---|---|
| `text-embedding-3-small` (embeddings) | 0.02 |
| `text-embedding-3-large` (embeddings) | 0.13 |
| `gpt-5.4-mini` (chat) | 0.75 |

Google's `gemini-embedding-001` costs nothing on its free tier, and $0.15 per
million tokens on the paid one. The eight lessons are about 50,000 tokens.
Embedding them all with `text-embedding-3-small` costs 50,000 × 0.02 /
1,000,000 = $0.001, a tenth of a cent, **once**. After that, each question
costs only its own few tokens.
Sending all eight lessons to a chat model with every question instead would
cost about $0.04 per question at `gpt-5.4-mini`'s price, every time. Search
picks the few chunks that matter, so only those need to go to a chat model:
*Retrieval-augmented generation (RAG)* does exactly that.

What you pay for with embeddings is mostly time: the whole collection must be
embedded once, and **again** whenever you change the model or the chunking,
because vectors from different models, or of different chunks, don't mix (see
*Two models, two spaces*). Your `search.py` re-embeds every chunk each time it
runs. The next module, *Vector databases*, stores the vectors in a database,
so they're computed once.

## Start the fake model

Tasks 1 to 3 run only on your computer. Task 4 asks a **hosted** embedding
model, at a provider, over HTTP. You'll build and try that against the course's
**fake model**: a small server that answers like a real provider's API, on your
computer. For embeddings it really embeds: it uses the course's own model,
under the name `course-embed`, so its vectors are this module's.

The fake model needs a terminal of its own, because it keeps running, waiting
for requests, until you stop it.

1. Open a **second terminal**: click the `+` in the terminal panel.
2. In it, in the course folder, run:

   ```bash
   uv run course fake-llm llm-embeddings
   ```

   You'll see (loading the model takes a few seconds):

   ```
   Fake model server for llm-embeddings, with course-model, course-embed
     Loading the embedding model...
     OpenAI-compatible base URL: http://127.0.0.1:8100/v1
     Anthropic-style messages:   http://127.0.0.1:8100/v1/messages
     Embeddings:                 http://127.0.0.1:8100/v1/embeddings, with course-embed
     Any key that isn't empty works, for example course-test-key. It never calls a real model.
   Ready: http://127.0.0.1:8100/v1  (press Ctrl+C to stop it)
   ```

3. Leave it running, and go back to your **first** terminal for everything
   else.

For each request it prints a line, like `POST /v1/embeddings -> 200`. To stop
it, click in its terminal and press **Ctrl+C**.

If it says `Port 8100 is already in use`, a fake model is already running in
another terminal, maybe one you started for an earlier module. The message
says which module it serves, and so does the first line in that terminal:

- **`llm-embeddings`**: it's this module's. Use that one.
- **Another module** (like `llm-tool-calling`): it may not know `course-embed`,
  and you'd get a 404. Click in its terminal, press **Ctrl+C**, and run the
  command above again.
- If you can't find it, run this one on another port:
  `uv run course fake-llm llm-embeddings --port 8101`. Then use `8101` in place
  of `8100` in `LLM_BASE_URL` in `work/llm-embeddings/.env`.

## Your .env file

Your code reads four settings: where the API is, your key, the chat model (not
used in this module, but every module's `.env` has it), and the embedding
model. They live in a file called `.env`, not in your code, so the same code
can talk to the fake model now and a real one later. Your module folder gets
its own `.env`, for the fake model. Copy the starter's example, in the course
folder:

```bash
cp work/llm-embeddings/.env.example work/llm-embeddings/.env
```

```
LLM_BASE_URL=http://127.0.0.1:8100/v1
LLM_API_KEY=course-test-key
LLM_MODEL=course-model
LLM_EMBED_MODEL=course-embed
```

`course-test-key` only works with the fake model, so it's no secret. A real key
is, and it goes in a `.env` file too. So a `.env` file must **never** be
committed. The `.gitignore` at the top of the course folder has a line `.env`,
which covers a `.env` in any folder. Check that Git ignores yours:

```bash
git check-ignore -v work/llm-embeddings/.env
```

```
.gitignore:21:.env	work/llm-embeddings/.env
```

If the command prints nothing, Git would commit your `.env`: put a line `.env`
back in the `.gitignore` at the top of the course folder. The checks fail if
Git tracks a `.env` file, and if a file in `work/llm-embeddings/` looks like it
holds a real key.

In Task 4 you'll put your real provider's settings in a **second** `.env`, at
the top of the course folder. The starter's `connect()` reads the one in
`work/llm-embeddings/` first, and a setting it already has is never replaced,
so trying your code keeps using the fake model. `uv run course live` sets the
real ones itself, before your code starts.

## Hosted embeddings

Providers that copy OpenAI's API (Gemini, Ollama and OpenRouter among them)
have an embeddings endpoint next to chat: `/embeddings` under the same base
URL. You send a model and the texts; you get a vector per text. With the fake
model running, at a **new** prompt (`uv run python`):

```python
>>> import httpx
>>> client = httpx.Client(base_url="http://127.0.0.1:8100/v1", headers={"Authorization": "Bearer course-test-key"})
>>> body = {"model": "course-embed", "input": ["How do I undo a commit?", "git revert makes a new commit"]}
>>> data = client.post("/embeddings", json=body).json()
>>> list(data)
['object', 'data', 'model', 'usage']
>>> [(item["index"], len(item["embedding"])) for item in data["data"]]
[(0, 384), (1, 384)]
>>> data["usage"]
{'prompt_tokens': 13, 'total_tokens': 13}
```

- **The request**: `"model"` is the embedding model; `"input"` is a **list**
  of texts (one string also works). Send many texts in **one** request:
  that's one call against your free tier's limit, not one per text. OpenAI
  takes up to 2,048 texts in a request; other providers' limits are lower, so
  keep batches to a few dozen.
- **The reply**: `data["data"]` has one item per text. Each has the vector,
  `"embedding"` (a list of numbers), and `"index"`, the position of its text in
  your `input` list. Match each vector to its text with `index`, rather than
  counting on the list coming back in order.
- `usage` counts the tokens you sent: that's what you pay for. Not every
  provider sends it: Gemini's embeddings reply has no `usage` at all, so
  nothing in your code should need it.

"Copies OpenAI's API" isn't always exact. Some providers leave a field out
when it holds its default value: Gemini sends no `"index"` on the first item,
because its index is 0. So read a field that may be missing with `.get`, which
gives back a value of your choice when the key isn't there:
`item.get("index", 0)`. With `item["index"]` you'd get `KeyError: 'index'`.

Two things to do with the vectors before you use them:

1. **Put each at its index.** Make a list with one empty place per text,
   `vectors = [None] * len(texts)`, then fill it:
   `vectors[item.get("index", 0)] = ...` for each item.
2. **Normalise each one.** Not every provider sends vectors of length 1: Google
   says `gemini-embedding-001` does at its full 3,072 numbers, and that you
   must normalise shorter ones yourself. Dividing a vector by its length costs
   nothing, and then `@` is the cosine, whatever the provider:

   ```python
   vector = np.array(item["embedding"], dtype=np.float32)
   vectors[item.get("index", 0)] = vector / np.linalg.norm(vector)
   ```

At the end, `np.array(vectors)` turns the list of rows into one 2-D array, like
`model.encode` gives.

Your starter has a ready-made `post(client, path, body)`: it sends the request,
gives back the reply's JSON, and raises `SearchError` with the API's message
for an error status. It also handles **429** ("too many requests", a free
tier's rate limit): it waits as long as the reply's `Retry-After` header says
(or 2, 4, 8... seconds if it doesn't say) and tries again, up to 6 times.

## Two models, two spaces

Each embedding model makes its own **space**: its own meaning for each
direction. Number 17 of a `bge-small` vector and number 17 of a Gemini vector
have nothing to do with each other, even when the vectors have the same
length. So:

- **Never compare vectors from two different models.** A question embedded with
  Gemini, scored against chunks embedded with `bge-small`, gives meaningless
  numbers, or a crash when the lengths differ (`@` on 3,072 and 384 numbers).
  Embed the question with the **same** model as the chunks.
- **Compare their rankings instead.** Each model ranks the same chunks for the
  same question. If both put the same chunks in their top 3, they agree on
  what's relevant, whatever their scores.
- **Scores aren't comparable either.** One model's 0.8 can be another's 0.5.
  Compare a model's scores only with its own.
- **Changing the model means re-embedding everything**, chunks and questions.

In Task 4, `compare.py` (given) does this: it embeds one lesson's chunks and
three questions with both models, and prints each model's top 3 side by side,
with how many chunks are in both.

## Real providers for embeddings

The checks only ever use the fake model, but your hosted code works with any
provider with an OpenAI-compatible embeddings endpoint. Only the settings
change, never your code:

| Provider | `LLM_BASE_URL` | `LLM_EMBED_MODEL` | Numbers per vector |
|---|---|---|---|
| Google Gemini (free key) | `https://generativelanguage.googleapis.com/v1beta/openai/` | `gemini-embedding-001` | 3,072 |
| Ollama, on the machine your code runs on | `http://localhost:11434/v1` | `nomic-embed-text` | 768 |
| OpenRouter | `https://openrouter.ai/api/v1` | one of its free embedding models, if any are listed today (names end in `:free`) | it depends |

- **Gemini**: use `gemini-embedding-001`, not the newer `gemini-embedding-2`.
  Google's docs say Embedding 2 gives ONE combined vector when one request has
  several inputs, so you'd get one vector for all the chunks `compare.py`
  sends at once. Embedding 001 gives one per text, and its standard use is
  free on the free tier.
- **Ollama**: `ollama pull nomic-embed-text` first (274 MB). Its model card
  suggests starting texts with `search_document: ` and questions with
  `search_query: `; `compare.py` sends them plain, which still works.
- **OpenRouter**: free models come and go, and some providers behind them may
  keep what you send. Its embedding models are listed at
  `https://openrouter.ai/api/v1/embeddings/models`.

## Functions

The rules from *Your first Python functions* still hold: keep the `def` lines
exactly as the starter has them, and `return` gives a value back (`print()`
only shows it). Three things to know for this module:

- **`@cache` on `load_model`.** The line `@cache`, just above
  `def load_model():`, is a **decorator** (like `@dataclass` in *Classes*): it
  changes the function under it. `cache` (from Python's `functools`) remembers
  what the function gave back: the first call loads the model, which takes
  seconds, and every later call gives back the same model at once. Keep it.
- **Defaults.** `rank(query_vector, chunks, vectors, k=3)`: without `k`, it
  keeps 3. The checks pass other values, so use the parameter `k` in your code,
  not 3. The same goes for `max_chars` in `chunk_lesson`.
- **Several values back.** A function can return a list of tuples, like
  `[(0.83, chunk), (0.63, chunk)]`. The caller takes them apart with
  `for score, chunk in pairs:`.

## Try your function

Before you ask the course to check your work, try your code yourself. Open the
prompt with your file loaded, in the course folder:

```bash
uv run python -i work/llm-embeddings/search.py
```

`-i` means "run the file, then stay at the `>>>` prompt". Your functions and
everything the starter gives you are ready to use, so you can call them:

```python
>>> embed(["How do I undo a commit?"]).shape
(1, 384)
>>> exit()
```

The first `embed(...)` takes a few seconds: it loads the model. The prompt
loads your file **once**, when it starts. After you edit and save `search.py`,
type `exit()` and run the same command again (the Up arrow key brings it
back).

Don't leave test lines like `print(embed(...))` at the bottom of `search.py`.
The checks load your whole file, and a stray line runs as soon as it loads.
Here it loads the model before the checks can see how `load_model()` makes
it, so they say the model was loaded while `search.py` was being read. The
same happens with `SentenceTransformer(...)` outside `load_model`: make the
model only inside it.

## Reading an error

Read a traceback from the bottom up: the last line says **what** went wrong,
the `File` lines above it say **where**. These are the ones you'll meet:

| Last line | What it usually means |
|---|---|
| `ModuleNotFoundError: No module named 'sentence_transformers'` (or `'torch'`, `'numpy'`) | The packages aren't installed: a plain `uv sync`, or a rebuilt Codespace, removes them. In the course folder: `uv sync --group retrieval`. |
| `OSError: We couldn't connect to 'https://huggingface.co' ...` | The model isn't downloaded, and there's no network (or `HF_HUB_OFFLINE=1` is set). Run `uv run course models` once while online. If you get it only in the checks, pin the revision: `revision=REVISION`. |
| `ValueError: matmul: Input operand 1 has a mismatch in its core dimension 0 ...` | `@` on vectors of different lengths: from two different models (see *Two models, two spaces*), or a vector the wrong way round. |
| `NameError: name 'get_score' is not defined` (or another name) | Python doesn't know that name where it's used: it's spelled differently, or it was made inside another function (or at an earlier `>>>` prompt you've left). `get_score` goes at the left edge, after `rank`. |
| `TypeError: unsupported operand type(s) for @: 'list' and 'list'` | `@` needs NumPy arrays, not lists: `np.array(...)`. |
| `TypeError: string indices must be integers, not 'str'` | That's a string, not a chunk dictionary: are `pairs` `(score, chunk)`, in that order? |
| `httpx.ConnectError: [Errno 61] Connection refused` | Nothing is listening there. Is the fake model running in your second terminal? (The number is 111 on Linux.) |
| `KeyError: 'index'` (or `'usage'`) | The reply has no such field: some providers, Gemini among them, leave a field out when it holds its default value (the first item's index, 0), and Gemini sends no `usage`. Read it with `item.get("index", 0)`; don't rely on `usage`. |
| `SearchError: LLM_BASE_URL, LLM_API_KEY, LLM_EMBED_MODEL isn't set...` | There's no `.env` in `work/llm-embeddings/`: copy `.env.example` to `.env`. |
| `SearchError: the embeddings API answered 401: ...` or `403` | No key, or a wrong one: check `LLM_API_KEY`. (Gemini answers a wrong key with 400.) |
| `SearchError: the embeddings API answered 404: ...` | The model name doesn't exist there (`LLM_EMBED_MODEL`), or the URL is wrong. On the fake, `/v1/v1/` in the message means you added `/v1` twice: post to `"/embeddings"`. |
| `SearchError: the embeddings API answered 429: ...` | A free tier's rate limit, still hit after 6 tries. Wait a minute, then try again. |
| `SearchError: the embeddings API answered 402: ...` | The key's project has billing on, with no credit. Make a key in a new project on the free tier. |
| `SearchError: the embeddings API answered 502: ... couldn't reach localhost:11434: ... Connection refused` | In Task 4, with Ollama: Ollama isn't running on the machine your code runs on (see Task 4). Connection refused on port 11434 means the same. |

## Your project

You'll build the **lesson search** in `work/llm-embeddings/search.py`. The
starter file already has:

- the imports, `MODEL_NAME`, `MAX_CHARS` and five `SAMPLE_CHUNKS` to try
  things on;
- `load_lessons()` (the eight lessons from `data/course-lessons.jsonl`) and
  `preview(text)` (the start of a text, on one line);
- `connect()` and `post(client, path, body)` for Task 4, and `SearchError`;
- `main()`, which runs a search from the terminal once Task 3 is done.

You write the rest: `REVISION`, `load_model`, `embed`, `cosine`, `rank`,
`search`, `chunk_lesson`, `embed_hosted` and, if you like, `related_lessons`.
Next to it, `compare.py` is given: Task 4 runs it. When you're done:

```python
>>> chunks = [chunk for lesson in load_lessons() for chunk in chunk_lesson(lesson)]
>>> len(chunks)
256
>>> vectors = embed([chunk["text"] for chunk in chunks])
>>> [(round(score, 2), chunk["id"]) for score, chunk in search("How do I catch an exception?", chunks, vectors)]
[(0.81, 'python-errors#13'), (0.77, 'python-errors#2'), (0.75, 'python-errors#26')]
```

**Before you start: the last required task needs a real model.** Tasks 1 to 3
run on your computer, but Task 4 runs your hosted code on a real provider, and
the module isn't complete without it. For that you need either a free API key
(Google Gemini or OpenRouter: a sign-up in the browser, no card) or Ollama,
which runs a small embedding model on the machine your code runs on, with no
key (a download of about 300 MB). Task 4 walks you through both. It makes only
2 requests.

You started the module at the top of this lesson. (If not, run
`uv run course start llm-embeddings` now, then `uv run course models`.)

**First, the quiz.** Answer the questions in `work/llm-embeddings/quiz.yaml`,
then check it:

```bash
uv run course check llm-embeddings
```

The project is only graded once the quiz passes. Wrong answers come with a link
to the section to re-read.

**How every task works.** Open `work/llm-embeddings/search.py`. Each piece you
write is marked: `None` to replace, or a function with
`raise NotImplementedError` ("not written yet") inside. Keep the `def` lines as
they are. After each task, **save** the file, **try** your code (see *Try your
function*), then **check**:

```bash
uv run course check llm-embeddings
```

A check loads PyTorch and the model, so it takes about half a minute. The
checks don't use your `.env` or your fake model: they start their own. Each
task gets a ✓ when its checks pass. The checker points at the next unfinished
task and explains what's wrong.

### Task 1: Embed a sentence

Load the pinned model, and embed texts with it (see *The model: downloaded
once, pinned, on the CPU* and *Embedding a sentence*):

```python
>>> vectors = embed(["How do I undo a commit?", "git revert makes a new commit", "A dictionary maps keys to values."])
>>> vectors.shape
(3, 384)
>>> round(float(vectors[0] @ vectors[1]), 2)
0.8
```

1. Replace `REVISION = None` with the model's commit id, in quotes:
   `REVISION = "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"`.
2. In `load_model`, replace `raise NotImplementedError` with
   `return SentenceTransformer(MODEL_NAME, revision=REVISION, device="cpu")`.
   Keep `@cache` above it.
3. In `embed`, get the model, `model = load_model()`, and
   `return model.encode(texts, normalize_embeddings=True)`.
4. Try the example above (see *Try your function*), then check.

Commit and push your work so far. The first time, `git status` lists only the
new folder, `work/llm-embeddings/`. To see the files in it, run
`git status -uall`: it should list `search.py`, `compare.py`, `quiz.yaml` and
`.env.example` (and **not** `.env`, once you've made it):

```bash
git status -uall
git add work/llm-embeddings
git commit -m "llm-embeddings: embed a sentence"
git push
```

### Task 2: Rank chunks by similarity

Write the score, then the ranking, then the search (see *Cosine similarity and
the dot product* and *Ranking chunks*). Try it on the five sample chunks:

```python
>>> cosine(np.array([3.0, 4.0]), np.array([4.0, 3.0]))
0.96
>>> sample_vectors = embed([chunk["text"] for chunk in SAMPLE_CHUNKS])
>>> [(round(score, 2), chunk["id"]) for score, chunk in search("How do I take back a commit I made?", SAMPLE_CHUNKS, sample_vectors)]
[(0.83, 'sample#0'), (0.63, 'sample#1'), (0.57, 'sample#4')]
```

"Take back a commit I made" finds the chunk about git revert, though it shares
almost no words with it.

1. `cosine(a, b)`: `return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))`.
   (Your vectors are normalised, so search doesn't need it: `@` is enough. This
   function is the general rule, for vectors of any length.)
2. `rank(query_vector, chunks, vectors, k=3)`: the code in *Ranking chunks*,
   ending with `return pairs[:k]`. Write `get_score(pair)` too, at the left
   edge, just after `rank`: `def get_score(pair):` and, indented,
   `return pair[0]`.
3. `search(query, chunks, vectors, k=3)`: embed the question,
   `query_vector = embed([query])[0]` (a list of one text in, so take row 0),
   then `return rank(query_vector, chunks, vectors, k)`.
4. Try the examples above, and a question of your own. Then check.

### Task 3: Chunk whole lessons

Cut each lesson into chunks (see *Chunking a lesson*). Then `main()` can search
every lesson:

```python
>>> lessons = load_lessons()
>>> [len(chunk["text"]) for chunk in chunk_lesson(lessons[2])][:8]
[659, 630, 717, 483, 772, 597, 784, 161]
>>> chunk_lesson(lessons[2])[7]["id"]
'git-undo#7'
```

`lessons[2]` is `git-undo`. Its chunk 7 is short (161 characters) because the
paragraph after it is long: together they'd pass 800.

1. In `chunk_lesson`, build the chunks' texts first. Start with two empty
   lists: `texts = []` (the chunks so far) and `current = []` (the paragraphs
   of the chunk you're filling).
2. Loop over the paragraphs, `for paragraph in lesson["text"].split("\n\n"):`.
   Inside: if `current` isn't empty and adding the paragraph would make it too
   long, the chunk is done:
   `if current and len("\n\n".join(current + [paragraph])) > max_chars:`
   (an empty list counts as false, so `if current` means "if `current` isn't
   empty"). Then, indented under that `if`,
   `texts.append("\n\n".join(current))` and `current = []`. Either way, after
   the `if` (not indented under it), `current.append(paragraph)`.
3. After the loop, the last chunk is still in `current`: `if current:`, append
   `"\n\n".join(current)` to `texts` too.
4. Make the dictionaries. Start a third empty list, `chunks = []`. Loop with
   `for n, text in enumerate(texts):` and append `{"id": f"{lesson['slug']}#{n}",
   "lesson": lesson["slug"], "title": lesson["title"], "track": lesson["track"],
   "text": text}` to `chunks`. Then `return chunks`. (`enumerate` counts from 0,
   as the ids do.) Use the parameter `max_chars`, not 800.
5. Try the examples above, then search from the terminal:

   ```bash
   uv run python work/llm-embeddings/search.py "How do I catch an exception?"
   ```

   ```
   Embedded 256 chunks in 9 seconds.
   0.81  python-errors#13     The rule: **catch only the errors you expect, and know wh...
   0.77  python-errors#2      An error that stops the program is called an **exception*...
   0.75  python-errors#26     A catch that just prints "something went wrong", or retur...
   ```

   Your number of seconds will differ. Try a few questions of your own, about
   Git or Python. Then check.

Look closely at what comes back. The results are often good, but not always
the chunk you'd pick: a chunk of exercise instructions can outrank the
explanation, and scores sit close together. Real search has the same
problems. *Evals 1: test sets and metrics* and *Retrieval tuning*, later in
the course, measure them, and fix some.

Commit and push:

```bash
git add work/llm-embeddings
git commit -m "llm-embeddings: search the lessons"
git push
```

### Task 4: Run it on a real model

The last required task. Ask a **hosted** embedding model for vectors (see
*Hosted embeddings*), and compare its ranking with your local model's (see
*Two models, two spaces*). Your code is checked on the fake model; then you run
it on a real provider.

1. **Make your `.env`** and check Git ignores it, if you haven't yet (see
   *Your .env file*), and start the fake model (see *Start the fake model*).
2. **Write `embed_hosted(client, model, texts)`**: one request with every
   text, each vector at its index, each normalised:

   ```python
   def embed_hosted(client, model, texts):
       data = post(client, "/embeddings", {"model": model, "input": texts})
       vectors = [None] * len(texts)
       for item in data["data"]:
           vector = np.array(item["embedding"], dtype=np.float32)
           vectors[item.get("index", 0)] = vector / np.linalg.norm(vector)
       return np.array(vectors)
   ```

   Try it at the `>>>` prompt (see *Try your function*), with the fake model
   still running in your second terminal: type `client, model = connect()`,
   then `embed_hosted(client, model, ["How do I undo a commit?"]).shape`, which
   should be `(1, 384)` on the fake.
3. **Run the comparison on the fake model**, in the course folder:

   ```bash
   uv run python work/llm-embeddings/compare.py
   ```

   ```
   21 chunks of git-undo.
   Local:  BAAI/bge-small-en-v1.5, 384 numbers per vector
   Hosted: course-embed, 384 numbers per vector

   How do I get back a commit I lost?
     local               hosted
     0.80 git-undo#17    0.80 git-undo#17
     0.79 git-undo#3     0.79 git-undo#3
     0.78 git-undo#15    0.78 git-undo#15
     in both top 3: 3 of 3

   What does git cherry-pick do?
     local               hosted
     0.83 git-undo#5     0.83 git-undo#5
     0.81 git-undo#6     0.81 git-undo#6
     0.76 git-undo#0     0.76 git-undo#0
     in both top 3: 3 of 3

   How do I undo my last commit but keep the changes?
     local               hosted
     0.81 git-undo#8     0.81 git-undo#8
     0.80 git-undo#9     0.80 git-undo#9
     0.76 git-undo#17    0.76 git-undo#17
     in both top 3: 3 of 3

   In both top 3s, over the 3 questions: 9 of 9.
   ```

   The fake's "hosted" model **is** your local model, so they agree exactly.
   A real one won't. The fake's terminal shows two requests: one with 21 chunks,
   one with 3 questions. Check now: everything but the live run should pass.
4. **Get a free key**, if you don't have one from an earlier module. Pick one:
   - **Google Gemini** (the default): go to
     [aistudio.google.com/apikey](https://aistudio.google.com/apikey), sign in
     with a Google account, and click **Create API key**. The free tier needs no
     card.
   - **OpenRouter**: sign up at [openrouter.ai](https://openrouter.ai), and make
     a key on the **Keys** page of your account settings.

   No key, or don't want one? Use Ollama: see the end of this task.
5. **Fill in `.env` at the top of the course folder**, next to
   `curriculum.toml` (not the one in `work/llm-embeddings/`: that one stays on
   the fake model). If you did an earlier module's live run, it's there already,
   with three lines: add the fourth. If not, make it and check Git ignores it
   **before** your key goes in:

   ```bash
   cp work/llm-embeddings/.env.example .env
   git check-ignore -v .env
   ```

   ```
   .gitignore:21:.env	.env
   ```

   Then open it in the editor and put in your provider's settings, with your
   own key in place of `paste-your-key-here`. For Gemini:

   ```
   LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
   LLM_API_KEY=paste-your-key-here
   LLM_MODEL=gemini-3.5-flash-lite
   LLM_EMBED_MODEL=gemini-embedding-001
   ```

   `LLM_MODEL` isn't used here, but `course live` wants all three of the usual
   settings. For OpenRouter, see *Real providers for embeddings*.
6. **Run it**, in the course folder:

   ```bash
   uv run course live llm-embeddings
   ```

   It runs `uv run python work/llm-embeddings/compare.py` with your real
   provider, shows what it printed, then a summary of the requests. It writes
   `work/llm-embeddings/live_run.json`: for each request, the status, the
   model, the tokens and a note like `21 vectors of 3072 numbers`. It never
   records your key, your texts or the vectors.
7. **Commit your code and the record**, check, and push:

   ```bash
   git add work/llm-embeddings
   git commit -m "llm-embeddings: run on a real model"
   uv run course check llm-embeddings
   git push
   ```

   `git add work/llm-embeddings` adds `search.py`, with your `embed_hosted`,
   and `live_run.json`. Your `.env` files stay out: Git ignores them (see
   *Your .env file*).

   The check wants two answered requests (`"status": 200`) to an
   `/embeddings` endpoint, with more than one vector in a reply.

If the run stops with 429, the free tier's limit was hit even after `post()`'s
retries: wait a minute and run it again. 401, 403 (or 400 on Gemini) means the
key is wrong; 404, the model name or the URL. A 402 means the key's project has
billing on with no credit: make a key in a new project on the free tier.

**What to notice**

- **The rankings mostly agree, not exactly.** Two models trained differently
  rank the same chunks a little differently. If two or three of each top 3
  match, both models see the same chunks as relevant.
- **The scores don't.** Gemini's scores sit in another range from
  `bge-small`'s. That's why you compare rankings, never scores, across models.
- **The sizes differ.** `3072 numbers` against your 384: eight times the
  memory per chunk, for vectors from a much bigger model.
- **Batching.** 24 texts went in 2 requests. One request per text would have
  been 24, against a free tier's per-minute limit.

**No key? Run a model with Ollama.** Ollama runs open models, with an
OpenAI-compatible API and no account. `localhost` in `LLM_BASE_URL` means the
machine your code runs on, so Ollama must run **there**:

1. Install it and start it.
   - **In a GitHub Codespace**, install it inside the Codespace. In a
     terminal: `curl -fsSL https://ollama.com/install.sh | sh`. Then open
     another terminal (the `+`), run `ollama serve` in it, and leave it
     running, like the fake model.
   - **On your own computer** (Mac, Windows or Linux), use the normal
     installer from [ollama.com/download](https://ollama.com/download). It
     starts Ollama for you.
2. Pull the embedding model: `ollama pull nomic-embed-text` (274 MB). (Other
   modules use the chat model `llama3.2:3b`, from `ollama pull llama3.2:3b`;
   this one doesn't need it.)
3. In the `.env` at the top of the course folder (make it and check Git
   ignores it as in step 5, if you haven't yet):

   ```
   LLM_BASE_URL=http://localhost:11434/v1
   LLM_API_KEY=ollama
   LLM_MODEL=llama3.2:3b
   LLM_EMBED_MODEL=nomic-embed-text
   ```

   Ollama ignores the key, but it can't be empty.
4. Run `uv run course live llm-embeddings`, and carry on from step 7. If the
   run says it `couldn't reach localhost:11434` (`Connection refused`), Ollama
   isn't running on this machine: go back to step 1.

A real key is a secret: it stays in `.env`, which Git ignores. Never paste it
into `search.py`, a commit, or a chat. If a key ever gets committed, delete it
from the file and commit, and treat the key as leaked even if you never pushed:
the old commit still holds it, in your Git history. Delete it on the
provider's website, and make a new one.

### Task 5: Recommend related lessons

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

"If you liked this lesson, try...": find the lessons most like a given one. A
lesson has many chunks, so give each lesson **one** vector: the average of its
chunks' vectors. Then compare those, as before.

```python
>>> chunks = [chunk for lesson in load_lessons() for chunk in chunk_lesson(lesson)]
>>> vectors = embed([chunk["text"] for chunk in chunks])
>>> [(round(score, 2), slug) for score, slug in related_lessons("git-undo", chunks, vectors)]
[(0.94, 'git-commits'), (0.93, 'git-conflicts')]
>>> [(round(score, 2), slug) for score, slug in related_lessons("python-errors", chunks, vectors, k=3)]
[(0.92, 'python-functions'), (0.91, 'python-testing'), (0.87, 'python-dicts')]
```

Git lessons are nearest to Git lessons, and Python to Python. The scores are
high and close together, because every lesson is about programming and written
in the same voice: averaging blurs the details away.

Three new NumPy pieces:

- `vectors[rows]`, with `rows` a list of row numbers, gives just those rows,
  as a smaller 2-D array.
- `.mean(axis=0)` averages the rows: the first numbers together, the second
  numbers together, and so on. (`axis=0` means "down the rows".) The result is
  one vector.
- An average of unit vectors is **shorter than 1** (it's exactly 1 only if they
  all point the same way). Normalise it again,
  `average / np.linalg.norm(average)`, or longer averages score higher just
  for being longer.

1. In `related_lessons(slug, chunks, vectors, k=2)`, make a dictionary
   `lesson_vectors = {}`, from each lesson's slug to its vector.
2. For each lesson, `for lesson in dict.fromkeys(chunk["lesson"] for chunk in chunks):`
   (each slug once, in order): find its rows,
   `rows = [i for i, chunk in enumerate(chunks) if chunk["lesson"] == lesson]`,
   average them, `average = vectors[rows].mean(axis=0)`, and store the
   normalised average in `lesson_vectors[lesson]`.
3. Score every **other** lesson against `lesson_vectors[slug]` with `@`, as
   `(score, lesson)` pairs: leave `slug` itself out (it would always score 1).
4. Sort the pairs, highest first (`pairs.sort(reverse=True)` sorts tuples by
   their first item, the score), and `return pairs[:k]`.
5. Try both examples above, then check, commit and push:

   ```bash
   git add work/llm-embeddings
   git commit -m "llm-embeddings: related lessons"
   git push
   ```

## What you built

![Light rises from every book in the library tower into a sky of amber, teal and coral star clusters, and while a small explorer watches through a brass telescope, three stars shine brightest and the owl flies up to them: your search turns every chunk into a point and gives back the three closest to the question.](images/what-you-built.webp)

A search over the course's own lessons that finds answers by meaning, not by
matching words. `chunk_lesson` cut each lesson into chunks of a few
paragraphs, and `embed` turned every chunk into a star in that sky: a vector
from the pinned model, the same every time. `search` embeds the question with
the same model, so it lands in the same sky, and `rank` scores every chunk
against it in one step and keeps the `k` nearest: the bright stars the owl
flies to. `embed_hosted` asked a real provider for a sky of its own. And if
you did Task 5, `related_lessons` found the middle of each lesson's cluster,
and the clusters nearest to it.

**Something to think about:** your `search.py` compares the question with
every one of its 256 chunks, and embeds them all again each time it runs.
Picture a company with ten million documents instead. Would you accept a
search that's much faster but now and then misses the truly nearest chunk,
and how would you even know when it had?
