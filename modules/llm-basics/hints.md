# Hints: How LLMs work, for builders

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Before anything: trying your code

<details><summary>Hint 1: "No module named 'course'" or "No module named 'pydantic'"</summary>You started plain <code>python</code>. The tokenizer and Pydantic live in the course's own environment: run <code>uv run python -i work/llm-basics/solution.py</code> from the course folder. If it still says so, run <code>uv sync</code> once, then try again.</details>
<details><summary>Hint 2: my change doesn't show up at the prompt</summary>The prompt loads your file once, when it starts. Save the file, type <code>exit()</code>, and run the same <code>uv run python -i ...</code> command again (the Up arrow brings it back).</details>

## Task 1: Count tokens

<details><summary>Hint 1</summary>It's one line. <code>count_tokens</code> is already imported at the top of the file: it takes a text and gives back how many tokens it is.</details>
<details><summary>Hint 2: the whole function</summary><code>return count_tokens(text)</code>, indented by 4 spaces inside <code>count</code>, in place of <code>raise NotImplementedError</code>.</details>
<details><summary>Hint 3: "that's the number of characters" or "words"?</summary>Tokens aren't characters or words. <code>len(text)</code> counts characters, <code>len(text.split())</code> counts words. Let the tokenizer count: <code>count_tokens(text)</code>.</details>

## Task 2: Cost of one call

<details><summary>Hint 1</summary>Look the model up in <code>PRICES</code>: <code>price = PRICES[model]</code> gives a dictionary with an <code>"input"</code> and an <code>"output"</code> price, in dollars per million tokens.</details>
<details><summary>Hint 2: the cost</summary><code>return (input_tokens * price["input"] + output_tokens * price["output"]) / 1_000_000</code></details>
<details><summary>Hint 3: "a million times too much"?</summary>The prices are per MILLION tokens. Divide the whole sum by <code>1_000_000</code>, once.</details>
<details><summary>Hint 4: an unknown model</summary>Before you look the model up: <code>if model not in PRICES:</code> and, indented under it, <code>raise ValueError(f"no price for model {model!r}")</code>.</details>
<details><summary>Hint 5: "rounded"?</summary>Don't call <code>round()</code> in <code>call_cost</code>. A cost like <code>0.0000165</code> is right; rounded to 2 places it becomes <code>0.0</code>, and every total built on it is wrong.</details>

## Task 3: Cost of a conversation

<details><summary>Hint 1: count_messages</summary><code>total = 0</code>, then <code>for message in messages:</code> and <code>total += count(message["content"])</code>. After the loop, <code>return total</code>.</details>
<details><summary>Hint 2: turn_tokens</summary><code>turns = []</code>, then <code>for i, message in enumerate(messages):</code>. Inside: <code>if message["role"] == "assistant":</code> and <code>turns.append((count_messages(messages[:i]), count(message["content"])))</code>. After the loop, <code>return turns</code>.</details>
<details><summary>Hint 3: "the input is only the newest question"?</summary>The model remembers nothing between calls, so each call sends everything before the reply: the system prompt, every earlier question and every earlier answer. That's <code>messages[:i]</code>: all the messages before position <code>i</code>.</details>
<details><summary>Hint 4: "the input includes the reply itself"?</summary><code>messages[:i]</code> stops just before position <code>i</code>, where the reply is. <code>messages[:i + 1]</code> would include the reply, which isn't sent: it comes back.</details>
<details><summary>Hint 5: conversation_cost</summary><code>total = 0</code>, then <code>for input_tokens, output_tokens in turn_tokens(messages):</code> and <code>total += call_cost(model, input_tokens, output_tokens)</code>. After the loop, <code>return total</code>.</details>

## Task 4: See how temperature and top-p change the output

<details><summary>Hint 1: softmax</summary>Three lines, as in the lesson's <code>softmax_at</code>, but without the <code>round</code>: <code>weights = {token: math.exp(score / temperature) for token, score in scores.items()}</code>, <code>total = sum(weights.values())</code>, <code>return {token: weight / total for token, weight in weights.items()}</code>.</details>
<details><summary>Hint 2: "ZeroDivisionError" at temperature 0?</summary>Put this first in <code>softmax</code>: <code>if temperature == 0:</code>, then <code>best = max(scores, key=scores.get)</code> and <code>return {token: 1.0 if token == best else 0.0 for token in scores}</code>.</details>
<details><summary>Hint 3: "the temperature changed nothing" or "it multiplied"?</summary>The temperature goes inside <code>math.exp</code>, dividing the score: <code>math.exp(score / temperature)</code>. Not <code>math.exp(score) / temperature</code> (that cancels out when you divide by the total), and not <code>score * temperature</code>.</details>
<details><summary>Hint 4: keep_top_p</summary><code>kept = {}</code> and <code>total = 0</code>. Then <code>for token, p in sorted(probs.items(), key=lambda pair: pair[1], reverse=True):</code>, and inside: <code>kept[token] = p</code>, <code>total += p</code>, <code>if total >= top_p:</code> <code>break</code>. After the loop: <code>return {token: p / total for token, p in kept.items()}</code>.</details>
<details><summary>Hint 5: "the token that takes the total to top_p is kept too"?</summary>Add the token first, then check. If you check before adding (or check <code>total + p &lt;= top_p</code>), the token that crosses the line is lost, and with a small <code>top_p</code> you keep nothing at all.</details>
<details><summary>Hint 6: sample</summary><code>return rng.choices(list(probs), weights=list(probs.values()))[0]</code>. <code>choices</code> gives back a list of one token; <code>[0]</code> takes it out.</details>
<details><summary>Hint 7: "the same seed picked different tokens"?</summary>You used <code>random.choices(...)</code>, Python's shared generator, which the seed you were given doesn't control. Use the one passed in: <code>rng.choices(...)</code>.</details>
<details><summary>Hint 8: my try_settings counts aren't the lesson's</summary>They match exactly only if <code>keep_top_p</code> gives the tokens back highest first and <code>sample</code> uses <code>rng.choices</code> as in Hint 6. The checks accept any correct way to sample; the lesson's numbers just come from that one.</details>

## Task 5: Read the real cost from a reasoning model's usage

<details><summary>Hint 1: the models</summary>At the left edge, under the <code># Task 5</code> comment: <code>class CompletionTokensDetails(BaseModel):</code> with one field, <code>reasoning_tokens: int | None = None</code>. Then <code>class Usage(BaseModel):</code> with <code>prompt_tokens: int</code>, <code>completion_tokens: int</code>, <code>total_tokens: int | None = None</code> and <code>completion_tokens_details: CompletionTokensDetails | None = None</code>, one per line, indented.</details>
<details><summary>Hint 2: "ValidationError about completion_tokens_details" (or reasoning_tokens, or total_tokens)?</summary>Some responses leave it out, or send <code>null</code>. Give it a default: <code>completion_tokens_details: CompletionTokensDetails | None = None</code>. <code>| None</code> alone isn't enough: without <code>= None</code> the field is still required.</details>
<details><summary>Hint 3: read_usage and actual_cost</summary><code>return Usage.model_validate(response["usage"])</code>. Then in <code>actual_cost</code>: <code>usage = read_usage(response)</code> and <code>return call_cost(response["model"], usage.prompt_tokens, usage.completion_tokens)</code>.</details>
<details><summary>Hint 4: "counted the reasoning tokens twice"?</summary><code>completion_tokens</code> already includes the reasoning tokens. Price <code>completion_tokens</code> as it is; don't add <code>reasoning_tokens</code> to it.</details>
<details><summary>Hint 5: reasoning_tokens</summary><code>details = read_usage(response).completion_tokens_details</code>. <code>if details is None or details.reasoning_tokens is None:</code> <code>return 0</code>. Otherwise <code>return details.reasoning_tokens</code>.</details>
<details><summary>Hint 6: estimated_cost</summary><code>request = record["request"]</code> and <code>reply = record["response"]["choices"][0]["message"]["content"]</code>. Then <code>return call_cost(request["model"], count_messages(request["messages"]), count(reply))</code>.</details>
<details><summary>Hint 7: "the REAL cost, from usage"?</summary>The estimate is what you could know before the call, from the text alone. Don't read <code>usage</code> in <code>estimated_cost</code>: count the request's messages and the reply with your own functions.</details>

## Task 6: Run it on a real model

<details><summary>Hint 1: compare</summary><code>reply = response["choices"][0]["message"]["content"] or ""</code> and <code>usage = read_usage(response)</code>. Then <code>return {"estimated_input": count_messages(messages), "real_input": usage.prompt_tokens, "estimated_output": count(reply), "real_output": usage.completion_tokens, "reasoning_tokens": reasoning_tokens(response)}</code>.</details>
<details><summary>Hint 2: compare crashes on a usage without reasoning tokens</summary>Don't reach into <code>response["usage"]</code> yourself: <code>reasoning_tokens(response)</code> from Task 5 already gives 0 when the usage leaves them out or sends <code>null</code>.</details>
<details><summary>Hint 3: "Connection refused" when you run the file</summary>Nothing is listening at the base URL. A plain run asks the fake model (the settings in <code>work/llm-basics/.env</code>, which you copy from <code>.env.example</code> there): start it in a second terminal with <code>uv run course fake-llm llm-basics</code>.</details>
<details><summary>Hint 4: "Git doesn't ignore .env yet"</summary>The course's <code>.gitignore</code> comes with a line <code>.env</code>; yours has lost it. Open <code>.gitignore</code> at the top of your repository (the course folder, not <code>work/llm-basics</code>), add a line that says just <code>.env</code>, save, and commit it. <code>git check-ignore -v .env</code> then prints that line.</details>
<details><summary>Hint 5: "Git is tracking .env"</summary>Follow the steps in the message: <code>git rm --cached .env</code>, make sure <code>.gitignore</code> has <code>.env</code>, commit. If you pushed it, delete that key on the provider's site and make a new one.</details>
<details><summary>Hint 6: the live run</summary>Run <code>uv run course live llm-basics</code> in the course folder, with your top <code>.env</code> filled in. It writes <code>work/llm-basics/live_run.json</code>. Then <code>git add work/llm-basics/live_run.json</code> and commit: the check reads the committed file.</details>
<details><summary>Hint 7: "401", "404" or "429" from the real provider</summary>401: the key in the top <code>.env</code> is wrong (no quotes, no spaces). 404: check <code>LLM_BASE_URL</code> and the model name in <code>LLM_MODEL</code>. 429: the free tier's limit; wait a minute and try again.</details>
<details><summary>Hint 8: reasoning_tokens is 0, or "not reported"</summary>The model didn't think, or the provider doesn't report it. Both are fine for the check. Compare <code>real_output</code> with <code>estimated_output</code> instead: a big gap is hidden thinking.</details>

## Task 7: Trim history to fit a context limit

<details><summary>Hint 1</summary>Work on a copy: <code>rest = list(messages)</code>. Take the system prompt out of the copy, if there is one: <code>system = []</code>, then <code>if rest and rest[0]["role"] == "system":</code> <code>system = [rest.pop(0)]</code>.</details>
<details><summary>Hint 2: the loop</summary><code>while len(rest) &gt; 1 and count_messages(system + rest) &gt; limit:</code> and, inside, <code>rest.pop(0)</code>. <code>pop(0)</code> removes the oldest; <code>len(rest) &gt; 1</code> keeps the newest.</details>
<details><summary>Hint 3: when it can't fit</summary>After the loop: <code>if count_messages(system + rest) &gt; limit:</code> raise a <code>ValueError</code> that says how many tokens are left and what the limit is. Otherwise <code>return system + rest</code>.</details>
<details><summary>Hint 4: "changed the list it was given"?</summary><code>messages.pop(0)</code> changes the caller's own list: their chat loses messages. Pop from the copy, <code>rest</code>, instead.</details>
<details><summary>Hint 5: "dropped a message it didn't need to"?</summary>Keep dropping only while the count is MORE than the limit: <code>&gt; limit</code>, not <code>&gt;= limit</code>. A chat exactly at the limit fits.</details>
