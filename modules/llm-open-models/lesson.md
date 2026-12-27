# Open models: Hugging Face and Ollama

Every model you've called so far ran on someone else's computer: Google's,
or OpenRouter's, behind an API key. In this module your assistant **goes
local**. You pick an open model from the Hugging Face Hub, run it on your own
machine with Ollama, in a Docker container, and point your assistant's code
at it. Nothing leaves your computer, and there's no key to leak and no bill.

Then you measure what that costs. The same model comes in three sizes, made
by storing its numbers with fewer bits. You'll find out how much smaller each
one is, how much faster it writes, and how many questions it still gets
right. This is the table you'll make, on a real Ollama:

```
model                             size   quant bits/weight  tokens/s  valid JSON  right lesson
smollm2:360m-instruct-q4_K_M    271 MB  Q4_K_M        5.98      30.7        100%           20%
smollm2:360m-instruct-q8_0      386 MB    Q8_0        8.54      42.5        100%           30%
smollm2:360m-instruct-fp16      726 MB     F16       16.04      23.9        100%           30%
```

Plan for about **four hours**, in more than one sitting if you like: about an
hour and a half to read up to *Your project*, then about half an hour for
each of Tasks 1 to 3, and an hour for Tasks 4 and 5 together, plus the
downloads. The optional Task 6 takes another half hour.

The course gives you a **fake model** to build against: a small server that
answers like a model API, with replies recorded in advance. This module's
fake also answers like Ollama: it knows the three SmolLM2 files, with their
real sizes, and its answers to the lesson's questions are the real ones
SmolLM2 gave on a real Ollama, recorded once. No key, no download, and the
same answers every time. In the last required task you run everything on
your own Ollama: that needs Docker and about 8 GB of free disk (see
*Ollama in a container*). No API key is needed for any required task; the
optional Task 6 uses a free hosted key if you have one.

This module builds on *Your first model call* (calling a chat API with
`httpx`), *Prompt engineering* (few-shot examples), *Structured output* (JSON
replies) and *Multi-service apps with Docker Compose*. Start the module now,
so your files are ready while you read:

```bash
uv run course start llm-open-models
```

It installs nothing big: no PyTorch this time. The models run inside Ollama,
not in Python.

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt. The lines under
  it are what Python shows back. Lines starting with `...` are the rest of a
  block: press Enter on an empty `...` line to run the block.
- Commands like `uv ...`, `docker ...` or `git ...` with no `>>>` in front:
  type them in the **terminal**, in the course folder. If you see `>>>`, type
  `exit()` first.
- Other code blocks: code for a file.

## Open weights and closed models

A model is a program plus a very long list of numbers, its **weights** (or
**parameters**). Training finds the numbers; using the model runs your text
through them. SmolLM2 360M, the model you'll run, has 361,821,120 of them. A
big hosted model has hundreds of billions.

- A **closed** model's weights never leave the company that made it. You use
  it through an API, on their terms and their computers: Gemini, GPT and
  Claude are closed.
- An **open-weights** model's weights are published: you can download the
  file and run it yourself, on any computer that has room. Llama, Gemma,
  Qwen, Phi, Mistral's small models and SmolLM2 are open weights.

![At dusk a tiny explorer in a green cloak pulls a small handcart up the hill path to their own lit hut, with one great blue book, its pages glowing, lying on the cart, while far behind across the valley stands the library tower and, at the start of the path, a stall of more such books: an open model is a copy you may take home and run yourself, so your questions no longer have to cross the valley.](images/a-book-to-take-home.webp)

**Open weights isn't the same as open source.** Open-source software gives you
the source code, and the right to use, change and share it. For a model, the
"source" would be the training data and the code that trained it, and most
open-weights models publish neither: you get the finished numbers, and a
licence that says what you may do with them. A few models do publish
everything. SmolLM2 is one: Hugging Face released its training data and
recipe too. So "open model" in everyday talk usually means open weights,
and the licence tells you the rest.

## Licences that matter

The licence decides whether you may use a model at work, change it, and
ship it inside a product. Read it before you build on a model. The ones
you'll meet most:

| Licence | What it lets you do | Models |
|---|---|---|
| **Apache 2.0** | Anything, commercial use included: keep the licence notice, and say if you changed the files. It also lets you use any patents the authors hold on it. | SmolLM2, Qwen2.5 (most sizes), Mistral's small models |
| **MIT** | Anything, commercial use included: keep the copyright notice. Shorter than Apache 2.0, with no patent clause. | Phi-4-mini, GPT-2 |
| **A model's own licence** | Commercial use, with conditions written by the company. The Llama licence asks for a separate licence from Meta if your product has more than 700 million monthly users, asks you to show "Built with Llama", and comes with a list of uses that aren't allowed. Gemma's terms come with a list of banned uses too. | Llama 3.x, Gemma |
| **Non-commercial** (like CC BY-NC 4.0) | Research and personal use only. You can't use it in anything you sell, or at most jobs. | Some research models, like Jina's reader-lm |

Two habits: check the licence **on the model's own page** (a fine-tuned copy
keeps its base model's licence, whatever its uploader wrote), and prefer
Apache 2.0 or MIT when you'll ship the model, because nobody has to read the
small print.

## The Hugging Face Hub

The [Hugging Face Hub](https://huggingface.co/models) is where open models
are published: over two million of them. Each model has a **repo**, named
`owner/name`, like `HuggingFaceTB/SmolLM2-360M-Instruct`, with:

- a **model card** (its `README.md`): what the model is for, how it was
  trained, how well it does, its limits, and its licence. Read it first.
- the **files**: the weights, the tokenizer, and a config. A repo is a Git
  repository, so every change is a **commit**, with an id like
  `a10cc1512eabd3dde888204e902eca88bddb4951`.
- **Instruct** or base: a base model only continues text; an instruct (or
  chat) model was trained further to follow instructions and chat. For an
  assistant, take the instruct one.

**Pin the revision.** A repo can change under you: its owner can upload new
weights, or a fixed tokenizer, under the same name. Code that downloads
`HuggingFaceTB/SmolLM2-360M-Instruct` gets whatever is newest today, so its
results can change tomorrow. Name the commit, and you get the same files
every time:

```python
AutoModelForCausalLM.from_pretrained("HuggingFaceTB/SmolLM2-360M-Instruct",
                                     revision="a10cc1512eabd3dde888204e902eca88bddb4951")
```

The course's own models are pinned this way (you've used them since
*Embeddings and search*). When a library downloads from the Hub without a
token, it may warn about **unauthenticated requests** and suggest setting
`HF_TOKEN`. It's harmless: public models need no token. (This module
downloads nothing from the Hub itself: Ollama brings its own files.)

**Gated models.** Some repos make you ask first: you log in, accept the
licence (and often share your name and email), and only then may you
download the files, with a token. Llama and Gemma are gated. That's fine for
you at your desk, but every teammate, every CI run and every server then
needs an account and a token: one more thing to set up and to keep secret.

**Safetensors, not pickles.** Weights come in a few file formats:

- `*.safetensors`: only numbers, and the names and shapes of the tables
  they're in. Loading one can't run any code. Use these.
- `*.bin`, `*.pt` and `*.pth`: usually PyTorch's **pickle** format. A pickle
  can hold Python code that runs when you load it, so a pickle from a
  stranger can do anything your account can. PyTorch 2.6 and later load only
  plain data by default (`torch.load(..., weights_only=True)`); never turn
  that off for a file you didn't make.
- `*.gguf`: one file with everything (weights, tokenizer, chat template and
  settings), usually **quantised** (see *Quantisation from scratch*). It's
  the format of llama.cpp and Ollama.

**The Hub has an API.** Everything on a model's page is also JSON, at
`https://huggingface.co/api/models/<owner>/<name>`. That's how the facts in
your starter's `hub_models.json` were fetched, on 2026-12-19, for nine small
models. Look at one, in the terminal (`uv run python`, in the course folder):

```python
>>> import json
>>> models = json.load(open("work/llm-open-models/hub_models.json"))["models"]
>>> models[0]
{'id': 'HuggingFaceTB/SmolLM2-360M-Instruct', 'licence': 'apache-2.0', 'gated': False, 'parameters': 361821120, 'downloads': 244147, 'gguf_builds': 79, 'ollama': 'smollm2:360m', 'revision': 'a10cc1512eabd3dde888204e902eca88bddb4951'}
>>> [(m["id"], m["gated"]) for m in models if m["gated"]]
[('meta-llama/Llama-3.2-1B-Instruct', 'manual'), ('google/gemma-3-270m-it', 'manual')]
```

- `licence`: the licence's short name on the Hub (`apache-2.0`, `mit`,
  `llama3.2`, `gemma`, `cc-by-nc-4.0`...).
- `gated`: `False`, or how access is granted: `"auto"` (accepted at once) or
  `"manual"` (the owner approves you). Anything but `False` means you must
  ask first, so test it with `if model["gated"]:`, not `== True`.
- `parameters`: how many weights, counted in the safetensors files.
- `downloads`: in the last 30 days.
- `gguf_builds`: how many GGUF copies other people have made of it on the Hub.
- `ollama`: its name in [Ollama's library](https://ollama.com/library), or
  `None` if it has none. (Ollama can also run a GGUF from the Hub directly,
  `ollama run hf.co/<owner>/<repo>`, but a library build is the easy path.)
- `revision`: the commit to pin.

## Why run a model yourself

A hosted model is bigger, smarter and faster than anything your laptop can
run. So why bother?

- **Privacy.** The text never leaves your machine. For medical notes, legal
  papers, a company's source code or customer data, that can be the only way
  you're allowed to use a model at all.
- **Cost.** No bill per token. If you send millions of small requests (tag
  every support ticket, say), a small local model can be far cheaper than a
  hosted one, once you have the hardware.
- **Offline.** It works on a plane, in a lab with no internet, or when the
  provider is down.
- **Control.** The model never changes unless you change it. A hosted model
  can be updated or retired under you; your pinned file can't.
- **Latency.** No trip across the internet, and no queue behind other
  customers. (A small model on a slow CPU can still be slower in total:
  you'll measure it.)

And what it costs: hardware, your time to run it, and quality. A model small
enough for a laptop knows less, follows instructions less reliably, and
makes more mistakes. Whether it's good enough is a question you answer with
an eval, as in every module since *Evals 1: test sets and metrics*. That's what Task 4 does.

## Quantisation from scratch

A model's weights are numbers, and the computer stores each one in some
number of **bits**:

| Format | Bits per weight | What it is |
|---|---|---|
| fp32 | 32 | full precision: how models are trained |
| fp16 (or bf16) | 16 | half precision: how most models are published |
| q8_0 | about 8.5 | 8-bit whole numbers, with a scale for each block of 32 |
| q4_K_M | about 5 | mostly 4-bit, with some tables kept at 6 bits (on a big model) |

So the memory a model's weights need is simply:

```
memory (bytes) ≈ parameters × bits per weight ÷ 8
```

SmolLM2 360M in fp16: 361,821,120 × 16 ÷ 8 = 724 million bytes, about
724 MB. A 7-billion-parameter model in fp16 needs 14 GB, more than most
laptops have free. In 4 bits, it needs about 3.5 GB. That's why local models
are **quantised**: their weights are rounded to fewer bits.

How rounding to 4 bits works, roughly: take a block of 32 weights. Find the
biggest one, and store that as a **scale**. Divide each weight by the scale,
so they all lie between -1 and 1, and round each to the nearest of 16 steps
(4 bits can count 0 to 15). To use a weight, multiply its step back by the
scale. Each weight now costs 4 bits, plus a share of its block's scale. You
lose detail: two weights that were 0.30 and 0.33 of the scale may land on the
same step.

![Three editions of the same book, from a great tome down to a pocket book, lie open at the same painted sunset: the tome's sky is blended from countless shades, the middle book's looks almost the same, and the pocket book's is a few flat bands of colour, though every hill is still there: quantising keeps every number and stores each one more coarsely, so the file shrinks and a little detail goes.](images/the-same-picture-coarser.webp)

The names in a GGUF file say how it was done:

- **`q8_0`**: 8 bits per weight, one scale per block of 32. Almost no loss.
- **`q4_K_M`**: a **K-quant**, llama.cpp's smarter scheme: blocks of 256
  weights made of smaller blocks, each with its own scale. The `M` ("medium")
  keeps the tables that matter most (some of the attention and feed-forward
  weights) at 6 or 8 bits. The most popular choice: a big saving for a small
  loss.
- **`fp16`** (written `F16`): not quantised at all.

Real files are bigger than the formula: the scales cost bits, and so do the
tables a format keeps at higher precision. Small models feel it most. In
SmolLM2's `q4_K_M` file, only 11% of the weights are really 4-bit. A K-quant
needs rows whose length divides by 256, and most of SmolLM2's rows are 960
long, so llama.cpp falls back to an older 5-bit format, `Q5_0`, for 64% of
the weights:
[its quantiser](https://github.com/ggml-org/llama.cpp/blob/master/src/llama-quant.cpp)
swaps `Q4_K` for `Q5_0`, and `Q6_K` for `Q8_0`, when a row doesn't fit. Its
word table (the embeddings: one row of 960 numbers for each of its 49,152
tokens, 14% of the weights) is kept at 8 bits. You'll measure the real bits
per weight in Task 4. Ask Ollama's own API with `"verbose": true` and it
lists every table and its format.

**The quality cost.** Fewer bits means the model's answers drift from the
original's. At 8 bits you'll rarely see a difference; at 4 bits a big model
loses a little, a small one more; below 4 bits, quality falls fast. The only
way to know for your task is to measure it. You will.

## Sizing the hardware

A model needs room for more than its weights:

```
memory ≈ parameters × bits ÷ 8 (the weights)
       + the context's memory (the "KV cache": grows with the context length)
       + the runtime itself
```

Your `memory_gb()` in Task 1 adds a flat 1 GB for the last two: rough, but
on the safe side for a small model with Ollama's default context of 4,096
tokens. On the course's test Mac (described at the end of this section),
`ollama ps` showed the 271 MB `q4_K_M` file using 517 MB once loaded, and the
726 MB `fp16` file 922 MB: the rest is the context's memory and the
runtime's.

Where that memory is decides the speed:

- **On a CPU**, the model sits in ordinary memory (RAM). Writing each token
  reads every weight once, so speed is set mostly by how fast memory can be
  read: fewer bits, fewer bytes to read, more tokens a second. A free GitHub
  Codespace has 2 cores and 8 GB, of which about 4.3 GB was free when the
  course measured it: room for a model up to about 3 billion parameters at
  4 bits, slowly.
- **On a GPU**, the model must fit in the GPU's own memory (VRAM), and runs
  many times faster. A free Colab T4 has 15 GB.
- **On a Mac with Apple silicon**, the GPU shares the main memory, so a Mac
  runs bigger models than its GPU's size suggests. But **not in Docker**:
  Docker on a Mac runs Linux in a small virtual machine, which can't use the
  Mac's GPU, so Ollama in a container runs on the CPU only. (The Ollama app
  for macOS uses the GPU.)

All this module's timings come from Ollama 0.40.24 in Docker on an Apple M1
Mac, in Docker's virtual machine with **2 CPUs and 8 GB**: about the size of
a free Codespace, though a Codespace's CPUs will be slower.

## Ollama

[Ollama](https://ollama.com) runs open models on your computer. It's built on
llama.cpp, the C++ engine that made GGUF, and it adds:

- a **library** of ready-made GGUF builds, with short names and **tags**:
  `smollm2:360m-instruct-q4_K_M` is the model `smollm2`, the tag
  `360m-instruct-q4_K_M` (size, kind, quantisation). Its
  [library page](https://ollama.com/library/smollm2/tags) lists every tag.
- **commands**: `ollama pull <name>` downloads a model, `ollama run <name>`
  chats with it in the terminal, `ollama list` shows what you have,
  `ollama ps` shows what's loaded in memory, and `ollama rm <name>` deletes
  one.
- a **server** on port 11434, with two APIs: an **OpenAI-compatible** one at
  `http://localhost:11434/v1`, the same shape as Gemini's and OpenRouter's,
  and its **own** at `http://localhost:11434/api`.

**Name the tag in full.** A name without a tag means its `latest` tag, and
the short tags may not be what you think:

| You write | You get |
|---|---|
| `smollm2:360m-instruct-q4_K_M` | 271 MB, 4-bit |
| `smollm2:360m-instruct-q8_0` | 386 MB, 8-bit |
| `smollm2:360m-instruct-fp16` | 726 MB, not quantised |
| `smollm2:360m` | the same file as `-fp16`: 726 MB |
| `smollm2` | the 1.7B model: 1.8 GB |

Because the OpenAI-compatible API has the same shape as a hosted provider's,
your code doesn't change: only `LLM_BASE_URL` and `LLM_MODEL` do. Ollama
ignores the key, but send one anyway (any word will do): OpenAI's client
libraries require one, hosted providers check it, and so does the fake
model.

**Serving many users.** Ollama is made for one person, or a small team. To
serve a model to many users at once on GPUs, teams use an **inference
server** such as [vLLM](https://docs.vllm.ai): it answers many requests
together in one batch, and keeps the GPU's memory packed, so it gets far more
tokens a second out of the same GPU. It speaks the same OpenAI-compatible
API, so the code you write here would talk to it unchanged.

## Ollama in a container

You'll run Ollama the way you ran Postgres in *Multi-service apps with Docker Compose*: as a service
in a `compose.yaml`. Your starter has an empty `work/llm-open-models/compose.yaml`;
this is what goes in it (Task 2):

```yaml
services:
  ollama:
    image: ollama/ollama:0.40.24
    ports:
      - "127.0.0.1:11434:11434"
    volumes:
      - ollama-models:/root/.ollama

volumes:
  ollama-models:
```

- `image: ollama/ollama:0.40.24`: a pinned version, never `latest`, so your
  setup can't change under you.
- `ports`: read it right to left, as in *Vector databases*:
  Ollama's port, 11434 inside the container, on port 11434 of your computer,
  and only at the address `127.0.0.1`, so your code reaches it at
  `http://localhost:11434`. Ollama has no password or key of its own, so
  anyone who can reach the port can use your models, pull new ones and delete
  them. Without `127.0.0.1:`, Docker opens the port on every network your
  computer is on, shared Wi-Fi included.
- `volumes`: a **named volume**, `ollama-models`, at `/root/.ollama`, where
  Ollama keeps the models it pulls. They survive when the container is made
  again, and they stay out of your course folder (and out of Git).

**It's a big download.** The image is about 3.5 GB to download on an Intel or
AMD computer (a Codespace) and 2.6 GB on Apple silicon, and it takes more
room unpacked: 6.3 GB on this Mac. The three models add 1.4 GB. Make
sure you have about 8 GB free before you start.

**Read this now; you run it in Task 2, step 4**, once your `compose.yaml`
has the service in it (the starter's is empty, and Compose would say
`empty compose file`).

Compose looks for `compose.yaml` in the folder you're in. To run every
command from the course folder, tell it where the file is, with `-f`, as in
*Vector databases*:

```bash
docker compose -f work/llm-open-models/compose.yaml up -d
```

`-d` runs it in the background. The first time, Docker downloads the image:
2.6 to 3.5 GB, so it takes a few minutes, longer on a slow connection.
Check that Ollama answers:

```bash
curl http://localhost:11434/api/version
```

```
{"version":"0.40.24"}
```

Then pull the three models into it. `docker compose exec ollama` runs a
command inside the `ollama` service's container:

```bash
docker compose -f work/llm-open-models/compose.yaml exec ollama ollama pull smollm2:360m-instruct-q4_K_M
docker compose -f work/llm-open-models/compose.yaml exec ollama ollama pull smollm2:360m-instruct-q8_0
docker compose -f work/llm-open-models/compose.yaml exec ollama ollama pull smollm2:360m-instruct-fp16
docker compose -f work/llm-open-models/compose.yaml exec ollama ollama list
```

```
NAME                            ID              SIZE      MODIFIED
smollm2:360m-instruct-fp16      297281b699fc    725 MB    2 minutes ago
smollm2:360m-instruct-q8_0      dfd48b1fa28f    386 MB    7 minutes ago
smollm2:360m-instruct-q4_K_M    4ca41655e80e    270 MB    9 minutes ago
```

Try one in the terminal: `docker compose -f work/llm-open-models/compose.yaml
exec ollama ollama run smollm2:360m-instruct-q4_K_M "What is a Git branch?"`.

When you're done with it, from the course folder (below, `...` stands for
`docker compose -f work/llm-open-models/compose.yaml`):

- `... stop` stops the container; `... start` starts it again, with the
  models still there.
- `... down` removes the container, but keeps the volume, so the models stay.
- `... down -v` removes the volume too: the models are deleted (1.4 GB
  back). `docker image rm ollama/ollama:0.40.24` deletes the image.

**Where Ollama runs.** `localhost` means the machine your code runs on, so
Ollama must run **there**:

- **In a GitHub Codespace**, Docker works inside the Codespace, so the steps
  above work as they are, in the Codespace's terminal. (Or install Ollama
  itself in the Codespace: `curl -fsSL https://ollama.com/install.sh | sh`,
  then `ollama serve` in a second terminal, and `ollama pull ...` without the
  `docker compose -f ... exec ollama` part.)
- **On your own computer**, run the steps above in a terminal there, with
  Docker Desktop running. Or use the normal installer from
  [ollama.com/download](https://ollama.com/download), and `ollama pull ...`
  directly. On a Mac, the installed app is faster: it uses the GPU.

Whichever way, Ollama answers at `http://localhost:11434`, and the rest of
this module is the same. (If you used Ollama in an earlier module, you may
have pulled `llama3.2:3b` there, 2 GB: this module doesn't need it, and
`ollama rm llama3.2:3b` gives the room back.) If something else already uses port 11434 (an
Ollama app you installed earlier, say), `docker compose up` may say the port
is taken, but it may also start without a word while the other program keeps
answering on `localhost:11434`. Check with `curl http://localhost:11434/api/version`:
if it doesn't print `{"version":"0.40.24"}`, it isn't your container (see
*Reading an error*).

## Keeping model files out of Git

Model files are big: 271 MB for the smallest file here, gigabytes for most.
GitHub refuses any file over 100 MB, and a repo that once held one stays big
for ever, because every clone downloads its whole history. So:

- **Weights go elsewhere**: to the Hugging Face Hub (a model repo, made for
  exactly this), to **Git LFS** (Large File Storage: Git keeps a small
  pointer, and the file lives on a separate server), or to an **artifact
  store** (a bucket, or your team's model registry).
- **The repo keeps what makes them**: the script, its config (which model,
  which revision, which settings) and its results.

So each project that touches models gets a `.gitignore` for model files.
Yours, in `work/llm-open-models/.gitignore` (Task 2):

```
# Model files: weights go to the Hugging Face Hub, Git LFS or an artifact store.
# Commit the script, its config and its results.
*.gguf
*.safetensors
*.bin
models/
.ollama/
```

The course folder's own `.gitignore` already has most of these lines, as a
safety net. Your project's file still says them, because a project is often
copied somewhere that doesn't have the course's. Ask Git which rule ignores a
file (the file needn't exist):

```bash
git check-ignore -v work/llm-open-models/smollm2.gguf
```

```
work/llm-open-models/.gitignore:3:*.gguf	work/llm-open-models/smollm2.gguf
```

It names the file and line whose rule matched: the deepest `.gitignore` wins.
If it prints nothing, nothing ignores the file.

## Start the fake model

The fake model needs a terminal of its own, because it keeps running, waiting
for requests, until you stop it.

1. Open a **second terminal**: click the `+` in the terminal panel.
2. In it, in the course folder, run:

   ```bash
   uv run course fake-llm llm-open-models
   ```

   You'll see:

   ```
   Fake model server for llm-open-models, with course-model
     OpenAI-compatible base URL: http://127.0.0.1:8100/v1
     Anthropic-style messages:   http://127.0.0.1:8100/v1/messages
     Ollama's own API:           http://127.0.0.1:8100/api/tags and http://127.0.0.1:8100/api/show (no key)
     Any key that isn't empty works, for example course-test-key. It never calls a real model.
   Ready: http://127.0.0.1:8100/v1  (press Ctrl+C to stop it)
   ```

3. Leave it running, and go back to your **first** terminal for everything
   else.

Its first line names `course-model`, the fake's usual model, but it answers
to any model name, the SmolLM2 tags included. It answers at
`http://127.0.0.1:8100`, like an Ollama would at
`http://localhost:11434`: the OpenAI-compatible API under `/v1`, and Ollama's
own `/api/tags` and `/api/show`. It knows the three SmolLM2 files, and their
recorded answers to the lesson's prompts. For each request it prints a line,
like `POST /v1/chat/completions -> 200  (rule 'hello-q4')`: the rule is the
recorded reply it chose. To stop it, click in its terminal and press
**Ctrl+C**.

If it says `Port 8100 is already in use`, a fake model is already running in
another terminal, maybe one you started for an earlier module. The message
says which module it serves, and so does the first line in that terminal:

- **`llm-open-models`**: it's this module's. Use that one.
- **Another module** (like `llm-agent-frameworks`): its recorded replies are
  for that module, so this lesson's examples would get the wrong answers.
  Click in its terminal, press **Ctrl+C**, and run the command above again.
- If you can't find it, run this one on another port:
  `uv run course fake-llm llm-open-models --port 8101`. Then use `8101` in
  place of `8100` in `LLM_BASE_URL` in `work/llm-open-models/.env`, and in
  this lesson's examples.

## Your .env file

Your program reads three settings: where the model API is, your key, and which
model to ask. They live in a file called `.env`, not in your code, so the same
code can talk to the fake model now and your Ollama later. Your module folder
gets its own `.env`, for the fake model. Copy the example, in the course
folder:

```bash
cp work/llm-open-models/.env.example work/llm-open-models/.env
```

```
LLM_BASE_URL=http://127.0.0.1:8100/v1
LLM_API_KEY=course-test-key
LLM_MODEL=smollm2:360m-instruct-q4_K_M
```

`course-test-key` only works with the fake model, so it's no secret. A real key
is, and it goes in a `.env` file too. So a `.env` file must **never** be
committed. The `.gitignore` at the top of the course folder has a line `.env`,
which covers a `.env` in any folder. Check that Git ignores yours:

```bash
git check-ignore -v work/llm-open-models/.env
```

```
.gitignore:21:.env	work/llm-open-models/.env
```

It names the line of `.gitignore` that covers the file. If the command prints
nothing, put a line `.env` back in the `.gitignore` at the top of the course
folder. The checks fail if Git tracks a `.env` file, and if a file in
`work/llm-open-models/` looks like it holds a real key.

In Task 5 you'll put your Ollama's settings in a second `.env`, at the top of
the course folder. Your code reads the one in `work/llm-open-models/` first,
and a setting it already has is never replaced, so trying your code keeps
using the fake model.

## The code you're given

Your starter has two files of code:

- **`shared.py`**: given code. You don't change it.
  - `load_hub_models()` reads `hub_models.json` (see *The Hugging Face Hub*).
  - `post(client, body)` sends one request to `/chat/completions` and gives
    back the whole reply, as a dictionary. A 429 or 503 is tried again,
    waiting as long as the `Retry-After` header says, as in earlier modules.
    A timeout isn't caught: your `chat()` deals with that (Task 3).
  - `MODELS`, the three tags you compare.
  - The lesson finder (see *Measuring quality: the lesson finder*):
    `LESSONS`, `QUESTION_IDS`, `EXAMPLE_IDS`, `load_questions(ids)` and
    `finder_messages(question, examples)`.
  - `SPEED_PROMPTS` and `SPEED_MAX_TOKENS`, for *Measuring speed*.
- **`golocal.py`**: **yours**. Its top has the settings (`MEMORY_GB`,
  `Q4_BITS`, `OVERHEAD_GB`, `OPEN_LICENCES`, `TIMEOUT`, `HELLO`,
  `ASSISTANT_SYSTEM`); its end has `show_table()` and `main()`, which print a
  table and run the file. You write the functions in between.

You also write two files from scratch: `compose.yaml` (the starter's is
empty) and `.gitignore` (Task 2).

## Ollama's own API

The OpenAI-compatible API has no word for "file size" or "quantisation":
those are Ollama's own ideas, so they're in Ollama's own API, at the
server's root, not under `/v1`:

- `GET /api/tags` lists the models you've pulled, each with its `name`, its
  `size` in bytes, and `details` (its `quantization_level`, its
  `parameter_size`...). ([Ollama's docs](https://docs.ollama.com/api/tags))
- `POST /api/show` with `{"model": "<name>"}` describes one model: its
  `details`, its licence, its chat template, and `model_info`, the facts
  stored in the GGUF file, like `general.parameter_count`.
  ([Ollama's docs](https://docs.ollama.com/api-reference/show-model-details))

Neither needs a key. The fake serves both. With the fake running, at the
Python prompt:

```python
>>> import httpx
>>> root = "http://127.0.0.1:8100"
>>> tags = httpx.get(root + "/api/tags").json()
>>> [(m["name"], m["size"]) for m in tags["models"]]
[('smollm2:360m-instruct-q4_K_M', 270603315), ('smollm2:360m-instruct-q8_0', 386417713), ('smollm2:360m-instruct-fp16', 725566512)]
>>> info = httpx.post(root + "/api/show", json={"model": "smollm2:360m-instruct-q4_K_M"}).json()
>>> info["details"]["quantization_level"], info["model_info"]["general.parameter_count"]
('Q4_K_M', 361821120)
>>> round(270603315 * 8 / 361821120, 2)
5.98
```

So the "4-bit" file really costs about 6 bits a weight: the scales, the
5-bit fallback for SmolLM2's 960-long rows, and its word table at 8 bits (see
*Quantisation from scratch*). Llama 3.1 8B's rows do divide by 256, and
its `q4_K_M` file is 4.9 GB for 8 billion weights: under 5 bits a weight
([its tags](https://ollama.com/library/llama3.1/tags)).

**A trap: the base URL ends in `/v1`.** Your code has `LLM_BASE_URL`,
`http://localhost:11434/v1`, and `httpx` adds a path to the **end** of a
client's base URL: a client made with `base_url=".../v1"` asks
`.get("/api/tags")` at `.../v1/api/tags`, which doesn't exist (404). Take
`/v1` off first, and ask the root:

```python
>>> base_url = "http://127.0.0.1:8100/v1"
>>> base_url.rstrip("/").removesuffix("/v1")
'http://127.0.0.1:8100'
```

`.rstrip("/")` first, because a base URL may end in a slash (Gemini's docs
write theirs that way).

## The first call is slow

Ollama doesn't keep every model in memory. The first request for a model
**loads** it: reads the file from disk into memory, and gets it ready. Only
then does it start writing. On this Mac, in Docker, a five-token answer
took 7 seconds from `q4_K_M` and 15 from `fp16` when the model wasn't
loaded, and a fifth of a second once it was. (The very first call after
the pull, a 100-token answer, took 22 to 29 seconds.) A bigger model on a
slow disk can take minutes. After that, Ollama keeps the model loaded, and
the next request is quick.

How long it stays loaded is **keep-alive**: 5 minutes after its last request,
by default. Then Ollama unloads it to free the memory, and the next request
loads it again. You can change it
([Ollama's FAQ](https://docs.ollama.com/faq)):

- for the whole server, with `OLLAMA_KEEP_ALIVE` (like `30m`, or `-1` for
  "never unload"), set where Ollama starts: in `compose.yaml`, under the
  service, `environment: [OLLAMA_KEEP_ALIVE=30m]`;
- for one request, with `"keep_alive"` in a request to Ollama's **own** API
  (`/api/chat`, `/api/generate`).

**Don't put `keep_alive` in an OpenAI-compatible request.** Ollama's docs
([OpenAI compatibility](https://docs.ollama.com/api/openai-compatibility))
don't list it there, and the same code also talks to hosted providers:
Gemini's OpenAI-compatible API refuses a field it doesn't know with a 400 (as
it does `seed`). Your client stays plain, and Ollama's own settings live with
Ollama.

So a client for a local model needs two things a hosted one rarely does:

- **A longer timeout.** `httpx` gives up after 5 seconds by default; your
  earlier clients waited 60. `TIMEOUT` is 120 seconds, room for a load.
- **One more try.** If the first request still times out (a big model, a
  slow disk), the model has usually finished loading by the time you ask
  again. So catch the timeout once, and send the same request again. Only
  once: if it times out twice, something is really wrong, and a loop would
  wait for ever.

```python
try:
    return post(client, body)
except httpx.TimeoutException:
    print("(no answer in time: the model may still be loading. Trying once more.)",
          file=sys.stderr)
    return post(client, body)
```

The fake model can pretend to load. A check's client waits only 1 second, and
the fake takes 2 seconds to answer `Are you awake yet?` the first time, then
answers at once.

## Measuring speed

**Tokens per second** is how fast a model writes: the tokens in its reply,
divided by the seconds it took. The reply's `usage` counts the tokens for
you, as with every provider since *How LLMs work, for builders*. With the fake running, in
`python -i` (see *Try your function*; it needs your Task 3 `connect()`):

```python
>>> client, model = connect()
>>> reply = post(client, {"model": model, "messages": [{"role": "user", "content": SPEED_PROMPTS[1]}], "max_tokens": SPEED_MAX_TOKENS})
>>> reply["usage"]["prompt_tokens"], reply["usage"]["completion_tokens"], reply["usage"]["total_tokens"]
(43, 91, 134)
```

`completion_tokens` are the ones it **wrote**; `prompt_tokens` the ones it
read. Count only `completion_tokens`, not `total_tokens`: reading a short
prompt is quick, and it isn't what you're measuring.

Three rules make the number fair:

1. **Warm up first.** Send one request you don't time: it loads the model.
   Time the first one and you've measured the disk.
2. **Ask everyone for the same.** `SPEED_PROMPTS` are two prompts that make a
   model write a paragraph, and `max_tokens=SPEED_MAX_TOKENS` (100) stops
   every reply at 100 tokens, so each model writes about as much.
3. **Time with a stopwatch, not the clock.** `time.perf_counter()` gives
   seconds from a fixed point, precise to well under a millisecond:

   ```python
   started = time.perf_counter()
   reply = chat(client, model, messages, max_tokens=SPEED_MAX_TOKENS)
   seconds = time.perf_counter() - started
   ```

Add up the tokens and the seconds over the prompts, and divide once. The
time includes reading the prompt, so this is a little lower than the pure
writing speed, which is fine: it's what a user waits for. On the fake model,
the speeds mean nothing (it answers as fast as its script says); the real
ones come in Task 5.

## Measuring quality: the lesson finder

Speed is half of it. Does the 4-bit file still answer well? You need a small
eval, as in *Evals 1: test sets and metrics*: questions with known answers, a score, and the same
questions for every model.

The task is the **lesson finder**: given a beginner's question, which of the
course's eight lessons answers it? The questions come from the course's
dataset, `data/finetune-questions.jsonl`: 435 questions, each labelled with
its lesson. (Later modules train models on this same task.) Each question
belongs to a **split**: `train` or `held_out`. Held-out questions are kept
for testing only, so a score on them is honest. At the `python -i` prompt
(`uv run python -i work/llm-open-models/golocal.py`, see *Try your
function*), which has `load_questions` from `shared.py`:

```python
>>> questions = load_questions(QUESTION_IDS)
>>> len(questions), questions[0]
(10, {'id': 'q001', 'question': 'What are the three places where Git keeps your work?', 'lesson': 'git-commits', 'answer': 'Git keeps your work in the working folder, the staging area, and the history.', 'split': 'held_out'})
>>> examples = load_questions(EXAMPLE_IDS)
>>> [e["split"] for e in examples], [q["split"] for q in questions][:3]
(['train', 'train', 'train'], ['held_out', 'held_out', 'held_out'])
```

`finder_messages(question, examples)` builds the prompt: a system message
that lists the eight lessons and asks for JSON only, then the three examples
as earlier turns (a question, and the answer as JSON), then the question.
That's few-shot prompting from *Prompt engineering*:

```python
>>> questions, examples = load_questions(QUESTION_IDS), load_questions(EXAMPLE_IDS)
>>> messages = finder_messages(questions[0]["question"], examples)
>>> len(messages)
8
>>> messages[-2:]
[{'role': 'assistant', 'content': '{"lesson": "python-testing"}'}, {'role': 'user', 'content': 'Question: What are the three places where Git keeps your work?\nReply with JSON naming the lesson that answers it.\nJSON:'}]
```

Each reply is scored twice:

- **Valid JSON**: the whole reply, as it stands, is a JSON object with a
  `"lesson"` string. A reply wrapped in a ```` ``` ```` fence, or with words
  after the JSON, isn't: code that reads it with `json.loads` would crash.
- **Right lesson**: it's valid, and the lesson is the labelled one.

Ask with `temperature=0`, so the model picks its most likely answer every
time, and two models (or two runs) can be compared fairly.

**Ten questions is a small eval.** Each question is 10 percentage points, so
one lucky or unlucky answer moves a score a lot (*Evals 1: test sets and metrics* measured how
much). It's enough to see a big drop, which is what you're looking for; not
enough to rank two close models. The labels are a little noisy too: the Git
lessons overlap, so "the" lesson is sometimes a matter of opinion.

## Real models

The checks only ever use the fake model. Task 5 runs your code on your own
Ollama, and the optional Task 6 on a hosted model too. Only the settings
change, never your code:

| Where | `LLM_BASE_URL` | A model |
|---|---|---|
| Your Ollama (Task 5) | `http://localhost:11434/v1` | `smollm2:360m-instruct-q4_K_M` |
| Google Gemini (free key, Task 6) | `https://generativelanguage.googleapis.com/v1beta/openai/` | `gemini-3.5-flash-lite` |
| OpenRouter (free models end in `:free`, Task 6) | `https://openrouter.ai/api/v1` | `google/gemma-4-31b-it:free` |

The fake gives one recorded answer to each prompt it knows, and a short
default for everything else. A real model writes a new answer each time
(the same one only at temperature 0), to any prompt, and its answers are
often longer than the fake's: a hosted model's especially. So expect other
words than this lesson shows, wherever the temperature isn't 0.

Free models on OpenRouter come and go: its
[models page, filtered for free models](https://openrouter.ai/models?max_price=0)
shows today's. Your code never sends `seed` or `keep_alive`: Gemini's
OpenAI-compatible API refuses a request with a field it doesn't know.

A real key is a secret: it stays in `.env`, which Git ignores. Never paste it
into `golocal.py`, a commit, or a chat. If a key ever gets committed, delete it
from the file and commit, and treat the key as leaked even if you never
pushed: the old commit still holds it, in your Git history. Delete it on the
provider's website, and make a new one.

## Functions

The rules from *Your first Python functions* still hold. Three things to know
for this module:

- **Keep the `def` lines as the starter has them.** The checks call each
  function with the arguments its `def` line names, like
  `reasons_against(model, budget_gb=2)` or `chat(client, model, messages,
  temperature=0)`.
- **Use the arguments you're given**, not the settings at the top of the
  file: `budget_gb`, not `MEMORY_GB`; `licences`, not `OPEN_LICENCES`; the
  `client` and `root` you're passed, not a URL written into the function.
  The settings are only the defaults.
- **`return` gives a value back**; `print()` only shows it.

## Try your function

Before you ask the course to check your work, try your code yourself. Make
sure the fake model is running in your second terminal, and that you've made
your `.env` (see *Your .env file*). Then, in your first terminal:

```bash
uv run python work/llm-open-models/golocal.py pick
```

The other commands are `hello`, `ask "<a question>"`, `compare` and `hosted`
(see the top of `golocal.py`). To try several things, use the prompt
instead:

```bash
uv run python -i work/llm-open-models/golocal.py
```

With `-i`, Python only loads the file: no command runs, and you get the `>>>`
prompt with all your functions ready.

**Paste this line every time you restart** `python -i`, before you try a
function that calls the model:

```python
client, model = connect()
```

(It needs your `connect()` from Task 3. Before that, the examples use
`base_url = "http://127.0.0.1:8100/v1"` and `root = "http://127.0.0.1:8100"`
instead.)

The prompt loads your file **once**, when it starts. After you edit and save
`golocal.py`, type `exit()`, run the same command again (the Up arrow key
brings it back), and paste the line again.

Don't leave test lines like `print(pick_model(...))` at the bottom of
`golocal.py`. The checks load your whole file, and a stray line runs as soon
as it loads.

## Reading an error

Read a traceback from the bottom up: the last line says **what** went wrong,
the `File` lines above it say **where**. These are the ones you'll meet:

| Last line | What it usually means |
|---|---|
| `NotImplementedError` | Your code ran a function you haven't written yet. The lowest `File` line in your `golocal.py` names it: replace its `raise NotImplementedError` line. |
| `httpx.ConnectError: [Errno 111] Connection refused` | Nothing is listening there. Is the fake model running in your second terminal? (The `Errno` number varies: 61 on a Mac.) |
| `httpx.ConnectError: [Errno 111] Connection refused` on port 11434, or, under `course live`, `502 Bad Gateway` and `502 means course live couldn't reach your provider` | Ollama isn't running on the machine your code runs on. Start it (`docker compose -f work/llm-open-models/compose.yaml up -d` in the course folder, or `ollama serve`), and in a Codespace, run it in the Codespace (see *Ollama in a container*). |
| `bind: address already in use` (from `docker compose up`) | Something else uses port 11434: an Ollama app you installed earlier, maybe. Quit it, or use it instead of the container. |
| No error, but `curl http://localhost:11434/api/version` doesn't print `{"version":"0.40.24"}` (another version, or the fake's reply, or 404s for models you pulled) | Another program holds port 11434 and answers in place of your container. Find it: `lsof -nP -iTCP:11434 -sTCP:LISTEN` (on Windows, `netstat -ano \| findstr 11434`) names it and its PID. Quit it (or `kill <PID>`), then `docker compose -f work/llm-open-models/compose.yaml up -d` again. If it's an Ollama app you chose on purpose, its version differs and that's fine: pull the three models with it instead. |
| `LocalError: the model API answered 404: {"error":{"message":"model 'smollm2:360m-instruct-q4_K_M' not found","type":"not_found_error","param":null,"code":null}}` | Ollama hasn't got that model. Pull it: `docker compose -f work/llm-open-models/compose.yaml exec ollama ollama pull smollm2:360m-instruct-q4_K_M`. |
| `httpx.HTTPStatusError: Client error '404 Not Found' for url '.../v1/api/tags'` | Ollama's own API is at the root, not under `/v1`: use `ollama_root(base_url)`. |
| `LocalError: the model API answered 401: ...` | No key was sent. Ollama itself doesn't mind, but the fake model and hosted providers do: send `Authorization: Bearer ollama`. |
| `httpx.ReadTimeout` | No answer within the client's timeout, twice. Is the client's timeout `TIMEOUT` (120 s)? Is the computer short of memory (`docker stats` shows the container's)? |
| `KeyError: 'LLM_BASE_URL'` | There's no `.env` in `work/llm-open-models/`: copy `.env.example` to `.env`. |
| `KeyError: 'license'` | The key in `hub_models.json` is spelled `licence`. |
| `json.decoder.JSONDecodeError: ...` (in `score_reply`) | A reply isn't JSON. That's a score of "not valid", not a crash: catch `ValueError` around `json.loads`. |
| `LocalError: the model API answered 429: ...` | A hosted model's free tier allows only so many requests a minute, and `post` already tried 4 times (Task 6). Wait a minute, then try again. |
| `LocalError: the model API answered 402: ...` | The key's project has billing turned on, with no credit. Make a new key in a new project on the free tier. |
| An answer like `I'm the course's fake model for llm-agent-frameworks...` | The fake model on port 8100 is another module's. Stop it and start this one (see *Start the fake model*). |
| `yaml... found character '\t'`, or `docker compose` says the file is invalid | `compose.yaml` has a tab: YAML only allows spaces. |
| `no configuration file provided: not found` (from `docker compose`) | You're in the course folder without `-f`: `docker compose -f work/llm-open-models/compose.yaml ...`. |
| `can't open file '.../work/llm-open-models/work/llm-open-models/golocal.py'`, or `pathspec 'work/llm-open-models' did not match any files` | Your terminal is inside a subfolder, so the path is doubled. `cd ../..` takes you back up two folders, to the course folder (`pwd` shows where you are). |
| `service "ollama" refers to undefined volume ollama-models` | Declare the volume at the end of `compose.yaml`: `volumes:`, then `  ollama-models:`. |

## Your project

You'll move your assistant onto a local model, in
`work/llm-open-models/golocal.py`, and measure what the move costs. When
you're done:

```bash
uv run course live llm-open-models
```

measures the three SmolLM2 files on your own Ollama, and prints the table at
the top of this lesson.

**Before you start: the last required task needs your own Ollama.** Tasks 1
to 4 run on the fake model, but Task 5 runs your comparison on a real
Ollama, and the module isn't complete without it. That needs Docker (in a
Codespace it's already there) and about 8 GB of disk, or Ollama installed
directly (see *Ollama in a container*). No key is needed. The optional
Task 6 adds a hosted model, with a free key.

**Before Task 1: a setup checklist.** Everything below was covered above; tick
it off before you write code:

- [ ] The module is started (`uv run course start llm-open-models`).
- [ ] The fake model runs in a second terminal, and its first line names
  `llm-open-models` (see *Start the fake model*).
- [ ] `work/llm-open-models/.env` exists, and
  `git check-ignore -v work/llm-open-models/.env` prints a line (see
  *Your .env file*).
- [ ] The `python -i` example in *Ollama's own API* prints what the lesson
  shows.
- [ ] You know where you'll run Ollama for Tasks 2 and 5, and you have the
  disk for it.
- [ ] The quiz passes (next).

**First, the quiz.** Answer the questions in
`work/llm-open-models/quiz.yaml`, then check it:

```bash
uv run course check llm-open-models
```

The project is only graded once the quiz passes. Wrong answers come with a link
to the section to re-read.

**How every task works.** Open `work/llm-open-models/golocal.py`. Each
function you write has `raise NotImplementedError` ("not written yet")
inside. Keep the `def` lines as they are. After each task, **save** the
file, **try** your code (see *Try your function*), then **check**:

```bash
uv run course check llm-open-models
```

The checks don't use your fake model, your `.env` or your Ollama: they start
their own fake model, which answers like Ollama. They never start Docker.
Each task gets a ✓ when its checks pass.

### Task 1: Pick a model from the Hub

From the nine models in `hub_models.json`, pick one you could run on a free
Codespace and ship in a product (see *Licences that matter*, *The Hugging
Face Hub*, *Quantisation from scratch* and *Sizing the hardware*). The rules:

1. Not gated.
2. Its licence is one of `OPEN_LICENCES`: `apache-2.0` or `mit`.
3. It has a build in Ollama's library.
4. At 4 bits (`Q4_BITS`, about 5 bits a weight), plus `OVERHEAD_GB`, it fits
   in `MEMORY_GB` (4 GB).

Of the models that pass, take the one with the **fewest parameters**: on a
CPU, smaller is faster, and Task 4 measures whether it's good enough. If two
have as many, take the one with more downloads.

1. Write `memory_gb(parameters, bits=Q4_BITS)`: the weights' bytes
   (`parameters * bits / 8`), in GB (divide by `1e9`), plus `OVERHEAD_GB`.

   ```python
   >>> memory_gb(361_821_120)
   1.2261382
   >>> round(memory_gb(14_770_033_664), 1)
   10.2
   ```

2. Write `reasons_against(model, budget_gb=MEMORY_GB, licences=OPEN_LICENCES)`:
   a list of short strings, one for each rule the model breaks, and `[]` when
   it breaks none:

   ```python
   def reasons_against(model, budget_gb=MEMORY_GB, licences=OPEN_LICENCES):
       reasons = []
       if model["gated"]:
           reasons.append("gated")
       ...  # the licence, the Ollama build, the memory
       return reasons
   ```

   Use `budget_gb` and `licences`, the arguments: a check passes other values.

   ```python
   >>> models = load_hub_models()
   >>> [(m["id"], reasons_against(m)) for m in models if reasons_against(m)][:2]
   [('meta-llama/Llama-3.2-1B-Instruct', ['gated', 'licence llama3.2']), ('google/gemma-3-270m-it', ['gated', 'licence gemma'])]
   ```

3. Write `pick_model(models, budget_gb=MEMORY_GB, licences=OPEN_LICENCES)`:
   for each model, call `reasons_against(model, budget_gb, licences)`; print
   each ruled-out model with its reasons, and keep the rest. If none is left,
   print so and return `None`. Otherwise sort them, fewest parameters first
   and most downloads next:
   `passed.sort(key=lambda model: (model["parameters"], -model["downloads"]))`
   (the minus sign puts the most downloads first), print the first with its
   reasons for winning, and return it. Each ruled-out line is two spaces,
   `no`, three spaces, then `<id>: <reasons, joined with ", ">`; the winner's
   line is `Pick: <id> (<parameters / 1e6, no decimals>M parameters, about <memory_gb, 1 decimal> GB, licence <licence>, in Ollama as <ollama>, revision <first 7 characters of revision>)`.
4. Try it: `uv run python work/llm-open-models/golocal.py pick`. You should see
   something like:

   ```
     no   meta-llama/Llama-3.2-1B-Instruct: gated, licence llama3.2
     no   google/gemma-3-270m-it: gated, licence gemma
     no   jinaai/reader-lm-0.5b: licence cc-by-nc-4.0
     no   Qwen/Qwen2.5-14B-Instruct: needs about 10.2 GB
     no   openai-community/gpt2: not in Ollama's library
   Pick: HuggingFaceTB/SmolLM2-360M-Instruct (362M parameters, about 1.2 GB, licence apache-2.0, in Ollama as smollm2:360m, revision a10cc15)
   ```

   Each ruled-out model is one of the traps from the lesson: two gated, one
   non-commercial, one too big, one with no Ollama build. Take one rule out
   and the pick often stays the same, because the traps overlap: both gated
   models also fail the licence rule. Take the gated **and** licence rules
   out together for a moment (comment out their two `if`s) and you'd pick
   `google/gemma-3-270m-it`, smaller still, but gated, under Google's own
   terms. Put them back, then check.

Commit and push your work so far. `git status -uall` should list your
changed files in `work/llm-open-models/`, but **not** `.env`:

```bash
git status -uall
git add work/llm-open-models
git commit -m "llm-open-models: pick a model from the Hub"
git push
```

### Task 2: Run it with Ollama

Your pick is in Ollama's library as `smollm2:360m`. Run Ollama, pull its
three instruct files, and send it a first message (see *Ollama*, *Ollama in a
container* and *Keeping model files out of Git*).

1. Write the Compose file from *Ollama in a container* into
   `work/llm-open-models/compose.yaml`: the service `ollama`, the image
   `ollama/ollama:0.40.24`, port `"127.0.0.1:11434:11434"`, and the named volume
   `ollama-models` at `/root/.ollama`, declared at the end.
2. Write `work/llm-open-models/.gitignore` from *Keeping model files out of
   Git*, and ask Git about a model file:
   `git check-ignore -v work/llm-open-models/smollm2.gguf` should name
   your file.
3. Write `hello(base_url, model)`: one `httpx.post` to
   `base_url.rstrip("/") + "/chat/completions"`, with the header
   `{"Authorization": "Bearer ollama"}` (any word: Ollama ignores it), the
   JSON body `{"model": model, "messages": [{"role": "user", "content": HELLO}]}`
   and `timeout=TIMEOUT`. If `response.is_error`, raise
   `LocalError(f"the model API answered {response.status_code}: {response.text}")`.
   Return the reply's text, `response.json()["choices"][0]["message"]["content"]`.

   ```python
   >>> hello("http://127.0.0.1:8100/v1", "smollm2:360m-instruct-q4_K_M")
   'Hello, welcome to our new programmer!'
   ```

4. Run Ollama and pull the three files, as in *Ollama in a container*, from
   the course folder: `docker compose -f work/llm-open-models/compose.yaml up -d`,
   then the three `... exec ollama ollama pull` lines (the checks don't need
   this, but Task 5 does; start the downloads now, the image takes a few
   minutes the first time). Then say hello to the real one. A setting in
   front of a command beats `.env` for that one command:

   ```bash
   LLM_BASE_URL=http://localhost:11434/v1 uv run python work/llm-open-models/golocal.py hello
   ```

   (In a Codespace or on your computer: wherever Ollama runs.) The fake's
   reply was recorded from this same model, but don't expect the same
   words: `hello()` sends no `temperature`, so Ollama uses the model's
   default, which is a little random. Run it twice and the greeting changes.
5. Commit, then check and push (`compose.yaml` and `.gitignore` too: the
   check reads what Git has, so it fails until they're committed):

   ```bash
   git add work/llm-open-models
   git commit -m "llm-open-models: Ollama in Compose, and a first message"
   uv run course check llm-open-models
   git push
   ```

### Task 3: Switch your assistant to it

Your assistant's client, ready for a local model: settings from `.env`, any
key, the full tag, a longer timeout and one more try (see *The first call is
slow*).

1. Write `connect(prefix="LLM_", timeout=TIMEOUT)`: load the two `.env` files
   (`load_dotenv(HERE / ".env")`, then `load_dotenv(ROOT / ".env")`), read
   `prefix + "BASE_URL"`, `prefix + "API_KEY"` and `prefix + "MODEL"` from
   `os.environ`, and if one is missing raise `LocalError` naming it. Make
   `httpx.Client(base_url=..., timeout=timeout, headers={"Authorization": f"Bearer {key}"})`,
   and `return client, model`. (The `prefix` is for Task 6, which reads a
   second set of settings, `LLM_HOSTED_...`.)
2. Write `chat(client, model, messages, **options)`: the body is
   `{"model": model, "messages": messages, **options}` (`**options` passes on
   anything else you're given, like `temperature=0`); send it with
   `post(client, body)`, and if that raises `httpx.TimeoutException`, print a
   note to `sys.stderr` and send it once more, as in *The first call is
   slow*. Return the reply.
3. Write `ask(client, model, question)`: two messages, `ASSISTANT_SYSTEM` as
   the system message and the question as the user's; `chat()` them, and
   return the reply's text.

   ```python
   >>> client, model = connect()
   >>> model
   'smollm2:360m-instruct-q4_K_M'
   >>> ask(client, model, "What is a Git branch?")
   'A Git branch is a new version of a codebase, allowing you to create a separate, temporary copy of the code without modifying the main codebase.'
   ```

   Try the slow first call too:

   ```python
   >>> client, model = connect()
   >>> chat(client, model, [{"role": "user", "content": "Are you awake yet?"}])["choices"][0]["message"]["content"]
   "Yes, I'm awake now."
   ```

   On a freshly started fake, with a client that waits less than 2 seconds
   (`connect(timeout=1)`), you'd see your note first; with `TIMEOUT` it just
   waits.
4. Ask your real Ollama:
   `LLM_BASE_URL=http://localhost:11434/v1 uv run python work/llm-open-models/golocal.py ask "What is a Git branch?"`.
   Same code, no key, nothing leaves your computer. Then check, commit and
   push:

   ```bash
   git add work/llm-open-models
   git commit -m "llm-open-models: the assistant on a local model"
   git push
   ```

### Task 4: Compare quantised sizes

For each of the three files: its size and quantisation from Ollama's own
API, its speed, and its score on the lesson finder (see *Ollama's own API*,
*Measuring speed* and *Measuring quality: the lesson finder*).

1. Write `ollama_root(base_url)`: take any trailing `/` off, then a trailing
   `/v1`.
2. Write `model_facts(root, name)`: `httpx.get(root + "/api/tags")`, find the
   model whose `"name"` is `name` (raise `LocalError` if there's none: it
   isn't pulled), then
   `httpx.post(root + "/api/show", json={"model": name})`. Call
   `.raise_for_status()` on each response before you read it. Return:

   ```python
   {"name": name, "size_mb": round(size / 1e6),
    "quantization": info["details"]["quantization_level"],
    "parameters": info["model_info"]["general.parameter_count"],
    "bits_per_weight": round(size * 8 / parameters, 2)}
   ```

   A MB here is 1,000,000 bytes, as on Ollama's library page.

   ```python
   >>> model_facts("http://127.0.0.1:8100", "smollm2:360m-instruct-fp16")
   {'name': 'smollm2:360m-instruct-fp16', 'size_mb': 726, 'quantization': 'F16', 'parameters': 361821120, 'bits_per_weight': 16.04}
   ```

3. Write `tokens_per_second(client, model, prompts=SPEED_PROMPTS)`: one
   `chat()` you don't time (the first prompt, to warm up), also with
   `max_tokens=SPEED_MAX_TOKENS`, then for each prompt, time a `chat()` with
   `max_tokens=SPEED_MAX_TOKENS` and add up its
   `reply["usage"]["completion_tokens"]` and its seconds. Return
   `round(tokens / seconds, 1)`.
4. Write `score_reply(text, lesson)`: `json.loads(text)` in a `try` block
   (`except ValueError: return False, False`); valid only if the result is a
   `dict` whose `"lesson"` is a `str`; right if that's `lesson` too. Return
   the pair `(valid, right)`.

   ```python
   >>> score_reply('{"lesson": "git-undo"}', "git-undo")
   (True, True)
   >>> score_reply('```json\n{"lesson": "git-undo"}\n```', "git-undo")
   (False, False)
   ```

5. Write `quality(client, model, questions, examples)`: for each question,
   `chat(client, model, finder_messages(question["question"], examples), temperature=0)`,
   score the reply's text with `score_reply(text, question["lesson"])`, and
   count. Return the two **fractions**:
   `{"valid_json": valid / len(questions), "lesson_accuracy": right / len(questions)}`.

   ```python
   >>> client, model = connect()
   >>> quality(client, "smollm2:360m-instruct-q4_K_M", load_questions(QUESTION_IDS), load_questions(EXAMPLE_IDS))
   {'valid_json': 1.0, 'lesson_accuracy': 0.2}
   ```

6. Write `compare(client, root, models=MODELS, path=RESULTS)`: load the
   questions (`load_questions(QUESTION_IDS)`) and the examples
   (`load_questions(EXAMPLE_IDS)`) once; for each name in `models`, print
   `Measuring <name>...`, then make its row: `model_facts(root, name)`, plus
   `row["tokens_per_second"] = tokens_per_second(client, name)`, plus
   `row.update(quality(client, name, questions, examples))`. Write
   `{"questions": QUESTION_IDS, "models": rows}` to `path` with
   `json.dump(..., f, indent=2)`, and return the rows.
7. Run it on the fake: `uv run python work/llm-open-models/golocal.py compare`.
   It takes a few seconds (the fake "loads" each model for 1 second, once):

   ```
   Measuring smollm2:360m-instruct-q4_K_M...
   Measuring smollm2:360m-instruct-q8_0...
   Measuring smollm2:360m-instruct-fp16...

   model                             size   quant bits/weight  tokens/s  valid JSON  right lesson
   smollm2:360m-instruct-q4_K_M    271 MB  Q4_K_M        5.98     448.3        100%           20%
   smollm2:360m-instruct-q8_0      386 MB    Q8_0        8.54     438.4        100%           30%
   smollm2:360m-instruct-fp16      726 MB     F16       16.04     164.5        100%           30%
   ```

   The sizes, the bits and the scores are the real ones (the fake's replies
   are SmolLM2's, recorded); the speeds are the fake's. Then check, commit
   and push:

   ```bash
   git add work/llm-open-models
   git commit -m "llm-open-models: compare three quantisations"
   git push
   ```

### Task 5: Run it on a real model

The last required task: the same comparison, on your own Ollama. Your code
doesn't change: only the settings do.

The checks can't reach your Ollama, so this task is checked through a
**record**. `uv run course live llm-open-models` runs
`work/llm-open-models/golocal.py compare` with your Ollama's settings,
through a small recorder on your computer. It makes about **45** requests,
all to your own machine: for each model, `/api/tags` and `/api/show`, one
warm-up, two timed prompts and the ten questions. No rate limits, no key,
nothing leaves your computer. It writes `work/llm-open-models/live_run.json`:
for each request, the path, the status, the model, the tokens and the first
300 characters of the reply. (For `/api/tags` and `/api/show` it keeps only
the path and the status: the sizes are in your `results.json`.)

1. **Run Ollama, with the three files pulled** (Task 2, step 4). Check:
   `curl http://localhost:11434/api/tags` lists all three.
2. **Fill in `.env` at the top of the course folder**, next to
   `curriculum.toml` (not the one in `work/llm-open-models/`: that one stays
   on the fake model). If you made it in an earlier module, it holds your
   hosted provider's settings: keep them for Task 6 by renaming them (see
   Task 6), or put a `#` in front of each line, and add the three lines
   below. If you have none, make it, and check that Git ignores it:

   ```bash
   cp work/llm-open-models/.env.example .env
   git check-ignore -v .env
   ```

   ```
   .gitignore:21:.env	.env
   ```

   Its three `LLM_` lines:

   ```
   LLM_BASE_URL=http://localhost:11434/v1
   LLM_API_KEY=ollama
   LLM_MODEL=smollm2:360m-instruct-q4_K_M
   ```

   Ollama ignores the key, but it can't be empty.
3. **Run it**, in the course folder:

   ```bash
   uv run course live llm-open-models
   ```

   It prints `Measuring ...` for each model, the table, and a summary: how
   many requests, which models, how many tokens. On this Mac it took 52
   seconds, with the models already pulled. If it ends with
   `502 Bad Gateway` and `502 means course live couldn't reach your
   provider`, Ollama isn't running on the machine your code runs on (the
   recorder got `Connection refused` on port 11434): go back to step 1.
   Your earlier `live_run.json`, if any, is kept.
4. **Read the table**, with *What to notice* below. Your speeds will differ
   from this lesson's (another computer); the sizes and bits won't, and the
   scores should be close (temperature 0, the same files).
5. **Commit the record and the results**, check, and push:

   ```bash
   git add work/llm-open-models/live_run.json work/llm-open-models/results.json
   git commit -m "llm-open-models: run on my own Ollama"
   uv run course check llm-open-models
   git push
   ```

   The check wants at least 30 answered requests, from Ollama on port 11434,
   with each of the three files answering the ten questions, and your
   `results.json` with the three rows.

**What to notice**

- **Size.** `q8_0` is about half of `fp16` (386 MB against 726), and `q4_K_M` 37% of it (271 MB), not a quarter: on a model this small, much of the "4-bit" file isn't 4-bit (see *Ollama's own API*). Once loaded (`ollama ps`), each took 200 to 250 MB more than its file.
- **Speed.** `fp16` was the slowest in every run: 17 to 24 tokens a second, against 26 to 46 for the quantised files. But `q4_K_M` wasn't faster than `q8_0`: over four runs on this Mac, while other jobs shared the computer, they overlapped (`q4_K_M` 31 to 46, `q8_0` 26 to 46). On a model this small, the CPU's sums matter as much as reading the memory, and `q8_0`'s are the simplest; on a big model, where reading the weights is the slow part, the smaller file wins. Run yours twice and see how much the numbers move.
- **Quality.** All three wrote valid JSON every time (the three examples taught them the format), but they found the right lesson for only 2 or 3 questions in 10: they answered `python-functions` to 4 or 5 of the 10. `q4_K_M` lost one more: it wrote `python-dict`, a lesson that doesn't exist, where the others wrote `python-dicts`. One question in ten is inside the eval's noise, so this says "about the same", not "worse". The scores were the same in all four runs: temperature 0.
- **So which one?** For this task, none of them is good enough: a 360M model can't do it from three examples. If you used SmolLM2 at all, the quantised files cost little or nothing in quality and half the memory or less, so you'd never ship `fp16`. To make a small model good at one task, you train it on examples of that task: that's where *Fine-tuning vs RAG, and the data* and *Fine-tune an open model* go, with this same lesson finder.

### Task 6: Compare quality and speed with a hosted model

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

Put a hosted model on the same eval: the same ten questions, the same
prompt, the same speed test. How much better is a big model, and how much
faster?

The run goes straight to your hosted provider, not through `course live`,
which records only one provider per run (and the record of Task 5 must stay
your Ollama's). So its numbers are checked from your `results.json`, where
`compare_hosted()` adds them under `"hosted"`.

1. Write `compare_hosted(client, model, path=RESULTS)`: load the questions
   and examples as `compare()` does; make the row
   `{"name": model, "tokens_per_second": tokens_per_second(client, model)}`,
   and `row.update(quality(client, model, questions, examples))`. Then read
   the results file (`json.load`), set `data["hosted"] = row`, write it all
   back, and return the row. Try it on the fake, whose stand-in for a hosted
   model is `course-hosted` (it adds to the `results.json` your `compare`
   wrote in Task 4):

   ```python
   >>> client, model = connect()
   >>> compare_hosted(client, "course-hosted")["lesson_accuracy"]
   0.8
   ```

   (That writes `"hosted"` into your `results.json`; the real run below
   replaces it.)
2. **Get a free key**, if you haven't one from an earlier module: Google
   Gemini at [aistudio.google.com/apikey](https://aistudio.google.com/apikey)
   (sign in, **Create API key**; the free tier needs no card), or OpenRouter
   at [openrouter.ai](https://openrouter.ai) (the **Keys** page of your
   account settings; use a free model). If a call fails with 402, the key's
   project has billing turned on with no credit: make a key in a new
   project, on the free tier.
3. **Add three lines to the `.env` at the top of the course folder**, under
   your Ollama's. They have their own names, `LLM_HOSTED_...`, so the
   Ollama settings stay as they are. For Gemini:

   ```
   LLM_HOSTED_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
   LLM_HOSTED_API_KEY=paste-your-key-here
   LLM_HOSTED_MODEL=gemini-3.5-flash-lite
   ```

   with your own key in place of `paste-your-key-here`.
4. **Run it**: `uv run python work/llm-open-models/golocal.py hosted`. It
   makes 13 requests (a warm-up, two timed prompts, ten questions); if the
   free tier says 429, `post()` waits and tries again. It prints the table,
   with the hosted model as the last row.
5. **Read it.** A hosted model has no size or quantisation you can see (the
   row shows `-`), and its speed includes the trip across the internet. Is
   its accuracy far above SmolLM2's? Remember the eval's noise: ten
   questions, and labels that are sometimes debatable. A reasoning model may
   also spend some of its 100 `max_tokens` thinking, which counts in
   `completion_tokens` (see *How LLMs work, for builders*).
6. **Commit**, check, and push:

   ```bash
   git add work/llm-open-models
   git commit -m "llm-open-models: compare with a hosted model"
   uv run course check llm-open-models
   git push
   ```

   If you run `course live` again later, it rewrites `results.json` without
   the hosted row: run `golocal.py hosted` again after it.

## What you built

![Inside the explorer's hut at night, three blue books of three sizes lie open on the table with the same row of teal tiles set before each, and amber tiles rise from all three as the explorer looks along the row, the empty handcart stands by the shut door and the library tower shines far off in the window: the same model in three files, asked the same questions on your own machine and compared side by side.](images/what-you-built.webp)

Your assistant on your own machine, and a table that says what the move
costs. The path home in the first picture is `pick_model`: of the nine
models on the Hub, one you may use freely (the ribbon is its licence) and
small enough to carry. The handcart is Ollama, the `ollama` service in your
`compose.yaml`: it fetched the three files and keeps them in its own volume,
out of your course folder and out of Git (your `.gitignore` catches any that
stray in). The three blue books are those files: the same SmolLM2, with
every one of its 361,821,120 numbers, each kept in fewer bits from one book
to the next. `hello`, then `connect`, `chat` and `ask`, are your assistant
asking a book on your own table where it used to ask the tower, with a long
wait and one more try for a slow first opening. The same teal row in front
of each book is `compare`: the same prompts and the same ten questions for
all three, so `model_facts`, `tokens_per_second` and `quality` fill one fair
row each in `results.json`. The shut door is the `127.0.0.1:` in front of
the port: nobody else on the network can walk in, and in the whole run,
about 45 requests, nothing left your computer. And if you did Task 6,
`compare_hosted` sent those ten questions across the valley too, and put the
tower's answers on the same table.

**Something to think about:** if your table left you wanting a better model,
a much bigger one is a line of `.env` away, on someone else's computer.
Suppose the questions were your customers' private messages. What would you
want to measure, and what would you need to know about where the text goes,
before choosing between the small model at home and the big one across the
valley?
