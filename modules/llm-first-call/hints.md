# Hints: Your first model call

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Before anything: is the fake model running?

<details><summary>Hint 1: "Connection refused" when you try your code</summary>The fake model isn't running. Open a second terminal (the <code>+</code> in the terminal panel) and run <code>uv run course fake-llm llm-first-call</code> in the course folder. Leave it running. The checks don't need it (they start their own), but trying your code at the <code>&gt;&gt;&gt;</code> prompt does.</details>
<details><summary>Hint 2: "Port 8100 is already in use"</summary>A fake model is already running in another terminal, maybe one you started for another module. Find that terminal and read its first line, <code>Fake model server for ...</code>. If it names <code>llm-first-call</code>, use that one. If it names another module, its answers won't fit this lesson: click in that terminal, press Ctrl+C, and run <code>uv run course fake-llm llm-first-call</code> again.</details>
<details><summary>Hint 3: "KeyError: 'LLM_API_KEY'" at the prompt</summary><code>work/llm-first-call/.env</code> is missing, or your file doesn't load it. Make it with <code>cp work/llm-first-call/.env.example work/llm-first-call/.env</code> in the course folder, and check that <code>load_dotenv(HERE / ".env")</code> is at the left edge, under the <code># Task 1</code> comment.</details>
<details><summary>Hint 4: your code talks to a real provider while you build</summary>The module's <code>.env</code> is missing, or lacks a setting, so the course folder's <code>.env</code> fills it in. Copy <code>.env.example</code> to <code>work/llm-first-call/.env</code> again, and check that your file loads the module's <code>.env</code> first.</details>

## Task 1: Send one message

<details><summary>Hint 1: the files</summary>In the course folder: <code>cp work/llm-first-call/.env.example work/llm-first-call/.env</code>. Then <code>git check-ignore -v work/llm-first-call/.env .env</code> should print two lines, each starting <code>.gitignore:</code>. If not, open <code>.gitignore</code>, the file next to <code>curriculum.toml</code>, add a line <code>.env</code> at the end, and save it.</details>
<details><summary>Hint 2: "Git doesn't ignore ... .env"</summary>Check the place: the <code>.gitignore</code> at the top of the course folder (not one in <code>work/</code>), with <code>.env</code> on a line of its own, and the file saved. One <code>.env</code> line there covers every <code>.env</code> in every folder.</details>
<details><summary>Hint 3: the first lines of send</summary><code>key = os.environ["LLM_API_KEY"]</code>, then <code>response = httpx.post(BASE_URL + "/chat/completions", headers={"Authorization": f"Bearer {key}"}, json={"model": MODEL, "messages": messages}, timeout=TIMEOUT)</code>.</details>
<details><summary>Hint 4: the rest</summary><code>response.raise_for_status()</code>, then <code>return response.json()["choices"][0]["message"]["content"]</code>.</details>
<details><summary>Hint 5: "sent the key course-test-key, but the .env the checks wrote holds a different one"?</summary>Your key is written in your code. The checks write <code>.env</code> files of their own with other keys, to see that your code reads them. Read it with <code>os.environ["LLM_API_KEY"]</code>, inside <code>send</code>.</details>
<details><summary>Hint 6: "KeyError: 'LLM_API_KEY'" in the checks, or "reads only work/llm-first-call/.env"?</summary>Under the <code># Task 1</code> comment you need two lines, in this order: <code>load_dotenv(HERE / ".env")</code> and <code>load_dotenv(HERE.parent.parent / ".env")</code>. A bare <code>load_dotenv()</code> finds only the nearest <code>.env</code>, and a path like <code>".env"</code> on its own looks only in the folder you run from: the checks run from somewhere else.</details>
<details><summary>Hint 7: "waited at most 5 seconds for the answer"?</summary>Your <code>httpx.post(...)</code> has no <code>timeout=</code>, so httpx waits 5 seconds at most. Add <code>timeout=TIMEOUT</code> inside its brackets, after <code>json=...</code>.</details>

## Task 2: Add a system prompt

<details><summary>Hint 1: the prompt</summary>Between the quotes: who it's helping (beginners), what to do (explain the error in plain words, say the likely cause, suggest a fix), and how long (under 80 words). Several lines? Put brackets around several pieces of text, as in <i>Roles and the system prompt</i>.</details>
<details><summary>Hint 2: explain</summary><code>messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": error}]</code>, then <code>return send(messages)</code>.</details>
<details><summary>Hint 3: "too short to tell the model much"?</summary>The check wants a real instruction, at least eight words: who the users are, what to do, and how long to answer. For example: "You help beginners understand Python error messages. Explain the error in plain words, say the likely cause, and suggest one fix, in under 80 words."</details>
<details><summary>Hint 4: "sent no max_tokens"?</summary>In <code>send</code>'s body: <code>json={"model": MODEL, "messages": messages, "max_tokens": MAX_TOKENS}</code>.</details>

## Task 3: Have a multi-turn chat

<details><summary>Hint 1: new_chat</summary><code>return [{"role": "system", "content": SYSTEM_PROMPT}]</code>. The square brackets inside the function make a new list every time.</details>
<details><summary>Hint 2: chat_turn</summary>Four lines: <code>history.append({"role": "user", "content": text})</code>, <code>reply = send(history)</code>, <code>history.append({"role": "assistant", "content": reply})</code>, <code>return reply</code>.</details>
<details><summary>Hint 3: "sent only the system message and the new question"?</summary>Send <code>history</code>, the whole list, not a new list made from the question.</details>
<details><summary>Hint 4: "no assistant message"?</summary>After <code>send</code>, append the reply as <code>{"role": "assistant", "content": reply}</code>. Without it, the next request doesn't show the model what it said.</details>

## Task 4: One client for any OpenAI-compatible provider

<details><summary>Hint 1: settings</summary><code>base_url = os.environ["LLM_BASE_URL"].rstrip("/")</code>, <code>key = os.environ["LLM_API_KEY"]</code>, <code>model = os.environ["LLM_MODEL"]</code>, <code>return base_url, key, model</code>.</details>
<details><summary>Hint 2: send</summary>First line: <code>base_url, key, model = settings()</code>. Then <code>f"{base_url}/chat/completions"</code> instead of <code>BASE_URL + ...</code>, and <code>"model": model</code> instead of <code>MODEL</code>.</details>
<details><summary>Hint 3: LLMError</summary>Under the <code># Task 4</code> comment: <code>class LLMError(Exception):</code> with a docstring. In <code>send</code>: <code>try:</code> around the <code>httpx.post(...)</code> and <code>raise_for_status()</code> lines, then <code>except httpx.HTTPStatusError as err:</code> and <code>raise LLMError(f"the model's API answered {err.response.status_code}: {err.response.text}") from err</code>. The <code>return</code> stays after the <code>try</code>/<code>except</code>.</details>
<details><summary>Hint 4: "two slashes"?</summary>The base URL in the checks' <code>.env</code> ends in <code>/</code>, like Gemini's. <code>.rstrip("/")</code> in <code>settings()</code> takes it off.</details>
<details><summary>Hint 5: "has a default"?</summary>You wrote something like <code>os.environ.get("LLM_MODEL", "course-model")</code>. Use <code>os.environ["LLM_MODEL"]</code>: if the setting is missing, you want to hear about it, not to call a model you didn't choose.</details>
<details><summary>Hint 6: you changed LLM_MODEL in .env, but nothing changes at the prompt</summary>The prompt reads <code>.env</code> once, when it starts. Save <code>.env</code>, type <code>exit()</code>, and run <code>uv run python -i work/llm-first-call/solution.py</code> again.</details>
<details><summary>Hint 7: "a setting already in the environment must win"?</summary>Take <code>override=True</code> out of your <code>load_dotenv</code> lines. It lets a <code>.env</code> overwrite what's already set, and then <code>uv run course live</code> can't put its recorder between your code and the provider.</details>

## Task 5: An adapter for Anthropic's Messages API

<details><summary>Hint 1: the body</summary><code>system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")</code>, then <code>body = {"model": model, "max_tokens": MAX_TOKENS, "messages": [m for m in messages if m["role"] != "system"]}</code>, then <code>if system:</code> <code>body["system"] = system</code>.</details>
<details><summary>Hint 2: the request</summary><code>httpx.post(f"{base_url}/messages", headers={"x-api-key": key, "anthropic-version": ANTHROPIC_VERSION}, json=body, timeout=TIMEOUT)</code>, in a <code>try</code> like <code>send</code>'s.</details>
<details><summary>Hint 3: the reply</summary><code>blocks = response.json()["content"]</code>, then <code>return "".join(block["text"] for block in blocks if block["type"] == "text")</code>.</details>
<details><summary>Hint 4: "KeyError: 'choices'"?</summary>That's where an OpenAI-compatible reply keeps its text. Anthropic's is in <code>["content"]</code>, a list of blocks (Hint 3).</details>
<details><summary>Hint 5: "/v1 twice"?</summary><code>LLM_BASE_URL</code> already ends in <code>/v1</code>, so add only <code>/messages</code>.</details>

## Task 6: Run it on a real model

<details><summary>Hint 1: "course live" refuses to start</summary>It reads the <code>.env</code> at the top of the course folder (not the module's). It needs all three settings, and they must not be the fake model's (<code>127.0.0.1:8100</code>, <code>course-test-key</code>). Check for spaces around the <code>=</code>, and for quotes you didn't mean.</details>
<details><summary>Hint 2: LLMError ... 401</summary>The provider doesn't accept the key. Copy it again from the provider's website, with nothing before or after it, into <code>LLM_API_KEY=</code>.</details>
<details><summary>Hint 3: LLMError ... 404</summary>A model name the provider doesn't have, or a base URL typo. Copy the base URL from <i>Getting a free key</i>, and a model name from the provider's own list.</details>
<details><summary>Hint 4: LLMError ... 400</summary>The provider didn't like the body. Read its reason in the message: it names the field. If it's <code>max_tokens</code>, the model may want a bigger number (raise <code>MAX_TOKENS</code>), or the provider may not take that parameter at all: try the other provider, and say so when you report it.</details>
<details><summary>Hint 5: LLMError ... 429</summary>Too many requests for the free tier. Wait a minute and run it again. If it still says no, you may have used the day's free requests: try again tomorrow, or try the other provider.</details>
<details><summary>Hint 6: "live_run.json isn't committed"</summary><code>git add -A</code>, then <code>git commit -m "..."</code>, then check again. If <code>git status</code> doesn't list <code>work/llm-first-call/live_run.json</code> at all, run <code>uv run course live llm-first-call</code> again: it writes the file at the end of a run.</details>
<details><summary>Hint 7: the model's answer is empty, or cut off</summary>The model ran out of tokens, maybe while it was thinking. Raise <code>MAX_TOKENS</code> at the top of <code>solution.py</code>, to 4000 say, and run it again.</details>
<details><summary>Hint 8: Ollama: "Connection refused", or "couldn't reach localhost:11434"</summary>Ollama isn't running on the machine your code runs on. <code>localhost</code> means that machine: in a Codespace, Ollama must be installed inside the Codespace (<code>curl -fsSL https://ollama.com/install.sh | sh</code>), and <code>ollama serve</code> must be running in another terminal. On your own computer, start the Ollama app. Then <code>ollama pull llama3.2:3b</code>, if you haven't, and run <code>uv run course live llm-first-call</code> again.</details>
<details><summary>Hint 9: httpx.ReadTimeout</summary>The model took longer than your code waits. Check that every request has <code>timeout=TIMEOUT</code> (httpx's own default is only 5 seconds). On a slow computer running Ollama, raise <code>TIMEOUT</code> at the top of <code>solution.py</code>, to 300 say.</details>

## Task 7: Stream the reply

<details><summary>Hint 1: the request</summary>Body: <code>{"model": model, "messages": messages, "max_tokens": MAX_TOKENS, "stream": True}</code>. Then <code>with httpx.stream("POST", f"{base_url}/chat/completions", headers={"Authorization": f"Bearer {key}"}, json=body, timeout=TIMEOUT) as response:</code> and <code>response.raise_for_status()</code> inside it.</details>
<details><summary>Hint 2: the loop</summary><code>for line in response.iter_lines():</code>, then <code>if not line.startswith("data:"):</code> <code>continue</code>, then <code>data = line.removeprefix("data:").strip()</code>, then <code>if data == "[DONE]":</code> <code>break</code>.</details>
<details><summary>Hint 3: the piece</summary><code>chunk = json.loads(data)</code>, <code>if not chunk["choices"]:</code> <code>continue</code>, <code>piece = chunk["choices"][0]["delta"].get("content")</code>, <code>if piece:</code> <code>yield piece</code>.</details>
<details><summary>Hint 4: "yielded every piece at once"?</summary><code>httpx.post</code> waits for the whole answer. Use <code>with httpx.stream("POST", ...) as response:</code>, and yield inside the loop over <code>response.iter_lines()</code>.</details>
