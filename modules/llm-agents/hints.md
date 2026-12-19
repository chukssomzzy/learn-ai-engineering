# Hints: Agents from scratch

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Before anything: is the fake model running?

<details><summary>Hint 1: "Connection refused" when you try your code</summary>The fake model isn't running. Open a second terminal (the <code>+</code> in the terminal panel) and run <code>uv run course fake-llm llm-agents</code> in the course folder. Leave it running. The checks don't need it (they start their own), but trying your code does.</details>
<details><summary>Hint 2: "Port 8100 is already in use", or every answer is about another module</summary>A fake model is already running in another terminal. Find it and read its first line (the message names its module too). If it says <code>llm-agents</code>, use that one. If it names another module, its replies won't fit this lesson: click in its terminal, press Ctrl+C, and run <code>uv run course fake-llm llm-agents</code> again. If you can't find it, run <code>uv run course fake-llm llm-agents --port 8101</code> and use <code>8101</code> in place of <code>8100</code> in <code>LLM_BASE_URL</code> in <code>work/llm-agents/.env</code>.</details>
<details><summary>Hint 3: "LLM_BASE_URL, LLM_API_KEY, LLM_MODEL isn't set"</summary>There's no <code>.env</code> in your module folder yet. In the course folder: <code>cp work/llm-agents/.env.example work/llm-agents/.env</code>.</details>
<details><summary>Hint 4: the answer is "I'm the course's fake model, and I only know how to work through the 12 tasks"</summary>The fake knows only the 12 tasks in <code>data/agent-tasks.jsonl</code>, word for word: copy one from there. If you did, check your first user message is the task itself (Task 2's <code>first_messages</code>), and that the plan is a second user message, not part of the system prompt.</details>
<details><summary>Hint 5: my output isn't the lesson's</summary>The fake model plays run 1, 2, 3 of a task in turn, each time you give it that task. Restart it (Ctrl+C in its terminal, then the same command) to start counting again, and run the example exactly as the lesson does.</details>
<details><summary>Hint 6: "No module named 'sentence_transformers'", or a warning about HF_TOKEN</summary>The retrieval packages aren't installed: a plain <code>uv sync</code> removes them. In the course folder: <code>uv sync --group retrieval</code>, then <code>uv run course models</code>. The warning about unauthenticated requests and <code>HF_TOKEN</code> is harmless: the model is public.</details>
<details><summary>Hint 7: the check says Git is tracking a .env file</summary>Run the three steps the message gives: <code>git rm --cached</code> with the file's path (the file stays on your disk), make sure the <code>.gitignore</code> at the top of the course folder has a line <code>.env</code>, and commit. If a real key was in it, treat that key as leaked even if you never pushed: your earlier commit still holds it, in your Git history. Delete it on the provider's website and make a new one.</details>

## Task 1: Make a plan

<details><summary>Hint 1: numbered</summary>Build the lines in a list comprehension, then join them: <code>return "\n".join(f"{n}. {step}" for n, step in enumerate(plan, start=1))</code>.</details>
<details><summary>Hint 2: the shape of make_plan</summary>Two messages, <code>{"role": "system", "content": PLAN_SYSTEM}</code> then <code>{"role": "user", "content": task}</code>. Then <code>message = chat(messages, response_format=PLAN_FORMAT)</code>: no tools. The plan is in <code>message["content"]</code>, as JSON text.</details>
<details><summary>Hint 3: it crashes when the reply isn't JSON</summary>Put the parsing in a <code>try</code> block: <code>return json.loads(message["content"])["steps"]</code>. Under it, <code>except (ValueError, TypeError, KeyError):</code> and <code>return list(FALLBACK_PLAN)</code>. Only the parsing goes in the <code>try</code>: a failed <code>chat()</code> should still raise.</details>

## Task 2: Act with tools

<details><summary>Hint 1: first_messages</summary>Three dictionaries in a list: the system prompt (<code>AGENT_SYSTEM</code>), the task (a user message, word for word), the plan (a second user message, <code>"Your plan:\n" + numbered(plan)</code>).</details>
<details><summary>Hint 2: run_tool</summary>Three checks in order. <code>if name not in FUNCTIONS:</code> return an error. <code>if arguments is None:</code> return an error. Then <code>try: return FUNCTIONS[name](**arguments)</code> and <code>except (TypeError, ValueError) as err: return {"error": f"bad arguments for {name}: {err}"}</code>.</details>
<details><summary>Hint 3: the loop's shape</summary><code>plan = make_plan(task)</code>, <code>messages = first_messages(task, plan)</code>, then <code>for step in range(max_steps):</code>. Inside: <code>message = chat(messages, TOOLS)</code>; <code>if not message.get("tool_calls"):</code> return the answer; otherwise <code>messages.append(message)</code>, then a loop over <code>message["tool_calls"]</code>.</details>
<details><summary>Hint 4: "The fake model refused the conversation" (a 400)</summary>After the model's message with tool calls, append that message as it came, then one tool message per call, in order: <code>messages.append(tool_message(call, result))</code> inside the loop over the calls. Answer every call, not just the first.</details>
<details><summary>Hint 5: the step limit doesn't work</summary>Loop <code>for step in range(max_steps):</code>, with the parameter, not <code>MAX_STEPS</code>. After the loop (no answer came), return the result with <code>"answer": None</code>.</details>

## Task 3: Keep state

<details><summary>Hint 1: new_state</summary>Return a new dictionary literal each time: <code>{"task": task, "plan": plan, "steps": [], "notes": [], "tools_used": [], "lessons": [], "answer": None, "status": "running", "model_calls": 1}</code>.</details>
<details><summary>Hint 2: record_step and the lessons</summary>Append the step. <code>if name not in state["tools_used"]:</code> append it. <code>if name == "search_lessons" and isinstance(result, list):</code> loop over the chunks, and append <code>chunk["lesson"]</code> when it isn't in <code>state["lessons"]</code> yet. A <code>read_lesson</code> step adds no lesson.</details>
<details><summary>Hint 3: model_calls is off by one</summary><code>new_state</code> starts at 1 (the plan). Add 1 right after each <code>chat(...)</code> in the loop, before you look at the message.</details>
<details><summary>Hint 4: notes</summary>When the message has tool calls, <code>if message.get("content"):</code> append it to <code>state["notes"]</code>. The final answer isn't a note.</details>

## Task 4: Stop when done

<details><summary>Hint 1: FINAL_ANSWER_TOOL</summary>Copy <code>READ_TOOL</code>'s shape. Name <code>"final_answer"</code>, a description like "Give your final answer to the task. Call it once, when you're done.", and parameters <code>{"type": "object", "properties": {"answer": {"type": "string", "description": "..."}}, "required": ["answer"]}</code>.</details>
<details><summary>Hint 2: is_repeat</summary><code>return any(step["tool"] == name and step["arguments"] == arguments for step in state["steps"])</code>. <code>==</code> on two dictionaries ignores the order of their keys.</details>
<details><summary>Hint 3: where final_answer goes in the loop</summary>In the loop over the calls, first <code>name = call["function"]["name"]</code> and <code>arguments = arguments_of(call)</code>. <code>if name == "final_answer":</code> set the answer and the status, and <code>return state</code>. Then the repeat check, then <code>run_tool</code>, <code>record_step</code> and the tool message.</details>
<details><summary>Hint 4: a repeat</summary><code>if is_repeat(state, name, arguments): result = {"error": REPEATED}</code>, <code>else: result = run_tool(name, arguments)</code>. Record the step and send the tool message either way: the API needs an answer to every call.</details>
<details><summary>Hint 5: gave_up</summary>The loop only ends on its own when no answer came. After it: <code>state["status"] = "gave_up"</code>, then <code>return state</code>. The answer stays <code>None</code>.</details>

## Task 5: Run an agent eval

<details><summary>Hint 1: outcome_ok</summary><code>answer = (state["answer"] or "").lower()</code>, then <code>return all(phrase.lower() in answer for phrase in case["must_say"])</code>.</details>
<details><summary>Hint 2: right_tools_ok</summary>Two <code>all(...)</code> joined with <code>and</code>: every tool of <code>case["tools"]</code> in <code>state["tools_used"]</code>, and every lesson of <code>case["lessons"]</code> in <code>state["lessons"]</code>.</details>
<details><summary>Hint 3: run_eval's loops</summary><code>for case in cases:</code> outside, <code>for run in range(1, runs + 1):</code> inside, so each task's runs come one after the other. Inside: <code>state = agent.run_agent(case["task"])</code>, the two checks, and one record appended to a list.</details>
<details><summary>Hint 4: success_rate and mean_model_calls</summary><code>sum(record["passed"] for record in records) / len(records)</code>: <code>True</code> counts as 1. The same with <code>record["model_calls"]</code>.</details>
<details><summary>Hint 5: "N of the 36 runs passed, but 30 should"</summary>Run <code>uv run python work/llm-agents/evals.py --failed</code> and read the traces of the failed runs. If a run looks right but failed, look at your checks: capitals, <code>None</code> answers, <code>all</code> or <code>any</code>, <code>and</code> or <code>or</code>.</details>

## Task 6: Run it on a real model

<details><summary>Hint 1: which .env?</summary>The real settings go in the <code>.env</code> at the top of the course folder, next to <code>curriculum.toml</code>. The one in <code>work/llm-agents/</code> stays on the fake model. <code>uv run course live llm-agents</code> uses the top one.</details>
<details><summary>Hint 2: 429, or the run stops part-way</summary>The free tier's limit was hit, even after <code>chat()</code> waited and tried again. Wait a minute (or until tomorrow, for a daily limit) and run it again. Then commit the new <code>live_run.json</code>.</details>
<details><summary>Hint 3: 400 on a real model</summary>Read the provider's message in the output. A request with <code>seed</code> in it gets a 400 from Gemini: use <code>chat()</code> as it's given. If your code appended only part of the model's message (only its <code>tool_calls</code>), append the whole message: Gemini needs its <code>thought_signature</code> back. 402 means billing is on with no credit: make a key in a new free-tier project.</details>
<details><summary>Hint 4: Ollama: "couldn't reach localhost:11434", Connection refused</summary>Ollama must run on the machine your code runs on. In a Codespace: <code>curl -fsSL https://ollama.com/install.sh | sh</code>, then <code>OLLAMA_CONTEXT_LENGTH=16384 ollama serve</code> in another terminal, then <code>ollama pull llama3.2:3b</code>. On your own computer, the installer from ollama.com/download starts it for you.</details>
<details><summary>Hint 5: "the model never called search_lessons"</summary>Some small models ignore tools. Try another model (on OpenRouter, one that lists tool support), run <code>uv run course live llm-agents</code> again, and commit the new record.</details>

## Task 7 (optional): Add a step budget and a final report

<details><summary>Hint 1: when to warn</summary>At the top of the loop: <code>last = report and step == max_steps - 1</code>. <code>range(max_steps)</code> counts from 0, so the last step is <code>max_steps - 1</code>. <code>if last:</code> append <code>{"role": "user", "content": LAST_STEP}</code>, then call <code>chat</code>.</details>
<details><summary>Hint 2: the status</summary>Where the model answers (both places: <code>final_answer</code>, and text with no tool calls), <code>state["status"] = "partial" if last else "done"</code>.</details>

## Task 8 (optional): Measure pass^k

<details><summary>Hint 1: group by task</summary>As in <em>Grouping into lists</em> (<em>Dictionaries and sets</em>): <code>by_task = {}</code>, then for each record, <code>if record["id"] not in by_task:</code> <code>by_task[record["id"]] = []</code>, and <code>by_task[record["id"]].append(record["passed"])</code>. For each task, <code>n = len(results)</code> and <code>c = sum(results)</code>.</details>
<details><summary>Hint 2: the formulas</summary>pass^k: <code>math.comb(c, k) / math.comb(n, k)</code>. pass@k: <code>1 - math.comb(n - c, k) / math.comb(n, k)</code>. <code>math.comb</code> gives 0 when you pick more than there are, which is what you want. Average the per-task values: their sum divided by <code>len(by_task)</code>.</details>
