# Vector databases

In *Embeddings and search* you searched the course's lessons by meaning: you
turned each chunk of text into a vector, kept the vectors in a numpy table in
memory, and compared a question's vector with all of them. That works for a
few hundred chunks on your own computer. It stops working when the chunks
number in the millions, when several programs must search the same chunks,
when the chunks must survive a restart, or when you want "only the Python
lessons" as well as "most similar".

A **vector database** is a database that stores vectors next to your other
data and finds the nearest ones quickly. In this module you'll move your
search into one: **Postgres** (the database from *Databases and SQL* and
*Multi-service apps with Docker Compose*) with the **pgvector** extension,
running in Docker. When you're done:

```bash
uv run python work/llm-vector-db/search.py "How do I undo a commit?" --track Python
```

```
0.69  python-errors#52      Errors and exceptions
0.66  python-errors#49      Errors and exceptions
0.63  python-errors#25      Errors and exceptions
0.62  python-testing#27     Testing with pytest
0.62  python-dicts#30       Dictionaries and sets
```

and a model turns a request in plain words into that kind of search for you:

```
Python only, please: how do I catch an error?
  query: 'catch an error', track: 'Python'
  0.81  python-errors#13      Errors and exceptions
  0.75  python-errors#11      Errors and exceptions
  0.75  python-errors#26      Errors and exceptions
```

This module builds on *Embeddings and search* (vectors, cosine similarity,
chunks), *Multi-service apps with Docker Compose* (`compose.yaml`, `.env`,
health checks, named volumes) and *Structured output* (`response_format` and
Pydantic schemas). Docker Compose is an optional module in the Python track,
but this track needs Docker working: if you skipped it, read its *Your first
compose.yaml* to *Named volumes: keeping the data* sections first.

Start the module now, so your files are ready while you read:

```bash
uv run course start llm-vector-db
```

It also installs PyTorch and sentence-transformers if they aren't there yet,
as *Embeddings and search* did, and tells you how big they are. (On an
Intel Mac it can't: PyTorch no longer runs there. Use a GitHub Codespace
instead, as *Embeddings and search* explains.) Then run
`uv run course models` now. If the embedding model is already there, it does
nothing.

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt. The lines under
  it are what Python shows back.
- Commands like `uv ...` or `docker ...` with no `>>>` in front: type them in
  the **terminal**, in the course folder. If you see `>>>`, type `exit()`
  first.
- Other code blocks: code for a file.

## What a vector database adds

Your numpy search did one thing: compare the question with every vector, and
sort. A vector database does that too, and adds what a real application
needs:

- **It keeps the data.** The vectors are stored on disk. Restart your program,
  or your computer, and they're still there: nothing is embedded twice.
- **Many programs share it.** A web app, a nightly job and your own scripts can
  all read and write the same chunks at once, over the network.
- **Indexes make it fast.** Comparing a question with every vector is fine for
  a few thousand. For millions, the database builds an **index**: a structure
  that finds the nearest vectors without looking at them all (see *Indexes*,
  below).
- **Metadata filters.** Each vector sits in a row with other columns: which
  lesson, which track, a date, an owner. A search can say "most similar, but
  only where `track = 'Python'`".
- **Updates.** When a lesson changes, you replace its chunks, and every
  program sees the new ones straight away.

![Every star in a library observatory's dome is tied by its own thread of light to its own drawer in a great brass cabinet, where a blank page and a coloured ribbon tag wait beside it, while the owl and a few small explorers read at once: a vector database keeps each vector together with its text and metadata, kept safe and shared.](images/star-register.webp)

There are databases made only for vectors, like **Qdrant**, Weaviate, Milvus
and Pinecone. Qdrant is open source and runs in Docker the same way this
module runs Postgres; it calls a row a **point** and the extra columns its
**payload**. This course uses **Postgres with pgvector** instead: it's the
database you already know, with SQL you already know, and many companies keep
their vectors in the Postgres they already run. The ideas (vectors, an
approximate index, filters on metadata) are the same everywhere.

## pgvector: vectors inside Postgres

**pgvector** is an extension: a package that adds to what Postgres can do. It
adds a column type, `vector(384)`, a list of 384 numbers, plus ways to compare
two vectors and to index them.

The easiest way to get Postgres with pgvector is the
`pgvector/pgvector:pg17` image on Docker Hub: Postgres 17 with pgvector
already installed, version 1.0.0 or later (the tag follows new pgvector
releases). The extension is installed in the image, but each database must
still turn it on once, with SQL:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

`IF NOT EXISTS` makes it safe to run again: the second time, it does nothing.

## Start the fake model

Task 4 asks a model to plan each search. Until then you don't need it, but
start it now so it's ready. It needs a terminal of its own, because it keeps
running until you stop it.

1. Open a **second terminal**: click the `+` in the terminal panel.
2. In it, in the course folder, run:

   ```bash
   uv run course fake-llm llm-vector-db
   ```

   You'll see:

   ```
   Fake model server for llm-vector-db, with course-model
     OpenAI-compatible base URL: http://127.0.0.1:8100/v1
     Anthropic-style messages:   http://127.0.0.1:8100/v1/messages
     Any key that isn't empty works, for example course-test-key. It never calls a real model.
   Ready: http://127.0.0.1:8100/v1  (press Ctrl+C to stop it)
   ```

3. Leave it running, and go back to your **first** terminal.

If it says `Port 8100 is already in use`, a fake model is already running in
another terminal, maybe one from an earlier module. The message says which
module it serves, and so does the first line in that terminal:

- **`llm-vector-db`**: it's this module's. Use that one.
- **Another module**: its recorded replies are for that module. Click in its
  terminal, press **Ctrl+C**, and run the command above again.
- If you can't find it, run this one on another port:
  `uv run course fake-llm llm-vector-db --port 8101`, and change `8100` to
  `8101` in `LLM_BASE_URL` in `work/llm-vector-db/.env`.

## Your .env file

Your code and Docker Compose both read settings from
`work/llm-vector-db/.env`. The starter has an example. Copy it, in the course
folder:

```bash
cp work/llm-vector-db/.env.example work/llm-vector-db/.env
```

```
LLM_BASE_URL=http://127.0.0.1:8100/v1
LLM_API_KEY=course-test-key
LLM_MODEL=course-model

POSTGRES_PASSWORD=change-me
DB_PORT=5433
DATABASE_URL=postgresql://postgres:${POSTGRES_PASSWORD}@127.0.0.1:${DB_PORT}/postgres
```

(The file has a few comment lines too.) The first three point at the fake
model. The last three are the database's:

- `POSTGRES_PASSWORD`: the password of the database's main user, `postgres`.
  Open `work/llm-vector-db/.env` and change `change-me` to a long random one.
  This command makes one (32 letters and digits):

  ```bash
  openssl rand -hex 16
  ```

  Use only letters and digits: `DATABASE_URL` below is an address, and signs
  like `@`, `/` or `:` in a password would break it.
- `DB_PORT`: the port on your computer where the database answers. Postgres's
  usual port is 5432; this module uses 5433, so it never clashes with another
  Postgres you may have running.
- `DATABASE_URL`: the address your Python code connects to, in one line:
  `postgresql://<user>:<password>@<host>:<port>/<database>`. The `${...}`
  parts are filled in from the two lines above it, so you only change the
  password once. (Both `python-dotenv` and Docker Compose fill in `${NAME}` in
  a `.env` file.)

A `.env` must **never** be committed: this one holds your password now, and
the other `.env`, at the top of the course folder, will hold your real key
(Task 4). The `.gitignore` at the top of the course folder has a line `.env`,
which covers a `.env` in any folder. Check that Git ignores yours:

```bash
git check-ignore -v work/llm-vector-db/.env
```

```
.gitignore:21:.env	work/llm-vector-db/.env
```

If it prints nothing, put a line `.env` back in the `.gitignore` at the top of
the course folder. `.env.example` is committed, so it only ever holds the
placeholders.

The checks never read your `.env`: they start a database of their own, with a
password and a port they choose, and hand its address to your code as
`DATABASE_URL`.

## Running pgvector with Compose

Open `work/llm-vector-db/compose.yaml`. It only has comments so far. Here's
the whole file you'll write in Task 1:

```yaml
services:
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

Most of it you know from *Multi-service apps with Docker Compose*:

- One service, called `db`, running the `pgvector/pgvector:pg17` image.
- `POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}`: Compose fills in the password
  from `.env`, so it's never written in `compose.yaml`, which you commit.

The next three sections explain the rest.

### The port from .env

In the Docker Compose module, only the app talked to Postgres, inside Docker's
own network, so Postgres needed no port on your computer. Here your Python
code runs **on your computer**, outside Docker, so the database needs one:

```yaml
    ports:
      - "127.0.0.1:${DB_PORT}:5432"
```

Read it right to left: Postgres listens on port **5432 inside the container**;
Docker makes it reachable on port **`${DB_PORT}` on your computer** (5433,
from `.env`); and only at the address **127.0.0.1**, your own computer, so
nobody else on your network can reach it. Without `127.0.0.1:`, Docker opens
the port on every network your computer is on.

### A named volume for the data

Postgres 17 keeps its data in `/var/lib/postgresql/data` inside the container.
A **named volume** keeps that folder after the container is removed, so your
table survives `docker compose down`:

```yaml
    volumes:
      - pgdata:/var/lib/postgresql/data
```

and, at the bottom, at the left edge, the volume is declared:

```yaml
volumes:
  pgdata:
```

`docker compose down -v` (with `-v`) deletes the volume too, and everything in
it: use it when you want to start again from nothing.

### A health check

Postgres takes a few seconds to start the first time. A **health check** tells
Docker how to ask whether it's ready: `pg_isready` asks Postgres if it accepts
connections, every 2 seconds. `docker compose up -d --wait` then waits until
the database is **healthy** before it gives you back your prompt, so your
next command never meets a database that's still starting.

### Running it

Compose looks for `compose.yaml` in the folder you're in. To run every command
from the course folder, tell it where the file is, with `-f`:

```bash
docker compose -f work/llm-vector-db/compose.yaml up -d --wait
```

Compose then also reads the `.env` next to `compose.yaml`, and names the
project after that folder, `llm-vector-db`. It downloads the image the first
time (about 170 MB). The last line says:

```
 Container llm-vector-db-db-1 Healthy
```

Check it:

```bash
docker compose -f work/llm-vector-db/compose.yaml ps
```

The STATUS column says `Up ... (healthy)`, and PORTS says
`127.0.0.1:5433->5432/tcp`. Now talk to Postgres with `psql`, its own
command-line program, which runs inside the container (`exec db` means "run
this in the db service"):

```bash
docker compose -f work/llm-vector-db/compose.yaml exec db psql -U postgres -c "CREATE EXTENSION IF NOT EXISTS vector;"
```

```
CREATE EXTENSION
```

```bash
docker compose -f work/llm-vector-db/compose.yaml exec db psql -U postgres -c "SELECT extversion FROM pg_extension WHERE extname = 'vector';"
```

```
 extversion 
------------
 1.0.0
(1 row)
```

A newer image may show a later version. A database keeps the pgvector
version it was created with, even when a newer image runs it:
`ALTER EXTENSION vector UPDATE;` moves it to the image's version.

To stop it, `docker compose -f work/llm-vector-db/compose.yaml down`. Your data
stays in the volume, and comes back with the next `up`. Docker Desktop (or
your Codespace) must be running for any of this: if `docker` says it can't
connect, start it and wait a minute.

## Connecting from Python

Python talks to Postgres with **psycopg** (version 3; the package is
`psycopg`), already in the course's environment:

```python
conn = psycopg.connect(database_url(), autocommit=True)
```

- `database_url()` is in your starter: it gives back `DATABASE_URL` from
  `.env`.
- `autocommit=True` saves each statement as soon as it runs. Without it,
  psycopg opens a **transaction** (see *Updating a lesson*) and nothing is
  saved until you call `conn.commit()`.
- `conn.execute(sql)` runs one SQL statement, and gives back a cursor:
  `.fetchone()` gives the next row, `.fetchall()` all of them, each as a
  tuple.

Postgres knows the `vector` type now, but psycopg doesn't: it would hand you a
vector as text, `'[1,2,3]'`, and wouldn't know how to send a numpy array.
The **pgvector** Python package teaches it, one connection at a time:

```python
from pgvector.psycopg import register_vector

register_vector(conn)
```

After it, numpy arrays go to Postgres as vectors, and vectors come back as
`Vector` objects. `register_vector` looks the type up in the database, so the
extension must exist first: run `CREATE EXTENSION` on the connection, **then**
`register_vector`. That's your `connect()` in Task 2:

```python
def connect():
    conn = psycopg.connect(database_url(), autocommit=True)
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    register_vector(conn)
    return conn
```

Once you've written it, try it with `python -i` (see *Try your function*):

```python
>>> conn = connect()
>>> conn.execute("SELECT '[1,2,3]'::vector").fetchone()[0]
Vector([1.0, 2.0, 3.0])
```

`'[1,2,3]'::vector` is a vector written in SQL: `::` turns the text into a
`vector`. Without `register_vector`, the same line gives back the text
`'[1,2,3]'`. A `Vector` has `.to_numpy()` and `.to_list()` to turn it back.

## The chunks table

Each chunk becomes one row. The table has a column for each key of a chunk
dict, plus its embedding:

```sql
CREATE TABLE IF NOT EXISTS chunks (
    id        text PRIMARY KEY,
    lesson    text NOT NULL,
    title     text NOT NULL,
    track     text NOT NULL,
    text      text NOT NULL,
    embedding vector(384) NOT NULL
);
```

- `id text PRIMARY KEY`: the chunk's id, like `git-undo#8`. A primary key is
  unique: the same id can't be inserted twice.
- `NOT NULL` on every column: a chunk with a missing piece is refused.
- `vector(384)`: exactly 384 numbers, the size of `bge-small-en-v1.5`'s
  vectors. A vector of any other length is refused, so a mix-up between
  models is caught at once.
- `track`: the metadata you'll filter on. The corpus has three tracks, spelled
  exactly `Git essentials`, `Git, going deeper` and `Python`.

The later modules *Retrieval-augmented generation (RAG)* and *Evals 1: test
sets and metrics* use the same columns, so keep them exactly as they are.

## Indexes: exact and approximate search

Without an index, Postgres finds the nearest chunks the way your numpy code
did: it computes the distance to **every** row and sorts. That's **exact**
search, and it's slow once there are millions of rows.

An **approximate nearest-neighbour** (ANN) index finds almost the nearest
rows, much faster, by not looking at most of them. pgvector has two kinds;
this course uses **HNSW** (Hierarchical Navigable Small World). It links each
vector to a few of its neighbours, in layers, like a road map with motorways
on top and small streets below. A search starts on the motorways, gets close
fast, and walks the small streets to the nearest few. "Approximate" means it
can now and then miss one of the true nearest rows, in exchange for speed.

![Stars in a library observatory are linked by long golden threads high up and short silver threads below, and the owl glides along a high thread, then hops a few short ones to reach the explorer's question, passing by thousands of stars it never visits: an HNSW index gets near fast without measuring every vector.](images/roads-across-the-sky.webp)

```sql
CREATE INDEX IF NOT EXISTS chunks_embedding_idx
    ON chunks USING hnsw (embedding vector_cosine_ops);
```

`vector_cosine_ops` says which distance the index is built for: cosine. An
index only helps a query that sorts by **its** distance, so a cosine index and
a query with `<=>` (cosine distance, see *Nearest neighbours in SQL*) go
together. pgvector's README also says the `ORDER BY` must be the distance
operator itself, smallest first, with a `LIMIT`.

**At 256 rows, Postgres doesn't use it.** Postgres plans each query, and for a
table this small, reading every row is cheaper than the index. `EXPLAIN`, put
in front of a query, shows the plan instead of running it (`COSTS OFF` leaves
out Postgres's cost estimates, which differ from one computer to the next).
Once your table is filled (Task 2), try it on the 5 chunks nearest to
`git-undo#8`:

```bash
docker compose -f work/llm-vector-db/compose.yaml exec db psql -U postgres -c "EXPLAIN (COSTS OFF) SELECT id FROM chunks ORDER BY embedding <=> (SELECT embedding FROM chunks WHERE id = 'git-undo#8') LIMIT 5;"
```

```
                          QUERY PLAN                          
--------------------------------------------------------------
 Limit
   InitPlan 1
     ->  Index Scan using chunks_pkey on chunks chunks_1
           Index Cond: (id = 'git-undo#8'::text)
   ->  Sort
         Sort Key: ((chunks.embedding <=> (InitPlan 1).col1))
         ->  Seq Scan on chunks
(7 rows)
```

Read it from the bottom up. The `InitPlan` lines fetch `git-undo#8`'s vector
once, using the primary key's index. Then `Seq Scan on chunks` reads every
row, `Sort` sorts them by distance, and `Limit` keeps 5. That's exact search.

To see the HNSW index at work, tell Postgres to avoid reading every row when it
can (`SET enable_seqscan = off`, for this one command only):

```bash
docker compose -f work/llm-vector-db/compose.yaml exec db psql -U postgres -c "SET enable_seqscan = off; EXPLAIN (COSTS OFF) SELECT id FROM chunks ORDER BY embedding <=> (SELECT embedding FROM chunks WHERE id = 'git-undo#8') LIMIT 5;"
```

```
SET
                       QUERY PLAN                        
---------------------------------------------------------
 Limit
   InitPlan 1
     ->  Index Scan using chunks_pkey on chunks chunks_1
           Index Cond: (id = 'git-undo#8'::text)
   ->  Index Scan using chunks_embedding_idx on chunks
         Order By: (embedding <=> (InitPlan 1).col1)
(6 rows)
```

No `Sort` now: `Index Scan using chunks_embedding_idx` walks the HNSW index
and hands back rows nearest first. With tens of thousands of rows, Postgres
picks this plan by itself. Take `EXPLAIN (COSTS OFF)` out of both commands to
run the queries: here both give the same 5 chunks, but on a big table the
approximate one can now and then miss one. You create the index now because
it costs nothing at this size, and it's what a real table needs.

HNSW has settings. When you build it, `m` (how many neighbours each vector
links to, 16 by default) and `ef_construction` (how many candidates it
weighs while linking, 64) trade build time and size for a better map. When you
search, `hnsw.ef_search` (40 by default) is how many candidates it keeps:
raise it with `SET hnsw.ef_search = 100;` and recall goes up, speed down.
pgvector's other index, **IVFFlat**, splits the vectors into groups (`lists`)
and searches only the nearest few groups (`ivfflat.probes`). It builds faster
and uses less memory, but it should be built after the data is loaded, and
it usually finds fewer of the true nearest rows at the same speed.

## Inserting many rows at once

Embed the chunks first, all at once: `embed()` takes a list and gives back one
row of 384 numbers per text. Giving it the whole list is much faster than
calling it once per chunk, because the model works on many texts together.

Then insert all the rows in one go. A cursor's **`executemany`** runs one
`INSERT` with many rows of values, and psycopg sends them together instead of
waiting for an answer after each one:

```python
vectors = embed([chunk["text"] for chunk in chunks])
rows = [(chunk["id"], chunk["lesson"], chunk["title"], chunk["track"], chunk["text"], vector)
        for chunk, vector in zip(chunks, vectors)]
with conn.cursor() as cur:
    cur.executemany(
        "INSERT INTO chunks (id, lesson, title, track, text, embedding) "
        "VALUES (%s, %s, %s, %s, %s, %s)",
        rows,
    )
```

- `zip(chunks, vectors)` pairs each chunk with its own vector.
- Each `%s` is a **placeholder**: psycopg puts the row's values there, in
  order, safely (see *Values go in placeholders*). The vector is a numpy array,
  and `register_vector` makes it a `vector`.
- `with conn.cursor() as cur:` opens a cursor and closes it at the end.

For far bigger loads, Postgres's `COPY` is faster still; pgvector-python has an
example of it. `executemany` is plenty for 256 rows.

## Nearest neighbours in SQL

pgvector adds operators that compare two vectors:

| Operator | Gives | Index ops |
|---|---|---|
| `<=>` | the **cosine distance**: 1 minus the cosine similarity | `vector_cosine_ops` |
| `<->` | the Euclidean (L2) distance, the straight-line distance | `vector_l2_ops` |
| `<#>` | the **negative** inner product (dot product) | `vector_ip_ops` |

Try them at `psql`:

```bash
docker compose -f work/llm-vector-db/compose.yaml exec db psql -U postgres -c "SELECT '[3, 4]'::vector <=> '[6, 8]'::vector AS cosine, '[3, 4]'::vector <-> '[6, 8]'::vector AS l2, '[3, 4]'::vector <#> '[6, 8]'::vector AS neg_inner;"
```

```
 cosine | l2 | neg_inner 
--------+----+-----------
      0 |  5 |       -50
(1 row)
```

`[3, 4]` and `[6, 8]` point the same way, so their cosine distance is 0, even
though they're 5 apart. The inner product is 3·6 + 4·8 = 50, and `<#>` gives
it negative: Postgres can only walk an index from small to large, and a big
inner product means "very similar", so pgvector flips its sign.

**Distance is 1 minus similarity.** A cosine distance of 0 means the same
direction (similarity 1); a distance of 1 means unrelated (similarity 0). So
"most similar first" is "smallest distance first":

```sql
SELECT id, title, 1 - (embedding <=> %(vector)s) AS similarity
FROM chunks
ORDER BY embedding <=> %(vector)s
LIMIT 5;
```

- `ORDER BY embedding <=> ...` sorts from the smallest distance: the most
  similar first. No `DESC`: that would give the **least** similar.
- `1 - (... <=> ...) AS similarity` turns the distance back into the
  similarity you know, and names the column `similarity`.
- `LIMIT 5` keeps the 5 nearest.

Your vectors are normalised (length 1), so all three operators rank the chunks
in the same order, as *Embeddings and search* showed for cosine and the dot
product. But the numbers differ, and only the cosine index helps `<=>`: use
`<=>` everywhere in this project.

`%(vector)s` is a **named** placeholder: you pass a dictionary,
`{"vector": ..., "k": 5}`, and the same name may appear twice, as here.

The query's vector is `embed(query)`: one string in, one row of 384 numbers
out. (`embed([query])` gives a table with one row: then you'd need
`embed([query])[0]`.)

**Rows as dictionaries.** `fetchall()` gives tuples, `('git-undo#8', ...)`.
To get dictionaries, `{"id": "git-undo#8", ...}`, open the cursor with
psycopg's `dict_row`, already imported in your starter:

```python
with conn.cursor(row_factory=dict_row) as cur:
    cur.execute(sql, {"vector": vector, "k": k})
    return cur.fetchall()
```

## Filtering by metadata

Add a `WHERE` to the same query, and only the matching rows are ranked:

```sql
SELECT id, title, 1 - (embedding <=> %(vector)s) AS similarity
FROM chunks
WHERE track = %(track)s
ORDER BY embedding <=> %(vector)s
LIMIT 5;
```

Compare. Without a filter, "How do I undo a commit?" finds `git-undo`:

```
0.81  git-undo#8            Undo anything: reflog and cherry-pick
0.80  git-undo#9            Undo anything: reflog and cherry-pick
0.79  git-undo#17           Undo anything: reflog and cherry-pick
0.78  git-undo#15           Undo anything: reflog and cherry-pick
0.78  git-commits#6         Commits and history
```

With `--track Python`, the best it can do is the Python lessons, with lower
scores (the example at the top of this lesson). Filters answer questions like
"only this customer's documents", "only pages from this year" or "only what
this user may see". The last one matters: a filter is how a search keeps
private data private.

Your `search` adds the `WHERE` only when there's a track. With no track,
leave it out: `track = NULL` is never true in SQL, so it would match nothing.
Build the SQL in pieces:

```python
sql = "SELECT ... FROM chunks"
if track is not None:
    sql += " WHERE track = %(track)s"
sql += " ORDER BY embedding <=> %(vector)s LIMIT %(k)s"
```

The pieces you add are fixed text that you wrote. The values (the vector, the
track, k) still go in placeholders.

**Filters and approximate indexes.** An HNSW index finds the nearest rows
first and applies the `WHERE` afterwards. Before pgvector 1.0, a narrow filter
could then leave you with fewer rows than your `LIMIT`: the index stopped
looking after a fixed number of candidates (`hnsw.ef_search`, 40 by default),
and most of them didn't match. pgvector 0.8 added **iterative index scans**,
which keep looking until enough rows match, and pgvector 1.0 (in this
module's image) turns them on by default for HNSW. If you ever work with an
older pgvector, that's the setting to look for. pgvector's README also
suggests a plain index on the filter column, or partial indexes, when a filter
matches only a small share of the rows.

### Values go in placeholders

Never paste a value into SQL yourself, with an f-string or `+`:

```python
sql = f"... WHERE track = '{track}' ..."   # never do this
```

A track like `Nobody's track` has an apostrophe, which ends the SQL string
early: Postgres answers with a syntax error. Worse, text chosen by someone
else (a user, or a model) could add SQL of its own, like
`' OR '1'='1`. That's called **SQL injection**. With a placeholder,
`%(track)s`, psycopg sends the value separately from the SQL, so it's always
just a value, whatever characters it holds. (*Databases and SQL* showed the
same with `?` in SQLite.)

## Self-querying: the model writes the filter

People don't type `--track Python`. They write "Python only, please: how do I
catch an error?". **Self-querying** lets a model read the request and write
the search: a short query to embed, and a filter value. Your code then runs
the search with them. It's structured output (*Structured output*) with a
schema that describes the search:

```python
class SearchPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str
    track: Literal["Git essentials", "Git, going deeper", "Python"] | None
```

- `query`: the words to embed, without "Python only, please".
- `track`: one of the **exact** track names in the table, or `None` when the
  request doesn't pick a track. `WHERE track = 'Git'` would find nothing, so
  the schema lists the real names, and with a strict schema the model can't
  write anything else. If your data gets a new track, this list must change
  too.
- No default after `| None`: strict mode needs every field in `"required"`.

Its schema, `SearchPlan.model_json_schema()`, is what you send as
`response_format`:

```
{
  "additionalProperties": false,
  "properties": {
    "query": {
      "title": "Query",
      "type": "string"
    },
    "track": {
      "anyOf": [
        {
          "enum": [
            "Git essentials",
            "Git, going deeper",
            "Python"
          ],
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Track"
    }
  },
  "required": [
    "query",
    "track"
  ],
  "title": "SearchPlan",
  "type": "object"
}
```

The names alone don't say what's in each track, so the model also needs a
description of them. That's `SYSTEM`, in your `ask.py`: it explains the two
keys and what each track covers. A model can only choose a filter well if it
knows what the values mean.

The request goes like this, with `post_chat` from your starter (it retries a
`429`, waiting as long as the provider's `Retry-After` header says):

```python
body = {
    "model": model,
    "messages": [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": request},
    ],
    "response_format": {
        "type": "json_schema",
        "json_schema": {"name": "SearchPlan", "strict": True,
                        "schema": SearchPlan.model_json_schema()},
    },
}
reply = post_chat(client, body)
plan = SearchPlan.model_validate_json(reply["choices"][0]["message"]["content"])
```

and with the fake model:

```python
>>> plan_search(client, "course-model", "Python only, please: how do I catch an error?")
SearchPlan(query='catch an error', track='Python')
>>> plan_search(client, "course-model", "Where do the lessons explain how to undo a commit?")
SearchPlan(query='undo a commit', track=None)
```

Then `search(conn, plan.query, k=3, track=plan.track)` does the rest. A model
can still pick the wrong track ("merge conflict" is in *Git essentials*, not
*Git, going deeper*), so a real application shows the filter it used, as
`ask.py` does, and lets the person change it.

## Updating a lesson: transactions

When a lesson is edited, its chunks change: some texts change, and there may
be fewer or more of them. Updating in place means: delete the lesson's old
rows, insert its new ones.

```python
chunks = chunk_lesson(lesson)
with conn.transaction():
    conn.execute("DELETE FROM chunks WHERE lesson = %s", (lesson["slug"],))
    index_chunks(conn, chunks)
```

The two steps must happen **together**. If the delete ran and the insert then
failed (the model wasn't loaded, a value was missing, the network dropped),
the lesson would be gone from search. A **transaction** groups statements:
either all of them are saved, or none is. `with conn.transaction():` starts
one; when the block ends normally, Postgres saves everything (a **commit**);
if anything inside raises, it undoes everything (a **rollback**), and the
error goes on up. Other programs searching at the same time see the old rows
until the commit, then the new ones: never half a lesson.

An **upsert** (`INSERT ... ON CONFLICT (id) DO UPDATE ...`) updates rows whose
ids exist and inserts new ones. It's useful, but alone it's not enough here:
when a lesson gets **shorter**, its last old chunks would stay behind.

## Functions

The rules from *Your first Python functions* still hold. For this module:

- **Keep the `def` lines as the starter has them.** `search(conn, query, k=5,
  track=None)` has defaults: `search(conn, "...")` gives 5 rows from every
  track, and the checks pass their own `k` and `track`. Use the parameters in
  your code, not fixed numbers.
- **Functions take the connection as a parameter.** `create_table(conn)`,
  `index_chunks(conn, chunks)`, `search(conn, ...)`: the caller opens one
  connection and hands it to each. The checks pass a connection to their own
  database.
- **`return` gives a value back**; `print()` only shows it.

## Try your function

Before you ask the course to check your work, try it yourself. With the
database running (see *Running it*), after Task 2:

```bash
uv run python work/llm-vector-db/search.py index
```

```
Indexed 256 chunks from 8 lessons.
```

The first run loads the embedding model and embeds every chunk: give it up to
a minute. You may see a warning about **unauthenticated requests** to the HF
Hub, saying to set a `HF_TOKEN`. Ignore it: this model is public, so no token
is needed. `index` empties the table and fills it again, so you can run it as
often as you like. After Task 3:

```bash
uv run python work/llm-vector-db/search.py "How do I catch an error?"
```

```
0.83  python-errors#13      Errors and exceptions
0.77  python-errors#26      Errors and exceptions
0.77  python-errors#11      Errors and exceptions
0.76  python-errors#2       Errors and exceptions
0.76  python-errors#31      Errors and exceptions
```

Scores are rounded to 2 decimal places; on another computer the last digit,
and the order of two equal scores, may differ.

To try a function on its own, open the prompt with your file loaded:

```bash
uv run python -i work/llm-vector-db/search.py
```

```python
>>> conn = connect()
>>> rows = search(conn, "How do I undo a commit?", k=3)
>>> rows[0]["id"], rows[0]["title"], round(rows[0]["similarity"], 2)
('git-undo#8', 'Undo anything: reflog and cherry-pick', 0.81)
>>> exit()
```

The prompt loads your file **once**, when it starts: after you edit and save
it, `exit()` and run the command again.

Don't leave test lines like `print(search(...))` at the bottom of your files.
The checks load your whole file, and a stray line runs as soon as it loads.

## Reading an error

Read a traceback from the bottom up: the last line says **what** went wrong.
`ask.py` catches a failed model call itself, and prints the error under its
request instead, like `  AskError: the model API answered 401: ...`, then
goes on with the next request.

| Last line | What it usually means |
|---|---|
| `psycopg.OperationalError: connection failed: ... Connection refused` | The database isn't running, or not on that port. `docker compose -f work/llm-vector-db/compose.yaml up -d --wait`, and check `DB_PORT` in `.env`. |
| `psycopg.OperationalError: ... password authentication failed for user "postgres"` | The password in `.env` isn't the database's. Postgres sets its password only the **first** time it starts on an empty volume: changing `.env` later doesn't change it. Start again from nothing: `docker compose -f work/llm-vector-db/compose.yaml down -v`, then `up -d --wait`, then `search.py index`. |
| `Cannot connect to the Docker daemon` or `docker: command not found` | Docker isn't running. Start Docker Desktop (or wait for your Codespace to finish starting) and try again. |
| `Bind for 127.0.0.1:5433 failed: port is already allocated` | Something else uses port 5433. Change `DB_PORT` in `.env` to another, like 5434, and run `up` again. |
| `psycopg.ProgrammingError: vector type not found in the database` | `register_vector` ran before `CREATE EXTENSION IF NOT EXISTS vector`. Swap them. |
| `psycopg.ProgrammingError: cannot adapt type 'ndarray'` | psycopg doesn't know about vectors on this connection: call `register_vector(conn)` in `connect()`. |
| `psycopg.errors.UndefinedFunction: operator does not exist: vector <=> double precision[]` | You sent a list (`.tolist()`) where a vector belongs. Pass the numpy array from `embed()` itself. |
| `ValueError: expected ndim to be 1` | You sent `embed([query])`, a table with one row. Use `embed(query)`. |
| `psycopg.errors.SyntaxError: syntax error at or near ...` | Usually a value pasted into the SQL. Use placeholders (see *Values go in placeholders*). |
| `psycopg.errors.UniqueViolation: duplicate key value violates unique constraint "chunks_pkey"` | A chunk id is already in the table. `index` starts from an empty table; for one lesson, delete its rows first (Task 5). |
| `psycopg.errors.UndefinedTable: relation "chunks" does not exist` | The table isn't there yet: `uv run python work/llm-vector-db/search.py index`. |
| `ValidationError: ... Invalid JSON` (in `ask.py`) | The model's reply isn't a search plan. With the fake model: it only knows the three requests in `DEMO`, and needs `response_format`. With a real model: it may not support `json_schema`; try another (Task 4). |
| `AskError: the model API answered 401: ...` | No key, or a wrong one: check `LLM_API_KEY`. |
| `AskError: the model API answered 402: ...` | Your provider's project has billing turned on but no credit. Make a new key in a new project, on the free tier. |
| `AskError: the model API answered 429: ...` | A free tier's limit on requests per minute, still hit after the retries. Wait a minute and run it again. |
| `AskError: the model API answered 502: ... couldn't reach localhost:11434: ... Connection refused` | In Task 4, with Ollama: Ollama isn't running on the machine your code runs on. Start it (`ollama serve` in another terminal); in a Codespace, install it there first (see Task 4). |

## Your project

You'll move the course-lesson search into pgvector, in
`work/llm-vector-db/`. The starter has:

- `compose.yaml`: only comments. You write it in Task 1.
- `.env.example`: the settings, with placeholders (see *Your .env file*).
- `search.py`: given code from *Embeddings and search*: `load_lessons()`,
  `chunk_lesson(lesson)` (chunks of about 800 characters, split on blank lines;
  a longer paragraph stays whole)
  and `embed(texts)` (the same pinned `bge-small-en-v1.5`). Also
  `database_url()`, and a `main` that runs `index` and searches. You write
  `connect`, `create_table`, `index_chunks`, `search` and `update_lesson`.
- `ask.py`: `SYSTEM`, `DEMO` (three requests), `make_client()` and
  `post_chat()` (with retries on `429`), and a `main` that opens the database
  and runs each request. You write `SearchPlan`, `plan_search` and `ask`.

**Before you start: the last required task needs a real model.** Tasks 1 to 3
run on your computer, and Task 4's code is checked on the fake model, but Task
4 also runs `ask.py` on a real one, and the module isn't complete without it.
For that you need a free API key (Google Gemini or OpenRouter: a sign-up in
the browser, no card) or Ollama, which runs a small model on the machine your
code runs on, with no key (a download of about 2 GB). Task 4 walks you through
both. Every task also needs Docker running.

**First, the quiz.** Answer the questions in `work/llm-vector-db/quiz.yaml`,
then check it:

```bash
uv run course check llm-vector-db
```

The project is only graded once the quiz passes.

**How every task works.** Each piece you write is marked with
`raise NotImplementedError` ("not written yet") or a comment. Keep the `def`
lines as they are. After each task, **save**, **try** your code (see *Try your
function*), then **check**:

```bash
uv run course check llm-vector-db
```

The checks don't use your database or your `.env`. They start their **own**
copy of your `compose.yaml`, under another name, on a free port, with a
password they make up, and delete it when they finish. That takes a few
seconds, plus up to two minutes the very first time, while Docker downloads
the image. Each task gets a ✓ when its checks pass.

### Task 1: Start it with Compose

1. Make your `.env` and pick a password (see *Your .env file*). Check Git
   ignores it.
2. Replace the comments in `work/llm-vector-db/compose.yaml` with the file in
   *Running pgvector with Compose*: the `db` service with its image, password,
   port, volume and health check, and the `volumes:` section at the bottom.
   Indent with spaces: 2 per level.
3. Start it and turn the extension on, as in *Running it*:
   `docker compose -f work/llm-vector-db/compose.yaml up -d --wait`, then
   `ps`, then the two `psql` commands.
4. Check, then commit and push. `git status -uall` should list
   `compose.yaml`, `.env.example`, `search.py`, `ask.py` and `quiz.yaml`, but
   **not** `.env`:

   ```bash
   git status -uall
   git add work/llm-vector-db
   git commit -m "llm-vector-db: pgvector with Compose"
   git push
   ```

### Task 2: Index the lesson chunks

1. In `search.py`, write `connect()`, as in *Connecting from Python*:
   connect with `database_url()` and `autocommit=True`, create the extension,
   `register_vector(conn)`, and `return conn`.
2. Write `create_table(conn)`: two `conn.execute(...)` calls, one with the
   `CREATE TABLE IF NOT EXISTS chunks (...)` from *The chunks table* (as a
   string in triple quotes, `"""..."""`, so it can span lines), one with the
   `CREATE INDEX IF NOT EXISTS ...` from *Indexes*.
3. Write `index_chunks(conn, chunks)`, as in *Inserting many rows at once*:
   embed every text in one call, build the rows with `zip`, and insert them
   with `cur.executemany(...)`.
4. Run `uv run python work/llm-vector-db/search.py index`. Then look at the
   table with `psql`:

   ```bash
   docker compose -f work/llm-vector-db/compose.yaml exec db psql -U postgres -c "SELECT track, count(*) FROM chunks GROUP BY track ORDER BY track;"
   ```

   ```
          track       | count 
   -------------------+-------
    Git essentials    |    84
    Git, going deeper |    21
    Python            |   151
   (3 rows)
   ```

5. Check, then commit and push:

   ```bash
   git add work/llm-vector-db
   git commit -m "llm-vector-db: index the lesson chunks"
   git push
   ```

### Task 3: Query with a metadata filter

1. Write `search(conn, query, k=5, track=None)`:
   - `vector = embed(query)`;
   - the SQL from *Nearest neighbours in SQL*, selecting
     `id, lesson, title, track, text` and the similarity, and adding the
     `WHERE track = %(track)s` only when `track` isn't `None` (see *Filtering
     by metadata*);
   - `LIMIT %(k)s`;
   - run it with a `dict_row` cursor and the values
     `{"vector": vector, "track": track, "k": k}`, and return
     `cur.fetchall()`.

   Postgres does all the work: it ranks (`ORDER BY`), filters (`WHERE`) and
   keeps k rows (`LIMIT`). Sorting, filtering or cutting the list in Python
   instead can give the same rows on 256 chunks, but no index can help it, so
   the checks look at your SQL too.
2. Try the three searches from this lesson. "How do I undo a commit?" with no
   track gives the list in *Filtering by metadata*, and with `--track Python`
   the list at the top of this lesson. Now try it in *Git, going deeper*:

   ```bash
   uv run python work/llm-vector-db/search.py "How do I undo a commit?" --track "Git, going deeper"
   ```

   ```
   0.81  git-undo#8            Undo anything: reflog and cherry-pick
   0.80  git-undo#9            Undo anything: reflog and cherry-pick
   0.79  git-undo#17           Undo anything: reflog and cherry-pick
   0.78  git-undo#15           Undo anything: reflog and cherry-pick
   0.77  git-undo#16           Undo anything: reflog and cherry-pick
   ```

   It keeps the same top four as the search with no track, and replaces
   `git-commits#6` (from *Git essentials*) with the next `git-undo` chunk.
3. Try a track with an apostrophe: `--track "Nobody's track"` prints nothing,
   and no error.
4. See the data outlive its container. Stop the database (`down`, **without**
   `-v`), start it again, and search, without running `index` first:

   ```bash
   docker compose -f work/llm-vector-db/compose.yaml down
   docker compose -f work/llm-vector-db/compose.yaml up -d --wait
   uv run python work/llm-vector-db/search.py "How do I undo a commit?" --track "Git, going deeper"
   ```

   `down` removed the container, but the `pgdata` volume kept the table, so
   you get the same five rows, with nothing embedded again.
5. Check, then commit and push:

   ```bash
   git add work/llm-vector-db
   git commit -m "llm-vector-db: search with a metadata filter"
   git push
   ```

### Task 4: Run it on a real model

The last required task: a model plans each search, first the fake one, then a
real one.

1. In `ask.py`, under `# Task 4:`, write `SearchPlan` as in *Self-querying*.
2. Write `plan_search(client, model, request)`: the body from
   *Self-querying*, sent with `post_chat`, and the reply checked with
   `SearchPlan.model_validate_json(...)`. Return the plan.
3. Write `ask(conn, client, model, request, k=3)`: `plan = plan_search(...)`,
   then `rows = search(conn, plan.query, k=k, track=plan.track)`, and
   `return plan, rows`.
4. With the fake model and the database running, run the three `DEMO`
   requests:

   ```bash
   uv run python work/llm-vector-db/ask.py --demo
   ```

   ```
   Python only, please: how do I catch an error?
     query: 'catch an error', track: 'Python'
     0.81  python-errors#13      Errors and exceptions
     0.75  python-errors#11      Errors and exceptions
     0.75  python-errors#26      Errors and exceptions

   I'm stuck on a merge conflict. Just the Git essentials lessons.
     query: 'resolve a merge conflict', track: 'Git essentials'
     0.75  git-conflicts#18      Merge conflicts
     0.74  git-conflicts#6       Merge conflicts
     0.74  git-conflicts#25      Merge conflicts

   Where do the lessons explain how to undo a commit?
     query: 'undo a commit', track: None
     0.80  git-undo#8            Undo anything: reflog and cherry-pick
     0.79  git-undo#9            Undo anything: reflog and cherry-pick
     0.76  git-commits#6         Commits and history
   ```

   Check: the first three checks of Task 4 should pass now.
5. **Get a free key**, as in *Your first model call*: Google Gemini at
   [aistudio.google.com/apikey](https://aistudio.google.com/apikey), or
   OpenRouter at [openrouter.ai](https://openrouter.ai) with a free model that
   supports structured outputs
   ([its list](https://openrouter.ai/models?supported_parameters=structured_outputs&max_price=0)).
   No key? Use Ollama: see the end of this task.
6. **Fill in `.env` at the top of the course folder**, next to
   `curriculum.toml` (not the one in `work/llm-vector-db/`, which stays on the
   fake model). If you made it in an earlier module, it's ready. If not,
   check Git ignores it **before** your key goes in:

   ```bash
   git check-ignore -v .env
   ```

   ```
   .gitignore:21:.env	.env
   ```

   Then create it with your provider's three settings, your own key in place
   of `paste-your-key-here`. For Gemini:

   ```
   LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
   LLM_API_KEY=paste-your-key-here
   LLM_MODEL=gemini-3.5-flash-lite
   ```

   For OpenRouter, `LLM_BASE_URL=https://openrouter.ai/api/v1` and a free model
   as `LLM_MODEL`.
7. **Make sure the database is running and filled**: `ps` says healthy, and
   you've run `search.py index`. `ask.py` checks before it calls the model,
   and stops with a message if not.
8. **Run it**, in the course folder:

   ```bash
   uv run course live llm-vector-db
   ```

   It runs `uv run python work/llm-vector-db/ask.py --demo` with your real
   model: three requests, so three model calls (and a few seconds to load the
   embedding model, which still runs on your computer). It prints what
   `ask.py` printed, then a summary, and writes
   `work/llm-vector-db/live_run.json`: each call's status, model, tokens and
   the first 300 characters of the reply. Never your key, never the messages.
9. **Commit your code and the record**, check, and push:

   ```bash
   git add work/llm-vector-db
   git commit -m "llm-vector-db: run on a real model"
   uv run course check llm-vector-db
   git push
   ```

   `git add work/llm-vector-db` adds `ask.py`, with your `SearchPlan`,
   `plan_search` and `ask`, and `live_run.json`. Your `.env` stays out: Git
   ignores it (see *Your .env file*).

   The check wants three answered calls (`"status": 200`) whose replies are
   search plans, JSON with a `"query"`.

**What to notice**

- **Which track did it pick?** Compare the real model's plans with the fake's.
  Did it pick *Git essentials* for the merge conflict? Did it leave the track
  out for "undo a commit"? It only knows the tracks from `SYSTEM` and the
  schema. Change the description in `SYSTEM` and watch the choices change.
  Some models add a track nobody asked for, because they guess where the
  answer lives. That is over-filtering: a guessed filter can hide the best
  chunk. A sentence in `SYSTEM` such as "Set track only when the user names
  one" usually stops it.
- **The query it wrote** changes the results as much as the filter. A real
  model may keep more of your words, or fewer; the scores in the output show
  how well its query matched.
- **The model never sees your data.** It only wrote a small JSON plan; the
  search ran in your database. That keeps the call small and cheap: look at
  `usage` in `live_run.json`.
- **Rate limits.** If a call gets `429`, `post_chat` waits and tries again,
  as long as the provider's `Retry-After` says. If it still fails, wait a
  minute and run the command again.

If a request fails with a `400` about `response_format`, your model doesn't
take a `json_schema`: pick another one. If the run stops with 401, check your
key; with 402, your key's project has billing turned on with no credit: make a
key in a new project on the free tier.

**No key? Run a model with Ollama.** Ollama runs small open models, with an
OpenAI-compatible API and no account. `localhost` means the machine your code
runs on, so Ollama must run **there**:

1. Install it and start it.
   - **In a GitHub Codespace**, install it inside the Codespace. In a
     terminal: `curl -fsSL https://ollama.com/install.sh | sh`. Then open
     another terminal (the `+`), run `ollama serve` in it, and leave it
     running.
   - **On your own computer**, use the normal installer from
     [ollama.com/download](https://ollama.com/download). It starts Ollama for
     you.
2. Pull a small model: `ollama pull llama3.2:3b` (about 2.0 GB).
3. In the `.env` at the top of the course folder:

   ```
   LLM_BASE_URL=http://localhost:11434/v1
   LLM_API_KEY=ollama
   LLM_MODEL=llama3.2:3b
   ```

   Ollama ignores the key, but it can't be empty.
4. Run `uv run course live llm-vector-db`, and carry on from step 9. If the
   run says it `couldn't reach localhost:11434` (`Connection refused`),
   Ollama isn't running on this machine: go back to step 1.

**A key in a commit.** If a key ever gets committed, delete it from the file
and commit, and treat the key as leaked even if you never pushed: your Git
history still holds it. Delete it on the provider's website and make a new
one.

### Task 5: Update an edited lesson in place

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

Write `update_lesson(conn, lesson)`, as in *Updating a lesson*: chunk the
lesson, then, in **one transaction**, delete its old rows and index its new
chunks. Return how many chunks it has now.

1. Write it, with `with conn.transaction():` around the delete and
   `index_chunks(conn, chunks)`.
2. Try it with an edit of your own, in `python -i`:

   ```python
   >>> conn = connect()
   >>> lesson = load_lessons()[2]
   >>> lesson["slug"], len(chunk_lesson(lesson))
   ('git-undo', 21)
   >>> lesson["text"] += "\n\nOne more thing: `git restore --staged <file>` takes a file back out of the staging area."
   >>> update_lesson(conn, lesson)
   22
   >>> [(row["id"], round(row["similarity"], 2)) for row in search(conn, "take a file out of the staging area", k=3)]
   [('git-undo#21', 0.81), ('git-undo#8', 0.69), ('git-commits#5', 0.68)]
   ```

   The new chunk is found at once. `search.py index` puts the original
   lessons back.
3. Check, then commit and push:

   ```bash
   git add work/llm-vector-db
   git commit -m "llm-vector-db: update a lesson in place"
   git push
   ```

## What you built

![The explorer hands the owl a blank slip tied with a teal ribbon, only the stars tied to teal-tagged drawers keep glowing, and the three nearest the question shine brightest while their three drawers slide open with their pages: your search takes the model's plan, keeps one track, and gives back the nearest rows with their text.](images/what-you-built.webp)

Your course-lesson search, moved into a real database. Your `compose.yaml`
starts Postgres with pgvector in Docker, and the `pgdata` volume is the brass
cabinet: the table outlives the container, so nothing is embedded twice.
`create_table` gives every chunk one row, its vector right next to its id,
lesson, title, track and text, and the HNSW index is the web of threads that
a big table would search along. `search` lets Postgres do all the work:
`WHERE track` keeps one colour of ribbon, `ORDER BY embedding <=>` ranks by
distance, and `LIMIT` keeps the nearest. In `ask.py` a real model wrote the
slip and its ribbon, a `SearchPlan`, and your code ran the search. And if you
did Task 5, `update_lesson` swaps a lesson's drawers in one transaction, so
nobody ever sees half a lesson.

**Something to think about:** your filter keeps Python questions in the Python
lessons. Now picture a table where every row belongs to one customer, and that
`WHERE` is all that stands between one customer's question and another's
documents. In `ask.py` a model writes the filter from whatever the person
typed. Would you let a model write that one, and if not, where would the
customer's id have to come from?
