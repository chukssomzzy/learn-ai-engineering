# Hints: Context engineering and memory

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Before anything: is the fake model running?

<details><summary>Hint 1: "Connection refused" when you try your code</summary>The fake model isn't running. Open a second terminal (the <code>+</code> in the terminal panel) and run <code>uv run course fake-llm llm-context</code> in the course folder. Leave it running. The checks don't need it (they start their own), but trying your code does.</details>
<details><summary>Hint 2: "Port 8100 is already in use", or the fake answers about another module</summary>A fake model is already running in another terminal. Find it and read its first line (the message names its module too). If it says <code>llm-context</code>, use that one. If it names another module, its replies won't fit this lesson: click in its terminal, press Ctrl+C, and run <code>uv run course fake-llm llm-context</code> again. If you can't find it, run <code>uv run course fake-llm llm-context --port 8101</code> and use <code>8101</code> in place of <code>8100</code> in <code>LLM_BASE_URL</code> in <code>work/llm-context/.env</code>.</details>
<details><summary>Hint 3: "LLM_BASE_URL, LLM_API_KEY, LLM_MODEL isn't set"</summary>There's no <code>.env</code> in your module folder yet. In the course folder: <code>cp work/llm-context/.env.example work/llm-context/.env</code>.</details>
<details><summary>Hint 4: the check says Git is tracking a .env file</summary>Run the three steps the message gives: <code>git rm --cached</code> with the file's path (the file stays on your disk), make sure the <code>.gitignore</code> at the top of the course folder has a line <code>.env</code>, and commit. If a real key was in it, treat that key as leaked even if you never pushed: your earlier commit still holds it, in your Git history. Delete it on the provider's website and make a new one.</details>
<details><summary>Hint 5: the check says a file "looks like" a key</summary>Delete the key from that file (read it from <code>.env</code> instead), and commit. That commit doesn't take it out of your Git history, so treat the key as leaked, pushed or not: delete it on the provider's website, make a new one, and put the new one only in <code>.env</code>.</details>
<details><summary>Hint 6: your numbers differ from the lesson's cached tokens</summary>The fake's cache remembers every request since it started, so a chat you send twice is cached from its first request the second time. Restart the fake (Ctrl+C, then the same command) to see the lesson's numbers.</details>

## Task 1: Keep a conversation inside a token budget

<details><summary>Hint 1: count</summary>One line: <code>return sum(count_tokens(message["content"]) for message in messages)</code>. Count tokens, not characters (<code>len</code>), and count every message's content, not the number of messages.</details>
<details><summary>Hint 2: trim</summary>Copy the loop from <em>Dropping the oldest turns</em>. <code>system, rest = messages[:1], messages[1:]</code> keeps the system prompt out of what gets dropped, and slices are copies, so the list you were given never changes.</details>
<details><summary>Hint 3: "an answer whose question you dropped"?</summary>Drop a whole turn each time round: <code>dropped += rest[:2]</code> and <code>rest = rest[2:]</code>, not <code>[:1]</code> and <code>[1:]</code>.</details>
<details><summary>Hint 4: "too many values to unpack", or the check wants two lists</summary><code>trim</code> gives back two lists: <code>return system + rest, dropped</code>. The caller unpacks them with <code>kept, dropped = trim(...)</code>.</details>
<details><summary>Hint 5: a request of exactly the budget was trimmed?</summary>Drop only while the count is <strong>more than</strong> the budget: <code>count(system + rest) > budget</code>, not <code>>=</code>.</details>
<details><summary>Hint 6: send</summary>Five steps, in order: append the user's message to <code>session["history"]</code>; <code>messages = build_messages(session)</code>; if <code>count(messages) > budget</code>, trim and set <code>session["history"] = messages[1:]</code>; <code>response = chat(client, model, messages)</code> and <code>answer = response["choices"][0]["message"]["content"] or ""</code>; append the answer to the history and <code>return answer</code>.</details>
<details><summary>Hint 7: the check says to keep the trimmed turns in the session</summary>After trimming, keep what's left in the session: <code>session["history"] = messages[1:]</code>. Otherwise the next request starts from the whole history again.</details>
<details><summary>Hint 8: send returns a dictionary</summary>Return the answer's text, <code>answer</code>, not <code>response</code>. Use the parameter <code>budget</code>, not the constant <code>BUDGET</code>: the checks pass their own.</details>

## Task 2: Summarise old turns

<details><summary>Hint 1: summarise</summary><code>text = transcript(dropped)</code>, then <code>if summary:</code> <code>text = f"Summary so far: {summary}\n\n{text}"</code>. Send <code>[{"role": "system", "content": SUMMARY_PROMPT}, {"role": "user", "content": text}]</code>, and return <code>(response["choices"][0]["message"]["content"] or "").strip()</code>.</details>
<details><summary>Hint 2: "Not Sam's SYSTEM"?</summary>The summary request has its own system message: <code>SUMMARY_PROMPT</code>, not <code>SYSTEM</code>.</details>
<details><summary>Hint 3: the second summary forgot the first one</summary>Put the old summary in front of the dropped turns, <code>f"Summary so far: {summary}\n\n{text}"</code>, so the new summary covers both.</details>
<details><summary>Hint 4: build_messages</summary><code>system = SYSTEM</code>, then <code>if session["summary"]:</code> <code>system += f"\n\n{SUMMARY_HEADING}\n{session['summary']}"</code>. One system message, then the history: <code>return [{"role": "system", "content": system}] + session["history"]</code>. Don't send the summary as a message of its own.</details>
<details><summary>Hint 5: "still well inside the budget", or "Trim to HALF the budget"?</summary>Summarise only when the request is over the budget, and then trim to half of it: <code>kept, dropped = trim(messages, budget // 2)</code>. That leaves room for the next few turns.</details>
<details><summary>Hint 6: the summary is lost after the next turn</summary>Keep it in the session: <code>session["summary"] = summarise(client, model, session["summary"], dropped)</code>. Then <code>session["history"] = kept[1:]</code> and <code>messages = build_messages(session)</code>, so the request you send has the new summary in it.</details>

## Task 3: Remember facts across sessions

<details><summary>Hint 1: Facts and FACTS_FORMAT</summary>Copy both from <em>Extracting facts with structured output</em>, at the left edge under <code># Task 3:</code>. Keep <code>model_config = ConfigDict(extra="forbid")</code> and <code>"strict": True</code>: strict mode needs both.</details>
<details><summary>Hint 2: "Invalid JSON", or "sent no response_format"</summary>Send the schema with the request: <code>chat(client, model, messages, FACTS_FORMAT)</code>. The messages are a system message with <code>FACTS_PROMPT</code> and a user message with <code>facts_question(session)</code>.</details>
<details><summary>Hint 3: "The memory file holds {"facts": [...]}", or "isn't JSON"</summary>Save the list itself, not the reply or a dictionary: <code>facts = Facts.model_validate_json(...).facts</code>, then <code>Path(path).write_text(json.dumps(facts, indent=2))</code> and <code>return facts</code>.</details>
<details><summary>Hint 4: "didn't write the facts to the file at path"</summary>Write to the parameter <code>path</code>, not to <code>MEMORY_FILE</code>: the checks pass a path of their own.</details>
<details><summary>Hint 5: load_memory crashes with FileNotFoundError</summary>The first time, there's no file. <code>if not Path(path).exists(): return []</code>, then <code>return json.loads(Path(path).read_text())</code>.</details>
<details><summary>Hint 6: Sam doesn't use the memory</summary>In <code>build_messages</code>, after the summary's lines: <code>if session["memory"]:</code>, then <code>facts = "\n".join(f"- {fact}" for fact in session["memory"])</code> and <code>system += f"\n\n{MEMORY_HEADING}\n{facts}"</code>.</details>

## Task 4: Use prompt caching

<details><summary>Hint 1: "puts the summary before the memory"?</summary>In <code>build_messages</code>, move the memory's lines up, so the order is <code>SYSTEM</code>, then the memory, then the summary. A new summary then leaves the start up to the end of the memory unchanged.</details>
<details><summary>Hint 2: the time is in the system prompt</summary>Anything that changes on every request at the start means nothing is ever cached. Put the time at the front of the user's message instead, in <code>send</code>: <code>{"role": "user", "content": f"[{now()}] {text}"}</code>.</details>
<details><summary>Hint 3: cached_tokens</summary><code>details = usage.get("prompt_tokens_details") or {}</code>, then <code>return details.get("cached_tokens")</code>. Don't give <code>.get</code> a default of 0: <code>None</code> means the provider didn't say, and 0 means nothing was cached.</details>
<details><summary>Hint 4: the check says to keep each reply's usage</summary>In <code>send</code>, after appending the answer: <code>session["usage"].append(response.get("usage") or {})</code>.</details>

## Task 5: Run it on a real model

<details><summary>Hint 1: "There's no work/llm-context/live_run.json yet"</summary>Make the <code>.env</code> at the top of the course folder (not the one in <code>work/llm-context/</code>) with your provider's three settings, then run <code>uv run course live llm-context</code>. It writes the file.</details>
<details><summary>Hint 2: <code>course live</code> refuses to run, or the record is "from a run on the course's fake model"</summary>Read its message. It won't use the fake model's address or <code>course-test-key</code>: the <code>.env</code> at the top of the course folder needs your real provider's URL, your own key, and a model name from that provider's list.</details>
<details><summary>Hint 3: 429, 401, 402 or 404</summary>429: the free tier's limit on requests per minute; wait a minute and run it again. 401 or 403: the key is wrong (no quotes, no spaces). 402: the key's project has billing on with no credit; make a key in a new project, on the free tier. 404: the model name or the URL is wrong; copy both from the table in <em>Real models and long chats</em>.</details>
<details><summary>Hint 4: a 400 on the facts request</summary>That model doesn't accept a <code>json_schema</code>. The demo says so and carries on, with no memory in Session 2. The check doesn't need the facts, but to see them, try another model: on OpenRouter, a free one from its structured outputs list.</details>
<details><summary>Hint 5: "the model never saw an earlier turn"</summary>Every request sent only one message after the system prompt, so <code>send</code> isn't sending the history. Check Task 1's steps 1 and 2: append to <code>session["history"]</code>, then build the request from it with <code>build_messages(session)</code>. Then run it again.</details>
<details><summary>Hint 6: no cached tokens in the record</summary>That's expected. The demo's requests are far below the 512 to 4,096 tokens (by provider and model) real providers need before they cache anything. The check doesn't ask for cached tokens.</details>
<details><summary>Hint 7: "couldn't reach localhost:11434" or "Connection refused" with Ollama</summary>Ollama isn't running on the machine your code runs on. In a Codespace, install it inside the Codespace (<code>curl -fsSL https://ollama.com/install.sh | sh</code>) and run <code>ollama serve</code> in another terminal; on your own computer, start the Ollama app. Then <code>ollama pull llama3.2:3b</code> if you haven't, and run <code>uv run course live llm-context</code> again.</details>
<details><summary>Hint 8: "isn't committed yet"</summary><code>git add work/llm-context/live_run.json</code>, then <code>git commit -m "llm-context: run on a real model"</code>. The check reads what you committed. Never add <code>.env</code>.</details>

## Task 6: Measure what it saves

<details><summary>Hint 1</summary>Add up the cached tokens with your own <code>cached_tokens</code>, counting <code>None</code> as 0: <code>cached = sum(cached_tokens(usage) or 0 for usage in usages)</code>.</details>
<details><summary>Hint 2: the answer is a million times too big</summary>Prices are per MILLION tokens: <code>return cached * (price - cached_price) / 1_000_000</code>.</details>
<details><summary>Hint 3: the saving is too big</summary>Each cached token saved the difference, <code>price - cached_price</code>, not the whole <code>price</code>: it still cost the cached price.</details>
