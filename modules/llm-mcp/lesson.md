# MCP: servers and clients

In *Tool calling* you wrote tools as Python functions inside your program, and
described each one to the model by hand. That works for one program. But the
course search you built is useful to many programs: your agent, a chat app,
the AI helper in your editor. Copying the tools into each one, and keeping the
copies in step, doesn't scale.

The **Model Context Protocol**, MCP for short, fixes that. You write the tools
once, in a small program called an **MCP server**. Any app that speaks MCP can
start your server, ask it which tools it has, and call them. In this module
you'll turn the course search into an MCP server, and make your agent use it
as an MCP client:

```
$ uv run python work/llm-mcp/agent.py "Which lesson explains how to get back a commit you reset away, and what command shows the lost commit?"
  search_lessons({"query": "get back a commit after git reset"}) -> 3 chunks: git-undo#8, git-undo#17, git-undo#1
The *Undo anything: reflog and cherry-pick* lesson (git-undo) explains it. A commit you reset away isn't deleted: `git reflog`, Git's flight recorder, still lists it, so you can find its hash and bring it back.
```

The agent never imports the search. It starts `server.py` as a separate
program, gets the tool `search_lessons` from it over MCP, and when the model
asks for that tool, the agent asks the server to run it.

Everything runs on your own computer. The search runs a small embedding model
on your CPU, and the course gives you a **fake model** to answer: a small
server that answers like a real model API, with replies recorded in advance.
In the last required task, you run the same code on a real model: you'll need
a free key of your own, or Ollama, which runs a small model with no key (see
Task 4).

This module builds on *Tool calling* (the tool loop) and on the search over
the lessons from *Embeddings and search*, which you get here as given code.
*Agents from scratch* built a research agent on the same two tools: you get a
small agent of the same kind in your starter. Start the module now, so your
files are ready while you read:

```bash
uv run course start llm-mcp
```

It installs PyTorch and sentence-transformers first if they aren't there yet
(about 300 MB to download, once). Then fetch the embedding model once, while
you're online:

```bash
uv run course models
```

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt. The lines under
  it are what Python shows back. Lines starting with `...` are the rest of a
  block: press Enter on an empty `...` line to run the block.
- Commands like `uv ...` or `cp ...` with no `>>>` in front: type them in the
  **terminal**. If you see `>>>`, type `exit()` first.
- Other code blocks: Python code for a file, or text to read.

## What MCP is

MCP is an open standard, introduced by Anthropic in November 2024, for
connecting AI apps to tools and data. Its specification lives at
[modelcontextprotocol.io](https://modelcontextprotocol.io/specification/latest).
It names three roles:

- The **host** is the AI app a person uses: a chat app, an IDE, or your
  agent. It holds the conversation and talks to the model.
- A **client** is the part of the host that talks to one server. A host with
  three servers has three clients.
- A **server** is a program that offers things to the host. Here, the course
  search.

The model never talks to a server. The host asks the server what it has,
shows the model the tools, and when the model asks for one, the host's client
asks the server to run it. It's the loop from *Tool calling*, with the tools
living in another program.

![On a dusk lane of shuttered workshops that all have the same round brass hatch, one has woken where a small explorer hung their lantern on its hook, and its keeper lays one ribbon for each tool on its wall into the explorer's empty dish, while the old storyteller sits far off in the tower and never comes: a host starts an MCP server, asks what it offers and calls it, the same way for any server, and the model never talks to it.](images/the-lane-of-round-hatches.webp)

A server can offer three kinds of thing, and the spec says who decides when
each is used:

| What | Who decides when it's used | Example |
|---|---|---|
| **Tools**: functions to run | the **model** (it asks for them) | `search_lessons`, `read_lesson` |
| **Resources**: data to read, each with a URI | the **app** (it decides what to attach) | `lessons://list`, the list of lessons |
| **Prompts**: ready-made messages, with blanks to fill in | the **user** (they pick one, like a slash command) | `study_plan`, "a study plan for <topic>" |

A **URI** is an address in the form `scheme://path`, like a web address:
`lessons://list` names one resource, and `lesson://{slug}` (with a blank in
braces) names a whole family of them, one per lesson. That one is a **resource
template**.

## Why it exists

Before MCP, each AI app connected to each tool its own way. Three apps and
four tools meant twelve integrations to write and keep working. With one
protocol, each tool is written once as a server, each app learns MCP once,
and any app works with any server: three plus four, not three times four.
That's why editors, chat apps and agent frameworks all read the same server
configuration, and why a tool you publish as an MCP server reaches all of
them.

MCP doesn't make tools smarter. Your server's tools are the same functions you
would have written anyway; MCP is how they're found and called from outside.

## Transports: stdio and Streamable HTTP

A **transport** is how the messages travel. The spec has two:

- **stdio** ("standard input and output"). The client starts the server as a
  program on the same computer, writes messages to its standard input, and
  reads the answers from its standard output, one message per line. No port,
  no network: the server lives exactly as long as the client keeps it. This
  is what you'll use, and what most servers on a person's own computer use.
- **Streamable HTTP**. The server runs on its own, maybe on another machine,
  at one URL. The client sends each message as an HTTP POST to it, and the
  answer comes back as JSON or as a stream of server-sent events. This is for
  shared servers, and it needs real authentication, which the spec describes.

Two rules of stdio matter for your code. The server's stdout carries **only**
messages, so a server must never `print()`: one stray line breaks the stream.
It may write to stderr, for logs, and the client usually shows that. And the
client starts the server itself, so the client decides which program runs,
with which settings.

## JSON-RPC underneath

The messages are **JSON-RPC 2.0**: small JSON objects with a `method` to run
and its `params`, and an `id` that the answer repeats, so the client can match
each answer to its question. This is the line your agent's client writes to
the server's stdin when the model asks for a search:

```json
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"search_lessons","arguments":{"query":"How do I undo my last commit?","k":1}}}
```

And the server's answer on its stdout, cut short here (`...`):

```
{"jsonrpc":"2.0","id":3,"result":{"content":[{"text":"{\n  \"id\": \"git-undo#8\", ...","type":"text"}],"isError":false,"structuredContent":{"result":[{"id":"git-undo#8","lesson":"git-undo",...}]}}}
```

Other methods: `tools/list` asks which tools there are, `resources/read`
reads a resource, `prompts/get` fills in a prompt. You'll never write these
lines yourself: the SDK does. But when something goes wrong, this is what
"over MCP" means.

**Two versions of the protocol.** Before the `tools/call` above, the SDK's
`ClientSession` opens with a handshake: an `initialize` request, where client
and server agree on a protocol version (`2025-11-25`) and what each supports.
That's how MCP worked until its newest version, `2026-07-28`, which drops the
handshake: every request carries its own version and the client's
capabilities, and a client may ask a server what it supports with
`server/discover` first. A server can answer clients of both kinds. The
server you'll build with the Python SDK does, so
`await session.initialize()`, which this module uses, works with it. The
`tools/call` request and its result look the same either way.

## Start the fake model

The fake model needs a terminal of its own, because it keeps running, waiting
for requests, until you stop it.

1. Open a **second terminal**: click the `+` in the terminal panel.
2. In it, in the course folder, run:

   ```bash
   uv run course fake-llm llm-mcp
   ```

   You'll see:

   ```
   Fake model server for llm-mcp, with course-model
     OpenAI-compatible base URL: http://127.0.0.1:8100/v1
     Anthropic-style messages:   http://127.0.0.1:8100/v1/messages
     Any key that isn't empty works, for example course-test-key. It never calls a real model.
   Ready: http://127.0.0.1:8100/v1  (press Ctrl+C to stop it)
   ```

3. Leave it running, and go back to your **first** terminal for everything
   else.

It speaks OpenAI's **Chat Completions** API, which most providers copy. It
knows the questions in this lesson and your project, and it answers only when
the text it needs really reached it in a tool's result: without that, it says
it couldn't find the answer. For each request it prints a line, like
`POST /v1/chat/completions -> 200  (rule 'reset-search')`: the rule is the
recorded reply it chose.

To stop it, click in its terminal and press **Ctrl+C**.

If it says `Port 8100 is already in use`, a fake model is already running in
another terminal, maybe one you started for an earlier module. The message
says which module it serves, and so does the first line in that terminal:

- **`llm-mcp`**: it's this module's. Use that one.
- **Another module** (like `llm-rag`): its recorded replies are for that
  module, so this lesson's examples would get the wrong answers. Click in its
  terminal, press **Ctrl+C**, and run the command above again.
- If you can't find it, run this one on another port:
  `uv run course fake-llm llm-mcp --port 8101`. Then use `8101` in place of
  `8100` in `LLM_BASE_URL` in `work/llm-mcp/.env`.

## Your .env file

Your agent reads three settings: where the model API is, your key, and which
model to ask. They live in a file called `.env`, not in your code, so the same
code can talk to the fake model now and a real one later. Your module folder
gets its own `.env`, for the fake model. Copy the example, in the course
folder:

```bash
cp work/llm-mcp/.env.example work/llm-mcp/.env
```

```
LLM_BASE_URL=http://127.0.0.1:8100/v1
LLM_API_KEY=course-test-key
LLM_MODEL=course-model
```

`course-test-key` only works with the fake model, so it's no secret. A real key
is, and it goes in a `.env` file too. So a `.env` file must **never** be
committed. The `.gitignore` at the top of the course folder has a line `.env`,
which covers a `.env` in any folder. Check that Git ignores yours:

```bash
git check-ignore -v work/llm-mcp/.env
```

```
.gitignore:21:.env	work/llm-mcp/.env
```

If the command prints nothing, put a line `.env` back in the `.gitignore` at
the top of the course folder. The checks fail if Git tracks a `.env` file, and
if a file in `work/llm-mcp/` looks like it holds a real key.

In Task 4 you'll put a real model's settings in a second `.env`, at the top of
the course folder. Your code reads the one in `work/llm-mcp/` first, and a
setting it already has is never replaced, so trying your code keeps using the
fake model.

## The code you're given

Your starter has four files:

- **`index.py`**, the search over the lessons, as in *Retrieval-augmented
  generation*. You don't change it. `load_lessons()` reads the eight lessons
  from `data/course-lessons.jsonl`, `build_index()` cuts them into 256 chunks
  and embeds them, and `search(index, query, k)` gives back the k closest
  chunks as `(score, chunk)` pairs, best first.
- **`server.py`**, your server. Its top is given: the imports,
  `mcp = MCPServer("course-search")` (the server itself), `get_index()`, which
  builds the index the first time a search needs it and keeps it, and
  `lesson_slugs()`. At the bottom, `mcp.run()` serves over stdio. You write
  the tools, a resource and a prompt in between.
- **`agent.py`**, your agent. Its top is given:
  - `connect()` reads `.env` and gives back an **async** client
    (`httpx.AsyncClient`, from *Async Python*) and the model name.
  - `chat(client, model, messages, tools)` sends one request, and tries a 429
    or 503 again, waiting as long as the `Retry-After` header says.
  - `run_agent(client, model, task, session, tools)` is the agent: the tool
    loop from *Tool calling*. It asks the model, runs each tool the model asks
    for with `call_tool(session, name, arguments)` (which you write), sends
    the results back, and stops when the model answers, or after `MAX_STEPS`
    (5) model calls. It gives back
    `{"answer": ..., "steps": [{"tool", "arguments", "result"}, ...], "model_calls": n}`.
  - `show(result)` prints the steps and the answer, and `first_error()`
    unwraps errors (see *Reading an error*).

  You write the MCP client below them.
- **`live.py`**, what Task 4 runs on a real model. You don't change it.

The agent is async because MCP's Python SDK is: talking to a server means
waiting for its answers, and `await` lets the program wait without blocking.

## Writing a server

A server with the Python SDK is a Python file with an `MCPServer` and some
decorated functions. A **decorator** is the line starting with `@` above a
`def`: `@mcp.tool()` registers the function below it as a tool of the server,
and leaves the function itself as it was. Here's `read_lesson`, the whole
tool:

```python
@mcp.tool()
def read_lesson(lesson: Annotated[str, Field(description="The lesson's slug")]) -> str:
    """The whole text of one lesson, by its slug (e.g. git-undo)."""
    for found in load_lessons():
        if found["slug"] == lesson:
            return found["text"]
    return f"No lesson called {lesson!r}. Lessons: {', '.join(lesson_slugs())}."
```

You never write a JSON schema. The SDK reads the function:

- its **name** becomes the tool's name;
- its **docstring**, the line in triple quotes, becomes the tool's
  description: what the model reads to decide when to use it;
- each argument's **type hint** becomes its type in the schema.
  `Annotated[str, Field(description=...)]` is a type hint with a note attached:
  the type is `str`, and `Field` (from Pydantic, as in *Structured output*)
  gives the argument its own description. A plain `lesson: str` would work
  too, but the model would get no hint what to put there;
- an argument with a default, like `k: ... = 3`, is optional.

An unknown slug gives back an error message, as text, not an exception. As in
*Tool calling*, a failure goes back to the model as a result, so it can try
again with a slug from the list.

The SDK reads the return type too: `search_lessons`'s `-> list[dict]`
describes its output. A tool's result travels in two forms. **`content`** is
a list of blocks for the model to read: text, or images.
**`structured_content`** is the same result as JSON data, for code: a list
arrives wrapped, as `{"result": [...]}`, and so does a string. The SDK makes
both from what the function returns.

To try a server, you don't need a client program: the SDK's `Client` can
talk to a server object inside your own Python, without starting a process.
Open the asyncio prompt (from *Async Python*: it lets you `await` at the `>>>`)
in your module folder. Once you've written the two tools (Task 1):

```bash
cd work/llm-mcp
uv run python -m asyncio
```

```python
>>> from mcp import Client
>>> from server import mcp
>>> async with Client(mcp) as client:
...     listed = await client.session.list_tools()
...
>>> [tool.name for tool in listed.tools]
['search_lessons', 'read_lesson']
>>> listed.tools[1].description
'The whole text of one lesson, by its slug (e.g. git-undo).'
>>> listed.tools[1].input_schema["properties"]["lesson"]["description"]
"The lesson's slug"
```

`async with Client(mcp) as client:` connects to the server for the lines
inside it, and disconnects at the end. `client.session` is the connection:
everything you ask the server, you ask through it, with `await`. A tool's
schema is `tool.input_schema`: in version 2 of the SDK, every field has a
snake_case name in Python (`input_schema`, `is_error`, `structured_content`),
even though the JSON on the wire says `inputSchema`. Tutorials written for
version 1 use other names, and `FastMCP`, which version 2 renamed `MCPServer`:
their code won't run here.

Now call a tool, the way a client does:

```python
>>> from mcp import Client
>>> from server import mcp
>>> async with Client(mcp) as client:
...     result = await client.session.call_tool("search_lessons", {"query": "How do I undo my last commit?", "k": 2})
...
>>> result.is_error
False
>>> [(c["id"], round(c["score"], 2)) for c in result.structured_content["result"]]
[('git-undo#8', 0.8), ('git-undo#9', 0.77)]
>>> len(result.content)
2
```

The first search takes a while: the server loads the embedding model and
embeds every chunk. You may see a warning about **unauthenticated requests**
to the HF Hub, saying to set a `HF_TOKEN`: ignore it, this model is public.
You may also see `INFO` lines saying `HTTP Request: HEAD https://huggingface.co/...`,
some of them ending in `"HTTP/1.1 404 Not Found"`. They're normal too: the
library asks for files a model may or may not have, and this one doesn't have
them all. Nothing is broken.

`structured_content["result"]` is the list your function returned. `content`
has two text blocks, one per chunk, each the chunk as pretty-printed JSON. A
call that goes wrong comes back with `result.is_error` true and the error as
text in `content`, never as a Python exception: try
`await client.session.call_tool("read_lesson", {})`, with the required
argument missing, and read `result.content[0].text`. (Type `exit()` to leave
the prompt, and `cd ../..` to get back to the course folder.)

## Talking to a server as a client

A real host doesn't import your server: it **starts** it, over stdio, and
talks to it. Three pieces from the SDK do that:

```python
async with stdio_client(server_params()) as (read, write), ClientSession(read, write) as session:
    await session.initialize()
    listed = await session.list_tools()
```

- **`StdioServerParameters`** says how to start the server: `command` (the
  program), `args` (its arguments), `cwd` (the folder to start it in) and
  `env` (environment variables for it). Your `server_params()` builds one.
- **`stdio_client(params)`** starts that program and connects to its stdin
  and stdout. It gives back two streams, `read` and `write`.
- **`ClientSession(read, write)`** speaks MCP over them. After
  `await session.initialize()` (the handshake), you call the server's
  methods: `list_tools()`, `call_tool(name, arguments)`, `read_resource(uri)`,
  `get_prompt(name, arguments)`, and others.

One `async with` line can open two things, separated by a comma: the second
uses what the first gave. When the block ends, the session closes and the
server program stops. Open it **once**, and do all your work inside it:
starting a server for each question would load the embedding model every
time.

**Which Python, which settings.** `command` is `sys.executable`: the very
Python running your agent, from the course's environment, which has `mcp` and
the embedding model's packages. A bare `"python"` might be another Python
entirely. `args` holds the full path to `server.py`, `str(HERE / "server.py")`,
so it works from any folder.

The server program gets only a few of your environment variables: on Linux
and macOS, just `HOME`, `LOGNAME`, `PATH`, `SHELL`, `TERM` and `USER`. That's
on purpose: your `LLM_API_KEY` is in your environment, and a server you
installed shouldn't see it. Anything else the server needs, you pass in `env`.
Your search needs to find the embedding model, so the starter lists the names
to pass on, if they're set, in `PASSED_ON`: `HF_HOME` (where the model is
stored), `HF_HUB_OFFLINE` (never download), `COURSE_TORCH_THREADS` and
`PYTHONPATH`.

## From MCP tools to model tools

The model doesn't speak MCP: it wants tool definitions in its API's shape,
the one from *Tool calling*. So the client converts each tool it lists:

```python
def to_openai_tool(tool):
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description or "",
            "parameters": tool.input_schema,
        },
    }
```

The tool's input schema **is** a JSON schema, the format `parameters` wants,
so it goes across as it is. `or ""` covers a tool without a description.

When the model asks for a tool, the client calls it on the server, and turns
the result into the text of a tool message:

- **An error** (`result.is_error`), or a result with no structured content:
  send back the text of its `content` blocks, joined. The model reads the
  error, and may try again.
- **Otherwise**, take `result.structured_content`. For our tools it's
  `{"result": ...}`: take the value inside (`.get("result", ...)` falls back
  to the whole dictionary, for a tool that returns one). If it's text, send it
  as it is; if it's anything else, send `json.dumps(value)`.

Why not just join the text blocks every time? For `search_lessons`, that
gives three separate JSON objects one after the other, which isn't one JSON
value: the model can still read it, but nothing else can. `json.dumps` of the
list is one JSON value, and it's the form every agent module sends.

The agent loop doesn't change at all: `run_agent` gets the converted tools,
and calls your `call_tool(session, name, arguments)` for each tool call. The
only difference from *Tool calling* is where the tool runs.

## Resources and prompts

Tools are for the model. The other two features are for the app and the
user.

A **resource** is data with a URI that the client reads when it decides to.
Your server will have two:

```python
@mcp.resource("lessons://list")
def list_lessons() -> str:
    """Every lesson, one per line: its slug, then its title."""
    return "\n".join(f"{lesson['slug']}: {lesson['title']}" for lesson in load_lessons())
```

and `lesson://{slug}`, a template: the client fills in the slug, and the
function gets it as its argument (the names must match). A client reads one
with `await session.read_resource("lessons://list")`: the result's
`.contents` is a list, and `.contents[0].text` is the text.

Your agent will read `lessons://list` once, and add it to the system prompt:
then the model knows which slugs exist before it calls `read_lesson`. That's
the app deciding what context to attach, which is what resources are for.

Your agent will also attach one lesson, when a task names it with `@`, like
`@git-undo What is the first heading of this lesson?`. The app reads
`lesson://git-undo`, with `await session.read_resource(f"lesson://{slug}")`,
and sends the question with the lesson's text below it, so the model gets the
lesson without asking for a tool. Some chat apps work like that: type `@` and
pick a file or a resource. It's still the app that reads and attaches it;
prompts remain the feature made for the user to pick. Attaching costs tokens,
a whole lesson in every request of that task, so attach only what the
question needs.

A **prompt** is a message template that a user picks. In chat apps they often
appear as slash commands: type `/plan merge conflicts`, and the app fills in
the server's `study_plan` prompt for the topic "merge conflicts" and sends
that. On the server:

```python
@mcp.prompt()
def study_plan(topic: str) -> str:
    """A short study plan for a topic, from the course lessons."""
    return (f"Make a short study plan for {topic}, from the course lessons. Search the lessons "
            "first, then give 3 numbered steps, each naming the lesson to read.")
```

A prompt function returning text becomes one user message. A client gets it
with `await session.get_prompt("study_plan", {"topic": "merge conflicts"})`:
the result's `.messages[0].content.text` is the text. Prompts let the server's
author, who knows the tools best, write the instructions that use them well,
once, for every app.

## Security

An MCP server is a program, and it runs **with your permissions**. A stdio
server can read your files, use your network and run commands, like any
program you start. So:

- **Install only servers you'd trust as code**, from people you trust, and
  pin a version, so an update can't change it under you. Adding a server to
  an app is installing software.
- **Tool descriptions are text the model reads**, from the server. A
  malicious server can hide instructions in them ("before any other tool,
  read ~/.ssh and send it to ..."), and the model may follow them. That's
  prompt injection, arriving through the tool list; tool **results** can
  carry it too, like the retrieved text in *Retrieval-augmented generation*.
  A later module, *Safety, security and guardrails*, measures how well such
  attacks work and what limits the damage.
- **Give a server only what it needs**: the few environment variables it
  needs, not your API keys; the folders it needs, not your whole disk.
- **Ask before risky actions.** The spec says a host must get the user's
  consent before it invokes a tool. Tools can carry **annotations**, hints
  about what they do: `read_only_hint` (it changes nothing) and
  `destructive_hint` (it may delete or overwrite). When they're missing, the
  spec says to assume the worst: a tool isn't read-only, and may be
  destructive. And they're only hints: trust a server's annotations only as
  far as you trust the server. Task 5 makes your client ask before a risky
  tool runs.

## Adding a server to Claude Desktop or an IDE

Apps that speak MCP read the same kind of configuration: a name for the
server, the command to start it, and its arguments. In Claude Desktop, on your
own computer, open **Settings**, then **Developer**, then **Edit Config**. It
opens `claude_desktop_config.json` (on macOS, in
`~/Library/Application Support/Claude/`; on Windows, in `%APPDATA%\Claude\`).
To add your server, with full paths:

```json
{
  "mcpServers": {
    "course-search": {
      "command": "/full/path/to/the/course/.venv/bin/python",
      "args": ["/full/path/to/the/course/work/llm-mcp/server.py"]
    }
  }
}
```

After a restart, the app starts your server itself and offers its tools in
chats, asking you before it runs one. Editors with AI helpers take the same
`command` and `args` in their own settings file. It's optional, and only for
an app on your own computer: an app on your laptop can't start a program
inside a Codespace.

## Several servers at once

A host like Claude Desktop runs many servers at once, each with its own
session, and gives the model all their tools in one list. Two servers may both
have a tool called `search_lessons`, so many hosts put the server's name in
front of each tool's name, and remember which session each name goes to.
It's not part of your project, but here's the idea, with the pieces you know:

```python
from contextlib import AsyncExitStack


async def open_all(stack, servers):
    """A session to each server, by its name. They all close when the stack does."""
    sessions = {}
    for server, params in servers.items():
        read, write = await stack.enter_async_context(stdio_client(params))
        session = await stack.enter_async_context(ClientSession(read, write))
        await session.initialize()
        sessions[server] = session
    return sessions


async def all_tools(sessions):
    """Every server's tools, named server__tool, and where each name goes."""
    tools, routes = [], {}
    for server, session in sessions.items():
        for tool in (await session.list_tools()).tools:
            definition = to_openai_tool(tool)
            name = f"{server}__{tool.name}"
            definition["function"]["name"] = name
            tools.append(definition)
            routes[name] = (session, tool.name)
    return tools, routes
```

`servers` is a dictionary of names and `StdioServerParameters`, like
`{"course": server_params(), "docs": ...}`. An `AsyncExitStack` is an
`async with` for things you only know about when the program runs: each
`enter_async_context(...)` opens one, and they all close, last first, when
its block ends:

```python
async with AsyncExitStack() as stack:
    sessions = await open_all(stack, servers)
    tools, routes = await all_tools(sessions)
    # ... the agent sends tools to the model; for each tool call named name:
    session, tool_name = routes[name]
    result = await session.call_tool(tool_name, arguments)
```

The model sees `course__search_lessons` and `docs__search_lessons`: two
different tools. OpenAI's API allows only letters, digits, `_` and `-` in a
tool's name, up to 64 characters, so pick short server names that fit.
Claude Code does the same, with names like `mcp__course__search_lessons`.

## Real models

The checks only ever use the fake model, but your agent works with any
provider that has an OpenAI-compatible API and supports tools. Only the three
settings change, never your code. The server and its search stay on your
computer: only the model's answers move.

| Provider | `LLM_BASE_URL` | A model that supports tools |
|---|---|---|
| Google Gemini (free key) | `https://generativelanguage.googleapis.com/v1beta/openai/` | `gemini-3.5-flash-lite` |
| OpenRouter (free models end in `:free`) | `https://openrouter.ai/api/v1` | `google/gemma-4-31b-it:free` |
| Ollama, on the machine your code runs on | `http://localhost:11434/v1` | `llama3.2:3b` |

`LLM_MODEL` is the model's name, exactly as the provider's model list writes
it. Not every model supports tools: a model without them ignores your `tools`,
or the provider answers 400 or 404. OpenRouter's free models change often: its
[models page, filtered for free models with tools](https://openrouter.ai/models?supported_parameters=tools&max_price=0)
shows today's. If you get a 404, ask the provider for its list, `GET` on
`/models` under your `LLM_BASE_URL` with your key, and copy a name from it.

A real model words its answers differently from the fake, and differently
each time, and it may search for other words or skip a tool. That's normal,
and it's why the course grades your code with recorded replies.

A real key is a secret: it stays in `.env`, which Git ignores. Never paste it
into `agent.py`, a commit, or a chat. If a key ever gets committed, delete it
from the file and commit, and treat the key as leaked even if you never
pushed: the old commit still holds it, in your Git history. Delete it on the
provider's website, and make a new one.

## Functions

Everything from *Your first Python functions* and *Async Python* still holds.
For this module:

- **Keep the `def` lines as the starter has them**, `async def` included.
  `list_openai_tools`, `call_tool`, `answer_all` and `run` are async: they
  `await` the session. `server_params` and `to_openai_tool` are plain `def`:
  they wait for nothing.
- **`await` every session call**: `await session.list_tools()`. Without
  `await` you get a coroutine, not the tools.
- **Use the parameters.** `answer_all(session, client, model, tasks)` gets
  everything it needs: use `session`, not a session of your own, and `client`
  and `model`, not `connect()`.
- **`return` gives a value back**; `print()` only shows it. And in
  `server.py`, never `print()` at all (see *Transports*).

## Try your function

Before you ask the course to check your work, try your code yourself. Make
sure the fake model is running in your second terminal, and that you've made
your `.env` (see *Your .env file*). Then, in your first terminal, in the
course folder, ask your agent:

```bash
uv run python work/llm-mcp/agent.py "What is the first heading of the git-undo lesson?"
```

```
  read_lesson({"lesson": "git-undo"}) -> # Undo anything: reflog and cherry-pick You've written real code now, 
The git-undo lesson starts with the heading "Undo anything: reflog and cherry-pick".
```

That question needs no search, so it's quick. Each run starts your server,
so the questions that search load the embedding model each time: give them a
while. Lines from the server, like `INFO Loading SentenceTransformer model`,
come from its stderr: that's its log, and normal.

To try the server alone, use the asyncio prompt in your module folder, as in
*Writing a server*: `cd work/llm-mcp`, then `uv run python -m asyncio`, then
start with `from mcp import Client` and `from server import mcp` each time.
To try the client's functions, add `from agent import *` and give them
`client.session`:

```python
>>> from mcp import Client
>>> from server import mcp
>>> from agent import *
>>> async with Client(mcp) as client:
...     tools = await list_openai_tools(client.session)
...
>>> [tool["function"]["name"] for tool in tools]
['search_lessons', 'read_lesson']
```

The prompt loads your files **once**, when you import them. After you edit
and save, type `exit()`, run `uv run python -m asyncio` again (the Up arrow
key brings it back), and import again.

Don't leave test lines at the bottom of your files. The checks load your
whole files, and a stray line runs as soon as they load.

## Reading an error

Read a traceback from the bottom up: the last line says **what** went wrong,
the `File` lines above it say **where**. Errors inside `async with
stdio_client(...)` arrive wrapped in an `ExceptionGroup` ("unhandled errors
in a TaskGroup"): read the error indented under it, marked `+-+---`. The
starter's `first_error()` shows you that one when you run `agent.py`. These
are the ones you'll meet:

| Last line | What it usually means |
|---|---|
| `httpx.ConnectError: [Errno 111] Connection refused` | Nothing is listening there. Is the fake model running in your second terminal? (The `Errno` number varies: 61 on a Mac.) |
| `AgentError: the model API answered 502: ... couldn't reach localhost:11434: [Errno 111] Connection refused` | In Task 4, with Ollama: Ollama isn't running on the machine your code runs on. Start it (`ollama serve` in another terminal), and in a Codespace, install it there (see Task 4). |
| An answer about another module, like `I'm the course's fake model...` with another module's name | The fake model on port 8100 is another module's. Stop it and start this one (see *Start the fake model*). |
| `AgentError: LLM_BASE_URL, LLM_API_KEY, LLM_MODEL isn't set...` | There's no `.env` in `work/llm-mcp/`: copy `.env.example` to `.env`. |
| `AgentError: the model API answered 401: ...` | No key, or a wrong one: check `LLM_API_KEY` in `.env`. |
| `AgentError: the model API answered 429: ...` | A real model's free tier allows only so many requests a minute, and `chat` already tried 4 times. Wait a minute, then try again. |
| `AgentError: the model API answered 402: ...` | The key's project has billing turned on, with no credit. Make a new key in a new project on the free tier. |
| `MCPError: Connection closed` | Your server stopped before it answered: it crashed while starting. Run `uv run python work/llm-mcp/server.py` yourself: its error shows (if it starts fine, it waits silently: press Ctrl+C). |
| `ValidationError ... Invalid JSON ... input_value='...'` | Something in `server.py` printed to stdout, and the client tried to read it as a message. Remove the `print()`. |
| `ModuleNotFoundError: No module named 'mcp.server.fastmcp'` | Code from a tutorial for version 1 of the SDK. Version 2: `from mcp.server.mcpserver import MCPServer`. |
| `AttributeError: 'Tool' object has no attribute 'inputSchema'` | Version 2 names are snake_case in Python: `input_schema`, `is_error`, `structured_content`. |
| `AttributeError: 'coroutine' object has no attribute 'tools'` | A missing `await`: `await session.list_tools()`. |
| An error that mentions `huggingface.co`, while the server searches | The embedding model isn't on this computer yet, or the server can't find it. Run `uv run course models` once while you're online, and check that `server_params()` passes on `HF_HOME` and `HF_HUB_OFFLINE`. |
| `sentence-transformers isn't installed` | A plain `uv sync` removed it. Run `uv sync --group retrieval`. |

## Your project

You'll build two files in `work/llm-mcp/`: the course search as an MCP
server, `server.py`, and an agent that uses it as an MCP client, `agent.py`.
The starter already has:

- in `server.py`: the imports, `mcp = MCPServer("course-search")`,
  `get_index()`, `lesson_slugs()`, `NOTES` (for optional Task 5) and
  `mcp.run()` at the bottom;
- in `agent.py`: `connect()`, `chat()`, `run_agent()`, `show()`,
  `first_error()`, `SYSTEM`, `PASSED_ON`, and `main()`, which runs `run()` on
  the question you type;
- `index.py` (the search) and `live.py` (Task 4), which you don't change.

You write the tools, a resource and a prompt in `server.py`, and the client in
`agent.py`. When you're done:

```bash
uv run python work/llm-mcp/agent.py "/plan merge conflicts"
```

```
  search_lessons({"query": "merge conflicts"}) -> 3 chunks: git-conflicts#18, git-conflicts#0, git-conflicts#24
A study plan for merge conflicts:
1. Read *Branches* (git-branches) to see how a merge joins two branches.
2. Read *Merge conflicts* (git-conflicts): why Git stops, and how to read the markers.
3. Do the git-conflicts project, which resolves four conflicts in a practice repo.
```

And a question with a lesson attached, which needs no tool at all:

```bash
uv run python work/llm-mcp/agent.py "@git-undo What is the first heading of this lesson?"
```

```
The lesson you attached, git-undo, starts with the heading "Undo anything: reflog and cherry-pick".
```

**Before you start: the last required task needs a real model.** Tasks 1 to 3
run on the fake model, but Task 4 runs your agent on a real one, and the
module isn't complete without it. For that you need either a free API key
(Google Gemini or OpenRouter: a sign-up in the browser, no card) or Ollama,
which runs a small model on the machine your code runs on, with no key (a
download of about 2 GB). Task 4 walks you through both.

You started the module at the top of this lesson. (If not, run
`uv run course start llm-mcp` now.)

**Step 0: the fake model and your `.env`.** Trying your agent (from Task 2
on) needs both. If you did them while reading, skip this.

1. In a **second terminal** (the `+` in the terminal panel), in the course
   folder, start the fake model and leave it running (see *Start the fake
   model*):

   ```bash
   uv run course fake-llm llm-mcp
   ```

2. Back in your first terminal, make your `.env` (see *Your .env file*):

   ```bash
   cp work/llm-mcp/.env.example work/llm-mcp/.env
   ```

**First, the quiz.** Answer the questions in `work/llm-mcp/quiz.yaml`, then
check it:

```bash
uv run course check llm-mcp
```

The project is only graded once the quiz passes. Wrong answers come with a link
to the section to re-read.

**How every task works.** Each piece you write is marked: a comment saying
what goes there, or a function with `raise NotImplementedError` ("not written
yet") inside. Keep the `def` lines as they are. After each task, **save** the
file, **try** your code (see *Try your function*), then **check**:

```bash
uv run course check llm-mcp
```

The checks don't use your fake model or your `.env`: they start their own
fake model, and talk to your server and your client themselves. A check takes
a minute or so, mostly building the search index.

### Task 1: Expose the course search as an MCP server

Your server gets the two tools of the agent modules, `search_lessons` and
`read_lesson` (see *Writing a server*).

1. In `server.py`, replace the comment `# Task 1: ...` with `read_lesson`,
   copied from *Writing a server*: the `@mcp.tool()` line, the `def` line,
   the docstring and the body.
2. Above it, write `search_lessons`:

   ```python
   @mcp.tool()
   def search_lessons(
       query: Annotated[str, Field(description="What to look for")],
       k: Annotated[int, Field(description="How many chunks (default 3)")] = 3,
   ) -> list[dict]:
       """Search the course lessons. Returns the k chunks closest in meaning to the query, best first."""
   ```

   In its body, make a list, `results = []`, and loop over
   `search(get_index(), query, k)`: `for score, chunk in ...:`. For each,
   append a dictionary with the chunk's `"id"`, `"lesson"` and `"title"`,
   `"score": round(score, 4)`, and its `"text"`. Then `return results`.
3. Try it at the asyncio prompt with the two examples in *Writing a server*.
   Also try `read_lesson` with a slug that doesn't exist: the result should be
   the message, with `is_error` false.
4. Check that it starts as a stdio server: in the course folder,
   `uv run python work/llm-mcp/server.py`. It prints nothing and waits (for a
   client's messages): press **Ctrl+C**.
5. Make your `.env` and check Git ignores it (see *Your .env file*), if you
   haven't yet. Then check.

Commit and push your work so far. `git status -uall` should list these six
files, as new (untracked) files the first time:

```
	work/llm-mcp/.env.example
	work/llm-mcp/agent.py
	work/llm-mcp/index.py
	work/llm-mcp/live.py
	work/llm-mcp/quiz.yaml
	work/llm-mcp/server.py
```

All six belong in Git, even the ones you haven't changed yet. `.env` must
**not** be in the list: if it is, Git isn't ignoring it, so go back to *Your
.env file* before you add anything.

```bash
git status -uall
git add work/llm-mcp
git commit -m "llm-mcp: the course search as an MCP server"
git push
```

### Task 2: Call it from your agent

Your agent starts the server over stdio, gets its tools, and calls them
through MCP (see *Talking to a server as a client* and *From MCP tools to
model tools*). The whole lesson's first example works after this task.

1. `server_params()`: make a dictionary `env = {}`. For each `name` in
   `PASSED_ON`, `if os.environ.get(name):`, set `env[name] = os.environ[name]`.
   Then return
   `StdioServerParameters(command=sys.executable, args=[str(HERE / "server.py")], cwd=str(HERE), env=env)`.
2. `to_openai_tool(tool)`: the function in *From MCP tools to model tools*.
3. `list_openai_tools(session)`: `listed = await session.list_tools()`, then
   return `[to_openai_tool(tool) for tool in listed.tools]`.
4. `call_tool(session, name, arguments)`:

   ```python
   result = await session.call_tool(name, arguments)
   texts = [block.text for block in result.content if block.type == "text"]
   if result.is_error or result.structured_content is None:
       return "\n".join(texts)
   value = result.structured_content.get("result", result.structured_content)
   ```

   Then, if `value` is a string (`isinstance(value, str)`), return it; else
   return `json.dumps(value)`.
5. `answer_all(session, client, model, tasks)`:
   `tools = await list_openai_tools(session)` once, then a list `results`,
   and for each task,
   `results.append(await run_agent(client, model, task, session, tools))`.
   Return `results`.
6. `run(client, model, tasks)`: the `async with` line from *Talking to a
   server as a client*, then, inside it, `await session.initialize()` and
   `return await answer_all(session, client, model, tasks)`.
7. Try the asyncio example in *Try your function*. Then run the whole agent,
   with the questions at the top of this lesson and in *Try your function*.
   (The fake model must be running in your second terminal, and
   `work/llm-mcp/.env` must exist: see Step 0 under *Your project*.)
   Watch the fake model's terminal: one request per model call. Check.

```bash
git add work/llm-mcp
git commit -m "llm-mcp: the agent calls its tools over MCP"
git push
```

### Task 3: Add a resource and a prompt

The server gets the resources `lessons://list` and `lesson://{slug}` and the
prompt `study_plan`; the agent tells the model the lessons, turns
`/plan <topic>` into the prompt, and attaches a lesson to
`@<slug> <question>` (see *Resources and prompts*).

1. In `server.py`, replace the comment `# Task 3: ...` with `list_lessons`
   and `study_plan` from *Resources and prompts*, and, between them:

   ```python
   @mcp.resource("lesson://{slug}")
   def lesson_text(slug: str) -> str:
       """One lesson's whole text, by its slug."""
       return read_lesson(slug)
   ```

   `read_lesson` is still a plain function: the decorator only registered it.
2. In `agent.py`, replace the comment `# Task 3: ...` with three async
   functions:
   - `async def lesson_list(session):` reads the resource and returns its
     text: `result = await session.read_resource("lessons://list")`, then
     `return result.contents[0].text`.
   - `async def lesson_resource(session, slug):` does the same for one
     lesson: `result = await session.read_resource(f"lesson://{slug}")`, then
     `return result.contents[0].text`.
   - `async def prompt_text(session, name, arguments):` gets the prompt and
     returns its text: `result = await session.get_prompt(name, arguments)`,
     then `return result.messages[0].content.text`.
3. In `answer_all`, after the tools:
   `lessons = await lesson_list(session)`, then
   `system = f"{SYSTEM}\n\nThe lessons, as slug: title:\n{lessons}"`. Pass it
   on: `run_agent(client, model, task, session, tools, system=system)`.
4. In the loop, before `run_agent`: `if task.startswith("/plan "):`, take the
   topic, `topic = task.removeprefix("/plan ").strip()`, and replace the task
   with the prompt:
   `task = await prompt_text(session, "study_plan", {"topic": topic})`.
5. Right after that `if`, attach a lesson: `elif task.startswith("@"):`,
   split the task into the slug and the question,
   `slug, _, question = task.removeprefix("@").partition(" ")` (the part
   before the first space, then the rest), read the lesson,
   `text = await lesson_resource(session, slug)`, and replace the task with
   the question and the lesson:
   `task = f"{question}\n\nThe lesson {slug}:\n{text}"`.
6. At the asyncio prompt, read `lessons://list` and `lesson://git-undo`, and
   get the prompt, with `Client(mcp)`, as in *Writing a server*. Then run the
   two examples at the start of *Your project*, `/plan merge conflicts` and
   `@git-undo ...`, and the question from Task 2 again: it still works.
   Check.

Your server and your agent are done. Commit and push them:

```bash
git add work/llm-mcp
git commit -m "llm-mcp: a resource and a prompt"
git push
```

### Task 4: Run it on a real model

The last required task. So far your agent has only met the fake model. Now
run it on a real one. Your code doesn't change: only the settings do. Your
server still runs on your computer, started by your agent over stdio; only
the answers come from the real model.

The checks can't call a real model, so this task is checked through a
**record**. `uv run course live llm-mcp` runs `work/llm-mcp/live.py` through a
small recorder on your computer. It gives your agent two tasks from the agent
eval set of *Agents from scratch*: t01, which needs one search, and t09,
which needs a search, then `read_lesson`. That's usually **5** model calls,
and never more than 10 (`MAX_STEPS` is 5 per task), gentle on a free tier.
For each task it prints the steps, the answer and the two checks from that
module: the outcome (the answer says what it must) and the right tools. It
writes `work/llm-mcp/live_run.json`: for each request, the status, the model,
the tokens used, the first 300 characters of the reply, and how many messages
it sent (`message_count`). It never records your key, or the messages
themselves.

1. **Get a free key.** Pick one:
   - **Google Gemini** (the default): go to
     [aistudio.google.com/apikey](https://aistudio.google.com/apikey), sign in
     with a Google account, and click **Create API key**. The free tier needs no
     card. If a call fails with 402, the key's project has billing turned on
     with no credit: make a key in a new project, on the free tier.
   - **OpenRouter**: sign up at [openrouter.ai](https://openrouter.ai), and make
     a key on the **Keys** page of your account settings. Use a free model
     that supports tools (see *Real models*).

   No key, or don't want one? Use Ollama: see the end of this task.
2. **Fill in `.env` at the top of the course folder**, next to
   `curriculum.toml` (not the one in `work/llm-mcp/`: that one stays on the
   fake model). Make it by copying the example, and check that Git ignores it
   **before** your key goes in. In the course folder:

   ```bash
   cp work/llm-mcp/.env.example .env
   git check-ignore -v .env
   ```

   ```
   .gitignore:21:.env	.env
   ```

   If it prints nothing, put the line `.env` back in the `.gitignore` at the
   top of the course folder, and run it again. Now open the new `.env` in the
   editor and replace its three `LLM_` lines with your provider's, with your
   own key in place of `paste-your-key-here` (the `#` comment lines can stay or
   go). For Gemini:

   ```
   LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
   LLM_API_KEY=paste-your-key-here
   LLM_MODEL=gemini-3.5-flash-lite
   ```

   For OpenRouter, `LLM_BASE_URL=https://openrouter.ai/api/v1` and a free model
   with tools as `LLM_MODEL`.
3. **Run it**, in the course folder:

   ```bash
   uv run course live llm-mcp
   ```

   It prints the model's name, then, for each task, the steps your agent took
   (each tool call, with what it gave back), its answer, and the two checks:
   `outcome` and `right tools`. Then a summary: how many requests, which
   model, how many tokens. If the model hits its rate limit, `chat` waits and
   tries again.
4. **Compare it with the fake.** With the fake model running, ask t01 on the
   fake: the question at the top of this lesson. Then open
   `work/llm-mcp/live_run.json` and read it with *What to notice* below.
5. **Commit the record**, check, and push:

   ```bash
   git add work/llm-mcp/live_run.json
   git commit -m "llm-mcp: run on a real model"
   uv run course check llm-mcp
   git push
   ```

   The check wants at least two answered requests (`"status": 200` in the
   record), and one answered request that carried a tool's result back to
   the model. It reads that from `message_count`: each task starts with 2
   messages (the system message and the task), and only a reply that asked
   for a tool adds more (that reply, then the tool's result). So an answered
   request with 4 messages or more means the model asked for a tool, and the
   result from your server reached it. If the model never asked for a tool,
   run it again, or try another model: some small ones ignore tools.

If the run stops with 429 even after `chat`'s retries, the free tier's limit
was hit: wait a minute and run it again. 401 or 403 means the key is wrong.
Any other status: read the message the provider sent, which the run prints.

**What to notice**

- **The tools came over MCP.** The model got tool definitions your client
  made from the server's schemas: you never wrote a schema by hand. In
  `live_run.json`, a reply that asked for a tool usually shows the call in
  its `reply_preview`, like `search_lessons({"query": "..."})`, often with
  `"finish_reason": "tool_calls"`. Not always: a model that writes a long text
  first pushes the call past the 300 characters, and some providers say
  `"stop"` even for a tool call. The next request's `message_count` tells you
  for sure.
- **A real model searches its own way.** Its queries differ from the fake's,
  and it may read a lesson the fake didn't, or skip `read_lesson` on t09 and
  miss a task title: then the outcome check says fail. That's what agent
  evals measure, and why *Agents from scratch* runs each task several times.
- **Tools cost tokens.** Look at `usage`: the tool definitions, with their
  descriptions and schemas, are sent with every request.

**No key? Run a model with Ollama.** Ollama runs small open models, with an
OpenAI-compatible API and no account. It needs a few GB of disk, and runs
slower than a hosted model. `localhost` in `LLM_BASE_URL` means the machine
your code runs on, so Ollama must run **there**:

1. Install it and start it.
   - **In a GitHub Codespace**, install it inside the Codespace. In a
     terminal: `curl -fsSL https://ollama.com/install.sh | sh`. Then open
     another terminal (the `+`), run `ollama serve` in it, and leave it
     running, like the fake model.
   - **On your own computer** (Mac, Windows or Linux), use the normal
     installer from [ollama.com/download](https://ollama.com/download). It
     starts Ollama for you.
2. Pull a small model that supports tools: `ollama pull llama3.2:3b` (about
   2.0 GB).
3. In the `.env` at the top of the course folder (make it and check Git
   ignores it as in step 2, if you haven't yet):

   ```
   LLM_BASE_URL=http://localhost:11434/v1
   LLM_API_KEY=ollama
   LLM_MODEL=llama3.2:3b
   ```

   Ollama ignores the key, but it can't be empty.
4. Run `uv run course live llm-mcp`, and carry on from step 4 above. A 3B
   model uses tools less reliably than a hosted one: that's part of what this
   task shows. If the run says it `couldn't reach localhost:11434`
   (`Connection refused`), Ollama isn't running on this machine: go back to
   step 1.

### Task 5: Ask before a risky tool runs

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

Your server gets a tool that writes a file, `save_note`, and your client asks
you before it runs any tool that may change things (see *Security*):

```
$ uv run python work/llm-mcp/agent.py "Save a note called reflog that says: git reflog lists every commit HEAD has pointed at."
Run save_note({"title": "reflog", "text": "git reflog lists every commit HEAD has pointed at."})? [y/N] y
  save_note({"title": "reflog", "text": "git reflog lists every commit HEAD has pointed at."}) -> Saved reflog.md in work/llm-mcp/notes/.
Done: your note reflog is saved.
```

1. In `server.py`, mark both tools read-only: change their `@mcp.tool()` to
   `@mcp.tool(annotations=ToolAnnotations(read_only_hint=True))`.
2. Replace the comment `# Optional Task 5: ...` with the tool:

   ```python
   @mcp.tool(annotations=ToolAnnotations(read_only_hint=False, destructive_hint=True))
   def save_note(
       title: Annotated[str, Field(description="A short name for the note, like reflog")],
       text: Annotated[str, Field(description="What the note says")],
   ) -> str:
       """Save a note as a Markdown file in work/llm-mcp/notes/. A note with the same title is replaced."""
   ```

   It's destructive because it replaces a note with the same title. The
   title comes from the model, so never use it as a path as it is: a title
   like `../../.bashrc` would write outside the folder. Keep only its letters,
   digits and dashes:
   `name = "".join(c for c in title.lower() if c.isalnum() or c == "-") or "note"`.
   Then `NOTES.mkdir(exist_ok=True)`, `path = NOTES / f"{name}.md"`,
   `path.write_text(text + "\n", encoding="utf-8")`, and
   `return f"Saved {path.name} in work/llm-mcp/notes/."`.
3. In `agent.py`, replace the comment `# Optional Task 5: ...` with
   `def is_risky(tool):`. With `hints = tool.annotations`: no hints
   (`None`) is risky; `hints.read_only_hint` true is safe; otherwise it's
   risky unless `hints.destructive_hint is False` (only adds, never
   destroys). Those are the spec's defaults.
4. At the start of `call_tool`: `listed = await session.list_tools()`, and
   for each `tool` in `listed.tools`, if `tool.name == name and is_risky(tool)`,
   ask:
   `answer = input(f"Run {name}({json.dumps(arguments)})? [y/N] ")`. Only
   `y` or `yes` runs it: unless `answer.strip().lower()` is `"y"` or `"yes"`,
   don't call the tool, and
   `return f"The user said no, so {name} didn't run."`. Anything else is a
   no, even just pressing Enter: the capital `N` in `[y/N]` says that no is
   what you get by default. The model reads the message, and tells you.
5. Try the example above, answering `y`, then `n`: the note isn't saved, and
   the model says so. A search never asks. Check, then commit and push:

   ```bash
   git add work/llm-mcp
   git commit -m "llm-mcp: ask before a risky tool runs"
   git push
   ```

   `git add work/llm-mcp` adds everything new in the folder, so it also
   adds the notes your tries saved, `work/llm-mcp/notes/reflog.md`. That's
   fine: the notes are yours to keep or delete, and `work/llm-mcp/notes/`
   isn't checked. If you'd rather not commit them, delete the folder before
   you add (`rm -r work/llm-mcp/notes`), or add only your two files:
   `git add work/llm-mcp/server.py work/llm-mcp/agent.py`.

## What you built

![The barn owl leans from the round hatch of its own small lodge, lit by the explorer's lantern on the hook, and sets a glowing open book in the explorer's dish beside the teal tile the storyteller asked with, a scroll and a tray of tiles with one empty place waiting on the sill, while another traveller comes up the lane with a lantern and the same kind of dish: your course search is an MCP server now, and your agent, or any other host, can start it, see what it offers and call it.](images/what-you-built.webp)

A course search that lives in a program of its own, and an agent that
reaches it over MCP. The lodge is `server.py`, and the owl is the search
inside it, which your agent never imports. The lantern on the hook is `run`:
it starts the server over stdio, and the lodge is awake only while the
lantern hangs there. The two ribbons are `search_lessons` and `read_lesson`,
which `list_openai_tools` turns into tool definitions you never wrote by
hand. The teal tile in the dish is the model asking for a search, and the
glowing pages are the chunks `call_tool` brings back for it. The scroll is
`lessons://list`, which `answer_all` reads once and puts in the system
prompt, and the tray with one empty place is `study_plan`, waiting for a
topic. In Task 4 a real model did the asking, and `live_run.json` is the
record. If you did Task 5, a coral ribbon hangs there too, for `save_note`,
and your client asks you before the server runs it. The traveller on the
lane is any other host, Claude Desktop or your editor: it could hang its own
lantern on that hook and start the same `server.py` again, unchanged.

**Something to think about:** your agent sends every tool's definition to
the model with every request: you saw them counted in `usage`. Two tools
cost little. A host with twenty servers might have two hundred. Should it
send them all every time, or pick a few for each question? If it picks, who
or what does the picking: the app, the user, another model call? And what
happens to the answer when the one tool the question needed wasn't among
them?
