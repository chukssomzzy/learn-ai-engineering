# Hints: Serving with FastAPI

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Before anything: the fake model, the server and .env

<details><summary>Hint 1: "Connection refused" when your server starts</summary>The fake model isn't running. Open a second terminal (the <code>+</code> in the terminal panel) and run <code>uv run course fake-llm llm-api</code> in the course folder. Leave it running, then start your server again. The checks don't need it (they start their own), but trying your code does.</details>
<details><summary>Hint 2: "Port 8100 is already in use", or the fake answers about another module</summary>A fake model is already running in another terminal. Read its first line (the message names its module too). If it says <code>llm-api</code>, use that one. If it names another module, click in its terminal, press Ctrl+C, and run <code>uv run course fake-llm llm-api</code> again. If you can't find it, run <code>uv run course fake-llm llm-api --port 8101</code> and use <code>8101</code> in place of <code>8100</code> in <code>LLM_BASE_URL</code> in <code>work/llm-api/.env</code>.</details>
<details><summary>Hint 3: curl says "Failed to connect to 127.0.0.1 port 8000"</summary>Your server isn't running. In its own terminal: <code>cd work/llm-api</code>, then <code>uv run uvicorn app:app --port 8000 --no-access-log</code>. Leave it running and send curl commands from a third terminal.</details>
<details><summary>Hint 4: "Could not import module "app""</summary>uvicorn looks for <code>app.py</code> in the folder you're in. Run <code>cd work/llm-api</code> first.</details>
<details><summary>Hint 5: "LLM_BASE_URL, LLM_API_KEY, LLM_MODEL, LLM_EMBED_MODEL isn't set"</summary>There's no <code>.env</code> in your module folder yet. In the course folder: <code>cp work/llm-api/.env.example work/llm-api/.env</code>.</details>
<details><summary>Hint 6: I changed app.py and nothing changed</summary>A running server keeps the code it started with. Press Ctrl+C in its terminal and start it again (the Up arrow brings the command back), or start it with <code>--reload</code> while you write code. At the Python prompt, type <code>exit()</code> and paste the lines again.</details>
<details><summary>Hint 7: the check says Git is tracking a .env file</summary>Run the three steps the message gives: <code>git rm --cached</code> with the file's path (the file stays on your disk), make sure the <code>.gitignore</code> at the top of the course folder has a line <code>.env</code>, and commit. If a real key was in it, treat that key as leaked even if you never pushed: your earlier commit still holds it, in your Git history. Delete it on the provider's website and make a new one.</details>

## Task 1: A health endpoint

<details><summary>Hint 1</summary>Replace the <code>raise NotImplementedError  # Task 1</code> line with one <code>return</code> of a dictionary with two keys, <code>"status"</code> and <code>"version"</code>.</details>
<details><summary>Hint 2: the version</summary><code>os.environ.get("APP_VERSION", "dev")</code> gives the setting, or <code>"dev"</code> when it isn't set. Read it inside the function, not once at the top of the file.</details>
<details><summary>Hint 3: "{"detail":"Not Found"}"</summary>Keep <code>@app.get("/health")</code> on the line right above <code>def health():</code>, at the left edge.</details>

## Task 2: An ask endpoint

<details><summary>Hint 1: the models</summary>Copy <code>Question</code> and <code>Answer</code> from <em>Request and response models</em> over the <code># Task 2: the models ...</code> comment, at the left edge. <code>Question</code> needs <code>Field(min_length=1, max_length=500)</code>.</details>
<details><summary>Hint 2: "'State' object has no attribute 'index'"</summary>The lifespan didn't build it. Inside <code>lifespan</code>, before <code>yield</code>, indented 4 spaces: <code>settings = assistant.load_settings()</code>, then <code>app.state.settings = settings</code>, <code>app.state.client = assistant.connect(settings)</code> and <code>app.state.index = assistant.build_index(app.state.client, settings)</code>.</details>
<details><summary>Hint 3: "built the index ... more time(s)"?</summary>Build it only in the lifespan. The endpoint reads <code>app.state.index</code>; it never calls <code>build_index</code> itself.</details>
<details><summary>Hint 4: the answer has more keys than four, or none of them</summary>Write <code>-&gt; Answer</code> after <code>def ask(body: Question)</code>: FastAPI then sends only <code>Answer</code>'s fields. And keep <code>model</code> and <code>usage</code> as <code>str | None</code> and <code>dict | None</code>: "I don't know" has neither.</details>
<details><summary>Hint 5: a 500 when the model fails</summary>Put the call in a <code>try</code>, and add <code>except assistant.AssistantError as err:</code> with a <code>print(..., file=sys.stderr)</code> and <code>raise HTTPException(status_code=502, detail=SAFE_ERROR) from None</code>. Never put <code>str(err)</code> in the detail.</details>
<details><summary>Hint 6: "your server froze" while /ask waited</summary>Make <code>ask</code> a plain <code>def</code>, not <code>async def</code>: <code>assistant.answer()</code> blocks while it waits, and in an <code>async def</code> it blocks the whole server.</details>
<details><summary>Hint 7: the log line</summary>Copy <code>log_requests</code> from <em>Logging to stdout</em>, with <code>@app.middleware("http")</code> above it. One <code>print(json.dumps({...}), flush=True)</code> per request, with exactly the five keys, and <code>request.url.path</code>, never the whole URL or the headers.</details>

## Task 3: Stream answers

<details><summary>Hint 1: "'State' object has no attribute 'stream_client'"</summary>In the lifespan, after <code>app.state.index = ...</code>, make <code>app.state.stream_client = httpx.AsyncClient(base_url=settings["base_url"], timeout=60, headers={"Authorization": f"Bearer {settings['api_key']}"})</code>. After <code>yield</code>: <code>await app.state.stream_client.aclose()</code>.</details>
<details><summary>Hint 2: the endpoint</summary><code>@app.post("/ask/stream", response_class=EventSourceResponse)</code>, then <code>async def ask_stream(body: Question, request: Request):</code>, and in it <code>async for event in stream_answer(request, body.question):</code> and <code>yield event</code>.</details>
<details><summary>Hint 3: no tokens, or one big token at the end</summary>Yield a <code>ServerSentEvent(event="token", data={"text": piece})</code> inside the loop over <code>response.aiter_lines()</code>, for each piece, as it comes. Only the <code>done</code> event comes after the loop.</details>
<details><summary>Hint 4: "usage" is null in the done event</summary>Add <code>"stream_options": {"include_usage": True}</code> to the request's body, and keep the last usage you see: <code>usage = data.get("usage") or usage</code>.</details>
<details><summary>Hint 5: "json.decoder.JSONDecodeError"</summary>Skip the lines that aren't data, and the last one: <code>if not line.startswith("data:") or line == "data: [DONE]": continue</code>.</details>
<details><summary>Hint 6: the stream keeps going after the client left</summary>Ask before each line: <code>if await request.is_disconnected(): return</code>, inside <code>async with state.stream_client.stream(...)</code>, so leaving closes the model's stream too.</details>
<details><summary>Hint 7: the stream just stops when the model fails</summary>Wrap the whole body of <code>stream_answer</code> in <code>try</code>, with <code>except (assistant.AssistantError, httpx.HTTPError) as err:</code>, a <code>print(..., file=sys.stderr)</code>, and <code>yield ServerSentEvent(event="error", data={"detail": SAFE_ERROR})</code>. Check <code>response.is_error</code> before reading the lines, too.</details>
<details><summary>Hint 8: "your server froze" while /ask/stream waited</summary>In <code>stream_answer</code>, run the blocking <code>retrieve</code> in a thread: <code>chunks = await asyncio.to_thread(retrieve, question)</code>.</details>

## Task 4: Require an API key

<details><summary>Hint 1: the keys</summary>In the lifespan: <code>keys = os.environ.get("ASSISTANT_API_KEYS", "")</code>, then <code>app.state.api_keys = [key.strip() for key in keys.split(",") if key.strip()]</code>.</details>
<details><summary>Hint 2: every request still gets in</summary>Give both endpoints a parameter <code>key: Annotated[str, Depends(require_key)]</code>, after the others. <code>/health</code> doesn't get one.</details>
<details><summary>Hint 3: a 403, or a message other than "Missing or invalid API key."</summary>Make <code>bearer = HTTPBearer(auto_error=False)</code>, and in <code>require_key</code> raise your own <code>HTTPException(status_code=401, detail="Missing or invalid API key.", headers={"WWW-Authenticate": "Bearer"})</code>.</details>
<details><summary>Hint 4: "comparing strings with non-ASCII characters is not supported"</summary>Compare bytes: <code>secrets.compare_digest(given.encode(), key.encode())</code>.</details>
<details><summary>Hint 5: with no keys set, an empty key got in</summary><code>"".split(",")</code> is <code>[""]</code>. Keep only the pieces that aren't empty: <code>if key.strip()</code> in the list comprehension.</details>

## Task 5: Run it on a real model

<details><summary>Hint 1: which .env?</summary>The real model's settings go in <code>.env</code> at the top of the course folder, next to <code>curriculum.toml</code>. <code>work/llm-api/.env</code> stays on the fake model. Run <code>git check-ignore -v .env</code> before you put your key in.</details>
<details><summary>Hint 2: "Your API stopped before it was ready"</summary>Read your server's traceback just above, from the bottom up. <code>couldn't reach localhost:11434</code> (<code>Connection refused</code>): Ollama isn't running on the machine your code runs on (in a Codespace, install it there and run <code>ollama serve</code>). <code>isn't set</code>: a line is missing from the course folder's <code>.env</code>.</details>
<details><summary>Hint 3: 401, 403 or 404 from the provider</summary>401 or 403: the key is wrong, or has a space or quotes around it. 404: <code>LLM_MODEL</code> or <code>LLM_EMBED_MODEL</code> isn't a model the provider has; copy a name from its <code>/models</code> list.</details>
<details><summary>Hint 4: 429 or 402</summary>429: the free tier's limit; wait a minute and run it again. 402: the key's project has billing turned on with no credit; make a new key in a new project, on the free tier.</details>
<details><summary>Hint 5: the check wants live_run.json</summary>Commit it: <code>git add work/llm-api/live_run.json</code>, then <code>git commit</code>. The check reads the committed file.</details>

## Task 6: A per-key rate limit and token quota

<details><summary>Hint 1</summary>Copy <code>seconds_to_midnight</code>, <code>limit</code> and <code>spend</code> from Task 6 over the comment <code># Optional Task 6: ...</code>, and the five <code>app.state</code> lines into the lifespan.</details>
<details><summary>Hint 2: no 429 ever</summary>Both endpoints must depend on <code>limit</code>, not on <code>require_key</code>: <code>key: Annotated[str, Depends(limit)]</code>. <code>limit</code> depends on <code>require_key</code> itself.</details>
<details><summary>Hint 3: the quota never runs out</summary>Call <code>spend(key, result["usage"])</code> in <code>ask</code> before <code>return result</code>, and in <code>ask_stream</code> when <code>event.event == "done"</code>, with <code>event.data["usage"]</code>.</details>
<details><summary>Hint 4: "Retry-After" isn't a whole number</summary>Round up: <code>math.ceil(...)</code>, and pass it as text: <code>headers={"Retry-After": str(wait)}</code>.</details>
