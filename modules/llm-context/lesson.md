# Context engineering and memory

A model only knows what is in the request you send. Its training, plus the
messages in **this** request: nothing else. In a long chat that causes two
problems. The conversation grows until it's too long and too costly to send.
And when the program stops, everything the user said is gone. **Context
engineering** is deciding what goes into each request, and in what order, so
the model has what it needs and nothing it doesn't.

In this module you'll build **Sam**, a study buddy that chats for as long as
you like:

```
--- Session 1: Sam remembers 0 fact(s)
you> Hi! I'm Ada. I'm learning Python in the evenings after work, about an hour a day.
Sam> Nice to meet you, Ada! An hour every evening adds up fast.
...
you> Thanks, that fixed it! Before I go: what's my name, and what am I building?
     [over budget: older turns were summarised]
Sam> You're Ada, and you're building an app that tracks your running times.
...
--- Session 2: Sam remembers 3 fact(s)
you> Hello again! What do you remember about me?
Sam> You're Ada! You learn Python for about an hour each evening, and you're building an app that tracks your running times.
```

Sam keeps every request inside a **token budget**. When a chat gets too long,
it asks the model to **summarise** the oldest turns, and sends the summary
instead of them, so it still knows your name. At the end of a session it
saves **facts** about you to a file, and reads them at the start of the next
one. And it builds every request so that the provider can **cache** its start,
which makes long chats cheaper and faster.

Everything runs on your own computer, with the course's **fake model**: a
small server that answers like a real model API, with replies recorded in
advance. No key, no internet, and the same answers every time, so what you
see is what this lesson shows. In the last required task you run the same
code on a real model: you'll need a free key of your own, or Ollama, which
runs a small model with no key (see Task 5).

This module builds on *How LLMs work, for builders* (tokens, the context
window, the KV cache), *Structured output* (`response_format`, strict
schemas, Pydantic) and *Tool calling* (a program that talks to a model in
several requests). Start the module now, so your files are ready while you
read:

```bash
uv run course start llm-context
```

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt (run
  `uv run python` in the terminal to get it, and `exit()` to leave). The lines
  under it are what Python shows back. Lines starting with `...` are the rest
  of a block: press Enter on an empty `...` line to run the block.
- Commands like `uv ...` or `cp ...` with no `>>>` in front: type them in the
  **terminal**. If you see `>>>`, type `exit()` first.
- Other code blocks: Python code for a file.

## What context engineering is

The **context** is everything the model reads in one request: the system
prompt, the conversation so far, and anything else your program puts in.
The model has no other memory (see *The model remembers nothing between
calls* in *How LLMs work, for builders*). So every request your program sends
is a choice: what goes in, what stays out, and in what order.

![At the storyteller's desk a small explorer on a stool tips a scoop heaped with old teal and amber tiles into a copper still that the storyteller steadies with one hand, and only a few small tiles drip into a dish while wisps of colour drift away, leaving bare wood between the blank instruction card and the newest tiles: the model sees only what you put in the request, so when a chat grows long you choose what stays whole and have the old turns boiled down to a short summary that loses some detail.](images/the-old-story-boiled-down.webp)

Three limits make that choice matter:

- **The context window.** A model reads only so many tokens at once. Go over
  it, and the API refuses the request.
- **Cost and speed.** You pay for every input token, on every request, and a
  longer prompt takes longer to read. In a chat, every turn sends the whole
  history again, so each turn costs more than the one before.
- **Attention.** A model doesn't use a long context equally well everywhere.
  Text buried in the middle of a very long prompt is easier for it to miss.
  Less, and more relevant, is often better.

This module covers four tools for making that choice, one for each of Tasks 1
to 4:

| Tool | What it does |
|---|---|
| A **token budget** | Count each request, and drop the oldest turns when it's too big. |
| **Summaries** | Replace the dropped turns with a short summary, so nothing important is lost. |
| **Long-term memory** | Save lasting facts about the user, and put them in the next session's prompt. |
| **Prompt caching** | Order each request so its start stays the same, and the provider can reuse its work. |

Retrieving the right documents for a question is context engineering too.
That's what the next modules build.

## Start the fake model

The fake model needs a terminal of its own, because it keeps running, waiting
for requests, until you stop it.

1. Open a **second terminal**: click the `+` in the terminal panel.
2. In it, in the course folder, run:

   ```bash
   uv run course fake-llm llm-context
   ```

   You'll see:

   ```
   Fake model server for llm-context, with course-model
     OpenAI-compatible base URL: http://127.0.0.1:8100/v1
     Anthropic-style messages:   http://127.0.0.1:8100/v1/messages
     Any key that isn't empty works, for example course-test-key. It never calls a real model.
   Ready: http://127.0.0.1:8100/v1  (press Ctrl+C to stop it)
   ```

3. Leave it running, and go back to your **first** terminal for everything
   else.

It speaks the same language as OpenAI's **Chat Completions** API, which most
providers copy. It knows the messages in this lesson and in your project's
demo, and any other message gets a friendly reminder of that. For each
request it prints a line, like
`POST /v1/chat/completions -> 200  (rule 'hello-ada')`: the rule is the
recorded reply it chose.

To stop it, click in its terminal and press **Ctrl+C**.

If it says `Port 8100 is already in use`, a fake model is already running in
another terminal, maybe one you started for an earlier module. The message
says which module it serves, and so does the first line in that terminal:

- **`llm-context`**: it's this module's. Use that one.
- **Another module** (like `llm-tool-calling`): its recorded replies are for
  that module, so this lesson's examples would get the wrong answers. Click in
  its terminal, press **Ctrl+C**, and run the command above again.
- If you can't find it, run this one on another port:
  `uv run course fake-llm llm-context --port 8101`. Then use `8101` in place
  of `8100` in `LLM_BASE_URL` in `work/llm-context/.env`.

## Your .env file

Your program reads three settings: where the model API is, your key, and which
model to ask. They live in a file called `.env`, not in your code, so the same
code can talk to the fake model now and a real one later. Your module folder
gets its own `.env`, for the fake model. Copy the starter's example, in the
course folder:

```bash
cp work/llm-context/.env.example work/llm-context/.env
```

```
LLM_BASE_URL=http://127.0.0.1:8100/v1
LLM_API_KEY=course-test-key
LLM_MODEL=course-model
```

`course-test-key` only works with the fake model, so it's no secret. A real key
is, and it goes in a `.env` file too. So a `.env` file must **never** be
committed. The `.gitignore` at the top of the course folder has a line
`.env`, which covers a `.env` in any folder. Check that Git ignores yours:

```bash
git check-ignore -v work/llm-context/.env
```

```
.gitignore:21:.env	work/llm-context/.env
```

The line names the rule that ignores the file. If the command prints nothing,
Git would commit your `.env`: put a line `.env` back in the `.gitignore` at the
top of the course folder. The checks fail if Git tracks a `.env` file, and if
a file in `work/llm-context/` looks like it holds a real key.

In Task 5 you'll put a real model's settings in a second `.env`, at the top of
the course folder. Your code reads the one in `work/llm-context/` first, and a
setting it already has is never replaced, so trying your code keeps using the
fake model.

The starter's `connect()` reads `.env` (with `load_dotenv`) and gives back a
client and the model's name. `chat(client, model, messages)` sends one request
and gives back the **whole reply**, a dictionary: the text is in
`reply["choices"][0]["message"]["content"]`, and the token counts in
`reply["usage"]`. If the API answers `429` (too many requests), `chat()`
waits and tries again: for the wait the API's `Retry-After` header asks for,
or 2, 4, 8... seconds when there is none. Any other error status raises
`ChatError`. Both are written for you.

## Counting a request's tokens

A budget needs a count. As in *How LLMs work, for builders*, count tokens with
the course's tokenizer:

```python
>>> from course.tokenizer import count_tokens
>>> count_tokens("What is a dictionary?")
5
```

A request is a list of messages, so its size is the tokens of every message's
content, added up. The starter has a short chat called `EXAMPLE`: a system
prompt, three turns, and a new question. In Task 1 you'll write
`count(messages)`, and it gives:

```python
>>> count(EXAMPLE)
79
```

Two things to know about this number:

- **It's an estimate.** It's SmolLM2's tokenizer, not your provider's, and it
  leaves out the few tokens each message's role adds. A provider's own count,
  `prompt_tokens` in `usage`, will differ a little. For a budget, close is
  good enough.
- **The window holds the reply too.** If a model's window is 8,000 tokens and
  you allow up to 1,000 tokens of output, the request must fit in 7,000.

How big should a budget be? Far below the context window, usually. A smaller
request is cheaper and faster, and models answer better from a focused
context. Sam's `BUDGET` is only 280 tokens, so that you can see it at work in
a few turns. A real app might use 8,000 or 30,000.

## Dropping the oldest turns

The simplest way to stay inside a budget is to forget: drop the oldest turns
until the rest fits (as in *Fitting a long chat into the window* in *How LLMs
work, for builders*). Three rules:

- **Keep the system prompt**, always. It holds Sam's instructions.
- **Keep the newest message**: it's the question being asked.
- **Drop whole turns.** A **turn** is a user message and the answer after it.
  Drop the user message and its answer together. If you dropped only the
  question, the request would start with an answer to nothing.

Here's the loop:

```python
system, rest = messages[:1], messages[1:]
dropped = []
while len(rest) > 1 and count(system + rest) > budget:
    dropped += rest[:2]  # the oldest turn: a user message and its answer
    rest = rest[2:]
return system + rest, dropped
```

(Read, don't type: you'll write this in Task 1.)

- `messages[:1]` is a list with only the first message, the system prompt.
  `messages[1:]` is the rest. Slices are **copies**, so the list you were
  given never changes.
- `len(rest) > 1` stops the loop before it drops the newest message.
- It gives back **two** lists: the messages it kept, and the ones it dropped.
  Python packs `system + rest, dropped` into one value, a **tuple**, and
  `kept, dropped = trim(...)` unpacks it into two names again.

With a budget of 40, the first two turns go:

```python
>>> kept, dropped = trim(EXAMPLE, 40)
>>> [message["role"] for message in kept]
['system', 'user', 'assistant', 'user']
>>> count(kept)
38
>>> [message["content"] for message in dropped]
["Hi! I'm Ada, and I'm learning Python.", 'Nice to meet you, Ada!', 'What is a dictionary?', 'A dictionary maps keys to values, like a phone book maps names to numbers.']
```

A request of exactly the budget fits: drop only while the count is **more
than** the budget. If even the system prompt and the newest message are over
the budget, `trim` keeps them anyway, and the request goes over. (The API
answers 400 only if it's bigger than the whole context window.)

**Where this breaks: tool calls.** Sam has no tools, so a turn is exactly
two messages. In a program with tools (as in *Tool calling*), one turn can be
a user message, an assistant message with `tool_calls`, a `tool` message for
each call, then the answer. There, a turn runs from one user message to just
before the next, and you drop it all together. Never split an assistant
`tool_calls` message from its `tool` results: the provider answers 400.

Dropping is cheap and simple, but the model forgets. Ada said her name in
the first turn: drop that turn, and Sam no longer knows it.

## Summarising instead of forgetting

Better than forgetting: **summarise**. Before you drop the old turns, ask the
model to sum them up in a few sentences, and send that summary with every
request from then on. Many chat products do this; it's often called
**compacting** the conversation.

A summary is one more model call, with its own instructions. The starter has
them in `SUMMARY_PROMPT`. The turns go in a user message, as plain text. The
starter's `transcript(messages)` writes them one per line:

```python
>>> print(transcript(EXAMPLE[1:3]))
user: Hi! I'm Ada, and I'm learning Python.
assistant: Nice to meet you, Ada!
```

So the summary request is:

```python
messages = [
    {"role": "system", "content": SUMMARY_PROMPT},
    {"role": "user", "content": transcript(dropped)},
]
```

When there's already a summary, from an earlier compaction, put it in front
of the dropped turns: `f"Summary so far: {summary}\n\n{text}"`. The new
summary then covers both, and replaces the old one. That way there's only
ever one summary, and it stays short.

**Where the summary goes.** In the system message, after Sam's instructions,
under a heading (`SUMMARY_HEADING` in the starter):

```
You are Sam, a friendly study buddy for someone learning to code. ...

Summary of the conversation so far:
Ada is learning Python for about an hour each evening, ...
```

It's background for the model, not something anyone said, so it isn't a
user or assistant message. And keep to **one** system message: some
providers handle several system messages, or one in the middle of a
conversation, differently or not at all.

A summary loses detail: exact wording, code, numbers nobody marked as
important. The prompt says what to keep (names, facts about the user,
decisions). Choosing that well is a real part of the job.

### When to compact

When should Sam summarise? Not on every turn: each summary is an extra model
call, and (as you'll see in *Prompt caching*) every change to the start of a
request makes it more expensive. So compact in **batches**:

1. Build the request. If it fits in the budget, send it as it is.
2. If it's **over** the budget, trim the turns to **half** the budget, with
   `trim(messages, budget // 2)`, and summarise everything that was dropped.
3. Rebuild the request with the new summary, and send it.

Trimming to half leaves room: the next few turns fit without another
summary. (`//` divides and drops the remainder: `280 // 2` is `140`.) If you
trimmed only to the budget, almost every turn would need a new summary.

The budget must hold more than the turns: the system message (with the
memory and the summary in it), the turns, and room for the reply. Sam's
instructions, the demo's three facts and its summary add up to 152 tokens,
more than half of 280, before a single turn. So in a longer chat, with a
budget that small, Sam would summarise nearly every turn. A real budget is
many times that fixed part.

## Remembering across sessions

A summary lasts one session. When the program stops, it's gone. For Sam to
remember you next time, it must save something to a file, and read it back.

What to save? Not the whole conversation: that would grow forever. Save
**facts**: short, lasting sentences about the user, like "The user's name is
Ada." This is what chat products call **memory**. At the end of a session:

1. Ask the model for the facts, given the facts Sam knew before and the
   session's conversation. It gives back the **whole updated list**: it keeps
   what's still true, adds what's new, and drops what the user corrected
   (Ada switching from Python to Go, say).
2. Save the list to a file, `work/llm-context/memory.json`.

At the start of the next session, read the file, and put the facts in the
system message, under `MEMORY_HEADING`, one per line:

```
What you remember about the user:
- The user's name is Ada.
- Ada learns Python for about an hour each evening, after work.
```

The facts are only text in the prompt. The model "remembers" them because
they're in every request, exactly like the summary.

**Memory is personal data.** It holds what people told your program about
themselves. Your starter folder has its own `.gitignore`, which keeps
`memory.json` (and the demo's `demo_memory.json`) out of Git. A real product
also tells people what it remembers, and lets them see and delete it.

### Extracting facts with structured output

The facts must come back as a list your code can save, so ask for structured
output, as in *Structured output*: a Pydantic model, sent as a strict
`json_schema` in `response_format`:

```python
class Facts(BaseModel):
    model_config = ConfigDict(extra="forbid")
    facts: list[str]


FACTS_FORMAT = {
    "type": "json_schema",
    "json_schema": {"name": "Facts", "strict": True, "schema": Facts.model_json_schema()},
}
```

`extra="forbid"` gives the schema `"additionalProperties": false`, which
strict mode needs. The reply's content is JSON text:

```python
>>> Facts.model_validate_json('{"facts": ["The user\'s name is Ada."]}').facts
["The user's name is Ada."]
```

The starter's `facts_question(session)` writes the user message for you: the
facts Sam knew, then the session's summary and turns. The instructions are
in `FACTS_PROMPT`.

To save the list, turn it into JSON text with `json.dumps(facts)`, and write
it with `Path(path).write_text(...)`. To read it back,
`json.loads(Path(path).read_text())`. The first time, there is no file yet:
`Path(path).exists()` is `False`, and Sam remembers nothing, `[]`.

## Prompt caching

In *The KV cache* (in *How LLMs work, for builders*) you saw that a model
works out keys and values for every token of your prompt before it writes
anything, and that providers can keep that work for a prompt's **start**, its
**prefix**. When a new request starts with exactly the same tokens as one they
saw recently, they reuse it. That's **prompt caching**. The reused tokens are
**cached tokens**: they're billed at a discount, often 90% off, and the reply
starts sooner.

A chat is made for it. Each request is the one before, plus the answer, plus
the new message. So everything but the last two messages was in the last
request, as long as you don't change it.

Two rules decide whether it works:

- **The prefix must match exactly, from the first token.** Change one word
  near the start, and everything after it is new again.
- **Short prompts aren't cached.** Each provider has a minimum, from 512 to
  4,096 tokens on the real ones, by provider and model (see the table below).

### How providers differ

Providers' docs, checked in December 2026:

| Provider | How you turn it on | Minimum prompt | Reported in |
|---|---|---|---|
| **OpenAI** | Automatic: on by default, nothing to send | 1,024 tokens (GPT-5.6 and later) | `usage.prompt_tokens_details.cached_tokens` |
| **Gemini** | Implicit caching: automatic on Gemini 2.5 and later, best-effort, no guarantee. Explicit caching (Gemini 3 and 2.5): you create a cache object with a lifetime, and name it in your requests | 4,096 tokens (Gemini 3 and 4), 2,048 (Gemini 2.5) | its own API's usage; its OpenAI-compatible endpoint doesn't document a field |
| **Anthropic** | Never automatic: you ask with `cache_control`, once at the top of the request, or on up to 4 blocks you choose ("breakpoints") | 512 to 4,096 tokens, by model | `usage.cache_read_input_tokens` and `cache_creation_input_tokens` |

More details worth knowing:

- **OpenAI** keeps a cache for a while after its last use: at least 30
  minutes by default on GPT-5.6 and later, and about 5 to 10 minutes on older
  models. On GPT-5.6 and later, a cache read costs 0.1× the normal input price
  (0.05× on some models), and **writing** a new cache entry costs 1.25×.
  Newer models also let you place breakpoints yourself, on the Responses API.
- **Gemini** says plainly that implicit caching "offers no guaranteed
  retention window or cost savings". Its cached tokens cost up to 90% less on
  Gemini 3 and 2.5, and 95% less on Gemini 4. Its advice: keep the start of
  each request the same, put timestamps and ids at the end, and send related
  requests close together.
- **Anthropic** builds the prefix in a fixed order: `tools`, then `system`,
  then `messages`. A cache lasts 5 minutes (each use renews it), or 1 hour if
  you ask. Writing costs 1.25× the input price (2× for an hour), reading 0.1×
  on most models. Its `input_tokens` counts only the part after the last
  breakpoint, so the whole prompt is `cache_read_input_tokens +
  cache_creation_input_tokens + input_tokens`.

So caching isn't always free: a cache that is written and never read costs
more than no cache, on providers that charge for writes. It pays off when the
same start is sent again and again, like a long chat's.

**The fake model caches too.** Its script turns on a simulation: when a
request starts with the same tokens as an earlier one to the same model, it
reports them as `cached_tokens`, exact to the token, as GPT-5.6 does. To let
you see it on short chats, its minimum is only **64** tokens. It counts with
the course's tokenizer, and includes the roles, so its `prompt_tokens` is a
little more than your `count()`.

### Cache-friendly requests

Build every request so its start changes as rarely as possible:

1. **What never changes goes first**: Sam's instructions, `SYSTEM`.
2. **Then what changes once a session**: the memory.
3. **Then what changes now and then**: the summary, at each compaction.
4. **Then the conversation**, in order. Only ever add to its end: don't
   rewrite, reorder or delete earlier turns, except when you compact.
5. **Nothing that changes on every request goes near the start.** A
   timestamp, a request id, a random number: one at the top of the system
   prompt, and no two requests share more than a few tokens.

That last one is a common mistake. Sam should know the time (Ada might ask
"what should I do tonight?"). Many programs write it at the top of the system
prompt, like `Today is Sat 12 Dec 2026 14:03.`, and so nothing is ever cached.
Put it at the **end** instead: at the front of the newest user message, where
it's new anyway:

```python
{"role": "user", "content": f"[{now()}] {text}"}
```

The starter's `now()` gives the time, like `Sat 12 Dec 2026 14:03`, and
`SYSTEM` tells the model that each message starts with the time it was sent.
The stamp stays in the history, so it never changes afterwards.

Compacting changes the start, of course: the summary is new. With the memory
**before** the summary, the part up to the end of the memory still matches,
and only what comes after it is new. With the summary first, the memory would
be new on every compaction too. That's why the order is memory, then summary.

### Reading cached tokens

In Chat Completions, a reply's `usage` says how many of its prompt tokens
came from the cache:

```json
"usage": {
  "prompt_tokens": 148,
  "completion_tokens": 25,
  "total_tokens": 173,
  "prompt_tokens_details": {"cached_tokens": 88}
}
```

Not every provider sends `prompt_tokens_details`, and some send it as `null`.
So read it carefully, and keep "not reported" apart from "nothing cached":

```python
details = usage.get("prompt_tokens_details") or {}
details.get("cached_tokens")   # a number, or None if the provider didn't say
```

`usage.get("prompt_tokens_details")` gives `None` when the key isn't there;
`or {}` turns `None` into an empty dictionary, so the second `.get` works
either way. `0` means the provider looked and found nothing cached. `None`
means it didn't say.

### What caching saves

With the cached tokens of each reply, you can work out the saving. Each
cached token cost the cached price instead of the normal one, so it saved
the difference. Prices are in dollars per **million** tokens. With an example
model at $0.40 per million input tokens and $0.04 per million cached tokens,
3,072 cached tokens saved:

```python
>>> 3072 * (0.40 - 0.04) / 1_000_000
0.00110592
```

About a tenth of a cent. Small for one chat, but a busy app sends millions of
requests. And it leaves out the write premium some providers charge (see
*How providers differ*).

## Real models and long chats

The checks only ever use the fake model, but Sam works with any provider that
has an OpenAI-compatible API. Only the three settings change, never your code:

| Provider | `LLM_BASE_URL` | A model to try |
|---|---|---|
| Google Gemini (free key) | `https://generativelanguage.googleapis.com/v1beta/openai/` | `gemini-3.5-flash-lite` |
| OpenRouter (free models end in `:free`) | `https://openrouter.ai/api/v1` | a free model from its [list of models that support structured outputs](https://openrouter.ai/models?supported_parameters=structured_outputs&max_price=0) |
| Ollama, on the machine your code runs on | `http://localhost:11434/v1` | `llama3.2:3b` |

The demo's requests are a few hundred tokens, under every real provider's
minimum for caching, so expect no cached tokens on a real model. That's not a
bug in your code: the fake shows you the mechanism, and a real app with a long
system prompt, or a long chat, gets the savings. Some providers don't report
cached tokens at all on their OpenAI-compatible endpoint: the demo then says
"not reported".

A real key is a secret: it stays in `.env`, which Git ignores. Never paste it
into `chat.py`, a commit, or a chat. If a key ever gets committed, delete it
from the file and commit, and treat the key as leaked even if you never
pushed: the old commit still holds it, in your Git history. Delete it on the
provider's website, and make a new one.

## Functions

The rules from *Your first Python functions* still hold. Three things to know
for this module:

- **Keep the `def` lines as the starter has them.** `send(client, model,
  session, text, budget=BUDGET)` has a parameter with a **default**: the
  checks pass their own budget, like `send(client, model, session, "Hi",
  200)`. Use the parameter `budget` in your code, not the constant `BUDGET`.
- **A session is a dictionary**, made by the starter's `new_session(memory)`:
  `{"memory": [...], "summary": "", "history": [], "usage": []}`. `send`
  changes it in place: it appends to `session["history"]`, and sets
  `session["summary"]`. The caller sees the changes, because it's the same
  dictionary.
- **`return` gives a value back**; `print()` only shows it. `send` returns
  Sam's answer as text, and `trim` returns two lists.

## Try your function

Before you ask the course to check your work, try your code yourself. Make
sure the fake model is running in your second terminal, and that you've made
your `.env` (see *Your .env file*). Open the prompt with your file loaded:

```bash
uv run python -i work/llm-context/chat.py
```

`-i` means "run the file, then stay at the `>>>` prompt". Your functions and
everything the starter gives you are ready to use. For anything that calls the
model, get a client and the model's name first. **Paste these two lines every
time you restart** `python -i`:

```python
client, model = connect()
session = new_session()
```

The prompt loads your file **once**, when it starts. After you edit and save
`chat.py`, type `exit()`, run the same command again (the Up arrow key brings
it back), and paste the two lines again.

The fake model's replies depend on what you send, not on how many times you
asked. But its cache remembers every request since it started: if you send
the same chat twice, the second time even the first request is cached. To see
the lesson's numbers, restart the fake (Ctrl+C, then the same command).

Once Tasks 1 to 4 are done, try the whole program:

```bash
uv run python work/llm-context/chat.py --demo
```

or chat with Sam yourself (the fake only knows the lesson's messages), and
type `bye` to end the session:

```bash
uv run python work/llm-context/chat.py
```

Don't leave test lines like `print(send(...))` at the bottom of `chat.py`.
The checks load your whole file, and a stray line runs as soon as it loads.

## Reading an error

Read a traceback from the bottom up: the last line says **what** went wrong,
the `File` lines above it say **where**. These are the ones you'll meet:

| Last line | What it usually means |
|---|---|
| `httpx.ConnectError: [Errno 111] Connection refused` | Nothing is listening there. Is the fake model running in your second terminal? (The `Errno` number varies: 61 on a Mac.) |
| `ChatError: the model API answered 502: ... couldn't reach localhost:11434: [Errno 111] Connection refused` | In Task 5, with Ollama: Ollama isn't running on the machine your code runs on. Start it (`ollama serve` in another terminal), and in a Codespace, install it there (see Task 5). |
| Sam answers `I'm the course's fake model, so I only know the messages in the lesson...` | You sent a message the fake doesn't know. Use the lesson's messages, like `DEMO_FIRST[0]`. If it answers about another module, the fake on port 8100 is another module's: see *Start the fake model*. |
| `ChatError: LLM_BASE_URL, LLM_API_KEY, LLM_MODEL isn't set...` | There's no `.env` in `work/llm-context/`: copy `.env.example` to `.env`. |
| `ChatError: the model API answered 401: ...` | No key, or a wrong one: check `LLM_API_KEY` in `.env`. |
| `ChatError: the model API answered 400: ...` | The API refused the request: its message says why. In Task 5, a model that doesn't support `json_schema` refuses the facts request: the demo says so and carries on. |
| `ValueError: too many values to unpack` or `cannot unpack non-iterable` | `trim` gives back two lists, and `kept, dropped = trim(...)` unpacks them. Check that `trim` returns `system + rest, dropped`. |
| `TypeError: argument 'text': 'NoneType' object cannot be converted` | A message's content is `None`. A real model sometimes sends no text: use `... ["content"] or ""`. |
| `pydantic_core._pydantic_core.ValidationError: ... Invalid JSON` | The facts reply wasn't JSON: send `FACTS_FORMAT` as `response_format`. |
| `FileNotFoundError: ... memory.json` | `load_memory` read a file that doesn't exist yet. Check with `Path(path).exists()` first. |
| `NotImplementedError` | A function you haven't written yet: its task says how. |

## Your project

You'll build Sam in `work/llm-context/chat.py`. The starter file already has:

- The settings: `BUDGET`, `MEMORY_FILE`, `SYSTEM` (Sam's instructions),
  `SUMMARY_PROMPT` and `FACTS_PROMPT` (instructions for the summary and the
  facts requests), the two headings, and `EXAMPLE`, a short chat to try your
  functions on.
- `ChatError`, `connect()` and `chat(client, model, messages,
  response_format=None)`, which retries 429s for you.
- `now()`, `new_session(memory)`, `transcript(messages)` and
  `facts_question(session)`.
- `build_messages(session)`, in its first form: the system message and the
  turns. You'll extend it in Tasks 2, 3 and 4.
- The demo (`DEMO_FIRST`, `DEMO_SECOND`, `demo()`) and the interactive chat
  (`interactive()`), which call your functions.

You write the rest. When you're done, the demo runs two sessions, as at the
top of this lesson.

**Before you start: the last required task needs a real model.** Tasks 1 to 4
run on the fake model, but Task 5 runs the demo on a real one, and the module
isn't complete without it. For that you need either a free API key (Google
Gemini or OpenRouter: a sign-up in the browser, no card) or Ollama, which runs
a small model on the machine your code runs on, with no key (a download of
about 2 GB). Task 5 walks you through both.

You started the module at the top of this lesson. (If not, run
`uv run course start llm-context` now.)

**First, the quiz.** Answer the questions in `work/llm-context/quiz.yaml`,
then check it:

```bash
uv run course check llm-context
```

The project is only graded once the quiz passes. Wrong answers come with a link
to the section to re-read.

**How every task works.** Open `work/llm-context/chat.py`. Each function you
write has `raise NotImplementedError` ("not written yet") inside: replace that
line with your code. Keep the `def` lines as they are. After each task,
**save** the file, **try** your code (see *Try your function*), then
**check**:

```bash
uv run course check llm-context
```

The checks don't use your fake model, your `.env` or your memory file: they
start their own fake model, and give your functions a client for it and paths
of their own. Each task gets a ✓ when its checks pass. The checker points at
the next unfinished task and explains what's wrong.

### Task 1: Keep a conversation inside a token budget

`count`, `trim` and the first version of `send`:

```python
>>> count(EXAMPLE)
79
>>> kept, dropped = trim(EXAMPLE, 40)
>>> [message["role"] for message in kept]
['system', 'user', 'assistant', 'user']
```

1. `count(messages)`: replace `raise NotImplementedError` with one line, the
   tokens of every message's content, added up:
   `return sum(count_tokens(message["content"]) for message in messages)`.
   `sum()` adds up the count of each message, one after the other.
2. `trim(messages, budget)`: the loop from *Dropping the oldest turns*.
3. `send(client, model, session, text, budget=BUDGET)`, one turn of the chat:
   1. Append the user's message to the history:
      `session["history"].append({"role": "user", "content": text})`.
   2. Build the request: `messages = build_messages(session)`.
   3. If `count(messages) > budget`: trim it,
      `messages, dropped = trim(messages, budget)`, and keep the trimmed turns
      in the session, `session["history"] = messages[1:]` (everything but the
      system prompt), so the next request starts from them.
   4. Ask the model: `response = chat(client, model, messages)`, and take the
      answer's text,
      `answer = response["choices"][0]["message"]["content"] or ""`. (`or ""`
      turns a `None` content, which real models sometimes send, into empty
      text.)
   5. Append the answer to the history,
      `session["history"].append({"role": "assistant", "content": answer})`,
      and `return answer`.
4. Make your `.env` and check Git ignores it (see *Your .env file*), if you
   haven't yet. Then try it: start `python -i` (see *Try your function*),
   paste the two lines, and send the demo's first four messages with a budget
   of 200:

   ```python
   >>> for text in DEMO_FIRST[:3]:
   ...     print(send(client, model, session, text, budget=200))
   ...
   Nice to meet you, Ada! An hour every evening adds up fast.
   Start small: keep each run's minutes in a dictionary, with the day as the key. Then find the fastest one.
   fastest holds a day's name, so runs[day] < fastest compares minutes with text. Compare with runs[fastest] instead.
   >>> send(client, model, session, DEMO_FIRST[3], budget=200)
   "Sorry, I don't know: you haven't told me your name, or that part of our chat is gone."
   >>> [message["role"] for message in session["history"]]
   ['user', 'assistant', 'user', 'assistant']
   ```

   The fourth message asks Sam for Ada's name. It went over the budget, so the
   oldest turns were dropped, and her name with them. Then check.

Commit and push your work so far. The first time, `git status` lists only the
new folder, `work/llm-context/`. To see the files in it, run
`git status -uall`: it should list `chat.py`, `quiz.yaml`, `.env.example` and
`.gitignore`, but **not** `.env`:

```bash
git status -uall
git add work/llm-context
git commit -m "llm-context: keep the chat inside a budget"
git push
```

### Task 2: Summarise old turns

Now Sam summarises what it drops (see *Summarising instead of forgetting*),
and still knows Ada's name. In a fresh `python -i`, after the two lines, send
the same four messages:

```python
>>> for text in DEMO_FIRST[:3]:
...     print(send(client, model, session, text, budget=200))
...
Nice to meet you, Ada! An hour every evening adds up fast.
Start small: keep each run's minutes in a dictionary, with the day as the key. Then find the fastest one.
fastest holds a day's name, so runs[day] < fastest compares minutes with text. Compare with runs[fastest] instead.
>>> send(client, model, session, DEMO_FIRST[3], budget=200)
"You're Ada, and you're building an app that tracks your running times."
>>> session["summary"]
"Ada is learning Python for about an hour each evening, after work, and is building a small app that tracks her running times. Her first try crashed with a TypeError, because it compared a run's minutes with a day's name; Sam showed her the fix."
```

1. `summarise(client, model, summary, dropped)`:
   1. `text = transcript(dropped)`. If there's a summary already,
      `if summary:`, put it in front:
      `text = f"Summary so far: {summary}\n\n{text}"`.
   2. Send the two messages from *Summarising instead of forgetting*: a
      system message with `SUMMARY_PROMPT`, then a user message with `text`.
   3. Return the reply's text, with spaces and newlines trimmed from both
      ends: `(response["choices"][0]["message"]["content"] or "").strip()`.
2. `build_messages(session)`: build the system message's text first,
   `system = SYSTEM`. If there's a summary, add it under its heading:
   `system += f"\n\n{SUMMARY_HEADING}\n{session['summary']}"`. Then
   `return [{"role": "system", "content": system}] + session["history"]`.
3. In `send`, change what happens when the request is over the budget (see
   *When to compact*):

   ```python
   if count(messages) > budget:
       kept, dropped = trim(messages, budget // 2)
       if dropped:
           session["summary"] = summarise(client, model, session["summary"], dropped)
       session["history"] = kept[1:]
       messages = build_messages(session)
   ```

   `if dropped:` skips the summary when `trim` dropped nothing. That happens
   when the request is only the system message and the newest message, and
   they're over the budget on their own (a long first message, or a lot of
   memory). `trim` never drops those two, so there's nothing to summarise, and
   the call would be wasted.

4. Try the example above, and watch the fake model's terminal: one request per
   message, plus one `summary-ada-code` before the fourth answer. Then check.

### Task 3: Remember facts across sessions

At the end of a session, Sam saves facts to a file; the next session reads
them (see *Remembering across sessions*):

```python
>>> remember(client, model, session, "work/llm-context/memory.json")
["The user's name is Ada.", 'Ada learns Python for about an hour each evening, after work.', 'Ada is building a small app that tracks her running times.']
>>> session = new_session(load_memory("work/llm-context/memory.json"))
>>> send(client, model, session, "Hello again! What do you remember about me?")
"You're Ada! You learn Python for about an hour each evening, and you're building an app that tracks your running times."
```

`remember` needs a session with Ada's chat in it. So in a fresh
`python -i`, after the two lines, run all of Task 2's example first (the
`for` loop, then `DEMO_FIRST[3]`), then these lines. Without Ada's chat, the
fake gives other facts, and Sam doesn't know her.

1. Under `# Task 3:`, at the left edge, write `Facts` and `FACTS_FORMAT`, as
   in *Extracting facts with structured output*.
2. `remember(client, model, session, path=MEMORY_FILE)`:
   1. The request: a system message with `FACTS_PROMPT`, then a user message
      with `facts_question(session)`.
   2. Send it with the schema: `response = chat(client, model, messages,
      FACTS_FORMAT)`.
   3. Parse the reply:
      `facts = Facts.model_validate_json(response["choices"][0]["message"]["content"]).facts`.
   4. Save it at `path` (not `MEMORY_FILE`: the checks pass their own path):
      `Path(path).write_text(json.dumps(facts, indent=2))`. Then
      `return facts`.
3. `load_memory(path=MEMORY_FILE)`: if there's no file yet,
   `if not Path(path).exists():`, return `[]`. Otherwise return
   `json.loads(Path(path).read_text())`.
4. `build_messages(session)`: after the summary's lines, if there are facts
   (`if session["memory"]:`), add them under their heading, one per line
   with a dash:

   ```python
   facts = "\n".join(f"- {fact}" for fact in session["memory"])
   system += f"\n\n{MEMORY_HEADING}\n{facts}"
   ```

5. Try the example. `memory.json` is in your folder now, and Git ignores it:
   `git status` doesn't list it. Then check.

### Task 4: Use prompt caching

Make every request cache-friendly (see *Cache-friendly requests*), and read
the cached tokens. Once it's done, the demo runs. On a freshly started fake
model:

```
$ uv run python work/llm-context/chat.py --demo
--- Session 1: Sam remembers 0 fact(s)
you> Hi! I'm Ada. I'm learning Python in the evenings after work, about an hour a day.
Sam> Nice to meet you, Ada! An hour every evening adds up fast.
     [88 prompt tokens, 0 cached]
you> My goal is a small app that tracks my running times. Where should I start?
Sam> Start small: keep each run's minutes in a dictionary, with the day as the key. Then find the fastest one.
     [148 prompt tokens, 88 cached]
you> Here's my first try. It crashes with a TypeError. Why?  (+6 lines of code)
Sam> fastest holds a day's name, so runs[day] < fastest compares minutes with text. Compare with runs[fastest] instead.
     [278 prompt tokens, 148 cached]
you> Thanks, that fixed it! Before I go: what's my name, and what am I building?
     [over budget: older turns were summarised]
Sam> You're Ada, and you're building an app that tracks your running times.
     [151 prompt tokens, 0 cached]
Summary: Ada is learning Python for about an hour each evening, after work, and is building a small app that tracks her running times. Her first try crashed with a TypeError, because it compared a run's minutes with a day's name; Sam showed her the fix.
Saved 3 fact(s) to demo_memory.json:
  - The user's name is Ada.
  - Ada learns Python for about an hour each evening, after work.
  - Ada is building a small app that tracks her running times.
--- Session 2: Sam remembers 3 fact(s)
you> Hello again! What do you remember about me?
Sam> You're Ada! You learn Python for about an hour each evening, and you're building an app that tracks your running times.
     [123 prompt tokens, 0 cached]
you> What should I study next, then?
Sam> Practise dictionaries a little more, then learn to save your runs to a file with json, so they're still there tomorrow.
     [184 prompt tokens, 123 cached]
```

Your token numbers may differ by a few: the time at the front of each message
isn't always the same length. Read the cached numbers: each request reuses all
of the one before, until the summary changes the system message. Session 1
has no memory, so after the summary only Sam's instructions match, fewer than
the fake's 64-token minimum. Session 2's first request has a new system
message (with the memory), so nothing matches either.

1. `build_messages(session)`: move the memory's lines up, **before** the
   summary's: `SYSTEM`, then the memory, then the summary.
2. In `send`, put the time at the front of the user's message, in the line
   that appends it to the history:

   ```python
   session["history"].append({"role": "user", "content": f"[{now()}] {text}"})
   ```

   The stamp is stored in `session["history"]`, so every later request sends
   the same text again. Don't add it only to the request you send: the next
   request would then hold the message without its stamp, and its start
   would no longer match.

   The stamp adds 18 tokens to each user message, so the chat goes over the
   budget sooner. With a budget of 200, Task 2's example now summarises at
   the third message as well as the fourth: the answers stay the same, but
   `session["summary"]` is a different one from the lesson's.
3. In `send`, after the answer is appended, keep the reply's usage:
   `session["usage"].append(response.get("usage") or {})`.
4. `cached_tokens(usage)`: the two lines from *Reading cached tokens*, with a
   `return`. Give back `None` when the provider didn't say.
5. Restart the fake model, run the demo, then check.

Sam is done. Commit and push it:

```bash
git add work/llm-context
git commit -m "llm-context: the long-chat assistant"
git push
```

### Task 5: Run it on a real model

The last required task. So far Sam has only met the fake model. Now run the
demo on a real one, with a free key of your own. Your code doesn't change:
only the settings do.

The checks can't call a real model, so this task is checked through a
**record**. `uv run course live llm-context` runs the demo on your real model,
through a small recorder on your computer, and writes
`work/llm-context/live_run.json`. For each request it records the status, the
model, the tokens used (with the cached tokens, if the provider reports them),
how many messages were sent, and the first 300 characters of the reply. It
never records your key, or the messages you sent.

The demo makes about 8 requests: 6 turns, one or more summaries (a real
model's longer answers can fill the budget sooner), and the facts. `chat()`
waits and retries if the free tier answers 429.

1. **Get a free key.** Pick one:
   - **Google Gemini** (the default): go to
     [aistudio.google.com/apikey](https://aistudio.google.com/apikey), sign in
     with a Google account, and click **Create API key**. The free tier needs no
     card.
   - **OpenRouter**: sign up at [openrouter.ai](https://openrouter.ai), and make
     a key on the **Keys** page of your account settings. Use a free model that
     supports structured outputs (see *Real models and long chats*).

   No key, or don't want one? Use Ollama: see the end of this task.
2. **Fill in `.env` at the top of the course folder**, next to
   `curriculum.toml` (not the one in `work/llm-context/`: that one stays on
   the fake model). Make it by copying the example, and check that Git ignores
   it **before** your key goes in. In the course folder:

   ```bash
   cp work/llm-context/.env.example .env
   git check-ignore -v .env
   ```

   ```
   .gitignore:21:.env	.env
   ```

   If it prints nothing, put the line `.env` back in the `.gitignore` at the
   top of the course folder, and run it again.

   Now open the new `.env` in the editor and replace its three lines with your
   provider's, with your own key in place of `paste-your-key-here`. For
   Gemini:

   ```
   LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
   LLM_API_KEY=paste-your-key-here
   LLM_MODEL=gemini-3.5-flash-lite
   ```

   For OpenRouter, `LLM_BASE_URL=https://openrouter.ai/api/v1` and a free model
   as `LLM_MODEL`.
3. **Run it**, in the course folder:

   ```bash
   uv run course live llm-context
   ```

   It runs `uv run python work/llm-context/chat.py --demo` on your real model,
   shows what the demo printed, then a summary: how many requests, which
   model, how many tokens.
4. **Compare it with the fake.** Read the real answers next to the ones at
   *Task 4*, and open `work/llm-context/live_run.json` with *What to notice*
   below.
5. **Commit the record**, check, and push:

   ```bash
   git add work/llm-context/live_run.json
   git commit -m "llm-context: run on a real model"
   uv run course check llm-context
   git push
   ```

   The check wants at least 6 answered requests (`"status": 200` in the
   record), and proof that Sam sent the conversation so far: a request that
   held an earlier turn along with the new message. If the answers were so
   long that every turn went over the budget, no request holds one, but each
   turn after a session's first is summarised: 10 or more answered requests
   prove it too. It doesn't need any cached tokens: that depends on the
   provider.

If the run stops with 429 even after `chat()`'s retries, the free tier's limit
was hit: wait a minute and run it again. 401 or 403 means the key is wrong.
402 means the key's project has billing turned on with no credit: make a key
in a new project, on the free tier. Any other status: read the message the
provider sent, which the run prints.

**What to notice**

- **The answers are longer.** A real model writes more than the fake's short
  replies, so the budget fills sooner, and there may be more summaries. Look
  at `message_count` in the record: it grows by 2 each turn, then drops after
  each summary. If every answer is long, every turn after a session's first
  is over the budget, and `message_count` stays at 2.
- **Did it keep the name?** The fourth turn asks for Ada's name after a
  summary. Read the summary the demo printed: is the name in it? A summary
  prompt that says what to keep matters.
- **Did it copy the time?** Many real models start their own answers with a
  time like `[Sun 13 Dec 2026 13:24]`, sometimes an old one. Nothing told
  them to: they copy the pattern they see in the user messages. A model
  copies patterns in its prompt as readily as it follows instructions. If it
  bothers you, add a sentence to `SYSTEM`, such as "The time in brackets is
  for you: don't write one in your answers."
- **The facts.** Compare the real model's facts with the fake's. Did it keep
  them short, and about Ada? If the provider refused the schema (a 400), the
  demo printed why, and Session 2 started with no memory: try another model.
- **Cached tokens.** Look at `usage` in the record. Most likely there's
  `"cached_tokens": 0`, or no `prompt_tokens_details` at all: these prompts
  are far below the 512 to 4,096 tokens real providers need. A real app with
  a long, stable system prompt gets them.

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
4. Run `uv run course live llm-context`, and carry on from step 4 above. If
   the run says it `couldn't reach localhost:11434` (`Connection refused`),
   Ollama isn't running on this machine: go back to step 1.

### Task 6: Measure what it saves

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page. You can do it any time after Task 4: it
needs only your `cached_tokens`, not the real model. `uv run course check`
gives it a ✓ as soon as it passes, but shows what's wrong with it only once
every required task, Task 5 included, is done. Until then, if it doesn't pass
yet, it shows only `☆ Task 6 (optional)`.

`saving(usages, price, cached_price)` works out the dollars caching saved over
a list of replies' usage (see *What caching saves*):

```python
>>> usages = [{"prompt_tokens": 1500, "prompt_tokens_details": {"cached_tokens": 0}},
...           {"prompt_tokens": 1700, "prompt_tokens_details": {"cached_tokens": 1408}},
...           {"prompt_tokens": 1900, "prompt_tokens_details": {"cached_tokens": 1664}},
...           {"prompt_tokens": 400}]
>>> round(saving(usages, 0.40, 0.04), 8)
0.00110592
```

The last usage reports no cached tokens, so it counts as none.

1. Add up the cached tokens with your `cached_tokens(usage)`, counting `None`
   as 0: `cached = sum(cached_tokens(usage) or 0 for usage in usages)`.
2. Return `cached * (price - cached_price) / 1_000_000`.
3. Try it on your demo: run the demo's code yourself in `python -i`, or take
   the `usage` of each call from your `live_run.json`. Then check, commit and
   push:

   ```bash
   git add work/llm-context
   git commit -m "llm-context: measure what caching saves"
   git push
   ```

## What you built

![On a new evening the storyteller's desk is almost bare: a small explorer, just in through the tower door with a lantern, has emptied a little tin onto it, and the storyteller, smiling, picks up the first of the few glowing tiles that came out of the tin, which lie beside the blank instruction card and a short row of teal tiles, the greeting, while the copper still waits cold at the end of the desk: the model keeps nothing, so your program carries the memory and builds every request from what it chose to keep.](images/what-you-built.webp)

Sam, a study buddy that chats for as long as you like and knows you next
time. The desk is one request, which `build_messages` lays out afresh every
turn, always in the same order: Sam's instructions (the card), what Sam
remembers, the summary, then the turns. `count` measures the row. When it's
over the budget, `trim` lifts off the oldest turns and `summarise` is the
still from the first picture: one more model call that hands back a few tiles
for many. The tin is `memory.json`: `remember` fills it when a session ends
and `load_memory` opens it at the start of the next, which is the only reason
the storyteller seems to know Ada. Each request starts like the one before,
so the provider can reuse its work, and `cached_tokens` reads how much it
did; if you did Task 6, `saving` turns that into dollars. In Task 5 a real
model sat at the desk, and `live_run.json` is the record.

**Something to think about:** every time Sam compacts, the new summary is
made from the old summary and the dropped turns: after a long chat, a summary
of a summary of a summary. The six lines of code Ada pasted didn't survive
the first one. Fifty turns later she asks what was wrong with her very first
version. Those turns were only left out of the request: your program could
have kept them in a file. How would Sam know which of hundreds of old turns
to bring back for this one question?
