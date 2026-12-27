# Agent frameworks and multi-agent

In *Agents from scratch* you built a research agent by hand: a loop that
calls the model, runs the tools it asks for, and stops when it answers. In
*MCP: servers and clients* you shared its tools. Plenty of teams stop there,
and that's often right. Others reach for an **agent framework**: a library
that runs the loop for you and adds things a hand-written loop doesn't have.

In this module you'll rebuild the research agent with
[LangGraph](https://docs.langchain.com/oss/python/langgraph/overview), a
popular framework, and then grow it into a small **team**: a supervisor that
decides who works next, a researcher that searches the lessons, a writer that
drafts the answer, and a person who approves it before it goes out:

```
$ uv run python work/llm-agent-frameworks/graph.py --yes t10
Task: Which error does Python raise when I look up a dictionary key that isn't there, and how do I catch it so my program keeps going?
Indexing the lessons...
supervisor -> researcher: There are no notes yet: the researcher should search the lessons first.
supervisor -> writer: The notes answer the task: the writer can write the answer.
supervisor -> done: The draft answers the task from the notes.
Tool calls:
  search_lessons(query='What error does a missing dictionary key raise?') -> python-errors#6, python-dicts#2, python-dicts#3
  search_lessons(query='How do I catch an exception so my program keeps going?') -> python-errors#2, python-errors#13, python-errors#14
Note: Python raises a `KeyError` when the key isn't in the dictionary [python-errors#6]. Put the lookup in a `try:` block and catch it with `except KeyError:`, so the program keeps going [python-errors#2].
Answer: Python raises a `KeyError` when the key isn't in the dictionary. Put the lookup in a `try:` block and catch it with `except KeyError:`, so the program keeps going.
Model calls: 7
```

Then you'll measure what all that costs: the same task takes the single agent
3 model calls, and the team 7.

Plan for about **four hours**, in more than one sitting if you like: about an
hour to read up to *Your project*, an hour or so for Task 1, about as long for
Tasks 2 and 3 together, and half an hour for Task 4, plus the key sign-up or the
Ollama download. The optional Task 5 takes another half hour.

Everything runs on your own computer. The search runs a small embedding model
on your CPU, and the course gives you a **fake model** to answer: a small
server that answers like a real model API, with replies recorded in advance.
No key, no internet, and the same answers every time. In the last required
task, you run the team on a real model: you'll need a free key of your own,
or Ollama, which runs a small model with no key (see Task 4).

This module builds on *Tool calling* (the tool loop), *Structured output*
(JSON schemas) and the research agent of *Agents from scratch*. You get the
tools, the search and a hand-built agent as given code, so you don't need
your own copies. Start the module now, so your files are ready while you read:

```bash
uv run course start llm-agent-frameworks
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
- Other code blocks: Python code for a file.

## What a framework adds

Your hand-built agent is a `for` loop with a dictionary of state. LangGraph
describes the same thing as a **graph**: boxes (**nodes**) joined by arrows
(**edges**). A node is a plain Python function: it gets the **state** (a
dictionary) and gives back the parts it changed. Edges say which node runs
next, and a **conditional edge** asks a function of yours to choose. The loop
of your agent becomes a picture:

```mermaid
graph TD;
	__start__ --> agent;
	agent -.-> __end__;
	agent -.-> tools;
	tools --> agent;
```

The `agent` node calls the model; the `tools` node runs the tools it asked
for; the dotted arrows are the choice after each model call: more tools, or
the end. Nothing here is new: it's your loop, drawn. What the framework adds
is what comes **around** the loop, ready-made:

- **State** with a declared shape, and rules (**reducers**) for how each
  node's changes are merged in.
- **Persistence**: with a **checkpointer**, the state is saved after every
  step, under a **thread id**. A run can stop, and carry on later.
- **Interrupts**: a node can pause the whole graph to ask a person, and the
  graph resumes with the answer, running the paused node again from its start
  (see *A human in the loop*). That's how you put a **human in the loop**.
- **Streaming**: `graph.stream(start, stream_mode="updates")` gives each
  node's changes as soon as it finishes, so a user sees progress.
- **Graphs you can draw**: `graph.get_graph().draw_mermaid()` gives the
  picture above as Mermaid text (paste it into [mermaid.live](https://mermaid.live)).

And what it costs:

- **Another layer.** A traceback now runs through LangGraph's own code, and
  your state passes through its machinery between nodes. You have to learn
  its rules (reducers, compiling, resuming) to know what your code does.
- **Versions.** Frameworks change fast. This module uses LangGraph 1.3; code
  from older tutorials may not run, and defaults move: LangGraph's docs say
  the default step limit was 10,000 from version 1.0.6 to 1.1.3, and 10,007
  since 1.1.4.
- **Hidden requests.** Many frameworks also wrap the model for you, and then
  you no longer see the request you send. Anthropic's guide
  [*Building effective agents*](https://www.anthropic.com/engineering/building-effective-agents)
  (December 2024) warns that frameworks "can obscure the underlying prompts
  and responses", and advises starting with the model's API directly and
  adding complexity only when it helps.

![A narrow water channel, neatly built into the library floor, has carried one small boat of glowing tiles round a loop between the storyteller's desk and the explorer's tool cart; the small explorer still hands the tiles to the storyteller themselves, a little sluice gate with a lever stands ready where a side channel leaves for the doorway, and for one stretch the water runs out of sight under heavy stone slabs: a framework is the loop you built by hand, now carried for you, with ready-made places to stop it and a layer you can't see into.](images/the-current-carries-it.webp)

So this module uses LangGraph for **orchestration only**: the graph, its
state and its interrupts. Every node calls the model through `chat()`, the
same small `httpx` function you've used since *Your first model call*. You
still see, and control, every request. You won't install `langchain-openai`
or the `openai` package. (LangGraph does bring along `langsmith`, LangChain's
tracing client. It sends nothing unless you set `LANGSMITH_TRACING=true`,
which this course never does.)

## Start the fake model

The fake model needs a terminal of its own, because it keeps running, waiting
for requests, until you stop it.

1. Open a **second terminal**: click the `+` in the terminal panel.
2. In it, in the course folder, run:

   ```bash
   uv run course fake-llm llm-agent-frameworks
   ```

   You'll see:

   ```
   Fake model server for llm-agent-frameworks, with course-model
     OpenAI-compatible base URL: http://127.0.0.1:8100/v1
     Anthropic-style messages:   http://127.0.0.1:8100/v1/messages
     Any key that isn't empty works, for example course-test-key. It never calls a real model.
   Ready: http://127.0.0.1:8100/v1  (press Ctrl+C to stop it)
   ```

3. Leave it running, and go back to your **first** terminal for everything
   else.

It knows the twelve tasks of the course's agent eval set
(`data/agent-tasks.jsonl`, the same set as in *Agents from scratch*), step by
step, and the supervisor's and the writer's parts. For each request it prints
a line, like `POST /v1/chat/completions -> 200  (rule 't01-step1')`: the rule
is the recorded reply it chose.

Like a real model, it doesn't do the same thing every time. Four tasks have
three recorded **runs**: the fake counts how often it has seen each task, and
the third run of `t09` loops, for example. The count starts again when the
fake starts. To stop it, click in its terminal and press **Ctrl+C**.

If it says `Port 8100 is already in use`, a fake model is already running in
another terminal, maybe one you started for an earlier module. The message
says which module it serves, and so does the first line in that terminal:

- **`llm-agent-frameworks`**: it's this module's. Use that one.
- **Another module** (like `llm-rag`): its recorded replies are for that
  module, so this lesson's examples would get the wrong answers. Click in its
  terminal, press **Ctrl+C**, and run the command above again.
- If you can't find it, run this one on another port:
  `uv run course fake-llm llm-agent-frameworks --port 8101`. Then use `8101`
  in place of `8100` in `LLM_BASE_URL` in `work/llm-agent-frameworks/.env`.

## Your .env file

Your program reads three settings: where the model API is, your key, and which
model to ask. They live in a file called `.env`, not in your code, so the same
code can talk to the fake model now and a real one later. Your module folder
gets its own `.env`, for the fake model. Copy the example, in the course
folder:

```bash
cp work/llm-agent-frameworks/.env.example work/llm-agent-frameworks/.env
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
git check-ignore -v work/llm-agent-frameworks/.env
```

```
.gitignore:21:.env	work/llm-agent-frameworks/.env
```

It names the line of `.gitignore` that covers the file. If the command prints
nothing, put a line `.env` back in the `.gitignore` at
the top of the course folder. The checks fail if Git tracks a `.env` file, and
if a file in `work/llm-agent-frameworks/` looks like it holds a real key.

In Task 4 you'll put a real model's settings in a second `.env`, at the top of
the course folder. Your code reads the one in `work/llm-agent-frameworks/`
first, and a setting it already has is never replaced, so trying your code
keeps using the fake model.

## The code you're given

Your starter has given code in four files, and two files of your own:

- **`index.py`**: the search over the lessons, as in *Retrieval-augmented
  generation (RAG)*. You don't change it.
- **`shared.py`**: what both agents share. You don't change it.
  - `connect()` reads `.env` and gives back a client and a model name.
    `connect(max_calls=15)` gives a client that refuses to send more than 15
    requests: a hard budget, whatever the agents do.
  - `chat(client, model, messages, tools=None)` sends the messages (and the
    tools) and gives back the model's **message**, a dictionary with
    `"content"`, and `"tool_calls"` when it asks for tools. A 429 or 503 is
    tried again, waiting as long as the `Retry-After` header says, as in
    earlier modules.
  - `chat_json(client, model, messages, name, schema)` asks for JSON that
    fits a schema (strict structured output) and gives back a dictionary.
  - `TOOLS`, the two tools' definitions: `search_lessons(query, k=3)` and
    `read_lesson(lesson)`. `run_tool(call)` runs one tool call and gives back
    two things: the **tool message** that answers it, and the **step** to
    record, `{"tool", "arguments", "result"}`. A bad call never crashes: its
    error goes back to the model, as in *Tool calling*.
  - `load_tasks()` reads the eval set, and `check_run(task, result)` scores
    one run: the **outcome check** (every `must_say` phrase is in the answer)
    and the **right-tool check** (the right tools ran, and the searches found
    the right lessons).
- **`handmade.py`**: a hand-built research agent, like the one from *Agents
  from scratch*, for the optional Task 5.
- **`live.py`**: what Task 4 runs on a real model.
- **`graph.py`**: **yours**. Its top has the prompts, the team's state and a
  few helpers; you write the rest.
- **`compare.py`**: **yours**, for the optional Task 5.

Load your file at the Python prompt, with `-i` ("run the file, then stay at the
`>>>` prompt"). The fake model must be running:

```bash
uv run python -i work/llm-agent-frameworks/graph.py
```

```python
>>> client, model = connect()
>>> tasks = {task["id"]: task["task"] for task in load_tasks()}
>>> tasks["t01"]
'Which lesson explains how to get back a commit you reset away, and what command shows the lost commit?'
>>> message = chat(client, model, [{"role": "system", "content": AGENT_SYSTEM}, {"role": "user", "content": tasks["t01"]}], TOOLS)
>>> message["tool_calls"][0]["function"]
{'name': 'search_lessons', 'arguments': '{"query": "get back a commit lost after git reset"}'}
```

The model asks for a search, and nothing has run it yet: in Task 1, your
tools node will. The first search that really runs builds the index (loading
the embedding model, then embedding 256 chunks: from a few seconds to a
minute), then keeps it. You may see a warning about **unauthenticated
requests** to the HF Hub, saying to set a `HF_TOKEN`. Ignore it: this model
is public, so no token is needed.

## State and reducers

A LangGraph graph passes one **state** from node to node. You declare its
shape with a `TypedDict`: a class that lists the keys of a dictionary and
their types. Your agent's state has three keys:

```python
class AgentState(TypedDict):
    messages: Annotated[list, operator.add]  # the conversation: each node adds to it
    steps: Annotated[list, operator.add]  # every tool call, {"tool", "arguments", "result"}
    calls: int  # model calls so far
```

The state is still a plain dictionary at run time, like
`{"messages": [...], "steps": [...], "calls": 2}`. A node gets it, and gives
back an **update**: a dictionary of only the keys it changed. LangGraph
merges the update into the state, key by key:

- **No reducer** (like `calls: int`): the new value **replaces** the old.
  The agent node gives back `{"calls": state["calls"] + 1}`.
- **A reducer**, written `Annotated[list, operator.add]`: LangGraph combines
  the old value and the new one with that function.

`operator.add(a, b)` is `a + b` as a function, and on two lists it joins them.
Try it at the Python prompt (`uv run python`):

```python
>>> import operator
>>> operator.add([{"role": "user", "content": "Hi"}], [{"role": "assistant", "content": "Hello!"}])
[{'role': 'user', 'content': 'Hi'}, {'role': 'assistant', 'content': 'Hello!'}]
```

So a node gives back only the **new** messages, `{"messages": [message]}`,
and they're added to the end of the conversation. Give back the whole list
and you'd get every message twice.

`Annotated[list, operator.add]` means "a list, and this is how to merge it":
the type is `list`, and `operator.add` rides along for LangGraph to read.

LangGraph's docs often use a reducer called `add_messages` (or a ready-made
`MessagesState`) instead. Don't, here: it turns your message dictionaries into
LangChain message objects, which `chat()` can't send. `operator.add` keeps
them exactly the dictionaries the model API sends and expects.

## Nodes and edges

A **node** is a function from the state to an update. Your agent has two.
The tools node runs every tool call in the last message:

```python
def run_tools(state):
    messages = []
    steps = []
    for call in state["messages"][-1]["tool_calls"]:
        message, step = run_tool(call)
        messages.append(message)
        steps.append(step)
    return {"messages": messages, "steps": steps}
```

The agent node calls the model. It needs a client and a model name, which
aren't in the state (a client isn't data to save; Task 3's checkpointer saves
the state). So you write it **inside** the function that builds the graph: a
function defined inside another one can use the outer one's variables, here
`client` and `model`:

```python
def build_agent(client, model):
    def agent(state):
        message = chat(client, model, state["messages"], TOOLS)
        return {"messages": [message], "calls": state["calls"] + 1}

    graph = StateGraph(AgentState)
    graph.add_node("agent", agent)
    graph.add_node("tools", run_tools)
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", route, ["tools", END])
    graph.add_edge("tools", "agent")
    return graph.compile()
```

- `StateGraph(AgentState)` starts a graph whose state has that shape.
- `add_node(name, function)` adds a node.
- `add_edge(a, b)`: after `a`, always `b`. `START` is where every run begins,
  and `END` is where it stops.
- `add_conditional_edges(a, route, [...])`: after `a`, call `route(state)`,
  and go where it says. The list names every place it may send the graph,
  so LangGraph can check the graph and draw it.
- `compile()` checks the graph (every edge goes to a node that exists, it has
  a start) and gives back a runnable graph. A `StateGraph` that isn't compiled
  can't run.

Then you run it with `invoke`, giving it the **start state**, every key it
reads. It gives back the state at the end:

```python
start = {"messages": [{"role": "system", "content": system},
                      {"role": "user", "content": task}],
         "steps": [], "calls": 0}
state = graph.invoke(start)
```

## A loop in a graph

The arrow from `tools` back to `agent` makes a loop. It ends only when
`route` sends the graph to `END`:

```python
def route(state):
    if state["messages"][-1].get("tool_calls") and state["calls"] < MAX_STEPS:
        return "tools"
    return END
```

Two reasons to stop: the model answered (its message has no tool calls), or
it used up its **step limit**, `MAX_STEPS` (6) model calls. The second one
matters. LangGraph has a safety net of its own, the **recursion limit**, but
its default is 10,007 steps: a model that keeps asking for the same search
would run up thousands of calls before LangGraph stopped it.

When a run reaches the recursion limit, LangGraph stops it and raises a
`GraphRecursionError`: you get an error, not the state so far. The last lines
of the traceback say what to do (here for a limit of 25):

```
langgraph.errors.GraphRecursionError: Recursion limit of 25 reached without hitting a stop condition. You can increase the limit by setting the `recursion_limit` config key.
For troubleshooting, visit: https://docs.langchain.com/oss/python/langgraph/errors/GRAPH_RECURSION_LIMIT
```

That key goes in the config you pass to `invoke`, for one run:
`graph.invoke(start, {"recursion_limit": 25})`. A smaller limit stops a
runaway graph sooner; a bigger one lets a long but healthy run finish. Either
way it's a crash, not a clean stop. Your own limit, in your own routing
function, is what ends a run with an answer (here `GAVE_UP`), and keeps it
cheap.

Here's the loop at work. Task `t09` needs a search, then a whole lesson; its
third recorded run asks for the same search again and again:

```python
>>> client, model = connect()
>>> tasks = {task["id"]: task["task"] for task in load_tasks()}
>>> for run in range(3):
...     result = ask(client, model, tasks["t09"])
...     print(result["calls"], [step["tool"] for step in result["steps"]], result["answer"][:40])
...
3 ['search_lessons', 'read_lesson'] The merge conflicts lesson's project has
3 ['search_lessons', 'read_lesson'] The merge conflicts lesson's project has
6 ['search_lessons', 'search_lessons', 'search_lessons', 'search_lessons', 'search_lessons'] I gave up: no answer within the step lim
```

(You'll be able to run this after Task 1. Run it on a freshly started fake
model, so `t09`'s runs are 1, 2 and 3.) The third run stopped at 6 calls, with
`GAVE_UP` as its answer: when the last message still asks for tools, the agent
didn't finish.

## A supervisor and two workers

One agent with tools can answer every task here. A **multi-agent** system
splits the work between several model "roles", each with its own prompt (and
sometimes its own tools), and something that coordinates them. The most common
shape is a **supervisor with workers**:

```mermaid
graph TD;
	__start__ --> supervisor;
	researcher --> supervisor;
	supervisor -.-> approve;
	supervisor -.-> researcher;
	supervisor -.-> writer;
	writer --> supervisor;
	approve --> __end__;
```

- The **supervisor** reads the task and the work so far, and decides who works
  next: the researcher, the writer, or nobody (done). It's one model call that
  gives back a decision.
- The **researcher** searches the lessons and writes notes. It's your Task 1
  agent, run with another system prompt, `RESEARCHER_SYSTEM`: a whole graph
  inside one node of a bigger graph.
- The **writer** turns the notes into the answer, with no tools: one call.
- Each worker reports back to the supervisor.
- (`approve` is Task 3's: a person checks the draft before the end.)

The team's state, `TeamState`, is given: the task, the notes, the researcher's
steps, the supervisor's decisions, the draft, the approved answer and the
model calls. `start_team(task)` gives the start state, and `briefing(state)`
writes the task and the work so far as text, for the supervisor and the
writer to read:

```python
>>> client, model = connect()
>>> tasks = {task["id"]: task["task"] for task in load_tasks()}
>>> briefing(start_team("How do I stash my changes?"))
'Task: How do I stash my changes?\n\nNotes from the researcher:\n(none yet)\n\nDraft answer:\n(none yet)'
```

After the supervisor, a conditional edge reads its decision. Don't trust it
blindly. A model can say "done" before anyone wrote an answer, or keep
sending the researcher back. So `pick_next` follows the decision with two
guards:

```python
def pick_next(state):
    if state["next"] in ("researcher", "writer") and len(state["decisions"]) < MAX_ROUNDS:
        return state["next"]
    if not state["draft"]:
        return "writer"
    return END
```

`pick_next` follows the decision only when it names a worker,
`"researcher"` or `"writer"`. Anything else counts as done: `"done"` itself,
but also a name the model made up (like `"editor"`), if its provider didn't
hold it to the schema (see the next section). Those are the two guards: never
finish without a draft (send the run to the writer first), and after
`MAX_ROUNDS` decisions, finish with what there is.

## Routing with structured output

The supervisor's decision must be one of three words, every time, in a shape
your code can read. That's what structured output is for (see *Structured
output*): a JSON schema, sent in strict mode. A provider that enforces strict
mode only lets the model answer with JSON that fits it:

```python
ROUTE = {
    "type": "object",
    "properties": {
        "next": {"type": "string", "enum": ["researcher", "writer", "done"]},
        "reason": {"type": "string"},
    },
    "required": ["next", "reason"],
    "additionalProperties": False,
}
```

`"enum"` lists the only values allowed: where strict mode is enforced, the
model can't make up a fourth worker. `"reason"` is a sentence on why, which
you print in the trace: it's how you'll understand a strange route later.
Strict mode needs `"additionalProperties": False` on the object and every
property in `"required"`.

Don't take the schema on trust, though. Providers vary: some enforce strict
mode, some take the schema as a hint, and a small local model may not follow it
at all. So check what comes back, as `pick_next` does: it follows only the two
worker names, whatever the model sent.

`chat_json(client, model, messages, "route", ROUTE)` sends it as
`"response_format": {"type": "json_schema", ...}` and gives back the decision
as a dictionary, like `{"next": "researcher", "reason": "There are no notes
yet..."}`. The supervisor node gives back the update:

```python
return {"next": decision["next"], "decisions": [decision], "calls": state["calls"] + 1}
```

## When multi-agent isn't worth it

The team answers `t10` with 7 model calls. Your single agent answers it with 3:
two searches and an answer. The extra four are the supervisor deciding three
times and the writer rewriting the notes. For these tasks the team adds cost
and time, and no quality: the researcher's notes were already the answer.

More steps also mean more chances to go wrong, because errors **compound**.
If each step is right 95% of the time, and a run needs every step right, 7
steps are all right only 0.95 × 0.95 × ... (7 times) ≈ 70% of the time; 3
steps, about 86%. A wrong route, a lost note or a writer that drops the key
command each sink the run. And a run of 7 calls across three prompts is
harder to debug than one loop.

Multi-agent earns its cost when the roles really differ:

- **Separate context.** A worker reads a lot (whole documents, long search
  results) and hands back a short summary, so the next step's prompt stays
  small.
- **Different tools or permissions.** Only one worker may write files or send
  email; the others can't, whatever a poisoned document tells them.
- **Work in parallel.** Independent subtasks run at the same time.
- **A check by someone else.** A reviewer with its own prompt, or a person.

Start with one agent, measure it, and split it only when a measurement says
so. That's the advice of *Building effective agents* too.

## A human in the loop

Some answers shouldn't go out until a person has looked: an email to a
customer, a change to a database, a refund. LangGraph can **pause** the graph
in the middle of a run, hand something to a person, and carry on with their
answer. Three pieces work together:

1. **`interrupt(value)`**, called inside a node, pauses the graph and hands
   `value` (here, the draft) to whoever runs it. When the graph resumes, the
   same `interrupt(...)` call gives back what the person decided:

   ```python
   def approve(state):
       decision = interrupt({"task": state["task"], "draft": state["draft"]})
       if decision["action"] == "edit":
           return {"answer": decision["answer"]}
       return {"answer": state["draft"]}
   ```

2. **A checkpointer** saves the state after every step, so a paused run can
   carry on. `InMemorySaver()` keeps it in memory (enough for one program; a
   real service uses one that saves to a database). Pass it to `compile`:
   `graph.compile(checkpointer=checkpointer)`.
3. **A thread id** names the run, so the checkpointer knows which saved state
   to carry on from: `config = {"configurable": {"thread_id": "demo-1"}}`,
   passed to every `invoke` of that run.

A paused `invoke` gives back the state so far, with an extra key,
`"__interrupt__"`: a list of the pauses, each with the `.value` you handed to
`interrupt()`. You resume with `Command(resume=...)` and the **same** config:

```python
>>> client, model = connect()
>>> tasks = {task["id"]: task["task"] for task in load_tasks()}
>>> graph = build_team(client, model, checkpointer=InMemorySaver())
>>> config = {"configurable": {"thread_id": "demo-1"}}
>>> state = graph.invoke(start_team(tasks["t04"]), config)
>>> state["__interrupt__"][0].value["draft"]
'Put them aside with `git stash`: Git suggests it when switching would overwrite your uncommitted changes, and it keeps them for later.'
>>> graph.get_state(config).next
('approve',)
>>> state = graph.invoke(Command(resume={"action": "edit", "answer": "Run git stash, then switch."}), config)
>>> state["answer"]
'Run git stash, then switch.'
```

(You'll be able to run this after Task 3.) `graph.get_state(config).next`
says which node the paused run will carry on with. The pause can last as long
as you like: with a database checkpointer, even across a restart of the
program.

**The node runs again from its start.** When the graph resumes, LangGraph
doesn't continue in the middle of `approve`: it runs `approve` again from its
first line, and this time `interrupt()` gives back the decision instead of
pausing. So nothing before `interrupt()` in that node may do anything that
mustn't happen twice: no model call, no email, no write. Put those in other
nodes, or after the `interrupt()`.

## The framework's own way

This module writes every node itself, so you see each request. Most LangGraph
code you'll read elsewhere leans on ready-made pieces instead. You won't use
them here, but you should recognise them:

- **`MessagesState`** (from `langgraph.graph`) is a ready-made state with one
  key, `messages`, whose reducer is **`add_messages`**. Like `operator.add`,
  it adds new messages to the end. It also turns each dictionary into a
  LangChain message object (`HumanMessage`, `AIMessage`, `ToolMessage`), and a
  new message with the same `id` as an old one replaces it. That's what you
  want with LangChain's model classes, and why `chat()` can't use it.
- **`ToolNode`** and **`tools_condition`** (from `langgraph.prebuilt`) are
  ready-made versions of your `run_tools` and `route`, for LangChain tools.
  `tools_condition` has no step limit of its own: only the recursion limit
  stops it.
- **A whole agent in one call.** LangGraph 1.x still has
  `create_react_agent` in `langgraph.prebuilt`, but it's marked deprecated:
  its message says to use `create_agent` from the `langchain` package now. That
  builds the same agent-and-tools loop as your Task 1, around a LangChain model
  object. A sketch only: this course doesn't install `langchain`.

  ```python
  from langchain.agents import create_agent  # in the langchain package

  agent = create_agent(model="provider:model-name", tools=[search_lessons, read_lesson],
                       system_prompt=AGENT_SYSTEM)
  state = agent.invoke({"messages": [{"role": "user", "content": task}]})
  ```

  Three lines in place of your `build_agent`. In exchange, the request it
  sends is built inside LangChain, not by your `chat()`: that's the trade-off
  *What a framework adds* warned about.

Other frameworks (the OpenAI Agents SDK, the Claude Agent SDK, CrewAI,
LlamaIndex, Pydantic AI and more) give the same pieces their own names: a
loop, a state, tools, hand-offs between agents, a pause for a person. What
you build here carries over to any of them.

## Real models

The checks only ever use the fake model, but your code works with any provider
that has an OpenAI-compatible API. Only the three settings change, never your
code. The embedding model stays on your computer: only the model calls move.

| Provider | `LLM_BASE_URL` | A model |
|---|---|---|
| Google Gemini (free key) | `https://generativelanguage.googleapis.com/v1beta/openai/` | `gemini-3.5-flash-lite` |
| OpenRouter (free models end in `:free`) | `https://openrouter.ai/api/v1` | `google/gemma-4-31b-it:free` |
| Ollama, on the machine your code runs on | `http://localhost:11434/v1` | `llama3.2:3b` |

`LLM_MODEL` is the model's name, exactly as the provider's model list writes
it. Free models on OpenRouter come and go: its
[models page, filtered for free models](https://openrouter.ai/models?max_price=0)
shows today's. If you get a 404, ask the provider for its list, `GET` on
`/models` under your `LLM_BASE_URL` with your key, and copy a name from it.

A real model routes in its own way. Its supervisor may send the researcher
twice, or write a longer reason; its researcher may search three times. That's
normal, and it's why the team has a step limit, a round limit and, in Task 4,
a budget of 15 calls. Your code never sends `seed`: Gemini's OpenAI-compatible
API refuses a request with one.

A real key is a secret: it stays in `.env`, which Git ignores. Never paste it
into `graph.py`, a commit, or a chat. If a key ever gets committed, delete it
from the file and commit, and treat the key as leaked even if you never
pushed: the old commit still holds it, in your Git history. Delete it on the
provider's website, and make a new one.

## Functions

The rules from *Your first Python functions* still hold. Three things to know
for this module:

- **Keep the `def` lines as the starter has them.** The checks call
  `build_agent(client, model)`, `ask(client, model, task)`,
  `build_team(client, model, checkpointer=...)` and
  `run_team(client, model, task, decide=...)`, and each node with one
  argument, the state.
- **A node gives back a dictionary of updates**, only the keys it changed.
  It doesn't change the state it was given.
- **`return` gives a value back**; `print()` only shows it.

## Try your function

Before you ask the course to check your work, try your code yourself. Make
sure the fake model is running in your second terminal, and that you've made
your `.env` (see *Your .env file*). Then, in your first terminal:

```bash
uv run python work/llm-agent-frameworks/graph.py --agent t01
```

`--agent` runs your one agent (Task 1); without it, the team (Tasks 2 and 3),
which asks you to approve the draft unless you add `--yes`. Give a task's id,
like `t01`, or any question in quotes. To try several things, use the prompt
instead:

```bash
uv run python -i work/llm-agent-frameworks/graph.py
```

**Paste these two lines every time you restart** `python -i`:

```python
client, model = connect()
tasks = {task["id"]: task["task"] for task in load_tasks()}
```

Then call your functions, like `show(ask(client, model, tasks["t01"]))`.

The prompt loads your file **once**, when it starts. After you edit and save
`graph.py`, type `exit()`, run the same command again (the Up arrow key brings
it back), and paste the two lines again.

Don't leave test lines like `print(ask(...))` at the bottom of `graph.py`.
The checks load your whole file, and a stray line runs as soon as it loads.

## Reading an error

Read a traceback from the bottom up: the last line says **what** went wrong,
the `File` lines above it say **where**. With LangGraph, many of the `File`
lines are LangGraph's own code: look for the lines in **your** `graph.py`.
These are the ones you'll meet:

| Last line | What it usually means |
|---|---|
| `NotImplementedError` | Your code ran a function you haven't written yet. The lowest `File` line in your `graph.py` names it: replace its `raise NotImplementedError` line. |
| `ModuleNotFoundError: No module named 'langgraph'` | Run your code with `uv run python ...`, not plain `python`. If it still says so, run `uv sync --group retrieval` in the course folder. |
| `httpx.ConnectError: [Errno 111] Connection refused` | Nothing is listening there. Is the fake model running in your second terminal? (The `Errno` number varies: 61 on a Mac.) |
| `AgentError: the model API answered 502: ... couldn't reach localhost:11434: [Errno 111] Connection refused` | In Task 4, with Ollama: Ollama isn't running on the machine your code runs on. Start it (`ollama serve` in another terminal), and in a Codespace, install it there (see Task 4). |
| An answer like `I'm the course's fake model for llm-rag...` | The fake model on port 8100 is another module's. Stop it and start this one (see *Start the fake model*). |
| `AgentError: LLM_BASE_URL, LLM_API_KEY, LLM_MODEL isn't set...` | There's no `.env` in `work/llm-agent-frameworks/`: copy `.env.example` to `.env`. |
| `AgentError: the model API answered 401: ...` | No key, or a wrong one: check `LLM_API_KEY` in `.env`. |
| `AgentError: the model API answered 429: ...` | A real model's free tier allows only so many requests a minute, and `chat` already tried 4 times. Wait a minute, then try again. |
| `AgentError: the model API answered 402: ...` | The key's project has billing turned on, with no credit. Make a new key in a new project on the free tier. |
| `AgentError: the budget of 15 model calls is used up` | In Task 4: the team made 15 requests (a retry after a 429 counts too) and wasn't done. Read the trace above it: is the supervisor going round in circles? |
| `AttributeError: 'StateGraph' object has no attribute 'invoke'` | The graph isn't compiled: end with `return graph.compile()`. |
| `TypeError: can only concatenate list (not "dict") to list` | A key with `operator.add` needs a list in the update: `{"messages": [message]}`. |
| `TypeError: Object of type HumanMessage is not JSON serializable` | You used `add_messages`: use `Annotated[list, operator.add]` (see *State and reducers*). |
| `KeyError: 'calls'` (or another state key) | The start state lacks that key: give `invoke` every key the nodes read. |
| `KeyError: 'done'` | A routing function gave back a name that isn't a node. It gives back a node's name, or `END`. |
| `GraphRecursionError: Recursion limit of 10007 reached...` | The graph never reached `END`: check `route` (the agent) and `pick_next` (the team: print its `decisions`). A run that seems to go on for ever can be stopped with **Ctrl+C**. |
| `RuntimeError: Cannot use Command(resume=...) without checkpointer` | Compile the team with the checkpointer: `graph.compile(checkpointer=checkpointer)`, and pass `InMemorySaver()` to `build_team`. |
| `ValueError: Checkpointer requires one or more of the following 'configurable' keys: thread_id, ...` | A graph with a checkpointer needs a config with a thread id, on every `invoke`. |
| `KeyError: 'task'` or `KeyError: 'draft'`, right after resuming | You resumed with another thread id, so the graph found no saved state. Use the same `config`. |
| An error that mentions `huggingface.co`, at the first search | The embedding model isn't on this computer yet, and it couldn't be downloaded. Run `uv run course models` once while you're online. |
| `sentence-transformers isn't installed` | A plain `uv sync` removed it. Run `uv sync --group retrieval`. |

## Your project

You'll rebuild the research agent in LangGraph, in
`work/llm-agent-frameworks/graph.py`, then grow it into a team with a human
check. The starter already has:

- `MAX_STEPS` (6), `MAX_ROUNDS` (6), `GAVE_UP`, and the four system prompts:
  `AGENT_SYSTEM`, `RESEARCHER_SYSTEM`, `WRITER_SYSTEM` and `SUPERVISOR_SYSTEM`.
- `TeamState`, `start_team(task)` and `briefing(state)`, for the team.
- `auto_approve(request)`, which approves every draft, and `ask_human(request)`,
  which asks you at the keyboard: type `y`, or a better answer.
- `show(result)` and `main()`, which print a run and run the file.
- The imports, and `from shared import ...`: the given code.

You write `AgentState`, `run_tools`, `route`, `build_agent`, `ask`, `ROUTE`,
`pick_next`, `build_team`, `approve` and `run_team`. When you're done:

```bash
uv run python work/llm-agent-frameworks/graph.py t04
```

runs the team on task `t04`, and asks you to approve its draft.

**Before you start: the last required task needs a real model.** Tasks 1 to 3
run on the fake model, but Task 4 runs your team on a real one, and the module
isn't complete without it. For that you need either a free API key (Google
Gemini or OpenRouter: a sign-up in the browser, no card) or Ollama, which runs
a small model on the machine your code runs on, with no key (a download of
about 2 GB). Task 4 walks you through both.

**Before Task 1: a setup checklist.** Everything below was covered above; tick
it off before you write code:

- [ ] The module is started (`uv run course start llm-agent-frameworks`) and
  the embedding model is fetched (`uv run course models`): see the top of this
  lesson.
- [ ] The fake model runs in a second terminal, and its first line names
  `llm-agent-frameworks` (see *Start the fake model*).
- [ ] `work/llm-agent-frameworks/.env` exists, and
  `git check-ignore -v work/llm-agent-frameworks/.env` prints a line (see
  *Your .env file*).
- [ ] The `python -i` example in *The code you're given* prints what the
  lesson shows.
- [ ] You know how you'll do Task 4: a free key, or room for Ollama.
- [ ] The quiz passes (next).

**First, the quiz.** Answer the questions in
`work/llm-agent-frameworks/quiz.yaml`, then check it:

```bash
uv run course check llm-agent-frameworks
```

The project is only graded once the quiz passes. Wrong answers come with a link
to the section to re-read.

**How every task works.** Open `work/llm-agent-frameworks/graph.py`. Each
piece you write is marked: `pass` or `None` to replace, or a function with
`raise NotImplementedError` ("not written yet") inside. Keep the `def` lines
as they are. After each task, **save** the file, **try** your code (see *Try
your function*), then **check**:

```bash
uv run course check llm-agent-frameworks
```

The checks don't use your fake model or your `.env`: they build their own
index and start their own fake model. A check takes a minute or two, mostly
building the index. Each task gets a ✓ when its checks pass.

### Task 1: In LangGraph

Your research agent, as a graph: an agent node, a tools node, and a loop
between them (see *State and reducers*, *Nodes and edges* and *A loop in a
graph*):

```python
>>> client, model = connect()
>>> tasks = {task["id"]: task["task"] for task in load_tasks()}
>>> result = ask(client, model, tasks["t01"])
>>> show(result)
Tool calls:
  search_lessons(query='get back a commit lost after git reset') -> git-undo#8, git-undo#17, git-undo#15
Answer: The *Undo anything* lesson (git-undo) explains it: run `git reflog`, find the line for the lost commit, and the 7 characters at its start are the lost commit's hash [git-undo#15].
Model calls: 2
>>> list(build_agent(client, model).get_graph().nodes)
['__start__', 'agent', 'tools', '__end__']
```

1. Replace `pass` in `class AgentState(TypedDict):` with its three keys,
   from *State and reducers*.
2. Write `run_tools(state)` and `route(state)`, from *Nodes and edges* and
   *A loop in a graph*. In `route`, read the tool calls with
   `.get("tool_calls")`: an answer has none.
3. Write `build_agent(client, model)`, from *Nodes and edges*, with the agent
   node inside it.
4. Write `ask(client, model, task, system=AGENT_SYSTEM)`:
   `graph = build_agent(client, model)`, then the start state from *Nodes and
   edges* (the system message holds `system`, the user message the `task`),
   then `state = graph.invoke(start)`. The answer is the last message's
   content, `last = state["messages"][-1]`, unless it still asks for tools:
   then the agent gave up. Return:

   ```python
   answer = GAVE_UP if last.get("tool_calls") else last.get("content") or ""
   return {"answer": answer, "steps": state["steps"], "calls": state["calls"]}
   ```

5. Make your `.env` and check Git ignores it (see *Your .env file*), if you
   haven't yet. Try the example above, and the `t09` loop in *A loop in a
   graph* (on a freshly started fake model). Then check.

Commit and push your work so far. `git status -uall` should list every file
in `work/llm-agent-frameworks/` (yours, the given code and `quiz.yaml`), but
**not** `.env`. Commit them all:

```bash
git status -uall
git add work/llm-agent-frameworks
git commit -m "llm-agent-frameworks: the research agent in LangGraph"
git push
```

### Task 2: A supervisor with two worker agents

The team: the supervisor routes, the researcher searches, the writer drafts
(see *A supervisor and two workers* and *Routing with structured output*).

1. Replace `ROUTE = None` with the schema from *Routing with structured
   output*.
2. Write `pick_next(state)`, from *A supervisor and two workers*.
3. Write `build_team(client, model, checkpointer=None)`. The graph you're
   building, with the arrows `pick_next` chooses between:

   ```
   START --> supervisor --pick_next--> researcher --+
               ^   |                                |
               |   +-----pick_next---> writer ------+
               |   |                                |
               |   +-----pick_next---> END          |
               |                                    |
               +--------- back to the supervisor ---+
   ```

   Its shape, with blanks (`...`) for you to fill in:

   ```python
   def build_team(client, model, checkpointer=None):
       def supervisor(state):
           messages = ...  # SUPERVISOR_SYSTEM, then briefing(state)
           decision = ...  # chat_json(...)
           return ...  # next, decisions, calls

       def researcher(state):
           result = ...  # your agent, with RESEARCHER_SYSTEM
           return ...  # notes, steps, calls

       def writer(state):
           messages = ...  # WRITER_SYSTEM, then briefing(state)
           message = ...  # chat(...), no tools
           return ...  # draft, calls

       graph = StateGraph(TeamState)
       ...  # the three nodes
       ...  # START to the supervisor
       ...  # the conditional edge after the supervisor
       ...  # each worker back to the supervisor
       return graph.compile(checkpointer=checkpointer)
   ```

   The three nodes, in detail:

   - `supervisor(state)`: the messages are the system prompt
     `SUPERVISOR_SYSTEM` and one user message, `briefing(state)`; then
     `decision = chat_json(client, model, messages, "route", ROUTE)`, and
     the update from *Routing with structured output*.
   - `researcher(state)`: `result = ask(client, model, state["task"],
     system=RESEARCHER_SYSTEM)`, then
     `return {"notes": [result["answer"]], "steps": result["steps"], "calls": state["calls"] + result["calls"]}`.
   - `writer(state)`: the messages are `WRITER_SYSTEM` and `briefing(state)`;
     `message = chat(client, model, messages)` (no tools), then
     `return {"draft": message.get("content") or GAVE_UP, "calls": state["calls"] + 1}`.

   Each node gives back **every** key it changes, and only those: a key left
   out of the update keeps its old value. (A researcher that forgets `"notes"`
   leaves the notes empty, and the supervisor keeps sending it back.)

   Then the graph: `StateGraph(TeamState)`, the three nodes, an edge from
   `START` to `"supervisor"`, a conditional edge
   `graph.add_conditional_edges("supervisor", pick_next, ["researcher", "writer", END])`,
   and an edge from each worker back to `"supervisor"`. End with
   `return graph.compile(checkpointer=checkpointer)`.
4. Write `run_team(client, model, task, decide=auto_approve, thread_id=None)`:
   `graph = build_team(client, model)`, `state = graph.invoke(start_team(task))`,
   then return the answer (the draft, for now) and the rest:

   ```python
   return {"answer": state["draft"], "notes": state["notes"], "steps": state["steps"],
           "decisions": state["decisions"], "calls": state["calls"]}
   ```

   (`decide` and `thread_id` are for Task 3.)
5. Run the team as at the top of this lesson:
   `uv run python work/llm-agent-frameworks/graph.py --yes t10`. Compare the
   model calls with your agent's: `--agent t10`. Then check, commit and push:

   ```bash
   git add work/llm-agent-frameworks
   git commit -m "llm-agent-frameworks: a supervisor and two workers"
   git push
   ```

### Task 3: A human approval step

Before the answer goes out, the team stops and a person approves or edits the
draft (see *A human in the loop*).

1. Write the `approve(state)` node from *A human in the loop*, where the
   starter says `# Task 3: write the approve node here.`, at the left edge.
2. In `build_team`, add it: `graph.add_node("approve", approve)` and
   `graph.add_edge("approve", END)`. In the conditional edge's list, replace
   `END` with `"approve"`, and in `pick_next`, give back `"approve"` where you
   gave back `END`. Now the team can only finish through the approval.
3. Change `run_team` to pause and resume:

   ```python
   graph = build_team(client, model, checkpointer=InMemorySaver())
   config = {"configurable": {"thread_id": thread_id or str(uuid.uuid4())}}
   state = graph.invoke(start_team(task), config)
   while "__interrupt__" in state:
       request = state["__interrupt__"][0].value
       state = graph.invoke(Command(resume=decide(request)), config)
   ```

   `uuid.uuid4()` makes a new random id, so each run gets its own thread.
   `decide` is a **function you're given as an argument**: `run_team` calls it
   with the request (the task and the draft) and resumes with whatever it
   gives back. `auto_approve` approves; `ask_human` asks you. Return
   `state["answer"]` as the answer now, not the draft.
4. Try the example in *A human in the loop*. Then run the team and answer it
   yourself, once with `y` and once with a better answer of your own:
   `uv run python work/llm-agent-frameworks/graph.py t04`. Check, then commit
   and push:

   ```bash
   git add work/llm-agent-frameworks
   git commit -m "llm-agent-frameworks: a human approval step"
   git push
   ```

### Task 4: Run it on a real model

The last required task. So far your team has only met the fake model, which
answers from a script. Now run it on a real one. Your code doesn't change:
only the settings do. The search still runs on your computer; only the model
calls go to the real model.

The checks can't call a real model, so this task is checked through a
**record**. `uv run course live llm-agent-frameworks` runs
`work/llm-agent-frameworks/live.py --yes`, which gives your team one task,
`t10`, and approves its draft automatically (that's what `--yes` does), on
your real model, through a small recorder on your computer. On the usual path
that's about **7** model calls; `live.py` refuses to send more than 15. It
writes `work/llm-agent-frameworks/live_run.json`: for each request, the
status, the model, the tokens used and the first 300 characters of the reply.
It never records your key, or the prompts you sent.

1. **Get a free key.** Pick one:
   - **Google Gemini** (the default): go to
     [aistudio.google.com/apikey](https://aistudio.google.com/apikey), sign in
     with a Google account, and click **Create API key**. The free tier needs no
     card. If a call fails with 402, the key's project has billing turned on
     with no credit: make a key in a new project, on the free tier.
   - **OpenRouter**: sign up at [openrouter.ai](https://openrouter.ai), and make
     a key on the **Keys** page of your account settings. Use a free model
     (see *Real models*).

   No key, or don't want one? Use Ollama: see the end of this task.
2. **Fill in `.env` at the top of the course folder**, next to
   `curriculum.toml` (not the one in `work/llm-agent-frameworks/`: that one
   stays on the fake model). If you made it in an earlier module, it's already
   there: check that it holds a real provider's three settings (not
   `course-test-key`), and skip the `cp` below, which would overwrite it. If
   not, make it by copying the example, and check that Git ignores it
   **before** your key goes in. In the course folder:

   ```bash
   cp work/llm-agent-frameworks/.env.example .env
   git check-ignore -v .env
   ```

   ```
   .gitignore:21:.env	.env
   ```

   If it prints nothing, put the line `.env` back in the `.gitignore` at the
   top of the course folder, and run it again. Now open the `.env` in the
   editor and replace its three `LLM_` lines with your provider's, with your
   own key in place of `paste-your-key-here` (the `#` comment lines can stay or
   go). For Gemini:

   ```
   LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
   LLM_API_KEY=paste-your-key-here
   LLM_MODEL=gemini-3.5-flash-lite
   ```

   For OpenRouter, `LLM_BASE_URL=https://openrouter.ai/api/v1` and a free model
   as `LLM_MODEL`.
3. **Run it**, in the course folder:

   ```bash
   uv run course live llm-agent-frameworks
   ```

   It shows the supervisor's decisions, the researcher's searches and notes,
   the answer, and the two checks, then a summary: how many requests, which
   model, how many tokens. If the model hits its rate limit, `chat` waits and
   tries again.
4. **Compare it with the fake.** With the fake model running, run the same
   task: `uv run python work/llm-agent-frameworks/graph.py --yes t10`. Then
   open `work/llm-agent-frameworks/live_run.json` and read it with *What to
   notice* below.
5. **Commit the record**, check, and push:

   ```bash
   git add work/llm-agent-frameworks/live_run.json
   git commit -m "llm-agent-frameworks: run on a real model"
   uv run course check llm-agent-frameworks
   git push
   ```

   The check wants at least 4 answered requests (`"status": 200` in the
   record), one of them a supervisor's decision (`{"next": ...}`) and one a
   `search_lessons(...)` call.

If the run stops with 429 even after `chat`'s retries, the free tier's limit
was hit: wait a minute and run it again. 401 or 403 means the key is wrong.
Any other status: read the message the provider sent, which the run prints.

**What to notice**

- **The route.** The supervisor's replies in `live_run.json` should be JSON
  that fits your schema: check that they are (a small local model may not
  manage it). Did it route as the fake did (researcher, writer, done),
  or differently? Read its reasons in the output.
- **What the team cost.** Count the calls and add up the tokens. Then think
  what your one agent would have spent on the same task.
- **The checks.** `live.py` prints the outcome and right-tool checks. A real
  model words its answer its own way: does it still say `KeyError` and
  `except`?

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
2. Pull a small model: `ollama pull llama3.2:3b` (about 2.0 GB).
3. In the `.env` at the top of the course folder (make it and check Git
   ignores it as in step 2, if you haven't yet):

   ```
   LLM_BASE_URL=http://localhost:11434/v1
   LLM_API_KEY=ollama
   LLM_MODEL=llama3.2:3b
   ```

   Ollama ignores the key, but it can't be empty.
4. Run `uv run course live llm-agent-frameworks`, and carry on from step 4
   above. A 3B model routes and calls tools less reliably than a hosted one:
   that's part of what this task shows. If the run says it `couldn't reach
   localhost:11434` (`Connection refused`), Ollama isn't running on this
   machine: go back to step 1.

### Task 5: Compare it with your hand-built agent

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

Run both agents on the whole eval set, each task 3 times in a row, and put
their numbers side by side. `handmade.py` is the hand-built agent: it makes a
plan first (one extra call), then loops, and stops early when the model asks
for the exact same tool call twice.

1. In `work/llm-agent-frameworks/compare.py`, write
   `evaluate(agent, client, model, tasks, runs=RUNS)`. `agent` is a function:
   `run_agent` from `handmade.py` or your `ask`; both take
   `(client, model, task_text)` and give back `{"answer", "steps", "calls"}`.
   For each task, run it `runs` times in a row:
   `result = agent(client, model, task["task"])`, then
   `score = check_run(task, result)`. Keep each run's `score["passed"]` and
   `result["calls"]`, and print one line per task, like `  t03  ✓ ✓ ✗`.
   Return:

   ```python
   {"runs": ..., "passed": ..., "success_rate": passed / runs, "mean_calls": total_calls / runs}
   ```

2. **Restart the fake model** (Ctrl+C in its terminal, then start it again),
   so every task's runs start at run 1. Then run it:
   `uv run python work/llm-agent-frameworks/compare.py`. The end of what it
   prints:

   ```
                   passed   success  calls/run
   hand-built       32/36       89%       3.25
   LangGraph        32/36       89%       2.36
   ```

3. Read it. The **same success rate**: both agents send the same prompt and
   the same tools to the same model, so they get the same answers, failures
   included. A framework doesn't make the model smarter. The **calls**
   differ: the hand-built agent spends one more call per run on its plan, and
   in `t09`'s looping run it stops at the second identical search (3 calls)
   where your graph goes on to `MAX_STEPS` (6). What a run costs comes from
   the guards you write, in either style. Look at `t03`'s third run too: its
   answer says `git merge --abort`, but it never searched. The outcome check
   passes; the right-tool check catches it.
4. Check, then commit and push:

   ```bash
   git add work/llm-agent-frameworks
   git commit -m "llm-agent-frameworks: compare the two agents"
   git push
   ```

## What you built

![At night the one small boat, carrying a lantern and a short row of amber tiles, waits tied to a mooring post at a closed sluice gate in the library's doorway, and the small explorer holds their own lantern up at the gate, not yet opening it; behind them three look-alike storytellers in teal, blue and amber robes wait at their desks along the water, one with an owl and open books, one with a boat pole, one with a quill, and two stacks of coins, one clearly taller, stand on the ledge: your team's draft goes nowhere until a person has looked at it, and the team's extra steps were paid for.](images/what-you-built.webp)

A research agent on a framework, and a team grown from it. The water is
LangGraph: it carries the boat, your state, from stop to stop, and everything
on the banks is yours. The desk with the owl is `build_agent`, your Task 1
loop, now working as the researcher inside `build_team`. The storyteller with
the pole is the supervisor, whose pointing `pick_next` follows only within its
two guards, and the desk with the quill is the writer: one model in three
robes, each with its own prompt. The closed gate is `approve`, and the mooring
post is the checkpointer, which is why the boat can wait as long as the
explorer takes before `run_team` carries on with their answer. The two stacks
of coins are `t10`: 3 model calls for your one agent, 7 for the team. In Task
4 a real model sat at all three desks, and `live_run.json` is the record of
that evening. If you did Task 5, `compare.py` put a loop with no water at all
beside this one.

**Something to think about:** the gate stops every boat. This week that's ten
drafts a day, and the person at the gate reads each one. Then the course gets
popular: two thousand a day, and they start typing `y` without reading. Which
drafts really need a person, how would your graph tell those from the rest,
and what should happen to a boat still moored at the gate when everyone has
gone home?
