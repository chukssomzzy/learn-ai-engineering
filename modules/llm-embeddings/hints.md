# Hints: Embeddings and search

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Before anything: the packages and the model

<details><summary>Hint 1: "No module named 'sentence_transformers'" (or 'torch', or 'numpy')</summary>The packages that run the model aren't installed: a plain <code>uv sync</code>, or rebuilding a Codespace, removes them. In the course folder, run <code>uv sync --group retrieval</code>. On an Intel Mac, PyTorch has no builds: use a GitHub Codespace (see the top of the lesson).</details>
<details><summary>Hint 2: "We couldn't connect to 'https://huggingface.co'"</summary>The model isn't on your computer yet. While you're online, run <code>uv run course models</code> once in the course folder. If it happens only in the checks, your <code>load_model</code> doesn't pin the revision: <code>SentenceTransformer(MODEL_NAME, revision=REVISION, device="cpu")</code>.</details>
<details><summary>Hint 3: a check takes a while</summary>That's normal: each check run loads PyTorch and the model, about half a minute. If it's stopped for taking too long, look for a loop that never ends.</details>

## Task 1: Embed a sentence

<details><summary>Hint 1</summary>Three pieces: <code>REVISION</code> (the commit id, in quotes, from <em>The model: downloaded once, pinned, on the CPU</em>), <code>load_model</code> (one <code>return</code> line) and <code>embed</code> (two lines). Try the session in <em>Embedding a sentence</em> first.</details>
<details><summary>Hint 2: load_model</summary><code>return SentenceTransformer(MODEL_NAME, revision=REVISION, device="cpu")</code>, indented under the docstring. Keep <code>@cache</code> on the line just above <code>def load_model():</code>.</details>
<details><summary>Hint 3: embed</summary><code>model = load_model()</code>, then <code>return model.encode(texts, normalize_embeddings=True)</code>. Give back the array itself: no <code>.tolist()</code>, no loop over the texts.</details>
<details><summary>Hint 4: "doesn't say device="cpu""</summary>Without it, sentence-transformers uses a graphics chip if it finds one, and the numbers differ a little from everyone else's. Add <code>device="cpu"</code> inside <code>SentenceTransformer(...)</code>.</details>
<details><summary>Hint 5: "loaded the model while it was being read", or "outside load_model"?</summary>Code at the left edge of <code>search.py</code>, outside every function, runs as soon as the file is read. Delete any test line at the bottom, like <code>print(embed([...]).shape)</code>, and any <code>MODEL = SentenceTransformer(...)</code> outside <code>load_model</code>: make the model only inside <code>load_model</code>, on its <code>return</code> line. Try things at the <code>&gt;&gt;&gt;</code> prompt instead.</details>

## Task 2: Rank chunks by similarity

<details><summary>Hint 1: cosine</summary><code>return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))</code>. <code>a @ b</code> alone is the dot product: 24 for <code>[3, 4]</code> and <code>[4, 3]</code>, not 0.96.</details>
<details><summary>Hint 2: rank</summary>Score every chunk at once, <code>scores = vectors @ query_vector</code>. Pair each score with its chunk, <code>for score, chunk in zip(scores, chunks): pairs.append((float(score), chunk))</code>, sort with <code>pairs.sort(key=get_score, reverse=True)</code>, and <code>return pairs[:k]</code>. Write <code>def get_score(pair): return pair[0]</code> too, at the left edge.</details>
<details><summary>Hint 3: "lowest first"?</summary>The best match has the HIGHEST score: sort with <code>reverse=True</code>.</details>
<details><summary>Hint 4: search</summary><code>query_vector = embed([query])[0]</code>, then <code>return rank(query_vector, chunks, vectors, k)</code>. Pass <code>k</code> on, or a caller's <code>k=1</code> is ignored.</details>

## Task 3: Chunk whole lessons

<details><summary>Hint 1</summary>Build the texts first, then the dictionaries. The steps are in Task 3: <code>texts = []</code>, <code>current = []</code>, a loop over <code>lesson["text"].split("\n\n")</code>, and the last chunk after the loop.</details>
<details><summary>Hint 2: when does a chunk end?</summary>Before you add a paragraph, check <code>if current and len("\n\n".join(current + [paragraph])) > max_chars:</code>. If so, append <code>"\n\n".join(current)</code> to <code>texts</code> and empty <code>current</code>. Then append the paragraph to <code>current</code> either way. Use <code>&gt;</code>, not <code>&gt;=</code>: exactly 800 is allowed.</details>
<details><summary>Hint 3: "trimmed (strip())"</summary>Keep the paragraphs exactly as they are: no <code>strip()</code>. Joined back with <code>"\n\n"</code>, your chunks must give the lesson's text exactly.</details>
<details><summary>Hint 4: the dictionaries</summary>Start a third empty list, <code>chunks = []</code>. Then <code>for n, text in enumerate(texts):</code> and append <code>{"id": f"{lesson['slug']}#{n}", "lesson": lesson["slug"], "title": lesson["title"], "track": lesson["track"], "text": text}</code> to it, and <code>return chunks</code> after the loop. Note the single quotes inside the f-string.</details>

## Task 4: Run it on a real model

<details><summary>Hint 1: embed_hosted</summary>The whole function is in Task 4, step 2: one <code>post(client, "/embeddings", {"model": model, "input": texts})</code>, then each vector at its index, divided by its length.</details>
<details><summary>Hint 2: "sent N requests"?</summary>Send every text in one request: <code>"input": texts</code>, the whole list. Don't loop over the texts calling <code>post</code>.</details>
<details><summary>Hint 3: "not in the order of the texts"?</summary>Don't append the vectors in the order they come: put each where its index says, <code>vectors[item.get("index", 0)] = ...</code>, in a list made with <code>[None] * len(texts)</code>.</details>
<details><summary>Hint 4: KeyError: 'index' or 'usage'?</summary>Gemini, like some other providers, leaves out a field that holds its default value: the first item has no <code>"index"</code>, because it's 0. Read it with <code>item.get("index", 0)</code>. Gemini sends no <code>"usage"</code> either, and <code>embed_hosted</code> doesn't need it.</details>
<details><summary>Hint 5: "Connection refused" when you try compare.py</summary>The fake model isn't running. Open a second terminal and run <code>uv run course fake-llm llm-embeddings</code>. If port 8100 is taken by another module's fake, stop that one with Ctrl+C first. If you can't, use <code>--port 8101</code> and change <code>LLM_BASE_URL</code> in <code>work/llm-embeddings/.env</code> to match.</details>
<details><summary>Hint 6: course live says LLM_EMBED_MODEL is missing</summary>Add a line to the <code>.env</code> at the top of the course folder (next to <code>curriculum.toml</code>): <code>LLM_EMBED_MODEL=gemini-embedding-001</code> on Gemini, or <code>LLM_EMBED_MODEL=nomic-embed-text</code> on Ollama (after <code>ollama pull nomic-embed-text</code>).</details>
<details><summary>Hint 7: the check says Git is tracking a .env file, or a file "looks like" a key</summary>Run the steps the message gives: <code>git rm --cached</code> with the file's path, make sure the <code>.gitignore</code> at the top of the course folder has a line <code>.env</code>, and commit. If a real key was committed, treat it as leaked even if you never pushed: delete it on the provider's website and make a new one.</details>

## Task 5: Recommend related lessons

<details><summary>Hint 1</summary>One vector per lesson: the average of its chunks' rows, <code>vectors[rows].mean(axis=0)</code>, divided by its own length. Then score every other lesson against the one you were given with <code>@</code>.</details>
<details><summary>Hint 2: "it should score 1.0"?</summary>An average of unit vectors is shorter than 1. Normalise it: <code>average / np.linalg.norm(average)</code>, for every lesson.</details>
<details><summary>Hint 3: the lesson itself is in the list?</summary>Skip it: <code>if lesson != slug:</code> before you add a pair.</details>
