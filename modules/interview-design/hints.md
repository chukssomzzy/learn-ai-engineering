# Hints: The system design round

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Task 1: Clarify

<details><summary>Hint 1: the format</summary>One line per question: <code>- [category] your question?</code>. The eight categories, spelled exactly: <code>users</code>, <code>scale</code>, <code>latency</code>, <code>quality bar</code>, <code>data</code>, <code>safety</code>, <code>cost</code>, <code>integrations</code>.</details>
<details><summary>Hint 2: "no question tagged [...]"</summary>Cover every one of the eight categories at least once; the rest of your 8+ questions can repeat a category.</details>
<details><summary>Hint 3: "looks like a placeholder, not something you'd actually ask"</summary>Each tagged line needs either a real question mark, or at least 25 characters -- "- [cost] ?" or "- [cost] budget" aren't real questions yet.</details>
<details><summary>Hint 4: "doesn't say much with numbers"</summary>Under a <code>## Assumptions</code> heading, write at least 3 separate numbers: "I'll assume 12,000 site visitors a day, about 1.5 support messages each, so ~18,000 requests a day" counts (that's three); "a reasonable number of visitors" does not.</details>

## Task 2: Estimate

<details><summary>Hint 1: a function still raises NotImplementedError</summary>Replace its <code>raise NotImplementedError</code> line with your code, following the docstring just above it. Keep the <code>def</code> line, including every keyword name, exactly as the starter has it.</details>
<details><summary>Hint 2: your result doesn't match the worked example</summary>Run it yourself, in a Python prompt (<code>uv run python -i work/interview-design/estimates.py</code>) with the lesson's exact numbers, and compare each step of your formula against the function's own docstring. The checks also try a second, unpublished scenario and a non-default <code>overhead</code> -- if only the lesson's own numbers come out right, something's hard-coded instead of computed.</details>
<details><summary>Hint 3: tokens_per_request or tokens_per_second_needed returns the wrong shape</summary>Both return a <strong>dictionary</strong> with two keys (<code>{"input": ..., "output": ...}</code> and <code>{"prefill": ..., "decode": ...}</code>), not a tuple and not a single number.</details>
<details><summary>Hint 4: "ASSUMPTIONS still has the starter's placeholder value (0)"</summary>Fill in every key in <code>ASSUMPTIONS</code> with your own number from Task 1's <code>questions.md</code> -- the lesson's worked-example numbers are a fixture for testing your functions, not your own design's numbers.</details>

## Task 3: The design doc

<details><summary>Hint 1: a missing section</summary>All eleven headings, worded exactly as the lesson's template: <code>## Requirements</code>, <code>## Estimates</code>, <code>## Architecture</code>, <code>## Data and retrieval</code>, <code>## Models</code>, <code>## Evals</code>, <code>## Failure modes</code>, <code>## Cost</code>, <code>## Security</code>, <code>## Rollout</code>, <code>## What I'd cut</code>.</details>
<details><summary>Hint 2: over the word limit</summary>300 words per section. A fenced diagram's own lines don't count, so a long ASCII diagram won't push you over.</details>
<details><summary>Hint 3: "doesn't state a latency SLO in the form the check reads"</summary>Somewhere in Requirements, its own line: <code>**Latency SLO (p95):** 4 s</code> (or <code>ms</code>). The two asterisks and the exact words matter.</details>
<details><summary>Hint 4: "doesn't hold the same table render_estimates.py prints"</summary>Run <code>uv run python work/interview-design/render_estimates.py</code> and paste its ENTIRE output into the Estimates section, as a plain table or inside a fenced code block -- either is fine, cell by cell is what's checked, not byte for byte. If you've edited <code>estimates.py</code> since you last pasted it, run the renderer again -- the two drift the moment one changes without the other.</details>
<details><summary>Hint 5: "has no diagram"</summary>A fenced code block in Architecture, either way: three backticks, then either <code>mermaid</code> and a few lines of <code>A --> B</code>, or a few lines of plain ASCII boxes and arrows, then three backticks to close it. Unfenced ASCII art doesn't count -- the check can only find what's inside a fence.</details>
<details><summary>Hint 6: "latency-budget table's p95 column sums to ... over its own stated SLO"</summary>Either lower a step's own p95 estimate (is retrieval really that slow?), or raise your stated SLO in Requirements and say, honestly, why that's still fast enough. A <code>Total</code> or <code>Sum</code> row is fine to add -- it's skipped when the column is summed, so it won't double-count.</details>
<details><summary>Hint 7: "has no table with detection and mitigation columns" (Failure modes)</summary>A Markdown table with at least these three columns: <code>failure</code> (or similar), <code>detection</code>, <code>mitigation</code> -- at least 5 rows, and a few real words in every detection and mitigation cell, not a blank one.</details>
<details><summary>Hint 8: "doesn't name a real metric" (Evals)</summary>Name a metric this course actually taught: <code>recall@5</code>, <code>precision</code>, <code>faithfulness</code>, <code>pass^k</code>, a written-out "recall at 5," or a "deflection rate" all count. Also state your eval set's size, as its own number, somewhere in the same section -- the "5" in <code>recall@5</code> doesn't count as that number.</details>

## Task 4: Defend a trade-off

<details><summary>Hint 1: the headings</summary><code>## Alternative A: &lt;your own name&gt;</code> and <code>## Alternative B: &lt;your own name&gt;</code> (the check only needs the prefix "Alternative A" / "Alternative B"), then <code>## Decision</code> and <code>## Flip condition</code>, worded exactly for those last two.</details>
<details><summary>Hint 2: "has no **Cost per 1,000 requests:** line"</summary>Inside each alternative's own section: <code>**Cost per 1,000 requests:** $X.XX</code>, with the two asterisks on each side (<code>~$X.XX</code> and <code>about $X.XX</code> both read fine too).</details>
<details><summary>Hint 3: "Neither alternative's ... matches what your own estimates.py computes"</summary>Take your design's own <code>daily_cost(...)</code> from <code>estimates.py</code>, divide by <code>requests_per_day</code>, and multiply by 1,000 -- that's the number one of your two alternatives (whichever one is your actual design) should quote.</details>
<details><summary>Hint 4: "doesn't name which alternative you'd ship"</summary>Write the words "Alternative A" or "Alternative B" somewhere in the Decision section.</details>
<details><summary>Hint 5: "Flip condition ... has no number in it"</summary>A concrete threshold: "if traffic passed 100,000 requests a day" or "if the budget dropped below $200/month," not "if things changed."</details>

## Task 5: Run it on a real model

<details><summary>Hint 1: "There's no ... review.jsonl yet" or "live_run.json yet"</summary>Run <code>uv run course live interview-design</code> in the course folder, after filling in the course folder's <code>.env</code> with a real provider's key (see <code>interview-loop</code>'s Task 5 for where to get one). That command writes both files.</details>
<details><summary>Hint 2: the command says a setting is missing</summary>Your real provider's key goes in the <code>.env</code> at the top of the course folder (next to <code>curriculum.toml</code>), not the one in <code>work/interview-design/</code>, which is only for the fake model.</details>
<details><summary>Hint 3: "review.json isn't committed yet"</summary><code>git add work/interview-design/review.jsonl work/interview-design/review.json work/interview-design/live_run.json</code>, then commit. Add them by name.</details>
<details><summary>Hint 4: typing into the terminal doesn't seem to do anything</summary>Put your three follow-up answers in a file instead, separated by lines of three dashes (<code>---</code>), and pass it with <code>--answers &lt;file&gt;</code> (or <code>INTERVIEW_ANSWERS=&lt;file&gt;</code> in your <code>.env</code>, which works through <code>course live</code> too).</details>

## Task 6: A second prompt

<details><summary>Hint 1: which prompt to pick</summary>Open <code>data/interview/design-prompts.jsonl</code> and pick anything but <code>dp-01</code> (your own brief). A document-processing pipeline (<code>dp-04</code>) or a coding assistant (<code>dp-05</code>) make a good contrast.</details>
<details><summary>Hint 2: "doesn't name a prompt ... other than dp-01"</summary>Write the id you picked, like <code>dp-04</code>, somewhere in <code>design2.md</code> -- in Requirements is the natural place.</details>
<details><summary>Hint 3: "reads ... the same as design.md"</summary>This has to be a real second design for a different brief, not <code>design.md</code> copied with a few words changed -- a different request path, different hard part, different numbers throughout.</details>
<details><summary>Hint 4: the rest of the checks</summary>Exactly the same structural shape as Task 3's <code>design.md</code> -- eleven sections, the word limit, a diagram, a latency table that fits its own SLO, a 5-row failure-mode table with real detection and mitigation cells, and a named metric and dataset size in Evals. There's no estimates.py cross-check here: this prompt's numbers are a different shape from your main design's.</details>

## Task 7: The bad day

<details><summary>Hint 1: the three sections</summary><code>## Fallback design</code>, <code>## Fallback cost</code>, <code>## What degrades</code>, worded exactly.</details>
<details><summary>Hint 2: "fallback cost ... is the same as tradeoff.md's main design"</summary>A genuine fallback changes something (a smaller model, a shorter context, no retrieval) -- recompute its cost from <code>estimates.py</code> with those different numbers, rather than copying your main design's figure.</details>
<details><summary>Hint 3: "What degrades section lists fewer than 2 things"</summary>Bullet points (<code>-</code> or <code>*</code>), each naming something a real user would notice: a slower reply, a shorter answer, no citations, and so on.</details>
