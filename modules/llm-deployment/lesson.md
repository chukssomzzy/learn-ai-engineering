# Deployment

Until now the course assistant has only ever run on your computer: you start
it, you ask it, you stop it. In this module you put it on the internet, as a
service anyone with a key can call, that keeps running when your laptop is
closed, and that redeploys itself each time you push a change that passes its
tests. When you're done, this works from anywhere:

```bash
curl -s https://<your service>.onrender.com/health
```

```
{"status":"ok","version":"4f6c1e2d9b8a7c6d5e4f3a2b1c0d9e8f7a6b5c4d"}
```

and your own smoke test proves the deployed service really answers:

```
GET /health: up after 53.4 s, version 4f6c1e2d9b8a7c6d5e4f3a2b1c0d9e8f7a6b5c4d
POST /ask without a key: refused with 401
POST /ask with the key: 200, citing git-undo#8, git-undo#9
Every check passed. Saved work/llm-deployment/deploy_run.json.
```

![Seen from a cliff top at dusk, the striped lighthouse stands deep inside a small cove ringed by cliffs taller than its lamp, so its light fills only the cove, like a candle in a cup; the explorer stays on the quay beside a heavy forge and a scaffold while a small boat with one sea chest slips out through the gap toward a bare rock with an empty jetty on the open sea, where far islands show lit windows: a service that has only ever run on your computer leaves for a place anyone can reach, taking only what it needs to run.](images/out-of-the-cove.webp)

You'll build four things around the assistant:

1. A **production image**: a small Docker image of the service, which runs as
   an ordinary user and listens on the port the host gives it.
2. The **full stack in Compose**: the service and its database, started
   together on your computer, with the lesson chunks and their vectors in
   Postgres instead of in memory.
3. A **deployment**: the service on **Render**, the database on **Neon**, and
   the model on **Gemini**, all on free tiers.
4. A **pipeline**: a GitHub Actions workflow that tests every push on the fake
   model, deploys it if the tests pass, waits until the new version is live,
   and smoke-tests it there.

This module builds on a lot of earlier ones:
[Containers with Docker](../docker/lesson.md) (images, `Dockerfile`, layers),
[Multi-service apps with Docker Compose](../docker-compose/lesson.md)
(`compose.yaml`, health checks, volumes),
[Tags, releases and CI](../git-releases/lesson.md) (GitHub Actions),
[Vector databases](../llm-vector-db/lesson.md) (pgvector),
[Retrieval-augmented generation (RAG)](../llm-rag/lesson.md) (the assistant
itself) and [Evals 2: judges and regression gates](../llm-judges/lesson.md)
(a workflow that tests on the fake model). The API you deploy is the one from
*Serving with FastAPI*: this module gives you a compact copy, `app.py`, so
nothing here depends on the code you wrote there.

Start the module now, so your files are ready while you read:

```bash
uv run course start llm-deployment
```

It also installs PyTorch and sentence-transformers if they aren't there yet
(the fake model makes its vectors with a real embedding model), and tells you
how big they are. Then run `uv run course models` now. If the embedding model
is already there, it does nothing. None of that goes into the image you
deploy: you'll see why in *Small and slim*.

### Three free accounts

The last required task (Task 5) deploys for real, and the module isn't
complete without it. You need three accounts, all free. Make them now, so a
slow sign-up doesn't stop you later:

- **Render** ([render.com](https://render.com)), which runs the service. You
  sign in with GitHub. The free plan costs nothing, but Render may ask for a
  card to verify who you are. In December 2026 a new account was asked for one
  at **New → Blueprint** (a temporary $1 authorization, not a charge), while
  **New → Web Service** opened without asking. If you're asked and can't add
  a card, make the service by hand instead: Task 3 shows how, and the checks
  don't mind which way you made it.
- **Neon** ([neon.com](https://neon.com)), which runs the database: Postgres
  with pgvector. The free plan is permanent and needs no card.
- **Google Gemini** ([aistudio.google.com/apikey](https://aistudio.google.com/apikey)),
  the model. You may already have a key from *Your first model call*. It
  must be a hosted provider: Ollama runs on **your** computer (or your
  Codespace), and a service on Render can't reach your laptop. Gemini's
  OpenAI-compatible address is
  `https://generativelanguage.googleapis.com/v1beta/openai/`.

Everything until Task 3 runs on your computer, on the fake model, with no
account at all.

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt. The lines under
  it are what Python shows back.
- Commands like `uv ...`, `docker ...` or `git ...` with no `>>>` in front:
  type them in the **terminal**, in the course folder. If you see `>>>`, type
  `exit()` first.
- Other code blocks: code for a file.

## Start the fake model

Tasks 2, 4 and 5 run your service on the course's fake model before it ever
meets a real one. Start it now so it's ready. It needs a terminal of its own,
because it keeps running until you stop it.

1. Open a **second terminal**: click the `+` in the terminal panel.
2. In it, in the course folder, run:

   ```bash
   uv run course fake-llm llm-deployment
   ```

   You'll see:

   ```
   Fake model server for llm-deployment, with course-model
     OpenAI-compatible base URL: http://127.0.0.1:8100/v1
     Anthropic-style messages:   http://127.0.0.1:8100/v1/messages
     Any key that isn't empty works, for example course-test-key. It never calls a real model.
   Ready: http://127.0.0.1:8100/v1  (press Ctrl+C to stop it)
   ```

3. Leave it running, and go back to your **first** terminal.

Its log shows a line for each request. If you see `GET /v1/models` lines
you didn't send, they're harmless: the assistant never sends that request.

If it says `Port 8100 is already in use`, a fake model is already running in
another terminal, maybe one from an earlier module. The message says which
module it serves, and so does the first line in that terminal:

- **`llm-deployment`**: it's this module's. Use that one.
- **Another module**: its recorded replies are for that module. Click in its
  terminal, press **Ctrl+C**, and run the command above again.
- If you can't find it, run this one on another port:
  `uv run course fake-llm llm-deployment --port 8101`, and change `8100` to
  `8101` in `LLM_BASE_URL` in `work/llm-deployment/.env`.

The first request loads the fake's embedding model. You may see a warning
about **unauthenticated requests** to the HF Hub, saying to set a `HF_TOKEN`.
It's harmless: the model is public, so no token is needed.

## Your .env file

This module has **two** `.env` files, as the other production modules do:

- **`work/llm-deployment/.env`**: the fake model, your local database, and
  your service's keys. Everything you run on your computer reads it first.
- **`.env` at the top of the course folder**: your **real** provider, Gemini.
  You made it in *Your first model call*. Only `index.py --real` (Task 3)
  reads it on purpose, and Compose hands it to the container (Task 2).

Make the first one from the example, in the course folder:

```bash
cp work/llm-deployment/.env.example work/llm-deployment/.env
```

```
LLM_BASE_URL=http://127.0.0.1:8100/v1
LLM_API_KEY=course-test-key
LLM_MODEL=course-model
LLM_EMBED_MODEL=course-embed
LLM_EMBED_DIMENSIONS=384

POSTGRES_PASSWORD=change-me
DB_PORT=5433
DATABASE_URL=postgresql://postgres:${POSTGRES_PASSWORD}@127.0.0.1:${DB_PORT}/postgres

ASSISTANT_API_KEYS=change-me-too
ASSISTANT_API_KEY=change-me-too
```

(The file has comment lines too.) Open it and change two things:

- `change-me`: the local database's password. Make a long random one with
  `openssl rand -hex 16`. Only letters and digits: it goes inside
  `DATABASE_URL`, where `@`, `/` or `:` would break the address.
- `change-me-too`, on **both** lines: a key for your service. Make another
  with `openssl rand -hex 16`. `ASSISTANT_API_KEYS` is the list of keys the
  service accepts (comma-separated); `ASSISTANT_API_KEY` is the one your
  smoke test sends.

The rest: `LLM_EMBED_DIMENSIONS=384` is how many numbers each vector holds
(see *Why 768 numbers*); `DB_PORT` is 5433, so it never clashes with another
Postgres you may have running.

The top `.env` should hold your Gemini settings:

```
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
LLM_API_KEY=<your Gemini key>
LLM_MODEL=gemini-3.5-flash-lite
LLM_EMBED_MODEL=gemini-embedding-001
ASSISTANT_MIN_SCORE=0.65
```

`ASSISTANT_MIN_SCORE` is the lowest similarity at which the assistant still
answers; below it, it says "I don't know" without asking the model. Each
embedding model scores differently, so Gemini's isn't the fake's 0.70: use
0.65, Gemini's threshold at 768 dimensions, measured on this course's
lessons (questions they answer scored 0.654 to 0.762, others mostly under
0.65). It's a starting point: Task 6's evals tell you whether it answers
when it should. `ASSISTANT_MIN_SCORE` never goes in a module's
`.env.example`.

**Neither `.env` is ever committed.** The `.gitignore` at the top of the
course folder has a line `.env`, which covers both. Check:

```bash
git check-ignore -v work/llm-deployment/.env
```

```
.gitignore:21:.env	work/llm-deployment/.env
```

If a key ever gets committed, even if you never pushed: delete the file from
Git (`git rm --cached <file>`), commit, and treat the key as **leaked**.
Delete it at the provider and make a new one. Git keeps every old commit, so
removing it in a new commit doesn't take it back.

## Images and containers: a recap

From *Containers with Docker*: an **image** is a frozen file system plus a
command to run, built from a `Dockerfile`, one **layer** per instruction. A
**container** is a running copy of an image: start ten from one image and you
have ten servers, each with its own files, none of them changing the image.

That's why a host like Render wants an image. It doesn't install your Python
or your packages: it builds your `Dockerfile`, then starts containers from
the image, as many as your plan allows, on whatever machine is free. If it
works in the image on your computer, it works there.

## A production image

The `Dockerfile` in *Containers with Docker* worked. A **production** image
has a few more jobs: it's small (it's uploaded and started often), it runs
nothing as root, it listens where the host tells it to, it stops cleanly, and
it can tell Docker whether it's healthy. Here's the whole file; the sections
below explain each part.

```dockerfile
# Stage 1: install the dependencies, with uv
FROM python:3.12.16-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=0
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

# Stage 2: what runs. Python, the installed packages and the code, nothing else
FROM python:3.12.16-slim
RUN useradd --create-home --uid 10001 app
WORKDIR /app
COPY --from=build /app/.venv /app/.venv
COPY app.py assistant.py store.py ./
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
USER app
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
  CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/health' % os.environ.get('PORT', '10000'), timeout=4)"
CMD ["sh", "-c", "exec uvicorn app:app --host 0.0.0.0 --port ${PORT:-10000}"]
```

### Two stages

A Dockerfile can have several `FROM` lines. Each starts a **stage**, and only
the **last** one becomes the image. The first stage here, called `build`,
installs the packages with uv: it needs uv itself, its downloads and its
cache. The second starts again from a clean Python, and copies only what
running needs: the installed packages (`/app/.venv`) and your three `.py`
files. uv and everything it downloaded stay behind in the build stage.

- `COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /bin/uv` copies the `uv`
  program out of uv's own image, pinned to a version. That's uv's own
  recommendation, in its
  [Docker guide](https://docs.astral.sh/uv/guides/integration/docker/).
- `uv sync --locked --no-dev --no-install-project` installs exactly the
  versions in `uv.lock` (`--locked` stops with an error if the lock is out of
  date, instead of quietly changing it), without development tools, and
  without the service itself (it isn't a package to install: it's three
  files).
- The `ENV` line: `UV_COMPILE_BYTECODE=1` compiles the packages once, at
  build time, so each container starts faster; `UV_LINK_MODE=copy` copies
  files instead of linking them (the cache is gone in the last stage);
  `UV_PYTHON_DOWNLOADS=0` uses the image's Python instead of downloading one.
- `COPY pyproject.toml uv.lock ./` comes **before** the code, on purpose.
  Docker reuses a layer when nothing it depends on changed, so a change to
  `app.py` rebuilds only the last few layers, not the install.

### Small and slim

`python:3.12.16-slim` is Debian with Python and little else: no compiler, no
`curl`. The full `python:3.12.16` image is about 400 MB bigger, for tools a
running service never uses. The version is pinned to the patch: without it,
two builds a month apart could get different Pythons.

The bigger saving is what **isn't** installed. The course itself uses
PyTorch and sentence-transformers, for the fake model's vectors. The service
doesn't: in production, the vectors come from Gemini, over HTTP. So the
image's packages are only these five, and what they need:

| Package | Why the service needs it |
|---|---|
| `fastapi` | The API: routes, request bodies, errors. |
| `uvicorn` | The web server that runs it. |
| `httpx` | The assistant's calls to the model. |
| `psycopg[binary]` | Postgres. `[binary]` brings its own copy of the `libpq` library, which the slim image doesn't have. |
| `python-dotenv` | `.env` files when it runs on your computer. On Render the settings come from the environment, and it finds nothing to load. |

You may expect `pgvector`, the Python package from *Vector databases*. This
service doesn't need it: it never reads a vector back, and it hands Postgres
a list of numbers with `::vector` (see *A list is not a vector*). One package
fewer, and no numpy.

On this course's test machine (an Apple silicon Mac, Docker in a 2-CPU, 8 GB
virtual machine, December 2026), the `linux/amd64` image was **223 MB** in
`docker images`, 54 MB compressed, and the same Mac's own `arm64` build was
251 MB. The installed packages are 33 MB of it; the rest is Debian and
Python. PyTorch alone would add several hundred megabytes, for code the
service never runs, and Render's free service has 512 MB of memory. The
workflow in Task 4 fails the build if the image grows past **300 MB**: a
**size budget** catches a heavy package the day it sneaks in.

### Not as root

Inside a container, programs run as **root** unless you say otherwise. If
someone finds a hole in your service, root inside the container makes
everything they try next easier. So the last stage makes an ordinary user,
`app`, with a fixed user id (10001), and switches to it with `USER app`
before the `CMD`. Your service needs nothing root can do: it reads its files
and opens a port above 1024.

### The port Render gives you

A host decides which port your server listens on, and tells it in the `PORT`
variable. On Render it's **10000** unless you change it
([Render's docs](https://render.com/docs/environment-variables)). So the
server listens on `${PORT:-10000}`: the value of `PORT`, or 10000 when it
isn't set (on your computer, with `docker run`).

Two details make that work:

- **`--host 0.0.0.0`**. uvicorn listens on `127.0.0.1` unless told otherwise,
  and inside a container that's the container itself: traffic from outside,
  Render's included, never gets in. `0.0.0.0` means "every network the
  container has".
- **A shell**. `${PORT:-10000}` is shell syntax. A `CMD` in JSON form
  (`CMD ["uvicorn", ...]`) runs no shell, so uvicorn would get the text
  `${PORT:-10000}` instead of a number. `CMD ["sh", "-c", "..."]` runs one.

### Stopping cleanly

When Render replaces an old container with a new one, it sends the old one a
signal to stop, waits a little, and then kills it. A server that gets the
signal finishes the requests it's working on and exits: a **graceful
shutdown**. But with `sh -c`, the program that gets the signal is the shell,
and `sh` doesn't pass it on. `exec uvicorn ...` makes uvicorn **replace** the
shell, so it gets the signal itself. On the test machine, `docker stop` took
0.3 seconds with `exec`; without it, Docker waits its full 10 seconds and
kills the server mid-request.

### A health check in the image

`HEALTHCHECK` tells Docker how to ask the container whether it's healthy.
Here, every 30 seconds, it opens `/health` with a few lines of Python (the
slim image has no `curl` or `wget`), and gives up on it after 5 seconds; for
the first 10 seconds a failure doesn't count, while the server starts. Docker
then shows the container as `healthy` or `unhealthy` in `docker ps`, and
Compose can wait for it. The defaults are in
[Docker's reference](https://docs.docker.com/reference/dockerfile/#healthcheck):
30 seconds between checks, 30 seconds to answer, 3 failures in a row before
it's unhealthy.

Render doesn't read `HEALTHCHECK`: it asks the path you give it in
`render.yaml` instead (Task 3). Both ask the same `/health`.

### What stays out: .dockerignore

`docker build work/llm-deployment` sends the whole folder to Docker first: the
**build context**. Your `.env` is in that folder, and so is anything else you
leave there. `.dockerignore` lists what's never sent, so no `COPY` can put it
in the image, even by mistake:

```text
.env
.env.*
.git
.venv
__pycache__/
deploy_run.json
```

`.env` holds your keys; `.git` can hold old versions of everything; `.venv`
is a virtual environment for your computer's system, not the image's; and
`deploy_run.json` is a record for the course, not for the service. Render
reads the same file ([Render's Docker docs](https://render.com/docs/docker)).

### Building for linux/amd64

Render's machines are `linux/amd64` (Intel and AMD processors). If you build
on an Apple silicon Mac, `docker build` makes an `arm64` image by default,
and an `arm64` image started on Render's machines fails with `exec format
error`. Render builds your `Dockerfile` itself, on its own machines, so its
images are always right. To try the exact image on a Mac, ask for the other
platform:

```bash
docker build --platform linux/amd64 -t course-assistant work/llm-deployment
```

Docker emulates the other processor for that build, so it's slower: it took
48 seconds on the test machine.

## The service's own project

The course folder's `pyproject.toml` lists everything the course needs:
pytest, PyTorch, the course tool itself. The service needs five packages. So
it gets a `pyproject.toml` of its own, in `work/llm-deployment/`:

```toml
[project]
name = "course-assistant"
version = "1.0.0"
description = "The course assistant's API, as a service"
requires-python = ">=3.12"
dependencies = [
    "fastapi>=0.168.3",
    "uvicorn>=0.58.0",
    "httpx>=0.29.0",
    "psycopg[binary]>=3.3.10",
    "python-dotenv>=1.2.4",
]
```

and a lock file made from it, in that folder:

```bash
cd work/llm-deployment
uv lock
cd ../..
```

```
Resolved 22 packages in 3.61s
```

If uv first prints `Using CPython 3.14.2` (or another version), that's just
the Python it found to work with. The lock is for any Python the
`requires-python` line allows, and the image uses 3.12.

`uv.lock` pins every package the five need, down to the version and the hash,
for every system: the image installs exactly what you tested. Commit both
files. Run `uv lock` again each time you change the dependencies; the
image's `--locked` refuses a lock that doesn't match.

You still run the service on your computer with the course's environment
(`uv run uvicorn ...` from the course folder), which has all five packages
too. The service's own `pyproject.toml` is only for the image.

## Configuration from the environment

Nothing about where the service runs is written in its code. The database
address, the model, the keys: all come from **environment variables**, which
the host sets. On your computer they come from `.env`; in Compose from
`compose.yaml`; on Render from the service's settings. The same image runs in
all three. That's the third rule of the
[Twelve-Factor App](https://12factor.net/config): "store config in the
environment".

The service reads:

| Variable | What it is |
|---|---|
| `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`, `LLM_EMBED_MODEL` | The model, as in every LLM module. |
| `LLM_EMBED_DIMENSIONS` | How many numbers each vector holds (384 on the fake, 768 deployed). |
| `ASSISTANT_MIN_SCORE` | The similarity under which it says "I don't know". |
| `DATABASE_URL` | Where Postgres is. |
| `ASSISTANT_API_KEYS` | The keys it accepts, comma-separated. |
| `PORT` | Where it listens (set by the host). |
| `RENDER_GIT_COMMIT` | Set by Render: the commit it deployed (Task 3). |

### Secrets

Three of those are **secrets**: `LLM_API_KEY`, `DATABASE_URL` (it holds the
database's password) and `ASSISTANT_API_KEYS`. A secret is never written in
anything you commit, and never in the image:

- not in the `Dockerfile` (`ENV LLM_API_KEY=...` is in the image, for anyone
  who pulls it);
- not in `compose.yaml` or `render.yaml` (they're committed);
- not in the logs: `app.py` logs the method, path, status and time of each
  request, never its headers.

A service on the internet without a key is a model anyone can spend for you:
OWASP's Top 10 for LLM Applications (2026 edition) calls that
**LLM06 Unbounded Consumption**. Your service refuses any `/ask` without one
of its keys, with `401`.

That's the only guard it has. `app.py` has **no rate limit and no spend
cap**: anyone holding a key can ask as often as they like, and each question
is an embedding request and a model call on your Gemini quota. What keeps
that small here is that you hold the only keys, and Gemini's free tier stops
at its own limits (a `429`) instead of billing you. Before you give a key to
anyone else, add the per-key rate limit and quota from *Serving with FastAPI*
(*Rate limits and quotas*), and set a budget alert at your provider.

In *Evals 2: judges and regression gates*, the workflow used **no secrets**
at all, on purpose: the fake model needs no key. This module changes that
rule, deliberately, for one job only: deploying needs Render's deploy hook
and your service's key, so they go in GitHub's secret store (see *Secrets on
GitHub*). The tests still run on the fake, with no secret.

## The full stack in Compose

On Render, the service and the database run on different machines, from
different companies. On your computer, Compose starts both, with one
command. Here's `work/llm-deployment/compose.yaml`:

```yaml
services:
  api:
    build: .
    ports:
      - "127.0.0.1:8000:10000"
    env_file:
      - path: ../../.env
        required: false
    environment:
      DATABASE_URL: postgresql://postgres:${POSTGRES_PASSWORD}@db:5432/postgres
      LLM_EMBED_DIMENSIONS: "768"
      ASSISTANT_API_KEYS: ${ASSISTANT_API_KEYS}
    depends_on:
      db:
        condition: service_healthy

  db:
    image: pgvector/pgvector:pg17
    environment:
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
    ports:
      - "127.0.0.1:${DB_PORT}:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD", "pg_isready", "-h", "localhost", "-U", "postgres"]
      interval: 2s
      timeout: 5s
      retries: 15

volumes:
  pgdata:
```

- **`db`** is the database from *Vector databases*: the pinned
  `pgvector/pgvector:pg17` image, the password from `.env`, the port on
  `127.0.0.1` only, a named volume for the data, and a health check that asks
  Postgres itself (`pg_isready`).
- **`api`** is your image: `build: .` builds the `Dockerfile` next to
  `compose.yaml`. `127.0.0.1:8000:10000` publishes the container's port 10000
  as port 8000 on your computer.
- **`depends_on: db: condition: service_healthy`** starts `api` only once
  `db`'s health check passes. Without the `condition`, Compose only waits for
  `db`'s container to **start**, and Postgres takes a few seconds more to
  accept connections.

Compose fills in each `${...}` from `work/llm-deployment/.env`, next to
`compose.yaml`.

### Inside a container, localhost is the container

On your computer, `DATABASE_URL` says `127.0.0.1:5433`. Inside the `api`
container, `127.0.0.1` is the container itself, where no Postgres runs. In
Compose, each service reaches another by its **name**, on the other's own
port: `@db:5432`. `DB_PORT` (5433) is only the port on your computer. So the
`environment:` block gives `api` a `DATABASE_URL` of its own, which wins over
anything else.

### Which model the container talks to

The fake model runs on your computer, on `127.0.0.1:8100`, and only answers
there: a container can't reach it. So in Compose, `api` uses your **real**
provider: `env_file` hands it the `.env` at the top of the course folder
(`required: false`: Compose starts without it, and the service then stops
with a message saying what's missing). `env_file` with `path:` and
`required:` needs Docker Compose 2.24.0 or later
([Compose's reference](https://docs.docker.com/reference/compose-file/services/#env_file));
`docker compose version` shows yours.

The service embeds questions at `LLM_EMBED_DIMENSIONS` = 768, so the table it
reads must hold vectors of 768 numbers made by the same model. Task 2 shows
the order: index with `index.py --real` (Gemini, 768) before you start `api`.

In the GitHub workflow (Task 4) it's different: there, the container runs
with `--network host`, sharing the runner's network, so it does reach the
fake. That only works on Linux, which is why you don't do it on a Mac.

## pgvector, sized by configuration

`store.py` keeps the chunks in Postgres, as *Vector databases* did, with one
change: the size of a vector isn't written in the code. The fake's vectors
have 384 numbers; the ones you deploy with have 768. So `create_table` gets
the size as a parameter, and puts it in the SQL:

```python
def create_table(conn, dimensions):
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    conn.execute(f"""
        CREATE TABLE IF NOT EXISTS chunks (
            id        text PRIMARY KEY,
            lesson    text NOT NULL,
            title     text NOT NULL,
            track     text NOT NULL,
            text      text NOT NULL,
            embedding vector({int(dimensions)}) NOT NULL
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS chunks_embedding_idx "
                 "ON chunks USING hnsw (embedding vector_cosine_ops)")
```

The last line makes an **HNSW** index, which finds the nearest vectors
without comparing the question with every row; `vector_cosine_ops` builds it
for `<=>`, the distance the search ranks by.

A `%s` placeholder can't do that: placeholders are for **values**, and
`vector(384)` is part of the table's shape. So it's an f-string, with
`int(...)` around the number, so only a number can ever land in the SQL.

The search is the same SQL as before: rank by cosine distance, `<=>`, and
turn the distance into a similarity with `1 - distance`. Postgres does the
ranking, and sends back only the `k` best rows:

```sql
SELECT id, lesson, title, track, text, 1 - (embedding <=> %(v)s::vector) AS score
FROM chunks ORDER BY embedding <=> %(v)s::vector LIMIT %(k)s
```

### Why 768 numbers

Gemini's `gemini-embedding-001` gives 3072 numbers per text by default. An
HNSW index on a `vector` column works up to **2000** dimensions (pgvector's
[README](https://github.com/pgvector/pgvector)), so a 3072-number column
can't have one. Gemini can shorten its vectors: ask for `dimensions: 768`
and it sends 768 (Google's
[embeddings guide](https://ai.google.dev/gemini-api/docs/embeddings)
recommends 768, 1536 or 3072). The assistant sends `dimensions` when
`LLM_EMBED_DIMENSIONS` is set. Shortened vectors aren't normalised, which is
why the search uses cosine distance, not the inner product.

To be honest about the size of this: 256 chunks is tiny. Postgres compares a
question with 256 vectors faster than you can blink, with no index at all;
an index starts to matter at tens of thousands of rows. You make one anyway
because the table will grow, and because the 2000 limit is a wall you'd
rather meet now.

### A list is not a vector

`assistant.embed` gives back a plain Python list of numbers. psycopg sends a
list to Postgres as an **array** (`double precision[]`), and `<=>` only
works between two vectors:

```
psycopg.errors.UndefinedFunction: operator does not exist: vector <=> double precision[]
```

`%(v)s::vector` turns the array into a vector inside the SQL. Inserting needs
no cast: Postgres converts a value to the column's type when it stores it.
(In *Vector databases*, `register_vector` taught psycopg about vectors
instead; this service skips that package.)

### Loading once: idempotent

`index.py` embeds every chunk and stores it. On a free tier each embedding is
quota, so it must never pay twice: run it again and it adds only the chunks
that are missing. An operation you can repeat without changing the result
is **idempotent**. Three things make `index` idempotent:

- `CREATE EXTENSION IF NOT EXISTS`, `CREATE TABLE IF NOT EXISTS`,
  `CREATE INDEX IF NOT EXISTS`: the second time, there's nothing to create.
- It reads the ids already in the table (`SELECT id FROM chunks`), and embeds
  only the chunks whose id isn't there.
- `INSERT ... ON CONFLICT (id) DO NOTHING`: a chunk already there is left as
  it is, instead of failing on the primary key.

On the test machine, with the fake: the first run took 11.8 seconds, the
second 0.2.

```
Added 256 chunks to 127.0.0.1 with course-embed (384 numbers each): 256 in the table, 11.8 s.
Added 0 chunks to 127.0.0.1 with course-embed (384 numbers each): 256 in the table, 0.2 s.
```

## Health checks that let the database sleep

`/health` answers `{"status": "ok", "version": ...}` and does **nothing
else**: it never touches the database. That's on purpose. Render asks
`/health` every few seconds, for as long as the service runs. Neon's free
database sleeps after 5 minutes without a query, and its free hours count
only while it's awake. A `/health` that ran `SELECT 1` would keep it awake
around the clock, and spend the month's hours in days.

The price: `/health` can say "ok" while the database is down. Your smoke test
covers that, with a real `/ask`.

## Managed Postgres: Neon

Render's free plan gives no disk that survives a restart, and its free
Postgres is deleted after 30 days. **Neon** runs Postgres for you,
**serverless**: the database's compute starts when a connection comes, and
**scales to zero** (stops) after 5 minutes without one. The first query
after that waits for it to wake, usually under a second
([Neon's docs](https://neon.com/docs/introduction/scale-to-zero)).

Neon's free plan, from its [plans page](https://neon.com/docs/introduction/plans)
(December 2026): no card, 100 projects, **1 GB** of storage per project, 100
**compute-unit hours** per project a month (a compute unit, CU, is about 4 GB
of memory with its share of CPU; the smallest compute, 0.25 CU, awake for an
hour uses 0.25 CU-hours, so 100 keep it awake for 400 hours), 5 GB of data
out, and scale-to-zero after 5 minutes, which can't be turned off. When the
hours run out, the compute stops until next month, and connections fail with
`SQLSTATE 53000`. Your table is under 2 MB.

pgvector is there: `CREATE EXTENSION IF NOT EXISTS vector` turns it on, as on
your computer ([Neon's pgvector page](https://neon.com/docs/extensions/pgvector)).

Neon gives two addresses for each database (**Connect** on the project's
dashboard):

- **Pooled**: the host has `-pooler` in its name. Connections go through
  PgBouncer, which shares a few real connections among many. Use it for the
  service: it opens a connection per question.
- **Direct**: no `-pooler`. Use it for `index.py`, which creates the
  extension and the table: Neon recommends direct connections for changing
  the schema ([connection pooling](https://neon.com/docs/connect/connection-pooling)).

Both end in `?sslmode=require&channel_binding=require`: the connection is
encrypted, which a database on the internet must be.

## Render's free tier

Render runs your image as a **web service**. The free plan, from
[Render's docs](https://render.com/docs/free) (December 2026):

- 512 MB of memory and 0.1 of a CPU.
- It **spins down** after 15 minutes without a request. The next request
  wakes it, which takes about a minute: a **cold start**. Your smoke test
  waits for it (see *Waiting out a cold start*).
- 750 free instance hours a month, for all your free services together. One
  service awake all month uses about 744. When they run out, Render suspends
  your free services until next month.
- No persistent disk: files the service writes vanish at each deploy or
  restart. That's why the chunks live in Neon.

![Far out at sea on a starry night the striped lighthouse is asleep, its great lamp dark and only its lowest window just lit, while the explorer waits in a rowboat at the jetty with a lantern raised, watching the unlit teal lantern over the door; beside it an owl sleeps among the books of a little book house: a free service sleeps when nobody calls, and the first caller waits while it wakes; on the next rock the database sleeps too.](images/asleep-until-someone-calls.webp)

### Blueprints: infrastructure as code

You could click your service together in Render's dashboard. A **Blueprint**
writes it down instead, in `render.yaml`, committed next to your code: what
runs, from where, on which plan, with which settings. That's
**infrastructure as code**: the setup is reviewed, versioned and repeatable
like code. Here's `work/llm-deployment/render.yaml`:

```yaml
services:
  - type: web
    name: course-assistant
    runtime: docker
    plan: free
    rootDir: work/llm-deployment
    healthCheckPath: /health
    autoDeployTrigger: "off"
    envVars:
      - key: LLM_BASE_URL
        value: https://generativelanguage.googleapis.com/v1beta/openai/
      - key: LLM_MODEL
        value: gemini-3.5-flash-lite
      - key: LLM_EMBED_MODEL
        value: gemini-embedding-001
      - key: LLM_EMBED_DIMENSIONS
        value: "768"
      - key: ASSISTANT_MIN_SCORE
        sync: false
      - key: LLM_API_KEY
        sync: false
      - key: DATABASE_URL
        sync: false
      - key: ASSISTANT_API_KEYS
        sync: false
```

The fields are in [Render's Blueprint reference](https://render.com/docs/blueprint-spec):

- **`runtime: docker`**: build the `Dockerfile`.
- **`plan: free`**: without it, a new service gets a paid plan.
- **`rootDir: work/llm-deployment`**: build there. Render's build sees only
  this folder, and a push that changes nothing in it doesn't need a deploy.
- **`healthCheckPath: /health`**: Render sends traffic to a new deploy only
  once `/health` answers `2xx` or `3xx` within 5 seconds, so a broken deploy
  never replaces a working one. A running service that fails it for 15
  seconds stops getting traffic, and is restarted after 60
  ([health checks](https://render.com/docs/health-checks)).
- **`autoDeployTrigger: "off"`**: Render doesn't deploy on every push by
  itself. Your workflow decides, once the tests pass (Task 4). The quotes
  matter: in YAML, a bare `off` can be read as `false`.
- **`envVars`**: settings that aren't secret have a `value`. The secrets, and
  `ASSISTANT_MIN_SCORE`, have **`sync: false`** and no value: when you create
  the Blueprint, Render asks you for each, and keeps it in its own store,
  never in Git. It asks only that first time; to change one later, use the
  service's **Environment** page.

The service's settings are passed to the build too, as **build arguments**.
A `Dockerfile` reads one only if it declares it with an `ARG NAME` line, and
a declared one can end up in the image's layers. Yours declares no `ARG`, so
none of them does.

### Which commit is running

Render sets **`RENDER_GIT_COMMIT`** in the service's environment: the commit
it deployed. In Task 3, `version()` in `app.py` reports it on `/health`:

```python
return os.environ.get("APP_VERSION") or os.environ.get("RENDER_GIT_COMMIT") or "dev"
```

`APP_VERSION` first, so you can set one by hand; `dev` on your computer. Now
"which code is live?" has an answer anyone can read, and your workflow can
wait until it's the commit it just pushed.

## CI/CD

**CI** (continuous integration), from *Tags, releases and CI*: every push is
tested. **CD** (continuous deployment): every push that passes is deployed,
by the pipeline, not by hand. Your workflow does both, in two **jobs**:

1. **`test`**: build the image, start the database and the fake model, index,
   start the service **from the image**, and run your smoke test against it.
   It runs on the fake, so it's free, needs no secret, and fails only when
   your code is wrong.
2. **`deploy`**, with **`needs: test`**: it runs only if `test` passed. It asks
   Render to deploy this commit, waits until `/health` reports it, and runs
   your smoke test against the live service.

Without `needs`, GitHub starts jobs at the same time, and a broken commit
would be deployed while its tests were still running.

### Secrets on GitHub

The deploy job needs two secrets: Render's **deploy hook** URL and one of
your service's keys. They go in your repository's **secrets**: on GitHub,
your repository's **Settings → Secrets and variables → Actions → New
repository secret**, with the name and the value.

On your own computer, the GitHub CLI can do it too, and asks for the value
without showing it:

```bash
gh secret set RENDER_DEPLOY_HOOK_URL
gh secret set ASSISTANT_API_KEY
```

In a Codespace that fails with `HTTP 403: Resource not accessible by
integration`: the Codespace's own token may push code, but not set secrets.
Use the web form.

A workflow reads one as `${{ secrets.NAME }}`; GitHub hides its value in the
logs. Put it in a step's `env:` and use the variable in the command, as the
workflow below does, so the value never becomes part of the script's text.

The workflow never gets `LLM_API_KEY` or `DATABASE_URL`: those live only in
Render's environment, where the service runs. The fewer places a secret is
kept, the fewer places it can leak from.

### The deploy hook

A **deploy hook** is a secret URL, from your service's **Settings → Deploy
Hook** on Render. A `POST` to it starts a deploy. Add `&ref=<commit>` to
deploy a given commit ([Render's docs](https://render.com/docs/deploy-hooks)).
Anyone who has the URL can deploy your service, so it's a secret. If it
leaks, **Regenerate** it on the same page, and update the GitHub secret.

Render can also deploy by itself when checks pass (`autoDeployTrigger:
checksPass`). It isn't used here, because it waits for **every** check on the
commit, the course's own check workflow included, and that one fails until
`deploy_run.json` exists, which needs a deploy first.

### Pinning actions

`uses: actions/checkout@v7` runs someone else's code in your workflow, with
your secrets nearby. `@v7` is a **tag**, which its owner can move to new
code. A full commit SHA (`@08c6903cd8c0fde910a37f88322edcfb5dd907a8`) can't
be moved, which is why GitHub calls it the safest
([security hardening](https://docs.github.com/en/actions/security-for-github-actions/security-guides/security-hardening-for-github-actions)).
A branch (`@main`) is the riskiest: it changes with every push. This course
pins to a major version, from publishers you can trust (GitHub, Astral);
pin to a SHA for anyone else's.

`permissions: contents: read` gives the workflow's own token the least it
needs: reading your code.

### The workflow

`.github/workflows/deploy.yml`, at the top of your repository:

```yaml
name: Deploy

on:
  push:
    branches: [main]
    paths:
      - "work/llm-deployment/**"
      - "!work/llm-deployment/deploy_run.json"
      - ".github/workflows/deploy.yml"
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: deploy
  cancel-in-progress: true

env:
  HF_HOME: ~/.cache/huggingface

jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    env:
      LLM_BASE_URL: http://127.0.0.1:8100/v1
      LLM_API_KEY: course-test-key
      LLM_MODEL: course-model
      LLM_EMBED_MODEL: course-embed
      LLM_EMBED_DIMENSIONS: "384"
      POSTGRES_PASSWORD: ci-only-password
      DB_PORT: "5433"
      DATABASE_URL: postgresql://postgres:ci-only-password@127.0.0.1:5433/postgres
      ASSISTANT_API_KEYS: ci-only-key
      ASSISTANT_API_KEY: ci-only-key
    steps:
      - uses: actions/checkout@v7

      - uses: astral-sh/setup-uv@v7
        with:
          enable-cache: true
          python-version: "3.12"

      - name: Install, with the fake model's embedding model
        run: uv sync --frozen --group retrieval
        env:
          UV_HTTP_TIMEOUT: "300"

      - name: Restore the embedding model
        uses: actions/cache@v6
        with:
          path: ${{ env.HF_HOME }}
          key: course-models-llm-deployment

      - name: Download the embedding model (if it wasn't restored)
        run: uv run --no-sync course models llm-deployment

      - name: Build the image
        run: docker build -t course-assistant work/llm-deployment

      - name: Keep the image under its size budget
        run: |
          size=$(docker image inspect course-assistant --format '{{.Size}}')
          echo "The image is $((size / 1000000)) MB; the budget is 300 MB"
          test "$size" -lt 300000000

      - name: Start the database
        run: docker compose up -d --wait db
        working-directory: work/llm-deployment

      - name: Start the fake model
        run: uv run --no-sync course fake-llm llm-deployment --background

      - name: Index the lessons
        run: uv run --no-sync python work/llm-deployment/index.py

      - name: Start the service, from the image
        run: >-
          docker run -d --name api --network host -e PORT=8000
          -e DATABASE_URL -e LLM_BASE_URL -e LLM_API_KEY -e LLM_MODEL
          -e LLM_EMBED_MODEL -e LLM_EMBED_DIMENSIONS -e ASSISTANT_API_KEYS
          course-assistant

      - name: Smoke test
        run: uv run --no-sync python work/llm-deployment/smoke.py http://127.0.0.1:8000

      - name: The service's logs
        if: always()
        run: docker logs api || true

  deploy:
    needs: test
    runs-on: ubuntu-latest
    timeout-minutes: 15
    env:
      SERVICE_URL: https://<your service>.onrender.com
    steps:
      - uses: actions/checkout@v7

      - uses: astral-sh/setup-uv@v7
        with:
          enable-cache: true
          python-version: "3.12"

      - name: Install
        run: uv sync --frozen

      - name: Ask Render to deploy this commit
        run: curl -fsS -X POST "${RENDER_DEPLOY_HOOK_URL}&ref=${GITHUB_SHA}" > /dev/null
        env:
          RENDER_DEPLOY_HOOK_URL: ${{ secrets.RENDER_DEPLOY_HOOK_URL }}

      - name: Wait until Render serves this commit
        run: |
          for attempt in $(seq 60); do
            version=$(curl -s --max-time 60 "$SERVICE_URL/health" | python3 -c 'import json, sys; print(json.load(sys.stdin).get("version", ""))' 2>/dev/null || true)
            if [ "$version" = "$GITHUB_SHA" ]; then echo "Render serves $version"; exit 0; fi
            echo "Not yet (version: ${version:-no answer}). Trying again in 10 s."
            sleep 10
          done
          echo "Render didn't serve $GITHUB_SHA in time: read the deploy's logs on Render."
          exit 1

      - name: Smoke test
        run: uv run --no-sync python work/llm-deployment/smoke.py "$SERVICE_URL"
        env:
          ASSISTANT_API_KEY: ${{ secrets.ASSISTANT_API_KEY }}
```

Read it from the top:

- **`on`**: a push to `main` that changes the service or the workflow, but not
  when the only change is `deploy_run.json` (the `!` line); and
  `workflow_dispatch`, a **Run workflow** button in the Actions tab.
- **`concurrency`**: a new push cancels a deploy still running for an older
  one.
- **`test`**: the fake model's settings, and a database password that only
  exists on this runner. It builds the image and checks the **size budget**:
  `docker image inspect` gives the size in bytes, and `test` fails the step
  if it isn't under 300,000,000. Then it starts `db` only (`docker compose up
  -d --wait db`), the fake model, `index.py`, and the service **from the
  image** with `--network host`, so it reaches both. Each `-e NAME` with no
  `=value` hands the container that variable from the job's `env:`. The last
  step prints the service's logs, even when an earlier one failed
  (`if: always()`).
- **`deploy`**: `SERVICE_URL` is your service's address: replace
  `<your service>` with your service's name, from the Render dashboard (it
  isn't a secret; the check refuses the placeholder). It POSTs the hook with
  this commit (`$GITHUB_SHA`), then asks `/health` every 10 seconds, up to 60
  times (10 minutes or more), until its `version` is this commit. A deploy on
  the free plan takes a few minutes: build, start, health check. Then the smoke
  test, with the key from the secrets.

## Smoke tests and evals

A **smoke test** is a handful of quick requests that prove a deployed service
is alive and wired up: it answers, it refuses strangers, it reaches the
database and the model. It isn't a test of quality. Yours, `smoke.py`, checks
three things and records each request:

1. `GET /health` answers `200` with `{"status": "ok"}`.
2. `POST /ask` **without** a key is refused with `401`.
3. `POST /ask` **with** the key answers `200`, with at least one citation:
   that one request uses the database, the embeddings and the model.

When all three pass, it writes `deploy_run.json`: the address, the time, the
version, and every request with its status and timing (never the key).
That's what the course checks in Task 5.

**Evals** test **quality**, as in *Evals 1: test sets and metrics*: many
questions, scored. They're slower, and on a real model each question costs
quota. Task 6 adds a few to the smoke test, run after each deploy: five
questions, each with the lesson its answer should cite. That catches the
mistake a smoke test can't: a service that answers, but from the wrong
chunks (an index built with another model, a threshold set too high).

### Waiting out a cold start

A sleeping free service takes about a minute to wake. Meanwhile Render may
answer with an error, or not at all. `wait_until_up` keeps asking `/health`
until it gets `200`, pausing between tries: 2 seconds, then 4, 8, and then 15
each time (**exponential backoff**, capped). Short pauses first, because the
service is often awake already; longer ones later, so a slow wake isn't
hammered with requests. After 180 seconds it gives up, with an error that
says the last answer it got.

## When something goes wrong

- **The deploy failed.** Render's dashboard shows each deploy with its build
  and start logs. A failed build or a failed health check never replaces the
  running version: the old one keeps serving.
- **The service misbehaves.** The service's **Logs** page shows the JSON
  line `app.py` prints for each request, with its `request_id`, which is
  also in the `x-request-id` header of the response. That's the same idea as
  *Observability and tracing*: find one request, then follow it.
- **A bad version is live.** A failed smoke test or eval run in the
  `deploy` job turns it red, but doesn't undo anything: the new version is
  already serving. Three steps, in this order:
  1. **Stop the pipeline.** On GitHub, **Actions → Deploy → ⋯ → Disable
     workflow** (or `gh workflow disable deploy.yml`). Render's rollback
     turns off **automatic** deploys, but yours were off already: your
     workflow deploys through the hook, and the hook still works. Until you
     disable the workflow, the next push, or a **Re-run** of the bad run,
     deploys the bad code again.
  2. **Roll back.** On the service's **Deploys** page, find an earlier
     deploy that worked and press its **Rollback** button, then confirm. It
     serves that build again without rebuilding
     ([Render's rollbacks](https://render.com/docs/rollbacks)). On the free
     plan a build is kept for 7 days, so an older one can't be rolled back to.
  3. **Fix, then turn it back on.** Fix the code (or `git revert` the bad
     commit) and push. Re-enable the workflow (**Enable workflow**, or `gh
     workflow enable deploy.yml`), then **Run workflow** on `main`: it tests
     and deploys the fix. The `autoDeployTrigger: "off"` in your Blueprint
     stays as it is.

## When you outgrow free

The free tier is for learning and demos. What you'd hit first, and what it
costs (each provider's pricing page, December 2026):

- **Cold starts.** A paid Render instance never sleeps. The smallest,
  512 MB and half a CPU, is $7 a month; 2 GB and one CPU is $25
  ([pricing](https://render.com/pricing)).
- **Neon's hours.** The Launch plan bills $0.106 per compute-unit hour and
  $0.35 per GB-month of storage ([plans](https://neon.com/docs/introduction/plans)).
- **The model.** Gemini's free tier limits requests per minute and per day
  ([rate limits](https://ai.google.dev/gemini-api/docs/rate-limits)); a
  `429` means you hit one. *Reliability, latency and cost* covers retries,
  caching and budgets.

## Cleaning up

When Task 5 has passed, the course only reads the `deploy_run.json` you
committed: the service doesn't need to stay up. A free service costs nothing
while it sleeps, so keeping it is fine. If you'd rather not:

1. On Render, open the service, **Settings → Delete Web Service** (this also
   ends its deploy hook).
2. On GitHub, **Actions → Deploy → ⋯ → Disable workflow**, so pushes stop
   trying to deploy. Don't delete `deploy.yml`: Task 4 checks it.
3. On Neon, the database sleeps for free; delete the project if you won't
   use it again.
4. Delete the GitHub secrets, and the Gemini key if you made one only for
   this.

## The code you're given

The starter in `work/llm-deployment/` has:

- `assistant.py`: the course assistant, the same file in every production
  module. You don't change it.
- `app.py`: the API, compact: `/health`, `/ask` with a bearer key (compared
  with `secrets.compare_digest`, so a wrong key takes as long to refuse as a
  right one takes to accept), one JSON log line per request, and errors
  mapped to safe messages (`502` when the model fails, `503` when the
  database does). You change one line, in Task 3.
- `store.py`: `database_url()`, `connect(url)` and `stored_dimensions(conn)`
  are given. You write `create_table`, `add_chunks` and `search`.
- `index.py`: you write `index`. Its `main` is given: with `--real` it takes
  your real provider from the top `.env`, asks for the vectors at 768
  numbers, and asks for the database's URL without showing it (so the
  password never lands in your terminal's history). If the table holds
  vectors of another size, it drops it and starts again.
- `smoke.py`: the `Service` class (it makes each request and records it), and
  `main`. You write `wait_until_up`, `check_refused`, `check_answer` and, in
  Task 6, `run_evals`.
- `.env.example`: see *Your .env file*.

You write `pyproject.toml`, `uv.lock`, `Dockerfile`, `.dockerignore`,
`compose.yaml` and `render.yaml` in that folder, and the workflow at the top
of the repository.

## Functions

The rules from *Your first Python functions* still hold. For this module:

- **Keep the `def` lines as the starter has them.** The checks call
  `create_table(conn, 256)`, `search(conn, vector, k=3)`,
  `wait_until_up(service)` with their own arguments.
- **Use the parameters, not fixed numbers.** `create_table` gets the size;
  `search` gets `k`; `wait_until_up` gets `wait`.
- **Functions take the connection, or the service, as a parameter.** The
  caller opens one and hands it over; the checks pass their own.
- **`return` gives a value back; `raise SmokeError(...)` says a check
  failed**, with a message saying what came back.

## Try your functions

Before you ask the course to check your work, try it yourself. Start your
database first (Task 2):

```bash
docker compose -f work/llm-deployment/compose.yaml up -d --wait db
```

After Task 2, index with the fake, then start the service on your computer:

```bash
uv run python work/llm-deployment/index.py
uv run uvicorn --app-dir work/llm-deployment app:app --port 8000
```

The first command prints the `Added 256 chunks ...` line from *Loading once:
idempotent*. The second keeps running: use a third terminal for the rest.
Ask it a question, with one of the keys from `ASSISTANT_API_KEYS` in your
`work/llm-deployment/.env`:

```bash
curl -s http://127.0.0.1:8000/ask -H "Authorization: Bearer change-me-too" \
  -H "Content-Type: application/json" -d '{"question": "How do I undo my last commit?"}'
```

The service reads its keys when it starts: after you change
`ASSISTANT_API_KEYS` (Task 3 adds one), stop it with Ctrl+C and start it
again. To try `store.py` on its own:

```bash
uv run python -i work/llm-deployment/store.py
```

```python
>>> import assistant
>>> conn = connect(database_url())
>>> stored_dimensions(conn)
384
>>> settings = assistant.load_settings()
>>> client = assistant.connect(settings)
>>> vector = assistant.embed(client, settings["embed_model"], ["How do I undo my last commit?"], 384)[0]
>>> [(row["id"], round(row["score"], 2)) for row in search(conn, vector, k=3)]
[('git-undo#8', 0.8), ('git-undo#9', 0.77), ('git-commits#6', 0.77)]
>>> exit()
```

After Task 5, with the service running, try `smoke.py` the same way:

```bash
uv run python -i work/llm-deployment/smoke.py
```

```python
>>> import os
>>> from dotenv import load_dotenv
>>> load_dotenv("work/llm-deployment/.env")
True
>>> service = Service("http://127.0.0.1:8000", os.environ["ASSISTANT_API_KEY"])
>>> check_refused(service)
{'status': 401, 'detail': 'Missing or invalid API key.'}
>>> check_answer(service)["citations"]
['git-undo#8', 'git-undo#9']
>>> exit()
```

and then the whole smoke test (add `--evals` after Task 6):

```bash
uv run python work/llm-deployment/smoke.py http://127.0.0.1:8000 --evals
```

```
GET /health: up after 0.0 s, version dev
POST /ask without a key: refused with 401
POST /ask with the key: 200, citing git-undo#8, git-undo#9
  pass  How do I undo my last commit?  (git-undo#8, git-undo#9)
  pass  What does a KeyError mean?  (python-errors#6)
  pass  How do I run one test file with pytest?  (python-testing#7)
  pass  How do I finish a merge after fixing a conflict?  (git-conflicts#24)
  pass  How do I loop over a dictionary's keys and values?  (python-dicts#4)
Evals: 5 of 5 passed (100%).
Every check passed. Saved work/llm-deployment/deploy_run.json.
```

A run that passes writes `deploy_run.json`. Once you've committed the one
from Render (Task 5), a local run replaces it: run the smoke test against
Render again before your next commit, or `git restore
work/llm-deployment/deploy_run.json`.

The prompt loads your file **once**, when it starts: after you edit and save
it, `exit()` and run the command again. Don't leave test lines at the bottom
of your files: the checks load the whole file.

## Reading an error

Read a traceback from the bottom up: the last line says **what** went wrong.

| Last line, or what you see | What it usually means |
|---|---|
| `psycopg.OperationalError: connection failed: ... Connection refused` | No database on that address. Locally: `docker compose -f work/llm-deployment/compose.yaml up -d --wait db`, and check `DB_PORT`. In the `api` container: its `DATABASE_URL` must say `@db:5432` (see *Inside a container, localhost is the container*). |
| `httpx.ConnectError: ... Connection refused` (or `/ask` answers `502` locally) | The fake model isn't running: start it (see *Start the fake model*). `Port 8100 is already in use` when you start it: check the first line of the other terminal names `llm-deployment`, or use `--port 8101` and change `.env` to match. |
| `psycopg.errors.UndefinedFunction: operator does not exist: vector <=> double precision[]` | A Python list where a vector belongs. Write `%(v)s::vector` in the SQL (see *A list is not a vector*). |
| `psycopg.errors.UndefinedObject: type "vector" does not exist` | The extension isn't there yet: `CREATE EXTENSION IF NOT EXISTS vector` first, in `create_table`. |
| `psycopg.errors.DataException: expected 768 dimensions, not 384` | The table was made for another model. `index.py` notices and makes it again; make sure the service's `LLM_EMBED_DIMENSIONS` matches the table. |
| `column cannot have more than 2000 dimensions for hnsw index` | `LLM_EMBED_DIMENSIONS` isn't set, so Gemini sent 3072 numbers. Set it to 768 (see *Why 768 numbers*). |
| `psycopg.errors.UniqueViolation: duplicate key value violates unique constraint "chunks_pkey"` | `add_chunks` needs `ON CONFLICT (id) DO NOTHING`. |
| `... password authentication failed for user "postgres"` | The password in `.env` isn't the database's. Postgres sets it only the first time it starts on an empty volume. Start again: `docker compose -f work/llm-deployment/compose.yaml down -v`, then `up -d --wait db`, then `index.py`. On Neon: copy the URL again from **Connect**. |
| `... SQLSTATE 53000` or `exceeded the compute time quota` (Neon) | Neon's free hours for the month are used up. Check that nothing queries the database all day (`/health` must not). |
| `exec format error` (in Render's logs, or `docker run`) | An `arm64` image on an `amd64` machine. Let Render build from your `Dockerfile`, or build with `--platform linux/amd64` (see *Building for linux/amd64*). |
| `error: The lockfile at uv.lock needs to be updated` (in `docker build`) | You changed `pyproject.toml`: run `uv lock` again in `work/llm-deployment/`, and commit both. |
| `No open ports detected` or the deploy times out (Render) | The server listens on the wrong host or port: `--host 0.0.0.0 --port ${PORT:-10000}`. |
| `401` from your service | No key, or not one of `ASSISTANT_API_KEYS`. On Render, check the service's **Environment** page, and that `ASSISTANT_API_KEY` (GitHub's secret, or your `.env`) is one of them. |
| `502` from your service, `{"error": "model", "status": 401, ...}` in its logs | Gemini refused the key: check `LLM_API_KEY` on Render. |
| `... "status": 402` in its logs | Your Gemini project has billing turned on but no credit. Make a key in a new project, on the free tier. |
| `... "status": 429` in its logs, or `(embeddings: 429, trying again in 30 s)` | Gemini's free-tier limit: 100 embedded texts a minute and 1,000 a day (each text counts, not each request). A per-minute 429 passes in a minute: `assistant.embed()` waits and tries again. If the message says "per day", it's the daily limit: try again tomorrow. |
| `503` from your service | The database didn't answer: the `DATABASE_URL` on Render is wrong, or Neon's hours ran out. |
| `FAILED: GET /health didn't answer 200 within 180 seconds` | The service didn't wake: read its logs on Render. A first deploy can take longer than a wake-up; run the smoke test again once the dashboard says **Live**. |
| `HTTP 403: Resource not accessible by integration` (`gh secret set`) | A Codespace's token can't set secrets. Add them on GitHub: **Settings → Secrets and variables → Actions → New repository secret**. |
| `Your committed work/llm-deployment/deploy_run.json is from a run against http://127.0.0.1:8000` (the check) | A local run replaced the record. Run `smoke.py` against your `https://...onrender.com` address and commit the file it writes (or `git restore work/llm-deployment/deploy_run.json` if the Render one was the last you committed). |
| `Render didn't serve <commit> in time` (the workflow) | The deploy failed or is still building: open it on Render. If it's **Live** now, a slow build outlasted the wait: open the run on GitHub and press **Re-run failed jobs**. Or the hook URL is wrong: copy it again into the secret. |

## Your project

You'll ship the course assistant, in `work/llm-deployment/` and
`.github/workflows/deploy.yml`.

**Before you start: the last required task deploys for real.** Tasks 1 to 4
run on your computer and are checked on the fake model, but Task 5 needs the
three accounts in *Three free accounts* (Render, Neon, Gemini), and the
module isn't complete without it. Every task also needs Docker running.

**First, the quiz.** Answer the questions in `work/llm-deployment/quiz.yaml`,
then check it:

```bash
uv run course check llm-deployment
```

The project is only graded once the quiz passes.

**How every task works.** Each piece you write in a `.py` file is marked with
`raise NotImplementedError`. Keep the `def` lines as they are. After each
task, **save**, **try** your code (see *Try your functions*), **commit**, then
**check**, then **push**:

```bash
uv run course check llm-deployment
```

Some checks read what you **committed** (`render.yaml`, the workflow,
`deploy_run.json`), because that's what GitHub and Render see: commit before
you check. Task 2's checks don't use your database or your `.env`: they start
their own copy of your `db` service, under another name, on a free port, with
a password they make up, and delete it when they finish.

### Task 1: A production image

1. Write `work/llm-deployment/pyproject.toml` (see *The service's own
   project*), then make the lock file in that folder:

   ```bash
   cd work/llm-deployment
   uv lock
   cd ../..
   ```

2. Write `work/llm-deployment/Dockerfile` (see *A production image*) and
   `work/llm-deployment/.dockerignore` (see *What stays out: .dockerignore*).
3. Build it and look at it:

   ```bash
   docker build -t course-assistant work/llm-deployment
   docker image inspect course-assistant --format '{{.Size}}'
   docker run --rm course-assistant id
   ```

   The size is in bytes and should be under 300000000 (300 MB; `docker
   images` shows a rounded size in its `SIZE` column); `id` should say
   `uid=10001(app)`. (On an Apple silicon Mac, add `--platform linux/amd64`
   to the build to try Render's platform; see *Building for linux/amd64*.)
4. Commit, check, then push. `git status -uall` should list `.env.example`
   and the others, but **not** `.env` (you make that one in Task 2; if it's
   not there yet, there's nothing to leave out):

   ```bash
   git status -uall
   git add work/llm-deployment
   git commit -m "llm-deployment: a production image"
   uv run course check llm-deployment
   git push
   ```

### Task 2: The full stack in Compose

1. Make your `.env` (see *Your .env file*), and write
   `work/llm-deployment/compose.yaml` (see *The full stack in Compose*).
2. In `store.py`, write `create_table(conn, dimensions)`,
   `add_chunks(conn, chunks, vectors)` and `search(conn, vector, k=4)` (see
   *pgvector, sized by configuration*, *A list is not a vector* and *Loading
   once: idempotent*). `add_chunks` builds one row per chunk with
   `zip(chunks, vectors)` and inserts them with `cur.executemany(...)`.
   `search` uses `conn.cursor(row_factory=dict_row)`, so each row is a
   dictionary.
3. In `index.py`, write `index(conn, client, settings)`:
   `store.create_table(conn, settings["embed_dimensions"])`; every chunk of
   `assistant.load_lessons()` (with `assistant.chunk_lesson`); the ids already
   in the table; the texts of the missing chunks only, embedded with
   `assistant.embed(client, settings["embed_model"], texts,
   settings["embed_dimensions"])`; `store.add_chunks(...)`; and `return` how
   many it added. That 4th argument matters: without it Gemini sends 3072
   numbers per text, not 768, and the table refuses them (see *Why 768
   numbers*).
4. Start the database, index with the fake, run the service on your computer
   and ask it something (see *Try your functions*). Run `index.py` twice: the
   second time it adds 0.
5. Optional, with your Gemini key in the top `.env`: the whole stack in
   containers. Index your local database with Gemini (press Enter at the
   prompt to use your local `DATABASE_URL`), then start everything:

   ```bash
   uv run python work/llm-deployment/index.py --real
   docker compose -f work/llm-deployment/compose.yaml up -d --build --wait
   curl -s http://127.0.0.1:8000/health
   docker compose -f work/llm-deployment/compose.yaml down
   ```

   With Gemini that's 3 HTTP requests (256 chunks, 100 at a time), but
   Gemini's free tier counts **each text** as one request: 256 of its 100 a
   minute and 1,000 a day. So expect a few lines like `(embeddings: 429,
   trying again in 30 s)`: `assistant.embed()` waits them out by itself, and
   the run takes two or three minutes in all. If a 429's message says "per
   day", the day's 1,000 are used up: run it again tomorrow. `index.py`
   keeps nothing from a stopped run (it stores the chunks once all their
   vectors have arrived), so tomorrow's run embeds them all again.

   `index.py` doesn't use the vectors the assistant cached in
   `.cache/assistant/` in earlier modules: it embeds whatever isn't in **this
   database** yet. This step's 256 and Task 3's 256 come to about half a
   day's quota, so if you're short, skip this step: it's optional.
   Afterwards run `index.py` without `--real` to go back to the fake's 384.
6. Commit, check, then push:

   ```bash
   git add work/llm-deployment
   git commit -m "llm-deployment: the full stack in Compose"
   uv run course check llm-deployment
   git push
   ```

### Task 3: Deploy to Render

1. **The database.** On Neon, create a project: Postgres 17 (Neon's default
   is now 18, which works too; the version is under **Postgres settings**), in AWS's
   **US West 2 (Oregon)** region, next to Render's default region, Oregon
   (a database far from its service adds a round trip to every question). On its
   dashboard, **Connect** shows the connection string. Copy the **direct** one
   (turn **Connection pooling** off; no `-pooler` in the host).
2. **Index it, once, with Gemini.** Paste the URL at the prompt (it doesn't
   show):

   ```bash
   uv run python work/llm-deployment/index.py --real
   ```

   ```
   Added 256 chunks to <your project>.<region>.aws.neon.tech with gemini-embedding-001 (768 numbers each): 256 in the table, ...
   ```

   That's 3 HTTP requests (256 chunks, 100 at a time), but
   Gemini's free tier counts **each text** as one request: 256 of its 100 a
   minute and 1,000 a day. So expect a few lines like `(embeddings: 429,
   trying again in 30 s)`: `assistant.embed()` waits them out by itself, and
   the run takes two or three minutes in all. If a 429's message says "per
   day", the day's 1,000 are used up: run it again tomorrow. `index.py`
   keeps nothing from a stopped run (it stores the chunks once all their
   vectors have arrived), so tomorrow's run embeds them all again.
   Run it again and it adds 0, for no requests: the chunks are in Neon.
3. **`/health` reports the commit.** In `app.py`, change the one line in
   `version()` (see *Which commit is running*).
4. **The Blueprint.** Write `work/llm-deployment/render.yaml` (see
   *Blueprints: infrastructure as code*). Commit and push it: Render reads it
   from GitHub.

   ```bash
   git add work/llm-deployment
   git commit -m "llm-deployment: a Render Blueprint"
   git push
   ```

5. **Create the service.** On Render: **New → Blueprint**, connect your
   course repository, and set **Blueprint Path** to
   `work/llm-deployment/render.yaml` (it isn't at the top of the repository,
   where Render looks by default). Render asks for the `sync: false` values:
   - `LLM_API_KEY`: your Gemini key.
   - `DATABASE_URL`: Neon's **pooled** URL this time (`-pooler` in the host).
   - `ASSISTANT_API_KEYS`: a new key for the deployed service (`openssl rand
     -hex 16`). Then, in `work/llm-deployment/.env`, put it in
     `ASSISTANT_API_KEY`, and add it to `ASSISTANT_API_KEYS` after a comma
     (`ASSISTANT_API_KEYS=<old key>,<new key>`), so your smoke test sends it
     and your local service accepts it too.
   - `ASSISTANT_MIN_SCORE`: the same value as in your top `.env` (or leave it
     empty for 0.70).

   Then **Apply**. The first build and deploy take a few minutes.

   **If Render asks for a card** and you can't add one, close that and make
   the same service by hand: **New → Web Service**, your course repository,
   then what `render.yaml` says: **Language** Docker, **Root Directory**
   `work/llm-deployment`, **Instance Type** Free, every `envVars` entry under
   **Environment Variables** (the four `sync: false` ones with the values
   above), and under **Advanced**, **Health Check Path** `/health` and
   **Auto-Deploy** Off. Your `render.yaml` stays in the repository as the
   written record of the setup, so keep the two the same: a change made on
   one page isn't made in the other.

   When the dashboard says **Live**, try the address it shows:

   ```bash
   curl -s https://<your service>.onrender.com/health
   ```

6. Check, then push (the check reads what you committed):

   ```bash
   uv run course check llm-deployment
   git push
   ```

### Task 4: A deploy workflow

1. On Render, copy the service's deploy hook (**Settings → Deploy Hook**).
   Store it as the GitHub secret `RENDER_DEPLOY_HOOK_URL`, and the key you
   gave Render as `ASSISTANT_API_KEY`: your repository's **Settings →
   Secrets and variables → Actions → New repository secret** (see *Secrets
   on GitHub*; `gh secret set` works on your own computer, not in a
   Codespace).

2. Write `.github/workflows/deploy.yml` (see *The workflow*), with **your**
   service's address in `SERVICE_URL`.
3. Commit, check, then push:

   ```bash
   git add .github/workflows/deploy.yml
   git commit -m "llm-deployment: a deploy workflow"
   uv run course check llm-deployment
   git push
   ```

4. Watch it run: on GitHub, **Actions → Deploy**, or `gh run watch`. The
   `test` job takes a few minutes (the first run downloads the embedding
   model). For now it goes red at its **Smoke test** step, because
   `smoke.py` isn't written yet: that's Task 5. Everything before it should
   be green: the image built under its budget, the database, the fake model,
   the index and the service started. `deploy` is **skipped**, because
   `test` failed: that's `needs: test` doing its job. Your first deploy
   through the hook comes in Task 5.

### Task 5: The real deployment and its smoke test

1. In `smoke.py`, write `wait_until_up(service, wait=WAIT)`,
   `check_refused(service)` and `check_answer(service, question=QUESTION)`
   (see *Smoke tests and evals* and *Waiting out a cold start*). Each makes
   its requests with `service.call(...)`, which gives back the response, or
   `None` when nothing answered. Try it against your local service (see
   *Try your functions*).
2. Commit and push, and let your workflow deploy it: both smoke tests now
   run your code. Wait until both jobs are green. On Render, the service's
   **Events** page shows a deploy of your commit, started by the hook.
3. Run your smoke test against Render, from your computer. It sends the
   `ASSISTANT_API_KEY` from your `.env`, which Render accepts since Task 3:

   ```bash
   uv run python work/llm-deployment/smoke.py https://<your service>.onrender.com
   ```

   That's 1 question: 1 embedding request and 1 model call. If the service was asleep, the first line shows how long it
   took to wake.

   **The record to commit is this one.** Every run that passes replaces
   `work/llm-deployment/deploy_run.json`, the local runs from *Try your
   functions* too. Check its first lines before you commit:
   `"url"` must be your `https://...onrender.com` address, not
   `http://127.0.0.1:8000`. If it's the local one, run the command above
   again. (The check refuses a local record, and says so.)
4. Commit the record **right away** (the check wants it within an hour of
   the run), check, then push:

   ```bash
   git add work/llm-deployment
   git commit -m "llm-deployment: the real deployment"
   uv run course check llm-deployment
   git push
   ```

   Then read *Cleaning up*.

### Task 6: Run your evals after a deploy

Optional: the module is complete without it.

1. In `smoke.py`, write `run_evals(service, cases=EVALS,
   threshold=EVAL_THRESHOLD)`: ask each question in `cases` with the key; a
   case passes when one of its citations is a chunk of its lesson
   (`"git-undo#8".split("#")[0]` is `"git-undo"`); print a line per case;
   `raise SmokeError(...)` when the share that passed is under `threshold`;
   otherwise `return` it.
2. Add `--evals` to both smoke-test lines in your workflow.
3. Try it locally, then against Render. A run asks the smoke test's
   question and the 5 eval questions: 6 model calls at most. Each run
   replaces `deploy_run.json`, and Task 5 needs the one from Render, so make
   the run against Render the last one before you commit:

   ```bash
   uv run python work/llm-deployment/smoke.py http://127.0.0.1:8000 --evals
   uv run python work/llm-deployment/smoke.py https://<your service>.onrender.com --evals
   ```

4. Commit, check, then push:

   ```bash
   git add work/llm-deployment .github/workflows/deploy.yml
   git commit -m "llm-deployment: evals after each deploy"
   uv run course check llm-deployment
   git push
   ```

## What you built

![At night the explorer, seen from behind in a rowboat at the jetty of a rock far out on the open sea, holds up one brass key to the striped lighthouse, which is wide awake with nobody inside: its beam sweeps the sea, the teal lantern over its door is lit, a small lit balloon brings a glowing scroll down to the boat, an owl carries a book across from the little book house on the next rock, and the great library tower glows on the horizon: your assistant, running on the internet without you, and answering you as it would any caller with a key.](images/what-you-built.webp)

The course assistant, on the internet, answering with your laptop closed. The
cove in the first picture is your computer, where it had always run; the rock
is Render, as your `render.yaml` describes it. The sea chest is the image
your `Dockerfile` builds: Python, the five packages of your `pyproject.toml`
(pinned by `uv.lock`) and three files, with the forge (PyTorch) left on the
quay and no key inside. The keys were handed over on the rock itself, as the
`sync: false` values. The book house is Postgres with pgvector, the `db`
service of your `compose.yaml` at home and Neon out at sea: `create_table`,
`add_chunks` and `search` in `store.py` are its shelves and its owl, and
`index` filled them once, with Gemini's vectors. The great tower on the
horizon is still the model: Gemini, one request away. The pilot's boat is
`.github/workflows/deploy.yml`: its `test` job tries each push on the fake
model, and its `deploy` job carries it out to the rock and checks it there.
And the explorer in the rowboat is `smoke.py`, visiting your own service the
way a stranger would: `wait_until_up` watched for the teal lantern,
`/health`, through a cold start; `check_refused` found the door shut to a
caller with no key; and `check_answer` came back with an answer and its
citations. `deploy_run.json` is the record of that visit to the real
address, in Task 5. And if you did Task 6, `run_evals` asks five more
questions after every deploy, to see that the answers still come from the
right lessons.

**Something to think about:** tonight your service will answer with nobody
watching it. Suppose that at 3 a.m. Gemini's quota for the day runs out, or
Neon's hours for the month do: `/health` goes on saying `ok`, and every
`/ask` fails. Who finds out first: you, a caller, or something you built in
this track? And what is the least you could add so that it's never a caller?
