# The coding round

A practical coding round runs 45-60 minutes, live, on realistic code -- not puzzles. Databricks'
postings name a "Live Coding Assessment"; Lovable's job postings carry their own "How we hire"
section, which calls it "a quick live coding exercise." Candidate reports collected by aced.io
(formerly Exponent; its coding-problem reports are the only source for the two specific problems
below, so take them as directional, not confirmed by the companies) describe exactly this shape:
async retries with backoff added to existing code (Sierra), and a transactional key-value store
with begin, commit and abort (OpenAI, xAI). A separate summary by Educative names rate limiting,
alongside caching, serialization and state management, as favoured over algorithm puzzles -- a
topic named in passing, not a specific reported problem the way the other two are.

This module rehearses five more katas in that same practical vein -- top-k search, a chunker, a
rate limiter, a streamed-response parser and eval metrics. Retry-with-backoff and the key-value
store are the only two things real candidates report being specifically asked; rate limiting is
named, not sourced, by that Educative summary; the other three (top-k, the chunker, the stream
parser) plus the eval metric are this course's own invention, chosen because they exercise
exactly what modules 25-39 already taught you, not because anyone has reported being asked them.
Say so if an interviewer asks what you practised: "I drilled retry logic and a transactional
store, which I've read are asked; rate limiting is at least named in what I've read; the rest
was my own practice on realistic AI-infrastructure code."

## How a 45-minute round actually runs

Nobody wants to watch you type in silence. The shape interviewers describe, over and over:

1. **Clarify first.** What are the inputs really like? What should happen on an empty list, a
   negative number, a tie? Ask before you write a line -- KDnuggets' write-up on the system-design
   round calls "clarify first" the most common failure there, and it's just as true here.
2. **Signature and tests first.** Write the function's signature and two or three tests for the
   easy case before the body. An interviewer who sees you do this is watching you think, not just
   watching you code.
3. **The simple version, passing.** Get the obvious case right before you touch an edge case.
4. **Edge cases, out loud.** Zero, one, many; empty, huge, malformed. Say which ones you're
   choosing to handle and which you're deliberately skipping, and why.
5. **Talk the whole time.** Silence reads as stuck, even when you're not. "I'm going to use a
   dict here because I need O(1) lookup" takes one breath and tells the interviewer everything.

## Complexity, out loud

You don't need a whiteboard proof. You need one sentence, said without being asked: "this is
O(n log n) because of the sort," or "O(1) amortised, since the dict lookup dominates." Practising
the katas below, say the complexity of your own solution before you run it, every time, so
it's a reflex by the time someone's watching.

## Injectable clocks and sleeps

Code that calls `time.sleep()` or reads `time.monotonic()` directly can't be tested without
actually waiting, or without the test's outcome depending on how fast the machine running it is.
The fix is the same trick in both retry and a rate limiter below: take `sleep` and a clock (or a
random generator) as parameters, defaulting to the real ones, so a test can pass in a fake that
returns whatever it likes and advances however the test wants. You've already seen this move,
in `llm-reliability`'s `backoff_delay(attempt, rng=random)`; Tasks 2 and 3 ask you to write it
yourself this time, as `retry(fn, *, ..., sleep, rand)` and `TokenBucket(rate, capacity,
clock=...)`.

## AI-banned vs AI-assisted rounds, and the honest limit of a course clock

Companies disagree, in public, about AI in live rounds (`interview-loop` covers this for the loop
as a whole). For the coding round specifically: Canva's engineering blog (2025-06-11) describes
an AI-assisted round built around exactly Task 5 below -- a realistic, ambiguous problem, solved
with an assistant, graded on finding and fixing the assistant's mistakes. A 404 Media report
(not confirmed by the company) describes Meta trialling a similar round, with reported criteria
of problem solving, code quality, verification and communication. Anthropic's own hiring guidance
says the opposite: no AI in live interviews or take-homes unless you're told otherwise. The rule
is the same one `interview-loop` gives for the whole loop: **ask the recruiter what's allowed for
this round, before the round, then follow it exactly.** Task 5 here is required, because
verifying someone else's code is a skill worth having whether or not any interviewer ever asks for
it -- but the other required katas, Tasks 1-4, are AI-free, the way Anthropic's rounds are,
because that's still the safer default when you don't know.

**What this course's clock can't prove.** Nothing here can see whether you actually timed
yourself, or whether you had three tabs of notes open. Each kata below states an honest
timebox -- what a real round would actually give you -- and the starter ships a small timer,
`drill.py`, that logs how long you took to `work/interview-coding/timings.jsonl`. It is never
graded: lying to it only lies to you. The useful habit is a **cold redo**: once you've solved a
kata with this lesson open, close the lesson, copy the kata's starter into a fresh file, and
solve it again from scratch, inside its timebox, with no notes and no assistant. The first solve
teaches you the kata; the second one tells you whether you'd pass a real round.

## Your project: four katas, a verified fix, and a live run

Eight tasks, one file each in `work/interview-coding/`, building nothing that depends on an
earlier one -- each kata stands alone, the way a real interview question does. Tasks 1-6 are
required; Tasks 7 (the chunker) and 8 are optional. `course start` copies every starter file,
including the given `kvstore.py` (Task 5) and `drill.py` (the timer), into `work/interview-coding/`.

### Task 1: Top-k cosine search

**Timebox: 20 minutes. Cold redo: 15.**

You've called a top-k search a hundred times; this time, write it. In `top_k.py`:

- `cosine(a, b)`: the cosine similarity of two equal-length vectors -- their dot product, over
  the product of their lengths. **A zero vector scores 0**, never a division by zero: a vector
  with no length has no direction, so "how similar" isn't a question with a real answer, and the
  course's chosen answer is 0, not a crash.
- `top_k(query, vectors, k)`: the indices of the k vectors in `vectors` closest to `query`, best
  first.
  - **Ties break by index**: the earlier vector wins.
  - **k > len(vectors) returns every index**, in the same order -- never an error, and never
    padding the list with anything that isn't a real index.
  - **A dimension mismatch raises `ValueError`**: a vector of the wrong length is a bug in
    whoever built `vectors`, not a similarity score of 0.

Say the complexity out loud before you run your tests: this is O(n log n) in the number of
vectors (the sort), or O(n + k log n) if you keep only the top k as you go -- either is fine; say
which one you wrote.

### Task 2: Retry with backoff

**Timebox: 30 minutes. Cold redo: 20.** *(Evidenced: Sierra's reported practical round adds
exactly this to an existing codebase.)*

In `retry.py`:

- `is_retryable(status)`: **retry a timeout (status `None`), a 429, or any 5xx. Never a 400** (or
  any other 4xx) -- the request itself is wrong, and sending it again gets the same answer. This
  is the one rule every retry kata lives or dies on; get it backwards and you'll hammer a server
  that's telling you to stop, or give up on a problem a second try would have fixed.
- `backoff_delay(attempt, base, cap, rand)`: **exponential backoff with full jitter** -- a random
  number between 0 and the smaller of `cap` and `base * 2 ** attempt`. Call `rand.uniform(...)`,
  never the `random` module directly, so a check can hand you a `rand` whose `uniform` always
  returns the same number and know exactly what you should sleep.
- `retry(fn, *, attempts, base, cap, sleep, rand)`: calls `fn()` until it returns, retrying a
  failure `fn()` signals by raising `HTTPError(status, message, retry_after=...)`, up to
  `attempts` tries. **Honour `retry_after` when the server gave one** (a real `Retry-After`
  header beats your own guess every time); otherwise wait `backoff_delay()`. Wait by calling
  `sleep(seconds)`, never `time.sleep` directly. **Never sleep after the last attempt**: once
  they're used up, re-raise the last error.

### Task 3: A rate limiter

**Timebox: 30 minutes. Cold redo: 20.** *(Evidenced: rate limiting is named, alongside caching
and retries, in reports of what these rounds actually favour.)*

A token bucket, per key, in `ratelimiter.py`:

- `TokenBucket(rate, capacity, clock=time.monotonic)`: `rate` tokens refill every second, up to
  `capacity` -- the burst a fresh key starts with, full.
- `allow(key, cost=1)`: refills first for however much time has passed, then spends `cost` tokens
  and returns `True` if there were enough; otherwise leaves the bucket untouched and returns
  `False`. **Fractional refill**: half a second at `rate=2` is one whole token, not zero. **Never
  negative**: a bucket can't go below 0, and a failed `allow()` never partially spends.
- `wait_time(key, cost=1)`: how many seconds until `key` could spend `cost` tokens -- `0.0` if it
  already can.

A plain requests-per-second cap resets to zero every second and never lets you spend ahead; a
token bucket lets a quiet minute buy a short burst later. That's the one sentence worth having
ready if someone asks why a bucket instead of a cap.

### Task 4: A streamed-response parser

**Timebox: 40 minutes. Cold redo: 30.**

Every model call since `llm-first-call` has gone through someone else's streaming client. This is
what's inside one. In `stream.py`:

- `parse_sse(byte_chunks)`: yields one parsed event per complete server-sent-events message in
  the stream `byte_chunks` makes -- a `data:` line's JSON, the literal string `"[DONE]"` for
  `data: [DONE]`, with comment lines (`:` ...) and blank lines between messages ignored. **The
  one thing to get right: never decode a byte chunk by itself.** `byte_chunks` can be split
  anywhere -- mid-line, mid-JSON-object, or mid-character (one UTF-8 character's bytes landing in
  two different chunks is the classic way this breaks). Buffer bytes until you have a whole line
  (one that ends in a newline), and only decode text once you do.
- `assemble(events)`: builds `{"text", "tool_calls", "finish_reason"}` from `parse_sse()`'s
  events. `text` is every delta's content, joined in order. **Tool-call argument deltas
  reassembled by index** -- the thing people get wrong: a streamed tool call arrives in pieces,
  each tagged with an `"index"`, and two tool calls' pieces can interleave (index 0, then index
  1, then index 0 again). Group by index, not by arrival order, and sort the final list by index.

A real stream (and the course's fake model server, which sends exactly this, so what you build
here is what every earlier LLM module's `stream: true` calls have been receiving the whole
time) is one `data: {chunk}` event per chunk, in this order:

1. A first chunk whose delta is `{"role": "assistant", "content": ""}` -- or `"content": null`
   if the reply turns out to have no text at all.
2. Text, in word-sized `{"content": "..."}` deltas (or `{"refusal": "..."}` for a refusal).
3. Each tool call: first a delta with `"index"`, `"id"` and `"function": {"name", "arguments":
   ""}`, then more deltas carrying only `"index"` and a fragment of `"function.arguments"`.
4. A last chunk with an empty delta and the `finish_reason`.
5. If the request asked for usage, one more chunk, with `"choices": []` and the `usage` (every
   earlier chunk's `"usage"` is `null`).
6. `data: [DONE]`.

### Task 5: The AI-assisted round

**Required. Timebox: 40 minutes. Cold redo: 30.** Canva's rounds (and, by report, Meta's) grade
this skill directly: not writing
code, but catching an assistant's mistakes in code that already looks right.

`work/interview-coding/kvstore.py` starts as the file `starter/kvstore.py` holds: a
transactional key-value store an assistant wrote, with `begin()`, `commit()`, `abort()` and
nested transactions. A shallow test -- set a key, commit, read it back -- passes. **It has three
subtle bugs, each one only visible once transactions nest two deep.** Don't look at the
course's copy for the answer; find them the way you'd actually be asked to.

1. **Write `work/interview-coding/test_kvstore.py`.** Test nested transactions: `begin()` inside
   a `begin()`, reading a key that both levels set, `abort()`ing the inner one and checking the
   outer value survives, committing and checking nothing's left half-open. Your tests must
   **fail on the file you were given** -- if they all pass immediately, they aren't testing the
   behaviour that's actually broken. **Each of the three bugs needs its own test that catches
   it on its own**, not just the combination the given file happens to show: the bugs interact,
   so a test suite that only fails on all three together could still be missing one of them.
2. **Fix `work/interview-coding/kvstore.py`** until your own tests pass.
3. **Write `work/interview-coding/VERIFY.md`**, under three headings: `## What I asked` (the
   prompt, or the problem, you'd have given an assistant), `## What I checked` (what you tested,
   and why those cases), `## What I rejected` (what you'd send back with "this is wrong" if an
   assistant had actually written it). A sentence or two under each is enough -- this is the
   verification habit Canva's round grades, written down.

### Task 6: Run it on a real model

This is the **last required task**. The given `live.py` asks a real model 3 questions, streamed,
one of them with a tool it can call -- through **your own** `retry()`, `TokenBucket` and
`parse_sse()`/`assemble()` from Tasks 2-4. If any of those still raise `NotImplementedError`,
finish them first.

Set up this module's `.env` (`cp work/interview-coding/.env.example work/interview-coding/.env`),
try it against the fake first (`uv run course fake-llm interview-coding` in one terminal,
`uv run python work/interview-coding/live.py` in another), then put a real key in the course
folder's `.env` (see any earlier LLM module for how) and run:

```bash
uv run course live interview-coding
```

This writes `work/interview-coding/live_run.json` (the call record) and
`work/interview-coding/streams.jsonl` -- one line per request **attempt**, in the same order as
the record's calls, so a question your own `retry()` had to retry (a 429, say) gets more than
one line, each with its own status and the reply exactly as it came back ("error: ..." on a
failed attempt, the assembled text and any tool call on a successful one). Commit both:

```bash
git add work/interview-coding/live_run.json work/interview-coding/streams.jsonl
git commit -m "interview-coding: run it on a real model"
git push
```

### Task 7: A chunker

**Optional. Timebox: 30 minutes. Cold redo: 20.** The module is complete without this one. Do it
anyway: chunking shows up wherever a RAG pipeline does, and a screen that reaches for it is
testing exactly the habits below.

Your RAG capstone's chunker packs whole paragraphs. A screen is more likely to ask for something
closer to how real pipelines chunk prose: by sentence, measured in real tokens, with overlap so a
fact split across a chunk boundary still survives whole in the chunk before or after it. Write
`chunk(text, max_tokens, overlap)` in `chunker.py`, using `course.tokenizer`'s `count_tokens()` to
measure size (never a character count, which isn't what the model actually bills or limits you
on):

- **Sentence boundaries preferred.** A chunk never splits a sentence that would still fit whole.
- **A hard split for long sentences.** A single sentence longer than `max_tokens` is cut, never
  left whole (which would break the size promise) and never silently dropped. The one exception:
  a single character that alone costs more tokens than `max_tokens` (a heavy emoji, realistically)
  is kept whole anyway, even though that makes its own chunk bigger than `max_tokens` -- you can't
  split a character without corrupting it.
- **`overlap` must be smaller than `max_tokens`**: a `ValueError`, not a chunk that's nothing but
  repeated text.
- **Each chunk is at most `max_tokens` tokens, overlap included** -- not `max_tokens` of new
  content on top of the overlap. Leave room: pack new content to a budget of
  `max_tokens - overlap`, then prepend the overlap.
- **No text lost.** Each chunk is `{"text": str, "overlap": int}`: `overlap` says how many of
  this chunk's own leading characters repeat the end of the chunk before it (0 for the first).
  Stripping each chunk after the first of its own `overlap` leading characters and joining
  what's left must rebuild the original text exactly -- character for character, including every
  space. That one property is the whole spec: if your chunker makes it hold for text no human
  proofread (random sentences, accents, emoji, a 200-character word with no spaces at all), it's
  correct.

A screen that asks for a chunker is almost always testing whether you reach for the real
tokenizer instead of `len(text) // 4`, and whether you've thought about what happens when a
sentence doesn't end where you expect (no trailing space, a decimal like "3.14", a quoted
"Wait." inside a longer sentence). You won't get every edge case of real punctuation right in 30
minutes, and that's fine: say which ones you're choosing not to handle, and why.

### Task 8: Eval metrics

**Optional. Timebox: 30 minutes. Cold redo: 20.**

`llm-evals` and `llm-agents` gave you recall@k, MRR and pass^k already wired into a harness; here
they're the whole exercise. In `eval_metrics.py`: `recall_at_k`, `reciprocal_rank`, `mrr`,
`ndcg_at_k` and `pass_hat_k`, each with a stated, defined answer for a duplicate id in a ranked
list or a tie in relevance -- read each function's docstring for the exact rule, and match it.

## What you built

Four katas that stand on their own, a bug hunt through someone else's code, and a live run that
puts your own retry logic, your own rate limiter and your own stream parser between you and a
real model's answers. None of this proves you'd pass a real 45-minute round -- only a cold redo,
on your own clock, with the lesson closed, tells you that.

**Something to think about:** every kata here had a clean, fully-specified answer -- ties,
zeros, mismatches, all called out. A real interview problem rarely does; the interviewer often
wants to see what you ask before you decide a zero vector scores 0 instead of raising. Which of
today's five "defined behaviours" would you have gotten right by guessing, and which did you
only get right because the spec told you?
