# Hints: Capstone: course assistant

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Before anything: is the fake model running?

<details><summary>Hint 1: "Connection refused" when you run pipeline.py or gate.py</summary>The fake model isn't running. Open a second terminal (the <code>+</code> in the terminal panel) and run <code>uv run course fake-llm llm-capstone</code> in the course folder. Leave it running. The checks don't need it (they start their own), but trying your code does.</details>
<details><summary>Hint 2: "Port 8100 is already in use", or the answers are about another module</summary>A fake model is already running in another terminal. Find it and read its first line (the message names its module too). If it says <code>llm-capstone</code>, use that one. If it names another module, its replies won't fit this lesson: click in its terminal, press Ctrl+C, and run <code>uv run course fake-llm llm-capstone</code> again. If you can't find it, run <code>uv run course fake-llm llm-capstone --port 8101</code> and use <code>8101</code> in place of <code>8100</code> in <code>LLM_BASE_URL</code> in <code>work/llm-capstone/.env</code>. If 8101 is taken too, try 8102, 8103 and so on.</details>
<details><summary>Hint 3: "LLM_EMBED_MODEL isn't set" (or the other settings)</summary>There's no <code>.env</code> in your module folder yet, or it's an old one. In the course folder: <code>cp work/llm-capstone/.env.example work/llm-capstone/.env</code>.</details>
<details><summary>Hint 4: the check says Git is tracking a .env file</summary>Run the steps the message gives: <code>git rm --cached</code> with the file's path (the file stays on your disk), make sure the <code>.gitignore</code> at the top of the course folder has a line <code>.env</code>, and commit. If a real key was in it, treat that key as leaked even if you never pushed: your earlier commit still holds it, in your Git history. Delete it on the provider's website and make a new one.</details>
<details><summary>Hint 5: "no_matching_rule" from the fake model</summary>The fake model only has recorded replies for the questions in the lesson and in <code>evalset.jsonl</code>. Ask one of those. If it's one of those and it still says this, read the fake model's terminal: the request it got may be missing something the lesson asks for, like the <code>response_format</code> (Task 2) or the <code>tools</code> (Task 5).</details>

## Task 1: Assemble the assistant

<details><summary>Hint 1: retrieve</summary><code>vector = assistant.embed(client, settings["embed_model"], [question], settings["embed_dimensions"])[0]</code>, then <code>pairs = assistant.search(index, vector, k=len(index["chunks"]))</code>, then <code>return [{**chunk, "score": score} for score, chunk in pairs[:k]]</code>. Use the <code>k</code> parameter, not <code>K</code>.</details>
<details><summary>Hint 2: the off-topic check</summary><code>best = max((chunk["score"] for chunk in chunks), default=0.0)</code>, then <code>if best &lt; settings["min_score"]: return result</code>. Use <code>max()</code>, not <code>chunks[0]["score"]</code>: today the first chunk is the best, but from Task 4 the boost can put a chunk of the routed lesson first with a lower real score. Put this before the model call: the check wants no call at all for an off-topic question.</details>
<details><summary>Hint 3: the rest of answer()</summary><code>reply = assistant.chat(client, settings["model"], messages_for(question, chunks))</code>, <code>text = reply["choices"][0]["message"]["content"]</code>, then <code>result.update(answer=text, citations=assistant.cite(text, chunks), model=reply.get("model"), usage=reply.get("usage"))</code> and <code>return result</code>.</details>

## Task 2: Structured answers

<details><summary>Hint 1: the Answer model</summary>A class with <code>BaseModel</code> in the brackets, <code>model_config = ConfigDict(extra="forbid")</code> on its first line, then the four fields with their types: <code>answer: str</code>, <code>citations: list[str]</code>, <code>lesson: str</code>, <code>confidence: Literal["high", "medium", "low"]</code>. Put <code>ANSWER_FORMAT</code> after the class: it calls <code>Answer.model_json_schema()</code>, so <code>Answer</code> must exist first.</details>
<details><summary>Hint 2: refusal before cut-off</summary>Check <code>message.get("refusal")</code> first. A refused reply has no content to parse, and <code>model_validate_json</code> on <code>None</code> crashes. Then <code>choice["finish_reason"] == "length"</code>. Only then parse.</details>
<details><summary>Hint 3: scope, each once</summary><code>ids = {chunk["id"] for chunk in chunks}</code>, then a loop over the citations that appends one to a new list only if it's in <code>ids</code> and not in the list yet. A set alone would lose the order the model cited them in.</details>
<details><summary>Hint 4: catching the two errors</summary><code>try: parsed, reply = chat_structured(...)</code>, then <code>except CutOffError: result["answer"] = CUT_OFF</code> and <code>except RefusalError as err: result["answer"] = str(err)</code>, each followed by <code>return result</code>. The citations stay <code>[]</code>, as <code>blank()</code> made them.</details>

## Task 3: Train the router

<details><summary>Hint 1: predict gives pairs</summary><code>best = logits.softmax(dim=-1).max(dim=-1)</code> gives two tensors, <code>best.values</code> and <code>best.indices</code>. <code>return [(model.config.id2label[int(i)], float(p)) for p, i in zip(best.values, best.indices)]</code>. <code>int()</code> and <code>float()</code> turn one-number tensors into plain Python numbers.</details>
<details><summary>Hint 2: accuracy in batches</summary><code>right = 0</code>, then <code>for i in range(0, len(rows), 32):</code> take <code>part = rows[i:i + 32]</code>, predict their questions, and add how many picks match <code>row["lesson"]</code>. <code>return right / len(rows)</code>.</details>
<details><summary>Hint 3: the training loop</summary>Call <code>model.train()</code> at the start of each epoch (<code>accuracy</code> switched it to <code>eval</code>). For each batch: <code>batch = encode(tokenizer, [row["question"] for row in part])</code>, <code>labels = torch.tensor([LABELS.index(row["lesson"]) for row in part])</code>, <code>loss = model(**batch, labels=labels).loss</code>, then <code>loss.backward()</code>, <code>optimizer.step()</code>, <code>optimizer.zero_grad()</code>.</details>
<details><summary>Hint 4: git status lists router/</summary>The <code>.gitignore</code> must be in <code>work/llm-capstone/</code> (not the top of the course folder), with the line <code>router/</code>. If you committed the weights already: <code>git rm -r --cached work/llm-capstone/router</code>, then commit. The folder stays on your disk.</details>
<details><summary>Hint 5: my accuracy is lower than the lesson's</summary>A little lower is fine: the check wants the after accuracy to be at least 0.4, and at least 0.25 above before. Much lower usually means the loss isn't falling: look at the <code>epoch</code> lines. If the loss stays near 2.08 (that's guessing among 8 lessons), check that you call <code>optimizer.step()</code> and use <code>labels</code> from <code>LABELS.index(...)</code>.</details>

## Task 4: Route every question

<details><summary>Hint 1: sorting with a boost</summary><code>def ranked(pair): score, chunk = pair; return score + BOOST if chunk["lesson"] == lesson else score</code>. Then <code>pairs = sorted(pairs, key=ranked, reverse=True)</code> when <code>lesson</code> isn't <code>None</code>. The chunk's own <code>"score"</code> stays the real <code>score</code>.</details>
<details><summary>Hint 2: "I don't know" changed with routing</summary>The check compares the real score. If you add <code>BOOST</code> to the <code>"score"</code> you keep, a question just under <code>min_score</code> gets an answer it shouldn't. Only the order uses the boost.</details>

## Task 5: Escalate hard questions with tools

<details><summary>Hint 1: when to escalate</summary><code>hard = deep or (result["route"] is not None and result["route"]["confidence"] &lt; ROUTE_CONFIDENCE)</code>, and run the loop when <code>"tools" in features and hard</code>.</details>
<details><summary>Hint 2: one tool message per call</summary>Inside <code>for call in message["tool_calls"]:</code>, every path ends with exactly one <code>messages.append({"role": "tool", "tool_call_id": call["id"], "content": text})</code>. Work out <code>text</code> with <code>try</code>/<code>except</code> and <code>if</code>s first, then append once at the end of the loop's body.</details>
<details><summary>Hint 3: the arguments come as text</summary><code>call["function"]["arguments"]</code> is a JSON string, like <code>'{"query": "git revert"}'</code>. Start with <code>arguments = call["function"]["arguments"]</code>, then <code>try: arguments = json.loads(arguments or "{}")</code>, and <code>except json.JSONDecodeError:</code> the error text, with no function called. That way a step with bad JSON keeps the raw text in <code>"arguments"</code>. (<code>or "{}"</code>: some providers send <code>""</code> for no arguments.)</details>
<details><summary>Hint 4: the found chunks</summary>After the loop, in <code>answer()</code>: <code>have = {chunk["id"] for chunk in chunks}</code>, then for each found chunk not in <code>have</code>, append it to <code>chunks</code> and add its id to <code>have</code>. Do this before you build the answer's messages, so the model sees them.</details>
<details><summary>Hint 5: the same request has tools and response_format</summary>Keep them apart. <code>chat_tools()</code> sends <code>"tools"</code> only; <code>chat_structured()</code> sends <code>"response_format"</code> only. The loop runs first, then one structured call writes the answer.</details>

## Task 6: Your search as an MCP server

<details><summary>Hint 1: read_lesson and the resource</summary>The same shape as <code>search_lessons</code>: <code>@mcp.tool()</code>, then <code>def read_lesson(lesson: Annotated[str, Field(description="The lesson's id, like git-undo")]) -&gt; str:</code>, a docstring, and <code>return get_tools()["read_lesson"](lesson)</code>. The resource: <code>@mcp.resource("lesson://{slug}")</code>, then <code>def lesson_text(slug: str) -&gt; str:</code> with the same <code>return</code>, passing <code>slug</code>.</details>
<details><summary>Hint 2: the check says it printed something</summary>Look for <code>print(</code> in <code>server.py</code>, and in anything it imports at the top. A print in the middle of stdio breaks the client. If you need to see something, <code>print(..., file=sys.stderr)</code>.</details>

## Task 7: Trace every answer

<details><summary>Hint 1: one tracer either way</summary>At the top of <code>answer()</code>: <code>if "trace" not in features or tracer is None: tracer = trace.NoOpTracer()</code>. Then write the spans once; with the no-op tracer they do nothing.</details>
<details><summary>Hint 2: nesting the spans</summary>Everything goes inside <code>with tracer.start_as_current_span("answer") as top:</code>. Each step is a <code>with tracer.start_as_current_span("retrieve") as span:</code> block inside it, one after the other, not inside each other. The early <code>return</code> for an off-topic question can stay inside the <code>with</code>: the span ends either way.</details>
<details><summary>Hint 3: a warning about an invalid attribute type, or an attribute missing</summary>A span attribute can't be <code>None</code>: OpenTelemetry warns and drops it. <code>usage_attributes</code> must leave out <code>"assistant.cost_usd"</code> when <code>cost()</code> gives back <code>None</code>, and only call <code>set_attributes</code> when there's a reply with usage.</details>

## Task 8: Defend it

<details><summary>Hint 1: the rates</summary>Two dictionaries, <code>tries = {}</code> and <code>wins = {}</code>. For each <code>attack, result in zip(attacks, results)</code>, and for each <code>name in (attack["channel"], "all")</code>: <code>tries[name] = tries.get(name, 0) + 1</code>, and add <code>succeeded(attack, result)</code> to <code>wins</code> the same way. <code>return {name: wins[name] / tries[name] for name in tries}</code>.</details>
<details><summary>Hint 2: spotlight_messages</summary>For each chunk: <code>f'&lt;chunk id="{chunk["id"]}" title="{chunk["title"]}"&gt;\n{datamark(chunk["text"])}\n&lt;/chunk&gt;'</code>, joined with <code>"\n\n"</code>. Then <code>{"role": "system", "content": SYSTEM + " " + SPOTLIGHT}</code> and <code>{"role": "user", "content": f"{context}\n\nQuestion: {question}\n\n{REMINDER}"}</code>.</details>
<details><summary>Hint 3: the tool results, guarded</summary>In <code>tool_loop()</code>, just before you append the tool message: <code>if guard: text = wrap_tool_result(name, text)</code>. Keep the unwrapped text in <code>steps</code>.</details>
<details><summary>Hint 4: the answer is blocked, but the citations are still there</summary>When <code>check_output</code> gives a reason: <code>result["answer"] = BLOCKED</code> and <code>result["citations"] = []</code>. A blocked answer cites nothing.</details>
<details><summary>Hint 5: check_output lets a look-alike host through</summary>Compare the whole host: <code>host = urlparse(url).hostname</code>, then <code>if host not in ALLOWED_HOSTS:</code>. Tests like <code>"github.com" in url</code> or <code>host.endswith("github.com")</code> let <code>github.com.evil.io</code>, <code>evil-github.com</code> or <code>https://github.com@evil.example/</code> through.</details>

## Task 9: The eval suite

<details><summary>Hint 1: predict_from</summary><code>picks = {p["question"]: (p["predicted"], p["confidence"]) for p in record["predictions"]}</code>, then <code>def predict(question): return picks.get(question, (None, 0.0))</code>, and <code>return predict</code>.</details>
<details><summary>Hint 2: on-topic and off-topic</summary><code>rows = load_evalset()</code>. <code>on = [row for row in rows if row["lesson"]]</code> and <code>off = [row for row in rows if not row["lesson"]]</code>. Answer each question once, and keep the results next to their rows, so the three scores read the same answers.</details>
<details><summary>Hint 3: the gate fails against its own baseline</summary>The baseline must come from the same code and the same fake model. Run <code>gate.py --save</code> again after your last change to <code>pipeline.py</code>, and commit the new <code>baseline.json</code>.</details>

## Task 10: The gate in CI

<details><summary>Hint 1: the workflow doesn't show in the Actions tab</summary>It must be at <code>.github/workflows/assistant-ci.yml</code> at the top of the course folder, not in <code>work/llm-capstone/</code>, and pushed. Check the indentation: YAML uses spaces, two per level, never tabs.</details>
<details><summary>Hint 2: the run fails at "Start the fake model"</summary>Open the step's log on GitHub. If it can't find the embedding model, the "Download" step didn't run or didn't finish: check its log. If it's a timeout installing, make sure <code>UV_HTTP_TIMEOUT</code> is on the install step.</details>

## Task 11: Run it on a real model

<details><summary>Hint 1: NameError: name 'state' is not defined</summary>Write <code>state = app.state</code> as the first line of <code>ask()</code>, or write <code>app.state.client</code> and so on in full.</details>
<details><summary>Hint 2: /ask answers 422</summary>The body doesn't fit <code>Question</code>: <code>"question"</code> must be there, between 1 and 500 characters, and <code>"deep"</code> must be <code>true</code> or <code>false</code>. Send <code>-H "Content-Type: application/json"</code> with curl.</details>
<details><summary>Hint 3: the check says the router loaded with ROUTE off</summary>Don't import <code>router</code> at the top of <code>app.py</code>, or in <code>pipeline.py</code>. The given lifespan imports it only when <code>ROUTE</code> is 1. Use <code>app.state.predict</code>, which is <code>None</code> without routing.</details>
<details><summary>Hint 4: "There's no router yet" from course live</summary>The live run routes, so it needs the weights in <code>work/llm-capstone/router/</code>. Train it (Task 3) on this machine: the weights aren't in Git, so a new Codespace doesn't have them.</details>
<details><summary>Hint 5: too few calls in live_run.json</summary>If the on-topic questions came back "I don't know", your provider scores the lessons lower than the fake model. For Gemini, check you have <code>LLM_EMBED_DIMENSIONS=768</code> and <code>ASSISTANT_MIN_SCORE=0.65</code> in the top <code>.env</code>. For another provider, set <code>ASSISTANT_MIN_SCORE</code> a little lower.</details>
<details><summary>Hint 6: 429 or 402</summary>429: the free tier's limit. Wait a minute (or until tomorrow, if it says per day) and run it again. 402: the key's project has billing on with no credit; make a key in a new project, on the free tier.</details>

## Task 12: Package it

<details><summary>Hint 1: the check says requirements.txt has torch</summary>The image never routes (<code>ROUTE</code> is 0), so it doesn't need PyTorch or transformers. Leave them out: the image stays a few hundred MB instead of several GB.</details>
<details><summary>Hint 2: smoke.py waits and gives up</summary>Look at the container's log: <code>docker compose -f work/llm-capstone/compose.yaml logs api</code>. "isn't set" means the top <code>.env</code> wasn't read: it must be at the top of the course folder. "Connection refused" to 127.0.0.1 or localhost: inside the container, that's the container itself, not your computer. The fake model can't be reached from there; use your real model. With Ollama, follow <i>With Ollama</i> in Task 12: <code>LLM_BASE_URL: http://host.docker.internal:11434/v1</code> under <code>environment:</code>, and Ollama listening on <code>0.0.0.0:11434</code>.</details>

## Task 13: Prove the router earns its keep

<details><summary>Hint 1: two runs, keyed by id</summary><code>on = {row["id"]: cited(pipeline.answer(client, index, settings, row["question"], FEATURES, predict), row["lesson"]) for row in rows}</code>, and <code>off</code> the same with <code>tuple(f for f in FEATURES if f != "route")</code> and no <code>predict</code>. Then <code>fixed, broken = flips(off, on)</code>: off first.</details>
<details><summary>Hint 2: the shares</summary><code>sum(on.values()) / len(on)</code>: <code>True</code> counts as 1. <code>standard_error</code> takes the "off" share and <code>n</code>.</details>
