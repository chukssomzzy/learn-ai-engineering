# How LLMs work, for builders

A **large language model** (an **LLM**) is the program behind chat assistants
such as ChatGPT, Claude and Gemini. In the rest of this course you'll build
programs that send text to one and use what comes back. Before you write the
first call, you need to know a few things about how a model reads, writes and
charges, because they decide what your program costs and why it behaves the
way it does:

- a model reads and writes **tokens**, not letters or words, and you pay per
  token;
- it can only look at so many tokens at once (its **context window**);
- it remembers nothing between calls, so a chat sends the whole conversation
  again every time;
- it picks each next token **at random**, and two settings, **temperature**
  and **top-p**, shape how;
- **reasoning models** think before they answer, in tokens you never see, but
  pay for.

You'll build a **cost estimator** that turns all of this into numbers:

```
>>> conversation_cost("example-large", CHAT)
0.00105
>>> try_settings(SCORES, temperature=0.2, top_p=1.0)
{'mango': 917, 'apple': 80, 'banana': 3}
>>> round(actual_cost(reasoner), 6), round(estimated_cost(record), 6)
(0.00698, 0.000205)
```

Most of the module runs on your own computer, for free: the course gives you a
tokenizer, an example price list and some recorded replies, and you get the
same numbers as this lesson. In the last required task you send one question
to a **real** model, with a free key of your own, and see how its real token
counts compare with your estimate.

Start the module now, so your files are ready while you read:

```bash
uv run course start llm-basics
```

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt. The lines under
  it are what Python shows back. Lines starting with `...` are the rest of a
  block: Python shows the `...` for you, and you press Enter on an empty `...`
  line to run the block.
- Commands like `uv ...` with no `>>>` in front: type them in the
  **terminal**. If you see `>>>`, type `exit()` first.
- Other code blocks: Python code for a file.

**Start the prompt with `uv run python`, not plain `python`.** The tokenizer
and Pydantic are installed in the course's own environment, and `uv run` is
what uses it. The examples build on each other, so type them at **one**
prompt, in order.

## What a language model does

A language model does one thing: given some text, it guesses what comes
**next**. Not the whole answer at once: one small piece, called a **token**.
Then it adds that token to the text and guesses again, and again, until it
guesses "the end" or hits a limit:

```
The capital of France is          -> " Paris"
The capital of France is Paris    -> "."
The capital of France is Paris.   -> (the end)
```

A chat model is the same thing, trained on conversations. Your question,
plus a little formatting that marks who said what, is the text; the reply is
what it guesses comes next.

![An old storyteller at the foot of a vast library tower continues a row of glowing tiles that a small explorer set on his desk, one tile at a time, while four candidate tiles hover by his hand, the likelier ones glowing brighter: a model reads your tokens and adds the next one, picked at random by probability, again and again.](images/one-tile-at-a-time.webp)

Two words you'll meet all the time:

- the **input** (or **prompt**) is everything you send: instructions,
  conversation, documents;
- the **output** (or **completion**) is what the model writes back.

## Tokens

A model doesn't read letters or words. It reads **tokens**: chunks of text
from a fixed list made before the model was trained, its **vocabulary**.
Common words are one token each. Rare words are split into pieces. Spaces,
punctuation and line breaks are tokens or parts of tokens too.

The program that cuts text into tokens is the **tokenizer**. Each model comes
with its own. The course ships one, from a small open model called
SmolLM2-135M, so you can count tokens without the internet:

```python
>>> from course.tokenizer import count_tokens, load_tokenizer
>>> tok = load_tokenizer()
>>> tok.encode("Hello, world!").tokens
['Hello', ',', 'Ġworld', '!']
>>> count_tokens("Hello, world!")
4
```

`Ġ` marks a token that starts with a space: `Ġworld` is " world". Its
vocabulary has 49,152 tokens, and each one has a number, its **id**. The model
itself only ever sees the ids:

```python
>>> tok.encode("Hello, world!").ids
[19556, 28, 905, 17]
```

Long or unusual words cost more tokens than their length suggests:

```python
>>> tok.encode("unbelievably").tokens
['un', 'belie', 'v', 'ably']
```

So does text that isn't English, because most tokenizers learned mostly from
English text:

```python
>>> count_tokens("The capital of France is Paris.")
7
>>> count_tokens("Bonjour, je m'appelle Ada.")
10
```

A rule of thumb for English: **one token is about 4 characters**, or about
three-quarters of a word. Use it for a guess in your head. In code, count with
a tokenizer.

## Every model has its own tokenizer

Different models cut the same text differently: their vocabularies differ.
The same sentence may be 7 tokens for one model, 8 for another, and 6 for a
third. So the course's tokenizer gives you an **estimate** of what a hosted
model will count, not the exact number.

The exact number comes from the model's provider, after the call: every reply
says how many tokens you sent and received, in a part called **`usage`** (see
*Reading usage*). That is the number you are billed for. Count with a
tokenizer to plan **before** a call; read `usage` to know **after** it.

## The context window

A model can only look at so many tokens at once. That limit is its **context
window**. It's measured in tokens, and it holds **everything** in one call:
the input you send **and** the output the model writes. Windows run from a few
thousand tokens for small models you run yourself to around a million for
some hosted ones.

What happens when you go over:

- **The input is too long:** most APIs refuse the call with an error that says
  so. A few cut the input down for you, which can silently drop the part you
  cared about.
- **The output runs out of room**, or reaches the limit on output tokens you
  set: the reply stops mid-sentence. You set that limit with a parameter in
  the request: `max_tokens` in most chat APIs (OpenAI's newer name for it is
  `max_completion_tokens`). The reply says why it stopped; module 28,
  *Structured output*, shows how to spot it.

![The storyteller sees only what lies on his lamp-lit desk, a long row of glowing tiles with an empty stretch kept clear for his reply, while older tiles that don't fit hang over the far edge into the dark, where a small explorer holds them: the context window is the room on the desk, input and output together, and whatever isn't on it the model never sees.](images/the-desk-it-can-see.webp)

A long chat fills the window turn after turn (see the next section). Keeping
the history inside it is your program's job: see *Fitting a long chat into
the window*.

## The model remembers nothing between calls

A model has no memory of earlier calls. To hold a conversation, your program
sends the **whole conversation so far** with every new question, as a list of
**messages**. Each message has a `role` (who said it) and `content` (what was
said):

```python
chat = [
    {"role": "system", "content": "You are a patient Python tutor. Keep answers short."},
    {"role": "user", "content": "What is a list in Python?"},
    {"role": "assistant", "content": "A list holds several values in order, like [1, 2, 3]."},
    {"role": "user", "content": "How do I add an item to one?"},
]
```

- `system`: instructions from your program, the **system prompt**. It's sent
  with every call.
- `user`: what the person wrote.
- `assistant`: what the model answered before. Your program keeps these and
  sends them back.

To ask the third question, you send all of the above, plus the model's
second answer, plus the new question. So **every turn costs more input than
the one before**: the first question is sent 3 times in a 3-turn chat, the
system prompt too. That's why long chats get expensive, and why they
eventually overflow the context window.

(Some APIs can keep the conversation on their side, so you send only the new
message. The model still reads the whole history each time, and you still
pay for it as input.)

## Knowledge cut-off dates

A model learns from text collected up to some date, its **knowledge
cut-off**. It knows nothing that happened after it. Ask about a library
released last month, a price that changed, or this week's news, and it may
answer confidently with something that was true once, or invent something
that never was.

Making things up like this is called **hallucination**, and it isn't only
about recent events. A model can state a wrong fact, a function that doesn't
exist or a source nobody wrote, in the same confident tone as a right answer.
Sounding sure is not evidence: check anything that matters.

What this means for you as a builder:

- **Look up the cut-off date** on the provider's page for each model. It's
  usually months before the model was released, and the model is then used
  for months or years after that.
- **Don't trust a model's own idea of its cut-off**, or of today's date. It
  only knows the date if your program tells it, for example in the system
  prompt.
- **For anything recent or private, give the model the facts** in the input,
  and ask it to answer from them. Later modules build exactly this.

## What a call costs

Providers charge per token, with **two prices**: one for input tokens and one
for output tokens. Output is usually several times dearer. Prices are given
in **dollars per million tokens**. Here are the course's **example** prices.
They are made up, but shaped like a real price list. Real prices differ
between models and change often, so read them on your provider's pricing page.

| Model | Input ($ per million) | Output ($ per million) |
|---|---|---|
| `example-mini` | 0.15 | 0.60 |
| `example-large` | 2.50 | 10.00 |
| `example-reasoner` | 1.10 | 4.40 |

The cost of one call is:

```
cost = (input tokens × input price + output tokens × output price) / 1,000,000
```

A call to `example-large` with 2,000 tokens in and 500 out:

```python
>>> (2000 * 2.50 + 500 * 10.00) / 1_000_000
0.01
```

One cent. That sounds like nothing, until a chat sends its history again on
every turn, or a program makes a thousand calls an hour. (`1_000_000` is the
same as `1000000`: Python lets you put `_` between digits so big numbers are
easier to read.)

Floats don't add up exactly, so a cost can come out as
`0.006979500000000001`. That's normal: it's the closest a float can get. Keep
the full number in your calculations, and round only when you show it:
`round(cost, 6)`.

## From scores to probabilities: softmax

When a model guesses the next token, it doesn't pick one straight away. It
gives **every** token in its vocabulary a **score** (a **logit**): the higher
the score, the more the model thinks that token fits. Then the scores become
probabilities, and one token is picked at random.

Here are made-up scores for five tokens that could come after "My favourite
fruit is". (A real model scores all 49,152 tokens, or however many its
vocabulary has.)

```python
>>> scores = {"mango": 2.0, "apple": 1.5, "banana": 1.0, "kiwi": 0.0, "durian": -1.5}
```

The step from scores to probabilities is called **softmax**:

1. Raise *e* (about 2.718) to the power of each score, with `math.exp(score)`.
   That makes every number positive, and the highest score by far the
   biggest.
2. Divide each by their total, so they add up to 1.

```python
>>> import math
>>> weights = {token: math.exp(score) for token, score in scores.items()}
>>> total = sum(weights.values())
>>> probs = {token: weight / total for token, weight in weights.items()}
>>> {token: round(p, 3) for token, p in probs.items()}
{'mango': 0.467, 'apple': 0.283, 'banana': 0.172, 'kiwi': 0.063, 'durian': 0.014}
```

So "mango" comes next about 47% of the time, and "durian" about 1% of the
time. Probabilities are floats, so they may add up to `0.9999999999999999`
rather than exactly `1.0`. Compare floats with a tolerance, not `==`:

```python
>>> math.isclose(sum(probs.values()), 1.0)
True
```

## Temperature

**Temperature** changes how strongly the pick favours the top-scoring
tokens. Divide every score by the temperature **before** `math.exp`:

```python
>>> def softmax_at(scores, temperature):
...     weights = {token: math.exp(score / temperature) for token, score in scores.items()}
...     total = sum(weights.values())
...     return {token: round(weight / total, 3) for token, weight in weights.items()}
...
>>> softmax_at(scores, 1)
{'mango': 0.467, 'apple': 0.283, 'banana': 0.172, 'kiwi': 0.063, 'durian': 0.014}
>>> softmax_at(scores, 0.2)
{'mango': 0.918, 'apple': 0.075, 'banana': 0.006, 'kiwi': 0.0, 'durian': 0.0}
>>> softmax_at(scores, 2)
{'mango': 0.342, 'apple': 0.266, 'banana': 0.207, 'kiwi': 0.126, 'durian': 0.059}
```

- **Temperature 1** leaves the probabilities as the model made them.
- **Below 1** (0.2 here), the gaps between scores grow: the likely token gets
  even likelier. Output is more predictable, more repetitive.
- **Above 1** (2 here), the gaps shrink: unlikely tokens get a real chance.
  Output is more varied, and more often odd.
- **Temperature 0** would divide by zero. APIs take it to mean "always pick
  the top-scoring token". That's called **greedy** decoding. It's as
  predictable as a model gets, though a hosted model may still vary a little
  from call to call.

APIs take a temperature from 0 to 1 or from 0 to 2, depending on the
provider, and most use 1 when you don't send one. Low values suit tasks with one
right answer (pulling facts out of text, classifying); higher values suit
brainstorming and writing. A low temperature makes the output more
**repeatable**, not more **correct**: if the top-scoring token is wrong, the
model now picks it nearly every time.

## Top-p

**Top-p** (also called **nucleus sampling**) cuts off the unlikely tail.
Sort the tokens from most to least likely, and keep them until their
probabilities add up to at least `top_p`. Throw the rest away, and scale the
kept ones up so they add up to 1 again.

With `top_p = 0.5` and the temperature-1 probabilities above: mango (0.467)
isn't enough on its own, so add apple: 0.467 + 0.283 = 0.750, which reaches
0.5. Keep those two. Banana, kiwi and durian can never be picked now:

```python
>>> kept = {"mango": probs["mango"], "apple": probs["apple"]}
>>> total = sum(kept.values())
>>> {token: round(p / total, 3) for token, p in kept.items()}
{'mango': 0.622, 'apple': 0.378}
```

The token that takes the total past `top_p` is kept. With `top_p = 0.4`,
mango alone (0.467) is enough, so only mango is left. `top_p = 1.0` keeps
everything.

Temperature reshapes the odds; top-p removes the long tail of strange
choices. Providers' docs usually say to change one or the other, not both.

## Picking a token with a seed

The last step picks one token, at random, each as likely as its probability.
Python's `random` module does it:

```python
>>> import random
>>> rng = random.Random(42)
>>> [rng.choices(list(probs), weights=list(probs.values()))[0] for _ in range(5)]
['apple', 'mango', 'mango', 'mango', 'apple']
```

- `random.Random(42)` makes a **random number generator** of your own,
  started from a **seed**, 42. The same seed always gives the same "random"
  numbers, on any computer and any recent Python. That's what lets you (and
  the checks) repeat an experiment exactly.
- `rng.choices(tokens, weights=...)` picks from `tokens`, each as likely as
  its weight. It gives back a **list** (of one item, unless you ask for
  more), so `[0]` takes the token out of it.
- `list(probs)` is the tokens; `list(probs.values())` is their probabilities,
  in the same order.

Make a new `random.Random(42)` and you get the same five tokens again. Some
APIs take a `seed` too, but a hosted model may still answer differently now
and then, so don't build on getting the same reply twice.

## Reasoning models

A **reasoning model** works through a problem before it answers: it writes
out steps, checks them, and tries again, much as you would on scrap paper.
Only then does it write the reply you see. Those thinking steps are tokens
too, called **reasoning tokens** (or **thinking tokens**). Three things
follow:

- **You don't see them.** The reply has only the answer. Some providers show a
  short summary of the thinking, but you still pay for all of it.
- **They're billed as output tokens**, at the output price. A short answer
  can cost hundreds or thousands of hidden tokens.
- **They take room** in the context window, and count towards any limit you
  set on output tokens. Set the limit too low, and the model can spend it all
  thinking and have none left for the answer.

Reasoning models are much better at maths, code and multi-step problems. For
simple tasks they are slower and dearer for no gain.

### Effort instead of temperature

You control a reasoning model mainly by how much it thinks, not by
temperature:

- **An effort level**, such as `"low"`, `"medium"` or `"high"`. OpenAI's chat
  API calls it `reasoning_effort`; Anthropic's API calls it `effort`; Gemini's
  calls it `thinking_level`. More effort usually means better answers on hard
  problems, more reasoning tokens, and a bigger bill.
- **A thinking budget**, on some models: the most tokens it may spend
  thinking, such as Gemini 2.5's `thinking_budget`. It's the older style:
  newer models mostly use an effort level.

Which values each model accepts varies, so check the model's page.

Many reasoning models don't let you change the temperature (or top-p): they
are tuned to think at their own setting. What happens if you send one
anyway **varies by provider, and by model**: one may refuse the call, another
may accept only the default value. Here is an error body that one provider's
API (OpenAI's) has sent back for a temperature on a reasoning model, with the
status code 400:

```json
{
  "error": {
    "message": "Unsupported parameter: 'temperature' is not supported with this model.",
    "type": "invalid_request_error",
    "param": "temperature",
    "code": "unsupported_parameter"
  }
}
```

So don't send a temperature to a reasoning model unless its docs say it takes
one. If your program talks to several models, leave it out for those that
don't.

## The KV cache

Inside the model, a step called **attention** lets each token look back at
the tokens before it, to work out which of them matter. For that, every token
the model has processed gets two lists of numbers, its **keys** and
**values**. While it writes a reply, the model keeps the keys and values of
every token so far in memory: the **KV cache**. So each new token needs work
only for itself; the earlier ones are read from the cache, not worked out
again.

That explains a pattern you'll see in every reply. Before the first output
token, the model processes your whole prompt at once, a step often called
**prefill**: the longer the prompt, the longer the wait. After that, the
output streams out one token at a time.

Providers use the same idea between calls. When a request starts with
exactly the same tokens as one they processed recently, they can keep the
processed form of that start, the **prefix**, and reuse it instead of working
it out again. Those reused input tokens are what
`prompt_tokens_details.cached_tokens` counts, and providers bill them for
less than ordinary input. The prefix must match **exactly, from the very
first token**: change one word near the start, and everything after it is
processed, and billed, in full again.

What it means for you as a builder: put the parts that don't change first
(the system prompt, instructions, examples) and the parts that change last
(the newest question, the user's data). You still send the whole prompt with
every call, as in *The model remembers nothing between calls*; caching only
makes the repeated start cheaper and faster.

Module 30, *Context engineering and memory*, uses providers' prompt caching
to make a long chat cheaper.

## Reading usage

Every reply from a chat API comes with a `usage` block: the provider's own
count of the tokens it billed. This is what a reply from OpenAI's Chat
Completions API looks like, shortened. Many providers use the same shape.

```json
{
  "model": "example-reasoner",
  "choices": [
    {"message": {"role": "assistant", "content": "The ball costs $0.05. ..."}, "finish_reason": "stop"}
  ],
  "usage": {
    "prompt_tokens": 41,
    "completion_tokens": 1576,
    "total_tokens": 1617,
    "prompt_tokens_details": {"cached_tokens": 0},
    "completion_tokens_details": {"reasoning_tokens": 1536}
  }
}
```

- `prompt_tokens`: the input tokens.
- `completion_tokens`: the output tokens, **including** the reasoning tokens.
  This is what the output price applies to.
- `total_tokens`: the two added up.
- `completion_tokens_details.reasoning_tokens`: how many of the output tokens
  were hidden reasoning. Here, 1,536 of the 1,576. Only 40 tokens are the
  answer you can read.
- `prompt_tokens_details.cached_tokens`: how many of the input tokens were a
  prefix the provider had processed recently, and may bill for less (see
  *The KV cache*).

So the cost is `prompt_tokens` at the input price plus `completion_tokens` at
the output price. **Don't add `reasoning_tokens` on top**: they're already
inside `completion_tokens`. That's how OpenAI's Chat Completions API counts,
and many providers copy it, but not all: some have been seen to leave the
thinking out of `completion_tokens` and count it only in `total_tokens`
(Gemini's OpenAI-compatible API is one). So make a habit of it: if
`total_tokens` is more than `prompt_tokens` + `completion_tokens`, the gap is
usually hidden thinking, and it's billed too. The `..._details` parts are
optional: some models and providers leave them out, or send `null`. Other
APIs name these fields differently (Anthropic's, for example, calls the two
counts `input_tokens` and `output_tokens`), so check the docs of the API you
use.

`usage` is data from outside your program, so read it with a Pydantic model,
as in *Type hints and Pydantic*. Pydantic ignores fields you don't list, so
list only the ones you need:

```python
>>> from pydantic import BaseModel
>>> class Details(BaseModel):
...     reasoning_tokens: int | None = None
...
>>> class TokenCounts(BaseModel):
...     prompt_tokens: int
...     completion_tokens: int
...     completion_tokens_details: Details | None = None
...
>>> counts = TokenCounts.model_validate({"prompt_tokens": 41, "completion_tokens": 1576,
...     "completion_tokens_details": {"reasoning_tokens": 1536}})
>>> counts.completion_tokens_details.reasoning_tokens
1536
>>> TokenCounts.model_validate({"prompt_tokens": 30, "completion_tokens": 22})
TokenCounts(prompt_tokens=30, completion_tokens=22, completion_tokens_details=None)
>>> TokenCounts.model_validate({"prompt_tokens": 30, "completion_tokens": 22,
...     "completion_tokens_details": {"reasoning_tokens": None}})
TokenCounts(prompt_tokens=30, completion_tokens=22, completion_tokens_details=Details(reasoning_tokens=None))
```

`| None = None` means: it may be missing, or `null`, and then it's `None`.
Real providers do both, for any field they don't report, so give `| None =
None` to every field you can live without. Then check for `None` before you
use it: a reasoning count of `None` means "not reported", and the honest
number to add up is 0.

## Why the estimate is too low

Count the same reasoning call with the course's tokenizer: the question is 34
tokens, the answer you can read is 38. The provider counted 41 in and 1,576
out. Three reasons, from smallest to biggest:

1. **A different tokenizer.** The provider's model cuts text its own way, so
   34 and 38 are near its numbers, but not equal.
2. **Formatting you don't see.** Each message is wrapped in a few special
   tokens that mark who's speaking, and providers may add instructions of
   their own. Your estimate counts only the text you wrote.
3. **Hidden reasoning.** By far the biggest: 1,536 output tokens you never
   saw, billed at the output price.

At `example-reasoner`'s prices that's about $0.0002 estimated against about
$0.0070 really paid: 34 times as much. For a model that doesn't reason, the
estimate lands close. For a reasoning model, the visible reply tells you
almost nothing about the bill, and the effort level changes it a lot (the
same question at `"low"` effort used 192 reasoning tokens instead of 1,536).
So:

- **Plan** with a tokenizer estimate, plus room for reasoning if the model
  reasons.
- **Measure** with `usage`, every call. Log it, add it up, and watch it.

## Fitting a long chat into the window

When a conversation gets too long for the context window (or too costly),
the simplest fix is to drop the **oldest** messages:

- **Keep the system prompt.** It holds your instructions. Drop it, and the
  model forgets how to behave.
- **Keep the newest message**: it's what the conversation is about right now,
  usually the question being asked.
- Drop the oldest of the others, one at a time, until the rest fits.

Remember that the window holds the reply too: if the window is 8,000 tokens
and you allow up to 1,000 tokens of output, the history must fit in 7,000.

Dropping old turns means the model forgets them. Module 30, *Context
engineering and memory*, does better: it summarises old turns instead of
dropping them.

## Calling a real model

Everything so far ran on your own computer. A real model runs on a
provider's servers. Your program sends it a request over HTTP (as in *HTTP
and JSON APIs*) and gets back the JSON you saw in *Reading usage*. The
starter's `call_model(base_url, key, model, messages)` does that for you.
The next module takes that call apart, piece by piece: the request, the
response, the errors and the key.

It needs three settings: the provider's **base URL**, your **API key** (how
the provider knows who's calling, and who to bill) and the **model**. Your
program reads them from `os.environ`, as `LLM_BASE_URL`, `LLM_API_KEY` and
`LLM_MODEL`, and they come from files called `.env`. Here's the short
version, enough for Task 6.

### The course's fake model

To try your code without a key, the course has a **fake model server**. It
answers like a real provider, from a script, and never calls a real model.
Start it in a **second terminal** (the `+` in the terminal panel), in the
course folder, and leave it running:

```bash
uv run course fake-llm llm-basics
```

Its first line says `Fake model server for llm-basics`. It listens at
`http://127.0.0.1:8100/v1` and accepts the key `course-test-key`, a practice
key that only the fake accepts. Stop it with Ctrl+C when you're done.

If it says `Port 8100 is already in use`, a fake model is already running in
another terminal. Look at that terminal's first line. If it names
`llm-basics`, use that one. If it names another module, its replies won't
fit this lesson: stop it with Ctrl+C there, and start this one again. (Or
start this one on another port, `uv run course fake-llm llm-basics --port
8101`, and change the port in `work/llm-basics/.env` to match:
`LLM_BASE_URL=http://127.0.0.1:8101/v1`.)

### Two .env files

A `.env` file holds one setting per line, `NAME=value`, with no quotes and no
spaces around the `=`. There are two:

- **`work/llm-basics/.env`** points at the fake. Make it from the example the
  starter gave you, from the course folder:

  ```bash
  cp work/llm-basics/.env.example work/llm-basics/.env
  ```

- **`.env` at the top of the course folder** holds your real provider's
  settings (see *Get a free key*). Every LLM module uses this one.

`main()` reads this module's `.env` first. A setting that's already set is
never changed, so a plain run (`uv run python work/llm-basics/solution.py`)
always asks the fake, and prints what this lesson shows. `uv run course live
llm-basics` sets the three settings itself, from the top `.env`, so that run
asks the real model.

### Keep your key out of Git

A key is like a password, and it can cost you money: anyone who finds it can
use your account. It lives in the top `.env`, never in your code, and Git
must never commit it. The course's `.gitignore` already ignores every `.env`.
Check it, from the course folder:

```bash
git check-ignore -v .env
```

It must print a line (the `.gitignore` line that ignores `.env`). If it
prints nothing, add a line that says just `.env` to the `.gitignore` at the
top of the course folder, and commit that. Never paste a key into a chat, an
issue or a screenshot.

If a key is ever **committed**, treat it as leaked, even if you never pushed
it: deleting it from the file in a new commit doesn't remove it from Git's
history. Delete the key from the file and commit, then delete the key on the
provider's site, make a new one, and put the new one only in `.env`.

### Get a free key

Pick one. Free tiers have limits, and providers change them. Read the terms
when you sign up: some free tiers are not offered in every country or to
people under 18, and some may use what you send to improve their models, so
send only made-up or public text. If one provider asks for a card or a phone
number you can't give, try the other, or Ollama.

**Gemini** (Google): go to
[aistudio.google.com/apikey](https://aistudio.google.com/apikey), sign in with
a Google account, and click **Create API key**. Your top `.env`:

```
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai
LLM_API_KEY=paste-your-key-here
LLM_MODEL=gemini-3.5-flash-lite
```

`gemini-3.5-flash-lite` is a current Flash-Lite model at the time of writing.
Google renames and retires models often: if you get a `404`, or AI Studio says
this one has no free tier, copy another name exactly from
[Google's list of models](https://ai.google.dev/gemini-api/docs/models).

**OpenRouter** (one key, models from many companies): sign up at
[openrouter.ai](https://openrouter.ai) and create a key in your account
settings. On [openrouter.ai/models](https://openrouter.ai/models), pick any
model whose name ends in `:free` (at the time of writing, limited to 20
requests a minute and 50 a day). Your top `.env`:

```
LLM_BASE_URL=https://openrouter.ai/api/v1
LLM_API_KEY=paste-your-key-here
LLM_MODEL=the-model-name-you-picked:free
```

**No key?** Run a model yourself with **Ollama**. Your code reaches it at
`localhost`, and `localhost` means the machine your code runs on, so Ollama
must run **there**:

- **In a GitHub Codespace**, install it inside the Codespace, from its
  terminal: `curl -fsSL https://ollama.com/install.sh | sh`. Then start it in
  a second terminal with `ollama serve`, and leave it running. (Ollama on
  your laptop can't be reached from a Codespace.) A small Codespace runs a
  model slowly, but it works.
- **On your own computer** (Mac, Windows or Linux), use the normal installer
  from [ollama.com](https://ollama.com). It starts Ollama for you.

Then download a model (about 2.0 GB):

```bash
ollama pull llama3.2:3b
```

Your top `.env`:

```
LLM_BASE_URL=http://localhost:11434/v1
LLM_API_KEY=ollama
LLM_MODEL=llama3.2:3b
```

Ollama needs no real key, but the setting can't be empty. Ollama must be
running while you use it. It's slower than a provider on most computers, but
its `usage` is real. It answers without thinking first, so it never reports
reasoning tokens.

## Functions

Every task is in `work/llm-basics/solution.py`, written the way you learned
in *Your first Python functions*:

- The `def` line ends with a colon `:`, and the body is indented by 4 spaces.
- `return` gives the value back to the caller. `print()` only shows it on the
  screen, and a function that reaches its end without a `return` gives back
  `None`.
- Keep the `def` lines exactly as the starter file has them: the checks call
  them that way.
- Later functions call earlier ones: `call_cost` uses the prices,
  `conversation_cost` calls `call_cost`, and so on. Write each piece once.
- `call_model()` and `main()` come written for you, and so do the two lines
  at the very bottom of the file. Those lines call `main()` when you run the
  file (`uv run python work/llm-basics/solution.py`), but not when the checks
  load it, and not with `python -i` (`sys.flags.interactive` is true then), so
  trying your functions never calls a model. Leave both as they are.

## Try your function

Before you ask the course to check your work, try your code yourself. Open
the prompt with your file loaded (from the course folder, the same place you
run `uv run course check`):

```bash
uv run python -i work/llm-basics/solution.py
```

`-i` means "run the file, then stay at the `>>>` prompt". Your functions and
everything at the top of the file (`PRICES`, `CHAT`, `SCORES`,
`load_recorded`, `try_settings`, `call_model`) are ready to use:

```python
>>> count("Hello, world!")
4
>>> exit()
```

When a call **should** raise, you'll see a traceback at the prompt. That's
good: check the bottom line says what you meant it to say.

The prompt loads your file **once**, when it starts. After you edit and save
`solution.py`, type `exit()` and run the same command again (the Up arrow key
brings it back).

Don't leave test lines like `print(count("Hello"))` at the bottom of
`solution.py`. The checks load your whole file, so a stray line that crashes
makes **every** check fail.

## Reading an error

Read a traceback from the bottom up, as always: the last line says **what**
went wrong, the `File` line above it says **where** in your file. These are
the ones you'll meet in this module:

| Last line | What it usually means |
|---|---|
| `ModuleNotFoundError: No module named 'course'` (or `'pydantic'`) | You started plain `python`. Use `uv run python -i work/llm-basics/solution.py`. |
| `KeyError: 'gpt-9'` | `PRICES` has no such model. Task 2 asks you to raise a clearer `ValueError` for it. |
| `ZeroDivisionError: float division by zero` | You divided by a temperature of 0. Handle 0 first: it means "always the top token". |
| `TypeError: unhashable type: 'list'` | You used a list where a token (a string) was expected. `rng.choices(...)` gives back a list: take `[0]`. |
| `TypeError: string indices must be integers, not 'str'` | You treated a message (or a string) as a dictionary, or the other way round. Print what you have. |
| `AttributeError: 'NoneType' object has no attribute 'reasoning_tokens'` | `completion_tokens_details` was missing, so it's `None`. Check for `None` first. |
| `ValidationError: ... Field required` | The usage has no such field. Give it `\| None = None` if a provider may leave it out. |
| `ValidationError: ... Input should be a valid integer ... input_value=None` | The usage sent `null` for that field. Write it `\| None = None` (for example `reasoning_tokens: int \| None = None`), and count `None` as 0. |
| `NameError: name 'Usage' is not defined` | Write the `Usage` model (Task 5) above the functions that use it. |
| `NameError: name 'record' is not defined` (or `'reasoner'`, `'records'`) | You restarted the prompt, so the names you typed earlier are gone. Type the lines that make them again: `records = load_recorded()`, `record = records[1]`, `reasoner = record["response"]`. |
| `httpx.ConnectError: [Errno 61] Connection refused` | Nothing is listening at the base URL. On a plain run, that's the fake model: start it (`uv run course fake-llm llm-basics`) in a second terminal. If the base URL you ran with uses port `11434`, that's Ollama, and it isn't running on the machine your code runs on (see the next row). (The `Errno` number varies.) |
| `httpx.HTTPStatusError: Server error '502 Bad Gateway' ...` during `uv run course live` | `course live` couldn't reach your provider (`reply_preview` in `work/llm-basics/live_run.json` says `couldn't reach ...`). If `LLM_BASE_URL` is Ollama's (`localhost:11434`) and it says `Connection refused`, Ollama isn't running on the machine your code runs on: in a Codespace, start `ollama serve` in another Codespace terminal (see *Get a free key*). Otherwise, check `LLM_BASE_URL` and your internet connection. |
| `httpx.HTTPStatusError: Client error '400 Bad Request' ...` or `'403 Forbidden'` | The provider refused the request. Some providers, Gemini among them, answer a wrong key with 400 rather than 401; 403 can also mean the key may not use that model, or the free tier isn't offered where you are. Read the provider's own message (see below the table), then check `LLM_API_KEY` and `LLM_MODEL` in the top `.env`. |
| `httpx.HTTPStatusError: Client error '401 Unauthorized' ...` | The key is missing or wrong. Check `LLM_API_KEY` in the top `.env`: no quotes, no spaces. |
| `httpx.HTTPStatusError: Client error '404 Not Found' ...` | The URL or the model name is wrong. Check `LLM_BASE_URL` (no `/` at the end) and `LLM_MODEL` in the top `.env`: copy the model name exactly from the provider's list of models. |
| `httpx.HTTPStatusError: Client error '429 Too Many Requests' ...` | You hit a free tier's limit. Wait a minute (or until tomorrow, for a daily limit) and try again. |
| `httpx.HTTPStatusError: Server error '500 ...'` (or `503`), or `httpx.ReadTimeout` | The provider is busy or having trouble; your code is fine. Wait a few minutes and run it again. On OpenRouter, a different `:free` model may work now. |

The status line doesn't say **why** the provider refused. Its own message
does: after `uv run course live llm-basics`, open
`work/llm-basics/live_run.json` and read `reply_preview`. For a failed call
it usually starts with `error:` and the provider's explanation. If it's
empty, go by the status code in the table. (If `course live` says it kept
an earlier record that worked, the file holds that one instead.)

## Your project

You'll build a **cost estimator** in `work/llm-basics/solution.py`. The
starter file already has the imports, the example `PRICES` table, a short
chat called `CHAT`, the `SCORES` from *From scores to probabilities*, and four
functions that are written for you:

- `load_recorded()` reads `work/llm-basics/recorded_calls.json`: three calls
  recorded in the shape OpenAI's Chat Completions API sends back (the model
  names and numbers are made up for the course). Each one is a dictionary
  with the `"request"` that was sent and the `"response"` that came back.
- `try_settings(scores, temperature, top_p)` picks a next token 1,000 times
  with your Task 4 functions, and counts how often each one came up.
- `call_model(base_url, key, model, messages)` sends messages to a model and
  gives back its reply (see *Calling a real model*).
- `main()` sends one question to a model with `call_model`, and prints its
  real token counts next to your estimate, with your Task 6 `compare`.

Each task adds to the same file: count tokens, then price one call, then a
whole chat, then see how sampling picks a token, then read what a reasoning
model really cost, then ask a real model and compare. An optional task trims
a chat to fit a context limit.

**The last required task needs a real model.** Tasks 1 to 5 and most of Task
6 run on your own computer, for free. The last step of Task 6 sends one
question to a real model, so you need a free key (Gemini or OpenRouter) or
Ollama by then (see *Get a free key*). Sign-ups can take a while, so get the
key now, while you work on the first tasks.

You started the module at the top of this lesson. (If not, run
`uv run course start llm-basics` now.)

**First, the quiz.** Answer the questions in `work/llm-basics/quiz.yaml`,
then check it:

```bash
uv run course check llm-basics
```

The project is only graded once the quiz passes. Wrong answers come with a link
to the section to re-read.

**How every task works.** Open `work/llm-basics/solution.py`. Each function
is already there with `raise NotImplementedError` ("not written yet") inside:
replace that line with your code, indented to line up with the docstring.
The docstring under each `def` says what the function must do. After each
task, **save** the file (Ctrl+S, or Cmd+S on a Mac), **try** your code (see
*Try your function*), then **check**:

```bash
uv run course check llm-basics
```

Each task gets a ✓ when its checks pass. The checker points at the next
unfinished task and explains what's wrong.

### Task 1: Count tokens

`count(text)` gives back how many tokens `text` is:

```python
>>> count("Hello, world!")
4
>>> count("unbelievably")
4
>>> count("")
0
```

1. In `count`, replace `raise NotImplementedError` with
   `return count_tokens(text)`. `count_tokens` is already imported at the top
   of the file (see *Tokens*).
2. Count tokens, not characters (`len(text)`) or words
   (`len(text.split())`), and not the 4-characters rule of thumb.
3. Try the examples above, and a sentence of your own. Then check. Task 1
   gets its ✓.

### Task 2: Cost of one call

`call_cost(model, input_tokens, output_tokens)` gives back what one call
costs, in dollars, at the `PRICES` for that model (see *What a call costs*):

```python
>>> call_cost("example-mini", 1_000_000, 0)
0.15
>>> call_cost("example-large", 2000, 500)
0.01
>>> call_cost("gpt-9", 10, 10)
Traceback (most recent call last):
  ...
ValueError: no price for model 'gpt-9'
```

1. First, a model with no price: `if model not in PRICES:`, then
   `raise ValueError(f"no price for model {model!r}")`. (`!r` shows the name
   in quotes.)
2. Then `price = PRICES[model]`. It's a dictionary like
   `{"input": 2.50, "output": 10.00}`.
3. Return the cost: input tokens times `price["input"]`, plus output tokens
   times `price["output"]`, all divided by `1_000_000`. The prices are per
   **million** tokens.
4. Don't round the result: later tasks add costs up, and rounding each one
   first makes the total wrong. Don't change `PRICES` either. Try the
   examples, then check.

### Task 3: Cost of a conversation

Three functions, for a chat like `CHAT` (see *The model remembers nothing
between calls*). Each `assistant` message in it is the reply to one call, and
that call sent **every message before it**:

```python
>>> count_messages(CHAT)
102
>>> turn_tokens(CHAT)
[(18, 27), (54, 21), (84, 18)]
>>> conversation_cost("example-mini", CHAT)
6.3e-05
>>> conversation_cost("example-large", CHAT)
0.00105
```

The input grows with every turn: 18, then 54, then 84 tokens. (`6.3e-05` is
how Python writes 0.000063: the `e-05` means "move the point 5 places
left".)

1. `count_messages(messages)`: add up `count(message["content"])` for every
   message. Count only the `"content"`, not the whole dictionary.
2. `turn_tokens(messages)`: start with `turns = []`. Loop with
   `for i, message in enumerate(messages):`. When
   `message["role"] == "assistant"`, the input is everything before it,
   `count_messages(messages[:i])`, and the output is `count(message["content"])`.
   Append the pair: `turns.append((input_tokens, output_tokens))`. Return
   `turns`.
3. The input is **all** of `messages[:i]`: the system prompt and the earlier
   replies too, not only the newest question. And not the reply itself:
   `messages[:i]` stops just before it.
4. `conversation_cost(model, messages)`: start a `total` at 0, loop over
   `turn_tokens(messages)`, and add `call_cost(model, input_tokens,
   output_tokens)` for each pair. Return the total.
5. Try the examples, then check.

### Task 4: See how temperature and top-p change the output

Three functions that do what a model does after it scores the next token (see
*From scores to probabilities: softmax*, *Temperature*, *Top-p* and *Picking
a token with a seed*). Then `try_settings`, already written, shows you what
they do:

```python
>>> {token: round(p, 3) for token, p in softmax(SCORES, 2).items()}
{'mango': 0.342, 'apple': 0.266, 'banana': 0.207, 'kiwi': 0.126, 'durian': 0.059}
>>> softmax(SCORES, 0)
{'mango': 1.0, 'apple': 0.0, 'banana': 0.0, 'kiwi': 0.0, 'durian': 0.0}
>>> {token: round(p, 3) for token, p in keep_top_p(softmax(SCORES, 1), 0.9).items()}
{'mango': 0.506, 'apple': 0.307, 'banana': 0.186}
>>> try_settings(SCORES, temperature=1, top_p=1.0)
{'mango': 473, 'apple': 287, 'banana': 164, 'kiwi': 64, 'durian': 12}
>>> try_settings(SCORES, temperature=0.2, top_p=1.0)
{'mango': 917, 'apple': 80, 'banana': 3}
>>> try_settings(SCORES, temperature=2, top_p=1.0)
{'mango': 338, 'apple': 266, 'banana': 224, 'kiwi': 116, 'durian': 56}
>>> try_settings(SCORES, temperature=1, top_p=0.5)
{'mango': 621, 'apple': 379}
>>> try_settings(SCORES, temperature=0, top_p=1.0)
{'mango': 1000}
```

Low temperature: nearly always mango. High temperature: even durian comes up
56 times. Top-p 0.5: only the two likeliest, ever.

1. `softmax(scores, temperature)`: first, temperature 0. `if temperature == 0:`
   find the top token, `best = max(scores, key=scores.get)`, and return a
   dictionary with `1.0` for `best` and `0.0` for every other token:
   `{token: 1.0 if token == best else 0.0 for token in scores}`. (`max` takes
   `key=` just like `sorted`. Looping over a dictionary gives its keys, the
   tokens, and `key=scores.get` compares them by their scores, so `max` gives
   back the token with the highest score.)
2. Otherwise, as in *Temperature*: `math.exp(score / temperature)` for each
   token, then divide each by their total. Don't round: give back the full
   probabilities.
3. `keep_top_p(probs, top_p)`: start with `kept = {}` and `total = 0`. Loop
   over the tokens from most to least likely:
   `for token, p in sorted(probs.items(), key=lambda pair: pair[1], reverse=True):`.
   Add each to `kept` and to `total`, **then** `if total >= top_p: break`.
   The token that reaches `top_p` is kept.
4. After the loop, return each kept probability divided by `total`:
   `{token: p / total for token, p in kept.items()}`. Make a new dictionary;
   don't change `probs`. Keep the tokens in the order the loop added them,
   highest first: the checks look at the order too.
5. `sample(probs, rng)`: return
   `rng.choices(list(probs), weights=list(probs.values()))[0]`. Use the `rng`
   you're given, not `random.choices`: that's what makes a seed repeat.
6. Try the examples. Your counts match these exactly if you wrote the steps as
   above. Then check, then commit and push your work so far:

```bash
git add -A
git commit -m "llm-basics: tokens, costs and sampling"
git push
```

### Task 5: Read the real cost from a reasoning model's usage

Now the real numbers (see *Reasoning models*, *Reading usage* and *Why the
estimate is too low*). `load_recorded()` gives you three recorded calls:

```python
>>> records = load_recorded()
>>> [(r["request"]["model"], r["request"].get("reasoning_effort")) for r in records]
[('example-mini', None), ('example-reasoner', 'high'), ('example-reasoner', 'low')]
>>> record = records[1]
>>> reasoner = record["response"]
>>> read_usage(reasoner)
Usage(prompt_tokens=41, completion_tokens=1576, total_tokens=1617, completion_tokens_details=CompletionTokensDetails(reasoning_tokens=1536))
>>> reasoning_tokens(reasoner)
1536
>>> round(actual_cost(reasoner), 6), round(estimated_cost(record), 6)
(0.00698, 0.000205)
>>> round(actual_cost(records[0]["response"]), 7), round(estimated_cost(records[0]), 7)
(1.77e-05, 1.71e-05)
```

For `example-mini`, which doesn't reason, the estimate is close. For the
reasoner, the real cost is 34 times the estimate.

1. Find `# Task 5: write the CompletionTokensDetails and Usage models here.`
   Under it, at the left edge, write two Pydantic models (see *Reading
   usage*). `CompletionTokensDetails` has one field,
   `reasoning_tokens: int | None = None`. `Usage` has `prompt_tokens: int`,
   `completion_tokens: int`, `total_tokens: int | None = None` and
   `completion_tokens_details: CompletionTokensDetails | None = None`.
   `BaseModel` is already imported. Real providers leave fields out, or send
   `null`, so everything except the two counts you price may be `None`.
2. `read_usage(response)`: return `Usage.model_validate(response["usage"])`.
3. `actual_cost(response)`: read the usage, then return
   `call_cost(response["model"], usage.prompt_tokens, usage.completion_tokens)`.
   `completion_tokens` already **includes** the reasoning tokens: don't add
   them again.
4. `reasoning_tokens(response)`: read the usage. If its
   `completion_tokens_details` is `None`, or the `reasoning_tokens` in it is
   `None`, return 0 (the usage didn't report any). Otherwise return its
   `reasoning_tokens`.
5. `estimated_cost(record)`: the guess you could make **before** the call,
   from the text alone. The request is `record["request"]`, and the visible
   reply is `record["response"]["choices"][0]["message"]["content"]`. Return
   `call_cost(request["model"], count_messages(request["messages"]), count(reply))`.
   Don't use `usage` here: that's the real count, not an estimate.
6. Try the examples. Compare `reasoning_tokens` for the `"high"` and `"low"`
   records. Then check, and commit and push:

```bash
git add -A
git commit -m "llm-basics: real costs from usage"
git push
```

### Task 6: Run it on a real model

Time for real numbers (see *Calling a real model*). One function, then one
real question. The last step needs a real model: a free key, or Ollama (see
*Get a free key*). Everything before it runs on the course's fake model.

`compare(messages, response)` puts your estimate next to the provider's
count. Try it on a recorded call first. You restarted the prompt since Task
5, so make `record` and `reasoner` again:

```python
>>> records = load_recorded()
>>> record = records[1]
>>> reasoner = record["response"]
>>> compare(record["request"]["messages"], reasoner)
{'estimated_input': 34, 'real_input': 41, 'estimated_output': 38, 'real_output': 1576, 'reasoning_tokens': 1536}
```

`main()`, already written, reads the three `LLM_...` settings, asks
`QUESTION` ("In one sentence, why is the sky blue?") with `call_model`, and
prints the reply and your `compare`. If the usage doesn't report reasoning
tokens, it says so under the numbers. With the fake model running (see *The
course's fake model*) and this module's `.env` made (see *Two .env files*):

```bash
uv run python work/llm-basics/solution.py
```

```
course-model says: Sunlight scatters off the molecules in the air, and blue light scatters the most, so blue reaches your eyes from every part of the sky.
  estimated_input: 10
  real_input: 17
  estimated_output: 31
  real_output: 32
  reasoning_tokens: 0
```

The fake has a reasoning model too. Ask it by setting `LLM_MODEL` for one run:

```bash
LLM_MODEL=course-reasoner uv run python work/llm-basics/solution.py
```

`NAME=value` in front of a command sets that setting for that one command
only; `main()` never changes a setting that's already set. That works in
bash and zsh, the shells of a Codespace, Linux and a Mac. In Windows
PowerShell, set it first with `$env:LLM_MODEL = "course-reasoner"`, run
`uv run python work/llm-basics/solution.py`, then remove it again with
`Remove-Item Env:LLM_MODEL`.

```
course-reasoner says: Sunlight scatters off the molecules in the air, and blue light scatters the most, so blue reaches your eyes from every part of the sky.
  estimated_input: 10
  real_input: 17
  estimated_output: 31
  real_output: 480
  reasoning_tokens: 448
```

Same answer, 15 times the output tokens.

1. `compare(messages, response)`: the reply is
   `response["choices"][0]["message"]["content"] or ""`, and
   `usage = read_usage(response)`. Return a dictionary with these five keys,
   in this order: `"estimated_input"`: `count_messages(messages)`;
   `"real_input"`: `usage.prompt_tokens`; `"estimated_output"`:
   `count(reply)`; `"real_output"`: `usage.completion_tokens`;
   `"reasoning_tokens"`: `reasoning_tokens(response)`. Read the usage only
   through your Task 5 functions: they cope with whatever a provider leaves
   out.
2. Make this module's `.env`
   (`cp work/llm-basics/.env.example work/llm-basics/.env`), start the fake
   model in a second terminal (`uv run course fake-llm llm-basics`; if its
   port is busy, see *The course's fake model*), run the two commands above,
   and check. All but the last check of this task should pass now.
3. **Check that Git ignores `.env`**: `git check-ignore -v .env` must print a
   line (see *Keep your key out of Git*).
4. **Get a free key and fill in the top `.env`** (see *Get a free key*).
   Create the file `.env` at the top of the course folder, next to
   `.gitignore`, with your three lines. Run `git status`: no `.env` may be
   listed. If one is, step 3 isn't done.
5. **Run it on the real model:**

   ```bash
   uv run course live llm-basics
   ```

   This runs your file once (so `main()` sends **one** request) against the
   model in the top `.env`. It prints what your program printed, then a
   one-line summary (the model, and the tokens in and out). It also writes
   `work/llm-basics/live_run.json`: a record of the call (the model, the
   status, the `usage`, the start of the reply), with no key and no headers in
   it. That file is what the check looks at.
6. **Read what came back**, using *What to notice* below. Run it a second time
   if you like: each run makes a new `live_run.json`.
7. Check, then commit the record and push:

   ```bash
   git add work/llm-basics/live_run.json
   git commit -m "llm-basics: a real model's usage"
   git push
   ```

#### What to notice

- **Your estimate against the real count.** `real_input` is usually a few
  tokens more than `estimated_input`: the formatting around each message, and
  a different tokenizer (see *Why the estimate is too low*). `real_output` and
  `estimated_output` are close for a model that doesn't reason.
- **Reasoning tokens.** The count appears only when the model thinks before it
  answers. Many models answer straight away (Ollama's `llama3.2:3b` always
  does), and then it's 0 or "not reported": that's normal. When a model
  does think, `real_output` can be many times `estimated_output`, and
  `reasoning_tokens` says why. Some providers don't report reasoning tokens
  at all: then `main()` says "not reported", and the gap between
  `real_output` and `estimated_output` is the only sign of thinking. Open
  `live_run.json` too: if `total_tokens` in its `usage` is more than
  `prompt_tokens` + `completion_tokens`, the gap is thinking your provider
  counts outside `completion_tokens` (see *Reading usage*). Check your
  provider's docs to see how it counts them.
- **A different answer each run.** Run it again: the words change, and so do
  the counts. That's sampling (see *Temperature*), and on a reasoning model,
  a different amount of thinking.
- **Time.** Open `work/llm-basics/live_run.json`: `"seconds"` is how long the
  call took. The fake answers at once; a real model takes seconds, and a
  reasoning model longer.
- **The model's name.** The reply names the model that answered. It may not be
  exactly what you asked for: providers often answer with a dated version, or
  route a request to a model of their choice.
- **Limits.** Free tiers limit how many requests you may send. Too many, and
  the provider answers `429 Too Many Requests`: wait, then try again.

That's every required task.

### Task 7: Trim history to fit a context limit

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

`trim_history(messages, limit)` gives back a new list of messages that fits in
`limit` tokens (see *Fitting a long chat into the window*):

```python
>>> count_messages(CHAT)
102
>>> short = trim_history(CHAT, 80)
>>> [message["role"] for message in short]
['system', 'user', 'assistant', 'user', 'assistant']
>>> count_messages(short)
68
>>> len(CHAT)
7
>>> trim_history(CHAT, 20)
Traceback (most recent call last):
  ...
ValueError: the system prompt and the newest message are 29 tokens, more than the limit of 20
```

The first question and its answer are gone; `CHAT` itself still has all 7
messages.

1. Copy the list first, so you never change the one you were given:
   `rest = list(messages)`.
2. If the first message is a system prompt, take it out and keep it:
   `system = []`, then `if rest and rest[0]["role"] == "system":` and
   `system = [rest.pop(0)]`.
3. While there's more than one message left in `rest`, and
   `count_messages(system + rest)` is more than `limit`, drop the oldest:
   `rest.pop(0)`. That's a `while` loop with both conditions joined by `and`.
4. If it still doesn't fit (the system prompt and the newest message alone are
   too long), raise `ValueError` with the message above.
5. Return `system + rest`. A chat that fits exactly (`count_messages(...) ==
   limit`) is fine as it is. Try the examples, check, then commit and push:

```bash
git add -A
git commit -m "llm-basics: trim history"
git push
```

## What you built

![A small explorer weighs tiles on a brass scale beside the storyteller's desk: the question and the visible reply make a small heap, but behind a half-drawn curtain under the desk lies a far bigger heap of tiles he used while thinking, and the scale tips toward them: count the tokens in and out, the hidden ones too, and you know what a call really costs.](images/what-you-built.webp)

A cost estimator, built one function at a time. The glowing tiles are what
`count` counts. `call_cost` prices the tiles that go to the desk and the
tiles that come back, and `conversation_cost` adds up a chat in which the
explorer brings the whole row back every turn: 18, then 54, then 84 tokens
in. `softmax`, `keep_top_p` and `sample` are the fan of candidates and the
pick. The curtain is what Task 5 looked behind: `usage` counts the reasoning
tokens you never see, and on the recorded reasoning call they made the real
cost 34 times your estimate. `compare` then put a real model's own count next
to yours.

**Something to think about:** your estimator tells you what a call cost once
it's made. Say a thousand people each chat for twenty turns with a reasoning
model, and you can't see how long it will think until it has. How would you
set a budget before launch, and what should your program do when one
conversation is about to break it?
