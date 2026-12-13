# Hints: Vector databases

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Before anything: is the database running?

<details><summary>Hint 1: "Connection refused" on port 5433</summary>Your database isn't running. In the course folder: <code>docker compose -f work/llm-vector-db/compose.yaml up -d --wait</code>, then <code>docker compose -f work/llm-vector-db/compose.yaml ps</code> should say <code>(healthy)</code>. If <code>docker</code> itself says it can't connect, start Docker Desktop (or wait for your Codespace to finish starting). The checks don't need your database: they start their own.</details>
<details><summary>Hint 2: "password authentication failed"</summary>Postgres took its password from <code>.env</code> the first time it started, and keeps it in the volume. If you changed the password since, start again from nothing: <code>docker compose -f work/llm-vector-db/compose.yaml down -v</code>, then <code>up -d --wait</code>, then <code>uv run python work/llm-vector-db/search.py index</code>.</details>
<details><summary>Hint 3: "Port 8100 is already in use" (Task 4)</summary>A fake model is already running in another terminal. Read its first line: if it says <code>Fake model server for llm-vector-db</code>, use that one. If it names another module, click in its terminal, press Ctrl+C, and run <code>uv run course fake-llm llm-vector-db</code> again.</details>

## Task 1: Start it with Compose

<details><summary>Hint 1: the shape</summary>Two sections at the left edge: <code>services:</code> and, at the bottom, <code>volumes:</code>. Under <code>services:</code>, two spaces in, <code>db:</code>; under it, four spaces in, <code>image:</code>, <code>environment:</code>, <code>ports:</code>, <code>volumes:</code> and <code>healthcheck:</code>. The whole file is in <em>Running pgvector with Compose</em>.</details>
<details><summary>Hint 2: "plain Postgres, which has no vector extension"</summary>Use the image <code>pgvector/pgvector:pg17</code>: Postgres 17 with the extension already installed.</details>
<details><summary>Hint 3: the password</summary><code>POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}</code>, under <code>environment:</code>. Compose fills it in from <code>.env</code>. Don't write the password itself in <code>compose.yaml</code>, and don't add a default after it.</details>
<details><summary>Hint 4: the port</summary><code>- "127.0.0.1:${DB_PORT}:5432"</code> under <code>ports:</code>, in quotes. 5432 is Postgres's port inside the container; <code>${DB_PORT}</code> (5433) is the one on your computer.</details>
<details><summary>Hint 5: the volume</summary><code>- pgdata:/var/lib/postgresql/data</code> under the service's <code>volumes:</code>, and at the very bottom, at the left edge, <code>volumes:</code> with <code>pgdata:</code> two spaces in under it.</details>
<details><summary>Hint 6: the health check</summary><code>test: ["CMD", "pg_isready", "-h", "localhost", "-U", "postgres"]</code>: each word its own item in the list. Then <code>interval: 2s</code>, <code>timeout: 5s</code>, <code>retries: 15</code>, all indented under <code>healthcheck:</code>.</details>

## Task 2: Index the lesson chunks

<details><summary>Hint 1: connect</summary>Four lines: <code>conn = psycopg.connect(database_url(), autocommit=True)</code>, <code>conn.execute("CREATE EXTENSION IF NOT EXISTS vector")</code>, <code>register_vector(conn)</code>, <code>return conn</code>. In that order: <code>register_vector</code> needs the extension.</details>
<details><summary>Hint 2: create_table</summary><code>conn.execute("""CREATE TABLE IF NOT EXISTS chunks (...)""")</code> with the columns from <em>The chunks table</em>, then <code>conn.execute("CREATE INDEX IF NOT EXISTS chunks_embedding_idx ON chunks USING hnsw (embedding vector_cosine_ops)")</code>.</details>
<details><summary>Hint 3: index_chunks, the vectors</summary><code>vectors = embed([chunk["text"] for chunk in chunks])</code>: one call, with every text. Not one call per chunk.</details>
<details><summary>Hint 4: index_chunks, the rows</summary><code>rows = [(chunk["id"], chunk["lesson"], chunk["title"], chunk["track"], chunk["text"], vector) for chunk, vector in zip(chunks, vectors)]</code>, then <code>with conn.cursor() as cur:</code> and, indented, <code>cur.executemany("INSERT INTO chunks (id, lesson, title, track, text, embedding) VALUES (%s, %s, %s, %s, %s, %s)", rows)</code>.</details>

## Task 3: Query with a metadata filter

<details><summary>Hint 1: the vector and the SQL</summary><code>vector = embed(query)</code> (a string, not a list). Then <code>sql = "SELECT id, lesson, title, track, text, 1 - (embedding &lt;=&gt; %(vector)s) AS similarity FROM chunks"</code>.</details>
<details><summary>Hint 2: the filter</summary><code>if track is not None:</code> and, indented, <code>sql += " WHERE track = %(track)s"</code>. With no track, no <code>WHERE</code> at all.</details>
<details><summary>Hint 3: the order</summary><code>sql += " ORDER BY embedding &lt;=&gt; %(vector)s LIMIT %(k)s"</code>. No <code>DESC</code>: the smallest distance is the most similar.</details>
<details><summary>Hint 4: running it</summary><code>with conn.cursor(row_factory=dict_row) as cur:</code>, then, indented, <code>cur.execute(sql, {"vector": vector, "track": track, "k": k})</code> and <code>return cur.fetchall()</code>.</details>

## Task 4: Run it on a real model

<details><summary>Hint 1: SearchPlan</summary>At the left edge, under <code># Task 4</code>: <code>class SearchPlan(BaseModel):</code>, then three indented lines: <code>model_config = ConfigDict(extra="forbid")</code>, <code>query: str</code>, <code>track: Literal["Git essentials", "Git, going deeper", "Python"] | None</code>. Nothing after the last one.</details>
<details><summary>Hint 2: plan_search</summary>The <code>body</code> from <em>Self-querying</em>, with <code>model</code> (the parameter) as <code>"model"</code> and <code>request</code> as the user message. Then <code>reply = post_chat(client, body)</code> and <code>return SearchPlan.model_validate_json(reply["choices"][0]["message"]["content"])</code>.</details>
<details><summary>Hint 3: ask</summary>Three lines: <code>plan = plan_search(client, model, request)</code>, <code>rows = search(conn, plan.query, k=k, track=plan.track)</code>, <code>return plan, rows</code>.</details>
<details><summary>Hint 4: the live run</summary>Fill in the <code>.env</code> at the top of the course folder (not the module's), start the database and run <code>search.py index</code>, then <code>uv run course live llm-vector-db</code>. Commit <code>work/llm-vector-db</code>: your <code>ask.py</code> and <code>live_run.json</code>. Every step is in Task 4.</details>
<details><summary>Hint 5: a 400 about response_format</summary>Your model doesn't take a <code>json_schema</code>. Pick another: on OpenRouter, a free model from the list in Task 4; on Gemini, <code>gemini-3.5-flash-lite</code>.</details>

## Task 5: Update an edited lesson in place

<details><summary>Hint 1</summary><code>chunks = chunk_lesson(lesson)</code>, then <code>with conn.transaction():</code> and, indented, <code>conn.execute("DELETE FROM chunks WHERE lesson = %s", (lesson["slug"],))</code> and <code>index_chunks(conn, chunks)</code>. Then <code>return len(chunks)</code>.</details>
<details><summary>Hint 2: "crashed with UniqueViolation"</summary>The new chunks have the same ids as the old ones, so delete the old rows first, in the same transaction.</details>
<details><summary>Hint 3: "the old rows were deleted and the new ones were never inserted"</summary>The delete and the insert must both be inside <code>with conn.transaction():</code>, so an error in the insert undoes the delete too.</details>
