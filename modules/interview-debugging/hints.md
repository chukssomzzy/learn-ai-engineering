# Hints: The debugging round

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Task 1: The failing test

<details><summary>Hint 1: "I can't find work/interview-debugging/my_tests/..."</summary>Did you run <code>uv run course start interview-debugging</code>? The given test ships with the starter; don't delete it.</details>
<details><summary>Hint 2: where the bug is</summary>Look at <code>chunk_text()</code> in <code>desk/retrieval.py</code>, specifically the line that computes where the NEXT chunk starts from the previous one's end and the overlap.</details>
<details><summary>Hint 3: the arithmetic</summary>If a chunk ends at word index <code>end</code> and the next one should overlap it by <code>overlap</code> words, the next chunk's first word is at index <code>end - overlap</code>, not one past it.</details>

## Task 2: Retrieval and metric bugs

<details><summary>Hint 1: the cosine bug</summary>A real cosine similarity divides the dot product by the LENGTH of each vector (its norm: the square root of the sum of its squared values). Look at <code>cosine()</code> in <code>desk/retrieval.py</code> -- does it do that division anywhere?</details>
<details><summary>Hint 2: proving it</summary>Build two vectors that point in exactly the same direction but have different sizes (the same words, one of them repeated many times), and check whether <code>cosine()</code> gives them the same score. A fixed cosine should.</details>
<details><summary>Hint 3: the recall@k bug</summary>Look at how <code>recall_at_k()</code> in <code>desk/retrieval.py</code> counts a "hit". If the same gold id shows up twice in the retrieved list, does it get counted once or twice?</details>
<details><summary>Hint 4: proving it</summary><code>recall_at_k(["g1", "g1"], ["g1"])</code> should never be able to go above 1.0 -- a perfect score is 1.0, not more.</details>

## Task 3: Context bugs

<details><summary>Hint 1: the truncation bug</summary>Look at <code>build_context()</code> in <code>desk/agent.py</code>. It joins the chunks, THEN appends the question, THEN truncates the whole thing to the word budget. What happens to the question if the chunks alone already reach the budget?</details>
<details><summary>Hint 2: the fix</summary>Work out how many words the question itself needs BEFORE you start adding chunks, and only fill the rest of the budget with chunks.</details>
<details><summary>Hint 3: the citation bug</summary>Look at <code>dedupe_citations()</code> in <code>desk/agent.py</code>. It builds <code>citation_map</code> from <code>chunks</code> (the list BEFORE duplicates are removed) but returns <code>deduped</code> (the list AFTER). Are those two lists lined up the same way?</details>
<details><summary>Hint 4: proving it</summary>Give it chunks where the FIRST two share a source id (so one gets dropped) and the third doesn't. After dedup, does <code>citation_map[2]</code> name the source that's actually second in the deduplicated list?</details>

## Task 4: Agent bugs

<details><summary>Hint 1: the ticket-error bug, part one</summary>Look at <code>get_ticket()</code> in <code>desk/agent.py</code>. When the id doesn't exist, what does the error message actually say? Would a model (or a person) know what to try next from that message alone?</details>
<details><summary>Hint 2: the ticket-error bug, part two</summary>Look at <code>run_agent()</code> in <code>desk/agent.py</code>. It builds a variable called <code>last_call</code> and sets it every time through the loop -- but does anything ever CHECK it against the current call before trying again? Once the same (tool, arguments) pair has already failed, don't run it a second time -- stop with a clear answer, or substitute an error result into the conversation and keep going.</details>
<details><summary>Hint 3: the parallel-tool-call bug</summary>Still in <code>run_agent()</code>: when the model's message has more than one tool call (<code>message["tool_calls"]</code> with 2+ items), how many of them does the loop actually answer with a <code>"tool"</code> message before it asks the model anything else?</details>
<details><summary>Hint 4: why that crashes</summary>A real provider (and the course's fake) refuses a request where an earlier assistant turn's tool call was never answered: 400, "tool_call_ids did not have response messages". Answer every one of them.</details>

## Task 5: Production bugs

<details><summary>Hint 1: the retry bug</summary>Look at the tuple of statuses <code>retry_call()</code> retries, in <code>desk/agent.py</code>. A 400 means the request itself is wrong -- does retrying it make sense? What's the one status in that tuple that shouldn't be there?</details>
<details><summary>Hint 2: the cache bug</summary>Look at <code>ResponseCache.key()</code> in <code>desk/agent.py</code>. It's given <code>question</code>, <code>model</code> and <code>system_prompt</code> -- does it actually use all three?</details>
<details><summary>Hint 3: proving the cache bug</summary>Cache an answer for one model, then ask the SAME question for a DIFFERENT model. A fixed cache should miss (return <code>None</code>), not hand back the first model's answer.</details>

## Task 6: Run it on a real model

<details><summary>Hint 1: it still loops on the fake</summary>If <code>uv run python work/interview-debugging/live.py</code> still hits the step limit on the ticket question, Task 4's repeat-guard fix isn't done yet (or isn't actually being checked before the SECOND identical call, not just logged).</details>
<details><summary>Hint 2: it crashes on the fake</summary>A crash on the third question (the one that asks about a ticket AND the refund policy) means Task 4's parallel-tool-call bug isn't fixed: some tool_call_id is still going unanswered.</details>
<details><summary>Hint 3: "There's no ... run.jsonl yet" or "live_run.json yet"</summary>Run <code>uv run course live interview-debugging</code> in the course folder, after filling in the course folder's <code>.env</code> with a real provider's key. That command writes both files: you never write them yourself.</details>
<details><summary>Hint 4: 429</summary>A free tier's rate limit. Wait a minute, then run the command again.</details>
<details><summary>Hint 5: "isn't committed yet"</summary><code>git add work/interview-debugging/run.jsonl work/interview-debugging/live_run.json</code>, then commit. Add them by name, not with <code>git add -A</code>.</details>
