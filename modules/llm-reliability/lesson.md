# Reliability, latency and cost

The course assistant answers questions about the lessons: it finds the
chunks that fit the question, sends them to a model with the question, and
gives back the answer with its sources. It works. But it makes **one** model
call with **no safety net**. If the provider is busy for a second, your user
gets an error. If a hundred people ask the same question, you pay for a
hundred answers. And the user stares at a blank screen until the very last
word is written.

![The striped lighthouse, cut away like a dollhouse, in a squall at dusk: spray hides its one great lamp so the beam breaks up before it reaches the sea, the keeper climbs the whole stair to it with one more spark, and a dozen rowboats crowd the jetty, all waiting at once, the way one model call with no safety net leaves every user waiting when the provider is busy.](images/one-lamp-in-a-storm.webp)

In this module you put a layer around the assistant that fixes all three.
You won't change the assistant itself: your code goes in a new file,
`reliable.py`, that wraps it. By the end, the same question asked twice costs
one model call:

```
$ uv run python work/llm-reliability/reliable.py ask "How do I undo my last commit?"
Indexed 256 chunks: 0 embedded, 256 from the cache.
Run `git reset --soft HEAD~1`: it undoes your last commit and keeps its changes staged [git-undo#8]. If you've already pushed it, use `git revert <hash>` instead, which adds a new commit that reverses it [git-undo#8, git-undo#9].
Sources: git-undo#8, git-undo#9
(answered by course-model)
$ uv run python work/llm-reliability/reliable.py ask "How do I undo my last commit?"
Indexed 256 chunks: 0 embedded, 256 from the cache.
Run `git reset --soft HEAD~1`: it undoes your last commit and keeps its changes staged [git-undo#8]. If you've already pushed it, use `git revert <hash>` instead, which adds a new commit that reverses it [git-undo#8, git-undo#9].
Sources: git-undo#8, git-undo#9
(from the exact cache: no model call)
```

You'll build five layers, one per task: **retries** that wait the right way,
an **exact cache**, a **semantic cache** that also catches the same question
in other words, a **fallback model** for when the main one is down, and
**streaming**, so the first words show up in a fraction of a second. Then you
run it all on a real model, and, if you like, write a test that fails when
the assistant gets too slow or too costly.

Plan for about **four and a half hours**: about an hour and a half to read up
to *Your project*, then about half an hour for each of the six required tasks.
The optional Task 7 takes another half hour. You don't have to do it in one
sitting: after Task 2 is a good place to stop, with retries and the exact cache
done and checked.

The course gives you a **fake model** to build against: a small server that
answers like a model API, with replies recorded in advance. This module's
fake also **fails on purpose**: it can be overloaded, rate-limited or slow,
on cue, so you can watch your retries work. No key, no internet, and the same
answers every time. In the last required task, you run your code on a real
model: you'll need a free key of your own, or Ollama, which runs a small
model with no key (see Task 6).

This module builds on *Retrieval-augmented generation (RAG)* (the assistant
grows from its bot), *Embeddings and search* (cosine similarity), *Evals 1:
test sets and metrics* (a dev set and a held-out set) and *Context
engineering and memory* (prompt caching). Start the module now, so your files
are ready while you read:

```bash
uv run course start llm-reliability
```

It installs PyTorch and sentence-transformers first if they aren't there yet
(about 300 MB to download, once): the fake model uses them to make real
embeddings. Then fetch the embedding model once, while you're online:

```bash
uv run course models
```

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt. The lines under
  it are what Python shows back. Lines starting with `...` are the rest of a
  block: press Enter on an empty `...` line to run the block.
- Commands like `uv ...` or `git ...` with no `>>>` in front: type them in the
  **terminal**, in the course folder. If you see `>>>`, type `exit()` first.
- Other code blocks: code for a file.

Up to *Your project*, the `>>>` examples show what your code will do once
it's written: **read them, don't type them yet**. They need the fake model,
your `.env` and functions you haven't written, which come later. Once you've
set those up (*Start the fake model*, *Your .env file*, *Try your function*),
come back and type any example whose functions you've written.

## How model APIs fail

A model API is a server on the other side of the internet, shared with many
other people. It fails in a few ways, and each one is told apart by its
**HTTP status code**, the number at the start of every answer:

| Status | Name | What happened | Try again? |
|---|---|---|---|
| 408 | Request Timeout | The server gave up waiting for your request | Yes |
| 429 | Too Many Requests | You sent too many requests (or tokens) too fast: a **rate limit** | Yes, after a wait |
| 500 | Internal Server Error | Something broke on the server | Yes |
| 502 | Bad Gateway | A server in front of the model got a bad answer from it | Yes |
| 503 | Service Unavailable | The model is overloaded, or down for a moment | Yes, after a wait |
| 504 | Gateway Timeout | A server in front of the model gave up waiting for it | Yes |
| 400 | Bad Request | Your request is wrong: a missing field, an empty message list | **No** |
| 401 | Unauthorized | No key, or a wrong one | **No** |
| 403 | Forbidden | Your key may not use this model or region | **No** |
| 404 | Not Found | A wrong URL, or a model name that doesn't exist | **No** |
| 422 | Unprocessable Content | The request is well-formed, but a value in it is wrong | **No** |

The rule behind the last column: the 5xx codes and 408 and 429 are
**temporary**, so the same request may work a moment later. The other 4xx
codes are **your** mistake, and the same request will fail the same way
every time. Trying a 401 again just wastes time, and on a real provider each
failed try may still count against your rate limit. OpenAI's own guide says
the same: don't retry 400, 401, 403 or 404; retry 429, 500 and 503, after a
wait ([error codes](https://developers.openai.com/api/docs/guides/error-codes)).

Two more failures send no status at all:

- **A timeout.** The server took too long, and your client stopped waiting
  (see *Timeouts*).
- **A connection error.** Nothing answered: the server is down, the network
  dropped, or the address is wrong.

Both are worth trying again: a dropped connection is often a blip.

One kind of 429 is special. A **rate limit** resets after a minute, but a
**quota** (all your free requests for the day, or all your credit) doesn't,
and providers answer both with 429. OpenAI's guide says not to retry the quota
kind at all. On Gemini's free tier, the requests-per-day limit resets at
midnight Pacific time
([rate limits](https://aistudio.google.com/docs/rate-limits)). That's one
reason to try only a few times: a few quick failures beat a minute of waiting
for nothing.

## Retries, backoff and jitter

When a request fails with a temporary error, you try it again. **How long you
wait** between tries matters more than you'd think.

- **No wait** hammers a server that's already overloaded, and fails again.
- **A fixed wait**, like 1 second each time, is better, but if the outage
  lasts 10 seconds, you use up all your tries in the first few.
- **Exponential backoff** doubles the wait after each failure: 0.5 s, then
  1 s, 2 s, 4 s. Short blips get a fast retry; long outages get more and more
  room. A **cap** stops it growing for ever: here no wait is longer than
  8 seconds.

There's one more problem. Imagine a thousand clients whose requests all failed
at the same moment, when the server hiccupped. With plain exponential
backoff, they all wait exactly 0.5 s, and all try again **at the same
moment**, so the server hiccups again. The cure is **jitter**: a random part
in each wait, so the retries spread out. With **full jitter**, the wait is a
random number between 0 and the backoff:

```
wait = random number between 0 and min(MAX_DELAY, BASE_DELAY * 2 ** attempt)
```

`attempt` counts the failures so far, from 0. With `BASE_DELAY` = 0.5 and
`MAX_DELAY` = 8, the upper limits are:

```python
>>> [min(MAX_DELAY, BASE_DELAY * 2 ** attempt) for attempt in range(6)]
[0.5, 1.0, 2.0, 4.0, 8.0, 8.0]
```

and each wait is drawn at random below its limit. Here are six, from a random
number generator that starts from a fixed **seed**, 1, so it gives the same
numbers every time:

```python
>>> rng = random.Random(1)
>>> [round(backoff_delay(attempt, rng), 2) for attempt in range(6)]
[0.07, 0.85, 1.53, 1.02, 3.96, 3.6]
```

Some waits are short, some long, and none over its limit. Spread over a
thousand clients, the retries arrive evenly instead of in one spike. Your
`backoff_delay` takes the random number generator as a parameter, `rng`, so
the checks can pass one whose numbers they know.

How many tries? `MAX_ATTEMPTS` is 4: the first, and 3 more. With full jitter,
the three waits add up to at most 3.5 seconds. Enough for a blip; not so many
that a user waits a minute for an error.

That 3.5 seconds counts only the backoff waits, though. Each try may also wait
for its timeout (see *Timeouts*), and a server may ask for up to
`MAX_RETRY_AFTER` seconds with `Retry-After`. Add them up, and in the worst
case one question takes minutes. Production code often sets **an overall
deadline** for the whole request, say 30 seconds: before each retry, it checks
the time left, and gives up when there isn't enough. This module doesn't build
one, but keep the idea for an app with real users.

## Retry-After

Sometimes the server **tells** you how long to wait. With a 429 or a 503, it
may send a `Retry-After` header. The HTTP standard allows two forms
([RFC 9110, section 10.2.3](https://www.rfc-editor.org/rfc/rfc9110.html#name-retry-after)):

```
Retry-After: 120
Retry-After: Fri, 31 Dec 1999 23:59:59 GMT
```

The first is a number of seconds. The second is an **HTTP date**: wait until
then. When the header is there, use it instead of your own backoff: the
server knows better than you when it'll be ready. Python's standard library
reads the date form: `email.utils.parsedate_to_datetime(value)` gives a
`datetime` with its timezone.

```python
>>> retry_after_seconds("2")
2.0
>>> retry_after_seconds("Mon, 21 Dec 2026 10:00:05 GMT", now=datetime(2026, 12, 21, 10, 0, tzinfo=timezone.utc))
5.0
>>> retry_after_seconds("soon") is None
True
```

A date already in the past means "now": 0 seconds, never a negative wait.
Your function takes `now` as a parameter so the checks can fix the time;
when it's `None`, use the real time, `datetime.now(timezone.utc)`.

And if the server asks for a very long wait? A user won't wait 10 minutes for
an answer. `MAX_RETRY_AFTER` is 60 seconds: if the server asks for more, give
up at once and report the error, instead of hanging.

Some providers send other headers too. OpenAI's guide mentions
`Retry-After-Ms` and `x-should-retry`. This module reads only the standard
`Retry-After`.

## Timeouts

A request that never answers is worse than one that fails: your program just
hangs. A **timeout** says how long to wait before giving up. httpx has four,
one for each part of a request
([httpx timeouts](https://www.python-httpx.org/advanced/timeouts/)):

- **connect**: to open the connection to the server;
- **read**: to receive the next piece of the answer;
- **write**: to send the next piece of the request;
- **pool**: to get a free connection from the client's pool.

httpx's default is 5 seconds for each, which is too short for a model that
writes a long answer. The assistant's `connect()` uses 60 seconds for all
four. The given `open_client()` in `reliable.py` splits them:

```python
>>> TIMEOUT
Timeout(connect=5.0, read=60.0, write=60.0, pool=60.0)
```

Connecting should take a fraction of a second, so 5 seconds is plenty: if
it takes longer, the server is probably down, and it's better to find out
fast. A model, though, may think for a while before its first word, so
`read` stays at 60 seconds.

When a timeout runs out, httpx raises `httpx.ConnectTimeout`,
`httpx.ReadTimeout`, `httpx.WriteTimeout` or `httpx.PoolTimeout`. A refused
connection raises `httpx.ConnectError`. They all share one parent class,
`httpx.TransportError`: catch that one, and you've caught "no answer at all"
in every form.

The fake has a question it answers slowly: "Take your time" takes 3 seconds
the first time, and is quick after that. With a client that waits only
1 second:

```python
>>> settings = load_settings()
>>> quick = httpx.Client(base_url=settings["base_url"], timeout=1.0, headers={"Authorization": f"Bearer {settings['api_key']}"})
>>> reply = chat_with_retries(quick, settings["model"], [{"role": "user", "content": "Take your time"}])
(no answer: trying again in ... s)
>>> reply["choices"][0]["message"]["content"]
'Here I am, on the second try.'
```

## Idempotency: is it safe to try again?

Before you retry anything, ask: **what if the first try worked**, and only
the answer got lost on the way back? Then the retry does the work a second
time.

A request is **idempotent** when doing it twice has the same effect as doing
it once. Asking a model a question is: the worst a duplicate does is cost you
a second answer. That's why retrying a chat call is safe.

Many actions aren't idempotent. Sending an email, charging a card, posting a
message, adding a row: do them twice and there are two. A model that calls
**tools** (see *Tool calling*) may take such actions. Retrying the whole
conversation could send the email twice. For those, either don't retry
automatically, or send an **idempotency key**: a unique id for the action, so
the server can see it's a repeat and do it only once. Payment APIs work this
way.

The rule: retry reads freely; retry writes only when the server can tell a
repeat from a new request.

## Three kinds of cache

A **cache** keeps an answer so you don't have to work it out again. An LLM
app can cache in three places:

1. **The provider's prompt cache**, from *Context engineering and memory*.
   When many requests start with the same long text (a system prompt, the same
   documents), the provider keeps its work on that beginning and charges less
   for it next time. The model **still runs** and writes a new answer: you
   save part of the price of the prompt, not the call.
2. **An exact cache**, in your code. If the very same request comes again,
   give back the answer you got last time. **No chat call** at all: it answers
   in a millisecond, and costs only the question's embedding (the given `ask()`
   embeds every question first, for the semantic cache and the search).
3. **A semantic cache**, in your code. If a request **means the same** as one
   you've answered, give back that answer. "How do I undo my last commit?"
   and "How can I take back the commit I just made?" get one answer. It saves
   more calls, and it can be **wrong**.

They stack. The given `ask()` tries the semantic cache first, then retrieves
the chunks, then tries the exact cache, and only then asks the model (where
the provider's prompt cache may help with the price).

## Exact caching

An exact cache is a dictionary from **the request** to **the reply**. The
request is long (a system prompt, four chunks, a question), so you don't use
it as the key itself: you use its **hash**. SHA-256 turns any text into 64
hexadecimal characters; the same text always gives the same hash, and two
different texts practically never do.

What goes into the key? Everything that changes the answer:

- **the model**: another model gives another answer;
- **the messages**: the system prompt, the chunks and the question;
- **the parameters** that change the answer, like `temperature` or
  `max_tokens`;
- **a version number**, `CACHE_VERSION` (see *Keeping a cache fresh*).

Turn them into one text with `json.dumps(..., sort_keys=True)`: `sort_keys`
writes dictionary keys in order, so `{"a": 1, "b": 2}` and `{"b": 2, "a": 1}`
give the same text, and the same key.

```python
>>> messages = [{"role": "user", "content": "Hi"}]
>>> cache_key("course-model", messages)
'cbcd81412c8ac7feed97f92c98dfa13314169b56a076a55b2a5b087303a1668f'
>>> cache_key("course-model", messages) == cache_key("course-model", messages, {})
True
>>> cache_key("course-model", messages) == cache_key("course-model", messages, {"temperature": 0.2})
False
>>> cache_key("course-model", messages) == cache_key("another-model", messages)
False
```

No parameters (`None`) and an empty dictionary are the same request, so they
get the same key.

The cache keeps its replies in **SQLite**, a database in one file, built into
Python (`import sqlite3`). The given `ResponseCache.__init__` makes a table
with three columns: the key, the reply (as JSON text), and when it was saved.
You write `get` and `put`. A database file means the cache survives a
restart: the second `ask` at the top of this lesson ran in a new program, and
still found the answer.

**What's never cached.** Only cache an answer you'd be happy to give again:

- **A cut-off answer.** `finish_reason` `"length"` means the model hit the
  token limit mid-sentence (see *Structured output*). Cache it, and every user
  gets the same broken half-answer.
- **A refusal, or no text.** A refused or empty answer may be a one-off.
- **An error.** There's no reply to cache.
- **An answer from the fallback model** (see *Fallbacks*). It's a stand-in:
  next time, the main model should answer.

So `cacheable(reply)` is True only when `finish_reason` is `"stop"` and there's
text. An "I don't know" that the **model** wrote is a whole answer, and is
cached. (When the assistant itself says "I don't know", because no chunk
scored high enough, there's no model call and nothing to cache.)

**Who's asking?** This assistant gives everyone the same answer to the same
question, so one cache can serve everyone. An app whose answers depend on the
user ("what's my next deadline?") must put the user in the key, or it'll
show one user's answer to another.

The cache file holds answers, not secrets, but it's data from your computer,
and it changes all the time: it doesn't belong in Git. In Task 2 you add a
`.gitignore` for it.

## Keeping a cache fresh

A cached answer can go **stale**: right when it was saved, wrong later. Three
tools keep a cache fresh:

- **A time to live (TTL).** Every answer expires after a while, here one day
  (`TTL`). Old answers age out on their own. Your `get` treats an answer saved
  `TTL` seconds ago or more as missing.
- **Everything that matters in the key.** Your key holds the whole messages:
  the system prompt **and** the retrieved chunks. Edit the prompt, or a
  lesson, and the request changes, so the key changes, and the old answer is
  never found again. Change the model, and the key changes too.
- **A version number.** Some changes aren't in the request: you fixed a bug
  in how answers are processed, or the provider updated the model behind the
  same name. Add 1 to `CACHE_VERSION`, and every old key is different from
  every new one: the whole cache is thrown away at once.

Your `get` asks the cache's `clock` for the time, not `time.time()` directly.
The checks pass a clock they move forward by hand, so they can test a whole
day of TTL in a millisecond.

These tools are for the exact cache, kept in `cache.db`. The semantic cache
you build next lives in memory: it empties when the program stops, so it
can't go stale for long. A semantic cache kept on disk, or shared between
servers, needs the same care: a TTL, and its entries kept apart by model,
prompt and lesson version, so a question never gets an answer made for
another setup.

## Semantic caching

People ask the same thing in different words. An exact cache sees "How do I
undo my last commit?" and "How can I take back the commit I just made?" as
two requests. A **semantic cache** compares **meanings**: it embeds each
question (see *Embeddings and search*) and looks for a question it has
answered whose vector is close enough.

- **`add(vector, question, result)`** keeps an answered question, with its
  vector normalised to length 1 (the assistant's `normalise()`).
- **`lookup(vector)`** normalises the new question's vector, works out the
  cosine similarity with every kept one (with both vectors normalised, the
  cosine is just the sum of the products), and takes the **best**. If its
  score is at least the **threshold**, it's a hit: the kept answer comes
  back. Otherwise, it's a miss.

The given `ask()` tries the semantic cache first, before the search, because
it already needs the question's vector for the search. A hit saves the search
and the model call.

```python
>>> settings = load_settings()
>>> client = open_client(settings)
>>> index = build_index(client, settings)
Indexed 256 chunks: 0 embedded, 256 from the cache.
>>> semantic = SemanticCache(0.94)
>>> show(ask(client, index, settings, "How do I run one test file with pytest?", semantic=semantic))
Name the file after pytest: `uv run pytest work/python-testing/test_grades.py`. Add `-v` to see each test's name with PASSED or FAILED [python-testing#7].
Sources: python-testing#7
(answered by course-model)
>>> show(ask(client, index, settings, "How can I run a single pytest file?", semantic=semantic))
Name the file after pytest: `uv run pytest work/python-testing/test_grades.py`. Add `-v` to see each test's name with PASSED or FAILED [python-testing#7].
Sources: python-testing#7
(from the semantic cache: 0.95 similar to "How do I run one test file with pytest?")
```

The second question has hardly a word in common with the first, and still
got its answer, with no model call. (The first time, your `Indexed` line may
say some chunks were embedded: the assistant keeps the vectors in
`.cache/assistant/` after that.)

Everything rests on the **threshold**. Too low, and different questions get
each other's answers. Too high, and only near-identical questions ever hit,
and you've built a slow exact cache. You don't guess it: you measure it.

## Tuning the threshold

`work/llm-reliability/pairs.jsonl` holds 40 pairs of questions, each
labelled: do the two mean the same (`"same": true`), or not? The hard part is
the pairs that look alike but don't mean the same:

```
{"a": "How do I undo my last commit?", "b": "How can I take back the commit I just made?", "same": true, "split": "dev"}
{"a": "How do I undo my last commit?", "b": "How do I undo my last push?", "same": false, "split": "dev"}
```

Undoing a commit and undoing a push are different jobs, with different
commands. A semantic cache that mixes them up gives a confident, wrong answer.
These are **hard negatives**: pairs that score high, but must not hit.

`pair_scores` embeds every question in **one** request (both halves of every
pair), and gives back each pair's cosine:

```python
>>> settings = load_settings()
>>> client = open_client(settings)
>>> [round(score, 2) for score in pair_scores(client, settings, load_pairs()[:2])]
[0.9, 0.86]
```

The pair that means the same scores 0.90, and the one that doesn't, 0.86:
hardly less. Shared words, not meaning, drive much of the score.

For each threshold, `threshold_table` counts two things:

- **the hit rate**: of the pairs that mean the same, the fraction that
  would hit (score at least the threshold). Higher saves more calls.
- **wrong hits**: how many pairs that **don't** mean the same would hit.
  Each one is a user getting someone else's answer.

```python
>>> rows = threshold_table([0.95, 0.85, 0.91], [True, True, False], thresholds=(0.84, 0.90, 0.96))
>>> rows
[{'threshold': 0.84, 'hit_rate': 1.0, 'wrong_hits': 1}, {'threshold': 0.9, 'hit_rate': 0.5, 'wrong_hits': 1}, {'threshold': 0.96, 'hit_rate': 0.0, 'wrong_hits': 0}]
>>> pick_threshold(rows)
0.96
```

As in *Evals 1: test sets and metrics*, the pairs come in two sets: you pick
the threshold on the **dev** set, then report how it does on the **held-out**
set, which played no part in the choice. The rule for the pick: **the lowest
threshold with no wrong hits on the dev set**. Lowest, because it catches the
most paraphrases; no wrong hits, because a wrong answer costs more than a
saved call.

`uv run python work/llm-reliability/reliable.py tune` runs all of it, with
the given `tune()`. On the fake model, with its real `bge-small-en-v1.5`
vectors:

```
Dev set (20 pairs):
threshold  hit rate  wrong hits
     0.80     100%           7
     0.82      90%           6
     0.84      80%           4
     0.86      70%           3
     0.88      60%           1
     0.90      40%           1
     0.92      30%           1
     0.94      30%           0
     0.96      10%           0
     0.98      10%           0
Pick: 0.94, the lowest threshold with no wrong hits on the dev set.
Held-out set (20 pairs), at 0.94: hit rate 20%, wrong hits 1
  wrong hit: 0.96  How do I run one test file with pytest? | How do I run one test function with pytest?
```

Read it from the top. At 0.80, every paraphrase hits, and so do 7 pairs that
mean different things. Each step up loses some wrong hits and some good ones.
At 0.94 the wrong hits reach 0, and 30% of the paraphrases still hit.

Then the held-out set: at 0.94, 20% of its paraphrases hit, and **one wrong
hit** got through. "Run one test file" and "run one test function" scored
0.96, higher than most real paraphrases. A threshold that was perfect on 20
pairs wasn't perfect on 20 others. That's what a held-out set is for: it
tells you the truth about your choice.

**The threshold belongs to the embedding model.** These numbers are for
`bge-small-en-v1.5`. Another model spreads its scores differently: Gemini's
`gemini-embedding-001` and Ollama's `nomic-embed-text` need their own tuning,
on their own vectors. Change the embedding model, and you tune again.

## When a semantic cache is wrong

With the pick, 0.94, a user who asks about a test **function** gets the
answer about a test **file**:

```python
>>> settings = load_settings()
>>> client = open_client(settings)
>>> index = build_index(client, settings)
Indexed 256 chunks: 0 embedded, 256 from the cache.
>>> semantic = SemanticCache(0.94)
>>> result = ask(client, index, settings, "How do I run one test file with pytest?", semantic=semantic)
>>> show(ask(client, index, settings, "How do I run one test function with pytest?", semantic=semantic))
Name the file after pytest: `uv run pytest work/python-testing/test_grades.py`. Add `-v` to see each test's name with PASSED or FAILED [python-testing#7].
Sources: python-testing#7
(from the semantic cache: 0.96 similar to "How do I run one test file with pytest?")
```

The answer looks right, cites a real lesson, and comes back fast. Nothing
about it says "wrong". That's the danger of a semantic cache: its mistakes
are **served with confidence**. A model that answers a question wrongly is at
least answering that question; a wrong cache hit answers a different one.

Ways to keep the risk small:

- **Tune on hard negatives**, and keep the held-out set to see the truth.
- **Raise the threshold** when a wrong answer is costly. Saving calls is
  worth less than being right.
- **Never share answers across users** when the answer depends on who asks.
  "What's my grade?" from two students means the same in words, and must
  never get the same answer.
- **Keep it out of anything with side effects.** A cached answer is fine for
  "how do I...?"; never for "do this for me".
- **Show it.** The given `show()` says when an answer came from the semantic
  cache, and which question it was really for. A user can see the mismatch.

## Fallbacks

Retries handle a blip. They don't handle a model that's down for ten
minutes: after four tries, you still have nothing. A **fallback** is a second
way to answer:

- **Another model at the same provider**, often a smaller one. If the big
  model is overloaded, the small one may not be.
- **Another provider.** If Gemini is down, try OpenRouter. It needs its own
  key and base URL: a second client.
- **A polite failure.** "The assistant is busy, please try again in a
  minute" is a fallback too, and far better than a traceback.

In this module the fallback is a second model name, `LLM_FALLBACK_MODEL`, at
the same provider. `chat_with_fallback` runs `chat_with_retries` on the main
model; if that still fails with a temporary error (or no answer at all), it
runs `chat_with_retries` on the fallback, and says which model answered.

**Never fall back on a client error.** A 400 means your request is wrong, and
a 401 means your key is: a second model gets the same request and the same
key, and fails the same way. Worse, falling back would **hide** the bug. Raise
it at once.

Record which model answered. The given `ask()` puts it in the result
(`"fallback": True`), shows it, and doesn't cache a fallback's answer: if the
small model's answer were cached, users would keep getting it long after the
main model was back.

**A circuit breaker** goes one step further. If the main model has failed,
say, five times in the last minute, it's probably still down: trying it
first, with four retries, makes every user wait for nothing. A circuit
breaker counts the failures, and when there are too many, it **opens**: for a
while, every request goes straight to the fallback, without trying the main
model. After a pause, it lets one request through to test the main model; if
that works, it **closes** again. This module doesn't build one, but you'll
see the idea in many production libraries.

## Streaming and time to first token

A model writes its answer one token at a time. Without streaming, you get
nothing until it's done: for a long answer, several seconds of a blank
screen. With **streaming**, the API sends each piece as it's written, and you
show it at once. The answer takes just as long in total, but the user starts
reading almost at once. That's **perceived speed**.

Two numbers measure it:

- **Time to first token (TTFT)**: from sending the request to the first
  piece of text. That's what the user feels as "how fast it answered".
- **Total time**: to the last piece.

To stream, add `"stream": true` to the request body. The answer comes back
as **server-sent events (SSE)**: lines of text, each event a line starting
with `data: `, and a blank line between events. Each event's data is a JSON
**chunk** with the next piece of text in `choices[0]["delta"]["content"]`.
The last event is `data: [DONE]`:

```
data: {"choices": [{"index": 0, "delta": {"role": "assistant", "content": ""}}]}

data: {"choices": [{"index": 0, "delta": {"content": "Run"}}]}

data: {"choices": [{"index": 0, "delta": {"content": " `git"}}]}

data: {"choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}

data: {"choices": [], "usage": {"prompt_tokens": 1180, "completion_tokens": 62, "total_tokens": 1242}}

data: [DONE]
```

(The real chunks have a few more fields, like `id` and `model`.)

Streamed answers don't carry `usage` by default. Ask for it with
`"stream_options": {"include_usage": true}`: then one more chunk comes before
`[DONE]`, with an empty `choices` list and the `usage`. Ollama supports it
([Ollama's OpenAI compatibility](https://docs.ollama.com/api/openai-compatibility));
Gemini's OpenAI-compatible API shows it in an example
([Gemini's OpenAI compatibility](https://aistudio.google.com/docs/openai)). If
a provider sends no usage chunk, your `usage` stays `None`.

**When the connection drops halfway**, httpx usually raises an error from
`iter_lines()`: `httpx.ReadError`, or `httpx.RemoteProtocolError` when the
server closed the connection before the end. Both are kinds of
`httpx.TransportError`, like the timeouts in *Timeouts*, so your
`stream_chat` catches that one and raises `AssistantError(None, ...)`: no
answer, or half of one, is no answer.

**`[DONE]` matters too.** If a proxy ends it cleanly, the lines just stop,
with no error at all. Without `[DONE]`, you can't tell a finished answer from
a cut-off one. So your `stream_chat` raises an error when the stream ends
without it.

`[DONE]` says the **stream** is whole, not the **answer**. An answer cut
short by the token limit ends with `"finish_reason": "length"` in its last
chunk, then `[DONE]` as usual. Your `stream_chat` doesn't check that; a cache
that kept streamed answers would have to, as `cacheable()` does.

With httpx, `client.stream(...)` sends the request and gives you the answer
**before** it has all arrived; `response.iter_lines()` gives it line by line,
as it comes
([httpx streaming](https://www.python-httpx.org/quickstart/#streaming-responses)):

```python
with client.stream("POST", "/chat/completions", json=body) as response:
    if response.is_error:
        response.read()  # an error's body must be read before you look at it
        ...
    for line in response.iter_lines():
        ...
```

Some servers write `data:` with no space after it, and some send comment
lines starting with `:` to keep the connection open. Take the text after
`data:` and strip it, and skip every line that doesn't start with `data:`.

On the fake, the streamed undo answer waits 0.3 seconds before its first
piece, then 0.02 seconds between pieces, as a model writing it would:

```python
>>> settings = load_settings()
>>> client = open_client(settings)
>>> index = build_index(client, settings)
Indexed 256 chunks: 0 embedded, 256 from the cache.
>>> got = stream_question(client, index, settings, "How do I undo my last commit?")
Run `git reset --soft HEAD~1`: it undoes your last commit and keeps its changes staged [git-undo#8]. If you've already pushed it, use `git revert <hash>` instead, which adds a new commit that reverses it [git-undo#8, git-undo#9].
(first token after 0.33 s, all of it after 1.21 s)  # about
>>> got["usage"]["completion_tokens"]
62
```

The first words showed up after a third of a second; the whole answer took
four times as long. (Timed on an Apple-silicon Mac; yours will differ a
little.) Without streaming, the user would have seen nothing for 1.2 seconds.

**What these layers don't cover.** Your retries and fallback wrap the chat
call in `ask()`, and nothing else. The question's embedding goes through the
given `embed()`, which tries a 429 again a few times, and fails on anything
else. And the given `stream_question()` calls your `stream_chat` with no
retry and no fallback, on purpose: a stream can be retried only before its
first piece is shown. Once words are on the screen, a second try would show
them again from the start. So a busy provider can still stop a run on an
embedding or a stream. In a real app, you'd put those calls behind retries
too, and retry a stream only if `on_text` hasn't been called yet.

## Budgets

"Fast enough" and "cheap enough" are numbers, or they're wishes. A **budget**
writes them down.

**Latency: the p95.** Averages hide the slow answers that users remember. The
**95th percentile**, p95, is the time 95% of answers beat: only 1 in 20 is
slower. To find it by **nearest rank**, sort the times, and take the one at
position `ceil(0.95 * n)`, counting from 1:

```python
>>> percentile_95([0.9, 1.2, 0.8, 1.1, 5.0])
5.0
>>> percentile_95([1.0] * 19 + [9.0])
1.0
>>> percentile_95([1.0] * 18 + [9.0] * 2)
9.0
```

With 5 times, the p95 is the slowest one. With 20, one slow answer is the
1 in 20 the p95 allows; two are not.

**Cost per request.** A model call costs its prompt tokens at the **input**
price, plus its completion tokens at the **output** price, both quoted in
dollars per million tokens. Gemini 3.5 Flash-Lite costs $0.30 per million
input tokens and $2.50 per million output tokens on the paid tier
([Gemini pricing](https://aistudio.google.com/docs/pricing), read
2026-12-20). That's `PRICES` in `reliable.py`. The undo answer used 1,180
prompt tokens and 62 completion tokens:

```python
>>> cost_of({"prompt_tokens": 1180, "completion_tokens": 62, "total_tokens": 1242})
0.000509
```

Half a tenth of a cent: about **51 cents per thousand questions**. Most of it
is the prompt, the four chunks, not the answer. On the **free tier**, the same
calls cost nothing: you pay in rate limits instead. But budget at the paid
price: that's what the app costs the day it has real users. And a cache hit
costs no chat call: only the question's embedding, a tiny fraction of the
price.

Budgets also guard against a nastier problem: **runaway use**. A loop that
retries for ever, a user who sends ten thousand questions, a prompt that
makes the model write without stopping: each can run up a bill or take the
service down for everyone. OWASP calls this **Unbounded Consumption** (LLM06
in OWASP's 2026 Top 10 for LLM Applications,
[genai.owasp.org](https://genai.owasp.org/top-10-for-llm-applications-2026/)).
The defences are what this module builds: a cap on retries and waits, caches,
and budgets that a test checks.

**Rate limiting on your side.** Your provider limits how fast you may call
it. Rather than finding out through 429s, your app can stay under the limit
itself, with a **token bucket**: a bucket holds up to N tokens (not model
tokens: permits), and refills at a steady rate, say one per second. Each
request takes one permit; when the bucket is empty, the request waits for the
next one. Short bursts go through at once; a steady flood slows to the refill
rate. Limiting **your own users** (each API key gets N requests a minute) is
the server's side of the same idea: it comes in a later module, on serving
the assistant as an API.

In the optional Task 7, you write a test that checks your budgets on the fake
model, so a change that makes the assistant slower or costlier fails the
test, before any user notices.

## Start the fake model

The fake model needs a terminal of its own, because it keeps running, waiting
for requests, until you stop it.

1. Open a **second terminal**: click the `+` in the terminal panel.
2. In it, in the course folder, run:

   ```bash
   uv run course fake-llm llm-reliability
   ```

   You'll see:

   ```
   Fake model server for llm-reliability, with course-model, course-embed
     Loading the embedding model...
     OpenAI-compatible base URL: http://127.0.0.1:8100/v1
     Anthropic-style messages:   http://127.0.0.1:8100/v1/messages
     Embeddings:                 http://127.0.0.1:8100/v1/embeddings, with course-embed
     Any key that isn't empty works, for example course-test-key. It never calls a real model.
   Ready: http://127.0.0.1:8100/v1  (press Ctrl+C to stop it)
   ```

   While the embedding model loads, you may see a warning about
   **unauthenticated requests** to the HF Hub, saying to set a `HF_TOKEN`.
   Ignore it: this model is public, so no token is needed.

3. Leave it running, and go back to your **first** terminal for everything
   else.

It speaks OpenAI's **Chat Completions** API, and its **embeddings** API too:
`course-embed` gives real vectors from `bge-small-en-v1.5`. It knows the
questions in this lesson and your project. For each request it prints a line,
like `POST /v1/chat/completions -> 200  (rule 'undo-grounded')`: the rule is
the recorded reply it chose. Watch it when you try your retries: you'll see
the 503 and the 429 go by.

Some of its recorded replies are failures, on purpose:

- **"Test my retries"** fails twice (a 503, then a 429 with
  `Retry-After: 1`), then answers. After that it keeps answering: to see the
  failures again, stop the fake (Ctrl+C) and start it again.
- **The model `course-down`** is always overloaded (503). Any other model
  name, like `course-backup`, answers normally.
- **"Take your time"** takes 3 seconds the first time, and is quick after
  that.

To stop it, click in its terminal and press **Ctrl+C**.

If it says `Port 8100 is already in use`, a fake model is already running in
another terminal, maybe one you started for an earlier module. The message
says which module it serves, and so does the first line in that terminal:

- **`llm-reliability`**: it's this module's. Use that one.
- **Another module** (like `llm-rag`): its recorded replies are for that
  module, so this lesson's examples would get the wrong answers. Click in its
  terminal, press **Ctrl+C**, and run the command above again.
- If you can't find it, run this one on another port:
  `uv run course fake-llm llm-reliability --port 8101`. Then use `8101` in
  place of `8100` in `LLM_BASE_URL` in `work/llm-reliability/.env`. If 8101
  is in use too, try `--port 8102`, then 8103, and so on, until it says
  `Ready:`; then use that number in `LLM_BASE_URL`.

## Your .env file

Your program reads its settings from a file called `.env`, not from your
code, so the same code can talk to the fake model now and a real one later.
Your module folder gets its own `.env`, for the fake model. Copy the example,
in the course folder:

```bash
cp work/llm-reliability/.env.example work/llm-reliability/.env
```

```
LLM_BASE_URL=http://127.0.0.1:8100/v1
LLM_API_KEY=course-test-key
LLM_MODEL=course-model
LLM_EMBED_MODEL=course-embed
# Task 4: remove the # at the start of the next line, so a second model can answer.
# LLM_FALLBACK_MODEL=course-backup
```

`LLM_EMBED_MODEL` is the model that makes the vectors, at the same provider.
`course-test-key` only works with the fake model, so it's no secret. A real key
is, and it goes in a `.env` file too. So a `.env` file must **never** be
committed. The `.gitignore` at the top of the course folder has a line `.env`,
which covers a `.env` in any folder. Check that Git ignores yours:

```bash
git check-ignore -v work/llm-reliability/.env
```

```
.gitignore:21:.env	work/llm-reliability/.env
```

If the command prints nothing, put a line `.env` back in the `.gitignore` at
the top of the course folder. The checks fail if Git tracks a `.env` file, and
if a file in `work/llm-reliability/` looks like it holds a real key.

There are **two** `.env` files in this module:

- **`work/llm-reliability/.env`** points at the fake model. It's the one you
  just made.
- **The `.env` at the top of the course folder** (next to `curriculum.toml`)
  holds your real provider, for Task 6. You may already have one from an
  earlier module.

The assistant's `load_settings()` loads the module's file first, then the one
at the top. A setting that's already set is never replaced, so trying your
code keeps using the fake model. `uv run course live` sets the provider's
`LLM_` settings itself, before either file loads, so the live run uses your
real model.

## The code you're given

Your starter, `work/llm-reliability/`, has four files:

- **`assistant.py`**, the course assistant. You don't change it. The parts
  you'll use:
  - `load_settings()` reads the `.env` files, as above, and gives back a
    dictionary: `"base_url"`, `"api_key"`, `"model"`, `"embed_model"`,
    `"embed_dimensions"` and `"min_score"`.
  - `build_index(client, settings)` chunks every lesson (256 chunks) and
    embeds them, through the provider's embeddings API. It keeps the vectors
    in `.cache/assistant/` at the top of the course folder, so it embeds each
    chunk only once per embedding model.
  - `embed(client, model, texts, dimensions)` gives back one vector per text,
    in order. `normalise(vector)` scales a vector to length 1.
  - `search(index, vector, k)` gives back the `k` best chunks, as
    `(score, chunk)` pairs.
  - `build_messages(question, chunks)` makes the system and user messages;
    `cite(text, chunks)` keeps the citations that name a chunk it sent.
  - `AssistantError(status, message)`: the error everything raises when the
    model API says no. `status` is the HTTP status, or `None` when no answer
    came at all.
  - `chat()` and `answer()`: one model call, with no retries. Your
    `reliable.py` replaces them.
- **`reliable.py`**, your layer. It has:
  - the settings: `MAX_ATTEMPTS`, `BASE_DELAY`, `MAX_DELAY`,
    `MAX_RETRY_AFTER`, `TIMEOUT`, `CACHE_PATH`, `TTL`, `CACHE_VERSION`,
    `THRESHOLDS`, `PRICES`;
  - your parts to write, task by task (see *Your project*);
  - given code: `open_client(settings)` (an httpx client with `TIMEOUT`),
    `fallback_model()` (`LLM_FALLBACK_MODEL`, or `None`), `ask()`, `show()`,
    `tune()`, `stream_question()`, `live()` and `main()`.
- **`pairs.jsonl`**, the 40 labelled question pairs for Task 3.
- **`.env.example`**, for your `.env`.

**`ask(client, index, settings, question, cache=None, semantic=None, fallback=None)`**
is the assistant's `answer()` with your layers in it, in this order:

1. Embed the question. If there's a `semantic` cache and it has a close
   enough question, give back that answer.
2. Search for the best chunks. If the best one scores under
   `settings["min_score"]`, say "I don't know", with no model call.
3. Build the messages. If there's an exact `cache` and it has this request,
   give back that reply.
4. Otherwise ask the model: `chat_with_fallback` if there's a `fallback`
   model, else `chat_with_retries`. Save the reply in the caches if it's
   `cacheable` and didn't come from the fallback.

Leave a layer out by passing `None`. The result is the assistant's dictionary
(`"question"`, `"answer"`, `"citations"`, `"chunks"`, `"model"`, `"usage"`),
plus `"cache"` (`None`, `"exact"` or `"semantic"`), `"fallback"` and
`"top_score"`.

`main()` runs the commands at the top of the file: `retry`, `ask`, `tune`,
`stream` and `live`.

## Real models

The checks only ever use the fake model, but your code works with any
provider that has an OpenAI-compatible API, for chat **and** embeddings. Only
the settings change, never your code.

| Provider | `LLM_BASE_URL` | `LLM_MODEL` | `LLM_EMBED_MODEL` |
|---|---|---|---|
| Google Gemini (free key) | `https://generativelanguage.googleapis.com/v1beta/openai/` | `gemini-3.5-flash-lite` | `gemini-embedding-001` |
| Ollama, on the machine your code runs on | `http://localhost:11434/v1` | `llama3.2:3b` | `nomic-embed-text` |

OpenRouter (`https://openrouter.ai/api/v1`) has free chat models, but the
assistant also needs an embedding model at the same provider: use Gemini or
Ollama for this module.

`LLM_MODEL` is the model's name, exactly as the provider's model list writes
it. If you get a 404, ask the provider for its list, `GET` on `/models` under
your `LLM_BASE_URL` with your key, and copy a name from it.

A real model words its answers differently from the fake, and differently
each time. Its embeddings score differently too: the threshold you tune in
Task 3 is for `bge-small-en-v1.5`, and so is the assistant's `MIN_SCORE`,
0.70 (see Task 6).

A real key is a secret: it stays in `.env`, which Git ignores. Never paste it
into `reliable.py`, a commit, or a chat. If a key ever gets committed, delete
it from the file and commit, and treat the key as leaked even if you never
pushed: the old commit still holds it, in your Git history. Delete it on the
provider's website, and make a new one.

## Functions

The rules from *Your first Python functions* still hold. Three things to know
for this module:

- **Keep the `def` lines as the starter has them.** The checks call your
  functions with their own arguments.
- **Use the parameters, not the constants.** `chat_with_retries` has
  `attempts=MAX_ATTEMPTS`: loop over `range(attempts)`, so a check can pass
  `attempts=2`. `ResponseCache` keeps `ttl` as `self.ttl`: use that, not
  `TTL`. `threshold_table` gets `thresholds`: use them, not `THRESHOLDS`.
- **Use what you're handed: `sleep`, `rng` and `clock`.** Your retries wait
  with `sleep(seconds)`, not `time.sleep(seconds)`; your backoff draws with
  `rng.uniform(...)`, not `random.uniform(...)`; your cache asks
  `self.clock()` for the time, not `time.time()`. By default they're the real
  ones. The checks pass their own: a `sleep` that only writes the wait down
  (so a check of four retries takes no time), an `rng` whose numbers they
  know, a clock they move by hand. This is called **dependency injection**,
  and it's how you test code that waits, draws random numbers or reads the
  clock.

`return` gives a value back; `print()` only shows it. The notes your code
prints for the user, like `(503: trying again in 0.4 s)`, go through the given
`say()`, which prints to stderr, so they never mix with an answer.

## Try your function

Before you ask the course to check your work, try your code yourself. Make
sure the fake model is running in your second terminal, and that you've made
your `.env` (see *Your .env file*). Then, in your first terminal, run one of
the commands, like:

```bash
uv run python work/llm-reliability/reliable.py retry
```

To try your functions one by one, use the Python prompt:

```bash
uv run python -i work/llm-reliability/reliable.py
```

**Paste these three lines every time you restart** `python -i`:

```python
settings = load_settings()
client = open_client(settings)
index = build_index(client, settings)
```

The examples in this lesson start with the lines they need. The prompt loads
your file **once**, when it starts. After you edit and save `reliable.py`,
type `exit()`, run the same command again (the Up arrow key brings it back),
and paste the lines again.

Don't leave test lines like `print(ask(...))` at the bottom of `reliable.py`.
The checks load your whole file, and a stray line runs as soon as it loads.

## Reading an error

Read a traceback from the bottom up: the last line says **what** went wrong,
the `File` lines above it say **where**. These are the ones you'll meet:

| Last line | What it usually means |
|---|---|
| `httpx.ConnectError: [Errno 111] Connection refused` | Nothing is listening there. Is the fake model running in your second terminal? (The `Errno` number varies: 61 on a Mac.) |
| `no answer from the model API (ConnectError)` | The same, after your retries: they tried 4 times, and nothing answered. |
| `the model API answered 502: ... couldn't reach localhost:11434: [Errno 111] Connection refused`, or `Connection refused` on port 11434 | In Task 6, with Ollama: Ollama isn't running on the machine your code runs on. Start it (`ollama serve` in another terminal), and in a Codespace, install it there (see Task 6). |
| An answer about another module, like `I'm the course's fake model. I only know...` with another module's name | The fake model on port 8100 is another module's. Stop it and start this one (see *Start the fake model*). |
| `AssistantError: LLM_BASE_URL, LLM_API_KEY, LLM_MODEL, LLM_EMBED_MODEL isn't set...` | There's no `.env` in `work/llm-reliability/`: copy `.env.example` to `.env`. |
| `the model API answered 401: ...` | No key, or a wrong one: check `LLM_API_KEY` in `.env`. Your retries rightly don't try again. |
| `the model API answered 429: ...` | A real model's free tier allows only so many requests a minute, and your retries tried 4 times. Wait a minute, then try again. If the message says **per day**, it's the daily limit (on Gemini, each embedded text counts): run it again tomorrow (Gemini's day resets at midnight Pacific time), and it picks up from the cache. |
| `the model API answered 402: ...` | The key's project has billing turned on, with no credit. Make a new key in a new project on the free tier. |
| `the model API answered 503: The model is overloaded...` | Your retries gave up. On the fake, that's the model `course-down`: is `LLM_MODEL` right in `.env`? |
| `TypeError: argument of type 'NoneType' is not iterable` (or `...not a container or iterable`), on `in RETRY_STATUSES` | `RETRY_STATUSES` is still `None`: replace it with a set of numbers. |
| `NotImplementedError` | You called a function you haven't written yet. |
| `sqlite3.OperationalError: no such table: responses` | Your `get` or `put` uses another table name: the table is `responses`, with columns `key`, `reply` and `saved`. |
| `json.decoder.JSONDecodeError`, in `stream_chat` | You parsed a line that isn't JSON: skip lines that don't start with `data:`, and stop at `[DONE]` before parsing. |
| `NameError: name 'index' is not defined` | At the prompt, paste the setup lines first (see *Try your function*). |
| An error that mentions `huggingface.co`, in the fake's terminal | The embedding model isn't on this computer yet, and it couldn't be downloaded. Run `uv run course models` once while you're online. |

## Your project

You'll make the course assistant reliable, fast and cheap, in
`work/llm-reliability/reliable.py`. The starter has the settings and the
given code (see *The code you're given*). You write:

1. `RETRY_STATUSES`, `retry_after_seconds`, `backoff_delay` and
   `chat_with_retries`;
2. `cache_key`, `cacheable`, and `ResponseCache`'s `get` and `put`;
3. `SemanticCache`'s `lookup` and `add`, `pair_scores`, `threshold_table`,
   `pick_threshold` and `THRESHOLD`;
4. `chat_with_fallback`;
5. `stream_chat`;
6. then you run it all on a real model;
7. and, optionally, `percentile_95`, `cost_of`, and a test of your own.

**Before you start: the last required task needs a real model.** Tasks 1 to 5
run on the fake model, but Task 6 runs your code on a real one, and the
module isn't complete without it. For that you need either a free API key
from Google Gemini (a sign-up in the browser, no card), or Ollama, which runs
a small model on the machine your code runs on, with no key (a download of
about 2 GB). Task 6 walks you through both.

You started the module at the top of this lesson. (If not, run
`uv run course start llm-reliability` now.)

**First, the quiz.** Answer the questions in `work/llm-reliability/quiz.yaml`,
then check it:

```bash
uv run course check llm-reliability
```

The project is only graded once the quiz passes. Wrong answers come with a link
to the section to re-read.

**How every task works.** Open `work/llm-reliability/reliable.py`. Each piece
you write is marked: `None` to replace, or a function with
`raise NotImplementedError` ("not written yet") inside. Keep the `def` lines
as they are. After each task, **save** the file, **try** your code (see *Try
your function*), **commit**, then **check**, then **push**. Some checks read
what you committed, so commit first:

```bash
git add work/llm-reliability
git commit -m "llm-reliability: <what you did>"
uv run course check llm-reliability
git push
```

The checks don't use your fake model or your `.env`: they start their own
fake model. A check takes a minute or so. Each task gets a ✓ when its checks
pass.

### Task 1: Retries with backoff

Your assistant survives a busy server (see *How model APIs fail*,
*Retries, backoff and jitter*, *Retry-After* and *Timeouts*). With the fake
model **freshly started**:

```bash
uv run python work/llm-reliability/reliable.py retry
```

```
(503: trying again in 0.4 s)
(429: trying again in 1.0 s)
It worked on the third try.
```

The first wait is random, under 0.5 s; the second is the 1 second the 429's
`Retry-After` asked for. In the fake's terminal you'll see the three requests:
503, 429, 200. Run it again and it just answers: the fake's recorded failures
are used up. Restart the fake (Ctrl+C, then the same command) to see them
again.

1. Replace `RETRY_STATUSES = None` with a **set** of the six temporary
   statuses from *How model APIs fail*: `{408, 429, 500, 502, 503, 504}`.
2. Write `retry_after_seconds(value, now=None)`:
   - if `value` is empty (`None` or `""`), return `None`;
   - try `float(value)`; if that raises `ValueError`, it's a date: try
     `email.utils.parsedate_to_datetime(value)`, and return `None` if that
     raises `TypeError`, `ValueError` or `IndexError`. If the date has no
     timezone (`when.tzinfo is None`), give it UTC:
     `when = when.replace(tzinfo=timezone.utc)`. The seconds are
     `(when - (now or datetime.now(timezone.utc))).total_seconds()`;
   - return `max(0.0, seconds)`, so it's never negative.
3. Write `backoff_delay(attempt, rng=random)`: one line,
   `return rng.uniform(0, min(MAX_DELAY, BASE_DELAY * 2 ** attempt))`.
4. Write `chat_with_retries(...)`. Make the body once,
   `body = {"model": model, "messages": messages, **params}`, then loop
   `for attempt in range(attempts):`. In the loop:
   - send it, inside a `try`:
     `response = client.post("/chat/completions", json=body)`. On
     `except httpx.TransportError as err:` (a timeout, or no connection), make
     the error to raise later,
     `problem = AssistantError(None, f"no answer from the model API ({type(err).__name__})")`,
     and `wait = None`;
   - otherwise (an `else:` after the `except`): if the answer isn't an error
     (`not response.is_error`), `return response.json()`. If it is, make
     `problem = AssistantError(response.status_code, assistant._error_message(response))`.
     If the status isn't in `RETRY_STATUSES`, `raise problem` at once. Else
     read `wait = retry_after_seconds(response.headers.get("retry-after"))`;
   - then, after the `try`: if this was the last try
     (`attempt == attempts - 1`), `raise problem`, without waiting. If `wait`
     is `None`, use `backoff_delay(attempt, rng)`; if it's over
     `MAX_RETRY_AFTER`, `raise problem`;
   - tell the user, `say(f"({problem.status or 'no answer'}: trying again in {wait:.1f} s)")`,
     and `sleep(wait)`: the parameter, not `time.sleep`.
5. Try it:

   ```python
   >>> settings = load_settings()
   >>> client = open_client(settings)
   >>> reply = chat_with_retries(client, settings["model"], [{"role": "user", "content": FLAKY}])
   (503: trying again in ... s)
   (429: trying again in 1.0 s)
   >>> reply["choices"][0]["message"]["content"]
   'It worked on the third try.'
   ```

   (On a fake you've already used, restart it first.) Then a client error,
   which must fail at once, with no retry. An empty message list is a 400:

   ```python
   >>> settings = load_settings()
   >>> client = open_client(settings)
   >>> try:
   ...     chat_with_retries(client, settings["model"], [])
   ... except AssistantError as err:
   ...     print(err.status, err.message)
   ...
   400 Invalid 'messages': empty array. Expected an array with minimum length 1, but got an empty array instead.
   ```

   And a model that stays down: after `attempts` tries, it gives up.

   ```python
   >>> settings = load_settings()
   >>> client = open_client(settings)
   >>> try:
   ...     chat_with_retries(client, "course-down", [{"role": "user", "content": "Hi"}], attempts=3)
   ... except AssistantError as err:
   ...     print(err)
   ...
   (503: trying again in ... s)
   (503: trying again in ... s)
   the model API answered 503: The model is overloaded. Please try again later.
   ```

   Three tries, two waits: no wait after the last try. Try the timeout
   example in *Timeouts* too.
6. Make your `.env` and check Git ignores it (see *Your .env file*), if you
   haven't yet. Then commit, check, and push. `git status -uall` should list
   `reliable.py`, `assistant.py`, `pairs.jsonl`, `quiz.yaml` and
   `.env.example`, but **not** `.env`:

   ```bash
   git status -uall
   git add work/llm-reliability
   git commit -m "llm-reliability: retries with backoff"
   uv run course check llm-reliability
   git push
   ```

### Task 2: Exact response caching

The same request twice costs one model call (see *Exact caching* and
*Keeping a cache fresh*):

```python
>>> settings = load_settings()
>>> client = open_client(settings)
>>> index = build_index(client, settings)
Indexed 256 chunks: 0 embedded, 256 from the cache.
>>> cache = ResponseCache(":memory:")
>>> show(ask(client, index, settings, "What does a KeyError mean?", cache=cache))
A KeyError means the key isn't in the dictionary, like `{"a": 1}["b"]` [python-errors#6]. To avoid it, check with `in` first, or use `.get()` [python-errors#5].
Sources: python-errors#6
(answered by course-model)
>>> show(ask(client, index, settings, "What does a KeyError mean?", cache=cache))
A KeyError means the key isn't in the dictionary, like `{"a": 1}["b"]` [python-errors#6]. To avoid it, check with `in` first, or use `.get()` [python-errors#5].
Sources: python-errors#6
(from the exact cache: no model call)
>>> cache.hits, cache.misses
(1, 1)
```

`ResponseCache(":memory:")` keeps the cache in memory, for this session only;
the `ask` command uses the file, `cache.db`. Watch the fake's terminal: one
chat request, not two.

1. Write `cache_key(model, messages, params=None)`: make one text of
   everything that changes the answer,
   `text = json.dumps([CACHE_VERSION, model, messages, params or {}], sort_keys=True)`,
   and return its hash: `hashlib.sha256(text.encode()).hexdigest()`.
2. Write `cacheable(reply)`: take `choice = reply["choices"][0]`, and return
   `True` only if `choice.get("finish_reason") == "stop"` **and** the message
   has text, `bool(choice["message"].get("content"))`.
3. Write `get(self, key)`. Read the row with
   `self.db.execute("SELECT reply, saved FROM responses WHERE key = ?", (key,)).fetchone()`:
   `None` if there's none, else `(reply, saved)`. If it's `None`, or it's too
   old (`self.clock() - saved >= self.ttl`), add 1 to `self.misses` and
   return `None`. Else add 1 to `self.hits` and return `json.loads(reply)`.
   The `?` is a **placeholder**: SQLite puts the key in for you, safely.
   Never build SQL with an f-string.
4. Write `put(self, key, reply)`: save it with the time now,
   `self.db.execute("INSERT OR REPLACE INTO responses VALUES (?, ?, ?)", (key, json.dumps(reply), self.clock()))`,
   then `self.db.commit()`, so it's written to the file. `INSERT OR REPLACE`
   replaces an older answer with the same key.
5. Keep the cache file out of Git. Make a file
   `work/llm-reliability/.gitignore` with these two lines:

   ```
   # The exact cache (Task 2): answers kept on this computer, never committed.
   cache.db
   ```

   A `.gitignore` in a folder covers the files in that folder. Check it:
   `git check-ignore -v work/llm-reliability/cache.db` should print the line.
6. Try the example above, then the `ask` command twice, as at the top of this
   lesson:
   `uv run python work/llm-reliability/reliable.py ask "How do I undo my last commit?"`.
   The second time, it says `(from the exact cache: no model call)`. Then
   commit, check, and push:

   ```bash
   git add work/llm-reliability
   git commit -m "llm-reliability: exact response caching"
   uv run course check llm-reliability
   git push
   ```

   `git status` shouldn't list `cache.db`.

### Task 3: Semantic caching

A question in other words gets the same answer (see *Semantic caching*,
*Tuning the threshold* and *When a semantic cache is wrong*). The examples in
those sections are what you'll get.

1. Write `add(self, vector, question, result)`: one line,
   `self.entries.append({"vector": normalise(vector), "question": question, "result": result})`.
2. Write `lookup(self, vector)`. Normalise the query,
   `query = normalise(vector)`. Loop over `self.entries`, work out each
   entry's score, `sum(a * b for a, b in zip(query, entry["vector"]))`, and
   keep the **best** entry and its score (start from `best, best_score = None, -1.0`).
   After the loop: if there's no best, or `best_score < self.threshold`, add 1
   to `self.misses` and return `None`. Else add 1 to `self.hits` and return
   `best_score, best`.
3. Write `pair_scores(client, settings, pairs)`. Put every question in **one**
   list, the `"a"`s then the `"b"`s:
   `texts = [p["a"] for p in pairs] + [p["b"] for p in pairs]`. Embed them in
   one call and normalise each vector:
   `vectors = [normalise(v) for v in embed(client, settings["embed_model"], texts, settings["embed_dimensions"])]`.
   Pair `i`'s two vectors are `vectors[i]` and `vectors[n + i]`, where
   `n = len(pairs)`: return the list of their cosines.
4. Write `threshold_table(scores, labels, thresholds=THRESHOLDS)`. Split the
   scores: `same` (label `True`) and `different` (label `False`). For each
   threshold `t`, make a row: `"threshold"` is `t`, `"hit_rate"` is
   `sum(s >= t for s in same) / len(same)` (0.0 if `same` is empty), and
   `"wrong_hits"` is `sum(s >= t for s in different)`. Return the rows. (A
   `True` counts as 1 in a `sum`.) Use `>=`: a score equal to the threshold is a hit.
5. Write `pick_threshold(rows)`: go through the rows from the lowest
   threshold up (`sorted(rows, key=lambda row: row["threshold"])`), and
   return the first `row["threshold"]` with `row["wrong_hits"] == 0`. If there's
   none, return `None`.
6. Run the tuning:
   `uv run python work/llm-reliability/reliable.py tune`. You should see the
   table in *Tuning the threshold*. Replace `THRESHOLD = None` with the pick:
   `THRESHOLD = 0.94`. The `ask` command now makes a semantic cache too, but
   it lives in memory, so it starts empty each time you run the command: to
   watch it hit, use the examples at the prompt, where one cache serves
   several questions.
7. Try the examples in *Semantic caching* and *When a semantic cache is
   wrong*. Then commit, check, and push:

   ```bash
   git add work/llm-reliability
   git commit -m "llm-reliability: semantic caching"
   uv run course check llm-reliability
   git push
   ```

### Task 4: Fall back to a second model

When the main model stays down, a second one answers (see *Fallbacks*):

```python
>>> settings = load_settings()
>>> client = open_client(settings)
>>> question = [{"role": "user", "content": "How do I undo my last commit?"}]
>>> reply, used = chat_with_fallback(client, "course-down", "course-backup", question, attempts=2)
(503: trying again in ... s)
(course-down failed with 503: asking course-backup instead)
>>> used
'course-backup'
>>> reply["choices"][0]["message"]["content"]
'Run `git reset --soft HEAD~1` to undo the last commit and keep your changes.'
```

(The question went alone, with no chunks, so the fake answers from
"memory".) A client error never falls back:

```python
>>> settings = load_settings()
>>> client = open_client(settings)
>>> try:
...     chat_with_fallback(client, settings["model"], "course-backup", [])
... except AssistantError as err:
...     print(err.status)
...
400
```

1. Write `chat_with_fallback(client, model, fallback, messages, **options)`.
   In a `try`, return the main model's reply and its name:
   `return chat_with_retries(client, model, messages, **options), model`.
   Pass `**options` on: that's how the checks hand over their `sleep`.
2. In `except AssistantError as err:`, decide whether to fall back. Re-raise
   the error (a bare `raise`) if there's no fallback (`not fallback`), or if
   it's a client error: a status that isn't `None` and isn't in
   `RETRY_STATUSES`.
3. Otherwise, tell the user,
   `say(f"({model} failed with {err.status or 'no answer'}: asking {fallback} instead)")`,
   and return
   `chat_with_retries(client, fallback, messages, **options), fallback`. If
   the fallback fails too, its error goes on up.
4. In `work/llm-reliability/.env`, remove the `#` in front of
   `LLM_FALLBACK_MODEL=course-backup`. Then ask with the main model down (a
   setting on the command line wins over `.env`):

   ```bash
   LLM_MODEL=course-down uv run python work/llm-reliability/reliable.py ask "What does a KeyError mean?"
   ```

   After the main model's retries, `course-backup` answers, and the last line
   says `(answered by course-backup, the fallback)`. Run it again: the
   fallback's answer wasn't cached, so the main model is tried first again.
5. Commit, check, and push:

   ```bash
   git add work/llm-reliability
   git commit -m "llm-reliability: fall back to a second model"
   uv run course check llm-reliability
   git push
   ```

### Task 5: Stream for perceived speed

The answer appears as it's written (see *Streaming and time to first
token*):

```bash
uv run python work/llm-reliability/reliable.py stream "How do I undo my last commit?"
```

The answer comes out piece by piece, then
`(first token after 0.33 s, all of it after 1.21 s)`, give or take (timed on
an Apple-silicon Mac).

1. Write `stream_chat(client, model, messages, on_text=None, clock=time.perf_counter)`.
   Make the body with `"stream": True` and
   `"stream_options": {"include_usage": True}`, besides `"model"` and
   `"messages"`. Note the time, `started = clock()`, and start
   `first, pieces, usage, done = None, [], None, False`.
2. Start a `try:`, and in it send the request with
   `with client.stream("POST", "/chat/completions", json=body) as response:`.
   Inside the `with`: if `response.is_error`, call `response.read()`, then
   `raise AssistantError(response.status_code, assistant._error_message(response))`.
3. Still inside the `with`, loop `for line in response.iter_lines():`
   - skip (`continue`) lines that don't start with `"data:"`;
   - `data = line[len("data:"):].strip()`; if it's `"[DONE]"`, set
     `done = True` and `break`;
   - else `chunk = json.loads(data)`. If `chunk.get("usage")`, keep it in
     `usage`. For each choice in `chunk.get("choices") or []`, the piece is
     `(choice.get("delta") or {}).get("content")`. If the piece has text
     (`if piece:`: the first chunk's empty `""` doesn't count), then: if
     `first` is still `None`, set `first = clock() - started`; append the
     piece to `pieces`; and if `on_text` isn't `None`, call `on_text(piece)`.
4. Close the `try` with `except httpx.TransportError as err:`, and in it
   `raise AssistantError(None, f"the stream broke off ({type(err).__name__}): the answer may be cut off") from err`.
   That turns a refused connection, a timeout, or a connection that drops
   halfway into an `AssistantError`, as in `chat_with_retries`.
5. After the `try`: if not `done`, raise
   `AssistantError(None, "the stream stopped before data: [DONE]: the answer may be cut off")`.
   Else return
   `{"text": "".join(pieces), "ttft": first, "seconds": clock() - started, "usage": usage}`.
6. Try the example in *Streaming and time to first token*, and the `stream`
   command above. Then commit, check, and push:

   ```bash
   git add work/llm-reliability
   git commit -m "llm-reliability: stream for perceived speed"
   uv run course check llm-reliability
   git push
   ```

### Task 6: Run it on a real model

The last required task. So far your layers have only met the fake model,
which fails on cue. Now run them on a real one. Your code doesn't change:
only the settings do.

The checks can't call a real model, so this task is checked through a
**record**. `uv run course live llm-reliability` runs the given `live()` in
`reliable.py`, through a small recorder on your computer. `live()` builds the
index, then:

1. **Pass 1** asks four questions, with an empty exact cache: four model
   calls.
2. It **streams** one answer, and prints its time to first token.
3. **Pass 2** asks the same four questions again: every answer should come
   from the cache, with **no** model call.

That's **five** chat calls, plus one embedded text per question. The first
time you use an embedding model, building the index also embeds all 256
chunks: 3 more HTTP requests (of 100, 100 and 56 chunks). But Gemini's free
tier counts **every text** as a request, with a limit of 100 a minute and
1,000 a day for `gemini-embedding-001`, so those 3 requests count as 256: a
quarter of the day's quota. The first index takes two or three minutes,
with 429s the assistant waits out by itself (you'll see
`(embeddings: 429, trying again in 30 s)`). The vectors are kept in
`.cache/assistant/`, shared by every module, so you pay the 256 only once
(again only if you change the embedding model or `LLM_EMBED_DIMENSIONS`);
later runs embed only the questions. On Ollama there's no quota. The
recorder writes
`work/llm-reliability/live_run.json`: for each request, the status, the
model, the tokens used and the first 300 characters of the reply. It never
records your key, or the prompts you sent. `live()` writes
`work/llm-reliability/live_results.json` too: what each pass did, and the
stream's timings.

1. **Get a free key.** Go to
   [aistudio.google.com/apikey](https://aistudio.google.com/apikey), sign in
   with a Google account, and click **Create API key**. The free tier needs
   no card. If a call fails with 402, the key's project has billing turned on
   with no credit: make a key in a new project, on the free tier. No key, or
   don't want one? Use Ollama: see the end of this task.
2. **Fill in `.env` at the top of the course folder**, next to
   `curriculum.toml` (not the one in `work/llm-reliability/`: that one stays
   on the fake model). If you have one from an earlier module, open it. If
   not, make it by copying the example, and check that Git ignores it
   **before** your key goes in. In the course folder:

   ```bash
   cp work/llm-reliability/.env.example .env
   git check-ignore -v .env
   ```

   ```
   .gitignore:21:.env	.env
   ```

   If it prints nothing, put the line `.env` back in the `.gitignore` at the
   top of the course folder, and run it again. Now open the `.env` at the top
   in the editor, and make its `LLM_` lines your provider's, with your own key
   in place of `paste-your-key-here`. Delete the `LLM_FALLBACK_MODEL` line, if
   it's there: `course-backup` is the fake's (the live run ignores it anyway).
   For Gemini:

   ```
   LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
   LLM_API_KEY=paste-your-key-here
   LLM_MODEL=gemini-3.5-flash-lite
   LLM_EMBED_MODEL=gemini-embedding-001
   LLM_EMBED_DIMENSIONS=768
   ASSISTANT_MIN_SCORE=0.65
   ```

   `LLM_EMBED_DIMENSIONS=768` asks Gemini for shorter vectors (768 numbers,
   not 3072), the size the deployment module needs too.
   `ASSISTANT_MIN_SCORE=0.65` is Gemini's "I don't know" threshold at that
   size, measured on this course's lessons: questions they answer scored
   0.654 to 0.762, others mostly under 0.65. Check it against your own
   questions.

3. **Run it**, in the course folder:

   ```bash
   uv run course live llm-reliability
   ```

   It shows each pass's answers, the streamed answer as it's written, and a
   line per pass, like `Pass 1: 4 model call(s), 0 cache hit(s)` and
   `Pass 2: 0 model call(s), 4 cache hit(s)`. Then a summary: how many
   requests, which model, how many tokens. If the model hits its rate limit,
   your retries wait and try again: you'll see your own
   `(429: trying again in ...)` notes.
4. **If pass 1 says every answer is "I don't know"**, with
   `0 model call(s)`: your embedding model scores lower than the fake's. The
   assistant says "I don't know" when the best chunk scores under
   `ASSISTANT_MIN_SCORE`, which is 0.70 unless you set it, measured for
   `bge-small-en-v1.5`. `live()` prints the best score of each question it
   didn't answer, and `live_results.json` keeps every one in `top_scores`. All four
   questions are answered in the lessons, so put a value a little under the
   lowest of those scores (0.05 under is plenty) in the `.env` **at the top
   of the course folder**, and run it again. (For Gemini, step 2's
   `ASSISTANT_MIN_SCORE=0.65` is already the measured value.)
   (Not in the module's `.env`: that one loads first, so a value there would
   shadow yours.)
5. **Read the results.** Open `work/llm-reliability/live_results.json` and
   `live_run.json`, and read them with *What to notice* below.
6. **Commit both files**, check, and push:

   ```bash
   git add work/llm-reliability
   git commit -m "llm-reliability: run on a real model"
   uv run course check llm-reliability
   git push
   ```

   The check wants, in `live_run.json`, at least one answered chat call, at
   most six, and **no chat call in the second pass**; and in
   `live_results.json`, a second pass with no model calls and as many cache
   hits as the first pass had model calls, and a time to first token between
   0 and the stream's total time.

If the run stops with 429 even after your retries, the free tier's limit was
hit. Read the message: if it says **per day**, that's the daily limit, and
the run stops at once with
`(A daily limit: run it again tomorrow. The vectors made so far are saved.)`:
run it again tomorrow (Gemini's day resets at midnight Pacific time), and it
picks up from the cache. Otherwise it's the per-minute limit: wait a minute
and run it again. 401 or 403 means the key is wrong. Any other status: read
the message the provider sent, which the run prints.

If it stops on an embedding or on the stream, with a 503 or a timeout, that
call wasn't behind your retries (see *What these layers don't cover*, in
*Streaming and time to first token*). Wait a moment, then run
`uv run course live llm-reliability` again. Each run starts with an empty
exact cache, and a run that finishes writes both files over the old ones, so
a run that stopped halfway leaves nothing to clean up.

**What to notice**

- **Pass 2 cost nothing.** In `live_run.json`, after the stream, there are
  only embedding calls (`1 vector of ...` numbers): the four answers came from
  your exact cache. On a paid key, that's four calls you didn't pay for.
- **The time to first token is a fraction of the total.** Compare `ttft` and
  `seconds` in `live_results.json`, and the streamed call's `seconds` in
  `live_run.json`: a real model takes much longer to finish than to start.
- **Real latency varies.** Look at each chat call's `seconds`. They differ
  from call to call, for the same kind of question: that's why budgets use a
  p95, not one measurement.
- **The prompt is most of the price.** Look at `usage`: `prompt_tokens` are
  well over a thousand (the four chunks), `completion_tokens` far fewer. With
  `cost_of` (Task 7), work out what pass 1 would cost at the paid price. On
  the free tier, it cost nothing.

**No key? Run the models with Ollama.** Ollama runs small open models, with
an OpenAI-compatible API (chat and embeddings) and no account. It needs a few
GB of disk, and runs slower than a hosted model. `localhost` in
`LLM_BASE_URL` means the machine your code runs on, so Ollama must run
**there**:

1. Install it and start it.
   - **In a GitHub Codespace**, install it inside the Codespace. In a
     terminal: `curl -fsSL https://ollama.com/install.sh | sh`. Then open
     another terminal (the `+`), run `ollama serve` in it, and leave it
     running, like the fake model.
   - **On your own computer** (Mac, Windows or Linux), use the normal
     installer from [ollama.com/download](https://ollama.com/download). It
     starts Ollama for you.
   - **The Docker Ollama** from *Open models: Hugging Face and Ollama*
     answers at the same `localhost:11434`; pull the models in step 2 through
     it, with
     `docker compose -f work/llm-open-models/compose.yaml exec ollama ollama pull ...`.
     But on a Mac, use the app
     instead: Docker on a Mac runs Ollama with no GPU, and building the index
     (256 chunks, 100 at a time) can take longer than the 60-second read
     timeout, so the run stops with `httpx.ReadTimeout`. If it does anyway,
     add `ASSISTANT_EMBED_BATCH=10` (10 chunks a request) to the `.env` at the
     top of the course folder and run it again: the index carries on where it
     stopped.
2. Pull a small chat model and an embedding model:
   `ollama pull llama3.2:3b` (about 2.0 GB), then
   `ollama pull nomic-embed-text`.
3. In the `.env` at the top of the course folder (make it and check Git
   ignores it as in step 2, if you haven't yet):

   ```
   LLM_BASE_URL=http://localhost:11434/v1
   LLM_API_KEY=ollama
   LLM_MODEL=llama3.2:3b
   LLM_EMBED_MODEL=nomic-embed-text
   ```

   Ollama ignores the key, but it can't be empty.
4. Run `uv run course live llm-reliability`, and carry on from step 4 above:
   `nomic-embed-text` scores differently from the fake's model too. On a
   laptop, building the index the first time takes a while. If the run says
   it `couldn't reach localhost:11434` (`Connection refused`), Ollama isn't
   running on this machine: go back to step 1.

### Task 7: A latency and cost budget test

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

You write a test that fails when the assistant gets too slow or too costly
(see *Budgets*). Any change that makes it worse, a slower model or a bigger
prompt, then shows up as a failing test, before any user notices. The test
asks with no cache, so it measures the path every new question takes; it
doesn't check that your caches work (Task 6's second pass shows that).

1. Write `percentile_95(values)`: sort them,
   `ordered = sorted(values)`, and return the one at position
   `ceil(0.95 * n)`, counting from 1:
   `ordered[math.ceil(0.95 * len(ordered)) - 1]`.
2. Write `cost_of(usage, prices=PRICES)`: if there's no `usage` (`None`),
   return `0.0`. Else return
   `(usage["prompt_tokens"] * prices["input"] + usage["completion_tokens"] * prices["output"]) / 1_000_000`.
   Try the examples in *Budgets*.
3. Make a file `work/llm-reliability/test_budget.py` with this test. It asks
   the three questions twice each, with no cache (the slow, costly path),
   timing each answer, then checks the p95 and the cost per question:

   ```python
   """Latency and cost budgets for the assistant, on the fake model."""

   import time

   import pytest

   from assistant import build_index, load_settings
   from reliable import ask, cost_of, open_client, percentile_95

   QUESTIONS = ["How do I undo my last commit?", "What does a KeyError mean?",
                "How do I run one test file with pytest?"]
   P95_SECONDS = 1.0  # the slowest answer, nearly: 95 in 100 must be faster than this
   DOLLARS_PER_QUESTION = 0.001  # at PRICES, the paid price


   @pytest.fixture(scope="module")
   def runs():
       """Ask each question twice, with no cache (the slow, costly path), timing each answer."""
       settings = load_settings()
       with open_client(settings) as client:
           index = build_index(client, settings)
           found = []
           for question in QUESTIONS * 2:
               started = time.perf_counter()
               result = ask(client, index, settings, question)
               found.append((time.perf_counter() - started, result))
       return found


   def test_p95_latency_is_under_budget(runs):
       p95 = percentile_95([seconds for seconds, _ in runs])
       assert p95 < P95_SECONDS, f"p95 latency {p95:.2f} s is over the budget of {P95_SECONDS} s"


   def test_cost_per_question_is_under_budget(runs):
       for _, result in runs:
           assert result["model"] is not None, f"{result['question']!r} never reached the model"
       dollars = sum(cost_of(result["usage"]) for _, result in runs) / len(runs)
       assert dollars < DOLLARS_PER_QUESTION, f"${dollars:.5f} a question is over the budget"
   ```

   A **fixture** (see *Testing with pytest*) runs once, here for the whole
   file (`scope="module"`), and hands its result to each test that names it.
   The cost test first checks that every question reached the model: a test
   whose questions all got "I don't know" would cost $0, and pass for the
   wrong reason.
4. Run it, with the fake model running (the test reads your module's
   `.env`, so it talks to the fake):

   ```bash
   uv run pytest work/llm-reliability/test_budget.py -v
   ```

   Both tests pass: the fake answers in milliseconds, and each answer costs
   about $0.0005.
5. **Watch it catch a regression.** The check runs your test three times:
   once on the fake as it is, where it must pass; then on a fake that's slow
   (1.6 seconds an answer), and on one that's costly (60,000 prompt tokens a
   question), where it must **fail**. A budget test that never fails
   protects nothing.
6. Commit, check, and push:

   ```bash
   git add work/llm-reliability
   git commit -m "llm-reliability: a latency and cost budget test"
   uv run course check llm-reliability
   git push
   ```

## What you built

![The same lighthouse in the same squall, its light still reaching the sea: the great lamp is lost in spray, a smaller backup lamp on the gallery shines instead, its light streams out in sparks that have already reached a far boat while more follow, and in the library the keeper takes a kept answer from a cabinet of scrolls without climbing on to the lamp room.](images/what-you-built.webp)

A layer around the course assistant, in `reliable.py`, that keeps its light
on in bad weather; `assistant.py` didn't change. The squall is a busy
provider: `chat_with_retries` waits it out, with backoff and jitter or the
server's own `Retry-After`, and gives up after `MAX_ATTEMPTS` tries rather
than hang. The small lamp is `chat_with_fallback`, shining while
`course-down` (or a real model) is out, and its answers never go in the
cache. The cabinet is your caches: `cache.db` for a request seen before, and
the semantic cache, tuned on the dev pairs, for the same question in other
words. Either one answers before the lamp room, with no chat call (the
question is still embedded first). The sparks are `stream_chat`: the first
words in a third of a second on the fake, the rest as they're written.
Task 6 showed it all on a real model, with a second pass that made no chat
calls. And if you did Task 7, `test_budget.py` fails the day the assistant
gets too slow or too costly.

**Something to think about:** your caches are shared. One person's question
fills them, and everyone who later asks the same thing, or something close
enough, gets that answer. Suppose someone words a question to trick the
model into a wrong answer, and the model writes it in full, so `cacheable()`
keeps it. Who else would get it, and for how long? And what would you want
to check before an answer goes into a cache that everyone reads?
