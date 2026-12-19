# Hints: MCP: servers and clients

> In the Codespace, right-click this file and choose **Open Preview** so each
> hint stays folded until you click it. Try each hint only after the one before.

## Before anything: the fake model, the index and .env

<details><summary>Hint 1: "Connection refused" when you run agent.py</summary>The fake model isn't running. Open a second terminal (the <code>+</code> in the terminal panel) and run <code>uv run course fake-llm llm-mcp</code> in the course folder. Leave it running. The checks don't need it (they start their own), but trying your agent does.</details>
<details><summary>Hint 2: "Port 8100 is already in use", or the fake answers about another module</summary>A fake model is already running in another terminal. Find it and read its first line (the message names its module too). If it says <code>llm-mcp</code>, use that one. If it names another module, its replies won't fit this lesson: click in its terminal, press Ctrl+C, and run <code>uv run course fake-llm llm-mcp</code> again. If you can't find it, run <code>uv run course fake-llm llm-mcp --port 8101</code> and use <code>8101</code> in place of <code>8100</code> in <code>LLM_BASE_URL</code> in <code>work/llm-mcp/.env</code>.</details>
<details><summary>Hint 3: "LLM_BASE_URL, LLM_API_KEY, LLM_MODEL isn't set"</summary>There's no <code>.env</code> in your module folder yet. In the course folder: <code>cp work/llm-mcp/.env.example work/llm-mcp/.env</code>.</details>
<details><summary>Hint 4: the first search is slow, or fails while loading the model</summary>The first search loads the embedding model and embeds 256 chunks: a few seconds to a minute. If it fails, run <code>uv run course models</code> once while you're online. If it says sentence-transformers isn't installed, run <code>uv sync --group retrieval</code>. A warning about unauthenticated requests and <code>HF_TOKEN</code> is harmless, and so are <code>INFO</code> lines ending in <code>"HTTP/1.1 404 Not Found"</code>: the library checks for optional files.</details>
<details><summary>Hint 5: the check says Git is tracking a .env file</summary>Run the three steps the message gives: <code>git rm --cached</code> with the file's path (the file stays on your disk), make sure the <code>.gitignore</code> at the top of the course folder has a line <code>.env</code>, and commit. If a real key was in it, treat that key as leaked even if you never pushed: your earlier commit still holds it, in your Git history. Delete it on the provider's website and make a new one.</details>

## Task 1: Expose the course search as an MCP server

<details><summary>Hint 1</summary>Each tool is a plain function with <code>@mcp.tool()</code> on the line above its <code>def</code>, at the left edge, and a docstring under the <code>def</code> line. <code>read_lesson</code> is in <em>Writing a server</em>: copy it whole.</details>
<details><summary>Hint 2: search_lessons's body</summary><code>results = []</code>, then <code>for score, chunk in search(get_index(), query, k):</code> and, indented, <code>results.append({"id": chunk["id"], "lesson": chunk["lesson"], "title": chunk["title"], "score": round(score, 4), "text": chunk["text"]})</code>. After the loop, <code>return results</code>.</details>
<details><summary>Hint 3: "has no description" for an argument?</summary>Write the type hint as <code>Annotated[str, Field(description="...")]</code>, not just <code>str</code>. <code>Annotated</code> and <code>Field</code> are already imported at the top of the starter.</details>
<details><summary>Hint 4: "calls print()"?</summary>A stdio server's stdout is the channel to the client. Delete the <code>print</code> line, or send it to stderr: <code>print(..., file=sys.stderr)</code> (and <code>import sys</code>).</details>
<details><summary>Hint 5: "Your server stopped before it answered"?</summary>Run it yourself: <code>uv run python work/llm-mcp/server.py</code>. If it crashes, the error is at the bottom. If it waits silently, it's fine (press Ctrl+C): then check that <code>mcp.run()</code> is still under <code>if __name__ == "__main__":</code> at the bottom.</details>

## Task 2: Call it from your agent

<details><summary>Hint 1: server_params</summary><code>env = {}</code>, then <code>for name in PASSED_ON:</code> and <code>if os.environ.get(name): env[name] = os.environ[name]</code>. Then <code>return StdioServerParameters(command=sys.executable, args=[str(HERE / "server.py")], cwd=str(HERE), env=env)</code>.</details>
<details><summary>Hint 2: "object has no attribute 'inputSchema'"?</summary>Version 2 of the SDK uses snake_case names in Python: <code>tool.input_schema</code>, <code>result.is_error</code>, <code>result.structured_content</code>.</details>
<details><summary>Hint 3: "isn't one JSON list" from call_tool?</summary>Joining the text blocks gives one JSON object per chunk, one after another. Take the structured result instead: <code>value = result.structured_content.get("result", result.structured_content)</code>, then <code>json.dumps(value)</code> unless it's a string.</details>
<details><summary>Hint 4: the unknown tool's error isn't in what call_tool gives back?</summary>An error result has no structured content, and <code>result.is_error</code> is true. Check that first, and give back its text: <code>"\n".join(block.text for block in result.content if block.type == "text")</code>.</details>
<details><summary>Hint 5: "used ... which isn't written yet"?</summary>The check calls one function, which calls another you haven't written. Replace that one's <code>raise NotImplementedError</code> line too.</details>
<details><summary>Hint 6: run</summary>The whole <code>async with stdio_client(server_params()) as (read, write), ClientSession(read, write) as session:</code> line from the lesson, then, indented under it, <code>await session.initialize()</code> and <code>return await answer_all(session, client, model, tasks)</code>.</details>

## Task 3: Add a resource and a prompt

<details><summary>Hint 1: the resource template</summary>The argument's name must match the name in braces: <code>@mcp.resource("lesson://{slug}")</code> above <code>def lesson_text(slug: str) -&gt; str:</code>.</details>
<details><summary>Hint 2: lessons://list</summary>One line per lesson, as <code>slug: title</code>: <code>"\n".join(f"{lesson['slug']}: {lesson['title']}" for lesson in load_lessons())</code>.</details>
<details><summary>Hint 3: lesson_list, lesson_resource and prompt_text</summary>All three are <code>async def</code> in <code>agent.py</code>. <code>(await session.read_resource("lessons://list")).contents[0].text</code>, <code>(await session.read_resource(f"lesson://{slug}")).contents[0].text</code> and <code>(await session.get_prompt(name, arguments)).messages[0].content.text</code>.</details>
<details><summary>Hint 4: "/plan" isn't replaced?</summary>Inside the loop, before <code>run_agent</code>: <code>if task.startswith("/plan "):</code> then <code>topic = task.removeprefix("/plan ").strip()</code> and <code>task = await prompt_text(session, "study_plan", {"topic": topic})</code>.</details>
<details><summary>Hint 5: the system message has no lessons?</summary>Read the list once, before the loop, and pass <code>system=system</code> to every <code>run_agent</code> call: <code>system = f"{SYSTEM}\n\nThe lessons, as slug: title:\n{lessons}"</code>.</details>
<details><summary>Hint 6: "@git-undo ..." isn't attached?</summary>After the <code>/plan</code> branch: <code>elif task.startswith("@"):</code>, then <code>slug, _, question = task.removeprefix("@").partition(" ")</code>, <code>text = await lesson_resource(session, slug)</code> and <code>task = f"{question}\n\nThe lesson {slug}:\n{text}"</code>. The model gets the question without <code>@git-undo</code> in front.</details>

## Task 4: Run it on a real model

<details><summary>Hint 1: which .env?</summary>The real settings go in the <code>.env</code> at the top of the course folder, next to <code>curriculum.toml</code>. The one in <code>work/llm-mcp/</code> stays on the fake model. Check Git ignores the new one: <code>git check-ignore -v .env</code>.</details>
<details><summary>Hint 2: 404, or "model not found"?</summary><code>LLM_MODEL</code> must be the name exactly as the provider lists it. OpenRouter's free models change often: pick one marked free that supports tools.</details>
<details><summary>Hint 3: 400 about the tools?</summary>Some providers accept only part of JSON Schema. The model may not support tools at all: try another one (see <em>Real models</em>).</details>
<details><summary>Hint 4: "the model never asked for a tool"?</summary>No request in your record has more than 2 messages (<code>message_count</code>), so no tool's result ever went back to the model. Check that <code>answer_all</code> passes the tools to <code>run_agent</code>. If it does, the model ignored them: small models often do. Run it again, or pick another model.</details>
<details><summary>Hint 5: 429 or 402?</summary>429: the free tier's limit; wait a minute and run again. 402: the key's project has billing on with no credit; make a key in a new project on the free tier.</details>
<details><summary>Hint 6: Ollama "couldn't reach localhost:11434"?</summary>Ollama must run on the machine your code runs on. In a Codespace: <code>curl -fsSL https://ollama.com/install.sh | sh</code>, then <code>ollama serve</code> in another terminal, then <code>ollama pull llama3.2:3b</code>.</details>

## Task 5: Ask before a risky tool runs

<details><summary>Hint 1: is_risky</summary><code>hints = tool.annotations</code>. <code>if hints is None: return True</code>. <code>if hints.read_only_hint: return False</code>. <code>return hints.destructive_hint is not False</code>.</details>
<details><summary>Hint 2: which tool is it?</summary>Your <code>call_tool</code> only gets a name. Look it up: <code>for tool in (await session.list_tools()).tools:</code> and <code>if tool.name == name and is_risky(tool):</code>.</details>
<details><summary>Hint 3: the note was saved outside notes/?</summary>Never use the title as a path as it is. <code>name = "".join(c for c in title.lower() if c.isalnum() or c == "-") or "note"</code>, then <code>NOTES / f"{name}.md"</code>.</details>
<details><summary>Hint 4: it asks before a search too?</summary>Mark <code>search_lessons</code> and <code>read_lesson</code> read-only on the server: <code>@mcp.tool(annotations=ToolAnnotations(read_only_hint=True))</code>. Without hints, a tool counts as risky.</details>
