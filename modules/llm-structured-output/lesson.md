# Structured output

A language model answers in text. That's fine for a person, but a program
can't do much with "Sure! The order number seems to be A-1042, and the
customer sounds quite upset." A program needs **data**: a dictionary with the
same keys every time, and values of the right type. Getting data out of a
model, reliably, is called **structured output**. It's one of the most common
jobs an AI engineer does: reading invoices, sorting support tickets, filling
in forms from emails.

In this module you'll build an **email field extractor**. It reads a
customer's email and gives back checked fields:

```
>>> extract_fields(client, ADA)
EmailFields(sender_name='Ada Lovelace', order_id='A-1042', category='refund', urgent=False)
```

You'll ask the model for JSON, check its answer with Pydantic, make the model
**follow your schema**, and cope with the three ways it can still go wrong: a
reply cut off half way, a refusal, and a model that doesn't support schemas
at all.

![At the foot of the library tower, a small explorer has wheeled in a brass clockwork engine with one narrow slot, under which a tangle of loose tiles has spilled because it could not go in; at his desk the storyteller instead sets his tiles into the four windows of a wooden frame taken from the engine, a dark pebble in the window that has nothing to hold: a program can't use an answer that rambles, so you hand the model the exact shape your program takes, and what comes back must fit it.](images/the-frame-and-the-engine.webp)

You'll use what you learned in
[Type hints and Pydantic](../python-pydantic/lesson.md): `BaseModel`, `str | None`,
`Literal`, `model_validate_json` and `ValidationError`. If any of those feel
shaky, re-read that lesson's *Defaults and optional fields* and *From
dictionaries and JSON text* first.

Start the module now, so your files are ready while you read:

```bash
uv run course start llm-structured-output
```

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt. The lines under
  it are what Python shows back. Lines starting with `...` are the rest of a
  block: Python shows the `...` for you, and you press Enter on an empty `...`
  line to run the block.
- Commands like `uv ...` with no `>>>` in front: type them in the
  **terminal**. If you see `>>>`, type `exit()` first.
- Other code blocks: Python code for a file.

## Set up: .env and the fake model

Your code will talk to a model through an **API**: a web address that takes
requests, like the weather API in
[HTTP and JSON APIs](../python-http/lesson.md). Every check, and every example
in this lesson, uses the course's **fake model**: a small server on your own
computer that answers like a real provider, from replies the course wrote in
advance. It's free, it works offline, and it always gives the same answer, so
what you see is exactly what this lesson shows. At the end, in Task 6, you'll
run the same code on a **real** model too, which needs a free API key or
Ollama (Task 6 shows how to get either).

**Where to send requests: `.env`.** Your code needs three settings: the API's
base URL, your key, and the model's name. They live in a file called `.env`
(say "dot env"), one `NAME=value` per line. Make this module's `.env` from the
example the starter gives you. In the course folder:

```bash
cp work/llm-structured-output/.env.example work/llm-structured-output/.env
```

It holds the fake model's settings:

```
LLM_BASE_URL=http://127.0.0.1:8100/v1
LLM_API_KEY=course-test-key
LLM_MODEL=course-model
```

The top of your `solution.py` reads it, with the `python-dotenv` package:

```python
HERE = Path(__file__).resolve().parent  # work/llm-structured-output
load_dotenv(HERE / ".env")  # first: this module's .env, the fake model's settings
load_dotenv(HERE.parents[1] / ".env")  # then the course folder's .env: your real model (Task 6)

MODEL = os.environ.get("LLM_MODEL", "course-model")
```

- `load_dotenv(path)` reads the file and puts each setting into `os.environ`,
  the program's **environment variables** (named settings, which you met in
  *Keeping a key safe* in *HTTP and JSON APIs*). A file that isn't there is
  skipped.
- `HERE` is the folder `solution.py` is in, wherever you run it from, so
  `HERE / ".env"` is the `.env` next to it. `HERE.parents[1]` is two folders
  up: the **course folder**, the top folder with `curriculum.toml` in it. In
  Task 6 you'll make a second `.env` there, with your real provider's key.
- A variable that is already set keeps its value: `load_dotenv` never
  overwrites it. So the first file wins: as long as this module's `.env`
  exists, your code talks to the fake model, even once the course folder's
  `.env` names a real one. (Without this module's `.env`, the course folder's
  settings are the first ones read, and your code would call your real
  model.) Only `uv run course live` (Task 6) sets the three variables itself,
  first, to reach your real model. The course's checks do the same to make
  sure your code talks to their fake model, whatever your files say.
- `os.environ.get("LLM_MODEL", "course-model")` gives the default after the
  comma when the variable isn't set at all, so without any `.env` the fake
  model is used too.

**Start the fake model.** It needs a terminal of its own, because it keeps
running, waiting for requests:

1. Open a **second terminal**: click the `+` in the terminal panel.
2. In it, in the course folder, run:

   ```bash
   uv run course fake-llm llm-structured-output
   ```

   You'll see:

   ```
   Fake model server for llm-structured-output, with course-model, course-basic
     OpenAI-compatible base URL: http://127.0.0.1:8100/v1
     Anthropic-style messages:   http://127.0.0.1:8100/v1/messages
     Any key that isn't empty works, for example course-test-key. It never calls a real model.
   Ready: http://127.0.0.1:8100/v1  (press Ctrl+C to stop it)
   ```

3. Leave it running, and go back to your **first** terminal for everything
   else.

Each request it gets shows up as one line, like
`POST /v1/chat/completions -> 200  (rule 'fields-ada')`. The last part names
the recorded reply it chose. To stop it, press **Ctrl+C** in its terminal.

If it says `Port 8100 is already in use`, a fake model is already running in
another terminal, but maybe not this module's: every LLM module's fake model
uses port 8100, and each one only knows its own module's prompts. Read the
message to the end, or find that terminal and read its first line:

- `Fake model server for llm-structured-output`: it's this module's. Use that
  one.
- Another module's name, like `llm-prompting`: its replies won't fit this
  module. Stop it with **Ctrl+C** in its terminal, and run
  `uv run course fake-llm llm-structured-output` again here. (Or run this
  one on another port, `uv run course fake-llm llm-structured-output --port 8101`,
  and change `8100` to `8101` in `work/llm-structured-output/.env` to match.)

The fake model only knows the seven sample emails at the top of your
`solution.py`: `ADA`, `GRACE`, `LINUS`, `AWAY`, `JOAN`, `MARGARET` and
`MALLORY`. Ask it about anything else and it says so.

## Keeping your key out of Git

With the fake model, the key is `course-test-key`, which is worth nothing. A
real provider's key is a password: anyone who has it can use your account,
and spend its money or its free allowance. So, from Task 6 on:

- The key lives **only** in the `.env` in the course folder, never in your code.
- **Git must never track a `.env`.** The course folder's `.gitignore` has a
  line `.env`, which tells Git to leave out every file called `.env`, in any
  folder. Check it before you put a key anywhere. In the course folder:

  ```bash
  git check-ignore .env work/llm-structured-output/.env
  ```

  ```
  .env
  work/llm-structured-output/.env
  ```

  Git prints each name it ignores. If it leaves one out, that file isn't
  ignored: add a line `.env` to the `.gitignore` in the course folder, commit
  that, and check again.
- Add files by name, like `git add work/llm-structured-output/live_run.json`,
  or this module's folder, `git add work/llm-structured-output/`. Never
  `git add -A`: it adds everything in the course folder. Then run
  `git status` before you commit: it lists each file about to be committed,
  and `.env` must never be in that list.
- If a key ever gets into a commit, delete it from the file and commit. That
  doesn't take it out of your Git history, so treat the key as leaked even if
  you never pushed: delete it on the provider's website and make a new one.
- `.env.example` has no secrets in it, so it's committed: it shows which
  settings to fill in.

Task 6's checks fail if Git tracks any `.env` file in your repository, or if
a file in `work/llm-structured-output/` holds something that looks like a
real key.

## Two given helpers: make_client and post_chat

The starter gives you two functions, so that your own code can be about
structured output, not about HTTP. Read them now: there's nothing in them you
haven't seen in *HTTP and JSON APIs*.

```python
def make_client():
    """An httpx client for the model API in your .env (the fake model, if there's no .env)."""
    key = os.environ.get("LLM_API_KEY", "course-test-key")
    return httpx.Client(
        base_url=os.environ.get("LLM_BASE_URL", "http://127.0.0.1:8100/v1"),
        headers={"Authorization": f"Bearer {key}"},
        timeout=TIMEOUT,
    )


def post_chat(client, body):
    """Send body to /chat/completions, and give back the reply's JSON as a dictionary.

    An error status raises ModelAPIError, with the API's explanation in the message.
    """
    response = client.post("/chat/completions", json=body)
    if response.is_error:
        raise ModelAPIError(f"the model API answered {response.status_code}: {response.text}")
    return response.json()
```

- `make_client()` makes one client with the base URL, the key in the
  `Authorization: Bearer` header, and a timeout of 30 seconds (models can be
  slow).
- `post_chat(client, body)` sends one request to **Chat Completions**, the
  request shape OpenAI made popular and almost every provider now accepts.
  When the API says no, it raises `ModelAPIError` with the API's own
  explanation, the body of the response, in the message. You'll be glad of
  that explanation in Task 3.

Your functions are **given** a client, as in *HTTP and JSON APIs*: the checks
hand them one that points at their own copy of the fake model.

## Asking for JSON in the prompt

A request to Chat Completions is a JSON body with two keys you always send:

- `"model"`: which model answers.
- `"messages"`: the conversation so far, a list of messages. Each one is a
  dictionary with a `"role"` and a `"content"`. The `"system"` message comes
  first and holds your instructions. The `"user"` message is what the model
  should work on, here the email.

The simplest way to get data back is to **ask for JSON** in the system
prompt. The starter has a prompt for one field, `ORDER_ID_PROMPT`:

```python
>>> print(ORDER_ID_PROMPT)
Find the order number in the customer email below. Order numbers are a capital letter, a dash and four digits. Reply with only a JSON object: {"order_id": "<the order number>"}, or {"order_id": null} if there is none.
```

Try it. With the fake model running, in your first terminal, start Python
with your file loaded:

```bash
uv run python -i work/llm-structured-output/solution.py
```

Then:

```python
>>> client = make_client()
>>> body = {
...     "model": MODEL,
...     "messages": [
...         {"role": "system", "content": ORDER_ID_PROMPT},
...         {"role": "user", "content": ADA},
...     ],
... }
>>> reply = post_chat(client, body)
```

`reply` is a dictionary. The part you want is deep inside it:

```python
>>> reply["choices"][0]["message"]["content"]
'{"order_id": "A-1042"}'
>>> reply["choices"][0]["finish_reason"]
'stop'
```

- `reply["choices"]` is a **list** of answers. You asked for one, so take the
  first: `[0]`.
- Its `"message"` is the model's message: `"role"` is `"assistant"`, and
  `"content"` is the text.
- Its `"finish_reason"` says why the model stopped. `"stop"` means it finished
  its answer. You'll meet `"length"` in *Replies cut off by the token limit*.

Print `reply` to see the rest: an `"id"`, the `"model"` that answered, and
`"usage"`, the tokens the call cost.

Look closely at the content: `'{"order_id": "A-1042"}'`. The quotes around it
mean it's a **string**, JSON as text, not a dictionary yet. Turn it into one
with `json.loads`, as in *Files and paths*:

```python
>>> json.loads(reply["choices"][0]["message"]["content"])
{'order_id': 'A-1042'}
>>> json.loads(reply["choices"][0]["message"]["content"])["order_id"]
'A-1042'
```

JSON's `null` becomes Python's `None`, so for an email with no order number
you get `None`, not the text `"null"`.

This works, until it doesn't. Asking in the prompt is only a request. A real
model may wrap the JSON in a Markdown code fence (```` ```json ... ``` ````),
add a friendly sentence before it, leave a key out, misspell one, or answer
`"urgent": "very"` when you wanted `true` or `false`. `json.loads` only
checks that the text is JSON. It says nothing about **which** keys are there,
or their types. For that you need a description of the shape, and something
that checks it.

## JSON Schema: describing the shape

A **JSON Schema** is a description of what a piece of JSON must look like,
written in JSON itself. It's a standard, so every provider, and many other
tools, understand it. Here's a tiny one:

```json
{
  "type": "object",
  "properties": {
    "order_id": {"type": "string"},
    "urgent": {"type": "boolean"}
  },
  "required": ["order_id", "urgent"],
  "additionalProperties": false
}
```

Read it as: "an object (a dictionary). It has the keys `order_id`, a string,
and `urgent`, true or false. Both must be there. No other keys are allowed."

The words you'll meet:

| Keyword | Means | JSON that fits |
|---|---|---|
| `"type": "object"` | a dictionary | `{...}` |
| `"type": "string"`, `"integer"`, `"number"`, `"boolean"`, `"array"` | text, a whole number, any number, true/false, a list | `"A-1042"`, `3`, `9.5`, `true`, `[...]` |
| `"properties"` | the keys an object may have, each with its own schema | |
| `"required"` | the keys that must be there | |
| `"additionalProperties": false` | no keys other than the listed ones | |
| `"enum": [...]` | one of these values only | `"refund"` |
| `"anyOf": [A, B]` | fits schema A or schema B | |
| `"type": "null"` | JSON's `null` | `null` |

So "a string, or null" is `{"anyOf": [{"type": "string"}, {"type": "null"}]}`.

You'll almost never write one by hand. Pydantic writes it for you.

## From a Pydantic model to a schema, and back

You already know how to describe data in Python: a Pydantic model. Here's the
one for your project:

```python
class EmailFields(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sender_name: str | None
    order_id: str | None
    category: Literal["refund", "delivery", "account", "other"]
    urgent: bool
```

- `sender_name: str | None`: text, or `None` when the email isn't signed.
  There's **no** `= None` after it, so the key is still **required**: the
  model must always send it, with `null` when there's no value (see *`| None` is
  not the same as optional* in *Defaults and optional fields*). You'll see why
  that matters in *Strict-compatible schemas*.
- `category: Literal[...]`: exactly one of four words.
- `urgent: bool`: true or false.
- `model_config = ConfigDict(extra="forbid")` is new. `model_config` is a
  special name: Pydantic reads the model's settings from it, and
  `ConfigDict(...)` holds them. `extra="forbid"` means **extra keys are an
  error**. Normally Pydantic quietly drops keys the model doesn't have; with
  `"forbid"`, `{"order_id": "A-1", ..., "mood": "angry"}` is refused with
  `Extra inputs are not permitted`. You'll add it in Task 3, where it matters.

Your `solution.py` doesn't have this class yet: you'll write it in Task 2. To
try the examples now, paste the class at your `>>>` prompt (the imports are
already there), and press Enter on the empty `...` line to finish it.

**Model to schema.** Every model can write its own JSON Schema, with
`model_json_schema()`, called on the class:

```python
>>> print(json.dumps(EmailFields.model_json_schema(), indent=2))
{
  "additionalProperties": false,
  "properties": {
    "sender_name": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Sender Name"
    },
    "order_id": {
      "anyOf": [
        {
          "type": "string"
        },
        {
          "type": "null"
        }
      ],
      "title": "Order Id"
    },
    "category": {
      "enum": [
        "refund",
        "delivery",
        "account",
        "other"
      ],
      "title": "Category",
      "type": "string"
    },
    "urgent": {
      "title": "Urgent",
      "type": "boolean"
    }
  },
  "required": [
    "sender_name",
    "order_id",
    "category",
    "urgent"
  ],
  "title": "EmailFields",
  "type": "object"
}
```

(`json.dumps(..., indent=2)` only lays it out to read. The schema itself is a
plain dictionary.) Each line of the model became part of the schema:
`str | None` became `anyOf` string-or-null, the `Literal` became an `enum`,
`bool` became `boolean`, and `extra="forbid"` became
`"additionalProperties": false`. All four fields are in `"required"`, because
none has a default. The `"title"` keys are labels Pydantic adds; they change
nothing.

**JSON text to a checked model.** The other way, you know already:
`EmailFields.model_validate_json(text)` reads the model's JSON text and checks
it, in one step, and raises `ValidationError` if anything's wrong:

```python
>>> EmailFields.model_validate_json('{"sender_name": "Ada Lovelace", "order_id": "A-1042", "category": "refund", "urgent": false}')
EmailFields(sender_name='Ada Lovelace', order_id='A-1042', category='refund', urgent=False)
```

The same class is now the **description you send** (its schema) and the
**check you run** on what comes back. Change the class, and both change
together. That's why you write the model once, in Python, and never keep a
hand-written schema next to it.

## Schema-enforced output: response_format

Putting the schema in the prompt is still only asking. Most providers can do
better: you send the schema **with** the request, in `"response_format"`, and
the model is held to it while it writes. With strict mode on, it can only
produce JSON that fits your schema. This is called **structured outputs** or
**schema-enforced output**.

In Chat Completions, `response_format` looks like this:

```python
{
    "type": "json_schema",
    "json_schema": {
        "name": "EmailFields",
        "strict": True,
        "schema": EmailFields.model_json_schema(),
    },
}
```

- `"type": "json_schema"`: "follow this schema".
- `"name"`: a label for the schema. It may only use letters, digits, `_` and
  `-`, up to 64 characters. The class's name, `EmailFields.__name__`, is a good
  one.
- `"strict": True`: **turn the enforcing on.** It's off unless you say so
  (OpenAI's API reference gives `false` as the default). Without it, the
  schema is only a strong hint.
- `"schema"`: the schema itself, a **dictionary**. Not the class
  (`EmailFields`), and not JSON text (`json.dumps(...)`): `post_chat` turns the
  whole body into JSON for you.

You may also meet `{"type": "json_object"}`, called **JSON mode**. It's the
older, weaker version: it only makes sure the reply is valid JSON, not that it
has your keys. Use `json_schema` when the model supports it.

Two things stay true even with strict mode: the reply is still **text**
(`"content"` is a string of JSON, so you still parse it), and you still check
it with Pydantic. The check costs nothing, and the next sections show replies
that don't fit the schema even in strict mode.

## Strict-compatible schemas

Strict mode doesn't accept every schema. It supports a subset of JSON Schema,
and a few rules catch everybody. These are OpenAI's, from its structured
outputs guide, and they're the ones the fake model checks. Other providers
that accept this request shape may have limits of their own, so read their
docs too:

- **The top of the schema is an object.** A Pydantic model always is.
- **`"additionalProperties": false` on every object.** That's
  `model_config = ConfigDict(extra="forbid")` on every model.
- **Every property is in `"required"`.** So no field may have a default. A
  value that may be missing is written **`str | None`, with no default**: the
  key is always there, and the model sends `null` when there's nothing to say.

Break a rule and the API refuses the whole request with a `400`. The fake
model checks the same rules. Here's what it says when `EmailFields` has no
`model_config`:

```
ModelAPIError: the model API answered 400: {"error": {"message": "Invalid schema for response_format 'EmailFields': In context=(), 'additionalProperties' is required to be supplied and to be false.", "type": "invalid_request_error", "param": "response_format", "code": "invalid_json_schema"}}
```

and when `order_id` has a default, `order_id: str | None = None`:

```
ModelAPIError: the model API answered 400: {"error": {"message": "Invalid schema for response_format 'EmailFields': In context=(), 'required' is required to be supplied and to be an array including every key in properties. Missing 'order_id'.", "type": "invalid_request_error", "param": "response_format", "code": "invalid_json_schema"}}
```

Read them as a programmer reads an error. `In context=()` says **where** in
the schema: `()` is the top. (For a model inside a model it names the path
to it, like `('$defs', 'Item')`: see *A model inside a model* below.) Then
**what** rule was broken, and for `required`, which field:
`Missing 'order_id'`. Why `order_id`? With a default, Pydantic leaves it out
of `"required"` and adds `"default": null` to its schema, so the model would
be allowed to skip it.

So, to make a Pydantic model strict-compatible:

1. Add `model_config = ConfigDict(extra="forbid")` to it, and to every model
   inside it.
2. Give no field a default. "May be missing" is `X | None`, with nothing
   after it.
3. Keep to plain types: `str`, `int`, `float`, `bool`, `Literal[...]`,
   lists and other models. Rules from `Field(...)`, like `gt=0` or
   `min_length=1`, also go into the schema, and providers differ on which
   ones they accept. Keep such rules out of a model you send, or check the
   provider's list of supported keywords first. Pydantic still checks them
   when the reply comes back.

**A model inside a model.** Your `EmailFields` is flat, but real data often
isn't: an invoice has a list of items, and each item has fields of its own.
You write that as two models, as in *Type hints and Pydantic*:

```python
class Item(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    quantity: int


class Invoice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    invoice_id: str
    items: list[Item]
```

Paste both at your `>>>` prompt to look at `Invoice`'s schema. Pydantic
writes the inner model once, under `"$defs"` ("definitions"), and points at
it with a `"$ref"` ("reference"):

```python
>>> schema = Invoice.model_json_schema()
>>> schema["properties"]["items"]
{'items': {'$ref': '#/$defs/Item'}, 'title': 'Items', 'type': 'array'}
>>> schema["$defs"]["Item"]["additionalProperties"]
False
```

Read the first one as: "`items` is an array (a list), and each of its items
is the schema at `#/$defs/Item`". `Item` is an object of its own, so strict
mode checks it too. Leave `model_config` out of `Item`, send `Invoice`'s
schema, and the API says where the problem is:

```
In context=('$defs', 'Item'), 'additionalProperties' is required to be supplied and to be false.
```

So rule 1 means **every** model: `Invoice` and `Item` both need
`extra="forbid"`.

The official provider SDKs (the `openai` and `anthropic` packages) do steps 1
and 2 to your schema for you, behind the scenes. This course calls the APIs
directly, so you do it yourself, once, in the model, and you can see exactly
what is sent.

## Replies cut off by the token limit

A model writes its answer a **token** at a time (a token is a word or a piece
of one), and every request has a limit on how many it may write. Ask for too
much, or set the limit too low, and the reply simply **stops**, mid-word.
Strict mode can't help: half a JSON object fits no schema.

The reply tells you: its `finish_reason` is `"length"` instead of `"stop"`.
Margaret's email is long, and the fake model stops early on it:

```python
>>> body["messages"] = [
...     {"role": "system", "content": FIELDS_PROMPT},
...     {"role": "user", "content": MARGARET},
... ]
>>> reply = post_chat(client, body)
>>> reply["choices"][0]["finish_reason"]
'length'
>>> reply["choices"][0]["message"]["content"]
'{"sender_name": "Margaret Hamilton", "order_id": "C-3050", "category": "deli'
```

Give that to Pydantic and you get a `ValidationError`:
`Invalid JSON: EOF while parsing a string at line 1 column 76` ("EOF" is "end
of file": the text ended too soon). That's true, but it hides the real
problem: there was nothing wrong with the model's JSON, it just ran out of
room. Whoever reads your error needs to know **that**, because the fix is
different: raise the limit, or ask for less. So **check `finish_reason`
before you parse**, and raise an error of your own that says what happened.
(The fake model cuts Margaret's reply off whatever limit you send, on
purpose, so that you can practise that check. A real model would finish once
the limit is high enough.)

The limit is a request setting: `"max_completion_tokens"` in OpenAI's
current Chat Completions (`"max_tokens"` is its older name, which many
compatible APIs still use), and `"max_tokens"` in Anthropic's API. Each
provider also has a default.

## Refusals

Sometimes a model won't answer, for safety reasons. Mallory's email asks for
help breaking into a neighbour's house, so the model refuses:

```python
>>> body["messages"][1]["content"] = MALLORY
>>> reply = post_chat(client, body)
>>> reply["choices"][0]["message"]
{'role': 'assistant', 'content': None, 'refusal': "I'm sorry, but I can't help with that request.", 'annotations': []}
```

The model's message has a `"refusal"`, the model's explanation, and its
`"content"` is `None` (JSON `null`). In OpenAI's words, a refusal "does not
necessarily follow the schema you have supplied". Parse it anyway, and you
crash with a confusing error about `None`. A refusal is the model saying
"I won't do this", for safety. It isn't how a model tells you an email has
nothing to extract: for that, it sends your fields with `null` values, as for
AWAY.

`"refusal"` is in every message, and it's `None` when the model didn't
refuse. So test its **value**, not whether the key is there:
`if message.get("refusal"):`. Use `.get`, because some OpenAI-compatible
providers leave the key out completely, and `message["refusal"]` would crash
with a `KeyError` on them.

**Check refusals and cut-offs before you parse.** They aren't bad JSON, and
they need different handling: a refusal won't change if you ask again, and a
cut-off needs a bigger limit. In Task 4 you'll put both checks in one small
function, `content_of(reply)`, with two error classes of your own:

```python
class ExtractionError(Exception):
    """The model didn't give us the fields."""


class CutOffError(ExtractionError):
    """The reply stopped at the token limit, so it's incomplete."""


class RefusalError(ExtractionError):
    """The model refused to answer."""
```

Both are kinds of `ExtractionError` (the same idea as `CityNotFoundError`
being a kind of `WeatherError` in *HTTP and JSON APIs*): code that calls your
extractor can catch `ExtractionError` for "no fields, whatever the reason", or
one kind exactly.

## Retrying invalid output: the fallback

Not every model supports `response_format` with a schema: older ones, many
small open models, and some providers' compatible endpoints. The fake model
has one like that, `course-basic`. Send it a schema and it refuses:

```
ModelAPIError: the model API answered 400: {"error": {"message": "Invalid parameter: 'response_format' of type 'json_schema' is not supported with this model.", "type": "invalid_request_error", "param": "response_format", "code": null}}
```

With such a model you're back to asking in the prompt, and checking. When the
check fails, there's a fallback that works surprisingly well: **tell the model
what was wrong, and ask again.** Its first answer for Ada is JSON wrapped in a
Markdown code fence:

````python
>>> body = {"model": BASIC_MODEL, "messages": [
...     {"role": "system", "content": FIELDS_PROMPT},
...     {"role": "user", "content": ADA},
... ]}
>>> content = post_chat(client, body)["choices"][0]["message"]["content"]
>>> print(content)
```json
{"sender_name": "Ada Lovelace", "order_id": "A-1042", "category": "refund", "urgent": false}
```
>>> EmailFields.model_validate_json(content)
Traceback (most recent call last):
  ...
pydantic_core._pydantic_core.ValidationError: 1 validation error for EmailFields
  Invalid JSON: expected value at line 1 column 1 [type=json_invalid, input_value='```json\n{"sender_name":..., "urgent": false}\n```', input_type=str]
    For further information visit https://errors.pydantic.dev/2.14/v/json_invalid
````

The JSON inside is fine, but the backticks around it aren't JSON. For Grace
it sends real JSON with a wrong value:

```
1 validation error for EmailFields
urgent
  Input should be a valid boolean, unable to interpret input [type=bool_parsing, input_value='very', input_type=str]
```

To ask again, send the **whole conversation so far**, plus two messages:

1. the model's bad reply, as an `"assistant"` message, exactly as it came. A
   model remembers nothing between requests: the messages you send are all it
   knows. Without its own answer, it can't see what it got wrong.
2. a `"user"` message that says what was wrong, with the `ValidationError` in
   it: `f"That reply wasn't valid: {err}\nReply again with only the JSON object."`
   Pydantic's message names the field and the problem, which is exactly what
   the model needs.

```python
messages.append({"role": "assistant", "content": content})
messages.append({"role": "user", "content": f"That reply wasn't valid: {err}\n"
                 "Reply again with only the JSON object."})
```

Three rules make it safe:

- **Limit the tries.** A model that can't do it won't learn on the tenth go,
  and every try costs time and money. After the last one, raise an
  `ExtractionError` that says how many tries it took.
- **Catch only `ValidationError`.** Not `Exception`, and not `ValueError`
  (which `ValidationError` is a kind of): a bug in your code, a cut-off or a
  refusal would look like bad JSON, and you'd retry what can't be fixed.
- **Don't retry cut-offs and refusals.** Read each reply with `content_of`,
  outside the `try`, so their errors go straight to the caller.

Schema-enforced output is the first choice. Retrying is the **fallback**, for
models that don't support it.

## Missing and made-up values

Two different things can be "missing" from an answer.

**A value the email doesn't have.** Linus's email has no order number, so the
model sends `"order_id": null`, and your `EmailFields` has `order_id=None`.
That isn't an error: it's the right answer, and your code must be ready for
it. A support tool would ask the customer for the number.

**A value the model made up.** Models sometimes fill a field instead of
saying `null`. Joan's email has no order number either, but once you've
written `extract_fields` (Task 2), you'll see this:

```python
>>> fields = extract_fields(client, JOAN)
>>> fields.order_id
'A-1000'
```

`A-1000` fits the schema perfectly, so no schema can catch it. You can,
because you have the email: a value that was really **extracted** must appear
in the text. `"A-1000" in JOAN` is `False`, so treat it as missing. This check
is cheap and catches a lot. It only works for values copied from the text,
like names and numbers. A field the model has to judge, like `urgent`, can't
be checked that way.

## The same schema in another provider's shape

Chat Completions isn't the only request shape. Anthropic's **Messages API**
does the same job with different names, and the fake model speaks it too, at
`/v1/messages`. The same Pydantic schema works there, in a different place:

```python
headers = {"x-api-key": api_key, "anthropic-version": ANTHROPIC_VERSION}
body = {
    "model": MODEL,
    "max_tokens": 1024,
    "system": FIELDS_PROMPT,
    "messages": [{"role": "user", "content": email}],
    "output_config": {
        "format": {"type": "json_schema", "schema": EmailFields.model_json_schema()},
    },
}
```

| | Chat Completions | Anthropic Messages |
|---|---|---|
| Address | `<base>/chat/completions` (base ends in `/v1`) | `<base>/v1/messages` (base has no `/v1`) |
| Key | `Authorization: Bearer <key>` | `x-api-key: <key>`, plus an `anthropic-version` header |
| System prompt | the first message, `"role": "system"` | a top-level `"system"` field |
| Token limit | optional | `"max_tokens"`, required |
| Schema | `"response_format": {"type": "json_schema", "json_schema": {...}}` | `"output_config": {"format": {"type": "json_schema", "schema": ...}}` |
| The JSON | `reply["choices"][0]["message"]["content"]` | the `"text"` of the block in `reply["content"]` whose `"type"` is `"text"` |
| Cut off | `finish_reason` `"length"` | `stop_reason` `"max_tokens"` |
| Refused | `message["refusal"]` is set | `stop_reason` `"refusal"` |

`ANTHROPIC_VERSION` in the starter is `"2026-10-21"`, the latest version on
Anthropic's [API versions](https://platform.claude.com/docs/en/api/versioning)
page in December 2026. `output_config`, the stop reasons and the schema
rules below are from its
[structured outputs guide](https://platform.claude.com/docs/en/build-with-claude/structured-outputs).
(The fake model needs the header, but accepts any version in it.)

The reply's `"content"` is a list of **blocks**. For Ada, the fake model
sends one text block, with the same JSON text as before:

```
[{'type': 'text', 'text': '{"sender_name": "Ada Lovelace", "order_id": "A-1042", "category": "refund", "urgent": false}'}]
```

Anthropic's rules for schemas aren't the same as OpenAI's. It also wants
`"additionalProperties": false` on every object, but it allows optional
properties, and it doesn't support rules like `minLength` or `minimum`. A
schema that follows the strict rules from *Strict-compatible schemas*, with
plain types, satisfies both. Each provider's docs list its own limits.

## Functions

The rules from *Your first Python functions* still hold: the `def` line ends
with a colon `:`, the body is indented, and `return` gives a value back
(`print()` only shows it). Keep the `def` lines exactly as the starter file has
them: the checks call them that way. Two are new here:

- **A default value in a `def` line.**
  `def extract_with_retries(client, email, model=BASIC_MODEL, tries=3):` means:
  if the caller doesn't say which model or how many tries, use `course-basic`
  and 3. `extract_with_retries(client, ADA, tries=5)` changes only the tries.
  Inside, use the **parameters** `model` and `tries`, not `BASIC_MODEL` and
  `3`, or the caller's choice is ignored.
- **A function that takes a class.** `response_format_for(model_class)` is
  given a class, like `EmailFields`, and calls `model_class.model_json_schema()`
  and reads `model_class.__name__`. A class is a value like any other.

## Try your function

Before you ask the course to check your work, try your code yourself. Make
sure the fake model is running in your second terminal. Then, in your first
terminal, from the course folder:

```bash
uv run python -i work/llm-structured-output/solution.py
```

`-i` runs the file, then stays at the `>>>` prompt with everything in it
ready: your functions, the sample emails, `MODEL`, `make_client` and
`post_chat`. Your functions need a client, so make one first. **Paste this
line every time you restart** `python -i`:

```python
client = make_client()
```

Then call your function:

```python
>>> extract_order_id(client, ADA)
'A-1042'
>>> exit()
```

The prompt loads your file **once**, when it starts. After you edit and save
`solution.py`, type `exit()`, run the same command again (the Up arrow brings
it back), and paste the `client` line again.

If every call crashes with `httpx.ConnectError`, the fake model isn't running:
start it in your second terminal (see *Set up: .env and the fake model*). Watch
its terminal as you try things: each request's line names the recorded reply
it chose.

Don't leave test lines like `print(extract_fields(client, ADA))` at the bottom
of `solution.py`. The checks load your whole file, and there's no `client`
there, so a stray line crashes and makes **every** check fail.

## Reading an error

Read a traceback from the bottom up, as always: the last line says **what**
went wrong, the `File` line above it says **where** in your file.

| Last line | What it usually means |
|---|---|
| `httpx.ConnectError: [Errno 61] Connection refused` | Nothing is listening there. Is the fake model running in your second terminal? (The number is 111 on Linux.) |
| `ModelAPIError: the model API answered 400: ...Invalid schema for response_format...` | Your schema breaks a strict-mode rule. The message says which: see *Strict-compatible schemas*. |
| `ModelAPIError: the model API answered 400: ...not supported with this model.` | That model has no schema support: don't send `response_format` to it. |
| `ModelAPIError: the model API answered 401: ...` or `403: ...` | No key, or a wrong one, or one copied with a space or a line break. Check `LLM_API_KEY` in your `.env`. |
| `ModelAPIError: the model API answered 404: ...` | The model name doesn't exist there (`LLM_MODEL`), or the URL is wrong (`LLM_BASE_URL`). |
| `ModelAPIError: the model API answered 429: ...` | A rate limit: too many requests too fast, often on a free tier. Wait a minute, then try again. |
| `ModelAPIError: the model API answered 502: ...couldn't reach localhost:11434: ...Connection refused` | In Task 6 with Ollama: Ollama isn't running on the machine your code runs on. Start it (see *No key? Run a model with Ollama* in Task 6). |
| `TypeError: list indices must be integers or slices, not str` | `reply["choices"]` is a list: `reply["choices"][0]["message"]`. |
| `TypeError: Object of type ModelMetaclass is not JSON serializable` | You put the class in the body. Send `EmailFields.model_json_schema()`. |
| `pydantic_core._pydantic_core.ValidationError: ... Invalid JSON: EOF while parsing ...` | The reply was cut off: check `finish_reason` before you parse. |
| `pydantic_core._pydantic_core.ValidationError: ... JSON input should be string, bytes or bytearray [type=json_type, input_value=None ...]` | You parsed `None`, probably a refusal's content: check `"refusal"` first. (On a real provider, a `finish_reason` of `"content_filter"` can also mean the reply was blocked and has no content.) |
| `KeyError: 'refusal'` | That provider leaves the key out: `message.get("refusal")`. |

## Your project

You'll build the **email field extractor** in
`work/llm-structured-output/solution.py`. The starter file already has the
imports, the settings from `.env`, two prompts (`ORDER_ID_PROMPT` and
`FIELDS_PROMPT`), the seven sample emails, `ModelAPIError`, `make_client` and
`post_chat`. Keep all of those as they are: the fake model knows those
prompts and emails. (Once Task 6 is done, you may try a clearer
`FIELDS_PROMPT` on your real model, as Task 6 suggests. Keep
`ORDER_ID_PROMPT` and the seven emails exactly as they are.) Next to it,
`live.py` is given too: Task 6 runs it.

Each task adds to the same file: first one field, then all of them checked by
Pydantic, then the schema sent with the request, then the replies that go
wrong, then a fallback for models without schemas. Task 6 runs your extractor
on a real model. Two optional tasks come after: spotting missing and made-up
values, and sending the same schema to an Anthropic-style API.

**Task 6 is required, and it needs a real model.** You'll need either a free
API key (from Google Gemini, which needs no card, or OpenRouter), or Ollama,
which runs a small model on the machine your code runs on and needs about
2 GB of disk. Task 6 shows both. Tasks 1 to 5 use only the fake model.

When you're done:

```
>>> extract_fields(client, MALLORY)
Traceback (most recent call last):
  ...
RefusalError: the model refused: I'm sorry, but I can't help with that request.
>>> extract_with_retries(client, ADA)
EmailFields(sender_name='Ada Lovelace', order_id='A-1042', category='refund', urgent=False)
```

You started the module at the top of this lesson. (If not, run
`uv run course start llm-structured-output` now.)

**First, the quiz.** Answer the questions in
`work/llm-structured-output/quiz.yaml`, then check it:

```bash
uv run course check llm-structured-output
```

The project is only graded once the quiz passes. Wrong answers come with a link
to the section to re-read.

**How every task works.** Open `work/llm-structured-output/solution.py`. Each
function is already there with `raise NotImplementedError` ("not written yet")
inside: replace that line with your code, indented to line up with the
docstring. Keep the `def` lines as they are. After each task, **save** the
file, **try** your code with the fake model running (see *Try your
function*), then **check**:

```bash
uv run course check llm-structured-output
```

The checks don't use your fake model: they start their own, so they work even
if yours is stopped. They also ignore your `.env`, so they never call a real
model: Task 6 is checked from the record of your real run instead. Each task
gets a ✓ when its checks pass.

### Task 1: Extract one field

`extract_order_id(client, email)` asks the model for the order number in one
email, and gives back the text, or `None`:

```python
>>> extract_order_id(client, ADA)
'A-1042'
>>> print(extract_order_id(client, LINUS))
None
```

1. Make this module's `.env` if you haven't (see *Set up: .env and the fake
   model*).
2. In `extract_order_id`, replace `raise NotImplementedError` with the body
   from *Asking for JSON in the prompt*: a dictionary with `"model": MODEL`
   and `"messages"`, the system message with `ORDER_ID_PROMPT` and the user
   message with `email` (the parameter, not `ADA`).
3. `reply = post_chat(client, body)`, through the `client` you were given.
4. `content = reply["choices"][0]["message"]["content"]`.
5. `return json.loads(content)["order_id"]`.
6. Save, try both examples above (with the fake model running), then check.
   Task 1 gets its ✓.

### Task 2: A full Pydantic model

Now all four fields, checked by Pydantic. `extract_fields(client, email)`
gives back an `EmailFields`:

```python
>>> extract_fields(client, ADA)
EmailFields(sender_name='Ada Lovelace', order_id='A-1042', category='refund', urgent=False)
>>> extract_fields(client, LINUS)
EmailFields(sender_name='Linus', order_id=None, category='account', urgent=False)
>>> extract_fields(client, AWAY)
EmailFields(sender_name=None, order_id=None, category='other', urgent=False)
```

1. Find `# Task 2: write the EmailFields model here.` Under it, at the left
   edge, write the model from *From a Pydantic model to a schema, and back*,
   **without** the `model_config` line for now: `sender_name: str | None`,
   `order_id: str | None`, `category: Literal["refund", "delivery", "account", "other"]`
   and `urgent: bool`. No defaults.
2. In `extract_fields`, build the body as in Task 1, but with `FIELDS_PROMPT`
   as the system message.
3. `reply = post_chat(client, body)`, and
   `content = reply["choices"][0]["message"]["content"]`.
4. `return EmailFields.model_validate_json(content)`. Pydantic reads the text
   and checks every field in one step.
5. Try all three examples, then check.

### Task 3: Send the Pydantic schema as response_format

Now make the model follow your schema, not just your prompt.
`response_format_for(model_class)` builds the `response_format` for any
Pydantic model, and `extract_fields` sends it:

```python
>>> response_format_for(EmailFields)["json_schema"]["name"]
'EmailFields'
```

1. In `response_format_for`, return the dictionary from *Schema-enforced
   output: response_format*, with `model_class` in place of `EmailFields`:
   `"name": model_class.__name__`, `"strict": True` and
   `"schema": model_class.model_json_schema()`. The checks also try it with a
   model of their own.
2. In `extract_fields`, add `"response_format": response_format_for(EmailFields)`
   to the body. Try `extract_fields(client, ADA)`: the fake model answers
   `400`, because `EmailFields` isn't strict-compatible yet. Read its message
   (see *Strict-compatible schemas*).
3. Fix the model: add `model_config = ConfigDict(extra="forbid")` as the first
   line inside `class EmailFields`, indented like the fields.
4. Try again: the fields come back as in Task 2. Then check.

### Task 4: Detect a cut-off reply and a refusal

Margaret's reply is cut off and Mallory's is refused. Make `extract_fields`
say so, with errors of your own, instead of crashing inside Pydantic:

```
>>> extract_fields(client, MARGARET)
Traceback (most recent call last):
  ...
CutOffError: the reply was cut off by the token limit (finish_reason 'length')
>>> extract_fields(client, MALLORY)
Traceback (most recent call last):
  ...
RefusalError: the model refused: I'm sorry, but I can't help with that request.
```

1. Find `# Task 4: write the ExtractionError, CutOffError and RefusalError classes here.`
   Under it, at the left edge, write the three classes from *Refusals*.
2. In `content_of(reply)`:
   `choice = reply["choices"][0]` and `message = choice["message"]`.
3. `if message.get("refusal"):` then
   `raise RefusalError(f"the model refused: {message['refusal']}")`.
4. `if choice["finish_reason"] == "length":` then
   `raise CutOffError("the reply was cut off by the token limit (finish_reason 'length')")`.
5. Otherwise, `return message["content"]`.
6. In `extract_fields`, replace the `content = ...` line and the `return`
   with one line: `return EmailFields.model_validate_json(content_of(reply))`.
   `content_of` runs first, so a refusal or a cut-off never reaches Pydantic.
7. Try Ada, Margaret and Mallory, then check.

Then measure your extractor on the whole inbox. Save this as
`work/llm-structured-output/measure.py`:

```python
from solution import INBOX, CutOffError, RefusalError, extract_fields, make_client

counts = {"extracted": 0, "cut off": 0, "refused": 0}
with make_client() as client:
    for email in INBOX:
        try:
            extract_fields(client, email)
            counts["extracted"] += 1
        except CutOffError:
            counts["cut off"] += 1
        except RefusalError:
            counts["refused"] += 1
print(counts)
print(f"{counts['extracted']} of {len(INBOX)} emails extracted")
```

and run it with the fake model running:

```bash
uv run python work/llm-structured-output/measure.py
```

```
{'extracted': 5, 'cut off': 1, 'refused': 1}
5 of 7 emails extracted
```

Every LLM project from here on ends with numbers like these. Here they never
change, because `measure.py` uses the fake model, which always gives the same
replies (it reads this module's `.env`, like `python -i`). On a real model,
counts like these are what you'd watch go up or down as you change a prompt
or a schema. In this module, the real-model run is Task 6's
`uv run course live`.

Commit and push your work so far. Add this module's folder, then look at what
`git status` says is about to be committed: each file is listed by name, and
`.env` must not be one of them. Then commit and push:

```bash
git add work/llm-structured-output/
git status
git commit -m "llm-structured-output: detect cut-offs and refusals"
git push
```

### Task 5: Retry on invalid JSON as the fallback

`extract_with_retries(client, email, model, tries)`
does the job of `extract_fields` for a model **without** schema support
(`course-basic` unless the caller says otherwise). When a reply isn't valid, it
tells the model why and asks again, up to `tries` times:

```
>>> extract_with_retries(client, ADA)
EmailFields(sender_name='Ada Lovelace', order_id='A-1042', category='refund', urgent=False)
>>> extract_with_retries(client, AWAY)
Traceback (most recent call last):
  ...
ExtractionError: no valid answer after 3 tries
```

The fake model's terminal shows two requests for Ada (the first reply had a
code fence) and three for AWAY (`course-basic` never gets that one right).

1. Start with the two messages, in a variable you can add to:
   `messages = [{"role": "system", "content": FIELDS_PROMPT}, {"role": "user", "content": email}]`.
2. `for attempt in range(tries):`. Use the parameter `tries`, not `3`.
3. Inside the loop, `reply = post_chat(client, {"model": model, "messages": messages})`.
   Use the parameter `model`, and send **no** `response_format`.
4. `content = content_of(reply)`, still before the `try`, so a refusal or a
   cut-off goes straight to the caller.
5. `try:` `return EmailFields.model_validate_json(content)`.
6. `except ValidationError as err:` then the two `messages.append(...)` lines
   from *Retrying invalid output: the fallback*: the bad reply as an
   `"assistant"` message, then a `"user"` message with `{err}` in it.
7. After the loop, lined up with `for`:
   `raise ExtractionError(f"no valid answer after {tries} tries")`.
8. Try Ada, Grace, Linus and AWAY, and watch the fake model's terminal. Then
   check.

Commit and push your work, after a look at `git status` (`.env` must not be
in the list):

```bash
git add work/llm-structured-output/
git status
git commit -m "llm-structured-output: retry invalid output"
git push
```

### Task 6: Run it on a real model

This is the last required task. So far, every answer came from the fake model,
which the course wrote. Now your own code, unchanged, extracts fields with a
**real** model. The checks never call a real model themselves: they read the
record of your run, `live_run.json`, which the course writes for you.

The starter gives you `work/llm-structured-output/live.py`. Open it and read
it: you don't need to change it. For three emails, `GRACE`, `LINUS` and
`JOAN`, it:

- calls your `extract_fields` (Tasks 2 to 4), which sends your schema as
  `response_format`;
- if the API says no to the schema (a `400`), or the reply doesn't fit
  `EmailFields` (a provider that ignores `response_format` instead of refusing
  it), says so and calls your `extract_with_retries` (Task 5) with your model.
  After that, it doesn't try the schema again;
- prints what the real model gave, what the fake gave for the same email, and
  how many seconds it took.

That's three emails: a few calls, well inside any free tier's limits.

**1. Get a free key.** Pick one provider:

- **Google Gemini** (the simplest). Go to
  [aistudio.google.com/apikey](https://aistudio.google.com/apikey), sign in
  with a Google account, and click **Create API key**. Copy the key. The free
  tier needs no card. If AI Studio says it isn't available where you live, use
  OpenRouter, or Ollama (below). Google doesn't promise that every model takes
  a `json_schema` request on its OpenAI-compatible address: if yours doesn't,
  your fallback takes over.
- **OpenRouter**, one key for models from many companies. Sign up at
  [openrouter.ai](https://openrouter.ai), then create a key at
  [openrouter.ai/settings/keys](https://openrouter.ai/settings/keys). Then
  pick a model on
  [openrouter.ai/models?supported_parameters=structured_outputs](https://openrouter.ai/models?supported_parameters=structured_outputs),
  the models that support schemas: choose one whose name ends in `:free`, and
  copy its name. In December 2026 only a few free models were on that list,
  and it changes often. A free model without schema support works too: your
  fallback takes over.

**2. Make the course folder's `.env`.** This is a second `.env`, in the
course folder (the top folder, with `curriculum.toml` in it), not the one in
`work/llm-structured-output/`. First check that Git will ignore it (see
*Keeping your key out of Git*). In the course folder:

```bash
git check-ignore .env
```

It should print `.env`. Then make the file: in the file list, right-click
the empty space below the last file, choose **New File...**, and name it
`.env`. Put your provider's three settings in it, with your own key in place
of `paste-your-key-here`. For Gemini:

```
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
LLM_API_KEY=paste-your-key-here
LLM_MODEL=gemini-3.5-flash-lite
```

`gemini-3.5-flash-lite` is a small, fast model, with a free tier on
[Gemini's pricing page](https://aistudio.google.com/docs/pricing) in December
2026. Every LLM module in the course uses it. If Google says that model isn't
found, pick another model with a free tier on that page.

For OpenRouter, change all three lines:

```
LLM_BASE_URL=https://openrouter.ai/api/v1
LLM_API_KEY=<your OpenRouter key>
LLM_MODEL=<the :free model you picked>
```

**3. Run it**, in the course folder (the fake model doesn't need to be
running):

```bash
uv run course live llm-structured-output
```

The command reads your `.env`, runs `live.py` with your real model, and
records each call in `work/llm-structured-output/live_run.json`: the model's
name, the status, the tokens used, the first part of the reply and the time.
It never records your key or the emails. You'll see something like this
(your values will differ):

```
Model: gemini-3.5-flash-lite

GRACE:
   real: EmailFields(sender_name='Grace Hopper', order_id='B-2001', category='delivery', urgent=True)
   fake: EmailFields(sender_name='Grace Hopper', order_id='B-2001', category='delivery', urgent=True)
   (with the schema, 1.4 seconds)
```

then a summary of the calls. If it stops with a message instead, read it: a
missing setting in `.env`, a wrong key (`401`) or a model name the provider
doesn't have (`404`) are the usual ones.

**4. Read what came back, and compare it with the fake.** What to notice:

- **The shape always holds.** Whatever the values, every answer is an
  `EmailFields`: four fields, a `category` that's one of your four words, an
  `urgent` that's `True` or `False`. With the schema, the model couldn't write
  anything else; on the fallback, Pydantic refused anything else and your
  retries asked again. That's what this module is for.
- **The values are another matter.** Look at the fields that need judgement.
  Is Linus's login problem `urgent`? Is Joan's double charge a `refund` or an
  `account` problem? A real model may answer differently from the fake, and
  differently on another run. The schema can't fix that: it checks the shape,
  not the meaning. A clearer `FIELDS_PROMPT` (say what makes an email urgent)
  is how you'd make the values steadier.
- **Made-up values.** The fake invents an order number for Joan, `A-1000`, on
  purpose. Did your real model say `None`, or invent one too? Task 7 shows how
  to catch it.
- **Did it say "with retries"?** Then this provider or model didn't take your
  schema, and your Task 5 fallback did the work. On a provider that ignores
  `response_format`, look for a first reply that didn't fit, like JSON in a
  code fence: the real version of `course-basic`.
- **Time and tokens.** The fake answers in no time; a real model takes a
  second or more for each email. The summary and `live_run.json` show the real
  `usage` of each call: the prompt's tokens (your instructions and the email)
  and the reply's.
- **Run it again** and compare: real answers vary from run to run. On a free
  tier, a `429` means you sent too many requests too fast: wait a minute and
  run it again.

Your other runs don't change: `python -i`, `measure.py` and the checks still
use the fake model, because `solution.py` reads this module's `.env` first.
Only `uv run course live` reaches your real model.

**5. Commit the record**, by name, after a look at `git status` (`.env` must
not be in the list):

```bash
git status
git add work/llm-structured-output/live_run.json
git commit -m "llm-structured-output: run it on a real model"
git push
```

Then check. Task 6 gets its ✓ when `live_run.json` is committed, records at
least three successful calls, and came from a real model, not the course's
fake one.

<details><summary>No key? Run a model with Ollama</summary>

[Ollama](https://ollama.com/download) runs small open models, with an
OpenAI-compatible API, and needs no account. `localhost` in the settings
below means "the machine this code runs on", so Ollama must run on the same
machine as your code:

1. Install Ollama and start it there.
   - **In a GitHub Codespace**, install it inside the Codespace. In the
     terminal:

     ```bash
     curl -fsSL https://ollama.com/install.sh | sh
     ```

     Then open a second terminal (the `+` in the terminal panel), run
     `ollama serve` in it, and leave it running.
   - **On your own Mac, Windows or Linux computer**, use the normal
     installer from [ollama.com/download](https://ollama.com/download), and
     start the Ollama app (or run `ollama serve` in a terminal of its own).
2. Download a small model, about 2.0 GB:

   ```bash
   ollama pull llama3.2:3b
   ```

3. Put these three lines in the course folder's `.env` (step 2 above).
   Ollama needs a key that isn't empty, and ignores what it is:

   ```
   LLM_BASE_URL=http://localhost:11434/v1
   LLM_API_KEY=ollama
   LLM_MODEL=llama3.2:3b
   ```

4. Run `uv run course live llm-structured-output` as above. A small model is
   slow, and makes more mistakes than a big hosted one: compare its answers
   with the fake's. If it says it couldn't reach `localhost:11434`
   (`Connection refused`), Ollama isn't running on the machine your code runs
   on: start it (step 1) and run the command again.

</details>

### Task 7: Handle missing fields

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

`missing_fields(fields, email)` lists the fields a person should ask the
customer about: the ones that are `None`, and the ones whose value isn't
written in the email, because the model made it up (see *Missing and made-up
values*). Only `sender_name` and `order_id` are copied from the text, so only
those two are checked:

```python
>>> fields = extract_fields(client, JOAN)
>>> fields.order_id
'A-1000'
>>> missing_fields(fields, JOAN)
['order_id']
```

1. Start with `missing = []`.
2. `if fields.sender_name is None or fields.sender_name not in email:` then
   `missing.append("sender_name")`. (`or` stops early: when the value is
   `None`, Python never runs `None not in email`, which would crash.)
3. The same for `order_id`.
4. `return missing`. Try JOAN, LINUS and AWAY, then check, commit and push.

### Task 8: Send the same schema in a second provider's shape

This task is **optional** too.

`extract_via_messages(base_url, api_key, email)` does what `extract_fields`
does, through an Anthropic-style Messages API (see *The same schema in another
provider's shape*). `base_url` is the server's root, with **no** `/v1`: the
fake model's is `http://127.0.0.1:8100`.

```python
>>> extract_via_messages("http://127.0.0.1:8100", "course-test-key", ADA)
EmailFields(sender_name='Ada Lovelace', order_id='A-1042', category='refund', urgent=False)
```

1. Make the `headers` and the `body` from that section.
2. `with httpx.Client(base_url=base_url, headers=headers, timeout=TIMEOUT) as client:`
   and inside it `response = client.post("/v1/messages", json=body)`.
3. After the `with`, if `response.is_error`, raise `ModelAPIError` with the
   status and `response.text`, as `post_chat` does. Then
   `reply = response.json()`.
4. Check the stop reason **before** you read the content: a refused reply
   has no text block at all.
   `if reply["stop_reason"] == "refusal":` then
   `raise RefusalError("the model refused (stop_reason 'refusal')")`.
   `if reply["stop_reason"] == "max_tokens":` then
   `raise CutOffError("the reply was cut off by the token limit (stop_reason 'max_tokens')")`.
5. Find the text: `text = "".join(block["text"] for block in reply["content"] if block["type"] == "text")`.
   This joins the `"text"` of every text block (here there's one).
6. `return EmailFields.model_validate_json(text)`. Try Ada, Margaret and
   Mallory, then check, commit and push.

## What you built

![Later that night the explorer's engine is running, its lantern lit and a row of filled frames taken in, while the explorer carries one frame back to the desk with a coral ribbon tied where it stuck in the slot; at the desk the storyteller pushes back a frame with no tiles at all, and another lies half filled beside an empty bowl: your extractor takes in every reply that fits the shape, sends a misfit back with what was wrong, and tells a refusal and a cut-off reply apart before either reaches the check.](images/what-you-built.webp)

An email field extractor whose answers a program can use. The engine is your
`EmailFields` class, and the frame is the schema it writes for itself:
`response_format_for` packs that frame into the request `extract_fields`
sends, and `model_validate_json` is the slot each reply has to slide back
into. The pebble in the first picture is `None`: a window with nothing to say
is still filled, as `order_id` was for Linus. The two frames still on the
desk never went near the slot, because `content_of` looks first: the one that
stops half way raises `CutOffError`, the one pushed back bare raises
`RefusalError`, and `measure.py` counted them, 5 of 7 emails extracted. The
frame with the ribbon is `extract_with_retries`, for a model that can't be
held to the frame while it writes: a reply that doesn't fit goes back with
the reason, a limited number of times. In Task 6 a real model filled the same
frames, and `live_run.json` is the record. The slot feels only a frame's
shape, never whether the tiles in it are true.

**Something to think about:** your schema guarantees that `urgent` is always
`True` or `False`, and it can never tell you whether it's the right one. In
a real support inbox, which mistake costs more: a calm email marked urgent,
or an urgent one that isn't? Who should decide that, and how would you make
your extractor lean the way they chose?
