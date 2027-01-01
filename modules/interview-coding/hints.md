# Hints: The coding round

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Task 1: Top-k cosine search

<details><summary>Hint 1: the zero-vector rule</summary>Compute each vector's own length first (the square root of the sum of its squares). If either the query's length or a candidate's length is 0, that pair's score is 0.0 -- don't divide by it.</details>
<details><summary>Hint 2: ties by index</summary>Sort by <code>(-score, index)</code>: Python's <code>sorted()</code> compares tuples left to right, so a tie on score falls through to the index, lower first.</details>
<details><summary>Hint 3: k &gt; len(vectors)</summary>Take <code>min(k, len(vectors))</code> items from your sorted list -- never pad the result with anything else.</details>
<details><summary>Hint 4: the dimension check</summary>Before scoring anything, check every vector (including the query) has the same <code>len()</code>; raise <code>ValueError</code> the moment one doesn't.</details>

## Task 2: Retry with backoff

<details><summary>Hint 1: which statuses</summary><code>is_retryable</code>: <code>status is None or status == 429 or 500 &lt;= status &lt; 600</code>. Nothing else -- a plain <code>if status &gt;= 400</code> would wrongly retry a 400.</details>
<details><summary>Hint 2: full jitter</summary><code>rand.uniform(0, min(cap, base * 2 ** attempt))</code>. Don't add a minimum: full jitter's whole point is that the wait can be anywhere from 0 up to the ceiling, every time.</details>
<details><summary>Hint 3: the retry loop</summary>A plain <code>for attempt in range(attempts):</code> loop: try <code>fn()</code>, return on success; on a non-retryable <code>HTTPError</code>, re-raise it at once; on a retryable one, if this was the last attempt, re-raise it (no sleep); otherwise sleep (honouring <code>retry_after</code> if it's set, else <code>backoff_delay()</code>) and loop again.</details>
<details><summary>Hint 4: "the exact sleep sequence" in a check</summary>A check that asserts an exact sequence has given you a <code>rand</code> whose <code>.uniform(a, b)</code> always returns the same thing (often <code>b</code>, the upper bound) -- work out by hand what each attempt's <code>backoff_delay()</code> would then be, and check your <code>sleep</code> was called with exactly those numbers, in that order.</details>

## Task 3: A rate limiter

<details><summary>Hint 1: storing one bucket per key</summary>A dict from key to <code>(tokens, last_refill_time)</code>. A key you haven't seen before starts full: <code>capacity</code> tokens, refilled as of right now.</details>
<details><summary>Hint 2: refilling</summary>On every call, for that key: <code>tokens = min(capacity, tokens + (now - last) * rate)</code>, then update <code>last</code> to <code>now</code>. Do this before checking whether there's enough to spend, in both <code>allow()</code> and <code>wait_time()</code>.</details>
<details><summary>Hint 3: wait_time's formula</summary>If there's already enough, 0.0. Otherwise, <code>(cost - tokens) / rate</code> -- how long, at the refill rate, until the shortfall is made up.</details>

## Task 4: A streamed-response parser

<details><summary>Hint 1: buffering at the byte level</summary>Keep one running <code>bytes</code> buffer. Append each incoming chunk to it, then pull out and remove complete lines (split on <code>b"\n"</code>) in a loop. Only decode a line to text (<code>.decode("utf-8")</code>) once you've pulled the WHOLE line out, never a raw chunk on its own -- that's what keeps a split multi-byte character intact.</details>
<details><summary>Hint 2: multi-line data fields</summary>SSE allows several <code>data:</code> lines in a row before the blank line that ends the message; join their payloads with <code>"\n"</code> before calling <code>json.loads</code> on the result (or returning the literal string, for <code>[DONE]</code>).</details>
<details><summary>Hint 3: reassembling tool calls by index</summary>Keep a dict from <code>index</code> to <code>{"id", "name", "arguments"}</code>. For every tool-call delta you see (whatever its index), look up (or create) that index's entry, keep its <code>id</code>/<code>name</code> once you see them, and always append the fragment onto <code>arguments</code>. At the end, sort the dict's entries by index.</details>
<details><summary>Hint 4: testing every split point</summary>Build the whole raw SSE byte string once (your test's own fixture). Then for every <code>i</code> in <code>range(len(raw) + 1)</code>, feed <code>[raw[:i], raw[i:]]</code> through <code>parse_sse</code> and <code>assemble</code>, and check you get the same final result every time -- that sweep is what actually proves the byte-buffering is right, not any single hand-picked split.</details>

## Task 5: The AI-assisted round

<details><summary>Hint 1: where the bugs hide</summary>All three only show up with NESTED transactions (a <code>begin()</code> inside a <code>begin()</code>). A test that only ever opens one transaction at a time won't catch any of them.</details>
<details><summary>Hint 2: three things to test specifically</summary>(1) After two nested <code>set()</code> calls on the same key, does <code>get()</code> see the INNER one? (2) After <code>begin()</code> then <code>abort()</code>, is a transaction still open (check <code>in_transaction()</code>)? (3) After an inner <code>set()</code> then <code>abort()</code>, did the OUTER transaction's own value survive untouched?</details>
<details><summary>Hint 3: once you've found one</summary>Each bug is a single wrong word: which end of a list something reads from, or which method call undoes an open transaction. Read every line of <code>begin</code>, <code>commit</code>, <code>abort</code>, <code>get</code> and <code>set</code> slowly, and ask "what if there are two levels open?" at each one.</details>

## Task 6: Run it on a real model

<details><summary>Hint 1: it raises NotImplementedError</summary><code>live.py</code> calls straight into YOUR <code>retry()</code>, <code>TokenBucket</code> and <code>parse_sse()</code>/<code>assemble()</code>. Finish Tasks 2-4 (so none of them still raise) before you try this one.</details>
<details><summary>Hint 2: trying it on the fake first</summary><code>uv run course fake-llm interview-coding</code> in one terminal, then <code>uv run python work/interview-coding/live.py</code> in another, with this module's own <code>.env</code> copied from <code>.env.example</code>.</details>
<details><summary>Hint 3: 429 on the real run</summary>A free tier's rate limit. Your own <code>retry()</code> should already be handling this (that's the point) -- if it isn't, re-check Task 2's <code>is_retryable</code>.</details>
<details><summary>Hint 4: the record doesn't match</summary>Don't hand-edit <code>streams.jsonl</code> or <code>live_run.json</code>, and don't mix files from two different runs: commit the pair that came out of the same <code>uv run course live interview-coding</code>.</details>

## Task 7: A chunker

<details><summary>Hint 1: splitting into sentences losslessly</summary>Find each sentence-ending punctuation mark (<code>.</code>, <code>!</code>, <code>?</code>) followed by whitespace (or the end of the text), and split right after that whitespace -- not before it. Every piece then keeps its own trailing space, so joining all the pieces back together, in order, with nothing else, rebuilds the original text exactly.</details>
<details><summary>Hint 2: measuring size, and leaving room for overlap</summary>Use <code>count_tokens(piece)</code>, never <code>len(piece)</code>. Since <code>overlap</code> is part of <code>max_tokens</code>, not extra, pack NEW content against a smaller budget, <code>max_tokens - overlap</code>: add one sentence-piece at a time, checking the running total with <code>count_tokens()</code> after each addition, and start a new chunk when adding the next one would go over that budget. The overlap gets prepended afterwards (Hint 4), on top of that budget, so the finished chunk still fits inside <code>max_tokens</code>.</details>
<details><summary>Hint 3: hard-splitting one long sentence</summary>Try the whole sentence first against that same budget; if it's too long, search for the longest PREFIX (by character count, counting down from the full length) whose <code>count_tokens()</code> fits, cut there, and repeat on what's left. This never loses or duplicates a character, because you're always slicing the original string, never rebuilding it from token ids. If not even ONE character fits the budget (a heavy emoji can cost more tokens than a small budget on its own), take that one character anyway -- you have to make progress, and you can't split a character.</details>
<details><summary>Hint 4: building the overlap</summary>For chunk <i>i</i> (not the first), take the END of chunk <i>i-1</i>'s own final text: search for the longest SUFFIX whose <code>count_tokens()</code> fits inside <code>overlap</code>, the same kind of search as Hint 3 but from the other end -- except here, if nothing fits (not even one character), it's fine to fall back to no overlap at all rather than force one. Prepend whatever you found, and record its length as this chunk's <code>"overlap"</code>.</details>
<details><summary>Hint 5: checking yourself</summary>Write the reconstruction check as your own first test, before anything else: <code>chunks[0]["text"] + "".join(c["text"][c["overlap"]:] for c in chunks[1:]) == text</code>. If that fails, nothing else about your chunker matters yet.</details>

## Task 8: Eval metrics

<details><summary>Hint 1: duplicates in recall_at_k</summary>Turn <code>retrieved[:k]</code> into a <code>set</code> before intersecting with <code>relevant</code>, so a repeated id is counted once.</details>
<details><summary>Hint 2: reciprocal_rank's "first occurrence"</summary>Walk <code>retrieved</code> from the front; the first id that's in <code>relevant</code> sets the rank (1 for the first position), whether or not it appears again later.</details>
<details><summary>Hint 3: the ideal ranking for nDCG</summary><code>IDCG@k</code> sorts every id with a positive relevance, by relevance descending, and scores the first <code>k</code> of THAT list the same way you score the real ranking -- it's the best any ranking of those same ids could possibly do.</details>
<details><summary>Hint 4: pass_hat_k's formula</summary><code>math.comb(c, k) / math.comb(n, k)</code> per task (c passes out of n runs), averaged over every distinct task id in <code>records</code>.</details>
