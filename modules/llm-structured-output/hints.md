# Hints: Structured output

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Before anything: is the fake model running?

<details><summary>Hint 1: "Connection refused" when you try your code</summary>The fake model isn't running. Open a second terminal (the <code>+</code> in the terminal panel) and run <code>uv run course fake-llm llm-structured-output</code> in the course folder. Leave it running. The checks don't need it (they start their own), but trying your code at the <code>&gt;&gt;&gt;</code> prompt does.</details>
<details><summary>Hint 2: "Port 8100 is already in use"</summary>A fake model is already running in another terminal, but every LLM module's fake model uses port 8100. Find that terminal and read its first line. If it says <code>Fake model server for llm-structured-output</code>, it's this module's: use that one. If it names another module, its replies won't fit this one: click in its terminal, press Ctrl+C to stop it, and run <code>uv run course fake-llm llm-structured-output</code> again. (Or run this one with <code>--port 8101</code> on the end, and change <code>8100</code> to <code>8101</code> in <code>work/llm-structured-output/.env</code>.)</details>
<details><summary>Hint 3: the fake model says "I only know the sample emails"</summary>It answers only the seven emails at the top of your <code>solution.py</code> (<code>ADA</code>, <code>GRACE</code>, <code>LINUS</code>, <code>AWAY</code>, <code>JOAN</code>, <code>MARGARET</code>, <code>MALLORY</code>). Send the email itself, unchanged, as the user message. If you did, and its replies are about something else (support tickets, say) or it answers <code>404</code>, the fake model running is another module's: see Hint 2.</details>

## Task 1: Extract one field

<details><summary>Hint 1</summary>Three steps: build the body, send it with <code>post_chat(client, body)</code>, and dig the text out of the reply. Try each step at the <code>&gt;&gt;&gt;</code> prompt first, as <em>Asking for JSON in the prompt</em> does, and print what you get.</details>
<details><summary>Hint 2: the body</summary><code>body = {"model": MODEL, "messages": [{"role": "system", "content": ORDER_ID_PROMPT}, {"role": "user", "content": email}]}</code>. <code>ORDER_ID_PROMPT</code> and <code>email</code> are names, with no quotes around them.</details>
<details><summary>Hint 3: the text</summary><code>content = reply["choices"][0]["message"]["content"]</code>. <code>"choices"</code> is a list, so <code>[0]</code> picks its first item.</details>
<details><summary>Hint 4: "that's JSON, still as text"</summary>The content is a string that looks like a dictionary. <code>json.loads(content)</code> turns it into one, then <code>["order_id"]</code> picks the value: <code>return json.loads(content)["order_id"]</code>.</details>

## Task 2: A full Pydantic model

<details><summary>Hint 1: the model</summary>At the left edge, under the <code># Task 2</code> comment: <code>class EmailFields(BaseModel):</code>, then four indented lines: <code>sender_name: str | None</code>, <code>order_id: str | None</code>, <code>category: Literal["refund", "delivery", "account", "other"]</code>, <code>urgent: bool</code>. Nothing after any of them: no <code>= None</code>.</details>
<details><summary>Hint 2: extract_fields</summary>The same as <code>extract_order_id</code>, with <code>FIELDS_PROMPT</code> instead of <code>ORDER_ID_PROMPT</code>, and a different last line: <code>return EmailFields.model_validate_json(content)</code>.</details>
<details><summary>Hint 3: "EmailFields refused a good answer"</summary>One of your fields has the wrong type. The message names it, and says what to write.</details>
<details><summary>Hint 4: "gave back the dictionary"</summary>You used <code>json.loads</code>. Let Pydantic read the text and check it in one step: <code>EmailFields.model_validate_json(content)</code>.</details>

## Task 3: Send the Pydantic schema as response_format

<details><summary>Hint 1: response_format_for</summary><code>return {"type": "json_schema", "json_schema": {"name": model_class.__name__, "strict": True, "schema": model_class.model_json_schema()}}</code>. Use <code>model_class</code>, the parameter, everywhere, not <code>EmailFields</code>.</details>
<details><summary>Hint 2: sending it</summary>In <code>extract_fields</code>, add one more key to the body: <code>"response_format": response_format_for(EmailFields)</code>.</details>
<details><summary>Hint 3: "'additionalProperties' is required to be supplied and to be false"</summary>Add <code>model_config = ConfigDict(extra="forbid")</code> as the first line inside <code>class EmailFields</code>, indented like the fields.</details>
<details><summary>Hint 4: "'required' is required ... Missing 'order_id'"</summary>That field has a default, like <code>= None</code>. Remove it: <code>order_id: str | None</code>, with nothing after it. In strict mode every field is required, and <code>None</code> is still allowed as a value.</details>
<details><summary>Hint 5: "Strict mode is off"</summary>Add <code>"strict": True</code> inside <code>"json_schema"</code>: Python's <code>True</code>, with a capital T and no quotes.</details>
<details><summary>Hint 6: "not JSON serializable"</summary>The schema is <code>model_class.model_json_schema()</code>, with the brackets. The class itself can't go in a JSON body.</details>

## Task 4: Detect a cut-off reply and a refusal

<details><summary>Hint 1: the classes</summary>Three classes at the left edge, under the <code># Task 4</code> comment: <code>class ExtractionError(Exception):</code>, <code>class CutOffError(ExtractionError):</code> and <code>class RefusalError(ExtractionError):</code>, each with a docstring under it.</details>
<details><summary>Hint 2: content_of</summary><code>choice = reply["choices"][0]</code>, <code>message = choice["message"]</code>. Then two <code>if</code>s that raise, one for <code>message.get("refusal")</code> and one for <code>choice["finish_reason"] == "length"</code>. Last: <code>return message["content"]</code>.</details>
<details><summary>Hint 3: "crashed with ValidationError ... Invalid JSON: EOF"</summary><code>extract_fields</code> still parses before it checks. Its last line should be <code>return EmailFields.model_validate_json(content_of(reply))</code>.</details>
<details><summary>Hint 4: "The model didn't refuse this one"</summary><code>"refusal"</code> is in every message, as <code>None</code> when there's no refusal. So <code>if "refusal" in message:</code> is always true. Test the value: <code>if message.get("refusal"):</code>.</details>
<details><summary>Hint 5: "without the model's words"</summary><code>raise RefusalError(f"the model refused: {message['refusal']}")</code>. Inside an f-string in double quotes, use single quotes for the key.</details>

## Task 5: Retry on invalid JSON as the fallback

<details><summary>Hint 1: the shape</summary><code>messages = [...]</code> (the two messages), then <code>for attempt in range(tries):</code>, then one request per round. After the loop, <code>raise ExtractionError(f"no valid answer after {tries} tries")</code>.</details>
<details><summary>Hint 2: inside the loop</summary><code>reply = post_chat(client, {"model": model, "messages": messages})</code>, then <code>content = content_of(reply)</code>, then <code>try:</code> <code>return EmailFields.model_validate_json(content)</code>.</details>
<details><summary>Hint 3: the except</summary><code>except ValidationError as err:</code>, then <code>messages.append({"role": "assistant", "content": content})</code> and <code>messages.append({"role": "user", "content": f"That reply wasn't valid: {err}\nReply again with only the JSON object."})</code>.</details>
<details><summary>Hint 4: "sent the same messages again"</summary>The two <code>messages.append(...)</code> lines must run before the next request, inside the <code>except</code>. And <code>messages</code> is made once, before the loop, not inside it.</details>
<details><summary>Hint 5: "sent a response_format"</summary>This function is for models without schema support: send only <code>"model"</code> and <code>"messages"</code>.</details>
<details><summary>Hint 6: "isn't a JSON mistake"</summary>Call <code>content_of(reply)</code> before the <code>try</code>, and catch only <code>ValidationError</code>. Then a <code>CutOffError</code> or <code>RefusalError</code> goes straight to the caller, after one request.</details>

## Task 6: Run it on a real model

<details><summary>Hint 1: "There's no ... live_run.json yet"</summary>Run <code>uv run course live llm-structured-output</code> in the course folder, after you've filled in <code>.env</code>. That command writes the file: you never write it yourself.</details>
<details><summary>Hint 2: the command says a setting is missing</summary>Your real provider goes in the <code>.env</code> in the course folder (the top folder, with <code>curriculum.toml</code> in it), not in the one in <code>work/llm-structured-output/</code>, which keeps the fake model's settings. It needs all three lines: <code>LLM_BASE_URL</code>, <code>LLM_API_KEY</code> and <code>LLM_MODEL</code>, with your own key.</details>
<details><summary>Hint 3: 401, 403 or 404 from the provider</summary>401 or 403: the key is wrong, or was copied with a space or a line break. Copy it again. 404: the model name isn't one that provider has; copy it again from the provider's own list.</details>
<details><summary>Hint 4: 429</summary>The free tier's rate limit: you sent too many requests too fast. Wait a minute, then run the command again.</details>
<details><summary>Hint 5: "couldn't reach localhost:11434" or "Connection refused" with Ollama</summary><code>localhost</code> is the machine your code runs on, and Ollama isn't running there. In a Codespace, install Ollama inside the Codespace (<code>curl -fsSL https://ollama.com/install.sh | sh</code>), then run <code>ollama serve</code> in a second terminal and leave it running. On your own computer, start the Ollama app. Then <code>ollama pull llama3.2:3b</code>, and run <code>uv run course live llm-structured-output</code> again.</details>
<details><summary>Hint 6: "isn't committed"</summary><code>git add work/llm-structured-output/live_run.json</code>, then <code>git commit</code>. Add it by name, not with <code>git add -A</code>, so <code>.env</code> can never slip in.</details>
<details><summary>Hint 7: "Git is tracking .env"</summary>Run <code>git rm --cached .env</code> (the file stays on your disk), add a line <code>.env</code> to the <code>.gitignore</code> in the course folder, and commit both. If a real key was in it, that commit doesn't take it out of your Git history, so treat the key as leaked even if you never pushed: delete it on the provider's website, make a new one, and put the new one only in <code>.env</code>.</details>

## Task 7: Handle missing fields

<details><summary>Hint 1</summary><code>missing = []</code>, then two <code>if</code>s, one per field, then <code>return missing</code>.</details>
<details><summary>Hint 2: "the model made it up"</summary>A value is missing when it's <code>None</code> <strong>or</strong> it isn't in the email: <code>if fields.order_id is None or fields.order_id not in email:</code>.</details>

## Task 8: Send the same schema in a second provider's shape

<details><summary>Hint 1</summary>Copy the <code>headers</code> and <code>body</code> from <em>The same schema in another provider's shape</em>. Then <code>with httpx.Client(base_url=base_url, headers=headers, timeout=TIMEOUT) as client:</code> and <code>response = client.post("/v1/messages", json=body)</code>.</details>
<details><summary>Hint 2: the reply</summary>Check <code>reply["stop_reason"]</code> first (<code>"refusal"</code> or <code>"max_tokens"</code>). Then join the text blocks: <code>text = "".join(block["text"] for block in reply["content"] if block["type"] == "text")</code>, and <code>return EmailFields.model_validate_json(text)</code>.</details>
<details><summary>Hint 3: "sent the key as Authorization: Bearer"</summary>This API wants <code>{"x-api-key": api_key, "anthropic-version": ANTHROPIC_VERSION}</code> as its headers.</details>
