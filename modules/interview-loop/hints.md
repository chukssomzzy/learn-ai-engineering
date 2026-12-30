# Hints: How AI-engineer interviews work, and your portfolio

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Task 1: Map a posting

<details><summary>Hint 1: how many rows</summary>At least 8 rows of real data, not counting the header row or the line of dashes under it. One row per requirement in the posting you pasted.</details>
<details><summary>Hint 2: "map.md's row ... names the module slug ..., which isn't in curriculum.toml"</summary>A slug is the folder name under <code>modules/</code>, like <code>llm-rag</code> or <code>python-pydantic</code>, not the module's title ("Retrieval-augmented generation (RAG)"). Open <code>curriculum.toml</code> and copy the <code>slug = "..."</code> value.</details>
<details><summary>Hint 3: "which isn't a file in your committed repo" or "an empty evidence cell"</summary>The evidence cell can't be empty, and it has to name a FILE (not a folder) you've already <code>git add</code>ed, committed and pushed, not just saved to disk. Run <code>git status</code>: if the file shows up as untracked or modified, commit it first. If the work isn't in this repo at all, a public <code>https://</code> link is fine instead.</details>
<details><summary>Hint 4: the table itself</summary>A Markdown table needs three lines at minimum: the header row, a row of dashes under it (<code>|---|---|---|</code>), then your data rows. Every row needs exactly three cells, separated by <code>|</code>.</details>

## Task 2: Portfolio README

<details><summary>Hint 1: "has no ... section"</summary>Keep the three headings worded exactly as the template has them: <code>## Git capstone</code>, <code>## Python capstone</code>, <code>## LLM capstone</code>. Capital letters don't matter (<code>## git capstone</code> is fine too), but the words and the <code>##</code> do.</details>
<details><summary>Hint 2: "is missing its ... part"</summary>All five bold labels, in every section, each on its own: <code>**Problem:**</code>, <code>**What I built:**</code>, <code>**A number I measured:**</code>, <code>**Trade-off:**</code>, <code>**What I'd do next:**</code>. The two asterisks on each side matter: <code>**Problem:**</code>, not <code>*Problem:*</code> or plain <code>Problem:</code>.</details>
<details><summary>Hint 3: over the word limit</summary>150 words per section, counting every word after the heading. Cut adjectives and scene-setting; keep the problem, the number, and the trade-off.</details>
<details><summary>Hint 4: "doesn't quote any number"</summary>Open your committed <code>work/llm-capstone/baseline.json</code> and copy one of its values into the LLM capstone section, as the plain decimal (<code>0.82</code>) or as a whole or one-decimal percentage (<code>82%</code> or <code>82.0%</code>). A perfect score needs the percentage form: write <code>1.0</code> as <code>100%</code>, not as the bare decimal, which reads too much like a version number. If you never built that capstone, point at a public URL or another file you've committed instead, but still quote some number from something you actually committed (any JSON file under <code>work/</code> counts).</details>
<details><summary>Hint 5: a broken link</summary>Markdown links are <code>[text](path)</code>. Write the path the way GitHub itself would resolve it when you're viewing <code>work/interview-loop/portfolio.md</code>: relative to that same folder, like <code>../llm-capstone/pipeline.py</code>, or from the repo's root with a leading <code>/</code>, like <code>/work/llm-capstone/pipeline.py</code>. Either way, the file it points at must already be committed -- click the link on GitHub to be sure.</details>

## Task 3: Stories

<details><summary>Hint 1: "has no ... heading"</summary>Keep all three top-level headings (<code>## Story 1</code>, <code>## Story 2</code>, <code>## Deep dive</code>) and all the sub-headings under them (<code>### Situation</code>, <code>### Task</code>, <code>### Action</code>, <code>### Result</code> for each story; <code>### Decision</code>, <code>### Alternative</code>, <code>### Number</code>, <code>### What I'd change</code> for the deep dive).</details>
<details><summary>Hint 2: over the word limit</summary>250 words for the WHOLE story (all four of its parts added together), not 250 words per part.</details>
<details><summary>Hint 3: "says 'we' ... time(s) and 'I' only ..."</summary>Rewrite the Action section so it says what YOU did: "I checked out the branch and resolved each conflict," not "we resolved the conflicts." Count them if you're not sure: "I" needs to appear at least as often as "we".</details>
<details><summary>Hint 4: "doesn't name a file"</summary>Somewhere in the Deep dive, in backticks, a real path from your own committed repo: <code>`work/llm-capstone/pipeline.py`</code>, for example. It has to be a path with a <code>/</code> in it, and it has to actually be committed. If that code isn't in this repo, a bare <code>https://</code> link is fine instead.</details>

## Task 4: Your introduction

<details><summary>Hint 1: word count</summary>120 to 170 words. Paste it into any word counter, or count it yourself: most editors show the count at the bottom of the file.</details>
<details><summary>Hint 2: "doesn't name"</summary>Say "LLM capstone" somewhere (or "course assistant", what it's called elsewhere in the course).</details>
<details><summary>Hint 3: "doesn't name a number"</summary>Any digit counts: a score, a percentage, a count of anything. Pull one straight from your portfolio's LLM section.</details>

## Task 5: Run it on a real model

<details><summary>Hint 1: "There's no ... screen.jsonl yet" or "live_run.json yet"</summary>Run <code>uv run course live interview-loop</code> in the course folder, after filling in the course folder's <code>.env</code> with a real provider's key. That command writes both files: you never write them yourself.</details>
<details><summary>Hint 2: the command says a setting is missing</summary>Your real provider's key goes in the <code>.env</code> in the course folder (the top folder, with <code>curriculum.toml</code> in it), not the one in <code>work/interview-loop/</code>, which keeps the fake model's settings.</details>
<details><summary>Hint 3: 401, 403 or 404</summary>401 or 403: the key is wrong, maybe copied with a space or line break. 404: the model name isn't one that provider has.</details>
<details><summary>Hint 4: 429</summary>A free tier's rate limit. Wait a minute, then run the command again.</details>
<details><summary>Hint 5: "isn't committed yet"</summary><code>git add work/interview-loop/screen.jsonl work/interview-loop/live_run.json</code>, then commit. Add them by name, not with <code>git add -A</code>.</details>
<details><summary>Hint 6: "from a run on the course's fake model"</summary>You ran <code>interviewer.py</code> directly against the fake (good, for trying it out!), but Task 5 needs the real provider. Point the course folder's <code>.env</code> at your real key and run <code>uv run course live interview-loop</code>, which uses it.</details>
<details><summary>Hint 7: "isn't the start of screen.jsonl's matching line"</summary>Don't hand-edit either file, and don't mix files from two different runs: commit the <code>screen.jsonl</code> and <code>live_run.json</code> that came out of the SAME <code>uv run course live interview-loop</code>.</details>
<details><summary>Hint 8: typing into the terminal doesn't seem to do anything</summary>Some Codespace terminals swallow keystrokes during a live run. Put your three answers in a file instead, separated by lines of three dashes (<code>---</code>), with no blank answer between two <code>---</code> lines, and pass it with <code>--answers &lt;file&gt;</code> (or set <code>INTERVIEW_ANSWERS=&lt;file&gt;</code> in your <code>.env</code>, which works through <code>course live</code> too).</details>

## Task 6: Questions you ask them

<details><summary>Hint 1: the format</summary>One question per line, starting with <code>- [category] </code>, then the question. The four categories, spelled exactly: <code>team</code>, <code>evals</code>, <code>on-call</code>, <code>success</code>.</details>
<details><summary>Hint 2: "no question tagged ..."</summary>Cover all four categories at least once each; the rest of your 5+ questions can repeat a category.</details>

## Task 7: A second posting

<details><summary>Hint 1: a different kind of posting</summary>Look for "forward deployed engineer," "solutions engineer," "platform engineer" or similar, not another plain "AI engineer" posting like Task 1's.</details>
<details><summary>Hint 2: map2.md</summary>The same table as Task 1's <code>map.md</code>, just for this second posting: at least 5 rows, a real module slug in each. This one doesn't check your evidence paths, so it's quicker to fill in.</details>
<details><summary>Hint 3: the gaps</summary>One line per gap: a <code>-</code> or <code>*</code> bullet, or just a plain line of text, whichever you like. A gap is a real requirement in the posting that nothing in the course, and nothing you've built, actually covers. Naming a true gap is more useful than pretending you have none.</details>
