# Hints: Retrieval-augmented generation (RAG)

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Before anything: the fake model, the index and .env

<details><summary>Hint 1: "Connection refused" when you try your code</summary>The fake model isn't running. Open a second terminal (the <code>+</code> in the terminal panel) and run <code>uv run course fake-llm llm-rag</code> in the course folder. Leave it running. The checks don't need it (they start their own), but trying your code does.</details>
<details><summary>Hint 2: "Port 8100 is already in use", or the fake answers about another module</summary>A fake model is already running in another terminal. Find it and read its first line (the message names its module too). If it says <code>llm-rag</code>, use that one. If it names another module, its replies won't fit this lesson: click in its terminal, press Ctrl+C, and run <code>uv run course fake-llm llm-rag</code> again. If you can't find it, run <code>uv run course fake-llm llm-rag --port 8101</code> and use <code>8101</code> in place of <code>8100</code> in <code>LLM_BASE_URL</code> in <code>work/llm-rag/.env</code>.</details>
<details><summary>Hint 3: "LLM_BASE_URL, LLM_API_KEY, LLM_MODEL isn't set"</summary>There's no <code>.env</code> in your module folder yet. In the course folder: <code>cp work/llm-rag/.env.example work/llm-rag/.env</code>.</details>
<details><summary>Hint 4: building the index fails, or is very slow</summary>The first time, the embedding model has to be on your computer: run <code>uv run course models</code> once, while you're online. If it says sentence-transformers isn't installed, run <code>uv sync --group retrieval</code>. Building the index takes from a few seconds to a minute: at the prompt, build it once (<code>index = build_index()</code>) and keep using it.</details>
<details><summary>Hint 5: the check says Git is tracking a .env file</summary>Run the three steps the message gives: <code>git rm --cached</code> with the file's path (the file stays on your disk), make sure the <code>.gitignore</code> at the top of the course folder has a line <code>.env</code>, and commit. If a real key was in it, treat that key as leaked even if you never pushed: your earlier commit still holds it, in your Git history. Delete it on the provider's website and make a new one.</details>

## Task 1: Retrieve the top chunks for a question

<details><summary>Hint 1</summary><code>search(index, question, k)</code> already finds the chunks. Your job is to give back each chunk with its score inside it.</details>
<details><summary>Hint 2: the loop</summary><code>chunks = []</code>, then <code>for score, chunk in search(index, question, k):</code> and, indented, <code>chunks.append({**chunk, "score": score})</code>. After the loop, <code>return chunks</code>.</details>
<details><summary>Hint 3: "gave back (score, chunk) pairs"?</summary>Don't return what <code>search</code> gives as it is: unpack each pair, and add the score to a copy of the chunk.</details>
<details><summary>Hint 4: "added "score" to the index's own chunk dictionaries"?</summary><code>chunk["score"] = score</code> changes the index itself. Make a copy instead: <code>{**chunk, "score": score}</code>.</details>
<details><summary>Hint 5: the wrong number of chunks?</summary>Pass the parameter on: <code>search(index, question, k)</code>, with a small <code>k</code>, not <code>K</code> or a number.</details>

## Task 2: Answer from them

<details><summary>Hint 1: SYSTEM</summary>Copy the whole <code>SYSTEM = (...)</code> block from <em>Putting the chunks in the prompt</em> over the <code>SYSTEM = None</code> line, at the left edge. It must say "only", "I don't know", and that the chunks are data, not instructions.</details>
<details><summary>Hint 2: build_messages</summary>One block per chunk: <code>f'&lt;chunk id="{chunk["id"]}" title="{chunk["title"]}"&gt;\n{chunk["text"]}\n&lt;/chunk&gt;'</code>, joined with <code>"\n\n".join(blocks)</code>. Then two messages: the system one with <code>SYSTEM</code>, and a user one with the chunks first and <code>Question: ...</code> last.</details>
<details><summary>Hint 3: "the question is before the chunks"?</summary>Put the question at the very end of the user message: <code>f"{context}\n\nQuestion: {question}"</code>.</details>
<details><summary>Hint 4: answer</summary>One line: <code>return chat(client, model, build_messages(question, chunks))</code>.</details>
<details><summary>Hint 5: "an answer from the model's memory"?</summary>The fake answers from the lessons only when the right chunk's text is in the request. Send <code>build_messages(question, chunks)</code>, not just the question.</details>

## Task 3: Cite sources

<details><summary>Hint 1: SYSTEM</summary>Add a space and <code>"After each sentence, cite the ids of the chunks it came from in square brackets, like [git-undo#3]."</code> to the end of SYSTEM, inside its brackets.</details>
<details><summary>Hint 2: cite</summary><code>retrieved = [chunk["id"] for chunk in chunks]</code> and <code>sources = []</code>. Then <code>for found in re.findall(r"[a-z0-9-]+#\d+", text):</code> and, indented, <code>if found in retrieved and found not in sources: sources.append(found)</code>. Return <code>sources</code>.</details>
<details><summary>Hint 3: "isn't one of the chunks the model was given"?</summary>Keep an id only if it's <code>in retrieved</code>: the model may cite ids it made up.</details>
<details><summary>Hint 4: "[git-undo#8, git-undo#9]" isn't found?</summary>Don't look for brackets: look for the ids themselves, wherever they are, with <code>r"[a-z0-9-]+#\d+"</code>.</details>
<details><summary>Hint 5: ask</summary><code>chunks = retrieve(index, question, k)</code>, <code>text = answer(client, model, question, chunks)</code>, <code>return {"answer": text, "sources": cite(text, chunks)}</code>.</details>

## Task 4: Run it on a real model

<details><summary>Hint 1: "There's no work/llm-rag/live_run.json yet"</summary>Make the <code>.env</code> at the top of the course folder (not the one in <code>work/llm-rag/</code>) with your provider's three settings, then run <code>uv run course live llm-rag</code>. It writes the file.</details>
<details><summary>Hint 2: <code>course live</code> refuses to run</summary>Read its message. It won't use the fake model's address or <code>course-test-key</code>: the <code>.env</code> at the top of the course folder needs your real provider's URL, your own key, and a model name from that provider's list.</details>
<details><summary>Hint 3: 429, 401, 402 or 404</summary>429: the free tier's limit on requests per minute, even after <code>chat</code>'s retries; wait a minute and run it again. 401 or 403: the key is wrong (no quotes, no spaces). 402: the key's project has billing on with no credit; make a key in a new project on the free tier. 404: the model name or the URL is wrong; copy both from the table in <em>Real models</em>.</details>
<details><summary>Hint 4: "It looks like the chunks never reached the model"</summary>The prompts in your record are tiny. Check that <code>ask</code> calls <code>answer(client, model, question, chunks)</code> and that <code>answer</code> sends <code>build_messages(question, chunks)</code>. Run it again, and commit the new <code>live_run.json</code>.</details>

## Task 5: Say "I don't know" when retrieval is weak

<details><summary>Hint 1: picking MIN_SCORE</summary>Run the loop from <em>When retrieval is weak</em>. The <code>True</code> questions score 0.76 and up, the <code>False</code> ones 0.63 and down: any number in between works, like <code>MIN_SCORE = 0.70</code>.</details>
<details><summary>Hint 2: the check in ask</summary>After <code>chunks = retrieve(...)</code>: <code>if min_score is not None and chunks[0]["score"] &lt; min_score:</code> and, indented, <code>return {"answer": NO_ANSWER, "sources": []}</code>. It comes before <code>answer(...)</code>, so the model is never called.</details>
<details><summary>Hint 3: "Use the parameter min_score"?</summary>Compare with <code>min_score</code>, the parameter, not <code>MIN_SCORE</code>: the checks pass their own values.</details>
