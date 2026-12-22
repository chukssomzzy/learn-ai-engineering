# Hints: Deployment

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Before anything: is everything running?

<details><summary>Hint 1: "Connection refused" on port 5433</summary>Your database isn't running. In the course folder: <code>docker compose -f work/llm-deployment/compose.yaml up -d --wait db</code>. If <code>docker</code> itself says it can't connect, start Docker Desktop (or wait for your Codespace to finish starting). The checks don't need your database: they start their own.</details>
<details><summary>Hint 2: "Port 8100 is already in use"</summary>A fake model is already running in another terminal. Read its first line: if it says <code>Fake model server for llm-deployment</code>, use that one. If it names another module, click in its terminal, press Ctrl+C, and run <code>uv run course fake-llm llm-deployment</code> again. Or run it with <code>--port 8101</code>, and change <code>LLM_BASE_URL</code> in <code>work/llm-deployment/.env</code> to match.</details>
<details><summary>Hint 3: a key got committed</summary>Delete the file from Git (<code>git rm --cached &lt;file&gt;</code>) and commit. Then treat the key as leaked, even if you never pushed: delete it at the provider (Gemini, Render's deploy hook: <strong>Regenerate</strong>, Neon: reset the password) and make a new one.</details>

## Task 1: A production image

<details><summary>Hint 1: pyproject.toml</summary>A <code>[project]</code> table with <code>name</code>, <code>version</code>, <code>requires-python = "&gt;=3.12"</code> and <code>dependencies</code>: <code>fastapi</code>, <code>uvicorn</code>, <code>httpx</code>, <code>psycopg[binary]</code> and <code>python-dotenv</code>, each in quotes, with a comma after each. The whole file is in <em>The service's own project</em>.</details>
<details><summary>Hint 2: "uv.lock doesn't have ..." or "uv.lock has torch in it"</summary>Make the lock in the service's folder, not the course's: <code>cd work/llm-deployment</code>, <code>uv lock</code>, <code>cd ../..</code>. Run it again each time you change the dependencies.</details>
<details><summary>Hint 3: the two stages</summary>The first <code>FROM python:3.12.16-slim AS build</code> gets uv (<code>COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /bin/uv</code>), copies <code>pyproject.toml uv.lock</code> and runs <code>uv sync --locked --no-dev --no-install-project</code>. The second <code>FROM python:3.12.16-slim</code> copies <code>--from=build /app/.venv /app/.venv</code> and your three <code>.py</code> files.</details>
<details><summary>Hint 4: the user</summary>In the last stage: <code>RUN useradd --create-home --uid 10001 app</code> near the top, and <code>USER app</code> before <code>HEALTHCHECK</code> and <code>CMD</code>.</details>
<details><summary>Hint 5: the CMD</summary>Exactly: <code>CMD ["sh", "-c", "exec uvicorn app:app --host 0.0.0.0 --port ${PORT:-10000}"]</code>. The shell fills in the port; <code>exec</code> lets uvicorn get the stop signal; <code>0.0.0.0</code> lets traffic in.</details>
<details><summary>Hint 6: .dockerignore</summary>One pattern per line, in the same folder as the <code>Dockerfile</code>: <code>.env</code>, <code>.env.*</code>, <code>.git</code>, <code>.venv</code>, <code>__pycache__/</code>, <code>deploy_run.json</code>.</details>

## Task 2: The full stack in Compose

<details><summary>Hint 1: compose.yaml's shape</summary>Two services under <code>services:</code>, <code>api</code> and <code>db</code>, and a <code>volumes:</code> section with <code>pgdata:</code> at the bottom. The whole file is in <em>The full stack in Compose</em>. <code>db</code> is the one from <em>Vector databases</em>.</details>
<details><summary>Hint 2: "only waits for db's container to START"</summary>Use the long form, each on its own line, indented: <code>depends_on:</code>, then <code>db:</code>, then <code>condition: service_healthy</code>.</details>
<details><summary>Hint 3: "points at localhost"</summary>Inside the <code>api</code> container, use the service's name and Postgres's own port: <code>DATABASE_URL: postgresql://postgres:${POSTGRES_PASSWORD}@db:5432/postgres</code>.</details>
<details><summary>Hint 4: create_table</summary>Three <code>conn.execute(...)</code> calls: <code>"CREATE EXTENSION IF NOT EXISTS vector"</code>; an f-string <code>CREATE TABLE IF NOT EXISTS chunks (...)</code> with <code>embedding vector({int(dimensions)}) NOT NULL</code> and <code>id text PRIMARY KEY</code>; and <code>"CREATE INDEX IF NOT EXISTS chunks_embedding_idx ON chunks USING hnsw (embedding vector_cosine_ops)"</code>.</details>
<details><summary>Hint 5: add_chunks</summary><code>rows = [(chunk["id"], chunk["lesson"], chunk["title"], chunk["track"], chunk["text"], vector) for chunk, vector in zip(chunks, vectors)]</code>, then <code>with conn.cursor() as cur:</code> and, indented, <code>cur.executemany("INSERT INTO chunks (id, lesson, title, track, text, embedding) VALUES (%s, %s, %s, %s, %s, %s) ON CONFLICT (id) DO NOTHING", rows)</code>.</details>
<details><summary>Hint 6: search</summary><code>with conn.cursor(row_factory=dict_row) as cur:</code>, then <code>cur.execute(sql, {"v": vector, "k": k})</code> with the SQL from <em>pgvector, sized by configuration</em> (the <code>::vector</code> after each <code>%(v)s</code>), then <code>return cur.fetchall()</code>.</details>
<details><summary>Hint 7: index</summary><code>store.create_table(conn, settings["embed_dimensions"])</code>; <code>chunks = [chunk for lesson in assistant.load_lessons() for chunk in assistant.chunk_lesson(lesson)]</code>; <code>have = {row[0] for row in conn.execute("SELECT id FROM chunks")}</code>; <code>new = [c for c in chunks if c["id"] not in have]</code>; if <code>new</code> is empty, <code>return 0</code>; else embed their texts with <code>assistant.embed(client, settings["embed_model"], texts, settings["embed_dimensions"])</code>, <code>store.add_chunks(conn, new, vectors)</code>, and <code>return len(new)</code>.</details>

## Task 3: Deploy to Render

<details><summary>Hint 1: "isn't committed yet"</summary>The check reads <code>render.yaml</code> as you committed it, because that's what Render reads: <code>git add work/llm-deployment</code>, <code>git commit</code>, then check.</details>
<details><summary>Hint 2: the secrets</summary>Each of <code>LLM_API_KEY</code>, <code>DATABASE_URL</code>, <code>ASSISTANT_API_KEYS</code> (and <code>ASSISTANT_MIN_SCORE</code>) is <code>- key: NAME</code> with <code>sync: false</code> under it, and no <code>value:</code>. Render asks you for them when you create the Blueprint.</details>
<details><summary>Hint 3: "deploys every push itself"</summary>Add <code>autoDeployTrigger: "off"</code> to the service, in quotes. Your workflow deploys, through the deploy hook, once the tests pass.</details>
<details><summary>Hint 4: the version</summary>In <code>app.py</code>'s <code>version()</code>: <code>return os.environ.get("APP_VERSION") or os.environ.get("RENDER_GIT_COMMIT") or "dev"</code>.</details>
<details><summary>Hint 5: Render can't find render.yaml</summary>It looks at the top of the repository by default. When you create the Blueprint, set <strong>Blueprint Path</strong> to <code>work/llm-deployment/render.yaml</code>.</details>

## Task 4: A deploy workflow

<details><summary>Hint 1: the shape</summary>Two jobs under <code>jobs:</code>, <code>test</code> and <code>deploy</code>, and <code>needs: test</code> on <code>deploy</code>. The whole file is in <em>The workflow</em>; put your own service's address in <code>SERVICE_URL</code>.</details>
<details><summary>Hint 2: secrets</summary>Only in the deploy job, only as <code>${{ secrets.RENDER_DEPLOY_HOOK_URL }}</code> and <code>${{ secrets.ASSISTANT_API_KEY }}</code>, in a step's <code>env:</code>. Store them with <code>gh secret set RENDER_DEPLOY_HOOK_URL</code> and <code>gh secret set ASSISTANT_API_KEY</code>.</details>
<details><summary>Hint 3: the smoke test is red and deploy was skipped</summary>Until Task 5, it is: <code>smoke.py</code> isn't written yet, so <code>test</code> fails at its <strong>Smoke test</strong> step, and <code>deploy</code> (which <code>needs: test</code>) is skipped. Check that every step before the smoke test is green.</details>

## Task 5: The real deployment and its smoke test

<details><summary>Hint 1: wait_until_up's loop</summary><code>started = time.monotonic()</code> and <code>pause = FIRST_PAUSE</code>, then <code>while True:</code>: <code>response = service.call("GET", "/health")</code>; if it's not <code>None</code>, is <code>200</code> and its JSON's <code>"status"</code> is <code>"ok"</code>, <code>return time.monotonic() - started, response.json()</code>. Otherwise, if <code>time.monotonic() - started + pause &gt; wait</code>, <code>raise SmokeError(...)</code>; else <code>time.sleep(pause)</code> and <code>pause = min(pause * 2, LONGEST_PAUSE)</code>.</details>
<details><summary>Hint 2: check_refused</summary><code>response = service.call("POST", "/ask", body={"question": QUESTION})</code>, with no <code>auth=True</code>. If it's <code>None</code> or its status isn't <code>401</code>, raise <code>SmokeError</code>. Else <code>return {"status": 401, "detail": response.json().get("detail")}</code>.</details>
<details><summary>Hint 3: check_answer</summary><code>service.call("POST", "/ask", auth=True, body={"question": question})</code>. Raise <code>SmokeError</code> unless it's <code>200</code> with citations. Return the six keys; <code>"answer_preview"</code> is <code>reply["answer"][:200]</code>.</details>
<details><summary>Hint 4: "There's no work/llm-deployment/deploy_run.json yet"</summary>Run your smoke test against your Render address (not 127.0.0.1): <code>uv run python work/llm-deployment/smoke.py https://&lt;your service&gt;.onrender.com</code>. It writes the file only when every check passes. Commit it straight away, then check.</details>
<details><summary>Hint 5: the version isn't a commit in your history</summary>The service runs a commit you haven't pulled, or an older deploy. Let your workflow deploy your latest push, wait for it to be green, then run the smoke test again.</details>

## Task 6: Run your evals after a deploy

<details><summary>Hint 1: one case</summary>For each <code>question, lesson in cases</code>: <code>service.call("POST", "/ask", auth=True, body={"question": question})</code>; the case passes when <code>any(c.split("#")[0] == lesson for c in citations)</code>. Print a line for it.</details>
<details><summary>Hint 2: the score</summary><code>score = passed / len(cases)</code>. If <code>score &lt; threshold</code>, <code>raise SmokeError(...)</code>; else <code>return score</code>.</details>
