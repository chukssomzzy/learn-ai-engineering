# Tool calling

A language model only writes text. On its own, it can't look up the date of
your exam, and it can't add a study session to your plan: it doesn't know your
data, and it can't run anything. **Tool calling** fixes that. You tell the model
which functions your program has. When it needs one, it doesn't answer yet:
it asks **your code** to run that function, with arguments it chose. Your code
runs it, sends the result back, and the model answers with it.

In this module you'll build a **study-planner assistant** that works this way:

```
$ uv run python work/llm-tool-calling/planner.py "Book 3 hours of python the day before my exam."
Booked: 3 hours of python on Thursday, the day before your exam on Friday 15 January 2027.
  planned: 3 h of python on thursday
```

To give that answer, the model asked for two tools, one after the other: first
the exam date, then a new study session. Your code ran both.

Everything runs on your own computer. The course gives you a **fake model**:
a small server that answers like a real model API, with replies recorded in
advance. No key to buy, no internet, and the same answers every time, so what
you see is what this lesson shows. In the last required task, you run the same
code on a real model: you'll need a free key of your own, or Ollama, which runs
a small model with no key (see Task 6).

This module builds on *HTTP and JSON APIs* (httpx, `json=`, keys in headers)
and *Type hints and Pydantic* (models, `model_validate_json`,
`ValidationError`). Start the module now, so your files are ready while you
read:

```bash
uv run course start llm-tool-calling
```

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt (run
  `uv run python` in the terminal to get it, and `exit()` to leave). The lines
  under it are what Python shows back. Lines starting with `...` are the rest
  of a block: press Enter on an empty `...` line to run the block.
- Commands like `uv ...` or `cp ...` with no `>>>` in front: type them in the
  **terminal**. If you see `>>>`, type `exit()` first.
- Other code blocks: Python code for a file.

## What tool calling is

A **tool** is a function in your program that the model may ask for. Here's
one whole round, for the question "When is my git exam?":

1. Your code sends the question to the model API **and** a description of each
   tool: its name, what it does, and which arguments it takes.
2. The model doesn't answer yet. It replies with a **tool call**: "please run
   `get_exam_date` with `course` set to `git`".
3. Your code runs `get_exam_date("git")`. It gives back the date.
4. Your code sends the conversation again, with the model's tool call and the
   **result** added at the end.
5. Now the model knows the date, and it answers: "Your git exam is on Monday 11
   January 2027." Or it asks for another tool, and you go back to step 3.

![The old storyteller stays in his chair, having set out a brass dish with two tiles instead of an answer, one the same teal as the ribbon on a spyglass, while at the tower's open doorway a small explorer raises that spyglass from their own tool cart to a star he cannot see: the model only asks for a tool, by name and with arguments, and your code runs it and brings the result back.](images/the-storyteller-asks.webp)

The model never runs anything itself: it only **asks**. Your code decides
whether to do what it asks, runs the function, and reports back. That's what
makes tools safe enough to use, as long as your code checks what it's asked
(see *Safety: allowlist and validate*).

You'll also see the older name **function calling**: it's the same idea.

## Start the fake model

The fake model needs a terminal of its own, because it keeps running, waiting
for requests, until you stop it.

1. Open a **second terminal**: click the `+` in the terminal panel.
2. In it, in the course folder, run:

   ```bash
   uv run course fake-llm llm-tool-calling
   ```

   You'll see:

   ```
   Fake model server for llm-tool-calling, with course-model
     OpenAI-compatible base URL: http://127.0.0.1:8100/v1
     Anthropic-style messages:   http://127.0.0.1:8100/v1/messages
     Any key that isn't empty works, for example course-test-key. It never calls a real model.
   Ready: http://127.0.0.1:8100/v1  (press Ctrl+C to stop it)
   ```

3. Leave it running, and go back to your **first** terminal for everything
   else.

It speaks the same language as OpenAI's **Chat Completions** API, which most
providers copy (they call it "OpenAI-compatible"). It knows the questions in
this lesson and in your project, and answers each one the way a real model
would. Any other question gets a friendly hello. For each request it prints a
line, like `POST /v1/chat/completions -> 200  (rule 'git-exam')`: the rule is
the recorded reply it chose.

To stop it, click in its terminal and press **Ctrl+C**.

If it says `Port 8100 is already in use`, a fake model is already running in
another terminal, maybe one you started for an earlier module. The message
says which module it serves, and so does the first line in that terminal:

- **`llm-tool-calling`**: it's this module's. Use that one.
- **Another module** (like `llm-structured-output`): its recorded replies are
  for that module, so this lesson's examples would get the wrong answers. Click
  in its terminal, press **Ctrl+C**, and run the command above again.
- If you can't find it, run this one on another port:
  `uv run course fake-llm llm-tool-calling --port 8101`. Then use `8101` in
  place of `8100` everywhere: in `LLM_BASE_URL` in
  `work/llm-tool-calling/.env`, and in the `client = ...` line in *Sending
  tools with a request*.

## Your .env file

Your program reads three settings: where the model API is, your key, and which
model to ask. They live in a file called `.env`, not in your code, so the same
code can talk to the fake model now and a real one later. Your module folder
gets its own `.env`, for the fake model. The starter has an example. Copy it,
in the course folder:

```bash
cp work/llm-tool-calling/.env.example work/llm-tool-calling/.env
```

```
LLM_BASE_URL=http://127.0.0.1:8100/v1
LLM_API_KEY=course-test-key
LLM_MODEL=course-model
```

`course-test-key` only works with the fake model, so it's no secret. A real key
is, and it goes in a `.env` file too. So a `.env` file must **never** be
committed. The `.gitignore` at the top of the course folder says so: it has a
line `.env`, which covers a `.env` in any folder, and Git leaves out every file
a `.gitignore` lists. Check that Git ignores yours:

```bash
git check-ignore -v work/llm-tool-calling/.env
```

```
.gitignore:21:.env	work/llm-tool-calling/.env
```

The line names the rule that ignores the file. If the command prints nothing,
Git would commit your `.env`: put a line `.env` back in the `.gitignore` at the
top of the course folder. The checks fail if Git tracks a `.env` file, and if
a file in `work/llm-tool-calling/` looks like it holds a real key. Keep keys
out of every other file you commit too.

In Task 6 you'll put a real model's settings in a second `.env`, at the top of
the course folder. Your code reads the one in `work/llm-tool-calling/` first,
and a setting it already has is never replaced, so trying your code keeps
using the fake model.

The starter's `connect()` function reads `.env` (with `load_dotenv`, from the
`python-dotenv` package) and gives back a client and the model's name. It's
already written for you, and so is `chat()`, which sends one request. You'll
see both in *Try your function*.

## Defining a tool

The model can't read your Python code. You describe each tool to it in a
dictionary, the tool's **definition**. Here's the definition of
`get_exam_date(course)`:

```python
EXAM_DATE_TOOL = {
    "type": "function",
    "function": {
        "name": "get_exam_date",
        "description": "Look up the date of the exam for one course.",
        "parameters": {
            "type": "object",
            "properties": {
                "course": {"type": "string", "description": "The course, like git or python"},
            },
            "required": ["course"],
            "additionalProperties": False,
        },
    },
}
```

- `"type": "function"`: a tool your own code runs. (There are other kinds,
  like a provider's built-in web search, but this course doesn't use them.)
- `"function"` holds the rest:
  - `"name"`: the name the model will ask for. Use your Python function's
    name, so your code can find it. Letters, digits, `_` and `-` only, at most
    64 characters.
  - `"description"`: what the tool does, in a sentence. The model reads it to
    decide **when** to use the tool, so make it clear.
  - `"parameters"`: the arguments the tool takes, described with JSON Schema
    (next section).

If you read OpenAI's own guides, you'll see a flatter shape, with `"name"`
next to `"type"`. That's for OpenAI's other API, called Responses. Chat
Completions, the API this course uses and most providers copy, puts the name,
description and parameters **inside** `"function"`, as above.

### JSON Schema for the parameters

**JSON Schema** is a standard way to describe what a piece of JSON must look
like. The model's arguments always arrive as one JSON object, so the schema
always starts with `"type": "object"`. Then:

- `"properties"`: one entry for each argument, with its type. The names must be
  the Python function's parameter names.
- `"required"`: the arguments the model must always send.
- `"additionalProperties": False`: no other arguments.

The types have JSON's names, not Python's:

| JSON Schema | Python | Example |
|---|---|---|
| `"string"` | `str` | `"git"` |
| `"integer"` | `int` | `3` |
| `"number"` | `float` (or `int`) | `1.5` |
| `"boolean"` | `bool` | `true` |
| `"array"` | `list` | `["git", "sql"]` |
| `"object"` | `dict` | `{"course": "git"}` |

Two more keys help the model get it right. `"description"` on a property
explains it. `"enum"` lists the only values allowed:

```python
"day": {"type": "string", "enum": ["monday", "tuesday", "wednesday", "thursday",
                                   "friday", "saturday", "sunday"]},
```

Notice `False`, with a capital F: the definition is a Python dictionary.
When you send it with `json=`, httpx turns it into JSON for you, and `False`
becomes JSON's `false` (and `None` becomes `null`).

**Strict mode.** OpenAI also takes `"strict": True` inside `"function"`. With
it, the model's arguments always match your schema. It's off unless you ask for
it, and it has rules: `"additionalProperties": False` on every object, and
every property listed in `"required"`. Not every provider supports it. Even
with it, your code checks the arguments (see *When a tool call fails*).

## Sending tools with a request

Try a whole round by hand. With the fake model running in your second terminal,
start the Python prompt in your first: `uv run python`. These examples build on
each other, so type them at **one** prompt, in order.

**Lost your session?** If you leave the prompt by mistake, what you typed is
gone. Start `uv run python` again and paste the first block below (the
imports, the client and the tool). Then type again from the `messages = ...`
line in this section: the examples up to *Answer every call, or get a 400*
follow on from it. *Several tool calls in one turn* only needs the first
block.

First a client, like the one `connect()` makes, and the tool's definition
(paste the whole `EXAM_DATE_TOOL = {...}` block from *Defining a tool*):

```python
>>> import json
>>> import httpx
>>> client = httpx.Client(base_url="http://127.0.0.1:8100/v1", headers={"Authorization": "Bearer course-test-key"})
>>> EXAM_DATE_TOOL = {
...     "type": "function",
...     "function": {
...         "name": "get_exam_date",
...         "description": "Look up the date of the exam for one course.",
...         "parameters": {
...             "type": "object",
...             "properties": {
...                 "course": {"type": "string", "description": "The course, like git or python"},
...             },
...             "required": ["course"],
...             "additionalProperties": False,
...         },
...     },
... }
```

Now ask, and send the tool along, in a list called `"tools"`:

```python
>>> messages = [{"role": "user", "content": "When is my git exam?"}]
>>> body = {"model": "course-model", "messages": messages, "tools": [EXAM_DATE_TOOL]}
>>> choice = client.post("/chat/completions", json=body).json()["choices"][0]
>>> choice["finish_reason"]
'tool_calls'
```

`finish_reason` says why the model stopped writing. Usually it's `'stop'`: it
finished its answer. `'tool_calls'` means it stopped to ask for tools. Look at
its message:

```python
>>> message = choice["message"]
>>> message["content"] is None
True
>>> message["tool_calls"]
[{'id': 'call_git_exam', 'type': 'function', 'function': {'name': 'get_exam_date', 'arguments': '{"course": "git"}'}}]
```

There's no text (`content` is `None`). Instead, `tool_calls` is a **list** of
calls (often just one). Each call has:

- `"id"`: a name for this one call, made up by the model API. Your answer
  must quote it. Real ids look like `call_` followed by random letters.
- `"function"`: which tool (`"name"`), and the arguments (`"arguments"`).

Look closely at the arguments: `'{"course": "git"}'`, in quotes. It's **JSON
text**, a string, not a dictionary. Every OpenAI-compatible provider sends it
that way.

Some providers have a native API of their own, with another shape. Anthropic's
Messages API (you wrote an adapter for it in *Your first model call*) describes
a tool with `"input_schema"` in place of `"parameters"`. The model's call is a
`tool_use` block whose `input` is already a dictionary, and your result goes
back in a `tool_result` block, with `"is_error": true` for an error. The loop
you'll write is the same: ask, run what it asks for, send the result back,
ask again. Only the shapes differ, so check the provider's docs.

## Running the tool

To run the tool, turn the arguments into a dictionary with `json.loads`, then
call the function with them:

```python
>>> call = message["tool_calls"][0]
>>> args = json.loads(call["function"]["arguments"])
>>> args
{'course': 'git'}
>>> def get_exam_date(course):
...     return {"course": course, "exam": "2027-01-11"}
...
>>> result = get_exam_date(**args)
>>> result
{'course': 'git', 'exam': '2027-01-11'}
```

(This `get_exam_date` is a stand-in. The real one is in your starter file: it
looks the course up in `EXAMS`.)

`get_exam_date(**args)` is new. Two stars in front of a dictionary, in a call,
pass each key as a keyword argument: with `args = {"course": "git"}`, it's the
same as `get_exam_date(course="git")`. That's why the schema's property names
must match the function's parameter names.

With more than one tool, your code must find the function the model named. Use
a dictionary from each name to its function:

```python
FUNCTIONS = {"get_exam_date": get_exam_date, "add_session": add_session}
```

Then `FUNCTIONS[name](**args)` runs the right one. Never turn the name into
code some other way, like `eval(name)` (which runs a string as Python code) or
`globals()[name]` (`globals()` is a dictionary of every name in your file,
`connect` and `PLAN` included): the model chose that name, and your dictionary
is the list of things it's allowed to run, your **allowlist** (see *Safety:
allowlist and validate*).

The model doesn't always write valid JSON, and it can get an argument wrong.
OpenAI's API reference says so, and tells you to check the arguments in your
code before you call your function. You'll do that in *When a tool call
fails*. For now, the fake model's calls are all good.

## Sending the result back

The model is waiting for the result. Add two messages to the conversation, in
this order:

1. **The model's own message**, exactly as it came, with its `tool_calls`.
   Without it, the API sees an answer to a question nobody asked. Append the
   dictionary you got; don't build a new one. Some providers put extra fields
   in it that they need to see again (Gemini can add a "thought signature", a
   field of its own that it wants back on the next request).
2. **A tool message** with the result: `"role": "tool"`, the call's id in
   `"tool_call_id"`, and the result in `"content"`. The content must be
   **text**, so turn the result into JSON text with `json.dumps`.

Then send the whole conversation again, with the same tools:

```python
>>> messages.append(message)
>>> messages.append({"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result)})
>>> body = {"model": "course-model", "messages": messages, "tools": [EXAM_DATE_TOOL]}
>>> choice = client.post("/chat/completions", json=body).json()["choices"][0]
>>> choice["finish_reason"], choice["message"]["content"]
('stop', 'Your git exam is on Monday 11 January 2027.')
```

That's the whole round: question, tool call, result, answer. Three things to
remember:

- **The model remembers nothing between requests.** Each request carries the
  whole conversation, so it can see its own tool call and your result.
- **Send the tools with every request,** not just the first. Some providers
  (OpenRouter, for one) say so in their docs.
- **Results are JSON text.** `json.dumps(result)` keeps every field, and the
  model reads JSON well. A dictionary as `content`, without `json.dumps`, is
  refused by real APIs.

## Answer every call, or get a 400

The API checks the conversation you send. Leave the tool message out, and see
what it says (`messages[:2]` is the question and the model's tool call, with
no answer):

```python
>>> broken = messages[:2]
>>> response = client.post("/chat/completions", json={"model": "course-model", "messages": broken, "tools": [EXAM_DATE_TOOL]})
>>> response.status_code
400
>>> print(response.json()["error"]["message"])
An assistant message with 'tool_calls' must be followed by tool messages responding to each 'tool_call_id'. The following tool_call_ids did not have response messages: call_git_exam
```

`400` means "your request is wrong" (see *Status codes* in *HTTP and JSON
APIs*), and the message says exactly what. A real provider refuses the same
mistakes. The rules:

- An assistant message with `tool_calls` must be followed, **straight away**,
  by one tool message for **each** call. Nothing in between: no user message,
  no system message.
- Each tool message's `tool_call_id` must be the id of a call in the assistant
  message just before.
- A tool message with no tool call before it is refused too.

This course adds one more rule, which the checks look for: answer the calls in
**the same order** the model made them. It keeps the conversation easy to
read, and it's how every example in the providers' docs does it.

In your project, `chat()` turns any error status into a `PlannerError` with the
status and this message in it, so you'll see it in your traceback.

## Choosing between tools

With two tools, send both, in a list. The model reads their names and
descriptions and picks the one that fits the question:

```python
TOOLS = [EXAM_DATE_TOOL, ADD_SESSION_TOOL]
```

"When is my python exam?" gets a call to `get_exam_date`. "Add 2 hours of SQL
on Friday." gets a call to `add_session`, with `course`, `day` and `hours`.
Your code doesn't choose: it runs whatever the model named, through
`FUNCTIONS`.

The model chooses well only if the descriptions are clear. Keep the list
short, too: OpenAI's guide suggests fewer than 20 tools at a time (as "a soft
suggestion"), and every definition costs tokens on every request.

## The tool loop

One question can need several tools, one after the other. "Book 3 hours of
python the day before my exam." needs the exam date **first**, and only then a
session: the model can't know which day to book until it has the date. So your
code keeps going round:

```python
for step in range(max_steps):
    message = chat(client, model, messages, TOOLS)
    if not message.get("tool_calls"):
        return message["content"]
    messages.append(message)
    # ...run the call, and append its tool message...
raise PlannerError(f"no answer after {max_steps} model calls")
```

(Read, don't type: you'll write this in Task 3.)

- Each time round, ask the model. If its message has no tool calls, it's the
  answer: return its text, and the loop is over.
- `message.get("tool_calls")` gives `None` when there's no such key, and
  `None` counts as false, so `if not ...` is true for a plain text answer.
  `message["tool_calls"]` would crash with a `KeyError` instead.
- Otherwise, append the model's message and the tool's answer, and go round
  again. The conversation grows by two messages each time.
- **A step budget.** A model can get stuck, asking for tools forever, and each
  request costs time and money. `max_steps` is the most model calls one
  question may take. When they run out, the line after the loop raises an
  error, so the caller knows there's no answer.

## Several tool calls in one turn

A model may ask for **several** tools at once, in one message, when the calls
don't depend on each other. At the same prompt (or a new one, with the first
block from *Sending tools with a request* pasted in):

```python
>>> messages = [{"role": "user", "content": "When are my git and SQL exams?"}]
>>> body = {"model": "course-model", "messages": messages, "tools": [EXAM_DATE_TOOL]}
>>> message = client.post("/chat/completions", json=body).json()["choices"][0]["message"]
>>> [(c["id"], c["function"]["arguments"]) for c in message["tool_calls"]]
[('call_x7', '{"course": "git"}'), ('call_b2', '{"course": "sql"}')]
```

Two calls in one **turn** (one model message), of the same tool. Every call
needs its own tool message, so answer them in a loop, in the order they came:

```python
messages.append(message)
for call in message["tool_calls"]:
    messages.append(run_tool(call))
```

That gives the model message, then the answer to `call_x7`, then the answer
to `call_b2`, with nothing in between. Mistakes to avoid:

- Answering only the first call: a 400, naming the ids with no answer.
- Building all the answers first, then appending the model's message after
  them: the API refuses tool messages that come before their call.
- Sorting the calls, or grouping them by tool: the answers end up in another
  order than the calls. Loop over `message["tool_calls"]` as it is.

## tool_choice and parallel_tool_calls

Two more fields in the request body change how the model uses tools. Your
project doesn't need them, but you'll meet them in real code.

**`tool_choice`** says whether the model may, or must, call a tool:

| `tool_choice` | What the model does |
|---|---|
| `"auto"` | chooses: answer with text, or call one or more tools. The default when you send tools. |
| `"none"` | doesn't call any tool, and answers with text. The default when you send no tools. |
| `"required"` | must call one or more tools. |
| `{"type": "function", "function": {"name": "get_exam_date"}}` | must call that one tool. |

```python
body = {"model": model, "messages": messages, "tools": TOOLS,
        "tool_choice": {"type": "function", "function": {"name": "get_exam_date"}}}
```

(OpenAI also has `{"type": "allowed_tools", ...}`, to let the model use only
some of the tools you sent.)

**`parallel_tool_calls`** says whether the model may make several calls in one
turn. It's `true` unless you send `"parallel_tool_calls": False`. With
`False`, each model message has at most one tool call. Your loop should still
answer every call it gets: that works either way.

Providers support these fields in different ways. Ollama's OpenAI-compatible
API, for example, lists `tool_choice` as not supported. The fake model ignores
both: it replays its recorded replies.

## When a tool call fails

The model makes mistakes, and so do tools. Four things can go wrong with one
call:

1. **The arguments aren't JSON at all**, like `'{"course": "git", "day":
   "sunday", "hours": 2'` (cut off: no closing `}`).
2. **The arguments are JSON, but wrong**, like `"hours": "lots"`, or a day
   that isn't a day.
3. **The tool raises an error**, like `get_exam_date("chemistry")` for a course
   you don't have.
4. **The tool doesn't exist**: the model asks for `get_weather`, which you
   never had.

Cut-off arguments, like the first, often mean the reply ran out of room: its
`finish_reason` is `'length'`, because it hit the token limit (see *Replies cut
off by the token limit* in *Structured output*). While you build, it helps to
print each call's name, its arguments and your result, so you can see which
of the four it was.

Your program must not crash: the model made the mistake, and it can fix it if
it hears about it. And the call can't go unanswered either (that's a 400).
So answer the call with an **error result**: a normal tool message whose
content says what went wrong:

```python
{"role": "tool", "tool_call_id": call["id"],
 "content": json.dumps({"error": "no course called 'chemistry': the courses are git, python, sql"})}
```

The model reads it like any result. Usually it fixes its call and tries again,
or tells the user what went wrong. A tool message has no special "this is an
error" field, so this course writes every error result the same way:
`{"error": "..."}` as JSON text, with a message that says what to fix.

### Bad arguments

To check the arguments, describe them with a Pydantic model (see *Type hints and
Pydantic*), one model per tool. `model_validate_json` reads the JSON text and
checks it in one step, and it raises `ValidationError` for **both** kinds of
bad arguments: text that isn't JSON, and JSON with wrong values. At the
prompt:

```python
>>> from typing import Literal
>>> from pydantic import BaseModel, ValidationError
>>> class AddSessionArgs(BaseModel):
...     course: str
...     day: Literal["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
...     hours: int
...
>>> args = AddSessionArgs.model_validate_json('{"course": "sql", "day": "saturday", "hours": 2}')
>>> args
AddSessionArgs(course='sql', day='saturday', hours=2)
>>> args.model_dump()
{'course': 'sql', 'day': 'saturday', 'hours': 2}
>>> try:
...     AddSessionArgs.model_validate_json('{"course": "sql", "day": "saturday", "hours": "lots"}')
... except ValidationError as err:
...     print(err.errors(include_url=False)[0]["msg"])
...
Input should be a valid integer, unable to parse string as an integer
```

`args.model_dump()` turns the checked arguments back into a dictionary, ready
for `**`. A dictionary from each tool's name to its model lets your code find
the right one:

```python
ARGS = {"get_exam_date": ExamDateArgs, "add_session": AddSessionArgs}
```

Your starter has a helper, `describe(err)`, that turns a `ValidationError` into
one short line for an error result, like
`hours: Input should be a valid integer, unable to parse string as an integer`.
It uses `err.errors(include_url=False)`, as *Reading a ValidationError* did.

The model's schema and your Pydantic model describe the same arguments, so
keep them in step: when you change one, change the other.

### A tool that raises

The starter's tools raise `ToolError` when they can't do what they're asked,
like `get_exam_date("chemistry")`. That's a problem the model can fix, so it
goes back as an error result. A tool that doesn't exist is the same kind of
problem: raise a `ToolError` for it yourself.

Put the whole call in one `try`, and turn each error you expect into an error
result:

```python
name = call["function"]["name"]
try:
    if name not in FUNCTIONS:
        raise ToolError(f"there is no tool called {name!r}")
    args = ARGS[name].model_validate_json(call["function"]["arguments"])
    result = FUNCTIONS[name](**args.model_dump())
except ValidationError as err:
    result = {"error": f"bad arguments for {name}: {describe(err)}"}
except ToolError as err:
    result = {"error": str(err)}
```

(Read, don't type yet: this is the heart of Task 5.) After it, `result` is
either the tool's result or an error result, and both go back the same way:
`json.dumps(result)` in a tool message.

Catch only these two. A `TypeError` from a typo in your own code is a **bug**:
let it crash, loudly, so you find it (see *Catch only the errors you expect* in
*Errors and exceptions*). Some programs do catch everything a tool raises, log
the details, and send the model a short "the tool failed". That keeps a long
conversation alive, at the cost of hiding bugs. In this project, bugs crash.

### Stop after N failures in a row

A model that keeps getting a call wrong will keep trying, and every try is
another request that costs time and money. So count the failures **in a row**:

- Each tool call that fails adds 1 to the count.
- Each tool call that works sets it back to 0.
- After answering a turn's calls, if the count has reached `max_failures`,
  stop: raise `PlannerError`, without asking the model again.

"In a row" matters. Fail, fail, success, fail, fail is four failures, but the
model recovered in the middle, so it's still making progress: never more than 2
in a row. Only a model that fails `max_failures` times **in a row** is stuck.

How does your loop know a call failed? Its tool message's content is JSON text,
and an error result has an `"error"` key. That works because this course
writes every error result that way (see *When a tool call fails*): it's a
convention of this project, not a rule of the API. So the test is:

```python
if "error" in json.loads(reply["content"]):
```

## Safety: allowlist and validate

The model's tool calls are **requests**, not orders, and they don't always
come from the person using your program. Text the model reads, like a web page,
an email or a tool's result, can steer it into calling tools nobody asked for.
(That's called **prompt injection**. A later module goes into it in depth.)
So your code checks every call before it runs it:

- **Allowlist the tools.** Run only the tools you offered in **this** request,
  looked up in your own dictionary. A model sometimes calls a tool you didn't
  offer: one from earlier in the conversation, or one it made up. Refuse it
  with an error result. And never turn a name into code with `eval`,
  `globals()` or `getattr`. In Task 5, `FUNCTIONS` is the allowlist: every
  request offers both tools, so a name that isn't in it gets an error result.
  In Task 7, some requests offer fewer tools, so `ask` also checks each name
  against the tools that request offered.
- **Validate the arguments**: not just their types, their values too. A day
  must be a day, and nobody studies 12 hours in one day. With Pydantic:
  `hours: int = Field(gt=0, le=8)`, more than 0 and at most 8. A refused call
  never runs.

Tools that **change** things deserve the most care: adding, deleting, sending,
paying. A tool that only reads is safer to offer, so offer only the tools a
request needs. For a tool that does something hard to undo, like sending an
email or paying, real programs also ask the person first: they show what the
model wants to do, and run it only after a yes. In optional Task 7 you'll add
a read-only mode that offers only `get_exam_date`, and refuses anything else.

## Real models and their tools

The checks only ever use the fake model, but your planner works with any
provider that has an OpenAI-compatible API and supports tools. Only the three
settings change, never your code:

| Provider | `LLM_BASE_URL` | A model that supports tools |
|---|---|---|
| Google Gemini (free key) | `https://generativelanguage.googleapis.com/v1beta/openai/` | `gemini-3.5-flash-lite` |
| OpenRouter (free models end in `:free`) | `https://openrouter.ai/api/v1` | `google/gemma-4-31b-it:free` |
| Ollama, on the machine your code runs on | `http://localhost:11434/v1` | `llama3.2:3b` |

`LLM_MODEL` is the model's name, exactly as the provider's model list writes
it. Not every model supports tools: a model without them ignores your `tools`,
or the provider answers 400 or 404. OpenRouter's free models change often: its
[models page, filtered for free models with tools](https://openrouter.ai/models?supported_parameters=tools&max_price=0)
shows today's. Ollama marks the models that can use tools with a **tools**
label. Model names change over time: if you get a 404, ask the provider for
its list, `GET` on `/models` under your `LLM_BASE_URL` with your key, and copy
a name from it.

A real model words its answers differently from the fake, and differently
each time, and it may choose other tools. That's normal, and it's why the
course grades your code with recorded replies. Task 6 walks you through a run.

A real key is a secret: it stays in `.env`, which Git ignores. Never paste it
into `planner.py`, a commit, or a chat. If a key ever gets committed, delete it
from the file and commit, and treat the key as leaked even if you never pushed:
the old commit still holds it, in your Git history. Delete it on the
provider's website, and make a new one.

## Functions

The rules from *Your first Python functions* still hold. Three things to know
for this module:

- **Keep the `def` lines as the starter has them.** `ask(client, model,
  question, max_steps=MAX_STEPS, max_failures=MAX_FAILURES)` has two
  parameters with **defaults**: `ask(client, model, "Hi")` uses `MAX_STEPS`
  and `MAX_FAILURES`, and the checks pass other values, like
  `ask(client, model, "Hi", max_steps=3)`. Use the parameters in your code, not
  the constants.
- **`**args` in a call** passes a dictionary's keys as keyword arguments (see
  *Running the tool*).
- **`return` gives a value back**; `print()` only shows it. `ask` returns the
  model's answer as text, and `run_tool` returns the tool message, a
  dictionary.

## Try your function

Before you ask the course to check your work, try your code yourself. Make
sure the fake model is running in your second terminal, and that you've made
your `.env` (see *Your .env file*). Then, in your first terminal:

```bash
uv run python work/llm-tool-calling/planner.py "When is my git exam?"
```

```
Your git exam is on Monday 11 January 2027.
```

To try a function on its own, open the prompt with your file loaded:

```bash
uv run python -i work/llm-tool-calling/planner.py
```

`-i` means "run the file, then stay at the `>>>` prompt". Your functions and
everything the starter gives you are ready to use. Get a client and the model's
name first. **Paste this line every time you restart** `python -i`:

```python
client, model = connect()
```

Then call your functions:

```python
>>> ask(client, model, "When is my git exam?")
'Your git exam is on Monday 11 January 2027.'
>>> PLAN
[]
>>> exit()
```

The prompt loads your file **once**, when it starts. After you edit and save
`planner.py`, type `exit()`, run the same command again (the Up arrow key
brings it back), and paste the `connect()` line again.

Don't leave test lines like `print(ask(...))` at the bottom of `planner.py`.
The checks load your whole file, and a stray line runs as soon as it loads.

## Reading an error

Read a traceback from the bottom up: the last line says **what** went wrong,
the `File` lines above it say **where**. These are the ones you'll meet:

| Last line | What it usually means |
|---|---|
| `httpx.ConnectError: [Errno 111] Connection refused` | Nothing is listening there. Is the fake model running in your second terminal? (The `Errno` number varies: 61 on a Mac.) |
| `PlannerError: the model API answered 502: ... couldn't reach localhost:11434: [Errno 111] Connection refused` | In Task 6, with Ollama: Ollama isn't running on the machine your code runs on. Start it (`ollama serve` in another terminal), and in a Codespace, install it there (see Task 6). |
| An answer about another module, like `I'm the course's fake model. I only know the sample emails in work/llm-structured-output/...` | The fake model on port 8100 is another module's. Stop it and start this one (see *Start the fake model*). |
| `PlannerError: LLM_BASE_URL, LLM_API_KEY, LLM_MODEL isn't set...` | There's no `.env` in `work/llm-tool-calling/`: copy `.env.example` to `.env`. |
| `PlannerError: the model API answered 401: ...` | No key, or a wrong one: check `LLM_API_KEY` in `.env`. |
| `PlannerError: the model API answered 429: ...` | A real model's free tier allows only so many requests a minute. Wait a minute, then try again. |
| `PlannerError: the model API answered 400: ... did not have response messages: call_...` | A tool call has no answer. Append a tool message for every call, straight after the model's message. |
| `PlannerError: the model API answered 400: ... must be a response to a preceding message with 'tool_calls'` | A tool message with no call before it: append the model's message first, and use `call["id"]` as the `tool_call_id`. |
| `TypeError: ... argument after ** must be a mapping, not str` | `**` needs a dictionary (a "mapping"), and the arguments are JSON text: `json.loads(...)` them first. |
| `KeyError: 'tool_calls'` | The model answered with text: check `message.get("tool_calls")` first. In the walkthrough, where the fake should ask for a tool, it means the fake on port 8100 is another module's (see *Start the fake model*). |
| `TypeError: list indices must be integers or slices, not str` | `message["tool_calls"]` is a list: take one call, or loop over them. |
| `ToolError: no course called 'chemistry'...` | A tool failed, and your code let it crash. Catch it and send an error result (Task 5). |
| `pydantic_core._pydantic_core.ValidationError: ...` | Bad arguments, not caught. Catch `ValidationError` and send an error result (Task 5). |

## Your project

You'll build the **study-planner assistant** in
`work/llm-tool-calling/planner.py`. The starter file already has:

- `EXAMS` (the exam date of each course), `DAYS` and `PLAN` (the study
  sessions added so far, a list).
- Two errors: `ToolError` (a tool can't do what it's asked) and `PlannerError`
  (the assistant gives up, or the model API says no).
- `connect()`, `chat(client, model, messages, tools)` (it sends one request and
  gives back the model's message, or raises `PlannerError` for an error status)
  and `describe(err)`.
- The two tools, ready to run: `get_exam_date(course)` and
  `add_session(course, day, hours)`. They're plain Python functions.

You write the rest: the tools' definitions, `run_tool` and `ask`. When you're
done:

```python
>>> ask(client, model, "When are my git and SQL exams?")
'Your git exam is on Monday 11 January, and your SQL exam is on Wednesday 20 January 2027.'
>>> ask(client, model, "When is my biology exam?")
Traceback (most recent call last):
  ...
PlannerError: gave up after 3 failed tool calls in a row
```

**Before you start: the last required task needs a real model.** Tasks 1 to 5
run on the fake model, but Task 6 runs your planner on a real one, and the
module isn't complete without it. For that you need either a free API key
(Google Gemini or OpenRouter: a sign-up in the browser, no card) or Ollama,
which runs a small model on the machine your code runs on, with no key (a
download of about 2 GB). Task 6 walks you through both.

You started the module at the top of this lesson. (If not, run
`uv run course start llm-tool-calling` now.)

**First, the quiz.** Answer the questions in `work/llm-tool-calling/quiz.yaml`,
then check it:

```bash
uv run course check llm-tool-calling
```

The project is only graded once the quiz passes. Wrong answers come with a link
to the section to re-read.

**How every task works.** Open `work/llm-tool-calling/planner.py`. Each piece
you write is marked: `None` to replace, or a function with
`raise NotImplementedError` ("not written yet") inside. Keep the `def` lines as
they are. After each task, **save** the file, **try** your code with the fake
model running (see *Try your function*), then **check**:

```bash
uv run course check llm-tool-calling
```

The checks don't use your fake model or your `.env`: they start their own fake
model and give your functions a client for it. Each task gets a ✓ when its
checks pass. The checker points at the next unfinished task and explains what's
wrong.

### Task 1: Answer with one tool

`ask(client, model, question)` sends the question with one tool,
`get_exam_date`, runs the tool when the model asks for it, sends the result
back, and returns the model's answer:

```python
>>> ask(client, model, "When is my git exam?")
'Your git exam is on Monday 11 January 2027.'
>>> ask(client, model, "Hello!")
"Hi! I'm your study planner. Ask me when an exam is, or to add a study session."
```

1. Replace `EXAM_DATE_TOOL = None` with the definition from *Defining a
   tool*. It starts at the left edge.
2. In `ask`, replace `raise NotImplementedError` with the conversation so far,
   a system message and the question:

   ```python
   messages = [
       {"role": "system", "content": SYSTEM},
       {"role": "user", "content": question},
   ]
   ```

3. Ask the model, with the tool: `message = chat(client, model, messages, [EXAM_DATE_TOOL])`.
4. If it answered with text, give that back:
   `if not message.get("tool_calls"):` then, indented,
   `return message["content"]`. ("Hello!" ends here.)
5. Otherwise, take the call and run it (see *Running the tool*):
   `call = message["tool_calls"][0]`,
   `args = json.loads(call["function"]["arguments"])` and
   `result = get_exam_date(**args)`.
6. Send it back (see *Sending the result back*): `messages.append(message)`,
   then
   `messages.append({"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result)})`.
7. Ask again, `message = chat(client, model, messages, [EXAM_DATE_TOOL])`,
   and `return message["content"]`.
8. Make your `.env` and check Git ignores it (see *Your .env file*), if you
   haven't yet. Try both examples above, then check.

Commit and push your work so far. The first time, `git status` lists only the
new folder, `work/llm-tool-calling/`. To see the files in it, run
`git status -uall` (`-u` for untracked, `all` for every file): it should list
`planner.py`, `quiz.yaml` and `.env.example`, but **not** `.env`:

```bash
git status -uall
git add work/llm-tool-calling
git commit -m "llm-tool-calling: answer with one tool"
git push
```

### Task 2: Let the model pick between two tools

Now the model gets both tools, and the one it picks is the one your code runs.
`PLAN` starts empty each time you start `python -i`, so this is what a fresh
start shows:

```python
>>> ask(client, model, "Add 2 hours of SQL on Friday.")
'Done: 2 hours of SQL on Friday.'
>>> PLAN
[{'course': 'sql', 'day': 'friday', 'hours': 2}]
```

1. Replace `ADD_SESSION_TOOL = None` with the definition of `add_session`. Copy
   `EXAM_DATE_TOOL` and change it: the name `"add_session"`, a description
   like `"Add a study session to the plan."`, and three properties:
   `"course"` (`"string"`), `"day"` (`"string"`, with `"enum": DAYS`, the list at
   the top of the file) and `"hours"` (`"integer"`, with a description like
   `"How many hours, from 1 to 8"`). All three are `"required"` (see *JSON
   Schema for the parameters*).
2. `TOOLS = [EXAM_DATE_TOOL, ADD_SESSION_TOOL]`, and
   `FUNCTIONS = {"get_exam_date": get_exam_date, "add_session": add_session}`:
   the functions themselves, no quotes and no brackets (see *Running the tool*).
3. Write `run_tool(call)`. It takes the name,
   `name = call["function"]["name"]`, and the arguments,
   `args = json.loads(call["function"]["arguments"])`, runs the tool,
   `result = FUNCTIONS[name](**args)`, and returns the tool message:
   `return {"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result)}`.
4. In `ask`, send `TOOLS` instead of `[EXAM_DATE_TOOL]`, in both `chat(...)`
   lines. And replace the lines from `call = ...` to the tool message with:
   `messages.append(message)`, then
   `messages.append(run_tool(message["tool_calls"][0]))`.
5. Try "When is my python exam?" and the example above, then check.

### Task 3: Loop until the model answers

One question, several tools, one after the other (see *The tool loop*):

```python
>>> ask(client, model, "Book 3 hours of python the day before my exam.")
'Booked: 3 hours of python on Thursday, the day before your exam on Friday 15 January 2027.'
>>> ask(client, model, "Check my git exam date again and again.", max_steps=3)
Traceback (most recent call last):
  ...
PlannerError: no answer after 3 model calls
```

In the second example, the model asks for a tool every time, and never answers:
`ask` gives up after 3 model calls.

1. Keep the two `messages` lines at the top of `ask`. Replace everything after
   them with a loop: `for step in range(max_steps):`.
2. Inside the loop: `message = chat(client, model, messages, TOOLS)`. If it
   has no tool calls, `return message["content"]`.
3. Otherwise, still inside the loop: `messages.append(message)`, then
   `messages.append(run_tool(message["tool_calls"][0]))`. (For now the model
   asks for one tool at a time. Task 4 handles several.)
4. After the loop, lined up with `for`:
   `raise PlannerError(f"no answer after {max_steps} model calls")`.
   Use the parameter `max_steps`, not `MAX_STEPS`: the checks pass their own.
5. Try both examples, and watch the fake model's terminal: three requests for
   the first, and three for the second. Then check.

### Task 4: Answer several tool calls in one turn

First, see the problem. Try this before you change anything:

```python
>>> ask(client, model, "When are my git and SQL exams?")
Traceback (most recent call last):
  ...
PlannerError: the model API answered 400: {"error": {"message": "An assistant message with 'tool_calls' must be followed by tool messages responding to each 'tool_call_id'. The following tool_call_ids did not have response messages: call_b2", "type": "invalid_request_error", "param": "messages", "code": null}}
```

The model asked for two exam dates in one turn, and your code answered only the
first (see *Several tool calls in one turn*). Fix it:

1. In `ask`, replace `messages.append(run_tool(message["tool_calls"][0]))`
   with a loop over every call, in order:

   ```python
   for call in message["tool_calls"]:
       messages.append(run_tool(call))
   ```

   It goes after `messages.append(message)`, inside the `for step` loop.
2. Try the example again:

   ```python
   >>> ask(client, model, "When are my git and SQL exams?")
   'Your git exam is on Monday 11 January, and your SQL exam is on Wednesday 20 January 2027.'
   ```

3. Try one with three calls, of both tools:
   `ask(client, model, "Add 1 hour of git on Monday and 2 hours of SQL on Tuesday, then tell me when my SQL exam is.")`,
   and look at `PLAN`. Then check.

### Task 5: Send failures back as error results

Bad calls get error results, and the model fixes them (see *When a tool call
fails*):

```python
>>> ask(client, model, "When is my chemistry exam?")
'You have no chemistry exam: your courses are git, python and SQL.'
>>> ask(client, model, "Add lots of SQL on Saturday.")
'I added 2 hours of SQL on Saturday.'
>>> ask(client, model, "When is my biology exam?")
Traceback (most recent call last):
  ...
PlannerError: gave up after 3 failed tool calls in a row
```

For "lots of SQL", the model first sends `"hours": "lots"`, hears why that's
wrong, and tries again with `2`. For biology, it never gets it right.

1. Under `# Task 5:`, at the left edge, write two Pydantic models, one per
   tool: `class ExamDateArgs(BaseModel):` with `course: str`, and
   `class AddSessionArgs(BaseModel):` with `course: str`, `day` as a `Literal`
   of the seven days (as in *Bad arguments*), and `hours: int`. Then
   `ARGS = {"get_exam_date": ExamDateArgs, "add_session": AddSessionArgs}`.
2. In `run_tool`, keep `name = ...` first. Replace the `args = ...` and
   `result = ...` lines with the `try` from *A tool that raises*: check the
   name, validate the arguments with `ARGS[name]`, run the tool with
   `**args.model_dump()`, and turn a `ValidationError` or a `ToolError` into an
   error result. The `return` line stays as it is, after the `try`.
3. In `ask`, count the failures in a row (see *Stop after N failures in a
   row*). Before the `for step` loop: `failures = 0`. In the `for call` loop,
   keep the answer in a variable, `reply = run_tool(call)`, append it, then:
   `if "error" in json.loads(reply["content"]):` add 1 to `failures`,
   `else:` set it back to `0`.
4. After the `for call` loop, still inside the `for step` loop: if
   `failures >= max_failures`,
   `raise PlannerError(f"gave up after {failures} failed tool calls in a row")`.
   Use the parameter `max_failures`: the checks pass their own.
5. Try the three examples above, plus "Book 2 hours of git on Sunday." (its
   first arguments aren't valid JSON) and "Will it be sunny on Sunday?" (a tool
   that doesn't exist). Then check.

Your planner is done. Commit and push it:

```bash
git add work/llm-tool-calling
git commit -m "llm-tool-calling: the study planner"
git push
```

### Task 6: Run it on a real model

The last required task. So far your planner has only met the fake model, which
answers from a script. Now run it on a real one, with a free key of your own.
Your code doesn't change: only the settings do.

The checks can't call a real model (they have no key, and a real model's
answers change every run), so this task is checked through a **record**.
`uv run course live llm-tool-calling` runs your planner on your real model,
through a small recorder on your computer, and writes
`work/llm-tool-calling/live_run.json`. For each request it records the status,
the model, the finish reason, the tokens used, and the first 300 characters of
the reply. It never records your key, or the messages you sent.

1. **Get a free key.** Pick one:
   - **Google Gemini** (the default): go to
     [aistudio.google.com/apikey](https://aistudio.google.com/apikey), sign in
     with a Google account, and click **Create API key**. The free tier needs no
     card.
   - **OpenRouter**: sign up at [openrouter.ai](https://openrouter.ai), and make
     a key on the **Keys** page of your account settings. Use a free model that
     supports tools (see *Real models and their tools*).

   No key, or don't want one? Use Ollama: see the end of this task.
2. **Fill in `.env` at the top of the course folder**, next to
   `pyproject.toml` (not the one in `work/llm-tool-calling/`: that one stays on
   the fake model). Make it by copying the example, and check that Git ignores
   it **before** your key goes in. In the course folder:

   ```bash
   cp work/llm-tool-calling/.env.example .env
   git check-ignore -v .env
   ```

   ```
   .gitignore:21:.env	.env
   ```

   If it prints nothing, put the line `.env` back in the `.gitignore` at the
   top of the course folder, and run it again. The checks fail if Git tracks
   any `.env` file.

   Now open the new `.env` in the editor and replace its three lines with your
   provider's, with your own key in place of `paste-your-key-here`. For
   Gemini:

   ```
   LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
   LLM_API_KEY=paste-your-key-here
   LLM_MODEL=gemini-3.5-flash-lite
   ```

   For OpenRouter, `LLM_BASE_URL=https://openrouter.ai/api/v1` and a free model
   with tools as `LLM_MODEL`.
3. **Run it**, in the course folder:

   ```bash
   uv run course live llm-tool-calling
   ```

   It runs the question from the top of this lesson on your real model,
   `uv run python work/llm-tool-calling/planner.py "Book 3 hours of python the day before my exam."`,
   shows what your planner printed, then a summary: how many requests, which
   model, how many tokens.
4. **Compare it with the fake.** With the fake model running, ask the same
   question: `uv run python work/llm-tool-calling/planner.py "Book 3 hours of python the day before my exam."`.
   Then open `work/llm-tool-calling/live_run.json` and read it with *What to
   notice* below.
5. **Commit the record**, check, and push:

   ```bash
   git add work/llm-tool-calling/live_run.json
   git commit -m "llm-tool-calling: run on a real model"
   uv run course check llm-tool-calling
   git push
   ```

   The check wants at least two answered requests (`"status": 200` in the
   record), one reply in which the model asked for a tool, and an answered
   request after that one, so the model got the tool's result. If the model
   never asked, run it again, or try another model: some small ones ignore
   tools.

   If your planner stops with `PlannerError` (the model kept making bad calls,
   or ran out of steps), `course live` says your program exited with an error.
   That's your stop rules working, not a bug in your code, and the record is
   still saved. Open `live_run.json`: if it has what the check wants, commit
   it. If not, run it again.

If the run stops with 429, the free tier's limit on requests per minute was
hit: wait a minute and run it again. 401 or 403 means the key is wrong. Any
other status: read the message the provider sent, which the run prints.

**What to notice**

- **The model chooses the tools itself.** Nobody told it to call
  `get_exam_date` first: it read your descriptions and the question, and
  decided. In `live_run.json`, a reply that asked for a tool has
  `"finish_reason": "tool_calls"` (some providers say `"stop"` even then), and
  its `reply_preview` shows the call, like `get_exam_date({"course": "python"})`.
- **It's sometimes wrong.** A real model may call the wrong tool, skip one, or
  get the day before 15 January wrong: `get_exam_date` gives only a date, and
  the model works out the weekday itself. Your error results let it correct
  some mistakes. A better tool would give back the weekday too (but leave the
  starter's tools as they are: the checks expect their results). Small models
  slip most: a 3B model on Ollama may skip a tool, or call one with the wrong
  arguments. That's part of what this task shows, not a bug in your code.
- **The loop needs its stop rule.** A real model can keep calling tools, or
  keep making the same bad call. `max_steps` and `max_failures` are what stop
  it. Run it twice: the number of requests can change.
- **Tools cost tokens.** Look at `usage`: your tool definitions are sent, and
  counted, with every request, so each step of the loop costs more than the
  last, as the conversation grows.
- **Rate limits are real.** Free tiers allow only so many requests a minute,
  and a loop makes several for one question.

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
4. Run `uv run course live llm-tool-calling`, and carry on from step 4 above.
   A 3B model calls tools less reliably than a hosted one: if it never asks
   for a tool, run it again. If the run says it `couldn't reach
   localhost:11434` (`Connection refused`), Ollama isn't running on this
   machine: go back to step 1.

### Task 7: Refuse unsafe tool calls

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

Give the planner a **read-only** mode, for someone who may look at your plan
but not change it. In it, only `get_exam_date` is offered, and any other call
is refused, even if the model asks for it anyway. And `add_session` refuses
silly hours, in any mode (see *Safety: allowlist and validate*):

```python
>>> ask(client, model, "Squeeze in 2 hours of python on Wednesday.", read_only=True)
"I couldn't add that session: changing your plan isn't allowed here."
>>> ask(client, model, "Add 12 hours of python on Saturday.")
'12 hours is too long for one day: the most is 8. Shall I split it over two days?'
>>> PLAN
[]
```

1. Add `read_only=False` at the end of `ask`'s `def` line, after
   `max_failures=MAX_FAILURES`.
2. At the top of `ask`, choose the tools: `tools = [EXAM_DATE_TOOL] if read_only else TOOLS`,
   and the names you allow: `allowed = [tool["function"]["name"] for tool in tools]`.
   Send `tools`, not `TOOLS`, in the `chat(...)` line.
3. In the `for call` loop, take the call's name first,
   `name = call["function"]["name"]`, as `run_tool` does. Run the call only if
   its name is in `allowed`. If it isn't, don't run it: answer with an error
   result instead, like `{"error": f"{name} isn't allowed here"}`, in a tool
   message for that call's id. It counts as a failure, like any other.
4. In `AddSessionArgs`, give hours their limits:
   `hours: int = Field(gt=0, le=8)`.
5. Try both examples, in a fresh `python -i`: `PLAN` stays `[]`. Then try the
   first one again without `read_only=True`: this time it adds the session.
   Check, then commit and push:

   ```bash
   git add work/llm-tool-calling
   git commit -m "llm-tool-calling: refuse unsafe tool calls"
   git push
   ```

## What you built

![The storyteller lays the last amber tile of his answer after a line of three brass dishes, each holding a coloured tile and what the small explorer brought back for it, two of those glowing gold and one a cracked grey tile, while outside the doorway a single lantern burns on a rope of dark ones: your planner goes round, one tool call after another, until the model answers.](images/what-you-built.webp)

A study planner in which the model never touches your plan: it asks, and
your code acts. The cart is `FUNCTIONS`, the two tools your program owns, and
`TOOLS` is how you described them to the model. Each dish is one tool call:
`run_tool` takes the named tool off the cart and sets what it found back in
that same dish. The line of dishes is `ask` going round until the model
answers, every request and result still on the desk. The cracked tile is
what `run_tool` hands back when a call goes wrong. The one lit lantern is
the session in `PLAN`. In Task 6 a real model sat at the desk, and
`live_run.json` is the record of that evening. If you did Task 7, the cart
sometimes rolls in with only the spyglass on it.

**Something to think about:** give your planner the question from the top of
this lesson with a step budget of two model calls. It looks up the exam, adds
the session, and then `ask` raises `PlannerError`: the person sees an error,
and the lantern is lit all the same. What should a program do with the work
it finished before it gave up: undo it, keep it and say so, or not start
until it knows it can finish? And would you choose the same if the tool had
sent an email?
