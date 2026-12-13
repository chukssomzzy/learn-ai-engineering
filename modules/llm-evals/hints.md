# Hints: Evals 1: test sets and metrics

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Before anything: is the fake model running?

<details><summary>Hint 1: "Connection refused" when you try your code</summary>The fake model isn't running. Open a second terminal (the <code>+</code> in the terminal panel) and run <code>uv run course fake-llm llm-evals</code> in the course folder. Leave it running. The checks don't need it (they start their own), but trying your code does. Tasks 1 to 4 don't call the model at all: only Task 5 and Task 7 do.</details>
<details><summary>Hint 2: "Port 8100 is already in use", or every answer is "I don't know"</summary>A fake model is already running in another terminal. Find it and read its first line (the message names its module too). If it says <code>llm-evals</code>, use that one. If it names another module, its replies won't fit this lesson: click in its terminal, press Ctrl+C, and run <code>uv run course fake-llm llm-evals</code> again. If you can't find it, run <code>uv run course fake-llm llm-evals --port 8101</code> and use <code>8101</code> in place of <code>8100</code> in <code>LLM_BASE_URL</code> in <code>work/llm-evals/.env</code>.</details>
<details><summary>Hint 3: "LLM_BASE_URL, LLM_API_KEY, LLM_MODEL isn't set"</summary>There's no <code>.env</code> in your module folder yet. In the course folder: <code>cp work/llm-evals/.env.example work/llm-evals/.env</code>.</details>
<details><summary>Hint 4: "No module named 'sentence_transformers'"</summary>The retrieval packages aren't installed: a plain <code>uv sync</code> removes them. In the course folder: <code>uv sync --group retrieval</code>, then <code>uv run course models</code>.</details>
<details><summary>Hint 5: the check says Git is tracking a .env file</summary>Run the three steps the message gives: <code>git rm --cached</code> with the file's path (the file stays on your disk), make sure the <code>.gitignore</code> at the top of the course folder has a line <code>.env</code>, and commit. If a real key was in it, treat that key as leaked even if you never pushed: your earlier commit still holds it, in your Git history. Delete it on the provider's website and make a new one.</details>
<details><summary>Hint 6: "NameError: name 'dev' is not defined" (or 'cases', 'answerable', 'ranks')</summary>The prompt forgets everything you typed when you restart it. Type the setup lines again first: <code>cases = load_test_set()</code>, <code>dev, held_out = split(cases)</code>, and for Tasks 3 and 4 <code>answerable = [case for case in dev if case["lesson"]]</code>, <code>ranks = retrieval_ranks(answerable)</code>. Your functions are probably fine.</details>

## Task 1: Build the test set

<details><summary>Hint 1: how do I find the right lesson?</summary>At the bot's prompt, <code>uv run python -i work/llm-evals/bot.py</code>, run <code>show(search("the question"))</code>, then print the text of the chunks that look right: <code>results = search("the question")</code>, <code>print(results[0]["text"])</code>. The lesson is the part of the chunk's id before <code>#</code>.</details>
<details><summary>Hint 2: one of the four isn't in any lesson</summary>The bot knows only the eight lessons in the table in <em>The bot you're grading</em>, about Git and Python basics. Another lesson of the course doesn't count. A question about something else gets <code>"lesson": null, "phrase": null, "must_say": null</code>: <code>null</code> with no quotes, not <code>"null"</code> or <code>None</code>.</details>
<details><summary>Hint 3: "isn't in any chunk of that lesson"?</summary>Copy the phrase from the chunk's text exactly as <code>print(chunk["text"])</code> shows it: capitals, backticks and <code>**</code> included. Keep it inside one line: a phrase that runs onto the next line has a newline in it. Check it with <code>[c["id"] for c in index()[0] if "your phrase" in c["text"]]</code>.</details>
<details><summary>Hint 4: "is also in" another chunk?</summary>Your phrase is in more than one chunk, so it points at the wrong one too. Make it longer, or take it from the sentence that answers the question, until only one chunk has it.</details>
<details><summary>Hint 5: "phrase of 3 to 10 words"?</summary>One or two words, like <code>tmp_path</code>, are in too many chunks. Take a few words around it from the same line, like the words that say what it is.</details>
<details><summary>Hint 6: load_test_set</summary>Open <code>path</code>, not <code>TEST_SET</code>: <code>with open(path, encoding="utf-8") as f:</code>, then <code>return [json.loads(line) for line in f if line.strip()]</code>.</details>
<details><summary>Hint 7: is_relevant crashes with TypeError on a case with no lesson</summary>Check the lesson first: <code>return chunk["lesson"] == case["lesson"] and case["phrase"] in chunk["text"]</code>. When the lessons don't match, <code>and</code> stops, and the <code>None</code> phrase is never looked for.</details>

## Task 2: Split it into dev and held-out

<details><summary>Hint 1: "you changed the caller's list"?</summary><code>shuffle</code> changes the list you give it. Shuffle a copy: <code>shuffled = list(cases)</code>, then <code>random.Random(seed).shuffle(shuffled)</code>.</details>
<details><summary>Hint 2: "not in the order the seed gives"?</summary>Use your own generator, made from the parameter: <code>random.Random(seed)</code>. Plain <code>random.shuffle</code> or <code>random.seed(...)</code> give a different order, and <code>SEED</code> ignores the <code>seed</code> the checks pass.</details>
<details><summary>Hint 3: the sizes are wrong</summary><code>cut = round(len(shuffled) * dev_share)</code>, with the parameter <code>dev_share</code>, then <code>return shuffled[:cut], shuffled[cut:]</code>.</details>

## Task 3: Measure retrieval with recall@k and MRR

<details><summary>Hint 1: ranks are one too low</summary>Ranks count from 1: <code>for rank, chunk in enumerate(chunks, start=1):</code>.</details>
<details><summary>Hint 2: retrieval_ranks</summary><code>ranks = {}</code>, then for each case: <code>chunks = bot.search(prefix + case["question"], k)</code> and <code>ranks[case["id"]] = first_relevant_rank(chunks, case)</code>. Return <code>ranks</code>. Use the parameters <code>k</code> and <code>prefix</code>, not <code>SEARCH_K</code>.</details>
<details><summary>Hint 3: recall@k is too low, or crashes on None</summary>Count ranks with <code>rank is not None and rank &lt;= k</code>: rank 3 is in the top 3. Divide by <code>len(ranks)</code>, all the questions, the ones not found too.</details>
<details><summary>Hint 4: MRR</summary><code>sum(1 / rank for rank in ranks.values() if rank is not None) / len(ranks)</code>. A question not found adds nothing, but still counts in <code>len(ranks)</code>.</details>

## Task 4: Measure the noise of a small set

<details><summary>Hint 1: standard_error</summary>The square root goes round the whole fraction: <code>math.sqrt(p * (1 - p) / n)</code>.</details>
<details><summary>Hint 2: flips</summary><code>fixed = [case_id for case_id in before if not before[case_id] and after[case_id]]</code>, and <code>broken</code> the other way round. <code>return sorted(fixed), sorted(broken)</code>: fixed first.</details>
<details><summary>Hint 3: comparing the two versions</summary>Follow step 4 of Task 4 at the prompt. With <code>3</code>, B fixes one question and breaks one; with <code>1</code>, it fixes one and breaks none. Neither comes close to the "6 fixed, 0 broken" of <em>Counting flips</em>.</details>

## Task 5: Grade the answers

<details><summary>Hint 1: says_dont_know misses "I don’t know", or "Sorry, I don't know"</summary>The first is a curly apostrophe. <code>text = answer.replace("’", "'").lower()</code>, then <code>return "i don't know" in text or "i do not know" in text</code>. Use <code>in</code>, which finds the words anywhere in the answer: <code>startswith</code> or <code>==</code> miss them in the middle of a sentence.</details>
<details><summary>Hint 2: grade_answer crashes on a case with no lesson</summary>Check <code>case["lesson"] is None</code> first, and give back only <code>{"dont_know": dont_know}</code>: the bot was right to say it.</details>
<details><summary>Hint 3: cites_lesson</summary>The sources are ids like <code>"git-undo#8"</code>: <code>case["lesson"] in [source.split("#")[0] for source in reply["sources"]]</code>. Use <code>reply["sources"]</code>, the chunks the answer cited, not <code>reply["chunks"]</code>.</details>
<details><summary>Hint 4: dont_know for a case with a lesson</summary>The bot shouldn't have given up, so it's right when it didn't: <code>"dont_know": not dont_know</code>.</details>
<details><summary>Hint 5: grade_answers asks the model too often</summary>Ask once per case, <code>reply = bot.ask(case["question"])</code>, and grade that reply: <code>for metric, ok in grade_answer(case, reply).items(): results[metric][case["id"]] = ok</code>.</details>

## Task 6: Run it on a real model

<details><summary>Hint 1: which .env?</summary>Your real key goes in the <code>.env</code> at the top of the course folder, next to <code>curriculum.toml</code>. The one in <code>work/llm-evals/</code> stays on the fake model. <code>uv run course live llm-evals</code> uses the top one.</details>
<details><summary>Hint 2: 401, 402 or 404</summary>401 or 403: the key is wrong. 402: the key's project has billing turned on with no credit, so make a key in a new project on the free tier. 404: the model's name is wrong: copy one from the provider's model list.</details>
<details><summary>Hint 3: 429 even after the retries</summary>The free tier's limit was hit. Wait a minute (or until tomorrow, for a daily limit), and run it again.</details>
<details><summary>Hint 4: "couldn't reach localhost:11434"</summary>Ollama isn't running on the machine your code runs on. On your computer, start the Ollama app. In a Codespace, install it there (<code>curl -fsSL https://ollama.com/install.sh | sh</code>), and run <code>ollama serve</code> in another terminal.</details>
<details><summary>Hint 5: the check says the answers don't cite chunks</summary>Some small models ignore the system prompt. Try another model, run <code>uv run course live llm-evals</code> again, and commit the new <code>live_run.json</code>.</details>

## Task 7: Generate extra test cases with a model, and check them

<details><summary>Hint 1: keep_grounded</summary>For each candidate, <code>if candidate["phrase"] and candidate["phrase"] in chunk["text"]:</code> append <code>{"id": f"{chunk['id']}-gen{len(kept) + 1}", "question": candidate["question"], "lesson": chunk["lesson"], "phrase": candidate["phrase"], "must_say": candidate["must_say"]}</code>.</details>
<details><summary>Hint 2: generate_cases</summary><code>messages = [{"role": "user", "content": prompt}]</code>, with <code>chunk["text"]</code> inside <code>prompt</code>. Then <code>reply = bot.chat(messages, response_format=GENERATED)</code> and <code>return keep_grounded(json.loads(reply)["cases"], chunk)</code>.</details>
