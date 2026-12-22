# Hints: Reliability, latency and cost

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Before anything: the fake model, the index and .env

<details><summary>Hint 1: "Connection refused", or "no answer from the model API (ConnectError)"</summary>The fake model isn't running. Open a second terminal (the <code>+</code> in the terminal panel) and run <code>uv run course fake-llm llm-reliability</code> in the course folder. Leave it running. The checks don't need it (they start their own), but trying your code does.</details>
<details><summary>Hint 2: "Port 8100 is already in use", or the fake answers about another module</summary>A fake model is already running in another terminal. Find it and read its first line (the message names its module too). If it says <code>llm-reliability</code>, use that one. If it names another module, its replies won't fit this lesson: click in its terminal, press Ctrl+C, and run <code>uv run course fake-llm llm-reliability</code> again. If you can't find it, run <code>uv run course fake-llm llm-reliability --port 8101</code> and use <code>8101</code> in place of <code>8100</code> in <code>LLM_BASE_URL</code> in <code>work/llm-reliability/.env</code>.</details>
<details><summary>Hint 3: "LLM_BASE_URL, ... isn't set"</summary>There's no <code>.env</code> in your module folder yet. In the course folder: <code>cp work/llm-reliability/.env.example work/llm-reliability/.env</code>.</details>
<details><summary>Hint 4: the retry example just answers, with no 503 or 429</summary>The fake fails "Test my retries" only twice, then keeps answering. Stop it (Ctrl+C in its terminal) and start it again to see the failures again.</details>
<details><summary>Hint 5: the check says Git is tracking a .env file</summary>Run the three steps the message gives: <code>git rm --cached</code> with the file's path (the file stays on your disk), make sure the <code>.gitignore</code> at the top of the course folder has a line <code>.env</code>, and commit. If a real key was in it, treat that key as leaked even if you never pushed: your earlier commit still holds it, in your Git history. Delete it on the provider's website and make a new one.</details>

## Task 1: Retries with backoff

<details><summary>Hint 1: which statuses?</summary>The temporary ones, from the table in <em>How model APIs fail</em>: <code>RETRY_STATUSES = {408, 429, 500, 502, 503, 504}</code>. A set of numbers, not strings: <code>response.status_code</code> is an <code>int</code>.</details>
<details><summary>Hint 2: retry_after_seconds</summary>Three cases. Empty (<code>if not value:</code>): <code>None</code>. A number: <code>float(value)</code> works. A date: <code>float</code> raises <code>ValueError</code>, so in the <code>except</code>, use <code>email.utils.parsedate_to_datetime(value)</code> and subtract <code>now or datetime.now(timezone.utc)</code>. Something else: <code>parsedate_to_datetime</code> raises too, so return <code>None</code>. Finish with <code>max(0.0, seconds)</code>.</details>
<details><summary>Hint 3: backoff_delay</summary>One line: <code>return rng.uniform(0, min(MAX_DELAY, BASE_DELAY * 2 ** attempt))</code>. Use <code>rng</code>, the parameter, not <code>random</code>: the checks pass their own.</details>
<details><summary>Hint 4: the shape of chat_with_retries</summary>A <code>for attempt in range(attempts):</code> loop. In it, <code>try:</code> the <code>client.post</code>; <code>except httpx.TransportError</code> for "no answer"; <code>else:</code> for an answer, which you return if it's not an error. A status not in <code>RETRY_STATUSES</code> is raised at once. Then: last try? Raise. Otherwise work out the wait (Retry-After, else <code>backoff_delay</code>), <code>say(...)</code> it and <code>sleep(wait)</code>.</details>
<details><summary>Hint 5: "waited after the last try", or the check's sleeps are wrong</summary>Check <code>if attempt == attempts - 1: raise problem</code> <strong>before</strong> you sleep: after the last try there's nothing to wait for. And wait with <code>sleep(wait)</code>, the parameter, never <code>time.sleep</code>.</details>

## Task 2: Exact response caching

<details><summary>Hint 1: cache_key</summary><code>text = json.dumps([CACHE_VERSION, model, messages, params or {}], sort_keys=True)</code>, then <code>return hashlib.sha256(text.encode()).hexdigest()</code>. <code>params or {}</code> makes <code>None</code> and <code>{}</code> the same key.</details>
<details><summary>Hint 2: cacheable</summary><code>choice = reply["choices"][0]</code>; return <code>choice.get("finish_reason") == "stop" and bool(choice["message"].get("content"))</code>.</details>
<details><summary>Hint 3: get</summary><code>row = self.db.execute("SELECT reply, saved FROM responses WHERE key = ?", (key,)).fetchone()</code>. A miss if <code>row is None</code> or <code>self.clock() - row[1] &gt;= self.ttl</code>; else a hit, and <code>return json.loads(row[0])</code>. Count either one.</details>
<details><summary>Hint 4: put, and the hit counts stay at 0</summary><code>self.db.execute("INSERT OR REPLACE INTO responses VALUES (?, ?, ?)", (key, json.dumps(reply), self.clock()))</code>, then <code>self.db.commit()</code>. Without the commit, nothing reaches the file.</details>
<details><summary>Hint 5: the check says cache.db isn't ignored, or is committed</summary>Make <code>work/llm-reliability/.gitignore</code> with the line <code>cache.db</code>. If you already committed it: <code>git rm --cached work/llm-reliability/cache.db</code>, then commit.</details>

## Task 3: Semantic caching

<details><summary>Hint 1: add</summary>One line: <code>self.entries.append({"vector": normalise(vector), "question": question, "result": result})</code>.</details>
<details><summary>Hint 2: lookup</summary>Normalise the query; for each entry, the score is <code>sum(a * b for a, b in zip(query, entry["vector"]))</code>. Keep the best. After the loop, a miss if there's none or it's under <code>self.threshold</code>; else a hit: <code>return best_score, best</code>.</details>
<details><summary>Hint 3: pair_scores</summary>One <code>embed</code> call for all the texts: the <code>"a"</code>s, then the <code>"b"</code>s. Normalise each vector. Pair <code>i</code> is <code>vectors[i]</code> with <code>vectors[len(pairs) + i]</code>.</details>
<details><summary>Hint 4: threshold_table</summary>A hit is <code>score &gt;= threshold</code>. <code>hit_rate</code> is over the same-meaning pairs only (a fraction, like 0.3, not 30); <code>wrong_hits</code> counts the different-meaning pairs that hit.</details>
<details><summary>Hint 5: THRESHOLD</summary>Run <code>uv run python work/llm-reliability/reliable.py tune</code> and copy the pick: <code>THRESHOLD = 0.94</code>.</details>

## Task 4: Fall back to a second model

<details><summary>Hint 1</summary><code>try: return chat_with_retries(client, model, messages, **options), model</code>. Pass <code>**options</code> on.</details>
<details><summary>Hint 2: when not to fall back</summary>In <code>except AssistantError as err:</code>, <code>raise</code> if <code>not fallback</code>, or if <code>err.status is not None and err.status not in RETRY_STATUSES</code>: a client error.</details>
<details><summary>Hint 3: the fallback</summary><code>say(...)</code> which model failed, then <code>return chat_with_retries(client, fallback, messages, **options), fallback</code>.</details>

## Task 5: Stream for perceived speed

<details><summary>Hint 1: the request</summary><code>body = {"model": model, "messages": messages, "stream": True, "stream_options": {"include_usage": True}}</code>, sent with <code>with client.stream("POST", "/chat/completions", json=body) as response:</code>.</details>
<details><summary>Hint 2: an error status</summary>Inside the <code>with</code>: <code>if response.is_error:</code> call <code>response.read()</code>, then raise <code>AssistantError(response.status_code, assistant._error_message(response))</code>.</details>
<details><summary>Hint 3: the lines</summary>Skip lines that don't start with <code>"data:"</code>. <code>data = line[len("data:"):].strip()</code>. Stop at <code>"[DONE]"</code> (and note that you saw it). Otherwise <code>json.loads(data)</code>: keep its <code>"usage"</code> if it has one, and each choice's <code>delta</code> <code>content</code>.</details>
<details><summary>Hint 4: ttft</summary>Set <code>first = clock() - started</code> once, at the first piece of text, not at the first line: the first chunk often has no text.</details>
<details><summary>Hint 5: "the stream stopped before data: [DONE]"</summary>After the <code>with</code>, if you never saw <code>[DONE]</code>, raise <code>AssistantError(None, ...)</code>: the answer may be cut off.</details>
<details><summary>Hint 6: "when the connection dropped"</summary>Put the whole <code>with client.stream(...)</code> block inside a <code>try:</code>, and add <code>except httpx.TransportError as err:</code> with <code>raise AssistantError(None, f"the stream broke off ({type(err).__name__}): the answer may be cut off") from err</code>. A dropped connection raises from <code>response.iter_lines()</code>, inside the loop, so a <code>try</code> around <code>client.stream(...)</code> alone isn't enough.</details>

## Task 6: Run it on a real model

<details><summary>Hint 1: which .env?</summary>Your real settings go in the <code>.env</code> at the top of the course folder, next to <code>curriculum.toml</code>, with <code>LLM_EMBED_MODEL</code> too: <code>gemini-embedding-001</code> on Gemini, <code>nomic-embed-text</code> on Ollama.</details>
<details><summary>Hint 2: every answer is "I don't know"</summary>Your embedding model scores lower than the fake's. Put <code>ASSISTANT_MIN_SCORE</code> a little under the lowest top score the run printed in the <code>.env</code> at the top of the course folder, and run it again.</details>
<details><summary>Hint 3: the second pass asked the model</summary>Is <code>cacheable()</code> True for a whole answer (<code>finish_reason</code> <code>"stop"</code>, with text)? Do <code>get</code> and <code>put</code> use the same key? Try Task 2's example again on the fake.</details>
<details><summary>Hint 4: a 429 that doesn't go away</summary>Gemini's free tier counts every embedded text as a request: 100 a minute and 1,000 a day. The first index is 256 of them, so you'll see <code>(embeddings: 429, trying again in 30 s)</code> while it waits: let it. If the message says <b>per day</b>, it's the daily limit: run it again tomorrow, and it picks up from the cache, where the vectors made so far are saved.</details>
<details><summary>Hint 5: commit both files</summary><code>git add work/llm-reliability</code> adds <code>live_run.json</code> and <code>live_results.json</code> (your <code>.gitignore</code> keeps <code>cache.db</code> and <code>.env</code> out). Commit, then check.</details>

## Task 7: A latency and cost budget test (optional)

<details><summary>Hint 1: percentile_95</summary>Sort first: <code>ordered = sorted(values)</code>, then <code>ordered[math.ceil(0.95 * len(ordered)) - 1]</code>.</details>
<details><summary>Hint 2: cost_of</summary>Prompt tokens at the input price plus completion tokens at the output price, divided by a million. <code>None</code> costs <code>0.0</code>.</details>
<details><summary>Hint 3: the test</summary>Copy the test from Task 7 into <code>work/llm-reliability/test_budget.py</code>, and run it with the fake model running: <code>uv run pytest work/llm-reliability/test_budget.py -v</code>.</details>
