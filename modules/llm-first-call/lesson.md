# Your first model call

A large language model (an **LLM**) is a program that writes text. You send it
some text, and it sends back what it thinks comes next: an answer, an
explanation, a piece of code. Companies such as OpenAI, Google and Anthropic
run big models on their own computers and let you use them over the network,
through a web API. That's all a "model call" is: an HTTP request, like the
ones you sent in [HTTP and JSON APIs](../python-http/lesson.md).

In this module you'll call a model with nothing but `httpx`, and build a
small **Explain-my-error helper**. You give it a Python error message, and it
explains what went wrong, in plain words:

```
>>> explain("NameError: name 'prnt' is not defined. Did you mean: 'print'?")
"A NameError means Python found a name it doesn't know. Here it's prnt: Python has no prnt, but it does have print, so it's most likely a typo. Change prnt to print and run your program again."
```

Along the way you'll learn how chat APIs work, how to keep your key out of
your code and out of Git, how to tell the model how to behave, how a
conversation works, and how to talk to several providers with one piece of
code.

While you build it, you talk to a **fake model** the course runs on your own
computer. It answers like a real provider, but from a short list of prepared
answers, so it's free, it needs no internet and no sign-up, and it always
says exactly what this lesson shows. The checks use it too. Then, in Task 6,
you run your finished helper on a **real model**, with a free key of your
own (or with Ollama, which runs a model without a key), and see how a real
one differs.

Start the module now, so your files are ready while you read:

```bash
uv run course start llm-first-call
```

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt. The lines under
  it are what Python shows back. Lines starting with `...` are the rest of a
  block: press Enter on an empty `...` line to run it.
- Commands like `uv ...`, `curl ...` or `git ...` with no `>>>` in front: type
  them in the **terminal**, in the course folder. If you see `>>>`, type
  `exit()` first.
- Other code blocks: Python code for a file.

## How a chat API works

A chat API is a web API with one main address. You send it a `POST` request
(see *Sending data and credentials* in
[HTTP and JSON APIs](../python-http/lesson.md#sending-data-and-credentials-post-json-and-headers)),
with:

- your **key** in a header, `Authorization: Bearer <key>`, so the provider
  knows who is asking (and who pays);
- a JSON body that says which **model** to run, and the **messages** so far.

The model reads the messages and writes the next one. The answer comes back
as JSON, with the model's message inside it.

![Across a dusk valley from an enormous library tower, a small explorer at a cable-lift station sends off a letter closed with a wax seal only their own stamp can make, while a second car comes back with the storyteller's reply, a row of glowing tiles, and two tiny stacks counting what went in and out: a model call is a request over the network carrying your key and your messages, and a reply that comes back with its token count.](images/the-line-to-the-tower.webp)

A **message** is a small dictionary with two keys: who said it (its **role**)
and what they said (its **content**):

```python
{"role": "user", "content": "What does NameError mean?"}
```

`"user"` is you, the person asking. You'll meet the other roles soon.

Most providers accept the same request shape, first designed by OpenAI for
its **Chat Completions** API. An API that takes that shape is called
**OpenAI-compatible**. Google's Gemini, OpenRouter and Ollama (which runs
models on your own computer) all offer one, and so does the course's fake
model. Write your code for it once, and it works with any of them.

## Start the fake model

The fake model is a server that needs a terminal of its own, because it keeps
running, waiting for requests, until you stop it.

1. Open a **second terminal**: click the `+` in the terminal panel.
2. In it, in the course folder, run:

   ```bash
   uv run course fake-llm llm-first-call
   ```

   You'll see:

   ```
   Fake model server for llm-first-call, with course-model, course-small
     OpenAI-compatible base URL: http://127.0.0.1:8100/v1
     Anthropic-style messages:   http://127.0.0.1:8100/v1/messages
     Any key that isn't empty works, for example course-test-key. It never calls a real model.
   Ready: http://127.0.0.1:8100/v1  (press Ctrl+C to stop it)
   ```

3. Leave it running, and go back to your **first** terminal for everything
   else. (In a Codespace, a pop-up may say your application on port 8100 is
   available: you can close it.)

Each time the fake model gets a request, it prints a line in its terminal,
like `POST /v1/chat/completions -> 200  (rule 'hello')`. The rule's name says
which of its prepared answers it picked. Glance at it now and then: it shows
what your code sent, and what went wrong when a request fails.

To stop it, click in its terminal and press **Ctrl+C**.

If it says `Port 8100 is already in use`, a fake model is already running in
another terminal, maybe one you started for another module. The message says
which module it's for, if it can tell. Find that terminal: its first line is
`Fake model server for ...`. If it names `llm-first-call`, use that one. If it
names another module, its answers won't fit this lesson: press Ctrl+C there,
and start this one again. (If you can't stop it, start this one on another
port, `uv run course fake-llm llm-first-call --port 8101`, and write `8101`
wherever this lesson says `8100`: in the curl command, in `first_call.py`, in
`work/llm-first-call/.env` once you've made it, and in `BASE_URL` in
`solution.py`.)

The fake model knows two models, `course-model` and `course-small`, and takes
any key that isn't empty. Its key in this lesson is `course-test-key`. It only
works on your computer, so it isn't a secret. A real key is, as you'll see.

## Your first call with curl

The **base URL** of an OpenAI-compatible API ends in `/v1` (the version of the
API). The fake model's is `http://127.0.0.1:8100/v1`, and chat messages go to
the base URL plus `/chat/completions`. With the fake model running, in your
first terminal:

```bash
curl http://127.0.0.1:8100/v1/chat/completions \
  -H "Authorization: Bearer course-test-key" \
  -H "Content-Type: application/json" \
  -d '{"model": "course-model", "messages": [{"role": "user", "content": "hello"}]}'
```

(The `\` at the end of a line means "the command goes on, on the next line".
`-H` adds a header, and `-d` sends a body, which makes curl send a `POST`.)

It prints one long line of JSON. Somewhere in it is the model's answer:
`"content": "Hello! Paste a Python error message and I'll explain it."`.
You'll take that JSON apart in *Reading the reply*. Try it without the
`Authorization` line too: the answer is a `401`, with an error that explains
what's missing.

## Keeping the key out of your code: .env

A real key is like a password, and it's worse to lose: anyone who has it can
run models on your account, and you pay. Keys get stolen mostly one way:
someone writes one in their code, commits it, and pushes it to GitHub, where
programs scan every public commit for keys within minutes. So:

- **Never write a key in your code**, or in any file Git tracks.
- **Never print it or log it**, or put it in an error message.
- **Never paste it anywhere else** either: not in a chat, an issue, a question
  online, or a screenshot.
- **Set a spending limit** on your provider's website if it has one, so a
  stolen key can't cost you much. (While your account has no payment card or
  credit on it, there's no money a stolen key could spend.)

In *HTTP and JSON APIs* you read a key from an **environment variable** with
`os.environ` (see *Keeping a key safe*). Typing `export ...` in every new
terminal gets old quickly. The usual answer is a file called **`.env`** that
holds your settings, one `NAME=value` per line, and that Git never commits.
The package **python-dotenv** reads it for you. It's already installed in the
course's environment.

Your module folder has a file called `.env.example`. It shows which settings
this track uses, with the values for the fake model:

```
# The three settings your code reads, here for the course's fake model. Copy this file to .env in
# this folder:   cp work/llm-first-call/.env.example work/llm-first-call/.env
# Your code reads that .env first, so while you build, every plain run talks to the fake model.
# Your real provider's settings go in another .env, at the top of the course folder (Task 6).
# .env.example is committed to Git, so it never holds a real key. Git ignores every .env.
LLM_BASE_URL=http://127.0.0.1:8100/v1
LLM_API_KEY=course-test-key
LLM_MODEL=course-model
```

Lines starting with `#` are comments. The three settings are where the API
is, your key, and which model to run. Make your module's own `.env` from it,
in the same folder:

```bash
cp work/llm-first-call/.env.example work/llm-first-call/.env
```

(Files whose names start with a dot are hidden in some file lists, but the
editor's Explorer shows them.) Leave no spaces around the `=`.

In Python, `load_dotenv(path)` reads a `.env` file and puts each setting into
`os.environ`, where your code reads it like any environment variable:

```python
import os
from pathlib import Path

from dotenv import load_dotenv

HERE = Path(__file__).parent  # the folder this file is in
load_dotenv(HERE / ".env")
key = os.environ["LLM_API_KEY"]
```

Python sets `__file__` to the path of the file it's running, so
`Path(__file__).parent` is the folder that file is in, and `HERE / ".env"`
joins a name onto it, as in
[Files and paths](../python-files/lesson.md#paths-with-pathlib). That finds
the `.env` next to your code, whichever folder you run it from. A path like
`".env"` on its own would be looked up in the folder you're *in*, and break
as soon as you run from somewhere else.

**Two `.env` files.** This track uses two:

| File | Holds | Used for |
|---|---|---|
| `work/llm-first-call/.env` | the fake model's settings, from `.env.example` | building and trying your code |
| `.env`, at the top of the course folder | your real provider's settings and key | `uv run course live` (Task 6), and every later LLM module |

Your code loads both, the module's first:

```python
load_dotenv(HERE / ".env")  # this module's: the course's fake model
load_dotenv(HERE.parent.parent / ".env")  # the course folder's: your real provider
```

(`HERE.parent.parent` is two folders up from `work/llm-first-call`: the course
folder.) The order matters because of one rule:

- **`load_dotenv` never overwrites.** A setting that's already in the
  environment wins over anything a `.env` says. So the module's `.env` wins
  over the course folder's: a plain run of your code always talks to the
  fake model, even once the course folder's `.env` holds a real key, and this
  lesson's printed answers stay true. The course folder's `.env` only fills in
  a setting the module's lacks. The same rule lets the course's checks give
  your code settings of their own, and lets `uv run course live` point your
  code at your real provider in Task 6: it puts all three settings in the
  environment before your code starts, so they win over both files. So never
  write `override=True` (which turns the rule off).

`os.environ["LLM_API_KEY"]` stops with `KeyError: 'LLM_API_KEY'` if the
setting isn't there. That's what you want: a loud error, not a request with
no key, or with a key written into the code as a "default".

## Keeping .env out of Git: .gitignore

A file called **`.gitignore`**, at the top of the course folder, lists files
Git should leave alone. The course's `.gitignore` already has this line:

```
.env
```

A line with no `/` in it matches a file of that name in **every** folder, so
it covers both of your `.env` files. Check that Git ignores them:

```bash
git check-ignore -v work/llm-first-call/.env .env
```

```
.gitignore:21:.env	work/llm-first-call/.env
.gitignore:21:.env	.env
```

For each file, it prints the rule that matched (the file, the line number,
the pattern), then the file. (It works even before the course folder's `.env`
exists.) If it prints nothing for a file, Git doesn't ignore it: add a line
`.env` to the end of `.gitignore`, at the top of the course folder, and check
again. Don't write `.env*`: it would ignore `.env.example` too, which holds no
secrets and should be committed, so others know which settings to make.

| File | Holds | Committed? |
|---|---|---|
| `work/llm-first-call/.env.example` | the setting names, with the fake model's values | yes |
| `work/llm-first-call/.env` | the fake model's settings | **never** |
| `.env` (top of the course folder) | your real provider's settings and key | **never** |
| `.gitignore` | the `.env` line (and the course's own lines) | yes |

If you ever commit a real key by mistake, deleting it in a later commit is
not enough: it stays in Git's history, in every copy of the repository. So
treat the key as leaked, even if you never pushed it: delete it on the
provider's website, make a new one, and put the new one only in `.env`. If it
was the `.env` file you committed, stop tracking it with
`git rm --cached .env` (that takes the file out of Git, and leaves it on your
disk), then commit.

When you push, GitHub runs the course's checks, and GitHub has no `.env` (it
isn't committed). The checks don't need yours: they write `.env` files of
their own, next to a copy of your code, and start a fake model of their own.

## Your first call from Python

Here is the curl request again, from Python, with the key read from the
module's `.env`. Save it as `work/llm-first-call/first_call.py` (practice
files go in `work/`, next to your `solution.py`). It's a program to run, not
to paste:

```python
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

key = os.environ["LLM_API_KEY"]
question = "NameError: name 'prnt' is not defined. Did you mean: 'print'?"
response = httpx.post(
    "http://127.0.0.1:8100/v1/chat/completions",
    headers={"Authorization": f"Bearer {key}"},
    json={"model": "course-model", "messages": [{"role": "user", "content": question}]},
    timeout=60,
)
response.raise_for_status()
data = response.json()
print(data["choices"][0]["message"]["content"])
```

With the fake model running:

```bash
uv run python work/llm-first-call/first_call.py
```

```
NameError is raised when a local or global name is not found during name resolution (LEGB: local, enclosing, global, built-in). The unresolved identifier is 'prnt'; the interpreter suggests the built-in 'print' by edit distance.
```

Every part of it is something you met in *HTTP and JSON APIs*:

- `httpx.post(url, ...)` sends a `POST`.
- `json=` turns the dictionary into JSON and sets `Content-Type:
  application/json` for you. (Not `data=`: that sends a web form, and the API
  answers `400`.)
- `headers=` carries the key: `f"Bearer {key}"`, the word `Bearer`, one
  space, then the key.
- `timeout=60`: a model writes its answer word by word, and a long answer can
  take tens of seconds. httpx's default, 5 seconds, is often too short.
- `response.raise_for_status()` stops with an error for any status that isn't
  `2xx`, before you read the body.

The answer is correct, but not much help to a beginner. You'll fix that with
a system prompt.

## Reading the reply

Run the program with `-i` to stay at the prompt afterwards, and look at the
whole answer:

```bash
uv run python -i work/llm-first-call/first_call.py
```

```
>>> import json
>>> print(json.dumps(data, indent=2))
{
  "id": "chatcmpl-fake000001",
  "object": "chat.completion",
  "created": 1797005048,
  "model": "course-model",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "NameError is raised when ...",
        "refusal": null,
        "annotations": []
      },
      "logprobs": null,
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 22,
    "completion_tokens": 57,
    "total_tokens": 79,
    ...
  },
  ...
}
```

(Your `id`, `created` and `usage` numbers may differ: `created` is the time,
in seconds since 1970. The `...` parts are shortened here.)

- `"choices"` is a **list**. You can ask for several different answers at
  once, but you'll always get one, so take the first: `["choices"][0]`.
- Its `"message"` is the model's message, with the role `"assistant"`: that's
  the model. Its text is in `"content"`.
- `"finish_reason"` says why it stopped: `"stop"` means it finished;
  `"length"` means it ran out of tokens (see *Parameters*), so the text is
  cut off.
- `"usage"` counts the **tokens** in and out. A token is a piece of a word
  (about four characters of English, on average), and providers charge by the
  token, so these counts are what you pay for.

So the text is `data["choices"][0]["message"]["content"]`: follow the keys
one at a time, as with the weather's `data["current"]["temp_c"]`.

## Roles and the system prompt

A message has one of these **roles**:

| Role | Who | Used for |
|---|---|---|
| `system` | you, the programmer | instructions for the whole conversation: who the model is helping, how to answer, what not to do |
| `user` | the person using your program | their questions |
| `assistant` | the model | its earlier answers |

A **system prompt** is a system message at the very start of the list. The
model takes it as standing instructions, and usually gives it more weight than
what a user says. Usually, not always: a model can still be talked out of it,
so it's no security guard. (OpenAI's own API also accepts the role `developer`
for the same thing, but other providers don't, so use `system`.)

Edit `first_call.py` so its messages are these (put the lines just above
`response = httpx.post(`):

```python
system = (
    "You help beginners understand Python error messages. "
    "Explain what the error means in plain words, say the most likely cause, "
    "and suggest one fix. Keep it under 80 words."
)
messages = [
    {"role": "system", "content": system},
    {"role": "user", "content": question},
]
```

Then, in the `json=` line, replace the list after `"messages":` with the new
one, and send `"messages": messages`. Run it again:

```
A NameError means Python found a name it doesn't know. Here it's prnt: Python has no prnt, but it does have print, so it's most likely a typo. Change prnt to print and run your program again.
```

Same question, a much more useful answer. (The fake model only checks
whether there is a system prompt. A real model reads every word of it.) A good
system prompt says who the users are, what to do, what to leave out, and how
long the answer should be. Treat it as code: try it on several inputs, and
change one thing at a time.

## Parameters: max_tokens and temperature

Besides `model` and `messages`, the body can hold **parameters** that change
how the model writes. The two you'll see most:

- **`max_tokens`**: the most tokens the model may write in its reply. It caps
  how long (and how expensive) an answer can get. If the model hits it, the
  reply is cut off and `finish_reason` is `"length"`. On a **reasoning model**
  (one that "thinks" in hidden tokens before it answers), those thinking
  tokens count towards the cap too. So if a reply comes back empty, or cut off,
  raise the number.
- **`temperature`**: how random the choice of each next word is, from `0` to
  `2` on OpenAI-compatible APIs. The default differs from one provider to the
  next, and is often `1`. Lower means more predictable answers, higher means
  more varied ones. (A cousin, `top_p`, limits the choice to the likeliest
  words. Change one or the other, not both.)

In a request, both go in the body, next to `model` and `messages`. For
example (just to read: `first_call.py` doesn't need it):

```python
json={"model": "course-model", "messages": messages, "max_tokens": 1000, "temperature": 0.2}
```

Parameters are where providers differ most, so check each one's docs:

- OpenAI's own API now calls the limit `max_completion_tokens`, and its
  reasoning models refuse `max_tokens`. OpenRouter and Ollama read
  `max_tokens`.
- Some models only accept the default temperature, and Anthropic's API (since
  its version `2026-10-21`) refuses `temperature`, `top_p` and `top_k`
  outright, with a `400`.

In the project, every request sends `max_tokens` (`MAX_TOKENS`, 1000) and
leaves `temperature` at the provider's default.

## The model remembers nothing: conversations

Ask the fake model a follow-up question on its own:

```python
messages = [{"role": "user", "content": "How do I fix it?"}]
```

```
Fix what? I can't see an error in this conversation. I only know the messages you send me, so send the error again with your question.
```

Each request is separate. The model doesn't remember your last request: the
API is **stateless**. A chat that "remembers" is a program that sends the
**whole conversation** every time: the system prompt, every question, and
every answer the model gave, in order, with the new question last:

```python
history = [
    {"role": "system", "content": system},
    {"role": "user", "content": question},
    {"role": "assistant", "content": "A NameError means Python found a name it doesn't know. ..."},
    {"role": "user", "content": "How do I fix it?"},
]
```

```
Change prnt to print. Python only knows the names it has been given, and prnt is a typo for the built-in print function. Run your program again and the NameError is gone.
```

So a chat program keeps a list, the **history**. Each turn, it adds the
user's message, sends the whole list, and adds the model's answer to it as an
`"assistant"` message. A list is changed in place by `append` (see
[Lists](../python-lists/lesson.md)), so every part of the program that holds
it sees the new messages.

![Three cable cars travel from the explorer's station to the storyteller's tower one after another, each carrying more rows of tiles than the last, while the storyteller's pigeonholes stay empty and the explorer keeps every row in a tray at the station: the model keeps nothing between requests, so your program keeps the conversation and sends all of it every turn.](images/the-whole-story-every-time.webp)

Sending everything every time has a price: the conversation grows, and you
pay for every token of it, on every turn. Long chats get slower and dearer,
and every model has a limit on how much it can read at once (its **context
window**). Later modules deal with that.

## When the API says no

A model API answers with the same status codes as any API (see *Status codes*
in *HTTP and JSON APIs*), and the body always says why:

| Status | Usually means |
|---|---|
| `400` | The request is wrong: a missing field, a role it doesn't know, the body sent with `data=` |
| `401` | No key, or a wrong one |
| `404` | A wrong URL, or a model the provider doesn't have (often a typo in its name) |
| `429` | Too many requests too fast, or no credit left. Wait, then try again (the `Retry-After` header may say how long) |
| `500`, `503` | The provider broke or is overloaded. Not your fault, and worth trying later |

The fake model answers the same way. Ask it for a model it doesn't have:

```bash
curl http://127.0.0.1:8100/v1/chat/completions \
  -H "Authorization: Bearer course-test-key" \
  -H "Content-Type: application/json" \
  -d '{"model": "gpt-9", "messages": [{"role": "user", "content": "hello"}]}'
```

curl prints the body of the answer:

```
{"error": {"message": "The model `gpt-9` does not exist or you do not have access to it. Models here: course-model, course-small.", "type": "invalid_request_error", "param": null, "code": "model_not_found"}}
```

`raise_for_status()`'s error says only the status, so the reason gets lost.
In the project, catch it and raise an error of your own that carries both,
exactly as in Task 5 of *HTTP and JSON APIs*:

```python
class LLMError(Exception):
    """The model's API said no."""


try:
    response = httpx.post(...)
    response.raise_for_status()
except httpx.HTTPStatusError as err:
    status = err.response.status_code
    raise LLMError(f"the model's API answered {status}: {err.response.text}") from err
```

Never put the key in that message. (A real provider never sends your key back
in an error body, only its last few characters at most.)

## One client for many providers

Your program needs three things to talk to a model: the **base URL**, the
**key**, and the **model's name**. With an OpenAI-compatible API, those three
are the *only* things that change from one provider to the next. So keep all
three in `.env`, and nothing about the provider in your code: switching
providers is then three lines in `.env`.

| Provider | `LLM_BASE_URL` | Key |
|---|---|---|
| The course's fake model | `http://127.0.0.1:8100/v1` | anything, e.g. `course-test-key` |
| Google Gemini (OpenAI-compatible) | `https://generativelanguage.googleapis.com/v1beta/openai/` | a Gemini API key, from Google AI Studio |
| OpenRouter (many providers' models) | `https://openrouter.ai/api/v1` | an OpenRouter key |
| Ollama (runs models on your computer) | `http://localhost:11434/v1` | anything: Ollama needs one but ignores it |

Notice that Gemini's base URL, as Google's docs give it, ends in `/`. If your
code adds `"/chat/completions"` to that, it sends the request to
`.../openai//chat/completions`, with two slashes: not the address the docs
give, and one an API may well answer with a `404` (the fake model does). So
strip the slash off once, when you read the setting:
`os.environ["LLM_BASE_URL"].rstrip("/")`. (`rstrip("/")` gives back the text
without any `/` at its end.)

To see which models a provider has, ask it: `GET <base URL>/models`, with the
same `Authorization` header, lists them on all of these. The fake model's
list is `course-model` and `course-small`.

### Providers' own APIs

"OpenAI-compatible" is a second door that many providers add next to their
own API. Their **own** API often has features the compatible one lacks, and
it has its own shape. Two examples:

- **Google's Gemini API** (its own): requests go to
  `https://generativelanguage.googleapis.com/v1beta/interactions`, with the key
  in an `x-goog-api-key` header, and a body with `model`, `input` and
  `system_instruction`. It can even keep a conversation's history on Google's
  side, instead of you sending it every time.
- **Anthropic's Messages API**, below. You'll write an adapter for it in
  Task 5.

## A different shape: Anthropic's Messages API

Anthropic, which makes the Claude models, has its own API. It does the same
job as Chat Completions, but the request and the reply look different:

| | OpenAI-compatible | Anthropic's Messages API |
|---|---|---|
| Address | base URL + `/chat/completions` | `https://api.anthropic.com/v1/messages` |
| Key | `Authorization: Bearer <key>` | `x-api-key: <key>` |
| Version | in the URL (`/v1`) | also an `anthropic-version` header, required: `2026-10-21` is the latest |
| System prompt | the first message, role `system` | a top-level `"system"` field. `messages` holds only `user` and `assistant` |
| `max_tokens` | optional | **required** |
| The reply's text | `["choices"][0]["message"]["content"]` | `["content"]`: a list of **content blocks**; the text is in the blocks whose `"type"` is `"text"` |

A request:

```python
response = httpx.post(
    "http://127.0.0.1:8100/v1/messages",
    headers={"x-api-key": key, "anthropic-version": "2026-10-21"},
    json={
        "model": "course-model",
        "max_tokens": 1000,
        "system": system,
        "messages": [{"role": "user", "content": question}],
    },
    timeout=60,
)
```

and its reply (the fake model serves Anthropic's shape too, at `/v1/messages`):

```
{
  "id": "msg_fake_000004",
  "type": "message",
  "role": "assistant",
  "model": "course-model",
  "content": [
    {
      "type": "text",
      "text": "A NameError means Python found a name it doesn't know. ..."
    }
  ],
  "stop_reason": "end_turn",
  ...
}
```

A reply is a list of blocks because it can hold other things than text (a
request to run a tool, for example), so join the text of the text blocks:

```python
text = "".join(block["text"] for block in data["content"] if block["type"] == "text")
```

`"".join(...)` glues pieces of text together, with nothing between them (see
*Text processing*). The `for ... if ...` inside the brackets goes through the
blocks and keeps only the text ones: it's the same as a loop that appends
`block["text"]` for each text block.

The version header is how Anthropic changes its API without breaking your
program: your code says which version it was written for, and gets that
version's behaviour. (`anthropic-version: 2026-10-21` is the version in
Anthropic's docs in December 2026. The fake model takes any version.)

If your program's base URL is `https://api.anthropic.com/v1`, the messages
address is the base URL plus `/messages`, just like the fake model's: the same
`LLM_BASE_URL` setting works for both.

An **adapter** is code that makes one thing fit where another is expected,
like a travel plug. In Task 5 you'll write `send_anthropic(messages)`: it
takes the same OpenAI-style messages as your `send()`, and gives back the same
kind of text. Inside, it moves the system message to `"system"`, uses
Anthropic's headers, and reads the content blocks. The rest of your program
doesn't have to know which API it's talking to.

## Streaming: server-sent events

A long answer can take many seconds to write. Instead of waiting for all of
it, you can ask for a **stream**: the model sends each piece of text as soon
as it's written, and your program shows it straight away. (That's how chat
apps type their answers out.) Task 7 is optional, and uses this.

Add `"stream": True` to the body. The answer then comes as **server-sent
events** (SSE): `Content-Type: text/event-stream`, and a body made of lines.
Each event is a line starting with `data: `, then a blank line:

```
data: {"id": "chatcmpl-fake000005", ..., "choices": [{"index": 0, "delta": {"role": "assistant", "content": ""}, ...}]}

data: {"id": "chatcmpl-fake000005", ..., "choices": [{"index": 0, "delta": {"content": "Hello!"}, ...}]}

data: {"id": "chatcmpl-fake000005", ..., "choices": [{"index": 0, "delta": {"content": " Paste"}, ...}]}

...

data: {"id": "chatcmpl-fake000005", ..., "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}

data: [DONE]
```

Each `data:` line is one **chunk**, as JSON. The new piece of text is in
`["choices"][0]["delta"]["content"]` (a **delta** is a change: what's new
since the last chunk). The first chunk's content is empty, and the last
chunk's delta has no content at all, only the `finish_reason`. After it comes
`data: [DONE]`, which isn't JSON: it means the stream is over.

To read a body as it arrives, use `httpx.stream(...)` in a `with`, instead of
`httpx.post(...)`, which waits for the whole body. `response.iter_lines()`
then gives you each line as it comes:

```python
with httpx.stream("POST", url, headers=headers, json=body, timeout=60) as response:
    response.raise_for_status()
    for line in response.iter_lines():
        print(line)
```

In a function, `yield` hands each piece back to the caller as soon as it has
it, and carries on from there when the caller asks for the next one. A
function with `yield` in it is a **generator**: calling it gives back
something you loop over, and the loop runs the function a piece at a time:

```python
>>> def count_to(n):
...     for i in range(1, n + 1):
...         yield i
...
>>> for number in count_to(3):
...     print(number)
...
1
2
3
```

Anthropic's API streams too, but its events look different (each has a name,
and there's no `[DONE]`): another thing an adapter would hide.

## What an SDK does for you

Every big provider publishes an **SDK** (software development kit): a
package, like `openai` or `anthropic`, that makes these same HTTP requests for
you. Under the hood, `client.chat.completions.create(...)` sends exactly the
`POST` you've written by hand. On top of it, OpenAI's Python SDK, for
example, adds:

- **Retries**: it tries a failed request again, twice by default, after a
  short wait that grows each time. It does that for connection errors and
  for `408`, `409`, `429` and `5xx` answers (`5xx`: any status from `500` to
  `599`).
- **Timeouts** chosen for models: 10 minutes by default.
- **Types**: the request's parameters are described for your editor, which
  can then spot a misspelt one, and the reply comes back as objects (made with
  a package called Pydantic) instead of dictionaries, so you write
  `response.choices[0].message.content`, with dots.
- **Streaming**: you loop over the chunks, already parsed from the
  server-sent events.
- **Settings**: it reads the key from an environment variable
  (`OPENAI_API_KEY`) if you don't pass one.

That's a lot of useful work, and in your own projects you'll often use an
SDK. This course doesn't, for two reasons. First, you now know what every SDK
does underneath, so when one gives you a strange error, you can read the
request it sent. Second, one hand-written client talks to every
OpenAI-compatible provider, and an adapter of your own covers the others.

## Using a real model

The fake model is good for building and checking: it's free, fast, and says
the same thing every time. But your helper is for a real model, and a real
one behaves differently. In Task 6 you run your finished helper on one. Once
Task 4 is done, your code takes all three settings from the environment, so
all you need is a key, and a `.env` at the top of the course folder that
names your provider.

### Getting a free key

Pick one of these two. Both have a free tier:

- **Google Gemini.** Go to [aistudio.google.com/apikey](https://aistudio.google.com/apikey)
  and sign in with a Google account. Accept the terms, and Google AI Studio
  makes a project and an API key for you (if it doesn't, use **Create API
  key** on that page). Copy the key. Then:

  ```
  LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
  LLM_API_KEY=<the key you copied>
  LLM_MODEL=gemini-3.5-flash-lite
  ```

  `gemini-3.5-flash-lite` is the fastest, cheapest model of Google's 3.5
  family. Google changes its models and free limits often: AI Studio shows
  which models your key may use for free, and how many requests a minute and
  a day. If it says this one has no free tier, take another name from
  [Google's list of models](https://aistudio.google.com/docs/models).
- **OpenRouter** sells access to many companies' models with one key, and
  some of them are free. Sign up at [openrouter.ai](https://openrouter.ai),
  then create an API key in your account (its menu has a **Keys** page), and
  copy it. Then:

  ```
  LLM_BASE_URL=https://openrouter.ai/api/v1
  LLM_API_KEY=<the key you copied>
  LLM_MODEL=openrouter/free
  ```

  `openrouter/free` lets OpenRouter pick one of its free models for you, at
  random. (A free model's name ends in `:free`, if you'd rather choose one.)
  Free models allow 20 requests a minute and 50 a day, or 1,000 a day once
  you've bought at least 10 credits.

**What you send leaves your computer.** A provider stores what you send it,
at least for a while, and free tiers often allow more: Google's terms for its
free tier let it use what you send to improve its products, with people
reading some of it, and OpenRouter's free models are run by other companies,
which may keep what you send. So send a free model only text you'd be happy
to show anyone. Take paths, names, keys and anything private out of an error
before you paste it in. (Task 6 sends only the made-up NameError from this
lesson.)

**If you can't get a key**, run a model with [Ollama](https://ollama.com)
instead. It runs the model itself, so there's no account and nothing leaves
the machine. `localhost` in a URL means "the machine this code runs on", so
Ollama must run on the same machine as your code:

- **In a Codespace**, your code runs in the Codespace, so install Ollama
  there, in a terminal: `curl -fsSL https://ollama.com/install.sh | sh`. Then
  open another terminal (the `+`) and run `ollama serve` in it. Leave it
  running, like the fake model.
- **On your own computer** (Mac, Windows or Linux), use the installer from
  [ollama.com](https://ollama.com/download). It starts Ollama for you.

Then, in a terminal, download a small model, about 2.0 GB:
`ollama pull llama3.2:3b`. A small model on a computer without a big graphics
card is slow, but fine for two calls. Its settings:

```
LLM_BASE_URL=http://localhost:11434/v1
LLM_API_KEY=ollama
LLM_MODEL=llama3.2:3b
```

(Ollama ignores the key, but your code sends one, so any text will do.) If
an error then says `Connection refused` and names port `11434` (under
`uv run course live`, it's an `LLMError` with `502` and `couldn't reach
localhost:11434`), Ollama isn't running on the machine your code runs on:
start it (`ollama serve`, in a Codespace), and run your code again.

Your `send_anthropic` from Task 5 could run on Anthropic's own API too, with
`LLM_BASE_URL=https://api.anthropic.com/v1` and an Anthropic key. That's
optional, and not free: Task 6 doesn't need it.

### Putting the key in .env

Your real provider's settings go in the **course folder's** `.env` (at the top
of the course folder, next to `curriculum.toml`), not in the module's. Create
it in the editor, with your provider's three lines, for example:

```
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
LLM_API_KEY=<the key you copied>
LLM_MODEL=gemini-3.5-flash-lite
```

Leave `work/llm-first-call/.env` as it is, on the fake model. Because your
code loads the module's `.env` first, a plain run (`uv run python -i ...`)
still talks to the fake model, and the lesson's examples still give what
they show. Only `uv run course live` uses the course folder's `.env` (see
below). Every later LLM module reads that same file.

A real key goes **only** in the course folder's `.env`. Run `git status`
before every commit: no `.env` may ever be in its list. If one is, stop, and
go back to *Keeping .env out of Git*.

### Running your code on it: course live

```bash
uv run course live llm-first-call
```

This command:

1. reads the course folder's `.env`, and stops with an explanation if a
   setting is missing or still points at the fake model;
2. starts a small **recorder** on your computer, between your code and the
   provider: it passes every request on, unchanged, and notes what came back;
3. runs `uv run python work/llm-first-call/solution.py`, with all three
   settings in the environment: your key and model, and `LLM_BASE_URL` set to
   the recorder's address. (`load_dotenv` doesn't overwrite a setting that's
   already there, so neither `.env` file changes them: your code talks to the
   recorder, which talks to your provider);
4. prints your program's output, then a summary: how many calls, which
   model, how many tokens;
5. writes `work/llm-first-call/live_run.json`: for each call, the address,
   the status, the model, `finish_reason`, `usage`, the first 300 characters
   of the reply, how many seconds it took, and how many messages you sent.
   It never holds your key, the headers, or what the messages said.

What runs is the part of `solution.py` under
`if __name__ == "__main__" and not sys.flags.interactive:`, which the starter
file gives you: one conversation, with the NameError and then "How do I fix
it?". That's two calls, well inside any free tier.

### What to notice

Compare what the real model says with what the fake one says, in this lesson:

- **The words change every time.** Run it twice: the answers differ (the
  model picks each word with some randomness, see *Parameters*). The fake's
  never do. That's why the checks use the fake.
- **It takes time.** Each call takes a second or more, and longer for a
  long answer: the summary and `seconds` in `live_run.json` show how long.
- **The tokens are real.** Look at `usage` for each call. The second call's
  `prompt_tokens` is bigger than the first: it carries the whole
  conversation (see *The model remembers nothing*). That's what you'd pay
  for.
- **The model may not follow every instruction.** Count the words: did it
  keep under 80? A system prompt is a strong request, not a rule the model
  can't break.
- **The model's name may change.** `openrouter/free` reports the free model
  it picked, and a provider may answer with a fuller name than you asked for.
- **Free tiers say no.** Run it too often and you get a `429`. Your
  `LLMError` shows the provider's own message: wait a minute (or until the
  next day, for a daily limit), and run it again.
- **An empty or cut-off answer** (`finish_reason` is `"length"`) means the
  model ran out of tokens, often on thinking it does before it answers. Raise
  `MAX_TOKENS` and run it again.

## Functions

The rules from *Your first Python functions* still hold: the `def` line ends
with a colon, the body is indented, and `return` gives a value back (`print()`
only shows it). In this project:

- **Settings come from the environment, inside the function.** `send()` reads
  `os.environ[...]` each time it runs, not once at the top of the file, after
  `load_dotenv` has put the `.env` files' values there. The checks rely on
  that: they give your code settings of their own.
- **A function can change a list it's given.** `chat_turn(history, text)`
  appends to `history`, and the caller sees the new messages in their own
  list, because it's the same list. Don't make a new list inside: the caller
  would never see it.
- **Giving back several things.** `return base_url, key, model` gives back
  all three, and the caller unpacks them:
  `base_url, key, model = settings()`.
- **Code that runs only as a program.** At the bottom of the starter file,
  the lines under `if __name__ == "__main__" and not sys.flags.interactive:`
  run when you run the file (`uv run python work/llm-first-call/solution.py`,
  as `course live` does), but not when something else loads it, as the
  checks do. Python sets `__name__` to `"__main__"` only in the file it was
  asked to run. `sys.flags.interactive` is true under `python -i`, so they
  don't run while you try your functions at the prompt either.

## Try your function

Before you ask the course to check your work, try your code yourself. Make
sure the fake model is running in your second terminal. Then, in your first
terminal:

```bash
uv run python -i work/llm-first-call/solution.py
```

`-i` means "run the file, then stay at the `>>>` prompt". Your file's
`load_dotenv` lines run first and read the `.env` files, so your functions
have their settings: the fake model's, from the module's `.env`. (The part
at the bottom, for Task 6, doesn't run under `-i`.) Then call your functions:

```python
>>> send([{"role": "user", "content": "hello"}])
"Hello! Paste a Python error message and I'll explain it."
>>> exit()
```

The prompt loads your file **once**, when it starts, and reads the `.env`
files then, once. After you edit and save `solution.py`, or a `.env` file,
type `exit()` and run the same command again (the Up arrow key brings it
back). Otherwise the prompt still has the old code and the old settings.

If every call crashes with `httpx.ConnectError`, the fake model isn't
running: start it in your second terminal (see *Start the fake model*). If it
crashes with `KeyError: 'LLM_API_KEY'`, `work/llm-first-call/.env` is
missing, or your file doesn't load it (see *Keeping the key out of your
code*). If calls go to a real provider instead, the module's `.env` is
missing or has a setting missing: copy `.env.example` to it again.

Don't add test lines like `print(explain("..."))` to `solution.py`: the
checks load your whole file, and a stray call there runs on every check. Try
things at the prompt instead.

## Reading an error

Read a traceback from the bottom up: the last line says **what** went wrong,
the `File` line above it says **where** in your file. The ones you'll meet
here:

| Last line | What it usually means |
|---|---|
| `KeyError: 'LLM_API_KEY'` | The setting isn't in the environment: no `work/llm-first-call/.env`, a typo in its name, or your file doesn't load it with `load_dotenv(HERE / ".env")`. |
| `httpx.ConnectError: [Errno 111] Connection refused` | Nothing is listening there. Is the fake model running? (The number is 61 on a Mac.) |
| `Connection refused`, with port `11434` | Ollama isn't running on the machine your code runs on. In a Codespace, run `ollama serve` in another terminal (see *Getting a free key*). |
| `httpx.ReadTimeout: timed out` | The model took longer to answer than your code waits. Did you pass `timeout=TIMEOUT`? httpx's own default is 5 seconds. |
| `httpx.HTTPStatusError: Client error '401 Unauthorized' ...` | No key, or not `Bearer <key>`. The fake model's terminal and the body say which. |
| `httpx.HTTPStatusError: Client error '404 Not Found' ...` | A wrong URL (look for `/v1` twice, or missing), or a model name the provider doesn't have. |
| `httpx.HTTPStatusError: Client error '400 Bad Request' ...` | The body is wrong. `err.response.text` says exactly what. |
| `KeyError: 'choices'` | You're reading an error body, or an Anthropic reply, as if it were a Chat Completions reply. |
| `TypeError: list indices must be integers or slices, not str` | `"choices"` is a list: `["choices"][0]["message"]`. |
| `json.decoder.JSONDecodeError` while streaming | You called `json.loads` on a blank line or on `[DONE]`. |
| `LLMError: the model's API answered ...` | Your own error, doing its job: the rest of the line is the provider's reason. |
| `LLMError: the model's API answered 429: ...` | On a real model: too many requests for your free tier. Wait, then run it again. |

## Your project

You'll build the **Explain-my-error helper** in
`work/llm-first-call/solution.py`. The starter file has the imports, the
folder it's in, and five settings:

```python
HERE = Path(__file__).parent  # this file's folder: work/llm-first-call
BASE_URL = "http://127.0.0.1:8100/v1"  # the course's fake model (Task 4 reads it from .env instead)
MODEL = "course-model"  # the fake model's name (Task 4 reads it from .env instead)
TIMEOUT = 60  # seconds to wait for an answer: a model can take a while to write one
MAX_TOKENS = 1000  # the longest reply to ask for, in tokens (Task 2)
ANTHROPIC_VERSION = "2026-10-21"  # the version of Anthropic's API this code is written for (Task 5)
```

Each task adds to the same file: first one message, then a system prompt,
then a whole conversation, then settings that work for any provider, then an
adapter for Anthropic's API. Then you run it on a real model. An optional
last task streams the reply.

**Plan for Task 6 now.** Tasks 1 to 5 need only the fake model. Task 6, the
last required task, runs your helper on a real model, so it needs either a
free key (from Google AI Studio or OpenRouter, which needs an account and a
web browser) or Ollama running on the machine your code runs on (a download
of about 2 GB). The module isn't complete without it. See *Getting a free
key* for both.

You started the module at the top of this lesson. (If not, run
`uv run course start llm-first-call` now.)

**First, the quiz.** Answer the questions in `work/llm-first-call/quiz.yaml`,
then check it:

```bash
uv run course check llm-first-call
```

The project is only graded once the quiz passes. Wrong answers come with a
link to the section to re-read.

**How every task works.** Each function is already in `solution.py`, with
`raise NotImplementedError` ("not written yet") inside: replace that line with
your code. Keep the `def` lines as they are. After each task, **save** the
file, **try** your code with the fake model running (see *Try your
function*), then **check**:

```bash
uv run course check llm-first-call
```

The checks don't use your fake model or your `.env` files: they start their
own. (Task 6 is the one exception: its check reads the record of your real
run.) Each task gets a ✓ when its checks pass.

### Task 1: Send one message

`send(messages)` sends a list of messages to the model, with the key from the
module's `.env`, and gives back the text of the model's reply:

```python
>>> send([{"role": "user", "content": "NameError: name 'prnt' is not defined. Did you mean: 'print'?"}])
"NameError is raised when a local or global name is not found during name resolution (LEGB: local, enclosing, global, built-in). The unresolved identifier is 'prnt'; the interpreter suggests the built-in 'print' by edit distance."
```

1. Make the module's settings file, and check that Git ignores both `.env`
   files (see *Keeping the key out of your code* and *Keeping .env out of
   Git*). In the course folder:

   ```bash
   cp work/llm-first-call/.env.example work/llm-first-call/.env
   git check-ignore -v work/llm-first-call/.env .env
   ```

   If `git check-ignore` doesn't print two lines, add a line `.env` to the end
   of the course's `.gitignore` (at the top of the course folder), and run it
   again.
2. In `solution.py`, under the `# Task 1` comment, at the left edge, load the
   module's `.env`, then the course folder's:
   `load_dotenv(HERE / ".env")`, then, on the next line,
   `load_dotenv(HERE.parent.parent / ".env")`. (The course folder's `.env`
   doesn't exist yet: `load_dotenv` skips a missing file. You'll make it in
   Task 6.)
3. In `send`, replace `raise NotImplementedError` with the request from
   *Your first call from Python*, changed in three places: read the key inside
   the function, `key = os.environ["LLM_API_KEY"]`; send it to
   `BASE_URL + "/chat/completions"`, with `"model": MODEL`; and send the
   `messages` you were given, `"messages": messages`. Use `timeout=TIMEOUT`.
4. After `response.raise_for_status()`, give back the text:
   `return response.json()["choices"][0]["message"]["content"]`.
5. Try it at the prompt (see *Try your function*), with the example above and
   with `"hello"`. Then check. The checks also look at your Git setup: they
   want both `.env` files ignored, and no `.env` tracked anywhere.

Then commit and push your work. Check what you're about to commit first.
While nothing in `work/llm-first-call/` has been committed yet, plain
`git status` lists only the folder, not the files in it, so add `-uall` to
see each file: `solution.py` should be in the list, and no `.env` may be.

```bash
git status -uall
git add -A
git commit -m "llm-first-call: send one message"
git push
```

### Task 2: Add a system prompt

`explain(error)` sends your system prompt, then the error, and gives back the
model's explanation:

```python
>>> explain("NameError: name 'prnt' is not defined. Did you mean: 'print'?")
"A NameError means Python found a name it doesn't know. Here it's prnt: Python has no prnt, but it does have print, so it's most likely a typo. Change prnt to print and run your program again."
```

1. Write your system prompt in `SYSTEM_PROMPT`, between the quotes (see
   *Roles and the system prompt*). Say who it's helping, what to do, and how
   long to make it: a sentence or two, not a few words (the check wants at
   least eight words). To spread it over several lines, put it in brackets, one
   piece of text per line, as in that section.
2. In `explain`, build the list: first
   `{"role": "system", "content": SYSTEM_PROMPT}`, then
   `{"role": "user", "content": error}`. Then `return send(messages)`.
3. In `send`, add `"max_tokens": MAX_TOKENS` to the body, after
   `"messages": messages` (see *Parameters*). Every request goes through
   `send`, so every one gets a limit.
4. Try the example above, then check.

### Task 3: Have a multi-turn chat

`new_chat()` starts a conversation, and `chat_turn(history, text)` adds one
turn to it (see *The model remembers nothing*):

```python
>>> history = new_chat()
>>> chat_turn(history, "NameError: name 'prnt' is not defined. Did you mean: 'print'?")
"A NameError means Python found a name it doesn't know. Here it's prnt: Python has no prnt, but it does have print, so it's most likely a typo. Change prnt to print and run your program again."
>>> chat_turn(history, "How do I fix it?")
'Change prnt to print. Python only knows the names it has been given, and prnt is a typo for the built-in print function. Run your program again and the NameError is gone.'
>>> len(history)
5
```

1. In `new_chat`, give back a **new** list holding only the system message:
   `return [{"role": "system", "content": SYSTEM_PROMPT}]`. Build it inside
   the function, so each conversation gets a list of its own.
2. In `chat_turn`, add the user's message to the history:
   `history.append({"role": "user", "content": text})`.
3. Send the whole history: `reply = send(history)`.
4. Add the reply: `history.append({"role": "assistant", "content": reply})`,
   then `return reply`.
5. Try the example above. Then try `chat_turn(new_chat(), "How do I fix it?")`:
   a new conversation has no error in it, and the model says so. Check.

### Task 4: One client for any OpenAI-compatible provider

Now make `send` take **everything** about the provider from `.env`, so the
same code works with any OpenAI-compatible provider (see *One client for many
providers*), and make its errors say why (see *When the API says no*):

```python
>>> settings()
('http://127.0.0.1:8100/v1', 'course-test-key', 'course-model')
```

1. In `settings`, read all three settings and give them back:
   `base_url = os.environ["LLM_BASE_URL"].rstrip("/")`,
   `key = os.environ["LLM_API_KEY"]`, `model = os.environ["LLM_MODEL"]`, then
   `return base_url, key, model`. No defaults: a missing setting should stop
   with `KeyError`, naming it.
2. In `send`, replace the line that reads the key with
   `base_url, key, model = settings()`. Send to
   `f"{base_url}/chat/completions"`, with `"model": model`. `BASE_URL` and
   `MODEL` are no longer used.
3. Under the `# Task 4` comment, write the `LLMError` class from *When the API
   says no*. In `send`, put the request and `raise_for_status()` in a `try`,
   and turn `httpx.HTTPStatusError` into an `LLMError` with the status and
   `err.response.text`, `from err`.
4. Try it: in `work/llm-first-call/.env`, change `LLM_MODEL` to
   `course-small`, save it, and ask again (the fake model's terminal shows the
   request); then to `course-giant`, which doesn't exist. The prompt reads
   `.env` only when it starts, so after each change to `.env`, type `exit()`
   and start the prompt again before you ask:

   ```
   >>> send([{"role": "user", "content": "hello"}])
   Traceback (most recent call last):
     ...
   LLMError: the model's API answered 404: {"error": {"message": "The model `course-giant` does not exist or you do not have access to it. Models here: course-model, course-small.", "type": "invalid_request_error", "param": null, "code": "model_not_found"}}
   ```

   Put `course-model` back afterwards, and check. (The checks use a `.env` of
   their own, with a base URL that ends in `/`, like Gemini's.)

Commit and push:

```bash
git add -A
git commit -m "llm-first-call: settings from .env, errors that say why"
git push
```

### Task 5: An adapter for Anthropic's Messages API

`send_anthropic(messages)` does what `send` does, through Anthropic's own API
(see *A different shape*). It takes the same messages and gives back the same
kind of text, so it fits wherever `send` does:

```python
>>> send_anthropic([{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": "NameError: name 'prnt' is not defined. Did you mean: 'print'?"}])
"A NameError means Python found a name it doesn't know. Here it's prnt: Python has no prnt, but it does have print, so it's most likely a typo. Change prnt to print and run your program again."
```

1. Start with `base_url, key, model = settings()`.
2. Collect the system messages' text:
   `system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")`.
   (Usually there's one. `"\n\n".join` puts a blank line between them if
   there are more.)
3. Build the body: `"model": model`, `"max_tokens": MAX_TOKENS`, and
   `"messages": [m for m in messages if m["role"] != "system"]`, every
   message except the system ones. Then, only if there is one,
   `body["system"] = system`.
4. Post it to `f"{base_url}/messages"`, with
   `headers={"x-api-key": key, "anthropic-version": ANTHROPIC_VERSION}`, the
   body in `json=`, and `timeout=TIMEOUT`. Turn an `httpx.HTTPStatusError`
   into an `LLMError`, as in `send`.
5. Give back the text of the content blocks:
   `blocks = response.json()["content"]`, then
   `return "".join(block["text"] for block in blocks if block["type"] == "text")`.
6. Try the example above, and a whole history:
   `history = new_chat()`, `chat_turn(history, "NameError: ...")`, then
   `history.append({"role": "user", "content": "How do I fix it?"})` and
   `send_anthropic(history)`. Check.

To run the whole helper on Anthropic's API, `explain` and `chat_turn` would
call `send_anthropic` instead of `send`, and nothing else would change.
That's what the adapter is for.

Commit and push:

```bash
git add -A
git commit -m "llm-first-call: an adapter for Anthropic's API"
git push
```

### Task 6: Run it on a real model

Your helper is finished: now run it on a real model (see *Using a real
model*). There's no code to write: the part at the bottom of the starter,
under `if __name__ == "__main__" and not sys.flags.interactive:`, runs one
conversation with your `new_chat` and `chat_turn`.

1. Get a free key, from Google AI Studio (Gemini) or OpenRouter (see
   *Getting a free key*). If you can't, set up Ollama instead.
2. Create the course folder's `.env` (at the top of the course folder), with
   your provider's three lines (see *Putting the key in .env*). Leave
   `work/llm-first-call/.env` on the fake model. Run `git status`: no `.env`
   may be in the list.
3. Run your helper on it:

   ```bash
   uv run course live llm-first-call
   ```

   You see the two questions and the real model's answers, then a summary of
   the calls. If it stops with an `LLMError`, read the provider's reason in
   it: a `401` is a key typo, a `404` usually a model name the provider
   doesn't have, a `429` a free-tier limit (wait, then run it again).
4. Read the answers, and compare them with the fake model's in Task 3 (see
   *What to notice*). Open `work/llm-first-call/live_run.json` and look at
   each call's `model`, `usage` and `seconds`. Then run it once more, and
   see what changes.
5. Commit `live_run.json`, then check. The check wants it committed, with
   two answered calls from a model that isn't the course's fake. Then push.

   ```bash
   git status
   git add -A
   git commit -m "llm-first-call: run it on a real model"
   uv run course check llm-first-call
   git push
   ```

That's every required task. Plain runs of your code still use the fake model
(the module's `.env` comes first), so the optional task below works as the
lesson shows.

### Task 7: Stream the reply

This task is **optional**: the module is complete without it, and finishing
it earns a ⭐ on your progress page. `uv run course check` shows what's wrong
with it only once every required task, Task 6 included, is done. Until then,
if it doesn't pass yet, it shows only `☆ Task 7 (optional)`. You can still
try it at the prompt.

`stream(messages)` is like `send`, but it **yields** the reply's text piece by
piece, as the model writes it (see *Streaming: server-sent events*):

```python
>>> for piece in stream([{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": "NameError: name 'prnt' is not defined"}]):
...     print(piece, end="", flush=True)
...
A NameError means Python found a name it doesn't know. Here it's prnt: Python has no prnt, but it does have print, so it's most likely a typo. Change prnt to print and run your program again.
```

The words appear one at a time. (`end=""` stops `print` from starting a new
line after each piece, and `flush=True` shows each piece straight away.)

1. Start with `base_url, key, model = settings()`, and a body like `send`'s,
   plus `"stream": True`.
2. `with httpx.stream("POST", f"{base_url}/chat/completions",
   headers={"Authorization": f"Bearer {key}"}, json=body, timeout=TIMEOUT)
   as response:`, then, inside it, `response.raise_for_status()`.
3. Loop over `response.iter_lines()`. Skip every line that doesn't start with
   `"data:"` (the blank lines between events). Take the rest of the line:
   `data = line.removeprefix("data:").strip()`.
4. If `data == "[DONE]"`, `break`: the stream is over. Otherwise
   `chunk = json.loads(data)`.
5. `piece = chunk["choices"][0]["delta"].get("content")`, and `if piece:`,
   `yield piece`. (`.get` gives `None` for the last chunk, which has no
   content. Skip that, and the empty first one.) If a chunk's `"choices"` list
   is empty, skip it too: some providers end with one like that.
6. Try the example above, and watch the words arrive. Check, then commit and
   push:

   ```bash
   git add -A
   git commit -m "llm-first-call: stream the reply"
   git push
   ```

## What you built

![From the explorer's finished cable-lift station, three cables run to three different towers, a brass lever choosing which one and a differently braided cable fitting through a brass coupling, while the explorer, having sent off a cracked grey tile, lifts out a row of glowing amber tiles that explains it: one helper that sends an error to whichever provider you choose, through an adapter where the shape differs, and brings back a plain explanation.](images/what-you-built.webp)

An Explain-my-error helper that talks to a model over plain HTTP. The cracked
tile is the error someone pastes in; the amber row is what `explain` gives
back, shaped by your `SYSTEM_PROMPT`. Each trip down the line is `send`: the
key from `.env` sealing the request, the messages in the body, the text read
out of `choices`. `new_chat` and `chat_turn` keep the whole conversation at
your end of the line and send all of it every turn. The lever is `settings`:
three lines in `.env` choose the tower, so the same code reaches the fake
model, Gemini, OpenRouter or Ollama, and `send_anthropic` is the coupling for
a line of a different shape. In Task 6 you sent it to a real tower, and
`live_run.json` is your receipt: each call's model, usage and seconds.

**Something to think about:** people paste real errors into a helper like
yours, and real errors carry file paths, usernames, sometimes even a key.
Everything you send leaves your computer and may be kept. What should your
helper take out before it sends anything, and how would you know it hadn't
missed something?
