# Serving open models fast

In *Open models: Hugging Face and Ollama* you ran a small open model on your
own computer, for yourself. This module is about **serving** one: running a
model as a server that many programs call at once, the way a hosted provider
does. You'll serve SmolLM2 with **llama.cpp's own server** in a Docker
container, call it like any OpenAI-compatible API, and then measure it: how
many tokens a second it writes, how long each user waits, and what happens
when 1, 2, 4 and 8 requests arrive at the same moment.

This is the table you'll make, on your own llama.cpp server (this one came
from a Mac's CPU):

```text
smollm2-360m-instruct: 4 slots of 2048 tokens
at once  tokens/s  mean latency  prefill/s  decode/s
      1      12.8        4.98 s       77.2      29.1
      2      17.1        7.46 s       42.2      27.4
      4      19.3       13.28 s       23.5      15.4
      8      19.8       19.24 s       26.0      13.7
Knee: 2 at once. Past it, doubling the requests added less than 25% throughput.
```

And in the optional last task, the same model on a free GPU with vLLM writes
**1,871** tokens a second with 32 requests at once.

**This module is optional.** The course's next module, *Deployment*, doesn't
use it: it deploys the API you built in *Serving with FastAPI*, calling a
hosted model. Take this one if you want to know what happens on the other
side of a model API, or if you'll ever run your own model for other people.

Plan for about **three hours**: an hour to read up to *Your project*, half an
hour for Task 1 plus the download, an hour for Tasks 2 and 3, and half an
hour for Task 4. The optional Task 5 takes another half hour, mostly waiting
for a free GPU.

The course gives you a **fake model** to build against: a small server that
answers like llama.cpp's own server, with replies recorded in advance from
the real one. In the last required task, Task 4, you run the same code on
your own llama.cpp server. **That needs Docker and about 2 GB of free disk,
and no API key**: the model runs on your computer (see *llama.cpp in a
container*). The optional Task 5 needs a free Google (Colab) or Kaggle
account.

This module builds on *Containers with Docker* and *Multi-service apps with
Docker Compose* (a Compose service, ports, named volumes), *Async Python*
(doing several things at once), *Open models: Hugging Face and Ollama* (GGUF,
quantisation, pinning a revision, tokens per second) and *Fine-tune an open
model* (GPU notebooks in Colab and Kaggle). Start the module now, so your
files are ready while you read:

```bash
uv run course start llm-model-serving
```

It installs nothing big: the model runs inside llama.cpp, not in Python.

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt. The lines under
  it are what Python shows back. The first ones come in *Asking the server*,
  once the fake model is running.
- Commands like `uv ...`, `docker ...`, `curl ...` or `git ...` with no `>>>`
  in front: type them in the **terminal**, in the course folder. If you see
  `>>>`, type `exit()` first.
- Other code blocks: code for a file, or what a command printed.

## What an inference server adds

An **inference server** is the program between a model's file and the
programs that use it. "Inference" means using a trained model, as opposed to
training it. Loading the weights and running text through them is the easy
part. A server adds what you need to share the model:

- **An HTTP API.** Most servers speak the OpenAI-compatible one you've used
  since *Your first model call*: `POST /v1/chat/completions`. Your code
  doesn't care whether Gemini, Ollama or your own server is behind it.
- **Health checks.** A `GET /health` that says whether the model is loaded
  yet, so a script, Docker or a load balancer knows when to send work.
- **Many users at once.** Requests from different people arrive at the same
  moment. A server **queues** them and, better, **batches** them: it works on
  several at once (see *Slots and continuous batching*).
- **Memory for each conversation.** While a model writes, it keeps notes on
  every token so far, the **KV cache** (you met its name in *Open models:
  Hugging Face and Ollama*). The server decides how much of it each request
  gets.
- **Numbers.** How long each request took, and where the time went.

![Inside the lamp room of the striped lighthouse at dusk, one flame burns behind a brass arc of four round lenses and sends four beams out over the bay at the same moment, each resting on one small boat, while a few more boats wait unlit beyond them and the keeper tends the lamp: one model, loaded once, working on several requests at once, with the rest waiting their turn.](images/one-flame-four-beams.webp)

You'll use two servers: **llama.cpp's server** on your CPU, and **vLLM** on a
GPU (Task 5).

## llama.cpp and GGUF

[llama.cpp](https://github.com/ggml-org/llama.cpp) is the C++ engine that
runs GGUF files: one file with the weights, the tokenizer and the chat
template, usually quantised. Ollama is built on it. It comes with its own
server, `llama-server`.

You'll serve the same model as in *Open models: Hugging Face and Ollama*,
SmolLM2-360M-Instruct, in its 4-bit `Q4_K_M` build (see *Quantisation from
scratch* in that lesson):

- the file `SmolLM2-360M-Instruct-Q4_K_M.gguf`, 270,590,880 bytes (271 MB);
- from the Hugging Face repo `bartowski/SmolLM2-360M-Instruct-GGUF`, at the
  revision `7be6f65f1db715fe5dc5a4634c0d459b4eed42ec`. The official
  `HuggingFaceTB/SmolLM2-360M-Instruct-GGUF` has only the 8-bit file;
- Apache 2.0, and not gated: no account, no token.

**Pin the revision**, as with every model since *Embeddings and search*.
llama.cpp can download from the Hub itself, in two ways:

- `-hf bartowski/SmolLM2-360M-Instruct-GGUF:Q4_K_M` picks a file by its
  quantisation. It has no way to name a revision: you get whatever the repo
  holds today.
- `--model-url <address>` downloads one file from an address. A Hub address
  has the revision in it:
  `https://huggingface.co/<repo>/resolve/<revision>/<file>`. So this pins it.

You'll use `--model-url`, with `--model` saying where to keep the file. The
next time the server starts, the file is already there and nothing is
downloaded. (In the address, `resolve` is the file itself; `blob` would be
the Hub's web page about it.)

## llama.cpp in a container

You'll run the server as a Compose service, like Ollama in *Open models:
Hugging Face and Ollama*. Your starter has an empty
`work/llm-model-serving/compose.yaml`; this is what goes in it (Task 1):

```yaml
services:
  llama:
    image: ghcr.io/ggml-org/llama.cpp:server-v1.2.0
    command:
      - --model-url
      - https://huggingface.co/bartowski/SmolLM2-360M-Instruct-GGUF/resolve/7be6f65f1db715fe5dc5a4634c0d459b4eed42ec/SmolLM2-360M-Instruct-Q4_K_M.gguf
      - --model
      - /models/SmolLM2-360M-Instruct-Q4_K_M.gguf
      - --alias
      - smollm2-360m-instruct
      - --parallel
      - "4"
      - --ctx-size
      - "8192"
    ports:
      - "127.0.0.1:8080:8080"
    volumes:
      - llama-models:/models

volumes:
  llama-models:
```

- `image`: llama.cpp's server for the CPU, version 1.2.0, from GitHub's
  container registry (`ghcr.io`). Pinned, never `latest` or plain `server`:
  those move to each new release. Other tags (`server-cuda`, `server-vulkan`)
  are built for GPUs.
- `command`: the server's options, one per line. The image already starts
  `llama-server`, so the list begins with the first option, not the program's
  name. Numbers go in quotes: a command is a list of words.
  - `--model-url` and `--model`: download the pinned file, into the volume.
  - `--alias smollm2-360m-instruct`: the name the server answers as. Without
    it, it answers as the file's path.
  - `--parallel 4`: four **slots**, so four requests are worked on at once
    (see *Slots and continuous batching*).
  - `--ctx-size 8192`: the context, in tokens, **for all the slots
    together**. llama.cpp splits it: each slot gets 8192 ÷ 4 = **2048**
    tokens, for its prompt and its reply.
- `ports`: the server listens on port 8080 inside the container; this
  publishes it on port 8080 of your computer, at `127.0.0.1` only. Like
  Ollama, this server has no key unless you give it one (`--api-key`), so
  anyone who can reach the port can use it. Without `127.0.0.1:`, Docker opens
  it on every network your computer is on.
- `volumes`: a **named volume**, `llama-models`, at `/models`, where
  `--model` keeps the file. It survives when the container is made again, and
  stays out of your course folder and out of Git.

**Read this now; you run it in Task 1**, once your `compose.yaml` has the
service in it. From the course folder:

```bash
docker compose -f work/llm-model-serving/compose.yaml up -d
```

The first time, Docker downloads the image (309 MB on Apple silicon, 316 MB
on an Intel or AMD computer such as a Codespace; 1.24 GB once unpacked on
this Mac), then the server starts and downloads the model, 271 MB, into the
volume. Its log says so, in its own words:

```bash
docker compose -f work/llm-model-serving/compose.yaml logs -f llama
```

```text
llama-1  | 0.00.060.854 E gguf_init_from_file: failed to open GGUF file '/models/SmolLM2-360M-Instruct-Q4_K_M.gguf' (No such file or directory)
llama-1  | 0.00.065.065 W srv  server_setup: security: no API key is set and CORS allows all origins (see https://github.com/ggml-org/llama.cpp/pull/25655)
llama-1  | 1.02.142.778 I srv    load_model: loading model '/models/SmolLM2-360M-Instruct-Q4_K_M.gguf'
llama-1  | 1.10.716.701 I srv    load_model: initializing, n_slots = 4, n_ctx_slot = 2048, kv_unified = 'false'
llama-1  | 1.10.784.736 I srv  server_run_i: model loaded
llama-1  | 1.10.791.850 I srv  server_on_li: listening on http://0.0.0.0:8080
```

(Press Ctrl+C to stop following the log; the server keeps running.)

- The `failed to open GGUF file` line is harmless: the server looks for the
  file, doesn't find it the first time, and downloads it. The download itself
  prints nothing; here it took about a minute.
- The warning about no API key is the one above: keep the port on
  `127.0.0.1`.
- `n_slots = 4, n_ctx_slot = 2048` is your `--parallel` and your context,
  split.

Until the model is loaded, `/health` answers **503**; then **200**:

```bash
curl http://localhost:8080/health
```

```text
{"error":{"message":"Loading model","type":"unavailable_error","code":503}}
```

and, a little later:

```text
{"status":"ok"}
```

On this Mac it was ready **74 seconds** after `up -d` the first time, and in
**6 seconds** after `docker compose -f work/llm-model-serving/compose.yaml
restart`, with the file already in the volume. The image asks `/health`
itself every so often (its `HEALTHCHECK`), so
`docker compose -f work/llm-model-serving/compose.yaml ps` shows
`(health: starting)`, then `(healthy)`.

When you're done with it (below, `...` stands for
`docker compose -f work/llm-model-serving/compose.yaml`):

- `... stop` stops it, `... start` starts it again;
- `... down` removes the container, and keeps the volume with the model;
- `... down -v` removes the volume too (271 MB back), and
  `docker image rm ghcr.io/ggml-org/llama.cpp:server-v1.2.0` the image.

**Port 8080 taken?** It's a common port: another program may use it. Then
`up -d` says `Bind for 127.0.0.1:8080 failed: port is already allocated`
(or, if it listens on another address, starts without a word while the other
program keeps answering). Publish another port of your computer, keeping the
container's 8080 last: `"127.0.0.1:8081:8080"`, and use 8081 wherever this
lesson says 8080. `curl http://localhost:8080/health` tells you who answers:
only llama.cpp says `{"status":"ok"}`.

**Without Docker.** llama.cpp also installs directly: `brew install llama.cpp`
with Homebrew (on a Mac or Linux), or a ready-built program from its
[releases page](https://github.com/ggml-org/llama.cpp/releases). The same
options then go on the command line, plus `--port 8080` (the program's own
default is 9931; the image sets 8080 for you):

```bash
llama-server --model-url https://huggingface.co/bartowski/SmolLM2-360M-Instruct-GGUF/resolve/7be6f65f1db715fe5dc5a4634c0d459b4eed42ec/SmolLM2-360M-Instruct-Q4_K_M.gguf --model ~/models/SmolLM2-360M-Instruct-Q4_K_M.gguf --alias smollm2-360m-instruct --parallel 4 --ctx-size 8192 --port 8080
```

The checks of Task 1 read `compose.yaml` either way. On a Mac, the installed
program uses the GPU (Docker on a Mac can't), so it's faster than this
lesson's numbers.

**Where it runs.** `localhost` means the machine your code runs on, so the
server must run there: in a Codespace, run Docker in the Codespace (it's
there already); on your own computer, run it there.

## Slots and continuous batching

A model writes one token at a time, and each token needs all the weights. Two
ways to serve two users:

- **One after the other.** User B waits until A's whole reply is written.
- **Together.** Each step writes the next token for A *and* for B, in one
  pass through the weights. That's **batching**.

Old servers batched in fixed groups: wait until 8 requests arrive, run them
to the end, then take the next 8. A short reply had to wait for the longest.
**Continuous batching** lets a request join or leave the batch at any step:
when one reply finishes, a waiting request takes its place at once. Every
server in this lesson does it (llama.cpp's `--cont-batching` is on by
default).

In llama.cpp, the places in the batch are **slots**. With `--parallel 4`
there are four:

- up to 4 requests are worked on at once, one in each slot;
- a fifth waits in a queue until a slot is free;
- each slot has its share of the context, 2048 tokens here. A prompt and
  reply longer than that don't fit in it.

![Seen from the water at dusk, with the lighthouse far off and its beams fanning overhead: in the nearest pool of light one boat, every lantern on its string now lit, sails away while a boat with only its first lantern lit glides in to take the same beam, and the boats under the other beams go on filling, some lanterns lit and some not: a reply is written one token at a time, and when one finishes a waiting request takes its place while the others carry on.](images/a-beam-changes-boats.webp)

You'll see the queue in your own numbers: with 8 requests at once and 4
slots, 4 replies came back after 12.6 seconds and the other 4 after 25.9.

## Prefill and decode

A request has two phases:

1. **Prefill**: the model reads the whole prompt. All its tokens are known,
   so they go through the model together, in one big batch: fast per token.
2. **Decode**: the model writes the reply, one token at a time. Each token
   depends on the one before, so they can't be done together: slow per
   token.

llama.cpp reports both in every reply, in a `timings` object that OpenAI's
API doesn't have:

| Field | What it is |
|---|---|
| `prompt_n` | prompt tokens read in this request |
| `cache_n` | prompt tokens reused from an earlier request (see *A fair benchmark*) |
| `prompt_ms`, `prompt_per_second` | the prefill's time, and its speed |
| `predicted_n` | tokens written (the same as `usage.completion_tokens`) |
| `predicted_ms`, `predicted_per_second` | the decode's time, and its speed |

On this Mac, alone, the benchmark's request read its 217-token prompt at 77
to 155 tokens a second, and wrote at 29 to 68: prefill was 2 to 3 times
faster per token. (On a GPU the gap is far bigger: a GPU does thousands of
multiplications at once, and prefill gives it thousands to do.) A user feels
prefill as the wait before the first word appears, and decode as the speed
the words come.

## Throughput and latency

Two numbers describe a server, and they pull against each other:

- **Throughput**: tokens written per second by the whole server, all
  requests together. It's what the owner cares about: how many users one
  machine can serve.
- **Latency**: how long one request takes, start to end. It's what a user
  cares about.

Work them out from what you measured:

```
throughput   = all the requests' completion tokens ÷ the seconds the whole batch took
mean latency = the average of each request's own seconds
```

Not each request's speed added up: with a queue, some requests' seconds
include waiting, and their speeds don't add.

Batching raises throughput: one pass through the weights serves every
request in the batch. But each step now does more work, so each request
gets slower: latency rises. On this Mac's CPU, from 1 request to 8,
throughput went from 12.8 to 19.8 tokens a second (1.5 times) while the mean
latency went from 5 seconds to 19 (4 times). On the T4 with vLLM, from 1 to
32: 8.6 times the throughput for 3.6 times the latency. A GPU has room to
batch; a 2-core CPU has hardly any.

## Why decode is slow: memory bandwidth

Writing one token reads **every weight** of the model once: 271 MB here.
Moving numbers from memory to the processor takes time, and for decode it
takes more time than the sums. So decode speed is set mostly by **memory
bandwidth**, how many bytes a second the memory delivers. That's why a
smaller (more quantised) file writes faster, as you saw in *Open models:
Hugging Face and Ollama*, and why batching helps on a GPU: the weights are
read once per step, however many requests share it. A T4 reads its memory at
320 GB a second or more ([NVIDIA's T4 page](https://www.nvidia.com/en-us/data-center/tesla-t4/)).
On a small CPU, as here, the sums are also slow, so there's less to win.

## A fair benchmark

A benchmark is an experiment: change one thing (how many requests at once),
keep everything else the same. Four rules:

1. **Warm up first.** Send one request you don't time. The first request
   after a start is slower (memory gets filled, code gets ready).
2. **Every reply the same length.** A model stops when it decides it's done,
   so one reply may be 20 tokens and another 64, and their speeds don't
   compare. llama.cpp's `"ignore_eos": true` makes it ignore its "I'm done"
   token (EOS, end of sequence) and write exactly `max_tokens` tokens. (Past
   that point the words don't matter: you're measuring speed.)
3. **Read the whole prompt every time.** llama.cpp keeps each slot's last
   prompt, and when a new one starts the same way, it reuses that part
   instead of reading it again: `cache_n` counts those tokens. That's great
   for users, but a benchmark that sends the same prompt again measures the
   cache, not prefill. On this Mac, a second run of the same prompt had
   `cache_n` 221 and `prompt_n` 1. `"cache_prompt": false` turns it off for
   one request.
4. **One stopwatch for the batch.** Start it before the requests go, stop it
   when the last reply is in. Send the requests **at once**, from threads:
   requests sent one after another measure one user, not a server.

`ignore_eos` and `cache_prompt` are **llama.cpp's own fields**. Earlier
modules said never to send a field a provider doesn't know, because Gemini
refuses it with a 400. That still holds for code that talks to hosted
models. This benchmark talks only to llama.cpp, so the two fields live in
`BENCH_OPTIONS` in your starter, and only the benchmark sends them.

**Threads.** `ThreadPoolExecutor` from `concurrent.futures` runs a function
in several threads at once: while one waits for its reply, the others send
theirs. (*Async Python* did the same with `asyncio`; threads let you reuse
your ordinary `complete()`, and one `httpx.Client` can be shared by them.)

```python
with ThreadPoolExecutor(max_workers=n) as pool:
    futures = [pool.submit(complete, client, model, prompt, **BENCH_OPTIONS)
               for _ in range(n)]
    replies = [future.result() for future in futures]
```

`pool.submit(f, *args)` starts `f(*args)` in a thread and gives back a
**future**, a promise of its result; `future.result()` waits for it (and
raises the thread's error, if it had one). With `max_workers=n`, all `n` run
at once.

## Finding the knee

Plot throughput against requests at once and the line rises, then flattens:
more requests stop buying throughput and only add latency. The bend is the
**knee**. Past it, you're making users wait for nothing.

Code can find it: walk through the rows in order, each with twice the
requests of the one before. The first time doubling the requests adds less
than 25% throughput (the next row's `tokens_per_second` is below this row's
times `KNEE_GAIN`, 1.25), this row is the knee. If it never happens, the
knee is past the last row.

- On the fake, with 4 slots, throughput doubles up to 4 and then stops: the
  knee is 4, the number of slots.
- On this Mac's CPU, the knee was at 1 or 2, depending on the run: the two
  cores were already busy with one request.
- On the T4, every doubling up to 32 still added more than 25%: the knee is
  past 32.

A real system sets its limit (slots, or the number of requests it lets in)
near the knee, then checks that latency there is acceptable for its users.

## vLLM: PagedAttention on a GPU

[vLLM](https://docs.vllm.ai) is the most used open-source server for GPUs.
It speaks the same OpenAI-compatible API, so the code you write here works
against it. Its big idea is **PagedAttention**
([the paper](https://arxiv.org/abs/2309.06180)): instead of reserving one
long piece of GPU memory for each request's KV cache (most of it wasted on
short replies), it stores the cache in small fixed-size **blocks**, handed
out as a reply grows, like pages of memory in an operating system. Less
waste means more requests fit at once, which means bigger batches and more
throughput.

vLLM runs on Linux with an NVIDIA GPU of **compute capability 7.5 or newer**
([its install guide](https://docs.vllm.ai/en/v0.35.0/getting_started/installation/gpu/));
the T4 is 7.5, just in. Two things about the T4:

- **No FlashAttention.** vLLM's fastest attention code needs compute
  capability 8.0 or newer
  ([its attention backends](https://docs.vllm.ai/en/v0.35.0/design/attention_backends/)),
  so on a T4 it uses a slower one, and prefill is slower than on newer GPUs.
- **No bfloat16**, as in *Fine-tune an open model*: start it with
  `--dtype half` (float16).

The course's own run, on a free Colab T4 (15 GB, compute capability 7.5),
with `vllm==0.35.0`:

- `pip install -q vllm==0.35.0` took **232 seconds**. It replaces Colab's
  torch 2.14.1 with 2.14.0, and pip prints lines about dependency conflicts
  (google-adk, cudf, cuml, numba, datasets): packages the notebook doesn't
  use, so they're harmless. There's no need to restart the session, because
  the server runs as its own process.
- `vllm serve HuggingFaceTB/SmolLM2-360M-Instruct --dtype half
  --max-model-len 2048 --gpu-memory-utilization 0.6 --port 8000` was ready in
  **138 seconds**: the weights loaded in 1.4 s, but getting the engine ready
  took 66.6 s (29 of them compiling the model with torch.compile), and
  capturing CUDA graphs 8 s. Its log said "Using Transformers modeling
  backend".
- With 60% of the GPU's memory, its KV cache held **191,680 tokens**, and it
  logged "Maximum concurrency for 2,048 tokens per request: 93.59x": 93
  full-length requests at once. About 8.9 GB of the GPU's memory was in use.

The benchmark: replies of exactly 128 tokens (`max_tokens` 128,
`ignore_eos`), temperature 0, after one warm-up request, all requests of a
level sent at once from a thread pool:

| requests at once | tokens/s | mean latency |
|---|---|---|
| 1 | 216 | 0.59 s |
| 2 | 384 | 0.66 s |
| 4 | 714 | 0.71 s |
| 8 | 993 | 1.02 s |
| 16 | 1476 | 1.36 s |
| 32 | 1871 | 2.10 s |

That's continuous batching made visible: 8.6 times the throughput at 32, for
3.6 times the latency. One request alone was already 8 to 17 times faster
than on this Mac's CPU, and at 32 at once the T4 wrote about 65 times as many
tokens a second as the CPU's best (29.0, in one run at 2 at once).

If Colab has no GPU for you, Kaggle's T4 is the fallback (see *GPU notebooks:
Colab and Kaggle* in *Fine-tune an open model*).

**Other servers.** [SGLang](https://docs.sglang.io) is vLLM's main rival, with
the same OpenAI-compatible API; it needs Linux, an NVIDIA GPU and CUDA 13,
and its install guide lists the T4 among the GPUs it runs on.
Hugging Face's TGI (Text Generation Inference), once common, is archived:
its GitHub repository is read-only, so it gets no more fixes. Pick vLLM or
SGLang for a GPU, and llama.cpp for a CPU or a laptop.

## Ollama or llama.cpp's own server

Both serve GGUF files on a CPU, and Ollama runs llama.cpp inside. The
difference is who decides:

- **Ollama** is made for convenience: a library of models by short name,
  `ollama pull`, models loaded when asked for and unloaded after a while
  (keep-alive), several models in one server. It decides a lot for you. It
  handles **1 request at a time** per model by default on a CPU
  (`OLLAMA_NUM_PARALLEL`; [its FAQ](https://docs.ollama.com/faq)), and with
  more, it makes the context bigger to give each its share.
- **llama.cpp's server** serves the file you give it, with every option in
  your hands: the slots, the context per slot, the cache, the threads. It
  reports `timings` with every reply and its slots and props at its own
  endpoints. One server, one model (by default), always loaded.

Use Ollama to try models on your own computer. To serve one model to others,
with numbers you can tune and measure, use llama.cpp's server, or vLLM on a
GPU.

## Self-hosting or an API: the arithmetic

Should you run your own server or pay a provider per token? Work it out.

A **T4 in Google Cloud** costs $0.35 an hour, on demand, for the GPU alone
(us-central1; the machine it's attached to costs extra;
[Google Cloud's prices](https://cloud.google.com/products/compute/pricing/accelerator-optimized),
checked 2026-12-22). At the T4's best, 1,871 tokens a second:

```
1,871 tokens/s × 3,600 s = 6.7 million tokens an hour
$0.35 ÷ 6.7 million      = about $0.05 per million tokens written
```

**Gemini 3.5 Flash-Lite**, the hosted model earlier modules use, costs $0.30
per million input tokens and **$2.50 per million output tokens** on the paid
tier ([Gemini's pricing](https://aistudio.google.com/docs/pricing), checked
2026-12-22). The free tier you've used costs nothing, within its rate limits.

So the T4 is 50 times cheaper per token? Only on paper:

- **Only when it's busy.** $0.05 assumes 32 requests running every second of
  every hour. Busy 10% of the time, it's $0.52 per million tokens; busy 1%,
  $5.20. You pay for the hour whether anyone asks or not.
- **Not the same model.** SmolLM2-360M is tiny. Gemini Flash-Lite is far
  more capable: for most tasks the small model's answers aren't good enough
  (*Open models: Hugging Face and Ollama* compared the two).
- **Your time.** Someone has to run, update, monitor and scale the server,
  and get paged when it falls over.

Self-hosting wins when the load is big and steady, the model is small enough
for the task, or the data can't leave your machines. Otherwise, an API.

## Start the fake model

The fake model needs a terminal of its own, because it keeps running, waiting
for requests, until you stop it.

1. Open a **second terminal**: click the `+` in the terminal panel.
2. In it, in the course folder, run:

   ```bash
   uv run course fake-llm llm-model-serving
   ```

   You'll see:

   ```
   Fake model server for llm-model-serving, with course-llama
     OpenAI-compatible base URL: http://127.0.0.1:8100/v1
     Anthropic-style messages:   http://127.0.0.1:8100/v1/messages
     Like llama.cpp's server:    http://127.0.0.1:8100/health and http://127.0.0.1:8100/props, 4 slot(s)
     Any key that isn't empty works, for example course-test-key. It never calls a real model.
   Ready: http://127.0.0.1:8100/v1  (press Ctrl+C to stop it)
   ```

3. Leave it running, and go back to your **first** terminal for everything
   else.

It answers like your llama.cpp server will, at `http://127.0.0.1:8100` in
place of `http://localhost:8080`: `/health` (it says "Loading model" the
first two times you ask, as a server that has just started does), `/props`
with 4 slots of 2048 tokens, and chat replies with `timings`. At most 4
requests generate at once; the rest queue, as with `--parallel 4`. It
answers as `course-llama`, whatever model you ask for, as a real server
answers as its alias. Its replies are SmolLM2's, recorded; its times are its
own, much shorter. For each request it prints a line, like
`POST /v1/chat/completions -> 200  (rule 'benchmark')`. To stop it, click in
its terminal and press **Ctrl+C**.

If it says `Port 8100 is already in use`, a fake model is already running in
another terminal, maybe one you started for an earlier module. The message
says which module it serves, and so does the first line in that terminal:

- **`llm-model-serving`**: it's this module's. Use that one.
- **Another module** (like `llm-api`): its replies are for that module, and
  it has no `/health` or `/props`. Click in its terminal, press **Ctrl+C**,
  and run the command above again.
- If you can't find it, run this one on another port:
  `uv run course fake-llm llm-model-serving --port 8101`. Then use `8101` in
  place of `8100` in `LLM_BASE_URL` in `work/llm-model-serving/.env`, and in
  this lesson's examples.

## Your .env file

Your program reads three settings: where the server is, a key, and which
model to ask. They live in a file called `.env`, not in your code, so the same
code talks to the fake model now and your llama.cpp server later. Copy the
example, in the course folder:

```bash
cp work/llm-model-serving/.env.example work/llm-model-serving/.env
```

```
LLM_BASE_URL=http://127.0.0.1:8100/v1
LLM_API_KEY=course-test-key
LLM_MODEL=smollm2-360m-instruct
```

Your llama.cpp server has no key, and ignores the one you send; the fake
takes any. `course-test-key` is no secret. A real key is, and it goes in a
`.env` file too, so a `.env` file must **never** be committed. The
`.gitignore` at the top of the course folder has a line `.env`, which covers
a `.env` in any folder. Check that Git ignores yours:

```bash
git check-ignore -v work/llm-model-serving/.env
```

```
.gitignore:21:.env	work/llm-model-serving/.env
```

It names the line of `.gitignore` that covers the file. If the command prints
nothing, put a line `.env` back in the `.gitignore` at the top of the course
folder. The checks fail if Git tracks a `.env` file, and if a file in
`work/llm-model-serving/` looks like it holds a real key. (If a real key ever
gets committed, delete it from the file and commit, and treat the key as
leaked even if you never pushed: the old commit still holds it. Delete it on
the provider's website, and make a new one.)

In Task 4 you'll put your llama.cpp server's settings in a second `.env`, at
the top of the course folder. Your code reads the one in
`work/llm-model-serving/` first, and a setting it already has is never
replaced, so trying your code keeps using the fake model.

## Asking the server

With the fake running, ask it what your code will ask, by hand. In your first
terminal, in the course folder, start Python with `uv run python`, then:

```python
>>> import httpx
>>> root = "http://127.0.0.1:8100"
>>> [httpx.get(root + "/health").status_code for _ in range(3)]
[503, 503, 200]
>>> httpx.get(root + "/health").json()
{'status': 'ok'}
```

(That's on a freshly started fake: it says 503 only the first two times.
If you've asked before, you'll see `[200, 200, 200]`.) `/health` and
`/props` are at the server's **root**, not under `/v1`: they're llama.cpp's
own, not part of the OpenAI-compatible API. `/props` describes the server:

```python
>>> import httpx
>>> root = "http://127.0.0.1:8100"
>>> props = httpx.get(root + "/props").json()
>>> props["model_alias"], props["model_path"], props["total_slots"]
('course-llama', '/models/SmolLM2-360M-Instruct-Q4_K_M.gguf', 4)
>>> props["default_generation_settings"]["n_ctx"]
2048
```

`n_ctx` is each slot's context: 8192 ÷ 4. Now a chat request, as in every
LLM module, with the `timings` llama.cpp adds:

```python
>>> import httpx
>>> root = "http://127.0.0.1:8100"
>>> body = {"model": "smollm2-360m-instruct", "messages": [{"role": "user", "content": "What is a Git branch?"}], "max_tokens": 200, "temperature": 0}
>>> reply = httpx.post(root + "/v1/chat/completions", json=body, timeout=60).json()
>>> reply["model"], reply["usage"]["prompt_tokens"], reply["usage"]["completion_tokens"]
('course-llama', 36, 200)
>>> reply["choices"][0]["finish_reason"]
'length'
>>> sorted(reply["timings"])
['cache_n', 'predicted_ms', 'predicted_n', 'predicted_per_second', 'predicted_per_token_ms', 'prompt_ms', 'prompt_n', 'prompt_per_second', 'prompt_per_token_ms']
```

The reply's `model` is the server's name for its model, whatever you asked
for: a server with one model answers with it. `finish_reason` is `length`:
the model was still writing when it reached `max_tokens`. On this Mac's real
server, when nothing else was busy, the same request wrote its 200 tokens at
77 to 81 tokens a second.

## The code you're given

Your starter has one file of code, `serve.py`, which is **yours**. It
already has:

- the settings at the top: `TIMEOUT`, `READY_TIMEOUT`, `POLL_SECONDS`,
  `MAX_TOKENS`, `LEVELS`, `KNEE_GAIN`, `BENCH_OPTIONS` and `BENCH_PROMPT`
  (notes about Git, and a request to summarise them: 217 tokens once
  SmolLM2's chat template wraps it);
- `ServeError`, the error your functions raise when the server says no;
- `connect()`, given: it loads the two `.env` files and gives back
  `client, model, base_url`. The client already has the base URL, the key and
  `TIMEOUT` (600 seconds: 8 requests at once on a 2-core CPU can take a
  minute each);
- `show_table()` and `main()`, given, at the end: they print the table and
  run the commands.

You write the eight functions in between, in Tasks 2 and 3, and
`compose.yaml` in Task 1.

## Functions

The rules from *Your first Python functions* still hold. Three things to know
for this module:

- **Keep the `def` lines as the starter has them.** The checks call each
  function with the arguments its `def` line names, like
  `wait_until_ready(root, timeout=1, interval=0.1)` or
  `run_batch(client, model, 8)`.
- **Use the arguments you're given**, not the settings at the top of the
  file: `timeout`, not `READY_TIMEOUT`; `gain`, not `KNEE_GAIN`; the `client`
  you're passed, not a new one. The settings are only the defaults.
- **`return` gives a value back**; `print()` only shows it.

## Try your function

Before you ask the course to check your work, try your code yourself. Make
sure the fake model is running in your second terminal, and that you've made
your `.env` (see *Your .env file*). Then, in your first terminal:

```bash
uv run python work/llm-model-serving/serve.py ask "What is a Git branch?"
```

(after Task 2), or `bench` (after Task 3). To try one function at a time, use
the prompt instead:

```bash
uv run python -i work/llm-model-serving/serve.py
```

With `-i`, Python only loads the file: no command runs, and you get the `>>>`
prompt with all your functions ready. **Paste this line every time you
restart** `python -i`, before you try a function that needs the client:

```python
client, model, base_url = connect()
```

The prompt loads your file **once**, when it starts. After you edit and save
`serve.py`, type `exit()`, run the same command again (the Up arrow key
brings it back), and paste the line again.

Don't leave test lines like `print(find_knee(...))` at the bottom of
`serve.py`. The checks load your whole file, and a stray line runs as soon as
it loads.

## Reading an error

Read a traceback from the bottom up: the last line says **what** went wrong,
the `File` lines above it say **where**. These are the ones you'll meet:

| What you see | What it usually means |
|---|---|
| `NotImplementedError` | Your code ran a function you haven't written yet. The lowest `File` line in your `serve.py` names it. |
| `httpx.ConnectError: [Errno 61] Connection refused` (111 on Linux) | Nothing listens there. Is the fake model running in your second terminal? |
| `ServeError: the server at http://127.0.0.1:8080 wasn't ready after 600 seconds` | Your llama.cpp server isn't running, or is still downloading. `docker compose -f work/llm-model-serving/compose.yaml ps` and `... logs llama` say which. |
| `ServeError: http://.../health answered 200, but not with {"status": "ok"}: <!DOCTYPE html>...` | Another program answers on that port, not llama.cpp. Find it (`lsof -nP -iTCP:8080 -sTCP:LISTEN`, or on Windows `netstat -ano \| findstr 8080`) and stop it, or publish another port (see *llama.cpp in a container*). |
| `Bind for 127.0.0.1:8080 failed: port is already allocated` (from `docker compose up`) | Something else uses port 8080. Publish another: `"127.0.0.1:8081:8080"`, and `LLM_BASE_URL=http://localhost:8081/v1`. |
| `ServeError: ... answered 502: ... course live couldn't reach localhost:8080: [Errno 111] Connection refused` | In Task 4: your server isn't running on the machine your code runs on. Start it (Task 1), and wait for `curl http://localhost:8080/health` to say ok. |
| `ServeError: the model server answered 400: ... exceed_context_size_error ...` | The prompt and `max_tokens` don't fit in one slot's context (2048 tokens here). Use a shorter prompt, or a bigger `--ctx-size`. |
| `ServeError: ... answered 404` on `/v1/health` or `/v1/props`, or `404 Not Found` for `.../v1/props` | Those are at the root: use `server_root(base_url)`. |
| `KeyError: 'timings'` | The server isn't llama.cpp (Ollama and hosted models don't send timings). Point `LLM_BASE_URL` at your llama.cpp server. |
| `KeyError: 'LLM_BASE_URL'`, or `ServeError: LLM_BASE_URL ... isn't set` | There's no `.env` in `work/llm-model-serving/`: copy `.env.example` to `.env`. |
| `httpx.ReadTimeout` | No reply within the client's timeout (600 s). Is the computer short of memory or busy (`docker stats` shows the container)? |
| An answer like `I'm the course's fake model for llm-api...` | The fake model on port 8100 is another module's. Stop it and start this one (see *Start the fake model*). |
| `yaml... found character '\t'`, or `docker compose` says the file is invalid | `compose.yaml` has a tab: YAML only allows spaces. |
| `no configuration file provided: not found` (from `docker compose`) | You're in the course folder without `-f`: `docker compose -f work/llm-model-serving/compose.yaml ...`. |
| `service "llama" refers to undefined volume llama-models` | Declare the volume at the end of `compose.yaml`: `volumes:`, then `  llama-models:`. |
| `error: invalid argument: --parallel 4` (or `: 8192`) in the server's log | An option and its value on one line (`- --parallel 4`), or a value without its option before it. One word per line in `command`. |
| `can't open file '.../work/llm-model-serving/work/llm-model-serving/serve.py'` | Your terminal is inside a subfolder. `cd ../..` takes you back to the course folder. |
| `AssertionError: No GPU: Runtime > Change runtime type > T4 GPU` | In the notebook (Task 5): the session has no GPU. Change the runtime type (Colab) or the accelerator (Kaggle), then Run all. |
| `RuntimeError: vLLM stopped: read vllm.log` | In the notebook: the server crashed while starting. The end of `vllm.log` (in the file panel) says why; out of memory usually means another process holds the GPU: Runtime → Restart session, then Run all. |
| `ERROR: pip's dependency resolver ...` (google-adk, cudf, cuml, numba, datasets) | In the notebook, while installing vLLM: packages it doesn't use. Harmless. |

## Your project

You'll serve SmolLM2 with llama.cpp and measure it, in
`work/llm-model-serving/`: `compose.yaml` runs the server, `serve.py` calls it
and benchmarks it. When you're done:

```bash
uv run course live llm-model-serving
```

benchmarks your own server, and prints the table at the top of this lesson.

**Before you start: the last required task needs your own llama.cpp server.**
Tasks 2 and 3 run on the fake model, but Task 4 runs your benchmark on a real
llama.cpp server, and the module isn't complete without it. That needs Docker
(in a Codespace it's already there) and about 2 GB of disk, or llama.cpp
installed directly (see *llama.cpp in a container*). No key is needed. The
optional Task 5 needs a free Colab or Kaggle account.

**Before Task 1: a setup checklist.** Everything below was covered above:

- [ ] The module is started (`uv run course start llm-model-serving`).
- [ ] The fake model runs in a second terminal, and its first line names
  `llm-model-serving` (see *Start the fake model*).
- [ ] `work/llm-model-serving/.env` exists, and
  `git check-ignore -v work/llm-model-serving/.env` prints a line (see *Your
  .env file*).
- [ ] The examples in *Asking the server* print what the lesson shows.
- [ ] You know where you'll run llama.cpp for Task 4, with Docker and the
  disk for it.
- [ ] The quiz passes (next).

**First, the quiz.** Answer the questions in
`work/llm-model-serving/quiz.yaml`, then check it:

```bash
uv run course check llm-model-serving
```

The project is only graded once the quiz passes. Wrong answers come with a link
to the section to re-read.

**How every task works.** Write the task's part, **save**, **try** it (see
*Try your function*), **commit**, then **check**:

```bash
uv run course check llm-model-serving
```

The checks don't use your fake model, your `.env` or your server: they start
their own fake model, which answers like llama.cpp's server, and read your
committed files. They never start Docker. A check of every task took about
12 seconds on this Mac. Each task gets a ✓ when its checks pass.

### Task 1: Serve a quantised model with llama.cpp on the CPU

Read *llama.cpp and GGUF* and *llama.cpp in a container* first.

1. Write the Compose file from *llama.cpp in a container* into
   `work/llm-model-serving/compose.yaml`: the service `llama`; the image
   `ghcr.io/ggml-org/llama.cpp:server-v1.2.0`; the command with
   `--model-url` (the pinned address), `--model`
   (`/models/SmolLM2-360M-Instruct-Q4_K_M.gguf`), `--alias`
   (`smollm2-360m-instruct`), `--parallel` (`"4"`) and `--ctx-size`
   (`"8192"`); port `"127.0.0.1:8080:8080"`; and the named volume
   `llama-models` at `/models`, declared at the end.
2. Start it, from the course folder, and wait for it:

   ```bash
   docker compose -f work/llm-model-serving/compose.yaml up -d
   docker compose -f work/llm-model-serving/compose.yaml logs -f llama
   ```

   When the log says `listening on http://0.0.0.0:8080`, press Ctrl+C, and
   ask it yourself:

   ```bash
   curl http://localhost:8080/health
   curl http://localhost:8080/v1/models
   ```

   The second lists one model, `smollm2-360m-instruct`, with `"n_ctx":2048`
   and `"n_params":361821120`. (The checks don't need the server running,
   but Task 4 does, so start the downloads now.)
3. Commit, then check and push (the check reads the `compose.yaml` Git has):

   ```bash
   git add work/llm-model-serving
   git commit -m "llm-model-serving: llama.cpp in Compose"
   uv run course check llm-model-serving
   git push
   ```

   `git status` must not list `.env`: if it does, see *Your .env file*.

### Task 2: Call it as an OpenAI-compatible endpoint

In `serve.py`, the four functions under `# Task 2` (see *Asking the server*
and *Prefill and decode*).

1. Write `server_root(base_url)`: take any trailing `/` off, then a trailing
   `/v1`: `base_url.rstrip("/").removesuffix("/v1")`. (Not `.strip("/v1")`:
   that takes off any of the characters `/`, `v` and `1`, from both ends, so
   `http://localhost:8081/v1` would lose its port's last digit.)
2. Write `wait_until_ready(root, timeout=READY_TIMEOUT, interval=POLL_SECONDS)`.
   Start a stopwatch (`started = time.perf_counter()`), then loop:
   - `httpx.get(root + "/health", timeout=10)`. If that raises
     `httpx.TransportError` (nothing listens yet: the container is still
     starting), treat it as "not ready".
   - **200**: read `response.json()`, in a `try` that catches `ValueError`
     (a web page isn't JSON). If it's `{"status": "ok"}`, return the seconds
     waited, `round(time.perf_counter() - started, 1)`. If it isn't, another
     program answers there: raise `ServeError` saying so.
   - **503**: still loading; not ready. (You may print a note to
     `sys.stderr` the first time, as `The server is loading the model...`.)
   - **any other status**: raise `ServeError` with the status and the
     beginning of `response.text`.
   - Not ready: if more than `timeout` seconds have passed, raise
     `ServeError` saying the server wasn't ready; else `time.sleep(interval)`
     and loop.
3. Write `server_info(root)`: `httpx.get(root + "/props", timeout=10)`,
   `.raise_for_status()`, then give back
   `{"model": props["model_alias"], "model_path": props["model_path"],
   "slots": props["total_slots"], "context_per_slot":
   props["default_generation_settings"]["n_ctx"]}`.
4. Write `complete(client, model, prompt, max_tokens=MAX_TOKENS, **options)`.
   The body is `{"model": model, "messages": [{"role": "user", "content":
   prompt}], "max_tokens": max_tokens, "temperature": 0, **options}`
   (`**options` adds whatever else you're given, like `BENCH_OPTIONS`).
   Time `client.post("/chat/completions", json=body)` with
   `time.perf_counter()`. If `response.is_error`, raise
   `ServeError(f"the model server answered {response.status_code}:
   {response.text}")`. Give back:

   ```python
   {"text": reply["choices"][0]["message"]["content"],
    "prompt_tokens": reply["usage"]["prompt_tokens"],
    "completion_tokens": reply["usage"]["completion_tokens"],
    "seconds": seconds,
    "prefill_per_second": timings.get("prompt_per_second"),
    "decode_per_second": timings.get("predicted_per_second")}
   ```

   with `reply = response.json()` and `timings = reply.get("timings", {})`
   (other servers send no `timings`; then the two speeds are `None`).
5. Try them, with the fake running, at the `python -i` prompt (see *Try your
   function*):

   ```python
   >>> server_root("http://127.0.0.1:8100/v1")
   'http://127.0.0.1:8100'
   >>> wait_until_ready("http://127.0.0.1:8100")
   0.0
   >>> server_info("http://127.0.0.1:8100")
   {'model': 'course-llama', 'model_path': '/models/SmolLM2-360M-Instruct-Q4_K_M.gguf', 'slots': 4, 'context_per_slot': 2048}
   >>> client, model, base_url = connect()
   >>> reply = complete(client, model, "What is a Git branch?", max_tokens=200)
   >>> reply["prompt_tokens"], reply["completion_tokens"], reply["text"][:40]
   (36, 200, 'A Git branch is a way to break up a larg')
   ```

   (`wait_until_ready` shows `2.0` on a freshly started fake: two "Loading
   model" answers, a second apart.) Then the command, on the fake:
   `uv run python work/llm-model-serving/serve.py ask "What is a Git branch?"`;
   and on your own server, if it's running (a setting in front of a command
   beats `.env` for that one command):

   ```bash
   LLM_BASE_URL=http://localhost:8080/v1 uv run python work/llm-model-serving/serve.py ask "What is a Git branch?"
   ```

   Its last line says how fast it read and wrote. On this Mac:
   `36 prompt tokens at 10.6 a second, 200 written at 77.5 a second, 3.70 s in all`.
   The prompt's speed means little here: the server had seen the same
   question before, so it read only 1 of the 36 tokens and took the other 35
   from its cache (`cache_n` in the reply's `timings`; see *A fair
   benchmark*).
6. Commit, check and push:

   ```bash
   git add work/llm-model-serving
   git commit -m "llm-model-serving: call the server"
   uv run course check llm-model-serving
   git push
   ```

### Task 3: Measure tokens per second and batching

The four functions under `# Task 3` (see *Throughput and latency*, *A fair
benchmark* and *Finding the knee*).

1. Write `run_batch(client, model, n, prompt=BENCH_PROMPT)`: start a
   stopwatch, send `n` requests at once with the `ThreadPoolExecutor` code in
   *A fair benchmark* (each one `complete(client, model, prompt,
   **BENCH_OPTIONS)`), stop the stopwatch when all are back. Give back one
   row:

   ```python
   {"requests": n, "seconds": round(seconds, 2), "completion_tokens": tokens,
    "tokens_per_second": round(tokens / seconds, 1),
    "mean_latency": round(<the average of each reply's "seconds">, 2),
    "prefill_per_second": round(<the average of the replies' prefill_per_second>, 1),
    "decode_per_second": round(<the average of the replies' decode_per_second>, 1)}
   ```

   where `tokens` is the sum of the replies' `completion_tokens`.
2. Write `benchmark(client, model, levels=LEVELS, prompt=BENCH_PROMPT)`: one
   warm-up `complete(client, model, prompt, **BENCH_OPTIONS)` you don't
   keep, then `run_batch(client, model, n, prompt)` for each `n` in `levels`,
   in order. Print a line for each (`4 at once: 895.0 tokens/s, mean latency
   0.29 s`), and give back the list of rows.
3. Write `find_knee(rows, gain=KNEE_GAIN)`, as in *Finding the knee*:

   ```python
   for before, after in zip(rows, rows[1:]):
       ...  # after's tokens_per_second below before's times gain? Then before's requests.
   return rows[-1]["requests"]
   ```

   `zip(rows, rows[1:])` gives the pairs (row 1, row 2), (row 2, row 3)...
4. Write `measure(client, base_url, model, path=RESULTS)`: `root =
   server_root(base_url)`, `wait_until_ready(root)`, `server = server_info(root)`,
   `rows = benchmark(client, model)`, then `data = {"server": server, "rows":
   rows, "knee": find_knee(rows)}`. Write it to `path` with
   `json.dump(data, f, indent=2)`, and give it back.
5. Try them, with the fake running:

   ```python
   >>> client, model, base_url = connect()
   >>> row = run_batch(client, model, 4)
   >>> row["requests"], row["completion_tokens"]
   (4, 256)
   >>> find_knee([{"requests": 1, "tokens_per_second": 12.8}, {"requests": 2, "tokens_per_second": 17.1}, {"requests": 4, "tokens_per_second": 19.3}, {"requests": 8, "tokens_per_second": 19.8}])
   2
   ```

   Then `uv run python work/llm-model-serving/serve.py bench`. On the fake it
   takes about two seconds and prints this (your speeds will differ a little;
   the shape won't):

   ```text
   The server is loading the model...
   1 at once: 221.7 tokens/s, mean latency 0.29 s
   2 at once: 437.4 tokens/s, mean latency 0.29 s
   4 at once: 895.0 tokens/s, mean latency 0.29 s
   8 at once: 881.5 tokens/s, mean latency 0.43 s

   course-llama: 4 slots of 2048 tokens
   at once  tokens/s  mean latency  prefill/s  decode/s
         1     221.7        0.29 s     3337.2     287.5
         2     437.4        0.29 s     3341.1     284.3
         4     895.0        0.29 s     3599.8     286.4
         8     881.5        0.43 s     3439.7     288.3
   Knee: 4 at once. Past it, doubling the requests added less than 25% throughput.
   ```

   (The first line shows only on a freshly started fake, and only if your
   `wait_until_ready()` prints it.)

   Up to 4 at once, the fake's throughput doubles with each doubling, and the
   latency hardly moves: 4 slots, working side by side. At 8, half the
   requests wait for a slot: throughput stops rising and latency goes up.
   It also wrote `results.json`; Task 4's run replaces it.
6. Commit, check and push:

   ```bash
   git add work/llm-model-serving
   git commit -m "llm-model-serving: the batching benchmark"
   uv run course check llm-model-serving
   git push
   ```

### Task 4: Run it on a real model

The last required task: the same benchmark, on your own llama.cpp server.
Your code doesn't change: only the settings do.

The checks can't reach your server, so this task is checked through a
**record**. `uv run course live llm-model-serving` runs
`work/llm-model-serving/serve.py bench` with your server's settings, through
a small recorder on your computer. It makes **18** requests, all to your own
machine: `/health`, `/props`, a warm-up and the 15 requests of the benchmark
(1 + 2 + 4 + 8). No rate limits, no key, nothing leaves your computer. It
writes `work/llm-model-serving/live_run.json`: for each request, the path,
the status, the model, the tokens, the seconds and the first 300 characters
of the reply.

1. **Run your server** (Task 1). Check: `curl http://localhost:8080/health`
   says `{"status":"ok"}`.
2. **Fill in `.env` at the top of the course folder**, next to
   `curriculum.toml` (not the one in `work/llm-model-serving/`: that one stays
   on the fake model). If you made it in an earlier module, it holds your
   hosted provider's settings: put a `#` in front of each of their lines (put
   them back when you're done), and add the three lines below. If you have
   none, make it, and check that Git ignores it:

   ```bash
   cp work/llm-model-serving/.env.example .env
   git check-ignore -v .env
   ```

   ```
   .gitignore:21:.env	.env
   ```

   Its three `LLM_` lines:

   ```
   LLM_BASE_URL=http://localhost:8080/v1
   LLM_API_KEY=llama
   LLM_MODEL=smollm2-360m-instruct
   ```

   The server ignores the key, but `course live` wants one that isn't empty
   or the practice key: any word will do. (Published on another port in
   Task 1? Use it here.)
3. **Run it**, in the course folder:

   ```bash
   uv run course live llm-model-serving
   ```

   It prints a line for each level, the table, and a summary: how many
   requests, which model, how many tokens. On this Mac it took about a minute.
   If it ends with `502 means course live couldn't reach your provider`, the
   server isn't running on the machine your code runs on: go back to step 1.
4. **Read the table**, with *What to notice* below. Your numbers will differ
   from this lesson's (another computer, other programs running); the shape
   is what matters.
5. **Commit the record and the results**, check, and push:

   ```bash
   git add work/llm-model-serving/live_run.json work/llm-model-serving/results.json
   git commit -m "llm-model-serving: benchmark my own llama.cpp server"
   uv run course check llm-model-serving
   git push
   ```

   The check wants the 15 benchmark requests answered by SmolLM2 on a server
   on your own computer, `/props` among them, and your `results.json` from
   the same run: 4 slots, the Q4_K_M file, and the four rows.

   If you run `bench` on the fake after this, it writes over
   `results.json`: run `course live` again before you commit.

When you're done with the module, stop the server:
`docker compose -f work/llm-model-serving/compose.yaml down` (add `-v` to
delete the model too).

**What to notice**

- **Batching on a CPU buys little.** Four runs on this Mac (Docker with 2
  CPUs, while other programs shared the computer): 1 request alone made 12.8
  to 27.5 tokens a second, and 8 at once 15.6 to 27.8. The two cores were
  already busy with one request, so a second had little left to use. The
  knee was at 1 or 2.
- **Latency pays for it.** The mean latency went from 2.3–5.0 seconds for one
  request to 14–24 seconds at 8 at once: each user waited 3 to 10 times as
  long, for at most twice the throughput. In the fourth run, 4 and 8 at once
  made *less* than 1 alone, because another program took the CPU meanwhile.
- **The queue.** At 8 at once, look at `seconds` in your `live_run.json`'s
  last 8 calls: on this Mac, 4 came back at 12.6 s and 4 at 25.9 s. Four
  slots: the second four waited for the first.
- **Prefill and decode.** Alone, reading the prompt ran 2 to 3 times faster
  per token than writing. With 4 at once, both per-request speeds fell, as
  the slots shared the two cores.
- **Run it twice.** On a busy computer the numbers move a lot (this Mac's
  single request ranged from 12.8 to 27.5 tokens a second). A benchmark you
  run once tells you less than you think.

### Task 5: vLLM on a free GPU notebook

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

The same model, on a GPU, with vLLM (see *vLLM: PagedAttention on a GPU*).
The task runs in your browser, on a free GPU, and the check grades what you
bring back: the notebook **with its outputs**, and the
`gpu_serving_run.json` it writes.

**1. Open the notebook on a GPU**, as in *Fine-tune an open model*'s GPU
task. Push first, then open this address in your browser, with your GitHub
name and your repository's name in it:

```
https://colab.research.google.com/github/<your-name>/<your-repo>/blob/main/work/llm-model-serving/vllm.ipynb
```

If your repository is private, Colab asks to connect to GitHub; you can also
upload `work/llm-model-serving/vllm.ipynb` instead (Colab: File → Upload
notebook; Kaggle: File → Import Notebook). Then choose the GPU: Runtime →
Change runtime type → T4 GPU (Kaggle: Settings → Accelerator → GPU T4 x2,
and Internet on).

**2. Fill in the three TODOs.** They're what you wrote in Tasks 2 and 3, for
vLLM:

- **TODO 1** (cell 3): start the server as its own process, writing its log
  to `vllm.log`:

  ```python
  server = subprocess.Popen(
      ["vllm", "serve", MODEL, "--revision", REVISION, "--dtype", "half",
       "--max-model-len", "2048", "--gpu-memory-utilization", "0.6", "--port", "8000"],
      stdout=log, stderr=subprocess.STDOUT)
  ```

  `--dtype half`: float16, as the T4 has no bfloat16. `--max-model-len 2048`:
  each request's context, like your slots' 2048. `--gpu-memory-utilization
  0.6`: let vLLM take 60% of the GPU's memory, for the weights and the KV
  cache.
- **TODO 2** (cell 4): `wait_until_ready(timeout=600)`, like yours: loop
  while `time.perf_counter() - launched < timeout`; if `server.poll() is not
  None` (the process has ended), raise `RuntimeError("vLLM stopped: read
  vllm.log")`; ask `httpx.get(ROOT + "/health", timeout=5)` (catching
  `httpx.TransportError`: until the model is loaded, nothing listens), and
  on a 200, give back `round(time.perf_counter() - launched, 1)`; else
  `time.sleep(2)`. After the loop, raise `RuntimeError` saying it wasn't
  ready. (vLLM's `/health` says 200 with no body once it's ready.)
- **TODO 3** (cell 5): `run_batch(n)`, like yours, with the notebook's
  `one_request()`, which gives back `(completion tokens, seconds)`:

  ```python
  started = time.perf_counter()
  with ThreadPoolExecutor(max_workers=n) as pool:
      replies = list(pool.map(lambda _: one_request(), range(n)))
  seconds = time.perf_counter() - started
  ```

  then give back `{"requests": n, "tokens_per_second": round(tokens /
  seconds, 1), "mean_latency": round(<the average of the replies'
  seconds>, 2)}`, with `tokens` the sum of the replies' tokens.
  (`pool.map(f, items)` is `submit` for each item, then each result, in
  order.)

**3. Run every cell**: Runtime → Run all. It takes about 8 minutes: about 4
to install vLLM, 2 to 3 for the server to start (cell 4 waits), and a minute
for the benchmark, 1 to 32 requests at once. Cell 4 prints the KV cache's
size; cell 5 prints the table.

**4. Bring the results back.** In Colab, the last cell downloads
`gpu_serving_run.json` (if your browser asks, allow the download). Then File
→ Download → Download .ipynb. (In Kaggle: download `gpu_serving_run.json`
from the notebook's Output panel, and File → Download notebook.) The notebook
must be saved **with its outputs**: in Colab, check that Edit → Notebook
settings doesn't have "Omit code cell output when saving" ticked.

Put both files into `work/llm-model-serving/` in your course folder, the
notebook replacing the starter's `vllm.ipynb`. Don't edit either file: the
check compares the record's numbers with the notebook's printed outputs.

**5. Commit, then check and push:**

```bash
git add work/llm-model-serving/vllm.ipynb work/llm-model-serving/gpu_serving_run.json
git commit -m "llm-model-serving: vLLM on a free GPU"
uv run course check llm-model-serving
git push
```

The check wants: an NVIDIA GPU; SmolLM2-360M-Instruct; the table from 1 up to
32 at once, with the most requests at once making at least twice one
request's throughput; and every number in the record printed in the
notebook's outputs.

**Compare.** Put your T4 table next to your CPU table from Task 4. Where is
the knee on each? How many users could each serve before latency passes,
say, 2 seconds? That's the question a team asks before it buys (or rents)
hardware.

**No GPU, or the session dropped?** Colab sometimes has no GPU for free
users: try Kaggle, or again a few hours later. If a session drops mid-run,
reconnect and Run all again: the files of the old session are gone, but a
run takes only minutes.

## What you built

![The same lighthouse at night from the rocks below it: its four beams rest on four boats out in the bay and a few more boats wait in the dark, while the keeper sits in the foreground with a tall brass hourglass and an open logbook, timing the whole bay at once, and far across the water a grander lighthouse sends out many more beams: your server, your benchmark of it, and the same model on a GPU.](images/what-you-built.webp)

A model server of your own, and the numbers that say how much it can carry.
The flame is SmolLM2's one file of weights, loaded once by the `llama`
service in your `compose.yaml`; the four beams are its four slots, from
`--parallel 4`. `wait_until_ready` and `server_info` ask whether the lamp is
lit and how many beams it has, and `complete` is one boat asking, timed.
`run_batch` sends a whole fleet in at the same moment, with the one hourglass
running for all of them, and `benchmark` does that for 1, 2, 4 and 8 boats.
The boats waiting in the dark are the queue you saw in `live_run.json`. The
logbook is `results.json`, the table from your own computer, and `find_knee`
reads from it where sending more boats stopped buying more light and only
made each one wait longer. And if you did Task 5, the grand lighthouse across
the bay is the T4 with vLLM: the same model, with room for many more beams.

**Something to think about:** your benchmark sent every boat in at the same
instant, each with the same prompt and each asking for the same length of
reply. Real users arrive a few seconds apart, one pasting a page of notes and
the next asking for a single word. What would your table look like then? And
if you had to promise a user how long they'll wait, would you promise the
mean latency in your table, or something else?
