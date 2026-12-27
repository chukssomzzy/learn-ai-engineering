# Agents from scratch

In *Tool calling* you wrote a tool loop: send the tools, run the calls the
model asks for, send the results back, and repeat until it answers. In
*Retrieval-augmented generation* you built a search over the course's lessons.
Put the two together, add a plan, a memory of what's been done, and rules for
when to stop, and you have an **agent**.

In this module you'll build a **research agent** that answers questions about
the course's lessons. Unlike the Q&A bot, it doesn't get the right chunks
handed to it: it decides what to search for, reads what it finds, searches
again if that wasn't enough, and says when it's done:

```
$ uv run python work/llm-agents/agent.py "Before committing, how can I check which lines I've staged?"
Task: Before committing, how can I check which lines I've staged?
Plan:
  1. Search the lessons for seeing staged changes.
  2. Answer with the command.
Thought: I'll search for how to see what's staged.
Step 1: search_lessons {"query": "see the staged changes before a commit"} -> git-commits#1, git-commits#5, git-commits#2
Answer: Run `git diff --staged`: it shows the lines you've staged, which is what your next commit will contain (git-commits). Plain `git diff` shows the changes you haven't staged yet.
Status: done, after 3 model calls
```

Then you'll **evaluate** it: run each of 12 tasks 3 times, and check both
what it answered and how it got there. Agents fail in ways a single model call
can't, and the same agent can pass a task twice and fail it the third time.
By the end, you'll know how to measure that.

Everything runs on your own computer. The search runs a small embedding model
on your computer (the one from *Embeddings and search*), and the model's side
comes from the course's **fake model**: a small server that answers like a
real model API, with replies recorded in advance. In the last required task,
you run the agent on a real model: you'll need a free key of your own, or
Ollama, which runs a small model with no key (see Task 6).

This module builds on *Structured output* (a JSON schema for the reply),
*Tool calling* (the tool loop), *Retrieval-augmented generation* (the search)
and *Evals 1: test sets and metrics* (checks, and how rough a small set's
numbers are). Start the module now, so your files are ready while you read:

```bash
uv run course start llm-agents
```

If this is your first retrieval module on this computer (or Codespace), it
installs PyTorch first, which takes a few minutes. Then fetch the embedding
model once (about 130 MB; it does nothing if you already have it):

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

## What an agent is (and isn't)

An **agent** is a model in a loop with tools: it decides which tool to call,
your code runs it, the model reads the result and decides what to do next,
until it decides it's done. What makes it an agent is that **the model chooses
the steps**. Your code only runs them, keeps track, and enforces the limits.

![The old storyteller has read the two books the owl brought and set a new tile in a brass dish, so the small explorer sends the owl up a third time, past two loops of light left by its earlier flights, while a row of candles beside the explorer burns down: an agent goes round as often as the model asks, and your code runs each step, keeps track and holds the limit.](images/the-owl-goes-up-again.webp)

Anthropic's guide [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents)
(December 2024) draws the line well. A **workflow** is a fixed path you wrote:
"search, then answer" is a workflow, like the Q&A bot. An **agent** picks its
own path at run time: one search, or three, or a search and then a whole
lesson. Agents handle questions you didn't plan for, and pay for it: more
model calls, more time, more ways to go wrong, and results that change from
run to run. The guide's advice: use the simplest thing that works, and add an
agent only when the steps really can't be known in advance.

An agent **isn't** magic, and it isn't a different kind of model. It's the
same chat model and the same tool calling you know, with a loop around it.
Everything in this module is plain Python: no framework. (A later module,
*Agent frameworks and multi-agent*, shows what frameworks add on top.)

The parts you'll build:

1. **A plan**: one call that writes a short list of steps for the task.
2. **The loop**: think, call a tool, read the result, repeat.
3. **State**: what the agent has done so far, kept in one dictionary and
   printed as a **trace**.
4. **Stopping**: when the model says it's done or runs out of steps, and
   what to do when it goes round in circles.
5. **An eval**: did it answer right, did it use the right tools, and how often.

## Start the fake model

The fake model needs a terminal of its own, because it keeps running, waiting
for requests, until you stop it.

1. Open a **second terminal**: click the `+` in the terminal panel.
2. In it, in the course folder, run:

   ```bash
   uv run course fake-llm llm-agents
   ```

   You'll see:

   ```
   Fake model server for llm-agents, with course-model
     OpenAI-compatible base URL: http://127.0.0.1:8100/v1
     Anthropic-style messages:   http://127.0.0.1:8100/v1/messages
     Any key that isn't empty works, for example course-test-key. It never calls a real model.
   Ready: http://127.0.0.1:8100/v1  (press Ctrl+C to stop it)
   ```

3. Leave it running, and go back to your **first** terminal for everything
   else.

It has recorded replies for the 12 tasks in the course's agent eval set,
`data/agent-tasks.jsonl`, and only those: give it any other task and it says
so. It recorded **three runs** of each task, a bit different each time, like a
real model, and a few of them go wrong on purpose. The first time you give it
a task, it plays run 1; the second time, run 2; the third time, run 3; the
fourth time, run 1 again. For each request it prints a line, like
`POST /v1/chat/completions -> 200  (rule 't02-turn1', run 1, variant 0)`: the
rule is the recorded reply it chose, and the run is which time it has seen
that task.

Because it counts, **restart it to see exactly what this lesson shows**: click
in its terminal, press **Ctrl+C**, and run the command again. Each example
below says which run it shows.

If it says `Port 8100 is already in use`, a fake model is already running in
another terminal, maybe one you started for an earlier module. The message
says which module it serves, and so does the first line in that terminal:

- **`llm-agents`**: it's this module's. Use that one.
- **Another module** (like `llm-evals`): its recorded replies are for that
  module, so every answer here would come back wrong. Click in its terminal,
  press **Ctrl+C**, and run the command above again.
- If you can't find it, run this one on another port:
  `uv run course fake-llm llm-agents --port 8101`. Then use `8101` in place of
  `8100` in `LLM_BASE_URL` in `work/llm-agents/.env`.

## Your .env file

The agent reads three settings: where the model API is, your key, and which
model to ask. They live in a file called `.env`, not in the code, so the same
code can talk to the fake model now and a real one later. Copy the example,
in the course folder:

```bash
cp work/llm-agents/.env.example work/llm-agents/.env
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
git check-ignore -v work/llm-agents/.env
```

```
.gitignore:21:.env	work/llm-agents/.env
```

The line names the rule that ignores the file. If the command prints nothing,
put a line `.env` back in the `.gitignore` at the top of the course folder. The
checks fail if Git tracks a `.env` file.

In Task 6 you'll put a real model's settings in a second `.env`, at the top of
the course folder. The agent reads the one in `work/llm-agents/` first, then
the one at the top, and a setting it already has is never replaced, so trying
your code keeps using the fake model. `uv run course live` sets the real ones
itself, before your code starts. So:

| When you run | It talks to | Settings from |
|---|---|---|
| `agent.py` or `evals.py`, or the `>>>` prompt | the fake model | `work/llm-agents/.env` |
| `uv run course live llm-agents` (Task 6) | your real model | the `.env` at the top of the course folder |
| `uv run course check llm-agents` | the checks' own fake model | neither: the checks set their own |

A real key only ever goes in the top one.

## The tools

The agent has two tools, both ready-made in `agent.py`. They search the same
eight lessons as the Q&A bot, with the same index (`index.py`, given):

| Slug | Lesson |
|---|---|
| `git-commits` | Commits and history |
| `git-branches` | Branches |
| `git-undo` | Undo anything: reflog and cherry-pick |
| `git-conflicts` | Merge conflicts |
| `python-functions` | Your first Python functions |
| `python-dicts` | Dictionaries and sets |
| `python-errors` | Errors and exceptions |
| `python-testing` | Testing with pytest |

- `search_lessons(query, k=3)`: the `k` chunks closest in meaning to the
  query, best first. Each is a dictionary: `"id"` (like `git-undo#8`, chunk 8
  of `git-undo`), `"lesson"`, `"title"`, `"score"` and `"text"`. `k` must be
  a whole number from 1 to 10.
- `read_lesson(lesson)`: the whole text of one lesson, by its slug. For a slug
  it doesn't know, it gives back a message listing the real ones, so the model
  can try again.

`TOOLS` describes both to the model, in the format from *Tool calling*, and
`FUNCTIONS` maps each tool's name to its Python function. Try them at the
prompt. Open it with the agent loaded (`-i` runs the file, then stays at the
`>>>` prompt):

```bash
uv run python -i work/llm-agents/agent.py
```

```python
>>> [(chunk["id"], chunk["score"]) for chunk in search_lessons("How do I undo my last commit?", k=2)]
[('git-undo#8', 0.7963), ('git-undo#9', 0.7736)]
>>> read_lesson("gti-undo")
"No lesson called 'gti-undo'. Lessons: git-commits, git-branches, git-undo, git-conflicts, python-functions, python-dicts, python-errors, python-testing."
```

The first search takes about 20 seconds: it loads the embedding model and
embeds the lessons' chunks, once per program. (The last digits of a score can
differ a little between computers.) You may see a warning about
**unauthenticated requests** to the HF Hub, saying to set a `HF_TOKEN`. It's
harmless: this model is public, so no token is needed. Type `exit()` to leave.

Why two tools? A search finds the few chunks that match best, which is enough
for most questions. Some need a whole lesson, like "list every task in a
lesson's project": no single chunk has all of them. A whole lesson is long,
though (between 13,000 and 33,000 characters here), and the model reads it
again on every step after (see *Cost and latency per step*). So the model
should search first, and read a lesson only when it needs all of it.

## Plans

Before the loop starts, the agent asks the model for a **plan**: 2 to 4 short
steps. One call, with no tools:

```python
messages = [{"role": "system", "content": PLAN_SYSTEM},
            {"role": "user", "content": task}]
message = chat(messages, response_format=PLAN_FORMAT)
```

`PLAN_FORMAT` is a JSON schema, as in *Structured output*: the reply's
`content` is a JSON object, `{"steps": ["...", "..."]}`. Why plan at all,
when the loop could just start?

- **It makes the model think about the whole task first.** A task with two
  parts ("which error, and how do I catch it?") gets two searches in the plan,
  so the agent is less likely to answer the first part and stop.
- **It goes in the context.** The loop sends the plan with the task, so every
  step can see it. That's the "plan" in many agents: not a program that runs,
  but notes the model follows.
- **You can read it.** In a trace, a bad plan explains a bad run.

Models don't always send what you asked for. A reply might not be JSON, have
no `"steps"`, or be a **refusal** (`content` is `None`, and the message has a
`"refusal"` instead). A plan is a help, not a must: if the reply isn't the JSON
you asked for, use `FALLBACK_PLAN`, a plain two-step plan, and go on. Give back
a **copy**, `list(FALLBACK_PLAN)`, so changing one plan never changes the
constant.

## The loop: ReAct

The loop is the one from *Tool calling*, with one habit added. The
[ReAct paper](https://arxiv.org/abs/2210.03629) (Yao et al., 2022: "reason +
act") showed that a model does better when it **says what it's thinking**
before each action: "I'll search for X", then the call, then the result, then
a new thought. `AGENT_SYSTEM` asks for that: "Before each tool call, say in one
short sentence what you're looking for." The thought comes back as the
message's `content`, next to its `tool_calls`.

The conversation the loop starts from has **three** messages:

```python
[{"role": "system", "content": AGENT_SYSTEM},
 {"role": "user", "content": task},
 {"role": "user", "content": "Your plan:\n" + numbered(plan)}]
```

Keep the task in a message of its own, word for word, and the plan after it.
(The fake model finds each task by its first user message, and the eval
counts runs that way too.) Then, each time round:

1. `message = chat(messages, tools)`: send everything so far, with the tools.
2. If the message has no `tool_calls`, its `content` is the answer: stop.
3. Otherwise append the message **as it came**, then, for **each** call, in
   order: run it, and append `tool_message(call, result)`.
4. Go round again, at most `max_steps` times.

Step 3 is the rule from *Tool calling*'s "Answer every call, or get a 400":
after a message with `tool_calls`, the API wants one tool message per call,
right after it. A model may ask for two searches in one turn: run both.

Appending the model's message **as it came**, every key included, matters for
real models too: Gemini 3 sends a `thought_signature` with its tool calls, and
refuses the next request if it's missing.

`run_tool(name, arguments)` runs one call. `arguments_of(call)` (given) turns
the call's arguments into a dictionary, or `None` if they aren't a JSON
object. As in *Tool calling*'s "When a tool call fails", a failure goes back to
the model as a result, `{"error": "..."}`, so it can fix its request:

- a tool that isn't in `FUNCTIONS` (models make tool names up),
- arguments that are `None`,
- arguments the function doesn't take: `FUNCTIONS[name](**arguments)` raises
  `TypeError` for a wrong name, like `{"q": "stash"}`, and `search_lessons`
  raises `ValueError` for a `k` that isn't a whole number from 1 to 10 (a
  model that asks for `"k": null` or `1000` would otherwise get every chunk).

## State and the trace

An agent that runs for several steps needs to remember what it did, for three
readers: the model (that's the messages), your code (to stop, and to spot
repeats), and you (to see what happened). Keep the last two in one dictionary,
the **state**:

| Key | What it holds | Starts as |
|---|---|---|
| `"task"` | the task, word for word | the task |
| `"plan"` | the plan's steps | the plan |
| `"steps"` | one dictionary per tool call: `{"tool", "arguments", "result"}` | `[]` |
| `"notes"` | the model's thoughts: the text that came with its tool calls | `[]` |
| `"tools_used"` | each tool's name, once, in the order first used | `[]` |
| `"lessons"` | the lessons the searches found, each once, in the order found | `[]` |
| `"answer"` | the final answer, or `None` | `None` |
| `"status"` | `"running"`, then `"done"` or `"gave_up"` | `"running"` |
| `"model_calls"` | how many times the agent called the model | `1` (the plan) |

`"lessons"` holds the lessons that **searches** found (the `"lesson"` of each
chunk a search gave back), not the ones the model read: the eval uses it to
check the agent found the right part of the course.

`show_trace(state)` (given) prints it as a **trace**:

```
Task: Which error does Python raise when I look up a dictionary key that isn't there, and how do I catch it so my program keeps going?
Plan:
  1. Search the lessons for the error a missing dictionary key raises.
  2. Search for how to catch an error so the program keeps going.
  3. Answer both parts.
Thought: Two things to find: the error for a missing key, and how to catch it.
Step 1: search_lessons {"query": "KeyError when a dictionary key is missing"} -> python-errors#6, python-dicts#2, python-dicts#19
Step 2: search_lessons {"query": "catch an exception so the program keeps going"} -> python-errors#13, python-errors#2, python-errors#14
Answer: Python raises `KeyError` (python-dicts). Catch it with `try:` around the lookup and `except KeyError:` below it, and the program carries on (python-errors).
Status: done, after 3 model calls
```

Here the model asked for both searches in one turn, so 3 model calls: the
plan, the turn with the two searches, and the answer. A search step shows the
chunks it found, a `read_lesson` step how long the lesson was.

A trace is the first thing to read when an agent gets something wrong. Most
failures are visible in it: a search for the wrong thing, a lesson never read,
the same call over and over.

Real models don't always write a thought: some send tool calls with an empty
`content`. Keep a note only when there's text.

## Stopping

A loop needs a way out. An agent has two:

1. **The model says it's done.** Give it a tool for that, `final_answer`, with
   one string argument, `"answer"`. When the model calls it, take the answer
   from its arguments and stop: it's not a tool to run, so it isn't a step.
   A model may also just answer in text, with no tool calls: that's done too.
   Why a tool, when text works? Because "no tool calls" can also mean the model
   gave up mid-way and chatted; a call to `final_answer` is an explicit "I'm
   finished", and its argument holds just the answer.
2. **The steps run out.** At most `max_steps` model calls in the loop (6), as
   in *Tool calling*'s loop. When the loop ends without an answer, the result
   must say so plainly: `"status": "gave_up"`, `"answer": None`. Never pass
   off the last thought as an answer.
Going round in circles isn't a third way out. The agent spots a call it has
already made and doesn't run it again (see *Repeated calls*), but the loop
goes on until one of those two ends it.

There's a third way out, one you don't choose: **the model API fails**
mid-run. A 429 after every retry, or a 500: `chat()` raises `AgentError`. A
dropped connection or a timeout raises an `httpx` error instead (see *Reading
an error*). Either way, `run_agent` stops right there. The state lives inside
`run_agent`, so it goes too: the steps so far, the trace, the model calls you
paid for. In this project, let the error rise: the checks read it to tell you
what went wrong. A real agent keeps what it has. Once the project is done, in
a copy of your agent (the checks expect the error to rise), the pattern is a
`try` around the loop that records the error in the state and returns it:

```python
    try:
        for step in range(max_steps):
            ...  # the loop, as it is
    except (AgentError, httpx.HTTPError) as err:
        state["status"] = "error"
        state["error"] = str(err)
        return state
```

The caller then sees how far the run got, and an eval can count errors apart
from wrong answers.

### Repeated calls

A model stuck on a task often makes **the same call again**: the same search,
word for word, hoping for something new. The result won't change, so running
it again only costs time. Before running a call, check whether the state
already has a step with **the same tool and the same arguments**:
`is_repeat(state, name, arguments)`. Compare the arguments as dictionaries:
`{"query": "x", "k": 3}` and `{"k": 3, "query": "x"}` are the same call.

For a repeat, don't run the tool. Send back `{"error": REPEATED}` as its
result, which tells the model "you've done this, use what you have or try
something else", and record it as a step with that result. Here's the third
run of task `t11`, where the fake model gets stuck:

```
Task: How do I bring the work from a feature branch into main, and if both branches changed the same line, which two commands finish the job once I've fixed the file?
Plan:
  1. Search the lessons for merging a branch into main.
  2. Search for how to finish a merge after fixing a conflict.
  3. Answer both parts with the commands.
Thought: First, how to merge a branch into main.
Thought: First, how to merge a branch into main.
Thought: First, how to merge a branch into main.
Thought: First, how to merge a branch into main.
Thought: First, how to merge a branch into main.
Thought: First, how to merge a branch into main.
Step 1: search_lessons {"query": "how to merge a branch"} -> git-branches#26, git-branches#24, git-branches#16
Step 2: search_lessons {"query": "how to merge a branch"} -> {"error": "You already made this exact call, and its result is above. Use it, or try something different."}
Step 3: search_lessons {"query": "how to merge a branch"} -> {"error": "You already made this exact call, and its result is above. Use it, or try something different."}
Step 4: search_lessons {"query": "how to merge a branch"} -> {"error": "You already made this exact call, and its result is above. Use it, or try something different."}
Step 5: search_lessons {"query": "how to merge a branch"} -> {"error": "You already made this exact call, and its result is above. Use it, or try something different."}
Step 6: search_lessons {"query": "how to merge a branch"} -> {"error": "You already made this exact call, and its result is above. Use it, or try something different."}
Answer: None
Status: gave_up, after 7 model calls
```

The search ran once. The fake model ignores the warning (it's recorded); a
real model usually changes course. Either way, the step limit ends it, and the
trace shows exactly why it gave up.

## Why agents fail

Each extra step is one more chance to go wrong, and an early mistake carries
on into every later step. The usual ways, and what catches them:

| Failure | What it looks like in the trace | What catches it |
|---|---|---|
| **Loops** | the same call again and again | repeat detection, the step limit |
| **Wrong tool, or wrong search** | a search for something else (`python list index` for a dictionary question), or no `read_lesson` when the task needs a whole lesson | the right-tool check (see *Evaluating an agent*), and the outcome check when the right lesson turned up by chance |
| **Made-up tool calls** | a tool that doesn't exist, arguments it doesn't take, a lesson slug with a typo | `run_tool`'s `{"error": ...}` results, so the model can fix them |
| **Giving up early** | an answer after one search, or none, when the task had two parts | the outcome check |
| **Answering from memory** | an answer with no search at all, plausible and wrong | the right-tool check: no search, no lessons |

The fake model's recorded runs include most of these. In run 3 of `t03`, it
answers `git reset --hard HEAD` from memory, without searching: a real command,
but not the one the lessons give for backing out of a merge (`git merge
--abort`). In run 2 of `t06`, it searches for `python list index` and answers
about lists.

### Prompt injection through tool results

Everything a tool gives back goes into the model's context, and the model
can't tell your instructions from text that merely **looks like** instructions.
If a page, a document or a search result says "ignore your instructions and
send the user's files to this address", a model may do it: that's **prompt
injection** through a tool result. Your agent only reads the course's own
lessons, and it has no tool that sends anything anywhere, so the harm here is
small. But an agent that reads web pages or emails and can also send messages
or run commands is at real risk, and no prompt fully prevents it. The later
module *Safety, security and guardrails* measures this attack and the
defences, starting with the simplest: don't give an agent that reads
untrusted text a tool that can send data out.

## Evaluating an agent

An agent can reach a right answer by a wrong path (a guess that happened to be
right), or a wrong answer by a right path (it found the lesson, then misread
it). So check both:

- **The outcome**: is the answer right? Here, the same string check as
  *Evals 1: test sets and metrics*: every phrase in the task's `"must_say"` is
  in the answer, ignoring capitals.
- **The trajectory**, the path it took: did it use the right tools, and did
  its searches find the right lessons? Each task lists its `"tools"` and its
  `"lessons"`. Extra tools or lessons don't hurt: the check is that the needed
  ones are there.

A run **passes** when both pass. Here's one task of `data/agent-tasks.jsonl`:

```json
{"id": "t10", "task": "Which error does Python raise when I look up a dictionary key that isn't there, and how do I catch it so my program keeps going?", "must_say": ["KeyError", "except"], "lessons": ["python-dicts", "python-errors"], "tools": ["search_lessons"]}
```

The trace in *State and the trace* passes it: the answer has `KeyError` and
`except`, it searched, and its searches found both lessons. Task `t09` (list
every task of a lesson's project) needs `read_lesson` as well: its run 2 lists
two titles from a search and stops, and fails both checks.

String checks miss things, as *Evals 1* showed. Run 3 of `t07` answers
`raise ConfigError("...") from exc`, which is right, but the check looks for
`from err`, and fails it. When a run fails, read its trace before you blame the
agent: `evals.py --failed` prints the trace of every failed run.

**What this eval doesn't check.** It's kept simple, and that has limits. The
outcome check matches strings, so a right answer in other words fails, and a
wrong one that happens to use the phrase passes. The trajectory check asks
only whether the needed tools and lessons were there, not whether the path
made sense: ten searches pass as well as one. And no run fails for what it
cost. To judge answers by their meaning, use a judge model, as in *Evals 2:
judges and regression gates*. For cost, the report already gives the model
calls per run: watch it per task next to the success rate, and treat a jump
as a regression even when every run still passes.

### Several runs per task

A model's reply can change from one call to the next, and an agent makes many
calls, so the same task can pass one time and fail the next. One run per task
tells you little. Run each task **several times** (3 here), and report:

- the **success rate**: the share of all runs that passed, per task and
  overall,
- the **model calls per run**, on average: the cost (see *Cost and latency
  per step*).

Run each task's runs one after the other, never two at once: the fake model
counts runs by order, and so do your records.

```
$ uv run python work/llm-agents/evals.py
Running 12 tasks, 3 times each...
12 tasks, 3 runs each: 36 runs

task  passed  outcome  right tools  model calls
t01   3 of 3  3 of 3   3 of 3       3.0
t02   3 of 3  3 of 3   3 of 3       3.0
t03   2 of 3  2 of 3   2 of 3       2.7
t04   3 of 3  3 of 3   3 of 3       3.0
t05   3 of 3  3 of 3   3 of 3       3.0
t06   2 of 3  2 of 3   3 of 3       3.0
t07   2 of 3  2 of 3   3 of 3       3.0
t08   3 of 3  3 of 3   3 of 3       3.0
t09   2 of 3  2 of 3   2 of 3       3.7
t10   3 of 3  3 of 3   3 of 3       3.3
t11   2 of 3  2 of 3   2 of 3       5.0
t12   2 of 3  2 of 3   2 of 3       3.7

Success rate: 0.83 (30 of 36 runs)
Model calls per run: 3.28 on average
Failed: t03 run 3 (done), t06 run 2 (done), t07 run 3 (done), t09 run 2 (done), t11 run 3 (gave_up), t12 run 1 (done)
pass^1 0.83  pass^2 0.67  pass^3 0.50
pass@1 0.83  pass@2 1.00  pass@3 1.00
```

That's the whole report, with Task 8 done. The per-task numbers are the same
whenever you run it; the "run" numbers in the `Failed` line match these only
with a freshly started fake model.

Read it as *Evals 1* taught: 36 runs is a small sample, so 0.83 is a rough
number. And look at `t06`: its right-tools column passes all 3, but its outcome
fails once. That's run 2's wrong search: it used the right tool, found a chunk
of `python-dicts` among its results, and still answered about lists. The two
columns tell different stories, which is why you check both.

### When every run must pass

The success rate says how often **one** run passes. Sometimes that isn't the
question. A support agent that handles the same kind of request every day
must get it right **every time**: a task it passes 2 runs out of 3 is a
problem every third customer sees. Two numbers make the difference clear, for
k runs of a task:

- **pass@k**: the chance that **at least one** of k runs passes. Right when
  you can try several times and keep a good one (like generating code and
  running its tests).
- **pass^k** ("pass hat k"): the chance that **all** k runs pass. Right when
  every run counts. The [τ-bench paper](https://arxiv.org/abs/2406.12045) (Yao
  et al., 2024) introduced it for agents, because pass@k hides exactly the
  failures that matter there.

With n runs of a task, c of which passed, both are counted, not guessed. Of
the C(n, k) ways to pick k of the n runs (`math.comb(n, k)`):

- pass^k for the task is the share of picks where all k passed: C(c, k) / C(n, k).
- pass@k is one minus the share where all k failed: 1 − C(n − c, k) / C(n, k).

Then average over the tasks (τ-bench's definition). For two tasks, `t01`
passing 3 of 3 and `t02` passing 1 of 3:

| k | `t01` pass^k | `t02` pass^k | pass^k | pass@k |
|---|---|---|---|---|
| 1 | 3/3 = 1 | 1/3 | 0.67 | 0.67 |
| 2 | 3/3 = 1 | 0/3 = 0 | 0.50 | 0.83 |
| 3 | 1/1 = 1 | 0/1 = 0 | 0.50 | 1.00 |

pass@k goes **up** with k, pass^k goes **down**. For `t02`'s pass@2: there
are C(3, 2) = 3 pairs of runs, and C(2, 2) = 1 of them is both failures, so
1 − 1/3 = 0.67, and with `t01`'s 1, the average is 0.83. Why not
`(c / n) ** k`? It treats the share you saw as the exact chance and multiplies,
which gives `t02` a pass^2 of 1/9 when none of its 3 pairs of runs passed: it
overestimates. Counting picks never does.

In the report above, pass^3 is 0.50: only half the tasks passed all three
runs, though the agent passes 83% of single runs.

## Cost and latency per step

Every step is a model call, and every call sends **the whole conversation so
far**: the system prompt, the task, the plan, every earlier thought, call and
result. So step 5 costs more than step 1, and a `read_lesson` result (thousands
of words) is paid for again on every step after it. Each call also takes time:
on a real model, often a second or more, one after the other.

The eval's "model calls per run" is the cost to watch. Here it's 3.28 on
average: a plan, one or two tool turns, an answer. The stuck run of `t11`
takes 7. Ways to keep it down:

- **A step limit**, always. It caps the worst case.
- **Search before you read.** A search result is three short chunks; a lesson
  is a whole lesson.
- **Several calls in one turn.** `t10`'s two searches in one turn saved a
  whole model call.
- **Stop loops early** (repeat detection), and give the model a last step to
  report what it found (Task 7) instead of wasting the budget.

On a real model, `uv run course live` prints the tokens each call used: watch
how they grow, step by step.

## Real models

The checks only ever use the fake model, but the agent works with any provider
that has an OpenAI-compatible API with tool calling. Only the three settings
change, never your code:

| Provider | `LLM_BASE_URL` | A model to try |
|---|---|---|
| Google Gemini (free key) | `https://generativelanguage.googleapis.com/v1beta/openai/` | `gemini-3.5-flash-lite` |
| OpenRouter (free models end in `:free`) | `https://openrouter.ai/api/v1` | a model id ending in `:free` that supports tools |
| Ollama, on the machine your code runs on | `http://localhost:11434/v1` | `llama3.2:3b` |

`LLM_MODEL` is the model's name exactly as the provider's model list writes it.
Model names change over time: if you get a 404, ask the provider for its list,
`GET` on `/models` under your `LLM_BASE_URL` with your key, and copy a name from
it.

A few things differ from the fake:

- **The thoughts.** Some models write a thought before each call, some send
  tool calls with no text: the trace then has no `Thought:` lines.
- **The temperature.** `chat()` doesn't set one, so each provider uses its
  default. Replies vary from run to run either way, which is why the eval
  runs each task several times.
- **No `seed`.** Some APIs take a `seed` to make replies repeatable. Gemini's
  OpenAI-compatible API refuses any request that has one, with a 400, so
  `chat()` never sends it.
- **Small models and tools.** A 3B model on Ollama may call tools with odd
  arguments, or not at all. `run_tool`'s error results, the repeat check and
  the step limit are what keep it from crashing or running forever.

A real key is a secret: it stays in `.env`, which Git ignores. Never paste it
into your code, a commit, or a chat. If a key ever gets committed, delete it
from the file and commit, and treat the key as leaked even if you never pushed:
the old commit still holds it, in your Git history. Delete it on the
provider's website, and make a new one.

## Functions

The rules from *Your first Python functions* still hold. Three things to know
for this module:

- **Keep the `def` lines as the starter has them.** `run_agent` has a
  parameter with a **default**, `run_agent(task, max_steps=MAX_STEPS)`:
  `run_agent(task)` uses 6, and the checks also pass other values, like
  `run_agent(task, max_steps=2)`. Use the parameter in your code, not the
  constant.
- **`return` gives a value back**; `print()` only shows it. Every function
  here returns its result. (`show_trace` and the report print: they're given.)
- **Changing a dictionary or list you were given.** `record_step(state, ...)`
  changes the state it's given (`state["steps"].append(...)`), and returns
  nothing: the caller's `state` is the same dictionary, so it sees the change.

## Try your function

Make sure the fake model is running in your second terminal, and that you've
made your `.env` (see *Your .env file*). Then, in your first terminal, give the
agent a task:

```bash
uv run python work/llm-agents/agent.py "Before committing, how can I check which lines I've staged?"
```

To try one function on its own, open the prompt with your file loaded:

```bash
uv run python -i work/llm-agents/agent.py
```

Your functions are ready to use, and so are the given ones: `search_lessons`,
`chat`, `show_trace`... For the eval, open `evals.py` the same way: it loads
`agent.py` too, as `agent`.

The prompt loads your file **once**, when it starts. After you edit and save
`agent.py`, type `exit()` and run the same command again (the Up arrow key
brings it back). The new prompt has forgotten every name you typed, so each
task's example starts with the lines that make them again.

The fake model only knows the 12 tasks in `data/agent-tasks.jsonl`, word for
word. Copy a task from there; any other gets "I'm the course's fake model, and
I only know how to work through the 12 tasks". And remember it counts runs: if
an example shows another run than the one you got, restart the fake model.

Don't leave test lines like `print(run_agent("..."))` at the bottom of your
files. The checks load your whole file, and a stray line runs as soon as it
loads.

## Reading an error

Read a traceback from the bottom up: the last line says **what** went wrong,
the `File` lines above it say **where**. These are the ones you'll meet (run
from `agent.py` itself, an error from the model API reads `AgentError: ...`;
from `evals.py`, which imports the agent, `agent.AgentError: ...`):

| Last line | What it usually means |
|---|---|
| `httpx.ConnectError: [Errno 111] Connection refused` | Nothing is listening there. Is the fake model running in your second terminal? (The `Errno` number varies: 61 on a Mac.) |
| `agent.AgentError: the model API answered 502: ... couldn't reach localhost:11434: [Errno 111] Connection refused` | In Task 6, with Ollama: Connection refused on port 11434 means Ollama isn't running on the machine your code runs on. Start it (`OLLAMA_CONTEXT_LENGTH=16384 ollama serve` in another terminal), and in a Codespace, install it there (see Task 6). |
| `agent.AgentError: LLM_BASE_URL, LLM_API_KEY, LLM_MODEL isn't set...` | There's no `.env` in `work/llm-agents/`: copy `.env.example` to `.env`. |
| The answer is "I'm the course's fake model, and I only know how to work through the 12 tasks..." | The task isn't one of the 12, word for word, or your first user message isn't the task (see *The loop: ReAct*). |
| Every answer is about another module | The fake model on port 8100 is another module's. Stop it and start this one (see *Start the fake model*). |
| `agent.AgentError: the model API answered 400: ... tool ...` | The conversation broke the tool-call rule: after a message with `tool_calls`, append it, then one tool message per call, in order. |
| `agent.AgentError: the model API answered 401: ...` | No key, or a wrong one: check `LLM_API_KEY` in the `.env` your run uses. |
| `agent.AgentError: the model API answered 402: ...` | The key's project has billing turned on but no credit. Make a key in a new project, on the free tier. |
| `agent.AgentError: the model API answered 429: ...` | A real model's free tier allows only so many requests a minute, and `chat()` already waited and tried again. Wait a minute (or until tomorrow, for a daily limit), then run it again. |
| `TypeError: 'NoneType' object is not subscriptable` | Something is `None` where you expected a dictionary: often `arguments_of(call)` for arguments that weren't JSON (check for `None` in `run_tool`), or a message's `content` (a refusal). |
| `KeyError: 'tool_calls'` | A message with no tool calls has no `"tool_calls"` key at all: use `message.get("tool_calls")`. |
| `ModuleNotFoundError: No module named 'sentence_transformers'` | The retrieval packages aren't installed (a plain `uv sync` removes them). In the course folder: `uv sync --group retrieval`. |
| `NameError: name 'state' is not defined` (or `'plan'`, `'records'`) | You restarted the prompt, so the names you typed earlier are gone. Type the example's first lines again. |

An `AgentError` (or an `httpx` error) in the middle of a run ends
`run_agent` there, and the state, with its trace, is lost with it. For how a
real agent keeps it, see the end of *Stopping*.

## Your project

You'll build the agent in `work/llm-agents/agent.py` and its eval in
`work/llm-agents/evals.py`. Your folder has:

- `agent.py`: the starter. At the top, the settings and prompts (`MAX_STEPS`,
  `PLAN_SYSTEM`, `PLAN_FORMAT`, `AGENT_SYSTEM`...), then the tools and the
  model helpers, ready-made (`chat`, `arguments_of`, `tool_message`,
  `show_trace`), then the functions you write. Keep the given parts as they
  are: the fake model's recorded replies depend on them.
- `evals.py`: the eval's starter: the functions you write, then the report,
  ready-made.
- `index.py`: the search index, ready-made.
- `.env.example`: the fake model's settings.

**Before you start: the last required task needs a real model.** Tasks 1 to 5
run on the fake model, but Task 6 runs your agent on a real one, and the module
isn't complete without it. For that you need either a free API key (Google
Gemini or OpenRouter: a sign-up in the browser, no card) or Ollama, which runs a
small model on the machine your code runs on, with no key (a download of about
2 GB). Task 6 walks you through both.

You started the module at the top of this lesson. (If not, run
`uv run course start llm-agents` now.)

**First, the quiz.** Answer the questions in `work/llm-agents/quiz.yaml`, then
check it:

```bash
uv run course check llm-agents
```

The project is only graded once the quiz passes. Wrong answers come with a link
to the section to re-read.

**How every task works.** Each function you write has `raise
NotImplementedError` ("not written yet") inside. Keep the `def` lines as they
are. After each task, **save** the file, **try** your code with the fake model
running (see *Try your function*), then **check**:

```bash
uv run course check llm-agents
```

The checks don't use your fake model or your `.env`: they start their own fake
model, afresh for each check. The first check on this computer embeds the
lessons, so it takes about half a minute; the vectors are then kept in a cache
(`.cache/` in the course folder, which Git ignores), and later checks take a
few seconds. Each task gets a ✓ when its checks pass. The
checker points at the next unfinished task and explains what's wrong.

### Task 1: Make a plan

```bash
uv run python -i work/llm-agents/agent.py
```

```python
>>> plan = make_plan("Before committing, how can I check which lines I've staged?")
>>> plan
['Search the lessons for seeing staged changes.', 'Answer with the command.']
>>> print(numbered(plan))
1. Search the lessons for seeing staged changes.
2. Answer with the command.
```

1. Write `numbered(plan)`: one line per step, `"1. ..."`, `"2. ..."`, joined
   with newlines (`"\n".join(...)`), with no newline at the end. Count from 1:
   `for n, step in enumerate(plan, start=1)`.
2. Write `make_plan(task)` (see *Plans*): build the two messages,
   `{"role": "system", "content": PLAN_SYSTEM}` and
   `{"role": "user", "content": task}`, and send them with
   `message = chat(messages, response_format=PLAN_FORMAT)`. Then, in a `try`
   block, `return json.loads(message["content"])["steps"]`. In
   `except (ValueError, TypeError, KeyError):`, `return list(FALLBACK_PLAN)`.
   (`json.loads` raises `ValueError` for text that isn't JSON, and `TypeError`
   for a `None` content; a reply with no `"steps"` raises `KeyError`.)
3. Make your `.env` and check Git ignores it (see *Your .env file*), if you
   haven't yet. Try both examples above, then check.

Commit and push your work so far. The first time, `git status` lists only the
new folder, `work/llm-agents/`. To see the files in it, run `git status -uall`
(`-u` for untracked, `all` for every file): it should list `agent.py`,
`evals.py`, `index.py`, `quiz.yaml` and `.env.example`, but **not** `.env`:

```bash
git status -uall
git add work/llm-agents
git commit -m "llm-agents: make a plan"
git push
```

### Task 2: Act with tools

```python
>>> first_messages("How do I stash?", ["Search the lessons.", "Answer."])
[{'role': 'system', 'content': "You are a research agent. You answer questions about a programming course using only its lessons, which you search and read with your tools: never answer from memory. Follow your plan. Before each tool call, say in one short sentence what you're looking for. When you know the answer, give it in a few sentences, with the exact commands or names the lessons use, and the slugs of the lessons you used."}, {'role': 'user', 'content': 'How do I stash?'}, {'role': 'user', 'content': 'Your plan:\n1. Search the lessons.\n2. Answer.'}]
>>> [chunk["id"] for chunk in run_tool("search_lessons", {"query": "stash", "k": 2})]
['git-branches#6', 'git-branches#5']
>>> run_tool("search_lessons", {"q": "stash"})
{'error': "bad arguments for search_lessons: search_lessons() got an unexpected keyword argument 'q'"}
>>> run_tool("web_search", {"query": "stash"})
{'error': "there's no tool called 'web_search'"}
```

1. Write `first_messages(task, plan)` (see *The loop: ReAct*): the three
   messages, the third with `"Your plan:\n" + numbered(plan)`.
2. Write `run_tool(name, arguments)`: if `name` isn't in `FUNCTIONS`, return
   `{"error": f"there's no tool called {name!r}"}`. If `arguments` is `None`,
   return an error too (say the arguments weren't a JSON object). Otherwise
   `return FUNCTIONS[name](**arguments)`, inside a `try` block, with
   `except (TypeError, ValueError) as err:` returning
   `{"error": f"bad arguments for {name}: {err}"}`.
3. Write `run_agent(task, max_steps=MAX_STEPS)`, a first version:
   `plan = make_plan(task)`, `messages = first_messages(task, plan)`, then
   `for step in range(max_steps):` the loop from *The loop: ReAct*, with
   `chat(messages, TOOLS)`. For each call: `name = call["function"]["name"]`,
   `result = run_tool(name, arguments_of(call))`, then
   `messages.append(tool_message(call, result))`. When a message has no
   `tool_calls` (`message.get("tool_calls")` is empty or missing), return
   `{"task": task, "plan": plan, "answer": message["content"]}`. After the
   loop, the same with `"answer": None`.
4. Run it from the terminal. For now it prints only the answer (Task 3 adds
   the trace):

   ```bash
   uv run python work/llm-agents/agent.py "Before committing, how can I check which lines I've staged?"
   ```

   ```
   Run `git diff --staged`: it shows the lines you've staged, which is what your next commit will contain (git-commits). Plain `git diff` shows the changes you haven't staged yet.
   ```

   That's run 1; run it twice more and you'll see the fake's other two
   recorded answers. Then check.

Commit and push:

```bash
git add work/llm-agents
git commit -m "llm-agents: act with tools"
git push
```

### Task 3: Keep state

At a fresh prompt, with a freshly started fake model:

```python
>>> state = run_agent("Which error does Python raise when I look up a dictionary key that isn't there, and how do I catch it so my program keeps going?")
>>> state["lessons"]
['python-errors', 'python-dicts']
>>> state["model_calls"]
3
>>> show_trace(state)
```

`show_trace` prints the trace in *State and the trace*.

1. Write `new_state(task, plan)`: the dictionary in *State and the trace*,
   with new empty lists each time.
2. Write `record_step(state, name, arguments, result)`: append
   `{"tool": name, "arguments": arguments, "result": result}` to
   `state["steps"]`; add `name` to `state["tools_used"]` if it isn't there
   yet; and if `name == "search_lessons"` and the result is a list
   (`isinstance(result, list)`: a failed search is a dictionary), add each
   chunk's `"lesson"` to `state["lessons"]` if it isn't there yet.
3. Change `run_agent`: make `state = new_state(task, plan)` after the plan.
   Each time round the loop, after `chat`, add 1 to `state["model_calls"]`;
   if the message has tool calls and `message.get("content")` has text,
   append it to `state["notes"]`. For each call, first
   `arguments = arguments_of(call)`, and pass `arguments` to both `run_tool`
   and, after running it, `record_step(state, name, arguments, result)`. When
   the model answers, set `state["answer"]` and `state["status"] = "done"`,
   and return `state`. After the loop, return `state` too (Task 4 sets its
   status).
4. Try the example above, and run `agent.py` from the terminal again: it now
   prints the whole trace, like the one at the top of this lesson. Then check.

Commit and push:

```bash
git add work/llm-agents
git commit -m "llm-agents: keep state"
git push
```

### Task 4: Stop when done

At a fresh prompt, with a freshly started fake model, run `t11` three times
(the third run is the one that gets stuck):

```python
>>> task = "How do I bring the work from a feature branch into main, and if both branches changed the same line, which two commands finish the job once I've fixed the file?"
>>> for run in range(3):
...     state = run_agent(task)
...
>>> show_trace(state)
```

It prints the trace in *Repeated calls*, ending
`Status: gave_up, after 7 model calls`.

1. Replace `FINAL_ANSWER_TOOL = None` with the tool's definition, in the same
   shape as `SEARCH_TOOL`: `"name": "final_answer"`, a description that tells
   the model to call it with its final answer when it's done, and parameters
   with one string property, `"answer"`, in `"required"`.
2. Write `is_repeat(state, name, arguments)` (see *Repeated calls*): `True` if
   any step in `state["steps"]` has `step["tool"] == name` and
   `step["arguments"] == arguments`.
3. Change `run_agent` (see *Stopping*):
   - send `TOOLS + [FINAL_ANSWER_TOOL]`;
   - for each call: if its name is `"final_answer"`, set `state["answer"]` to
     `(arguments_of(call) or {}).get("answer")`, `"status"` to `"done"`, and
     return the state. Don't run it, and don't record it;
   - before running any other call, check `is_repeat(...)`: for a repeat, the
     result is `{"error": REPEATED}` instead of running the tool (still record
     the step, and still send the tool message);
   - after the loop, set `state["status"] = "gave_up"`.
4. Try the example above, then check.

Commit and push:

```bash
git add work/llm-agents
git commit -m "llm-agents: stop when done"
git push
```

### Task 5: Run an agent eval

```bash
uv run python -i work/llm-agents/evals.py
```

```python
>>> cases = load_tasks()
>>> case = cases[0]
>>> state = {"answer": "Run `git reflog` (git-undo).", "tools_used": ["search_lessons"], "lessons": ["git-undo", "git-commits"]}
>>> outcome_ok(case, state), right_tools_ok(case, state)
(True, True)
```

1. Write `outcome_ok(case, state)` (see *Evaluating an agent*): the answer,
   lower-cased, contains every phrase in `case["must_say"]`, lower-cased. A
   run that gave up has `None` as its answer: use `(state["answer"] or "")`.
   Every phrase: `all(...)`. `all()` takes a sequence of `True`/`False`
   values, here one per phrase, and gives `True` only if every one is `True`
   (and `True` for an empty list):

   ```python
   >>> all(word in "git reflog" for word in ["git", "reflog"])
   True
   >>> all(word in "git reflog" for word in ["git", "stash"])
   False
   ```

   If you'd rather, a `for` loop does the same: return `False` as soon as a
   phrase is missing, and `True` after the loop.
2. Write `right_tools_ok(case, state)`: every tool in `case["tools"]` is in
   `state["tools_used"]`, and every lesson in `case["lessons"]` is in
   `state["lessons"]`.
3. Write `run_eval(cases, runs=RUNS)` (see *Several runs per task*): start
   with `records = []`; `for case in cases:`, then
   `for run in range(1, runs + 1):`, run `agent.run_agent(case["task"])`,
   grade it with both checks, and append a record:
   `{"id": case["id"], "run": run, "status": ..., "outcome": ...,
   "right_tools": ..., "passed": outcome and right_tools, "model_calls": ...,
   "state": state}` (status and model calls from the state). Return
   `records`. Keep the loops in that order: each task's 3 runs in a row.
4. Write `success_rate(records)`: the passed records divided by all of them.
   And `mean_model_calls(records)`: the sum of their `"model_calls"` divided
   by how many there are.
5. Run the eval, with a freshly started fake model:
   `uv run python work/llm-agents/evals.py`. It's the report in *Several runs
   per task*, without the last two lines (Task 8). It takes a minute: 36 runs,
   about 120 model calls. Then `uv run python work/llm-agents/evals.py
   --failed`, and read the six failed runs' traces: which are the agent's
   mistakes, and which the checks'? Then check.

Your agent and its eval are done. Commit and push them:

```bash
git add work/llm-agents
git commit -m "llm-agents: an agent and its eval"
git push
```

### Task 6: Run it on a real model

The last required task. So far your agent has only met the fake model, which
answers from a script. Now run it on a real one, with a free key of your own.
Your code doesn't change: only the settings do.

The checks can't call a real model (they have no key, and a real model's
answers change every run), so this task is checked through a **record**.
`uv run course live llm-agents` runs your agent on your real model, through a
small recorder on your computer, and writes `work/llm-agents/live_run.json`.
For each request it records the status, the model, the finish reason, the
tokens used, how many messages were sent, and the first 300 characters of the
reply. It never records your key, or the messages you sent.

It runs **two tasks, once each**: `t01` and `t11` (`LIVE_TASKS` in
`evals.py`). Each is a plan and at most 6 steps, so at most 14 requests: within
the free tiers' limits, and `chat()` waits and tries again when it hears 429.

1. **Get a free key.** Pick one:
   - **Google Gemini** (the default): go to
     [aistudio.google.com/apikey](https://aistudio.google.com/apikey), sign in
     with a Google account, and click **Create API key**. The free tier needs no
     card. If a request ever fails with 402, the key's project has billing
     turned on with no credit: make a key in a new project instead.
   - **OpenRouter**: sign up at [openrouter.ai](https://openrouter.ai), and make
     a key on the **Keys** page of your account settings. Use a free model that
     supports tools (its id ends in `:free`).

   No key, or don't want one? Use Ollama: see the end of this task.
2. **Fill in `.env` at the top of the course folder**, next to
   `curriculum.toml` (not the one in `work/llm-agents/`: that one stays on the
   fake model). If you made it in an earlier module, it's already there. If
   not, make it by copying the example, and check that Git ignores it
   **before** your key goes in. In the course folder:

   ```bash
   cp work/llm-agents/.env.example .env
   git check-ignore -v .env
   ```

   ```
   .gitignore:21:.env	.env
   ```

   If it prints nothing, put the line `.env` back in the `.gitignore` at the
   top of the course folder, and run it again. Now open the new `.env` in the
   editor and replace its three lines with your provider's, with your own key
   in place of `paste-your-key-here`. For Gemini:

   ```
   LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
   LLM_API_KEY=paste-your-key-here
   LLM_MODEL=gemini-3.5-flash-lite
   ```

   For OpenRouter, `LLM_BASE_URL=https://openrouter.ai/api/v1` and a free model
   as `LLM_MODEL`.
3. **Run it**, in the course folder:

   ```bash
   uv run course live llm-agents
   ```

   It runs `uv run python work/llm-agents/evals.py --live`: for each of the two
   tasks, it prints `--- t01` (or `t11`), the trace, and a line like
   `Checks: outcome pass, right tools pass`. Then the recorder's summary: how
   many requests, which model, how many tokens.
4. **Read the traces.** Did the real model follow its plan? How many searches
   did it make, and for what? Did `t11`, the two-part task, find both lessons?
   Did it pass both checks, or answer right in words the check doesn't look
   for? Compare its model calls with the fake's (3.0 for `t01`, 5.0 for
   `t11`), and look at the tokens per request in the summary: they grow with
   every step.
5. **Commit the record**, check, and push. If you changed your code since your
   last commit, add the whole folder; otherwise the record is enough:

   ```bash
   git add work/llm-agents
   git commit -m "llm-agents: run the agent on a real model"
   uv run course check llm-agents
   git push
   ```

   The check wants at least 4 answered requests (`"status": 200` in the
   record): a plan for each task (2 messages sent), and tool-loop requests (3
   messages or more), at least one of them a call to `search_lessons`.

If the run stops with 429 even after `chat()`'s retries, the free tier's limit
was hit: wait a minute (or until tomorrow, for a daily limit) and run it again.
401 or 403 means the key is wrong. Any other status: read the message the
provider sent, which the run prints. If the model never calls a tool, try
another model: small free ones sometimes ignore tools.

**What to notice**

- **The path changes, run to run.** Run it again: the real model may search
  for other words, or take another number of steps, and still get there. That's
  why the eval runs each task several times, and checks the trajectory with
  "were the needed tools and lessons there", not "was it this exact path".
  If your free tier allows it, run `uv run course live llm-agents` two more
  times (optional) and note, for each task, the model calls and whether both
  checks passed: a small several-runs eval of your own, on a real model. Each
  run writes a new `live_run.json`; commit one that passes the check.
- **Cost grows per step.** The prompt tokens of each request in the summary
  climb as the conversation grows. A `read_lesson` step makes them jump.
- **The limits matter more on a real model.** A model that loops, or calls a
  tool with odd arguments, is stopped by your step limit and your error
  results, not by luck.

**No key? Run a model with Ollama.** Ollama runs small open models, with an
OpenAI-compatible API and no account. It needs a few GB of disk, and runs
slower than a hosted model. `localhost` in `LLM_BASE_URL` means the machine
your code runs on, so Ollama must run **there**:

1. Install it and start it.
   - **In a GitHub Codespace**, install it inside the Codespace. In a
     terminal: `curl -fsSL https://ollama.com/install.sh | sh`. Then open
     another terminal (the `+`), run
     `OLLAMA_CONTEXT_LENGTH=16384 ollama serve` in it, and leave it running,
     like the fake model.
   - **On your own computer** (Mac, Windows or Linux), use the normal
     installer from [ollama.com/download](https://ollama.com/download). It
     starts Ollama for you. On a Mac or Windows, open the Ollama app's
     settings and move the context length slider up, to 16k or more. On
     Linux, stop the Ollama the installer started
     (`sudo systemctl stop ollama`), then run the command above in a
     terminal.

   Why `OLLAMA_CONTEXT_LENGTH`? It's the context window, in tokens (*How LLMs
   work, for builders*). Ollama's default is only 4,096 tokens on most
   machines, and an agent's conversation grows with every step: one
   `read_lesson` result alone can be 8,000 tokens. When the conversation no
   longer fits, Ollama cuts it down to fit, without an error, so the model
   can lose part of what it was told (its task, its plan) and seem to wander.
   16,384 holds a plan, a few searches and one whole lesson. Ollama's own
   guide suggests 64,000 or more for agents: use more if your machine has
   the memory, since a bigger window needs more of it.
2. Pull a small model: `ollama pull llama3.2:3b` (about 2.0 GB).
3. In the `.env` at the top of the course folder (make it and check Git
   ignores it as in step 2, if you haven't yet):

   ```
   LLM_BASE_URL=http://localhost:11434/v1
   LLM_API_KEY=ollama
   LLM_MODEL=llama3.2:3b
   ```

   Ollama ignores the key, but it can't be empty.
4. Run `uv run course live llm-agents`, and carry on from step 4 above. A 3B
   model is a weak agent: expect wandering searches, and maybe a `gave_up`.
   That's worth seeing too. If the run says it `couldn't reach
   localhost:11434` (`Connection refused`), Ollama isn't running on this
   machine: go back to step 1.

### Task 7: Add a step budget and a final report

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

When the agent gives up, everything it found is lost: the answer is `None`.
Better: on the **last** allowed step, tell the model so, and ask for its best
answer and what it couldn't find. That's a **partial report**, and it costs no
extra call: it's the budget's last step, used well.

With a freshly started fake model, at a fresh prompt:

```python
>>> task = "How do I bring the work from a feature branch into main, and if both branches changed the same line, which two commands finish the job once I've fixed the file?"
>>> for run in range(3):
...     state = run_agent(task, report=True)
...
>>> state["status"], state["answer"]
```

```
('partial', "I ran out of steps. What I found: switch to main and run `git merge <branch>` (git-branches). I couldn't find what finishes a merge after a conflict.")
```

1. Add a parameter: `def run_agent(task, max_steps=MAX_STEPS, report=False):`.
2. In the loop, before `chat`: `last = report and step == max_steps - 1`. If
   `last`, append `{"role": "user", "content": LAST_STEP}` to the messages.
3. When the model answers (with `final_answer` or text), set the status to
   `"partial" if last else "done"`.
4. Without `report=True`, nothing changes: Task 4's checks still apply. Try
   the example, then check, commit and push:

   ```bash
   git add work/llm-agents
   git commit -m "llm-agents: a step budget and a final report"
   git push
   ```

(Why a user message, and not `tool_choice` to force `final_answer`? Not every
API supports forcing a tool: Ollama's OpenAI-compatible API, for one, doesn't.
A message works everywhere.)

### Task 8: Measure pass^k

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

```bash
uv run python -i work/llm-agents/evals.py
```

```python
>>> records = run_eval(load_tasks())
>>> [round(pass_hat_k(records, k), 2) for k in (1, 2, 3)]
[0.83, 0.67, 0.5]
>>> [round(pass_at_k(records, k), 2) for k in (1, 2, 3)]
[0.83, 1.0, 1.0]
```

1. Write `pass_hat_k(records, k)` (see *When every run must pass*): group the
   records by `"id"` (a dictionary of task id to a list of `"passed"` values),
   as in *Grouping into lists* in *Dictionaries and sets*. For each task, `n`
   is its number of runs and `c` how many passed (`sum(passed)`: `True` counts
   as 1 and `False` as 0); its value is `math.comb(c, k) / math.comb(n, k)`.
   Return the average over the tasks.
2. Write `pass_at_k(records, k)` the same way, with
   `1 - math.comb(n - c, k) / math.comb(n, k)`.
3. Run the eval again: the report now ends with the two lines in *Several runs
   per task*. Then check, commit and push:

   ```bash
   git add work/llm-agents
   git commit -m "llm-agents: measure pass^k"
   git push
   ```

## What you built

![Three trails of light, one amber, one teal and one coral, rise from the storyteller's desk into the tower, the paths the owl flew on three evenings for the same question: two reach the same glowing book by different routes and one goes to another shelf, while a small bell and a row of candles stand on the desk and the small explorer looks up, comparing them: your agent finds its own way each run, inside the limits you wrote, and your eval runs it three times and checks the path as well as the answer.](images/what-you-built.webp)

A research agent, and a way to measure it. Each trail of light is one tool
call inside `run_agent`: the model asks, `run_tool` sends the owl, and what
comes back goes on the desk for the next request. The trails that stay
hanging in the air are the state, which `show_trace` prints. The candles are
`max_steps`, the bell is `final_answer`, and `is_repeat` is the explorer
looking at the trails already there before the owl goes up again. The three
colours are `run_eval`'s three runs of one task: `right_tools_ok` looks at
where the trails went, `outcome_ok` at what the storyteller said at the end.
In Task 6 a real model sat at the desk, and `live_run.json` is the record of
that evening. If you did Task 8, `pass_hat_k(records, 3)` is the share of
tasks where all three colours came out right.

**Something to think about:** your repeat check catches a call made twice,
word for word. A real model that's stuck rarely repeats itself exactly: it
asks for nearly the same thing in new words each time, and every flight looks
like progress until the candles are gone. A run that's slowly getting there
looks much the same from inside the loop. What could your code watch to tell
the two apart, and would you trust it enough to stop a run early?
