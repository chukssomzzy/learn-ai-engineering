# Hints: Tool calling

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Before anything: is the fake model running?

<details><summary>Hint 1: "Connection refused" when you try your code</summary>The fake model isn't running. Open a second terminal (the <code>+</code> in the terminal panel) and run <code>uv run course fake-llm llm-tool-calling</code> in the course folder. Leave it running. The checks don't need it (they start their own), but trying your code does.</details>
<details><summary>Hint 2: "LLM_BASE_URL, LLM_API_KEY, LLM_MODEL isn't set"</summary>There's no <code>.env</code> in your module folder yet. In the course folder: <code>cp work/llm-tool-calling/.env.example work/llm-tool-calling/.env</code>.</details>
<details><summary>Hint 3: the check says Git is tracking a .env file</summary>Run the three steps the message gives: <code>git rm --cached</code> with the file's path (the file stays on your disk), make sure the <code>.gitignore</code> at the top of the course folder has a line <code>.env</code>, and commit. If a real key was in it and you pushed, delete that key on the provider's website and make a new one.</details>

## Task 1: Answer with one tool

<details><summary>Hint 1</summary>Two pieces: the definition, <code>EXAM_DATE_TOOL</code>, and the round in <code>ask</code>: ask, run the tool, send the result back, ask again. Try the round at the prompt first, as in <em>Sending tools with a request</em>.</details>
<details><summary>Hint 2: the definition</summary>Copy the whole <code>EXAM_DATE_TOOL = {...}</code> block from <em>Defining a tool</em> over the <code>EXAM_DATE_TOOL = None</code> line, at the left edge. The name, description and parameters go <strong>inside</strong> <code>"function"</code>.</details>
<details><summary>Hint 3: "is JSON TEXT, not a dictionary"?</summary>The arguments arrive as a string. <code>args = json.loads(call["function"]["arguments"])</code>, then <code>get_exam_date(**args)</code>.</details>
<details><summary>Hint 4: a 400 that says "did not have response messages"?</summary>After <code>messages.append(message)</code>, append the tool message too: <code>{"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result)}</code>. Both go in before the second <code>chat(...)</code>.</details>
<details><summary>Hint 5: a 400 that says "must be a response to a preceding message"?</summary>The tool message needs the model's message just before it. Append <code>message</code> first (the dictionary you got back, not a new one you build), then the tool message. And copy the id: <code>"tool_call_id": call["id"]</code>.</details>
<details><summary>Hint 6: "the tool message's content is a dict"?</summary>Content must be text: <code>"content": json.dumps(result)</code>.</details>
<details><summary>Hint 7: "Hello!" crashes with KeyError: 'tool_calls'?</summary>When the model answers with text, there are no tool calls. Check first: <code>if not message.get("tool_calls"): return message["content"]</code>.</details>

## Task 2: Let the model pick between two tools

<details><summary>Hint 1: the definition</summary>Copy <code>EXAM_DATE_TOOL</code>, rename it <code>ADD_SESSION_TOOL</code>, and change the name to <code>"add_session"</code>. Its properties: <code>"course": {"type": "string"}</code>, <code>"day": {"type": "string", "enum": DAYS}</code> and <code>"hours": {"type": "integer"}</code>. <code>"required": ["course", "day", "hours"]</code>.</details>
<details><summary>Hint 2: TOOLS and FUNCTIONS</summary><code>TOOLS = [EXAM_DATE_TOOL, ADD_SESSION_TOOL]</code> and <code>FUNCTIONS = {"get_exam_date": get_exam_date, "add_session": add_session}</code>. The values in <code>FUNCTIONS</code> are the functions themselves: no quotes, no brackets.</details>
<details><summary>Hint 3: run_tool</summary><code>name = call["function"]["name"]</code>, <code>args = json.loads(call["function"]["arguments"])</code>, <code>result = FUNCTIONS[name](**args)</code>, then <code>return {"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result)}</code>.</details>
<details><summary>Hint 4: "couldn't ask for add_session"?</summary>Send <code>TOOLS</code> in every <code>chat(...)</code> call, not <code>[EXAM_DATE_TOOL]</code>.</details>

## Task 3: Loop until the model answers

<details><summary>Hint 1</summary>The shape is in <em>The tool loop</em>: <code>for step in range(max_steps):</code>, ask, return if there are no tool calls, otherwise append the model's message and the tool's answer and go round again.</details>
<details><summary>Hint 2: "gave back None after 2 requests"?</summary>Your <code>ask</code> still stops after the second request. Put the asking inside the loop, so it goes round as long as the model asks for tools.</details>
<details><summary>Hint 3: "sent more than 15 requests"?</summary>Each time round, the conversation must grow: <code>messages.append(message)</code> and <code>messages.append(run_tool(...))</code>, both inside the loop. And the loop must be <code>for step in range(max_steps):</code>, not <code>while True:</code>.</details>
<details><summary>Hint 4: "should give up and raise PlannerError"?</summary>After the loop, lined up with <code>for</code>: <code>raise PlannerError(f"no answer after {max_steps} model calls")</code>. Use the parameter <code>max_steps</code>, not <code>MAX_STEPS</code> or a number.</details>

## Task 4: Answer several tool calls in one turn

<details><summary>Hint 1</summary>Replace <code>messages.append(run_tool(message["tool_calls"][0]))</code> with <code>for call in message["tool_calls"]:</code> and, indented, <code>messages.append(run_tool(call))</code>. Keep <code>messages.append(message)</code> just before the loop.</details>
<details><summary>Hint 2: "in a different order"?</summary>Don't sort the calls or group them by tool. Loop over <code>message["tool_calls"]</code> as it is, and append each answer as you go.</details>
<details><summary>Hint 3: "put a 'user' message before every call had its answer"?</summary>Nothing may go between the model's message and its tool messages. Add anything else only after every call has its answer.</details>

## Task 5: Send failures back as error results

<details><summary>Hint 1: the models</summary>At the left edge, under the <code># Task 5</code> comment: <code>class ExamDateArgs(BaseModel):</code> with <code>course: str</code>; <code>class AddSessionArgs(BaseModel):</code> with <code>course: str</code>, <code>day: Literal["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]</code> and <code>hours: int</code>. Then <code>ARGS = {"get_exam_date": ExamDateArgs, "add_session": AddSessionArgs}</code>.</details>
<details><summary>Hint 2: run_tool</summary>Copy the <code>try</code> from <em>A tool that raises</em> into <code>run_tool</code>, after <code>name = ...</code>. It leaves the tool's result, or an error result, in <code>result</code>. Then <code>return {"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result)}</code>, lined up with <code>try</code>.</details>
<details><summary>Hint 3: "crashed with ToolError" or "ValidationError"?</summary>Catch them inside <code>run_tool</code>: <code>except ValidationError as err:</code> and <code>except ToolError as err:</code>, each setting <code>result = {"error": ...}</code>. Catch only these two: a bug should still crash.</details>
<details><summary>Hint 4: get_weather crashes with KeyError?</summary>Check the name first, inside the <code>try</code>: <code>if name not in FUNCTIONS: raise ToolError(f"there is no tool called {name!r}")</code>.</details>
<details><summary>Hint 5: "a call that fails validation must never run"?</summary>Validate first, run after: <code>args = ARGS[name].model_validate_json(call["function"]["arguments"])</code>, then <code>FUNCTIONS[name](**args.model_dump())</code>.</details>
<details><summary>Hint 6: counting failures</summary><code>failures = 0</code> before the <code>for step</code> loop. In the <code>for call</code> loop: <code>reply = run_tool(call)</code>, <code>messages.append(reply)</code>, then <code>if "error" in json.loads(reply["content"]): failures += 1</code>, <code>else: failures = 0</code>.</details>
<details><summary>Hint 7: "never 3 IN A ROW"?</summary>A call that works sets the count back to 0: <code>failures = 0</code> in the <code>else</code>.</details>
<details><summary>Hint 8: giving up</summary>After the <code>for call</code> loop, inside the <code>for step</code> loop: <code>if failures >= max_failures: raise PlannerError(f"gave up after {failures} failed tool calls in a row")</code>. Use the parameter <code>max_failures</code>.</details>

## Task 6: Run it on a real model

<details><summary>Hint 1: "There's no work/llm-tool-calling/live_run.json yet"</summary>Make the <code>.env</code> at the top of the course folder (not the one in <code>work/llm-tool-calling/</code>) with your provider's three settings, then run <code>uv run course live llm-tool-calling</code>. It writes the file.</details>
<details><summary>Hint 2: <code>course live</code> refuses to run</summary>Read its message. It won't use the fake model's address or <code>course-test-key</code>: the <code>.env</code> at the top of the course folder needs your real provider's URL, your own key, and a model name from that provider's list.</details>
<details><summary>Hint 3: 429, 401 or 404</summary>429: the free tier's limit on requests per minute; wait a minute and run it again. 401 or 403: the key is wrong (no quotes, no spaces). 404: the model name or the URL is wrong; copy both from the table in <em>Real models and their tools</em>.</details>
<details><summary>Hint 4: "the model never asked for a tool"</summary>Run it again: a real model doesn't answer the same way every time. If it still answers straight away, pick another model that supports tools, like <code>gemini-3.5-flash-lite</code>.</details>
<details><summary>Hint 5: "isn't committed yet"</summary><code>git add work/llm-tool-calling/live_run.json</code>, then <code>git commit -m "llm-tool-calling: run on a real model"</code>. The check reads what you committed. Never add <code>.env</code>.</details>

## Task 7: Refuse unsafe tool calls

<details><summary>Hint 1</summary>Add <code>read_only=False</code> at the end of <code>ask</code>'s def line. Then, at the top of <code>ask</code>: <code>tools = [EXAM_DATE_TOOL] if read_only else TOOLS</code> and <code>allowed = [tool["function"]["name"] for tool in tools]</code>. Send <code>tools</code> in <code>chat(...)</code>.</details>
<details><summary>Hint 2: refusing a call</summary>In the <code>for call</code> loop: <code>name = call["function"]["name"]</code>. <code>if name in allowed: reply = run_tool(call)</code>. <code>else:</code> build the tool message yourself, with <code>json.dumps({"error": f"{name} isn't allowed here"})</code> as its content and <code>call["id"]</code> as its <code>tool_call_id</code>.</details>
<details><summary>Hint 3: 12 hours</summary>In <code>AddSessionArgs</code>: <code>hours: int = Field(gt=0, le=8)</code>. <code>Field</code> is already imported.</details>
