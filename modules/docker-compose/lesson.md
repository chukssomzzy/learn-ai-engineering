# Multi-service apps with Docker Compose

> **This module is optional.** If you already use Docker Compose, skip it: it
> doesn't count toward your module total, and finishing it earns a ⭐. Later
> modules assume you can do everything in *Skip this module?* below, so read
> that list first and decide.

In *Databases and SQL* you kept a library in SQLite: one file, no server. Real
apps usually talk to a database **server** such as Postgres, which runs as its
own program. So now your app is two programs: the app, and the database. In
*Containers with Docker* you ran one container at a time with `docker run`. In
this module you'll run several containers together, with one file and one
command, using **Docker Compose**.

You'll get a small, ready-made **library app** running against a **Postgres**
database, both in containers. When you're done, `docker compose up -d` starts
it all, and the app already has books in it:

```
$ docker compose exec app python -m library list
1. Dune by Frank Herbert (1965)
2. Emma by Jane Austen (1815)
3. The Hobbit by J.R.R. Tolkien (1937)
```

Start the module now, so your files are ready while you read:

```bash
uv run course start docker-compose
```

All the code blocks in this module are commands for the **terminal**, or text
for a file (the block says which file). Lines under a command are what it
prints back. A block marked **Read, don't type yet** shows something you'll
do later, in the task it names.

## Skip this module?

Later modules that run several services together assume you can already:

- write a `compose.yaml` with several services, using `image:` or `build:`,
  `environment:` and `ports:`;
- keep passwords out of git with a `.env` file, `${VARIABLES}` and `.gitignore`;
- let one service reach another by its service name;
- make a service wait for a healthy database with `healthcheck:` and
  `depends_on:` with `condition: service_healthy`;
- use `docker compose up -d`, `ps`, `logs`, `exec` and `down` (and know what
  `down -v` deletes);
- keep data in a named volume, and seed a database from
  `/docker-entrypoint-initdb.d`.

If all of that is familiar, skip to the next module. If any of it isn't, stay.

## Before you start: is Docker running?

Check that Docker, and its Compose part, both answer:

```bash
docker info
docker compose version
```

`docker info` prints a long list of settings, and `docker compose version`
prints something like `Docker Compose version v2.39.1` (your numbers may
differ). The checks of this module need Compose **2.24 or newer**: a bigger
number, like 5.0, is fine, and an older one makes the checks stop and say so.
If instead you see `Cannot connect to the Docker daemon`,
`command not found`, or `'compose' is not a docker command`:

- **In a Codespace:** your Codespace may have been made before the course
  added Docker. Run `uv run course upgrade`, then open the Command Palette
  (Ctrl+Shift+P, or Cmd+Shift+P on a Mac) and choose **Codespaces: Rebuild
  Container**. Your files stay. When it's back, try `docker info` again.
- **On your own computer:** start Docker Desktop (or Colima, or the Docker
  service on Linux) and wait until `docker info` works. Docker Desktop
  includes Compose. On Linux, install the `docker-compose-plugin` package.

The checks for this module start real containers. If Docker isn't running,
they fail with a message that says so.

## Why several services

Your library app needs a database. With SQLite, the database was a file the
app opened itself. Postgres is different: it's a **server**, a program that
runs all the time and answers questions from other programs over the network.
The app connects to it, sends SQL, and gets rows back.

That's normal for real apps. A web shop might have a web app, a database, a
cache and a background worker: four programs. Each one is a **service**: a
program with one job, running in its own container.

You could start each container with `docker run`. But you'd have to type long
commands, in the right order, every time, with the same settings. Compose
writes all of that down in one file instead.

![Four different caravans, a serving caravan, an archive caravan, a frosty store caravan and a workshop caravan, draw into one ring around a single plan on a camp table, strings of lanterns join them, and an explorer rings one bell that lights them all at once, the way one compose.yaml describes several services that one command starts together on their own private network.](images/one-plan-one-camp.webp)

## What Compose replaces

In *Containers with Docker*, you'd start Postgres with a command like this
(read, don't type it):

```
docker run -d -e POSTGRES_PASSWORD=... -p 5432:5432 -v pgdata:/var/lib/postgresql/data postgres:16-alpine
```

Each flag is a setting: `-e` sets an **environment variable**, `-p`
publishes a **port**, `-v` attaches a **volume**. With two or three
containers, those commands get long, and you also need a network so the
containers can talk to each other.

**Docker Compose** is a tool that's part of Docker. You describe your services
in a file called `compose.yaml`, and Compose starts, stops and connects them
for you. The same settings appear in the file, with names instead of flags:
`environment:` instead of `-e`, `ports:` instead of `-p`, `volumes:` instead
of `-v`.

## Your first compose.yaml

Go to the module's folder. Every `docker compose` command in this module runs
there, because Compose looks for `compose.yaml` in the folder you're in. (In a
new terminal, `cd` there again first.)

```bash
cd work/docker-compose
```

Open `work/docker-compose/compose.yaml`. It only has comments so far. Replace
them with this, in `compose.yaml`:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
```

Line by line:

- `services:` starts the list of services. Everything else is indented under
  it.
- `db:` is the name of one service. You choose it. This one runs the database.
- `image: postgres:16-alpine` says which image to run: the official
  `postgres` image, with the **tag** `16-alpine`. The tag pins the version:
  Postgres 16, in a small (Alpine Linux) image. Without a tag you'd get
  `latest`, which changes whenever a new version comes out, so your app could
  break one day without you changing anything.
- `environment:` sets environment variables inside the container. The
  Postgres image reads `POSTGRES_PASSWORD` to set the password of its main
  user, `postgres`. It refuses to start without one.
- `${POSTGRES_PASSWORD}` is a **variable**. Compose replaces it with a value
  before it starts anything. Where that value comes from is in *Secrets: .env
  and .gitignore*, below. Don't run anything yet.

The file is written in **YAML**, a format for settings. Next, how YAML works.

## YAML: indentation matters

YAML shows what belongs to what by **indentation**: the spaces at the start
of a line. A line ending in a colon (like `db:`) owns the lines under it that
are indented further. Use 2 spaces per level:

```yaml
services:            # level 0: at the left edge
  db:                # level 1: 2 spaces, belongs to services
    image: postgres:16-alpine    # level 2: 4 spaces, belongs to db
    environment:                 # level 2
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}   # level 3: 6 spaces
```

(Everything after `#` is a comment, as in Python.) The rules that trip people
up:

- **Spaces only, never tabs.** A tab makes the file unreadable to YAML. Most
  editors turn Tab into spaces in `.yaml` files, but check if you see an error
  about a tab.
- **Same level, same column.** `image:` and `environment:` both belong to
  `db`, so they start in exactly the same column. One space off, and YAML
  either complains or puts the setting somewhere else.
- **A space after each colon:** `image: postgres:16-alpine`, not
  `image:postgres:16-alpine`.
- **Lists** are lines starting with `- `, like `- "8000:8000"`. You'll see
  them under `ports:` and `volumes:`.

If `db:` were at the left edge, it would no longer be inside `services:`, and
Compose would say the file is invalid. The checks explain mistakes like these
in plain words.

## Environment variables

An **environment variable** is a named piece of text that a program can read
when it starts. It's how containers get their settings without changing the
image: the same `postgres:16-alpine` image works with any password, because it
reads the password from `POSTGRES_PASSWORD`.

Under `environment:`, write each variable as `NAME: value`. (Compose also
accepts a list, `- NAME=value`, which means the same.)

In *Containers with Docker*, a Python program read one with
`os.environ.get("NAME")`. Your library app does exactly that: it reads
`DB_HOST` and `DB_PASSWORD` to know where Postgres is and how to log in. Open
`work/docker-compose/app/library/db.py` and look at `settings()`.

## Secrets: .env and .gitignore

A password is a **secret**: anyone who has it can get into your database.
`compose.yaml` is committed to git and pushed to GitHub, where your
repository is public. So the password must **not** be written in
`compose.yaml`.

That's what `${POSTGRES_PASSWORD}` is for. When you run `docker compose`, it
fills in each `${NAME}` from:

1. an environment variable with that name in your terminal, if there is one;
2. otherwise, a file called **`.env`** in the same folder as `compose.yaml`.

`.env` is a plain text file with one `NAME=value` per line. It holds your real
password, on your computer only. Your starter has a file called
`.env.example` showing what `.env` should contain:

```bash
cat .env.example
```

```
# Copy this file to .env and put your own password in .env:
#     cp .env.example .env
# .env.example is committed to git, so it only ever holds this placeholder.
# .env holds the real password, and git must ignore it (Task 1).
POSTGRES_PASSWORD=change-me
```

Make your own `.env` from it:

```bash
cp .env.example .env
```

Open `work/docker-compose/.env` (files starting with a dot are hidden in some
file lists, but the editor's Explorer shows them) and change `change-me` to a
password of your own. Leave no spaces around the `=`.

Pick a long, random password, not a word. Short, common passwords such as
`password` are the first ones anyone tries. This command makes a good one
(it prints 32 letters and numbers, like `9f2c1b7e4a8d03c65b1e7f29a4d8c013`):

```bash
openssl rand -hex 16
```

Copy what it prints into `.env`, so the line looks like
`POSTGRES_PASSWORD=9f2c1b7e4a8d03c65b1e7f29a4d8c013`. You never have to type
it: Compose reads it from `.env` every time.

Now tell git never to commit `.env`. A file called **`.gitignore`** lists
files git should ignore. Create `work/docker-compose/.gitignore` with this one
line in it:

```
.env
```

Check that git ignores `.env` now:

```bash
git check-ignore .env
```

```
.env
```

It prints the file's name back if git ignores it, and nothing if it doesn't.
So the rule is:

| File | Holds | Committed? |
|---|---|---|
| `compose.yaml` | the services, and `${POSTGRES_PASSWORD}` where the password goes | yes |
| `.env.example` | the variable names, with a placeholder value | yes |
| `.env` | your real password | **never** |
| `.gitignore` | `.env`, so git skips it | yes |

Whoever copies your project copies `.env.example` to `.env` and picks their
own password. When you push your work, GitHub runs the course's checks for
you. GitHub has no `.env` (it isn't committed), so the checks supply a
password of their own the same way: as an environment variable.

If `${POSTGRES_PASSWORD}` has no value (no `.env`, or a typo in the name),
Compose prints a warning that ends like this, and uses an empty value instead:

```
The "POSTGRES_PASSWORD" variable is not set. Defaulting to a blank string.
```

Postgres then refuses to start. Don't fix that by writing a default password
into `compose.yaml` (like `${POSTGRES_PASSWORD:-secret}`): that default would
be committed too.

## Running it: up, ps, logs, exec and down

Start your services:

```bash
docker compose up -d
```

`up` creates and starts every service in `compose.yaml`. `-d` ("detached")
runs them in the background, so you get your terminal back. The first time,
Docker downloads the `postgres:16-alpine` image, which takes a minute. Compose
prints a line for each step, ending with something like:

```
 ✔ Network docker-compose_default    Created
 ✔ Container docker-compose-db-1     Started
```

(The exact look depends on your Docker version.) Compose names things after
your **project**, which is the folder's name, `docker-compose`: the container
for the `db` service is `docker-compose-db-1`.

**See what's running** with `ps`:

```bash
docker compose ps
```

```
NAME                  IMAGE                COMMAND                  SERVICE   CREATED          STATUS          PORTS
docker-compose-db-1   postgres:16-alpine   "docker-entrypoint.s…"   db        10 seconds ago   Up 9 seconds    5432/tcp
```

`Up` means it's running. (Your times will differ.) If a service stopped,
`docker compose ps` leaves it out: add `-a` ("all") to see stopped ones too,
with a STATUS like `Exited (1)`.

**Read a service's output** with `logs`:

```bash
docker compose logs db
```

It prints everything Postgres has printed. The last line should be:

```
db-1  | 2026-12-08 13:34:56.447 UTC [1] LOG:  database system is ready to accept connections
```

(Your date and time will differ.) Add `-f` ("follow") to keep watching new
lines as they come, and press Ctrl+C to stop watching. When a service won't
start, its logs say why: look there first.

**Run a command inside a running service** with `exec`. The Postgres image
comes with `psql`, the Postgres command-line client:

```bash
docker compose exec db psql -U postgres -c "SELECT 1 + 1 AS answer;"
```

```
 answer 
--------
      2
(1 row)
```

`exec db` runs the rest of the line inside the `db` service's container.
`psql -U postgres` connects as the user `postgres`, and `-c "..."` runs one
SQL statement. It's the same SQL as in *Databases and SQL*. Inside its own
container, `psql` doesn't need the password.

If you just started the database, you may see this instead:

```
psql: error: connection to server on socket "/var/run/postgresql/.s.PGSQL.5432" failed: No such file or directory
	Is the server running locally and accepting connections on that socket?
```

The container is running, but Postgres inside it is still setting itself up.
Wait a few seconds and run the command again. (You'll fix this for good, for
the app, in *Start order: depends_on and health checks*.)

To type several SQL statements, leave off `-c` and you get psql's own prompt,
`postgres=#`. Type `\q` and press Enter to leave it.

**Stop everything** with `down`:

```bash
docker compose down
```

`down` stops and removes the project's containers and its network. Your
`compose.yaml` stays, so `docker compose up -d` brings it all back. `stop`
and `start` also exist: `stop` halts the containers without removing them,
and `start` runs them again.

## Images and build

A service gets its image in one of two ways:

- `image: postgres:16-alpine`: **download** a ready-made image, as for the
  database.
- `build: ./app`: **build** an image from the `Dockerfile` in the `app`
  folder, as `docker build` does. Use this for your own code.

Your starter has the library app ready in `work/docker-compose/app/`: a
`Dockerfile` (from `python:3.12-slim`), a `requirements.txt` that installs
`psycopg` (the Python library for talking to Postgres), and the app itself in
`library/`. You don't need to change any of it. `psycopg` is installed inside
the app's image, not on your computer: the image has everything the app needs.

**Read, don't type yet: you'll write this in Task 2.** The app service builds
its own image:

```yaml
  app:
    build: ./app
```

`docker compose up -d` builds the image the first time. After you change files
in `app/`, run `docker compose up -d --build` to build it again.

## Ports

A program in a container is on the container's own network. To reach it from
your computer (your browser, or `curl`), you **publish** a port, as `-p` did
with `docker run`. **Read, don't type yet: you'll write this in Task 2,**
under `app:`:

```yaml
    ports:
      - "8000:8000"
```

It's `"<port on your computer>:<port in the container>"`. The library app
listens on port 8000 inside its container, so the right-hand number must be
8000. The left-hand one is your choice: with `"8080:8000"`, you'd open
`http://localhost:8080`. Put the quotes around it: YAML reads some numbers
with a colon in them strangely.

Only one program at a time can use a port on your computer. If something else
already uses it (another project, or a server you started in an earlier
module), Docker stops with `port is already allocated` or
`address already in use`: see *Reading an error*.

The database doesn't need `ports:`: only the app talks to it, and that's
container to container, which needs no publishing. Next, how.

## Service names are hostnames

Compose puts all of a project's services on one private network, made just
for the project (the `docker-compose_default` you saw in the `up` output). On
that network, **each service's name is its hostname**: its address. From the
app's container, the database is simply at `db`, port 5432.

The app needs that address in `DB_HOST`. **Read, don't type yet: you'll write
this in Task 2:**

```yaml
    environment:
      DB_HOST: db
      DB_PASSWORD: ${POSTGRES_PASSWORD}
```

`DB_PASSWORD` uses the **same** variable as the database's
`POSTGRES_PASSWORD`, so the two always match.

The most common mistake here is `DB_HOST: localhost`. **localhost** means
"this computer", and inside a container that's the container itself. The
app's container has no Postgres in it, so the app can't connect:

```
Library app error: can't reach Postgres at localhost:5432. Inside the app container, localhost means the app container itself, and Postgres isn't in there. Set DB_HOST to the database service's name: DB_HOST: db.
```

The port is 5432, Postgres's own port in its container, whatever you put
under `ports:`. Publishing only adds a door from your computer; containers
talk to each other directly.

## Start order: depends_on and health checks

`docker compose up -d` starts every service at about the same time. A new
Postgres needs a few seconds to set itself up, but the app is ready in less
than one, and it connects straight away. So the app often tries too early,
and stops. **Read, don't type yet: you may see this in Task 2.** (You will if
the database was only just started. In Task 3 you'll make it happen.)

```bash
docker compose ps -a
```

```
NAME                   IMAGE                COMMAND                  SERVICE   CREATED         STATUS                     PORTS
docker-compose-app-1   docker-compose-app   "python -m library s…"   app       4 seconds ago   Exited (1) 3 seconds ago
docker-compose-db-1    postgres:16-alpine   "docker-entrypoint.s…"   db        4 seconds ago   Up 3 seconds               5432/tcp
```

and `docker compose logs app` says:

```
app-1  | Library app error: Postgres at db:5432 isn't accepting connections yet. It's probably still starting up: a new database takes a few seconds to set itself up. Make the app wait for it: a healthcheck on db, and depends_on with condition: service_healthy on app (Task 3).
```

Running `docker compose up -d` again starts the app, because by then Postgres
is ready. But "run it twice" isn't a fix. Two settings make the app wait.

![An archive caravan has arrived but its keeper is still shelving books and its roof lamp is dark, while a warden knocks at its door again and again and the serving caravan beside it stays dark and shut, the way depends_on with condition service_healthy keeps the app from starting until the db health check says Postgres is ready, not just running.](images/waiting-for-healthy.webp)

**A health check** is a command Docker runs inside a container, again and
again, to see if the program in it is ready. If the command succeeds, the
container is **healthy**. Postgres comes with `pg_isready`, a command that
asks Postgres whether it accepts connections. **Read, don't type yet: you'll
write this in Task 3.** Under `db:`:

```yaml
    healthcheck:
      test: ["CMD", "pg_isready", "-h", "localhost", "-U", "postgres"]
      interval: 2s
      timeout: 5s
      retries: 15
```

- `test:` is the command, as a list: `"CMD"`, then the command and its
  arguments, one per item.
- `interval: 2s` runs it every 2 seconds. Without it, Docker waits 30
  seconds between checks, so everything starts half a minute late.
- `timeout: 5s`: a check that takes longer counts as failed.
- `retries: 15`: after 15 failures in a row, the container is **unhealthy**.

Why `-h localhost`? The check runs inside the db container, where localhost
**is** the database's own container: that's right here. Without `-h`,
`pg_isready` asks through a file inside the container instead of the network,
and Postgres answers that while it's still setting itself up, before it lets
the app in.

**depends_on** says which services must be ready before this one starts.
**Read, don't type yet: you'll write this in Task 3.** Under `app:`:

```yaml
    depends_on:
      db:
        condition: service_healthy
```

`condition: service_healthy` means: start the app only once db's health check
passes. There's also a short form, `depends_on: [db]`, but it only waits for
db's **container** to start, not for Postgres in it to be ready. That's the
problem you started with, so use the long form.

With both in place, `docker compose up -d` waits for the database:

```
 ✔ Container docker-compose-db-1   Healthy
 ✔ Container docker-compose-app-1  Started
```

and `docker compose ps` shows `Up 2 seconds (healthy)` in db's STATUS.

## Named volumes: keeping the data

A container's files belong to that container. When `docker compose down`
removes the db container, every table and row in it goes too. Try it now,
with the db service you have running (if it isn't, run `docker compose up -d`
and wait a few seconds):

```bash
docker compose exec db psql -U postgres -c "CREATE TABLE notes (body TEXT);"
docker compose exec db psql -U postgres -c "INSERT INTO notes VALUES ('remember me');"
docker compose down
docker compose up -d
```

Wait a few seconds for Postgres to start, then ask for the note:

```bash
docker compose exec db psql -U postgres -c "SELECT * FROM notes;"
```

```
ERROR:  relation "notes" does not exist
LINE 1: SELECT * FROM notes;
                      ^
```

The new container started with an empty database. (In *Containers with
Docker*, `-v` shared a folder from your computer with a container: a **bind
mount**.) Compose can also keep the data in a **named volume**: storage that
Docker looks after, with a name, that lives on after the container is
removed. A new container that mounts the same volume finds the data where the
old one left it.

Postgres 16 keeps all its data in one folder: `/var/lib/postgresql/data`. So
you mount a named volume there. **Read, don't type yet: you'll write this in
Task 4.** Under `db:`:

```yaml
    volumes:
      - pgdata:/var/lib/postgresql/data
```

and at the bottom of `compose.yaml`, at the left edge, you **declare** the
volume, so Compose creates it:

```yaml
volumes:
  pgdata:
```

`pgdata` is a name you choose. The left side of the `-` line is the volume's
name, the right side is the folder in the container. (If the left side starts
with `./`, it's a folder on your computer instead: a bind mount.) A volume
you declare but don't mount anywhere does nothing.

Compose names the volume after the project, `docker-compose_pgdata`.
**Read, don't type yet: after Task 4,** this lists it:

```bash
docker volume ls --filter name=docker-compose
```

```
DRIVER    VOLUME NAME
local     docker-compose_pgdata
```

Now there are two ways to stop:

| Command | Containers and network | Named volumes (your data) |
|---|---|---|
| `docker compose down` | removed | **kept** |
| `docker compose down -v` | removed | **deleted** |

`down -v` is how you start over with an empty database. It can't be undone,
so only use it when you mean it.

## Seeding a database

**Seeding** a database means filling a new, empty database with some starting
data, such as sample books. The Postgres image has a way to do it: when it
starts with an **empty** data folder, it runs every file it finds in the
folder `/docker-entrypoint-initdb.d`, in name order. Files ending in `.sql`
are run as SQL.

Your starter has a `seed` folder for this, with one file already in it,
`seed/01-tables.sql`. It creates the same `books` table the app creates:

```sql
CREATE TABLE IF NOT EXISTS books (
    id SERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    author TEXT NOT NULL,
    year INTEGER
);
```

It's the table from *Databases and SQL*, in Postgres's words: `SERIAL` numbers
each new row, as `INTEGER PRIMARY KEY` did in SQLite. `IF NOT EXISTS` makes it
harmless for the app to create the same table again later.

To give the db container your `seed` folder, bind-mount it at
`/docker-entrypoint-initdb.d`. **Read, don't type yet: you'll write this in
Task 5.** Under db's `volumes:`:

```yaml
      - ./seed:/docker-entrypoint-initdb.d:ro
```

`./seed` starts with `./`, so it's the `seed` folder next to `compose.yaml`
(without the `./`, Compose would think `seed` is the name of a volume). `:ro`
means read-only: the container can read the files, not change them.

The catch: **the seed files only run when the database is empty.** Once the
`pgdata` volume has data in it, Postgres skips them, even if you add new
files. To run them again, delete the volume and start over. **Read, don't
type yet: you'll do this in Task 5:**

```bash
docker compose down -v
docker compose up -d
```

So if your seed books don't show up, that's usually why.

## Reading an error

When something goes wrong, three commands tell you most of what you need
(keep them for later: `logs app` only works once you have an app service, in
Task 2):

```bash
docker compose ps -a
docker compose logs app
docker compose logs db
```

`ps -a` shows which service stopped (`Exited`), and its logs say why. The
errors you're most likely to meet:

- `The "POSTGRES_PASSWORD" variable is not set. Defaulting to a blank string.`
  There's no `.env` in this folder, or the name in it doesn't match. Then
  `docker compose logs db` says `Database is uninitialized and superuser
  password is not specified`. Check that you're in `work/docker-compose`,
  and that `.env` has `POSTGRES_PASSWORD=...`.
- `port is already allocated` (`Bind for 0.0.0.0:8000 failed`), or
  `address already in use`. Another program already uses that port on your
  computer: maybe another project that's still up (stop it with
  `docker compose down` in its folder), or a server from an earlier module.
  Stop it, or change the left-hand number in `ports:`.
- `password authentication failed for user "postgres"`. The app's password
  doesn't match the database's. Postgres reads `POSTGRES_PASSWORD` **only**
  the first time it sets up its data folder. If you changed the password in
  `.env` after that, the database still has the old one: `docker compose down
  -v` (this deletes the data), then `docker compose up -d`.
- `yaml: line 4: mapping values are not allowed in this context`, or another
  message with `yaml:` in it. An indentation or colon mistake on or just above
  that line: see *YAML: indentation matters*.
- `service "app" is not running`, from `docker compose exec app ...`. The app
  stopped: read `docker compose logs app`. The library app always starts its
  errors with `Library app error:` and says what to change.
- `psql: error: connection to server on socket ... failed: No such file or
  directory`. Postgres is still starting: wait a few seconds and try again.

The checks read the same logs for you, and explain what they find.

## Your project

You'll run the **library app on Postgres**, with Compose. Each task adds to
the same file, `work/docker-compose/compose.yaml`. When you're done, one
`docker compose up -d` starts a database that already has sample books, waits
until it's ready, then starts the app, and your books survive a restart.

You started the module at the top of this lesson. (If not, run
`uv run course start docker-compose` now.)

**First, the quiz.** Answer the questions in `work/docker-compose/quiz.yaml`,
then check it:

```bash
uv run course check docker-compose
```

The project is only graded once the quiz passes, so do this first. Wrong
answers come with a link to the section to re-read.

**How every task works.** Edit `work/docker-compose/compose.yaml` (and, in
Task 5, a file in `seed/`). After each task, **save** the file, **try** it
yourself with `docker compose up -d` and the commands the task gives, then
**check**:

```bash
uv run course check docker-compose
```

The check works from any folder of the course. It first reads your files and
explains what it finds without starting anything. Then it starts its **own**
copy of your services, under a different project name and with its own
password, asks the app some questions, and removes its copy again. It never
touches your containers or your data. (If you stop a check with Ctrl+C, its
copy may be left behind: the next check removes it.) The first check
downloads and builds images, so it can take a few minutes; later ones take
under a minute.

When you've finished for the day, run `docker compose down` in
`work/docker-compose`, so your containers aren't left running.

### Task 1: Run Postgres with Compose

Run Postgres as the `db` service, with its password kept out of git.

1. If you followed the lesson, you've done most of this already. In
   `compose.yaml`, write the `db` service from *Your first compose.yaml*.
2. Make your `.env` and `.gitignore` as in *Secrets: .env and .gitignore*:
   `cp .env.example .env`, put your own password in `.env`, and put the line
   `.env` in `work/docker-compose/.gitignore`. Leave `.env.example` as it is.
3. Start it, and check that Postgres answers (wait a few seconds after `up`):

   ```bash
   docker compose up -d
   docker compose ps
   docker compose exec db psql -U postgres -c "SELECT 1 + 1 AS answer;"
   ```

4. Check, then commit. Before you commit, run `git add -A` and then
   `git status`: the new files it lists include `compose.yaml` and
   `.gitignore`, but **not** `.env`. Then commit:

   ```bash
   git commit -m "docker-compose: run Postgres with Compose"
   ```

### Task 2: Add the app service

Add the library app as a second service, `app`, that talks to `db`.

1. Under `services:`, after the `db` service, add an `app` service. Indent
   `app:` exactly like `db:` (2 spaces). Under it:
   - `build: ./app`, so Compose builds the app's image (*Images and build*);
   - `environment:` with `DB_HOST: db` and `DB_PASSWORD: ${POSTGRES_PASSWORD}`
     (*Service names are hostnames*);
   - `ports:` with `- "8000:8000"` (*Ports*).
2. Start it. Compose builds the app's image first, which takes a minute the
   first time:

   ```bash
   docker compose up -d
   docker compose ps -a
   ```

   If the app shows `Exited (1)`, read `docker compose logs app`. (The db
   from Task 1 may still be running. Then the app starts fine and you won't
   see this. That's OK.) If it says
   Postgres `isn't accepting connections yet`, the app started too early (as
   in *Start order: depends_on and health checks*): run `docker compose up -d`
   once more. Task 3 fixes that for good. Any other `Library app error:`
   says what to change in `compose.yaml`.
3. Add a book, and list the books, with the app's own commands:

   ```bash
   docker compose exec app python -m library add "Dune" "Frank Herbert" 1965
   docker compose exec app python -m library list
   ```

   ```
   Added book 1: Dune by Frank Herbert (1965)
   1. Dune by Frank Herbert (1965)
   ```

   (If you added books before, your numbers will be higher.)
4. The app is also a small web server. Open `http://localhost:8000/books` in
   your browser (in a Codespace: the **Ports** tab next to the terminal, and
   the globe icon by port 8000), or in the terminal:

   ```bash
   curl http://localhost:8000/books
   ```

   ```
   [
     {
       "id": 1,
       "title": "Dune",
       "author": "Frank Herbert",
       "year": 1965
     }
   ]
   ```

   If you see a different answer, another program on your computer may be
   using port 8000 (a server from an earlier module, say). Stop it, or change
   the port line to `"8001:8000"`, run `docker compose up -d` again, and open
   `http://localhost:8001/books` instead.
5. Check, then commit:

   ```bash
   git add -A
   git commit -m "docker-compose: add the app service"
   ```

### Task 3: Wait for a healthy database

Make `docker compose up -d` start the app only once Postgres is ready.

1. Under `db:`, add the `healthcheck:` from *Start order: depends_on and
   health checks*. Indent `healthcheck:` like `image:` (4 spaces).
2. Under `app:`, add `depends_on:` with `db:` under it and
   `condition: service_healthy` under that.
3. Start over from scratch, so you see the wait happen:

   ```bash
   docker compose down
   docker compose up -d
   docker compose ps
   ```

   `up` now shows db `Healthy` before the app `Started`, and `ps` shows both
   `Up`, with `(healthy)` for db.
4. Check. This is the last required task.

That's every required task. Commit and push your work:

```bash
git add -A
git commit -m "docker-compose: wait for a healthy database"
git push
```

GitHub checks your work again when you push, with Docker on its own
computers.

### Task 4: Keep the data in a named volume

*Optional.* Make your books survive `docker compose down`.

1. Without a volume, books disappear. Try it: add a book, then `down` and
   `up -d`, then list the books. The list says `No books yet.`
2. Add the named volume from *Named volumes: keeping the data*: the
   `volumes:` line under `db:`, and the `volumes:` section at the bottom of
   `compose.yaml`.
3. Try again: `docker compose up -d`, add a book, `docker compose down`,
   `docker compose up -d`, and list the books. This time it's still there.
4. Check, then commit:

   ```bash
   git add -A
   git commit -m "docker-compose: keep the data in a named volume"
   ```

### Task 5: Seed the database with sample books

*Optional.* Make a brand-new database start with sample books in it.

1. Create `work/docker-compose/seed/02-books.sql`. Postgres runs the seed
   files in name order, so `02-books.sql` runs after `01-tables.sql` has made
   the table. In it, add at least 3 books, with one `INSERT`:

   ```sql
   INSERT INTO books (title, author, year) VALUES
       ('Dune', 'Frank Herbert', 1965),
       ('Emma', 'Jane Austen', 1815),
       ('The Hobbit', 'J.R.R. Tolkien', 1937);
   ```

   (Postgres writes text in single quotes, like SQLite.) Use your own books
   if you like.
2. Under db's `volumes:`, add the seed folder, as in *Seeding a database*.
   Your whole `compose.yaml` now looks like this. (If you skipped Task 4,
   it also has Task 4's two `volumes:` parts: add them too.)

   ```yaml
   services:
     db:
       image: postgres:16-alpine
       environment:
         POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
       healthcheck:
         test: ["CMD", "pg_isready", "-h", "localhost", "-U", "postgres"]
         interval: 2s
         timeout: 5s
         retries: 15
       volumes:
         - pgdata:/var/lib/postgresql/data
         - ./seed:/docker-entrypoint-initdb.d:ro

     app:
       build: ./app
       environment:
         DB_HOST: db
         DB_PASSWORD: ${POSTGRES_PASSWORD}
       ports:
         - "8000:8000"
       depends_on:
         db:
           condition: service_healthy

   volumes:
     pgdata:
   ```

3. Your database already has data (from the earlier tasks), so Postgres would
   skip the seed files. Start over with an empty database, then list the
   books:

   ```bash
   docker compose down -v
   docker compose up -d
   docker compose exec app python -m library list
   ```

   ```
   1. Dune by Frank Herbert (1965)
   2. Emma by Jane Austen (1815)
   3. The Hobbit by J.R.R. Tolkien (1937)
   ```

4. Check. Then `docker compose down`, and commit and push your work:

   ```bash
   git add -A
   git commit -m "docker-compose: seed the database with sample books"
   git push
   ```

## What you built

![A small camp of exactly two caravans inside a hedge: a visitor comes through the only gate to the serving caravan, which hands out a book, while the archive caravan beside it, joined by lanterns, sits over an old stone cellar that other caravans have parked over before, the way your app answers on port 8000, finds the db by its name, and keeps the books in a volume that outlives any one container.](images/what-you-built.webp)

A library app on Postgres, from one `compose.yaml`: two services, like the two
caravans in the camp. `app`, built from `./app`, is the serving caravan, the
only one with a gate to the road (`"8000:8000"`). `db`, the official
`postgres:16-alpine` image, is the archive caravan behind it: the app reaches
it by its service name, `db`, along the lanterns of the project's own network,
with a password that comes from `.env`, which git never sees. One `docker
compose up -d` starts db, waits for its health check to pass, and only then
starts the app. If you did Task 4, the books live in the `pgdata` volume, the
cellar under the archive caravan, which outlasts any one db container. If you
did Task 5 too, a brand-new cellar starts with your sample books on its
shelves.

**Something to think about:** `depends_on` only matters while things start.
Picture Postgres restarting an hour later, while the app is busy answering:
nothing holds the app back now, and its queries fail until the database is
back. Should the app stop and let something start it again, wait and retry on
its own, or answer with an error straight away, and what would you want
someone using the app to see in those few seconds?
