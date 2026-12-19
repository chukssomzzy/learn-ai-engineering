# Hints: Retrieval tuning

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Before anything

<details><summary>Hint 1: the first run takes minutes</summary>The first time <code>tune.py</code> meets a chunking, it embeds every chunk: a few minutes for all of them on a Codespace. The vectors are kept in <code>.cache/course-embeddings/</code> in the course folder, so the next run takes seconds. If you see a warning about unauthenticated requests and <code>HF_TOKEN</code>, ignore it: the models are public.</details>
<details><summary>Hint 2: "No module named 'sentence_transformers'", or a model can't be found</summary>The retrieval packages aren't installed (a plain <code>uv sync</code> removes them). In the course folder: <code>uv sync --group retrieval</code>, then <code>uv run course models llm-retrieval-tuning</code> to fetch the three models.</details>
<details><summary>Hint 3: "NameError: name 'index' is not defined" (or 'dev')</summary>The prompt forgets everything you typed when you restart it. Type the setup lines again first: <code>index = build_index(chunk_all(chunk_lesson))</code>, <code>dev, held_out = split(load_test_set())</code>, <code>dev = answerable(dev)</code>. Your functions are probably fine.</details>
<details><summary>Hint 4: the check says Git is tracking a .env file</summary>Run the three steps the message gives: <code>git rm --cached</code> with the file's path (the file stays on your disk), make sure the <code>.gitignore</code> at the top of the course folder has a line <code>.env</code>, and commit. If a real key was in it, treat that key as leaked even if you never pushed: your earlier commit still holds it, in your Git history. Delete it on the provider's website and make a new one.</details>
<details><summary>Hint 5: the check says results.json doesn't match</summary>Never edit <code>results.json</code> by hand: run <code>uv run python work/llm-retrieval-tuning/tune.py</code> again once your code passes the task's other checks, then commit the new file.</details>

## Task 1: A baseline

<details><summary>Hint 1: vector_search</summary><code>search()</code> gives <code>(score, chunk)</code> pairs. Keep the chunks: <code>return [chunk for score, chunk in search(index, question, k)]</code>.</details>
<details><summary>Hint 2: measure never called search_fn</summary>Search with the function you're given, not <code>vector_search</code> by name: <code>chunks = search_fn(index, case["question"], k)</code>. Tasks 4 and 5 pass other searches.</details>
<details><summary>Hint 3: the shape of measure's result</summary>Start with <code>ranks = {}</code>; for each case, <code>ranks[case["id"]] = first_relevant_rank(chunks, case)</code>. Then return <code>{"recall@1": recall_at_k(ranks, 1), "recall@3": recall_at_k(ranks, 3), "recall@5": recall_at_k(ranks, 5), "mrr": mean_reciprocal_rank(ranks), "ranks": ranks}</code>.</details>

## Task 2: Chunk size and overlap

<details><summary>Hint 1: the loop of chunk_words</summary><code>words = lesson["text"].split()</code>, <code>texts = []</code>, <code>start = 0</code>. Then <code>while True:</code> append <code>" ".join(words[start:start + size])</code>; <code>if start + size >= len(words): break</code>; <code>start += size - overlap</code>. Return <code>make_chunks(lesson, texts)</code>.</details>
<details><summary>Hint 2: an extra chunk at the end</summary>Your loop went on after a chunk already reached the last word, so the last chunk only repeats the end of the one before. Stop as soon as <code>start + size >= len(words)</code>.</details>
<details><summary>Hint 3: verdict</summary><code>fixed, broken = flips(found(before, k), found(after, k))</code>. If <code>coin_chance(len(fixed), len(broken)) &lt; 0.05</code>, return <code>"beats the noise"</code> when <code>len(fixed) &gt; len(broken)</code>, else <code>"worse"</code>. Otherwise return <code>"no real change"</code>.</details>

## Task 3: Structure-aware chunks

<details><summary>Hint 1: a # line inside a code block started a section</summary>Before you test for a heading, flip <code>in_code = not in_code</code> when <code>line.lstrip().startswith("```")</code>, and only test for a heading when <code>not in_code</code>. The <code>.lstrip()</code> matters: some code blocks are indented inside numbered steps.</details>
<details><summary>Hint 2: the first section is missing</summary>Start with <code>heading = lesson["title"]</code>, so the lines before the first <code>##</code> heading make a section too. Add a section only when its lines hold some text: <code>if "\n".join(lines).strip():</code>.</details>
<details><summary>Hint 3: chunk_sections</summary>Keep two lists, <code>texts = []</code> and <code>headings = []</code>. For each section: a section of at most <code>max_chars</code> is one piece; a longer one gives <code>pack(split_sentences(text), max_chars, " ")</code>. For each piece, <code>texts.append(piece)</code> and <code>headings.append(heading)</code>. Then <code>chunks = make_chunks(lesson, texts)</code>, and with <code>header</code>: <code>for chunk, heading in zip(chunks, headings): chunk["header"] = lesson["title"] + SEPARATOR + heading</code>.</details>

## Task 4: Hybrid search

<details><summary>Hint 1: a chunk's length</summary>A chunk's length is how many words it has, repeats included: <code>sum(counts.values())</code>. <code>len(counts)</code> is the number of <em>different</em> words, too few for "stash the stash" (3 words).</details>
<details><summary>Hint 2: df counts a word too often</summary><code>df</code> is the number of chunks that have the word, not how often it appears. Update it once per chunk with the chunk's distinct words: <code>df.update(counts.keys())</code>.</details>
<details><summary>Hint 3: negative scores</summary>Use <code>idf = math.log(1 + (n - df + 0.5) / (df + 0.5))</code>: the <code>1 +</code> inside the log keeps it above 0.</details>
<details><summary>Hint 4: a repeated query word counts twice</summary>Loop over <code>set(tokenize(query))</code>, so each query word counts once.</details>
<details><summary>Hint 5: bm25_search, and "'&lt;' not supported between instances of 'dict' and 'dict'"</summary>Sorting <code>(score, chunk)</code> pairs crashes when two scores tie: Python goes on to compare the two chunks, and dictionaries have no order. Sort the positions instead: <code>scores = bm25_scores(index["bm25"], question)</code>, <code>order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)</code>, then <code>return [index["chunks"][i] for i in order if scores[i] &gt; 0][:k]</code>.</details>
<details><summary>Hint 6: hybrid_search</summary><code>by_id = {chunk["id"]: chunk for chunk in index["chunks"]}</code>. Fuse <code>[[c["id"] for c in vector_search(index, question, DEPTH)], [c["id"] for c in bm25_search(index, question, DEPTH)]]</code> with <code>rrf()</code>, then return <code>[by_id[chunk_id] for chunk_id in fused[:k]]</code>.</details>

## Task 5: Rerank

<details><summary>Hint 1: the reranker never sees more than k chunks</summary>Ask the first stage for <code>CANDIDATES</code> (20), not <code>k</code>: <code>candidates = first_stage(index, question, CANDIDATES)</code>. Keep <code>k</code> only at the end.</details>
<details><summary>Hint 2: the worst chunks come first</summary>A higher reranker score is a better answer: sort with <code>reverse=True</code>.</details>
<details><summary>Hint 3: the reranker never sees the headers</summary>Score <code>(question, search_text(chunk))</code>, not <code>chunk["text"]</code>: <code>search_text()</code> puts the header in front of the text.</details>
<details><summary>Hint 4: final_choice</summary>Two values, in one <code>return</code>: an experiment's name exactly as the report prints it, and one line on why. For example <code>return "sections + header", "best MRR on dev without a reranker; nothing beat the noise"</code>. Pick the one your evidence supports best, not this one.</details>
<details><summary>Hint 5: --held-out says you already scored it</summary>That's on purpose: you look once. Only if a bug in your code spoiled the run, delete the <code>"held_out"</code> part of <code>results.json</code>, fix the bug, and run it again.</details>

## Task 6: Run it on a real model

<details><summary>Hint 1: "Connection refused"</summary>The fake model isn't running. Open a second terminal and run <code>uv run course fake-llm llm-retrieval-tuning</code> in the course folder. If it says port 8100 is in use, read the first line in the other terminal: if it names another module, stop it with Ctrl+C and start this one, or use <code>--port 8101</code> and change <code>LLM_BASE_URL</code> in <code>work/llm-retrieval-tuning/.env</code> to match.</details>
<details><summary>Hint 2: rewrite_query</summary><code>reply = chat([{"role": "system", "content": REWRITE}, {"role": "user", "content": question}])</code>. Then take the first line that isn't blank: <code>for line in reply.splitlines():</code>, <code>query = line.strip().strip('"')</code>, <code>if query: return query</code>. After the loop, <code>return question</code>.</details>
<details><summary>Hint 3: the live run</summary>The real model's settings go in the <code>.env</code> at the top of the course folder (next to <code>curriculum.toml</code>), never in <code>work/llm-retrieval-tuning/.env</code>. Run <code>uv run course live llm-retrieval-tuning</code>, then commit <code>work/llm-retrieval-tuning/live_run.json</code>. With Ollama, it must run on the machine your code runs on: in a Codespace, install it there.</details>

## Task 7: Try a second embedding model

<details><summary>Hint 1: second_model_result</summary><code>index = build_index(chunks, model=SECOND_MODEL)</code>, then <code>return measure(index, cases, rerank_search)</code>. <code>search()</code> embeds the question with <code>index["model"]</code>, so the question and the chunks use the same model.</details>
