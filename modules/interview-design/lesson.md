# The system design round

A system design round hands you a sentence and a whiteboard: "design a support assistant," or
"design GitHub Copilot." Nobody expects a finished architecture. They're watching whether you
clarify before you draw, whether your numbers hang together, and whether you can name what
breaks and how you'd know. This module rehearses exactly that, on one real-feeling brief, with a
real model reviewing your write-up the way a staff engineer would.

Evidence for this round: Databricks' postings name a "Design and Architecture Interview";
KDnuggets' August 2026 guide (prep-site evidence, not a company statement) gives a 7-step
framework, the estimates interviewers expect, and an example prompt, "design ChatGPT."
techinterview.org's candidate reports describe a document Q&A system over a 200-page PDF;
aced.io's candidate reports list "batching for LLM inference on one GPU" as a real prompt. A
related, evidenced shape is the customer round: techinterview.org reports an Anthropic
applied-AI round that's a "customer conversation simulation," closer to a vague support ticket
than a clean spec -- and FDE-style roles are a large share of the wider posting sample. Task 1,
below, starts there.

## The 7 steps

KDnuggets' guide frames a design round as seven moves, in this order, and names "clarify first"
as the most common way candidates fail. In this course's own words:

1. **Clarify.** Who uses this, how many, how fast does it need to answer, what's the quality
   bar, where does the data come from, what's off-limits, what's the budget, what does it
   plug into. Write down what you're assuming, with numbers -- an interviewer would rather hear
   a stated assumption than silence.
2. **Estimate.** Turn the clarified numbers into a few concrete ones: tokens per request, cost
   per day, how many requests you need to serve at once, how big the index is, how fast the
   model has to run.
3. **Architecture.** Draw the request's path: what's synchronous, what goes through a queue,
   where state lives.
4. **Deep dive.** Pick the one or two pieces that are actually hard here (retrieval? agent
   steps? a token budget?) and go one level deeper on those, not on everything.
5. **Trade-offs.** Name the alternative you didn't pick, and the number or condition that would
   flip your answer.
6. **Failure modes and observability.** What breaks, how you'd notice, what you'd do about it.
7. **Evolution.** What version one leaves out, and what changes at ten times the traffic.

**Time splits** (this course's own suggestion for a 45-minute round, not from any source above):
clarify 5 min, estimate 7 min, architecture 10 min, deep dive 8 min, trade-offs 5 min, failure
modes and observability 5 min, evolution 5 min. An interviewer who's silent for the first ten
minutes is testing whether you ask questions before you draw; one who interrupts after two
minutes of architecture is probing your deep dive early. Either way, keep moving: a round that
never reaches failure modes or trade-offs reads as incomplete, however good the diagram is.

## Numbers to know

Not prices -- *methods*. An interviewer isn't grading whether you memorised a vendor's per-token
rate; they're grading whether you can build a number up from parts, out loud, and say what you'd
measure to check it.

- **Tokens per word.** A rule of thumb, not exact: common English runs about **1.3 tokens per
  word** (roughly 0.75 words per token). Good enough to turn "a 200-word answer" into "about 260
  tokens" on a whiteboard; never good enough to bill from.
- **Prefill vs. decode, and time to first token.** Reading the prompt (**prefill**) and writing
  the reply (**decode**) are different kinds of work: prefill processes the whole prompt's
  tokens at once, decode writes one token at a time, waiting on memory bandwidth each time (see
  `llm-basics` and `llm-model-serving`'s *Prefill and decode*). A long prompt mostly costs you at
  the start: **time to first token (TTFT)** is roughly proportional to prompt length, almost
  independent of how long the reply turns out to be (`llm-reliability`, *Streaming and time to
  first token*). So "make it feel fast" and "make the reply short" are different problems with
  different fixes.
- **Little's law.** `concurrency = throughput x latency`. If your peak is 2 requests a second and
  each takes 4 seconds end to end, you have about 8 requests in flight at once, and your
  server(s) must hold that many concurrently, not just answer 2 a second on average.
- **Vector index memory.** `n chunks x dimensions x 4 bytes (float32) x overhead`. The raw
  vectors are the floor; an index's own bookkeeping sits on top of that -- the links an HNSW
  index keeps between neighbours (`llm-vector-db`, *Indexes: exact and approximate search*),
  plus ids and metadata. This lesson's
  rule of thumb is **overhead of about 1.5x** the raw vectors; real numbers vary by index type
  and settings, so say "about" and move on.
- **Cost per 1,000 requests, from a price table.** `(tokens in x price in + tokens out x price
  out) / 1,000,000`, times 1,000 requests. The *method* is what's graded: build the number from
  tokens and a stated price, not from memory of what a provider charges this month. This
  lesson's own numbers (like the course's earlier LLM modules') are made-up prices for the
  exercise, picked once and used throughout: **$0.35 per million input tokens, $2.80 per million
  output tokens.**
- **Free-tier and rate-limit thinking.** A free or cheap tier caps requests per minute and per
  day, not just total tokens. That means: design for retries with backoff (`interview-coding`'s
  own kata), not a synchronous retry loop on every request; and know which calls you can batch
  or delay (an overnight extraction job, say) versus which must answer now.

## The standard designs

Four shapes come up again and again in the evidence (the `must_address` field in each of
`data/interview/design-prompts.jsonl`'s prompts names which estimates it needs). For each, below:
its request path (the components, in order), its hard part, and the one metric that would
actually show it works.

### A support assistant

`dp-01`, this module's own brief. **Request path:** the question, retrieved help-centre chunks
and recent history go to one model call that either answers from what it retrieved or hands off
to a person. **The hard part** isn't the model call -- it's the two guardrails: *answers only
from retrieved text* and *never takes an action a person should approve* (`llm-safety`,
*excessive agency*). **The metric:** recall@5 on retrieval (did the right chunk even come back?),
alongside a deflection rate -- the share of conversations it resolves without a human -- a
support lead actually watches.

### Document Q&A

`dp-02`, `dp-06`. **Request path:** the question is embedded, matched against an index of chunked
documents, and answered with a citation to the page or link each chunk came from. **The hard
part** is picking RAG over a long context at all (`llm-rag`, *RAG or a long context*) and keeping
the index fresh as source documents change. **The metric:** recall@5 against a held-out set of
question-and-citation pairs -- did it find, and cite, the right page.

### A document-processing pipeline

`dp-04`. **Request path:** a scanned PDF arrives, is split into pages and sent to a model call
that extracts structured fields, which a validator checks before they reach the ERP. **The hard
part** is the deadline (everything by a fixed hour) and *at most once* delivery into the ERP,
even if a worker crashes partway through a batch. **The metric:** the share of extracted records
that pass validation without a person correcting them.

### A coding assistant

`dp-05`. **Request path:** a pull request's diff and its surrounding context go to a model call
that comments only on changed lines; a human stays the one who approves anything. **The hard
part** is signal over noise: engineers ignore a bot that flags everything, so the design has to
say what it measures to know whether its comments are worth reading. **The metric:** the share of
its comments a human reviewer actually acts on, not how many it posts.

**Two more get a paragraph, not a page**, because this course doesn't build them end to end:
**voice** (a real-time assistant adds speech-to-text and text-to-speech latency on both ends of
the usual pipeline, and TTFT matters even more -- dead air reads as broken) and **batching for
GPU serving** (`dp-07`, and `llm-model-serving`'s *finding the knee*: on your own hardware, more
requests at once raises throughput only up to a point, the knee, past which you're adding queue
time, not answers).

## What interviewers probe

Across the evidence, four questions come back no matter which design you're given: **how do you
know it works** (evals: a metric, a dataset, a way to tell a real change from noise), **what
does it cost** (built up from tokens and a price table, not guessed), **what breaks** (named
failure modes, not just "it could fail"), and **is it safe** (prompt injection, what a tool is
allowed to do, what data a log is allowed to keep). A design that's clever but silent on any one
of these reads as unfinished, whatever else it gets right.

## The customer version

Not every design round starts with a clean spec. techinterview.org (prep-site evidence, same
caveats as section 2's other candidate reports) describes an Anthropic applied-AI round as a
"customer conversation simulation": a customer says something like **"the bot feels dumb"** and
the engineer has to turn that into something buildable. Same moves as an engineer-to-engineer
design round -- clarify, estimate, architecture -- but the clarifying questions do more work,
because "feels dumb" could mean retrieval is weak, the model is too small, the prompt is vague,
or the customer's own expectations are off. Task 1 below opens with exactly that kind of vague
brief, and the hidden skill is turning "feels dumb" into a testable hypothesis: *recall@5 is
low on questions about returns* is checkable; *it feels dumb* is not.

## Classic scale pieces

Three pieces of plain distributed-systems design that no earlier module has taught, kept here to
just what an AI-application design needs -- this is not a full systems-design course (see *What
this track can't do for you* in `interview-loop`):

- **A queue.** Work that doesn't have to happen *this instant* (an overnight extraction batch,
  an agent's retries) goes through a queue instead of a direct call, so a slow or crashed worker
  doesn't take the caller down with it.
- **Back-pressure.** When work arrives faster than it can be processed, something has to give:
  reject new work, queue it with a cap, or shed low-priority work first. A design that assumes
  infinite queue depth is a design that eventually runs out of memory.
- **Autoscaling.** More workers come up when the queue grows, and go away when it empties, so you
  pay for peak only during peak. The number worth knowing from *Numbers to know* here is how many
  concurrent requests you actually need (Little's law) -- that's what you'd scale to.

A fourth piece, **idempotent workers**, isn't new here: `llm-reliability`'s *Idempotency: is it
safe to try again?* already covers it. It's worth a callback, because `dp-04`'s own constraint is
exactly this -- "each document processed at most once into the ERP, even if a worker crashes and
retries" -- and it needs a stable id per document checked before a record is written, not just a
retry.

## Your project: design a support assistant

Priya, the support lead at an outdoor-gear shop, emailed you a brief: `work/interview-design/
brief.md`, given, unchanged by you. It's deliberately vague -- no numbers, no latency target, no
budget -- on purpose: that's the customer version, above. Tasks 1-5 are required; 6 and 7 are
optional extensions.

### Task 1: Clarify

Read `brief.md`. Before you design anything, write `work/interview-design/questions.md`: at
least 8 clarifying questions, each tagged with its category, one per line:

```markdown
- [users] Roughly how many people visit the site a day, and what share message support?
- [scale] ...
- [latency] ...
- [quality bar] ...
- [data] ...
- [safety] ...
- [cost] ...
- [integrations] ...
```

Cover all eight categories at least once: `users`, `scale`, `latency`, `quality bar`, `data`,
`safety`, `cost`, `integrations`.

Then, under a `## Assumptions` heading, write what you're assuming in the absence of Priya's
answer, **with a number in each one** -- these are the numbers Task 2's `estimates.py` builds
on, so make them concrete: "I'll assume 12,000 site visitors a day, about 1.5 support messages
each, so ~18,000 requests a day, with the busiest hour running 4x the daily average rate" is
usable; "a reasonable number of users" is not.

### Task 2: Estimate

Copy `work/interview-design/estimates.py`'s five functions and fill them in, then fill in its
`ASSUMPTIONS` dictionary with your own numbers from Task 1:

- `tokens_per_request`: the input and output tokens one request sends and gets back.
- `daily_cost`: USD per day, from a price per million tokens.
- `peak_concurrency`: Little's law.
- `index_bytes`: the vector index's footprint.
- `tokens_per_second_needed`: prefill and decode, at peak, as two numbers -- see *Numbers to
  know*, above, on why they're not one.

Each function's docstring in the starter says exactly what it takes and returns; keep the `def`
line as it is. **Try it against this worked example first** (built from `dp-01` in
`data/interview/design-prompts.jsonl`, the same shape as your own brief, so you can check your
functions before you trust your own numbers):

```python
>>> tokens_per_request(system_prompt_tokens=500, question_tokens=60, history_tokens=600,
...                     chunks_per_request=5, tokens_per_chunk=250, output_tokens=180)
{'input': 2410, 'output': 180}
>>> daily_cost(requests_per_day=18000, input_tokens=2410, output_tokens=180,
...            price_input_per_million_usd=0.35, price_output_per_million_usd=2.80)
24.255
>>> peak_concurrency(requests_per_day=18000, peak_to_average=4, p95_latency_slo_s=4)
3.3333333333333335
>>> index_bytes(corpus_chunks=6000, embedding_dimensions=768)
27648000.0
>>> tokens_per_second_needed(requests_per_day=18000, peak_to_average=4, input_tokens=2410,
...                          output_tokens=180)
{'prefill': 2008.3333333333335, 'decode': 150.0}
```

Once your functions match that, fill in `ASSUMPTIONS` with your **own** numbers from Task 1 (not
the worked example's -- those are a fixture, not your design), and run the given renderer to see
your own Estimates table:

```bash
uv run python work/interview-design/render_estimates.py
```

Keep this output and Task 3's Estimates section in step: the check runs this same script against
your `estimates.py` and compares the table it prints, byte for byte, with what `design.md`
shows. If you retype the numbers by hand instead of pasting this table, the two will drift the
first time you change an assumption.

### Task 3: The design doc

Write `work/interview-design/design.md` with these eleven sections, in order (the same ones
`data/interview/rubrics.json`'s `design` rubric scores, and the real model reviews in Task 5):

```markdown
## Requirements
## Estimates
## Architecture
## Data and retrieval
## Models
## Evals
## Failure modes
## Cost
## Security
## Rollout
## What I'd cut
```

Keep each section under 300 words (a diagram's own lines don't count towards that). Specific
requirements, beyond "write something under each heading":

- **Requirements** states your latency target as its own line, in exactly this form (the check
  reads it): `**Latency SLO (p95):** 4 s` (`4 seconds` and `4000 ms` both read fine too).
- **Estimates** holds the table Task 2's `render_estimates.py` prints -- paste it in, don't
  retype it. A plain Markdown table or one inside a fenced code block both count.
- **Architecture** includes a diagram, **inside a fenced code block either way** -- plain ASCII
  art and a ```` ```mermaid ```` block both count, but the check only finds what's fenced -- of
  the request's path, **and** a latency-budget table: one row per step, with at least a `p95`
  column, in `ms` or seconds (say so in the header; seconds get converted). The `p95` column's
  numbers must sum to no more than your stated SLO -- a budget that doesn't fit its own target
  isn't a budget (a `Total` row is fine too: it's not counted twice).
- **Failure modes** holds a table of **at least 5 rows**, with a `detection` and a `mitigation`
  column, each a few words, not blank (silent quality drops count as failures here too, not just
  crashes -- see *What interviewers probe*).
- **Evals** names a real metric (`recall@`, `precision`, `faithfulness`, `pass^k`, a written-out
  "recall at 5," or a "deflection rate" all count) and a dataset size, as a number -- a metric's
  own subscript (the "5" in `recall@5`) doesn't count as that number.
- **Cost** and **What I'd cut** connect: at this lesson's made-up prices, this brief's own
  numbers work out to about $728 a month (`daily_cost` x 30 days), well over `dp-01`'s own stated
  budget of $400 a month -- so "What I'd cut" has a real number behind it, not just a guess.

### Task 4: Defend a trade-off

Write `work/interview-design/tradeoff.md`: two real alternatives for one decision in your
design (for example, long context instead of RAG, or one agent instead of a fixed workflow),
under these headings:

```markdown
## Alternative A: <name>
...
**Cost per 1,000 requests:** $X.XX

## Alternative B: <name>
...
**Cost per 1,000 requests:** $X.XX

## Decision
...

## Flip condition
...
```

Each alternative states its own cost per 1,000 requests, computed from `estimates.py` (not
guessed) -- **one of the two must match what your own `daily_cost` function gives for your
design**, divided down to a per-1,000-request figure (`$1.35`, `~$1.35` and `about $1.35` all
read fine). **Decision** names which alternative (`Alternative A` or `Alternative B`) you'd
ship, and **Flip condition** states, with a number, what would change that -- "if traffic
passed 100,000 requests a day" is a flip condition; "it depends" is not.

### Task 5: Run it on a real model

This is the last required task. The starter gives you `interviewer.py` (the same helper
`interview-loop` and `interview-knowledge` use) in **review** mode: it reads your `design.md`,
scores every section against `data/interview/rubrics.json`'s `design` rubric, asks you 3
follow-up questions on its weakest decisions, and scores your answers. That's 2 model calls
(occasionally more, on a retry).

Set up this module's `.env` (`cp work/interview-design/.env.example work/interview-design/.env`)
and try it on the fake model first. In one terminal:

```bash
uv run course fake-llm interview-design
```

Then, in another:

```bash
uv run python work/interview-design/interviewer.py review \
    --design work/interview-design/design.md --out work/interview-design/try.jsonl \
    --json-out work/interview-design/try.json
```

Answer each follow-up in the terminal; an empty line ends an answer, so don't paste in text that
has a blank line partway through, or the interviewer will think your answer ended there. If
typing doesn't seem to reach the script (some terminals swallow it), put your three answers in a
file instead, one per paragraph, separated by lines of three dashes (`---`), and pass it with
`--answers <file>` (or set `INTERVIEW_ANSWERS=<file>` in your `.env`, which works through
`course live` too).

Then get a free key and run it for real (see `interview-loop`'s Task 5 for where to get one, or
its Ollama fallback), with your key in the **course folder's** `.env`:

```bash
uv run course live interview-design
```

Commit what it writes:

```bash
git add work/interview-design/review.jsonl work/interview-design/review.json \
       work/interview-design/live_run.json
git commit -m "interview-design: run it on a real model"
git push
```

Task 5 passes once `review.jsonl` and `live_run.json` come from the same real-model run, with
at least 2 successful calls. **Scores are recorded, never gated**: a staff engineer's opinion of
your design, on one run, isn't a pass/fail bar -- it's material for the next draft.

**What's public.** Same as `interview-loop`'s own note: your repo, including `review.jsonl`, is
visible to anyone, and that transcript commits your typed answers verbatim. If you'd rather not,
`interviewer.py` takes `--redact` (or `INTERVIEW_REDACT=1` in your `.env`): it keeps only each
answer's word count, never the words. That only covers your own side, though -- the model's own
follow-ups and feedback are always committed in full, and if one of them quotes your answer back
to you (it often will), those words end up in the public history anyway.

### Task 6: A second prompt

Pick a different prompt from `data/interview/design-prompts.jsonl` (not `dp-01`, your brief's
own) -- a document-processing pipeline or a coding assistant are good choices. Name which one
you picked, by its id (`dp-04`, say), somewhere in `work/interview-design/design2.md`. Write it
with the same eleven sections and the same word limit as Task 3. This one isn't checked against
`estimates.py` (its numbers are a different shape), but every structural check from Task 3 still
applies: the latency table, the failure-mode table, and the eval section's metric and dataset
size -- and it has to be a real second design, not `design.md` with a few words changed.

### Task 7: The bad day

Your provider has a 30-minute outage, right as traffic spikes to 5 times normal. Write
`work/interview-design/bad_day.md`:

```markdown
## Fallback design
...

## Fallback cost
**Fallback cost per 1,000 requests:** $X.XX

## What degrades
...
```

**Fallback design** says what still answers (a cached response? a smaller, cheaper model? a
plain "we're having trouble, try again shortly"?) and what doesn't. **Fallback cost** computes
its own cost per 1,000 requests from `estimates.py` -- a genuine fallback should cost something
different from your main design's number in `tradeoff.md`, not the same figure copied over.
**What degrades** lists at least 2 concrete things a user notices (slower answers? a shorter
reply? no citations?), not just "the quality goes down."

## What you built

You turned a vague email into a design doc with real numbers in it: clarifying questions with
stated assumptions, five functions that build a cost and a capacity estimate from those
assumptions, an architecture with a latency budget that actually sums to its own target, a
defended trade-off, and a staff engineer's review of the whole thing, on a real model, with
follow-up questions answered on the spot.

**Something to think about:** every number in `design.md` traces back to an assumption you
wrote in Task 1, not a fact Priya gave you. What's the one assumption you're least sure of, and
what would you actually measure, in week one of a real launch, to find out if you got it wrong?
