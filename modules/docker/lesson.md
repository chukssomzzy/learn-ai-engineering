# Containers with Docker

> **This module is optional.** If you already know Docker, skip it: it doesn't
> count toward your module total, and finishing it earns a ⭐. Later modules
> assume you can do everything in *Skip this module?* below, so read that list
> first and decide.

Your `reportcard` package from *Modules, packages and uv* runs on your
computer. Will it run on someone else's? Only if they have the right Python,
the right packages, and the files in the right places. **Docker** packs a
program together with everything it needs into one bundle, called an
**image**, that runs the same way on any computer with Docker.

In this module you'll learn to run other people's images, write your own, and
keep them small. You'll put `reportcard` in an image, and give it a CSV file
from your computer when it runs:

```
$ docker run --rm -v "$PWD/work/docker/data:/data" -e SCORES_FILE=/data/class-b.csv reportcard
Mary Jackson (M.J.): 88, grade B
Dorothy Vaughan (D.V.): 72, grade C
Edsger Dijkstra (E.D.): 95, grade A
Radia Perlman (R.P.): 59, grade F
```

Start the module now, so your files are ready while you read:

```bash
uv run course start docker
```

Your starter, in `work/docker/`, has a **copy** of the `reportcard` package,
already finished. Yours from *Modules, packages and uv* may differ a little
(and that's fine), but this module is about Docker, not Python. So everyone
starts from the same working package, and the checks know what it prints.

Almost every command in this module is a **terminal** command (no `>>>` in
front). Run them all from the course folder, the one you run
`uv run course check` from. A few examples need files you'll write later in
the project. They're marked **Read, don't type yet**, with the task where
you'll run them.

## Skip this module?

Later modules (Docker Compose, vector databases, open models with Ollama,
deployment, and the Python capstone) assume you can already:

- explain the difference between an image and a container;
- run a container with `docker run`, using `--rm`, `-it`, `-e`, `-p` and `-v`;
- list and remove containers and images (`docker ps -a`, `docker rm`,
  `docker images`, `docker rmi`);
- write a `Dockerfile` with `FROM`, `WORKDIR`, `COPY`, `RUN`, `ENV` and `CMD`
  (in exec form), and build it with `docker build -t`;
- order the instructions so the build cache helps, and write a
  `.dockerignore`;
- install a Python project into an image with uv, and make a small image with
  a multi-stage build.

If all of that is familiar, skip to the next module. If any of it isn't, stay.

## Why containers

A program needs more than its own code. `reportcard` needs Python 3.12 or
newer. A bigger project needs particular versions of other packages, maybe a
database driver, maybe some system tools. "It works on my machine" usually
means one of those is different somewhere else.

A **container** is a program running in a box of its own, with its own files:
its own Python, its own packages, its own folders. It can't see your files,
and your files can't see its files, unless you say so. The box comes from an
**image**: everything the program needs, frozen into one bundle. Anyone with
the same image gets the same box.

![A small glass caravan built of stacked amber, teal and coral layers sits sealed under a bell jar, and three identical wooden caravans made from it stand in a dusk meadow, each with its own explorer busy inside, the way one read-only image gives many containers, each working in its own copy of the files.](images/one-image-many-caravans.webp)

A container isn't a whole virtual computer. It shares the computer's
operating system **kernel** (the core that runs programs), so it starts in
about a second and uses little memory. Docker containers run Linux. On a Mac
or Windows, Docker Desktop runs a small Linux machine for them in the
background.

## Is Docker ready?

Your Codespace comes with Docker. Check it:

```bash
docker --version
```

It prints something like `Docker version 29.8.0, build 88096ef005` (your
numbers may differ). Now check that the part of Docker that runs containers, the
**daemon**, is running:

```bash
docker info
```

It prints a long list of settings. If instead it prints
`Cannot connect to the Docker daemon` or `docker: command not found`:

- **In a Codespace:** your Codespace may have been made before the course
  added Docker. Run `uv run course upgrade`, then open the Command Palette
  (Ctrl+Shift+P, or Cmd+Shift+P on a Mac) and choose **Codespaces: Rebuild
  Container**. Your files stay. When it's back, try `docker info` again.
- **On your own computer:** install Docker Desktop (Windows or Mac) or Docker
  Engine (Linux) from docs.docker.com, start it, and wait until `docker info`
  works. On Linux, if it says `permission denied`, follow Docker's "Linux
  post-installation steps" to use Docker without `sudo`.

## Images and containers

An **image** is a read-only bundle of files and settings: a small Linux
system with Python in it, say, plus the command to run. A **container** is
one run of an image. You can start many containers from the same image, and
each gets its own fresh copy of the image's files to work in.

You've met this idea before, in *Classes and dataclasses*. An image is like a
class; a container is like an object made from it. One `Book` class, many
books. One image, many containers.

## Image names and tags

Images have names like `python:3.12-slim`:

- `python` is the **repository**: a family of images. This one is Python's
  official image on **Docker Hub**, the public library of images that Docker
  downloads from unless you say otherwise.
- `3.12-slim` is the **tag**: which image in the family. Here, Python 3.12 on
  a "slim" Debian Linux, with just enough to run Python.

Leave the tag out, as in `python`, and Docker uses the tag `latest`. That
moves: today's `python:latest` may be a different Python next year, and your
image would change without you changing anything. Always write a tag.

The tag also decides the size. `python:3.12` is a full Debian with compilers
and tools, about 1 GB. `python:3.12-slim` is about 200 MB, and it's all
`reportcard` needs. This module uses `python:3.12-slim` everywhere.

## Running a container: docker run

Run a Python one-liner in a container:

```bash
docker run --rm python:3.12-slim python -c "print('Hello from a container')"
```

The first time, Docker doesn't have the image yet, so it downloads it first.
You see `Unable to find image 'python:3.12-slim' locally`, then some download
lines. Then:

```
Hello from a container
```

Run it again: no download this time, and it's done in about a second.

Everything **after** the image name is the command to run inside the
container: here, `python -c "print('Hello from a container')"`. When that
command finishes, the container stops.

`--rm` means "remove the container when it stops". Without it, every stopped
container stays around, taking up space, until you remove it (see *Listing
and removing containers*).

Compare the Python in the container with yours:

```bash
docker run --rm python:3.12-slim python --version
python --version
```

The first prints `Python 3.12.` and a number, from the image. The second is
your own Python, which may be a different version. They're separate.

## A container has its own files

List the top folder of a container:

```bash
docker run --rm python:3.12-slim ls /
```

```
bin
boot
dev
etc
home
lib
media
mnt
opt
proc
root
run
sbin
srv
sys
tmp
usr
var
```

That's a Linux system's top folder, from the image. Your course folder isn't
there: the container can't see your files unless you share a folder with
`-v` (see *Folders: -v*).

Every container starts from a fresh copy of the image. Make a file in one
container, then look for it in the next:

```bash
docker run --rm python:3.12-slim touch /hello.txt
docker run --rm python:3.12-slim ls /hello.txt
```

The second prints `ls: cannot access '/hello.txt': No such file or directory`.
The first container made the file in its own copy, and that copy went away
with it. A container's changes never change the image.

## Interactive containers: -it

To work **inside** a container, at a prompt, add `-it`:

```bash
docker run --rm -it python:3.12-slim python
```

```
Python 3.12.16 (main, Nov 24 2026, 05:07:37) [GCC 14.2.0] on linux
Type "help", "copyright", "credits" or "license" for more information.
>>>
```

That's the container's Python (your `3.12.` number and date may differ).
Type `print(1 + 1)`, then `exit()` to leave (which stops the container).
`-it` is two options together:

- `-i` (**interactive**): pass what you type to the container.
- `-t` (**terminal**): give it a terminal, so you get a prompt and colours.

Without `-it`, a program that waits for typing gets nothing, and stops.

## Listing and removing containers

Run a container **without** `--rm`, and give it a name with `--name`:

```bash
docker run --name hello-box python:3.12-slim python -c "print('hi')"
```

It prints `hi` and stops. `docker ps` lists **running** containers, so it
shows none:

```bash
docker ps
```

```
CONTAINER ID   IMAGE     COMMAND   CREATED   STATUS    PORTS     NAMES
```

`docker ps -a` lists **all** containers, stopped ones too:

```bash
docker ps -a
```

```
CONTAINER ID   IMAGE              COMMAND                  CREATED          STATUS                      PORTS     NAMES
da69c0cca3cf   python:3.12-slim   "python -c print('hi…"   10 seconds ago   Exited (0) 9 seconds ago              hello-box
```

(Your ID and times will differ.) `Exited (0)` means it stopped, and its
program finished with exit code 0, "it worked". Every container gets an
**ID** and a **name**. You chose `hello-box`; without `--name`, Docker makes
one up, like `hopeful_kare`. Remove it by name (or ID):

```bash
docker rm hello-box
```

`docker ps -a` shows it's gone. A container that's still running must be
stopped first, with `docker stop <name>`, or removed with `docker rm -f
<name>`. With `--rm` you rarely need any of this.

## Environment variables: -e

An **environment variable** is a named piece of text that a program gets
from whoever starts it, like `GREETING=Hello`. Programs use them for
settings: which file to read, which database to use, a secret key. The
setting stays out of the code, so the same code runs everywhere, with
different settings.

Python reads them from `os.environ`, a dictionary-like object.
`os.environ.get("GREETING")` gives the value, or `None` if it isn't set, and
`os.environ.get("GREETING", "no greeting")` gives a default instead.

`docker run -e NAME=value` sets one for the container:

```bash
docker run --rm -e GREETING=Hello python:3.12-slim python -c "import os; print(os.environ.get('GREETING', 'no greeting'))"
```

```
Hello
```

Leave out `-e GREETING=Hello` and it prints `no greeting`. Put the `-e`
**before** the image name: everything after the image name is the command.

Pass **secrets** (keys, passwords) this way too, and never build them into an
image (see *Keep secrets out of images*).

In the terminal, without Docker, write the setting in front of the command:

```bash
GREETING=Hi python -c "import os; print(os.environ.get('GREETING', 'no greeting'))"
```

```
Hi
```

It's set for that one command only.

## Ports: -p

A container has its own network too. A web server inside it is only
reachable from inside, unless you **publish** its port. A **port** is a
number that picks one program on a computer: a web address like
`localhost:8000` means "port 8000 on this computer".

Python comes with a tiny web server, `python -m http.server`. Run it in a
container, on port 8000, and publish that port:

```bash
docker run --rm -it -p 8000:8000 python:3.12-slim python -m http.server 8000
```

```
Serving HTTP on 0.0.0.0 port 8000 (http://0.0.0.0:8000/) ...
```

`-p 8000:8000` is `-p <your port>:<container port>`: your computer's port
on the left, the container's on the right. They don't have to match: with
`-p 8080:8000`, you'd open port 8080.

In a Codespace, a box pops up saying your application on port 8000 is
available. Click **Open in Browser** (or open the **Ports** tab next to the
terminal, and the globe icon by port 8000). On your own computer, open
`http://localhost:8000`. You see a list of the **container's** top folder:
`bin/`, `etc/`, `usr/`... Press Ctrl+C in the terminal to stop the server.

If Docker says `port is already allocated`, another program is using that
port on your computer: pick another, like `-p 8001:8000`.

A server in a container has to listen on `0.0.0.0` ("every network"), as
`http.server` does. One that listens only on `127.0.0.1` can't be reached
from outside its container, even with `-p`.

## Folders: -v

To give a container files from your computer, share a folder with
`-v <your folder>:<folder in the container>`. This is called a **bind
mount**. Your starter has a folder of data, `work/docker/data`:

```bash
docker run --rm -v "$PWD/work/docker/data:/data" python:3.12-slim ls /data
```

```
class-b.csv
```

`$PWD` is the folder you're in (the course folder), so
`$PWD/work/docker/data` is the full path of the data folder. The left side of
`-v` must be a **full** path like that: one starting with `/`. Inside the
container, the folder appears at `/data`. Keep the quotes around it, in case
the path has a space in it.

**If `/data` looks empty.** The command above should list `class-b.csv`. If
it lists nothing, or Docker prints an error, check two things:

- The left side of `-v` starts with `/`. With `-v work/docker/data:/data`,
  Docker stops with an error about "invalid characters for a local volume
  name". With `-v data:/data`, it quietly shares an empty storage area
  instead of your folder, so `ls /data` lists nothing. Print the full path
  to see it: `echo "$PWD/work/docker/data"` should start with `/`.
- On your own Mac or Windows computer, Docker Desktop (or Colima) only
  shares some folders with containers, usually your home folder. Keep the
  course folder inside your home folder, or add its folder under
  Docker Desktop's Settings, Resources, File sharing. In a Codespace this
  just works.

It's the **same** folder, not a copy: if you change a file in
`work/docker/data`, the container sees the change straight away, and what a
container writes there stays on your computer after it stops. Add `:ro` at
the end, as in `-v "$PWD/work/docker/data:/data:ro"`, to make it read-only
for the container.

## Your first Dockerfile

`python:3.12-slim` has Python, but not your program. To make an image with
your program in it, you write a **Dockerfile**: a file, called exactly
`Dockerfile`, with one instruction per line. Docker follows them in order to
**build** the image.

Your starter has a tiny program to practise on, `work/docker/hello/hello.py`:

```python
"""A tiny program to practise Dockerfiles on, before the real project."""

import sys

print("Hello from a container!")
print("This Python is", sys.executable)
```

Make a new file, `work/docker/hello/Dockerfile` (no `.txt` or other ending),
next to `hello.py`:

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY hello.py .
CMD ["python", "hello.py"]
```

Build it into an image called `hello`:

```bash
docker build -t hello work/docker/hello
```

`-t hello` names (**tags**) the image `hello`. The folder at the end,
`work/docker/hello`, is where Docker finds the Dockerfile and the files to
copy (see *The build context and .dockerignore*). Docker prints its progress,
step by step. Shortened, it looks like this:

```
[+] Building 1.2s (8/8) FINISHED
 => [1/3] FROM docker.io/library/python:3.12-slim@sha256:5b5fe8...
 => [2/3] WORKDIR /app
 => [3/3] COPY hello.py .
 => exporting to image
 => => naming to docker.io/library/hello:latest
```

The image's full name is `hello:latest`: you gave no tag, so it got
`latest`. That's fine for your own images on your own computer. Now run it:

```bash
docker run --rm hello
```

```
Hello from a container!
This Python is /usr/local/bin/python
```

No command after the image name this time, so Docker ran the image's
**default command**, the one in `CMD`. And `/usr/local/bin/python` is where
Python lives in the image, not on your computer.

## The Dockerfile instructions

Each instruction is a word in capitals, then what it works on:

| Instruction | What it does |
|---|---|
| `FROM python:3.12-slim` | Start from this image. Always the first instruction. |
| `WORKDIR /app` | Go to the folder `/app` in the image (made if it isn't there). Every instruction after it, and the container's command, runs there. |
| `COPY hello.py .` | Copy `hello.py` from your folder into the image. `.` is "here": the `WORKDIR`, so `/app/hello.py`. |
| `RUN pip install --no-cache-dir uv==0.9.27` | Run a command **while building**, and keep what it changes in the image. Used to install things. |
| `ENV NAME=value` | Set an environment variable in the image, for the steps after it and for every container. |
| `CMD ["python", "hello.py"]` | The default command for containers. It runs when the container **starts**, not during the build. |

Some details beginners trip over:

- `COPY` takes one or more things to copy, then where to put them, last. A
  folder needs its name on both sides: `COPY reportcard ./reportcard` copies
  the folder `reportcard` to `/app/reportcard`. (`COPY reportcard .` would
  copy what's **inside** it straight into `/app`.) To copy several files into
  the `WORKDIR`, end with `./`: `COPY pyproject.toml uv.lock ./`.
- Put `WORKDIR` **before** the first `COPY`. Without it, you're at `/`, the
  top folder of the image, and `COPY hello.py .` puts `hello.py` there.
- `RUN` happens once, at build time. `CMD` happens every time a container
  starts. Installing goes in `RUN`; running your program goes in `CMD`.
- Copy only what the image needs, by name. `COPY . .` copies everything in the
  folder, and then **any** change to any file there, even a note to yourself,
  makes Docker redo that step and every step after it (see *Layers and the
  build cache*).

## CMD: exec form and shell form

`CMD` can be written two ways:

```dockerfile
CMD ["python", "hello.py"]
```

```dockerfile
CMD python hello.py
```

The first is **exec form**: a list, in square brackets, with each word in
double quotes, like a JSON list. Docker runs that program directly with
exactly those words. The second is **shell form**: Docker runs it through a
shell, `/bin/sh -c "python hello.py"`. Use exec form. It's what this module
uses and what the checks expect, because:

- with shell form, a shell starts your program, and the shell may be the one
  that gets `docker stop`'s "please stop" signal, not your program. Then your
  program can't stop cleanly: Docker waits 10 seconds, then kills it.
- exec form does exactly what it says. Nothing is changed or split on the way.

Two rules of exec form catch everyone once:

- Each word is its own string: `["python", "hello.py"]`, never
  `["python hello.py"]` (that looks for a program called `python hello.py`).
  And double quotes only: with single quotes, `['python', 'hello.py']`
  isn't JSON, and Docker quietly treats the whole line as shell form.
- There's no shell, so nothing replaces `$NAME` with a variable's value.
  `CMD ["report", "$SCORES_FILE"]` gives `report` the text `$SCORES_FILE`,
  dollar sign and all. Read environment variables in your Python code, with
  `os.environ`, instead.

Anything you write after the image name in `docker run` **replaces** `CMD`.
`docker run --rm hello python --version` runs `python --version` instead of
`hello.py`.

There's also `ENTRYPOINT`, a command that does **not** get replaced: with
`ENTRYPOINT ["report"]`, `docker run reportcard other.csv` runs
`report other.csv`. Many images use it. This module only needs `CMD`.

## Layers and the build cache

Each instruction makes a **layer**: the changes that step made to the files.
An image is its layers, stacked on top of the base image's. Docker keeps
every layer it builds, in the **build cache**. Build `hello` again, without
changing anything:

```bash
docker build -t hello work/docker/hello
```

Now every step says `CACHED`, and the build takes a moment:

```
 => CACHED [2/3] WORKDIR /app
 => CACHED [3/3] COPY hello.py .
```

Your output may look a little different. For example, each step can start
with a number, as in `#6 CACHED`. Look for the step names and the word
`CACHED`.

Docker reuses a layer when the step is the same **and** everything before it
is the same. For `COPY`, "the same" includes the files' contents. Change one
word in `hello.py`, save, and build again: `WORKDIR` is still `CACHED`, but
`COPY hello.py .` runs again, and so does **every step after it**. Once one
step changes, Docker can't trust any layer built on top of it.

![A tall glass caravan is built as a stack of layers: the lower ones glow steady and untouched while an explorer on a ladder sets one new layer in place, and every layer above it is only an outline waiting to be rebuilt, the way changing one step redoes it and every step after it while the steps before it stay cached.](images/layers-and-the-cache.webp)

So the order of a Dockerfile matters. Put what changes rarely at the top,
and what you change all the time (your code) as low as you can:

```dockerfile
FROM python:3.12-slim
RUN pip install --no-cache-dir uv==0.9.27
WORKDIR /app
COPY pyproject.toml uv.lock ./
COPY reportcard ./reportcard
RUN uv sync --frozen --no-editable
```

(**Read, don't type yet:** this is for Task 3.) Installing uv downloads
about 20 MB. It's near the top, so editing `reportcard` doesn't redo it: the
build starts again from `COPY reportcard`. With the `RUN pip install` line
**below** the `COPY reportcard` line, every code change would download uv
again.

## The build context and .dockerignore

The folder at the end of `docker build` is the **build context**: the files
Docker may use. Docker packs that folder up and hands it to the builder
before the first step, and `COPY` can only copy from it. Paths in `COPY` are
**relative to the context**, not to where you typed the command: with
`docker build -t reportcard work/docker`, write `COPY reportcard ./reportcard`,
never `COPY work/docker/reportcard ...`.

A `.dockerignore` file, in the context folder next to the Dockerfile, lists
what to leave out of the context, one pattern per line, like `.gitignore`:

```
.venv
**/__pycache__
```

- `.venv` is a virtual environment: big, and made for **your** computer. It
  has no place in an image, which makes its own.
- `**/__pycache__` is every `__pycache__` folder, at any depth. `**/` means
  "in any folder". A plain `__pycache__` line only matches one at the top of
  the context, not `reportcard/__pycache__`.

With those out of the context, builds start faster, and `COPY` can never
pick them up by accident. The file's name starts with a dot, so `ls` hides
it: `ls -a work/docker` shows it.

### Keep secrets out of images

An image keeps every file and every `ENV` value that went into it, in its
layers, and whoever gets your image gets them too. Deleting the file in a
later step doesn't help (see *Small images*). So:

- Never `COPY` a `.env` file, or any file with a key or password in it, into
  an image. Never write a secret with `ENV API_KEY=...`.
- Give the secret to the container when it runs: `docker run -e API_KEY ...`
  copies the value of `API_KEY` from your terminal, and
  `docker run --env-file .env ...` reads `NAME=value` lines from a file.
  Anyone who can run `docker inspect` on a container can read the `-e`
  values it was given, so don't share that output.
- In your own projects, add the lines `.env` and `.git` to `.dockerignore`
  too, so they can never be picked up by accident. This project has no
  secrets, so you don't need them here.

## Installing your package with uv

An image needs your package **installed**, so the `report` command exists.
You've done this with uv in *Modules, packages and uv*: `uv sync` makes a
`.venv` from `pyproject.toml` and `uv.lock`, and installs the project into it.
In an image it's the same, in three steps (**Read, don't type yet:** you'll
write them in Task 3):

```dockerfile
RUN pip install --no-cache-dir uv==0.9.27
```

The base image has `pip`, but not uv, so pip installs uv first.
`--no-cache-dir` tells pip not to keep a copy of what it downloaded: in an
image, a cache is just extra size. `==0.9.27` pins uv's version, so the image
builds the same way next year.

```dockerfile
RUN uv sync --frozen --no-editable
```

This makes `/app/.venv` and installs `reportcard` and its `report` command
into it.

- `--frozen` means "install exactly what `uv.lock` says, and don't change
  it". So `uv.lock` must be copied in before this step.
- `--no-editable` copies the package into `.venv`. Without it, uv installs it
  **editable**: `.venv` only points back at the `reportcard` folder, and
  breaks without it. (Task 5 copies `.venv` on its own, without that folder.)

```dockerfile
ENV PATH="/app/.venv/bin:$PATH"
```

`report` is in `/app/.venv/bin`. `PATH` is the environment variable that
lists the folders where commands are looked for, separated by `:`. This line
puts `.venv/bin` first, so `report` (and `python`) come from the `.venv`. Here
`$PATH` does work: `ENV` lines replace `$NAME` with the variable's value.
Only exec-form `CMD` doesn't.

uv needs the internet during the build, to download hatchling, the build
backend named in `pyproject.toml`.

## Small images

`docker images` lists your images, with their sizes:

```bash
docker images hello
```

```
IMAGE          ID             DISK USAGE   CONTENT SIZE   EXTRA
hello:latest   cea815a6a8be        203MB         43.5MB
```

(Older Docker versions show the columns `REPOSITORY  TAG  IMAGE ID  CREATED
SIZE` instead. Your numbers will differ a little.) **Disk usage** is the size
on your disk, and **content size** is how much is downloaded. Almost all of
it is `python:3.12-slim`; `hello.py` adds a few bytes.

A smaller image downloads faster, starts faster and has fewer programs in it
that could have security holes. The usual ways to keep one small:

- Start from a small base image: `-slim`, not the full one.
- Don't leave caches behind: `pip install --no-cache-dir`.
- Keep junk out of the build context with `.dockerignore`, and copy only what
  you need.
- Leave the **tools you only need to build** out of the final image, with a
  multi-stage build.

Deleting a file in a later step doesn't help: the layer that added it is
still in the image. That's why `--no-cache-dir` goes in the same `RUN` that
would make the cache: deleting the cache in a later step is too late.

## Multi-stage builds

uv is a build tool. The finished image needs `.venv`, with `reportcard` in
it, but not uv itself (about 45 MB) or uv's download cache. A **multi-stage
build** builds in one stage and copies only the result into a fresh one
(**Read, don't type yet:** this is Task 5):

```dockerfile
FROM python:3.12-slim AS build
RUN pip install --no-cache-dir uv==0.9.27
WORKDIR /app
COPY pyproject.toml uv.lock ./
COPY reportcard ./reportcard
RUN uv sync --frozen --no-editable

FROM python:3.12-slim
WORKDIR /app
COPY --from=build /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH"
```

- Every `FROM` starts a new **stage**. `AS build` names the first one.
- `COPY --from=build /app/.venv /app/.venv` copies from the `build` stage,
  instead of from the build context.
- Only the **last** stage becomes the image. Everything else in the `build`
  stage, uv included, is left behind.

Both stages start from the same `python:3.12-slim`, and `.venv` goes to the
same path, `/app/.venv`. That matters: a `.venv` remembers where its Python
is and where it lives, so it only works with the same Python at the same
path. And the first stage's steps are the same as your single-stage
Dockerfile's, in the same order, so the build cache shares them.

`docker build -f` builds from a Dockerfile with another name:
`docker build -f work/docker/Dockerfile.small -t reportcard:small work/docker`.
The context is still `work/docker`.

## Images: listing and removing

| Command | What it does |
|---|---|
| `docker images` | lists your images (`docker images hello` only the `hello` ones) |
| `docker rmi hello` | removes the image `hello` (its containers must be removed first) |
| `docker ps -a` | lists every container, stopped ones too |
| `docker rm <name>` | removes a stopped container |
| `docker stop <name>` | stops a running container |

Remove the practice image now. You won't need it again:

```bash
docker rmi hello
```

```
Untagged: hello:latest
Deleted: sha256:cea815a6a8be...
```

## When a build fails

When a step fails, `docker build` stops and shows the step, what it printed,
and where it is in the Dockerfile. Say `uv.lock` wasn't copied in before
`uv sync --frozen`:

```
 > [6/6] RUN uv sync --frozen --no-editable:
0.169 Using CPython 3.12.16 interpreter at: /usr/local/bin/python3
0.169 Creating virtual environment at: .venv
0.172 error: Unable to find lockfile at `uv.lock`, but `--frozen` was provided. To create a lockfile, run `uv lock` or `uv sync` without the flag.
------
Dockerfile:6
--------------------
   4 |     COPY pyproject.toml ./
   5 |     COPY reportcard ./reportcard
   6 | >>> RUN uv sync --frozen --no-editable
   7 |     CMD ["report"]
--------------------
ERROR: failed to build: failed to solve: process "/bin/sh -c uv sync --frozen --no-editable" did not complete successfully: exit code: 2
```

Read it like a traceback: the `error:` line says **what** went wrong, and the
`>>>` points at **where**. The ones you'll most likely meet:

| Error | What it usually means |
|---|---|
| `"/reportcard": not found` | `COPY` can't find it in the build context. Check the spelling, that the path is relative to `work/docker`, and that `.dockerignore` doesn't leave it out. |
| `Unable to find lockfile at uv.lock` | Copy `uv.lock` in, before `RUN uv sync --frozen`. |
| `unknown instruction: COPPY` | A typo in an instruction's name. |
| `pull access denied` or `not found` on the `FROM` line | The image name or tag is wrong. |
| `exec: "report": executable file not found in $PATH` (when the container starts) | `report` isn't on the `PATH`: the `ENV PATH=...` line is missing or wrong. |

## Your project

You'll put `reportcard` in an image, step by step, then teach it to read a
CSV file from a folder you share with it, and finally make the image smaller.
Your starter, `work/docker/`, has:

```
work/docker/
├── data/
│   └── class-b.csv      a second class, for Task 4
├── hello/
│   └── hello.py         the practice program from Your first Dockerfile
├── reportcard/          the finished package from Modules, packages and uv
├── pyproject.toml
├── runs.txt             for Task 1
├── scores.csv           the sample class
└── uv.lock
```

When you're done, it also has a `Dockerfile`, a `.dockerignore` and, for the
optional Task 5, a `Dockerfile.small`.

You started the module at the top of this lesson. (If not, run
`uv run course start docker` now.)

**First, the quiz.** Answer the questions in `work/docker/quiz.yaml`, then
check it:

```bash
uv run course check docker
```

The project is only graded once the quiz passes, so do this first. Wrong
answers come with a link to the section to re-read.

**How every task works.** Write the files the task asks for, save them, build
and run your image yourself (each task shows the commands), then check:

```bash
uv run course check docker
```

The checks read your files first, and explain most mistakes without building
anything. Then they build your image under a name of their own, run it with
CSV files of their own, and remove what they made. Checking takes a little
while: up to a minute the first time, a few seconds after that, thanks to the
build cache.

### Task 1: Run a ready-made image

Run a ready-made image, and see that every run is a new container.

1. Run this, from the course folder:

   ```bash
   docker run --rm python:3.12-slim python -c "import platform; print('Python', platform.python_version(), 'in container', platform.node())"
   ```

   It prints one line like `Python 3.12.16 in container 4f2a1c9d0b7e`.
   `platform.node()` is the computer's name, and a container's name for
   itself is the start of its ID: 12 letters and digits.
2. Run the same command again (press the Up arrow, then Enter). The name is
   different: a new container, from the same image.
3. Open `work/docker/runs.txt`, and paste the two lines it printed under the
   comment at the top, one line each. Save it.
4. Check. The checks also run the command themselves, to be sure Docker works
   for you.

### Task 2: Write a Dockerfile for the report

Make an image that prints the report for `scores.csv` when it runs, with
`python -m reportcard`, like *Your first Dockerfile*.

1. Make `work/docker/Dockerfile`:

   ```dockerfile
   FROM python:3.12-slim
   WORKDIR /app
   COPY reportcard ./reportcard
   COPY scores.csv .
   CMD ["python", "-m", "reportcard", "scores.csv"]
   ```

   `python -m reportcard` finds the package because it's in the `WORKDIR`,
   `/app`, the folder the command runs in.
2. Make `work/docker/.dockerignore`, as in *The build context and
   .dockerignore*:

   ```
   .venv
   **/__pycache__
   ```

3. Build the image, called `reportcard`, from the context `work/docker`, and
   run it:

   ```bash
   docker build -t reportcard work/docker
   docker run --rm reportcard
   ```

   It prints the five lines of the report:

   ```
   Ada Lovelace (A.L.): 91, grade A
   Alan Turing (A.T.): 78, grade C
   Grace Hopper (G.H.): 85, grade B
   Katherine Johnson (K.J.): 99, grade A
   Charles Babbage (C.B.): 64, grade D
   ```

4. Check.

### Task 3: Install the package with uv

Install `reportcard` in the image with uv, as a real package, and run its
`report` command (see *Installing your package with uv*).

1. Change `work/docker/Dockerfile` to:

   ```dockerfile
   FROM python:3.12-slim
   RUN pip install --no-cache-dir uv==0.9.27
   WORKDIR /app
   COPY pyproject.toml uv.lock ./
   COPY reportcard ./reportcard
   RUN uv sync --frozen --no-editable
   ENV PATH="/app/.venv/bin:$PATH"
   COPY scores.csv .
   CMD ["report", "scores.csv"]
   ```

   Read it top to bottom, and say what each line does. Then look at the
   order: uv is installed before your code is copied in, so changing your
   code doesn't download uv again (see *Layers and the build cache*).
2. Build and run it, as in Task 2. The same five lines.
3. Now add a blank line at the end of `reportcard/report.py`, save, and
   build again. Watch the steps: the ones above
   `COPY reportcard` say `CACHED` (your lines may start with a number, as in
   `#6 CACHED`), and the build is quick. Then delete the blank line you
   added, and save.
4. Check.

### Task 4: Configure it and mount your data

So far the image only reads the `scores.csv` built into it. Make it read
**any** CSV file you share with it, with the file chosen by an environment
variable, `SCORES_FILE` (see *Environment variables: -e* and *Folders: -v*).

1. First the Python side. In `work/docker/reportcard/__main__.py`, add
   `import os` to the imports, between `import csv` and `import sys`. Then,
   in `main`, add these four lines **after** the `if argv is None:` block
   (below its line `argv = sys.argv[1:]`) and **above** the `if not argv:`
   that is already there. Each line starts 4 spaces in, the same as
   `if argv is None:`:

   ```python
       if not argv:
           scores_file = os.environ.get("SCORES_FILE")
           if scores_file:
               argv = [scores_file]
   ```

   The `if not argv:` that prints the usage line **stays**. So there are now
   two `if not argv:` lines, one after the other. The top of `main` looks
   like this:

   ```python
   def main(argv=None):
       if argv is None:
           argv = sys.argv[1:]
       if not argv:
           scores_file = os.environ.get("SCORES_FILE")
           if scores_file:
               argv = [scores_file]
       if not argv:
           print("usage: python -m reportcard <scores.csv>")
           return 1
   ```

   A file named on the command line still wins. With no file named,
   `SCORES_FILE` is used, if it's set. With neither, the usage line is
   printed, as before.
2. Try it without Docker:

   ```bash
   (cd work/docker && SCORES_FILE=data/class-b.csv python -m reportcard)
   ```

   ```
   Mary Jackson (M.J.): 88, grade B
   Dorothy Vaughan (D.V.): 72, grade C
   Edsger Dijkstra (E.D.): 95, grade A
   Radia Perlman (R.P.): 59, grade F
   ```

3. Now the image. In the Dockerfile, set the default with `ENV`, and stop
   naming a file in `CMD`. Replace the last line, `CMD ["report", "scores.csv"]`,
   with these two:

   ```dockerfile
   ENV SCORES_FILE=/app/scores.csv
   CMD ["report"]
   ```

   With a file name in `CMD`, the file name would always win, and
   `SCORES_FILE` would never be read. And `CMD ["report", "$SCORES_FILE"]`
   doesn't work either (see *CMD: exec form and shell form*).
4. The data comes in through `-v` when the container runs, so it must never
   be built into the image. Add a line to `.dockerignore`:

   ```
   data
   ```

5. Build, then run it three ways:

   ```bash
   docker build -t reportcard work/docker
   docker run --rm reportcard
   docker run --rm -v "$PWD/work/docker/data:/data" -e SCORES_FILE=/data/class-b.csv reportcard
   docker run --rm -v "$PWD/work/docker/data:/data" -e SCORES_FILE=/data/nope.csv reportcard
   ```

   The first prints the sample report, from the `ENV` default. The second
   prints the report for `class-b.csv`, from **your** folder: the `-e`
   setting wins over the `ENV` default. The third prints
   `error: can't find /data/nope.csv`.

   If the second command prints `error: can't find /data/class-b.csv`
   instead, your folder isn't reaching the container: read *If `/data`
   looks empty* in [Folders: -v](#folders--v).
6. Check. The checks share a folder of their own with your image, with a CSV
   file of their own in it, and set `SCORES_FILE` to it.

That's every required task. Commit and push your work:

```bash
git add -A
git commit -m "docker: containerise the report"
git push
```

GitHub checks your work again when you push, with Docker on its own
computers.

### Task 5: Build a smaller image in two stages

This task is **optional**: the module is complete without it, and finishing
it earns a ⭐ on your progress page.

Your image carries uv, which it only needed while building. Make a second
Dockerfile, `work/docker/Dockerfile.small`, with two stages, that leaves uv
behind (see *Multi-stage builds*). Keep `Dockerfile` as it is: the checks
build both and compare them.

1. Make `work/docker/Dockerfile.small`. Its first stage, `build`, has the same
   lines as your `Dockerfile`, from `FROM` down to `RUN uv sync`, with
   ` AS build` at the end of the `FROM` line.
2. Its second stage starts again from `python:3.12-slim`, sets the `WORKDIR`,
   copies `/app/.venv` from the `build` stage to the same place, and then has
   the rest of your `Dockerfile`: the `ENV PATH=...` and
   `ENV SCORES_FILE=...` lines (an `ENV` line doesn't carry over from the
   first stage, so write both again), `COPY scores.csv .`, and `CMD`. No
   `pip install` and no uv in it.
3. Build it with `-f`, as the tag `small` of `reportcard`, and run it:

   ```bash
   docker build -f work/docker/Dockerfile.small -t reportcard:small work/docker
   docker run --rm -v "$PWD/work/docker/data:/data" -e SCORES_FILE=/data/class-b.csv reportcard:small
   ```

   The same report as before. The first stage's steps say `CACHED`: they're
   the same as your `Dockerfile`'s.
4. Compare the sizes:

   ```bash
   docker images reportcard
   ```

   ```
   IMAGE               ID             DISK USAGE   CONTENT SIZE   EXTRA
   reportcard:latest   add66c130d85        289MB         69.3MB
   reportcard:small    a4f62ef0b451        203MB         43.5MB
   ```

   (Your numbers will differ a little.) The small one is about 85 MB smaller
   on disk: no uv, and no uv cache.
5. Check, then commit and push:

   ```bash
   git add -A
   git commit -m "docker: a smaller image in two stages"
   git push
   ```

When you're done with the module, you can remove your images:
`docker rmi reportcard reportcard:small`.

## What you built

![A caravan parked beside a cottage shares one shelf of scrolls with it through a covered porch, and a brass tag on its door says which scroll to read; the explorer inside takes that scroll and sends out a sheet of light while the glass model in the cottage window stays unchanged, the way your reportcard container reads a CSV from the folder it shares with your computer and prints the report, leaving the image as it was.](images/what-you-built.webp)

A `reportcard` image, built from your own `Dockerfile` in layers, with uv
installed near the top and your code low down, so a change to your code
rebuilds only the last few. Every `docker run` makes a fresh container from it,
like the caravan by the cottage: it reads the class from the folder it shares
with your computer (`-v`), picks the file by `SCORES_FILE` (the tag on the
door, with an `ENV` default built in), prints the report, and is gone (`--rm`).
The image, like the glass model, never changes. If you did Task 5, you also
have a lighter image that left uv behind in its build stage.

**Something to think about:** your container prints a report and is gone in a
second, so nothing is lost when its copy of the files goes with it. Now
picture a database in a container that runs for months, and a web app in a
second container that needs to talk to it. Where should the database's data
live so that it outlives any one container, and how would the web app find
the database at all?
