# Hints: Multi-service apps with Docker Compose

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

Every `docker compose` command runs in `work/docker-compose`: `cd work/docker-compose` first.

## Before any task: "I can't reach the Docker engine"

<details><summary>Hint 1</summary>Run <code>docker info</code>. If it fails, Docker isn't running. In a Codespace: wait a minute after it starts, then try again. On your own computer: start Docker Desktop (or Colima), and wait until it says it's running.</details>
<details><summary>Hint 2: in a Codespace, it still fails</summary>Your Codespace may be older than the course's Docker support. Run <code>uv run course upgrade</code>, then press Ctrl+Shift+P (Cmd+Shift+P on a Mac) and choose <strong>Codespaces: Rebuild Container</strong>. Your files stay.</details>

## Before any task: "too old for these checks"

<details><summary>Hint 1</summary>Run <code>docker compose version</code>. The checks need Compose 2.24 or newer (a bigger number, like 5.0, is fine). Update Docker Desktop, or Colima and its Compose, or on Linux the <code>docker-compose-plugin</code> package, then check again. In a Codespace: <code>uv run course upgrade</code>, then <strong>Codespaces: Rebuild Container</strong>.</details>

## Task 1: Run Postgres with Compose

<details><summary>Hint 1</summary>Copy the file from the lesson's <em>Your first compose.yaml</em> into <code>work/docker-compose/compose.yaml</code>, replacing the comments. Five lines: <code>services:</code>, <code>db:</code>, <code>image:</code>, <code>environment:</code>, <code>POSTGRES_PASSWORD:</code>, each one indented 2 spaces more than the one before (except <code>environment:</code>, which lines up with <code>image:</code>).</details>
<details><summary>Hint 2: "isn't valid YAML", "has a tab", or "is indented further than the line above it"?</summary>Indent with spaces only, 2 per level. <code>image:</code> and <code>environment:</code> both belong to <code>db</code>, so they start in exactly the same column (4 spaces in). Put a space after each colon.</details>
<details><summary>Hint 3: "is at the left edge of compose.yaml, so it isn't inside services:" or "has nothing under it"?</summary>Only <code>services:</code> (and, in Task 4, <code>volumes:</code>) starts at the left edge. <code>db:</code> is 2 spaces in, and its settings 4 spaces in.</details>
<details><summary>Hint 4: "with no version (tag)" or "This course uses Postgres 16"?</summary>Write the image with its tag: <code>image: postgres:16-alpine</code>.</details>
<details><summary>Hint 5: "is the password itself" or "has a default password"?</summary>compose.yaml is committed, so the password can't be in it. Write exactly <code>POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}</code>, and put the real password in <code>.env</code>: <code>cp .env.example .env</code>, then change <code>change-me</code> in <code>.env</code>. A long random password is best: <code>openssl rand -hex 16</code> makes one.</details>
<details><summary>Hint 6: "git doesn't ignore .env yet"?</summary>Create <code>work/docker-compose/.gitignore</code> (next to compose.yaml) with the single line <code>.env</code>. Check it with <code>git check-ignore .env</code>: it prints <code>.env</code> when git ignores it.</details>
<details><summary>Hint 7: ".env is committed to git"?</summary>In <code>work/docker-compose</code>, run <code>git rm --cached .env</code> (the file stays on your computer, git just stops tracking it), add <code>.env</code> to <code>.gitignore</code>, and commit. Your old password is still in your history, so put a new one in <code>.env</code>, then <code>docker compose down -v</code> and <code>docker compose up -d</code> (Postgres only reads the password when it sets up a new database).</details>
<details><summary>Hint 8: ".env.example ... should still say POSTGRES_PASSWORD=change-me"?</summary>Put <code>change-me</code> back in <code>.env.example</code>. Your real password only goes in <code>.env</code>.</details>
<details><summary>Hint 9: "Postgres stopped because it got no password"?</summary>There's no <code>.env</code> next to compose.yaml, or the line in it isn't exactly <code>POSTGRES_PASSWORD=yourpassword</code>. Fix it, then <code>docker compose up -d</code> again.</details>
<details><summary>Hint 10: "Your real password (the one in .env) is written in compose.yaml"?</summary>The message shows the line. That line in compose.yaml gives <code>POSTGRES_PASSWORD</code> or <code>DB_PASSWORD</code> your real password as its value. Replace the password on that line with <code>${POSTGRES_PASSWORD}</code>, so it reads <code>POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}</code> (and <code>DB_PASSWORD: ${POSTGRES_PASSWORD}</code> for the app). If you already committed or pushed the file, pick a new password for <code>.env</code>: <code>openssl rand -hex 16</code> makes a long random one.</details>
<details><summary>Hint 11: ".env.example is missing", or you lost a starter file?</summary>Copy it back from the course's starter. Run these in <code>work/docker-compose</code>. For <code>.env.example</code>: <code>cp ../../modules/docker-compose/starter/.env.example .</code>. For the app folder (Task 2): <code>cp -r ../../modules/docker-compose/starter/app .</code>. For the books table (Task 5): <code>cp ../../modules/docker-compose/starter/seed/01-tables.sql seed/</code>.</details>

## Task 2: Add the app service

<details><summary>Hint 1</summary>The app service goes under <code>services:</code>, next to <code>db:</code>, indented the same (2 spaces):<pre>  app:
    build: ./app
    environment:
      DB_HOST: db
      DB_PASSWORD: ${POSTGRES_PASSWORD}
    ports:
      - "8000:8000"</pre></details>
<details><summary>Hint 2: "Inside the app's container, localhost means the app's own container"?</summary>Each service is its own computer on the Compose network, and its name is its address. The database's address is <code>db</code>: write <code>DB_HOST: db</code>.</details>
<details><summary>Hint 3: "isn't accepting connections yet"?</summary>The app started before Postgres was ready. For now, run <code>docker compose up -d</code> once more: Postgres is ready by then. Task 3 makes the app wait by itself.</details>
<details><summary>Hint 4: "said the password is wrong" or "password authentication failed"?</summary>Both services must use the same variable: <code>POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}</code> under db, and <code>DB_PASSWORD: ${POSTGRES_PASSWORD}</code> under app. If you changed the password in <code>.env</code> since the database was made, it still has the old one: <code>docker compose down -v</code>, then <code>docker compose up -d</code>.</details>
<details><summary>Hint 5: "port is already allocated" or "address already in use"?</summary>Another program uses port 8000 on your computer: maybe a server from an earlier module, or another copy that's still running. Stop it, or publish on another port: <code>"8001:8000"</code> (then open <code>http://localhost:8001</code>). The right-hand 8000 stays: that's the app's port inside its container.</details>
<details><summary>Hint 6: "listens on port 8000 inside its container" or "Docker picks a random port"?</summary>Write both numbers, in quotes: <code>- "8000:8000"</code>. Your computer's port on the left, the container's on the right.</details>
<details><summary>Hint 7: "service "app" is not running"?</summary>The app stopped. Run <code>docker compose logs app</code>: the line starting <code>Library app error:</code> says what to change.</details>

## Task 3: Wait for a healthy database

<details><summary>Hint 1</summary>Two additions. Under <code>db:</code>, lined up with <code>image:</code>:<pre>    healthcheck:
      test: ["CMD", "pg_isready", "-h", "localhost", "-U", "postgres"]
      interval: 2s
      timeout: 5s
      retries: 15</pre>Under <code>app:</code>, lined up with <code>build:</code>:<pre>    depends_on:
      db:
        condition: service_healthy</pre></details>
<details><summary>Hint 2: "only waits for the db container to START"?</summary><code>depends_on: [db]</code> and <code>- db</code> are the short form. Use the long form from Hint 1, with <code>condition: service_healthy</code>.</details>
<details><summary>Hint 3: "runs pg_isready without -h" or "runs psql without -h"?</summary>Add <code>"-h", "localhost"</code> after <code>"pg_isready"</code> (or <code>"psql"</code>) in the list. Without it, the command talks to Postgres through a file inside the container, and says "ready" while Postgres is still setting itself up. A folder after <code>-h</code>, like <code>/var/run/postgresql</code>, is that same file: use <code>localhost</code>.</details>
<details><summary>Hint 4: "has no interval:"?</summary>Add <code>interval: 2s</code> under <code>healthcheck:</code>, lined up with <code>test:</code>. Without it, Docker only checks every 30 seconds.</details>
<details><summary>Hint 5: "never became healthy"?</summary>Run the health check yourself: <code>docker compose exec db pg_isready -h localhost -U postgres</code>. It should say <code>accepting connections</code>. Even if it does, your <code>test:</code> list may be the problem: each word is its own item, in double quotes, with a comma between items (see Hint 6).</details>
<details><summary>Hint 6: "as ONE item after CMD" or "Docker can't find the program its health check tries to run"?</summary>In a <code>CMD</code> list, every word is its own item. <code>["CMD", "pg_isready -h localhost -U postgres"]</code> makes Docker look for a program with that whole long name. Write <code>["CMD", "pg_isready", "-h", "localhost", "-U", "postgres"]</code> instead. (<code>["CMD-SHELL", "pg_isready -h localhost -U postgres"]</code>, with one string, works too.)</details>

## Task 4 (optional): Keep the data in a named volume

<details><summary>Hint 1</summary>Two additions. Under <code>db:</code>, lined up with <code>image:</code>:<pre>    volumes:
      - pgdata:/var/lib/postgresql/data</pre>At the very bottom, at the left edge:<pre>volumes:
  pgdata:</pre></details>
<details><summary>Hint 2: "declared at the bottom of compose.yaml but no service uses it"?</summary>Declaring a volume only creates it. The db service must also mount it: the <code>- pgdata:/var/lib/postgresql/data</code> line under db's <code>volumes:</code>.</details>
<details><summary>Hint 3: "a bind mount"?</summary>The left side starts with <code>./</code> or <code>/</code>, so it's a folder on your computer. Use a name instead: <code>- pgdata:/var/lib/postgresql/data</code>.</details>
<details><summary>Hint 4: the book was gone after down and up?</summary>Check that the volume's right side is exactly <code>/var/lib/postgresql/data</code>, and that you ran <code>docker compose down</code> without <code>-v</code>: <code>-v</code> deletes the volume.</details>

## Task 5 (optional): Seed the database with sample books

<details><summary>Hint 1</summary>Create <code>work/docker-compose/seed/02-books.sql</code> with the <code>INSERT</code> from the task, and add <code>- ./seed:/docker-entrypoint-initdb.d:ro</code> under db's <code>volumes:</code>, under the pgdata line.</details>
<details><summary>Hint 2: the books don't show up on your computer, but the check passes?</summary>Your database already had data, so Postgres skipped the seed files. They only run on an empty database. Start over: <code>docker compose down -v</code>, then <code>docker compose up -d</code>.</details>
<details><summary>Hint 3: "mounts a named volume called seed"?</summary>A folder must start with <code>./</code>: <code>- ./seed:/docker-entrypoint-initdb.d:ro</code>.</details>
<details><summary>Hint 4: "Postgres couldn't run your seed file"?</summary>The message gives the line with the mistake. Common ones: a missing comma between two <code>( ... )</code> rows, double quotes around text (Postgres needs single quotes: <code>'Dune'</code>), or a missing <code>;</code> at the end.</details>
<details><summary>Hint 5: "runs before 01-tables.sql has made the books table"?</summary>Postgres runs the files in name order. Name yours so it sorts after <code>01-tables.sql</code>: <code>02-books.sql</code>.</details>
<details><summary>Hint 6: "Postgres found no files in /docker-entrypoint-initdb.d"?</summary>Docker can't see your folder. Docker Desktop: Settings, Resources, File sharing, and add the folder the course is in. Colima only shares your home folder by default: keep the course there.</details>
