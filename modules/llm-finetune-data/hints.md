# Hints: Fine-tuning vs RAG, and the data

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Before anything

<details><summary>Hint 1: "Connection refused" when you run prepare.py</summary>The fake model isn't running. Open a second terminal (the <code>+</code> in the terminal panel) and run <code>uv run course fake-llm llm-finetune-data</code> in the course folder. Leave it running. Only Task 4's step calls the model: Tasks 1 to 3 work without it. The checks don't need it either: they start their own.</details>
<details><summary>Hint 2: "Port 8100 is already in use", or every reply is dropped as not_json</summary>A fake model is already running in another terminal. Read its first line (the message names its module too). If it says <code>llm-finetune-data</code>, use that one. If it names another module, its replies don't fit this lesson: click in its terminal, press Ctrl+C, and run <code>uv run course fake-llm llm-finetune-data</code> again. If you can't find it, run <code>uv run course fake-llm llm-finetune-data --port 8101</code> and use <code>8101</code> in place of <code>8100</code> in <code>LLM_BASE_URL</code> in <code>work/llm-finetune-data/.env</code>.</details>
<details><summary>Hint 3: "LLM_BASE_URL, LLM_API_KEY, LLM_MODEL isn't set"</summary>There's no <code>.env</code> in your module folder yet. In the course folder: <code>cp work/llm-finetune-data/.env.example work/llm-finetune-data/.env</code>.</details>
<details><summary>Hint 4: the check says Git is tracking a .env file</summary>Run the steps the message gives: <code>git rm --cached</code> with the file's path (the file stays on your disk), make sure the <code>.gitignore</code> at the top of the course folder has a line <code>.env</code>, and commit. If a real key was in it, treat that key as leaked even if you never pushed: your earlier commit still holds it. Delete it on the provider's website and make a new one.</details>
<details><summary>Hint 5: "NameError: name 'train' is not defined" (or 'raw', 'rows', 'held_out')</summary>The prompt forgets everything you typed when you restart it. Type the setup lines again: <code>raw = load_jsonl(RAW)</code>, <code>held_out = load_held_out()</code>, <code>rows, dropped = clean(raw, held_out)</code>, <code>train, validation = split(rows)</code>.</details>

## Task 1: Decide RAG or fine-tune for three cases

<details><summary>Hint 1: which is which?</summary>Ask of each case: is what's missing <strong>facts</strong> (which change, and need a source), a <strong>skill</strong> (a fixed format, a narrow task, a small fast model), or just <strong>instructions</strong> nobody has written yet? Facts point to RAG, a skill to fine-tuning, missing instructions to a better prompt. See <em>Fine-tune, RAG or a better prompt?</em></details>
<details><summary>Hint 2: "6 words or more", or "the same text"</summary>The check asks two things of your reasons, and doesn't judge the wording: each is at least six words, and the three are different. Write each one in your own words, naming what in that case decides it: the weekly edits, the fixed JSON format, the system prompt nobody has tried.</details>

## Task 2: Clean and deduplicate

<details><summary>Hint 1: normalise gives the wrong text</summary>Lower case first, then keep only characters where <code>ch.isalnum() or ch.isspace()</code> is True, then <code>" ".join(kept.split())</code>. A removed character leaves nothing: <code>"Don't"</code> becomes <code>"dont"</code>, not <code>"don t"</code>.</details>
<details><summary>Hint 2: drop_reason gives the wrong reason for a row with two problems</summary>Check in the order of <code>REASONS</code> and return the first that applies: too short, unknown lesson, markup, personal data. <code>return</code> stops the function, so put each check in its own <code>if</code>, in that order.</details>
<details><summary>Hint 3: held_out counts 0, or the duplicate counts are too big</summary>A held-out copy is leakage even the first time it appears, so check <code>key in held_out_keys</code> <strong>before</strong> the two duplicate checks. And make <code>held_out_keys</code> from the normalised held-out questions: <code>{normalise(row["question"]) for row in held_out}</code>.</details>
<details><summary>Hint 4: exact_duplicate and normalised_duplicate are wrong but add up right</summary>Check the exact copy first, with the raw question: <code>row["question"] in seen_questions</code>. Then the normalised one: <code>key in seen_keys</code>. Add to both sets only when you keep a row.</details>
<details><summary>Hint 5: kept fewer than 348</summary>Only a row you keep counts as seen. If you add a dropped row's question to the sets, a later good copy of it is wrongly dropped as a duplicate.</details>

## Task 3: Split them

<details><summary>Hint 1: the sizes are right but the rows differ</summary>Make <strong>one</strong> generator before the loop, <code>rng = random.Random(seed)</code>, with the parameter <code>seed</code>, and go through the lessons in sorted order: <code>sorted({row["lesson"] for row in rows})</code>. A new generator per lesson, or another order, shuffles differently.</details>
<details><summary>Hint 2: the sizes are wrong with seed=7, validation_share=0.25</summary>Use the parameters, not the constants: <code>cut = round(len(group) * validation_share)</code>, then <code>validation += group[:cut]</code> and <code>train += group[cut:]</code>.</details>
<details><summary>Hint 3: check_leakage didn't raise for a normalised copy</summary>Compare normalised questions on both sides: <code>keys = {normalise(row["question"]) for row in others}</code>, then <code>leaks = [row["question"] for row in rows if normalise(row["question"]) in keys]</code>.</details>
<details><summary>Hint 4: "changed the list it was given"</summary><code>random.shuffle</code> shuffles the list you give it, in place. Shuffle a new list for each lesson, <code>group = [row for row in rows if row["lesson"] == lesson]</code>, never <code>rows</code> itself: the caller still needs its list as it was.</details>

## Task 4: Generate and filter extra examples

<details><summary>Hint 1: weakest_lessons gives the wrong lessons</summary>Start every lesson at 0, <code>counts = {lesson: 0 for lesson in LESSONS}</code>, count, then <code>sorted(LESSONS, key=lambda lesson: (counts[lesson], lesson))[:n]</code>: fewest first, and a tie goes to the name that comes first.</details>
<details><summary>Hint 2: the message isn't the one the lesson shows</summary>One line per example question, each starting with <code>- </code>: <code>"\n".join(f"- {row['question']}" for row in examples)</code>. Pass it to <code>GENERATE_PROMPT.format(lesson=lesson, examples=lines, n=n)</code>, and give back a list with one user message.</details>
<details><summary>Hint 3: parse_questions fails on a reply in a ```json fence</summary>Strip the spaces first, then the fence: <code>reply.strip().removeprefix("```json").removeprefix("```").removesuffix("```")</code>. <code>json.loads</code> ignores the newlines left around the JSON.</details>
<details><summary>Hint 4: filter_generated crashes with KeyError, TypeError or AttributeError</summary>Check the schema first, before anything else reads the item: <code>isinstance(item, dict) and isinstance(item.get("question"), str) and isinstance(item.get("lesson"), str)</code>. An item can be a list, a text, or a dictionary with other keys.</details>
<details><summary>Hint 5: a repeat inside one reply isn't counted as duplicate</summary>When you keep an item, add its normalised question to <code>known</code>: <code>known.add(normalise(item["question"]))</code>.</details>
<details><summary>Hint 6: generate doesn't count not_json</summary>Put only <code>items = parse_questions(reply)</code> inside <code>try:</code>. In <code>except ValueError:</code>, add one to <code>dropped["not_json"]</code> and <code>continue</code> to the next lesson.</details>

## Task 5: Save the data in one training format

<details><summary>Hint 1: the completion is wrong</summary>One space, then real JSON: <code>" " + json.dumps({"lesson": row["lesson"]})</code>. <code>str()</code> of a dictionary uses single quotes, which isn't JSON, and no end-of-text marker goes in.</details>
<details><summary>Hint 2: save_jsonl writes the wrong lines</summary>One line per row: <code>f.write(json.dumps(row, ensure_ascii=False) + "\n")</code> inside <code>with open(path, "w", encoding="utf-8") as f:</code>. Use the <code>path</code> parameter, not a file name of your own, and <code>json.dumps</code>, not <code>str()</code>.</details>
<details><summary>Hint 3: "isn't committed yet", or the committed rows differ</summary>Run <code>uv run python work/llm-finetune-data/prepare.py</code> with the fake model running, then <code>git add work/llm-finetune-data</code> and commit. The check reads your last commit, so after changing a function, run it and commit again.</details>

## Task 6: Run it on a real model

<details><summary>Hint 1: there's no live_run.json, or it says course-model</summary>Put your real provider's three settings in the <code>.env</code> at the top of the course folder (next to <code>curriculum.toml</code>), not the one in <code>work/llm-finetune-data/</code>. Then run <code>uv run course live llm-finetune-data</code> and commit <code>work/llm-finetune-data/live_run.json</code>.</details>
<details><summary>Hint 2: 429, or fewer than 3 answered requests</summary>The free tier's limit was hit, even after the code's retries. Wait a minute (or until tomorrow for a daily limit) and run <code>uv run course live llm-finetune-data</code> again: it writes a new record.</details>
<details><summary>Hint 3: 402</summary>The key's project has billing turned on with no credit. Make a new key in a new project, on the free tier.</details>
<details><summary>Hint 4: Ollama: couldn't reach localhost:11434</summary>Ollama must run on the machine your code runs on. In a Codespace, install it there (<code>curl -fsSL https://ollama.com/install.sh | sh</code>), run <code>ollama serve</code> in another terminal, and <code>ollama pull llama3.2:3b</code>.</details>
<details><summary>Hint 5: "replies look like the JSON asked for" fails</summary>The model ignored the shape it was asked for, which small models do. Read the reply the message shows. Then pick a model that supports structured output (see <em>Real models</em>), put it in <code>LLM_MODEL</code> in the <code>.env</code> at the top of the course folder, run <code>uv run course live llm-finetune-data</code> again, and commit the new <code>live_run.json</code>.</details>

## Task 7: Write a data card

<details><summary>Hint 1: the size table doesn't match</summary>Copy the per-lesson numbers from the end of your <code>prepare.py</code> report, and the totals from its <code>Saved</code> line. The check counts your committed <code>train.jsonl</code> and <code>validation.jsonl</code>, so commit them first.</details>
<details><summary>Hint 2: "N of the M train rows" is wrong</summary>N is the generated rows in <code>train.jsonl</code>, M all its rows: both are in the <code>Saved ...</code> line of the report.</details>
