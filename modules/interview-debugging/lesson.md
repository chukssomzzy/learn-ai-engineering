# The debugging round

Some AI-engineer loops hand you code you didn't write and ask you to fix it under a clock.
Stripe's reported "Bug Squash" round (candidate summaries via Educative and Blind, not a company
statement: 45-60 minutes, a failing test or an issue, several planted bugs) is one reported
example of the format, and prep sites describe a narrower version too: "find why an agent loops
forever" (techinterview.org, 2026-07-23). This module rehearses both, in a small RAG-plus-agent
helpdesk with nine real bugs planted in it.

## Reading an unfamiliar repo in 10 minutes

You will never have time to read every line before you start. A fast first pass looks for three
things, in this order:

1. **The entry point.** Where does a request actually start? For this module's helpdesk, that's
   `desk/agent.py`'s `ask()`: everything else exists to answer the question it's given.
2. **The data flow.** What goes in, what comes back, and what's built in between? Here: a
   question comes in, `desk/retrieval.py` turns it into chunks, `desk/agent.py` turns the
   chunks and the question into context, then into a tool-calling loop, then into an answer.
3. **The tests.** What already exists, and what does it tell you the author believed was true?
   A test that's green on code with a real bug is lying to someone -- usually because it checks
   the wrong thing, or the bug lives somewhere it never looks.

Only after that pass do you start forming a hypothesis about any one symptom.

## Reproduce first, then a hypothesis per symptom

An issue report is a symptom, not a diagnosis. Before you touch any code:

- **Reproduce it.** Call the function, or run the question, with values you chose, and watch it
  fail the way the report says. If you can't reproduce it, you don't understand it yet --
  guessing a fix for a bug you can't trigger wastes the time you're trying to save.
- **One hypothesis at a time.** "The scores look wrong when chunks are long" is a hypothesis you
  can test directly: build two chunks of very different lengths but the same meaning, and check
  whether they score the same. Don't change three things and hope; change the one thing your
  hypothesis predicts, and see if the symptom moves.
- **Bisect the input before you bisect the code.** A bug that only shows on long conversations,
  or only on a question with two parts, often becomes obvious once you shrink the input to the
  smallest case that still fails. (Bisecting the *history* -- which commit introduced a bug --
  is `git bisect`, covered in `git-bisect`.)

## The fix, the regression test, the write-up

Finding a bug is half the job. For every bug in this project, you do all three:

- **Fix it.** Change the smallest amount of code that makes the symptom go away for the right
  reason -- not a special case for the exact input you tested with.
- **Write a regression test**, in `my_tests/`, that *fails on the code you were given* and
  *passes once you've fixed it*. A test that already passes on the buggy code doesn't prove
  anything: it would have passed just as happily if the bug were still there. This is the same
  discipline `python-testing` taught with a correct and a buggy `shop.py`; here, you're the one
  writing the test, against a desk you didn't write.
- **Write it up**, in `BUGS.md`: what a user or a dashboard would have seen (the symptom), why it
  actually happened (the root cause), what you changed (the fix), which test now catches it, and
  how production monitoring -- a metric, an alert, a dashboard -- would have caught this before a
  customer did. That last question matters even when you can't build the monitoring here: a real
  debugging round usually ends with "how would you stop this happening again?"

## Talking while you debug

A live debugging round isn't silent. Interviewers watch *how* you look, not just whether you
find it: narrate your hypothesis before you test it ("if long chunks really do score higher, a
short exact match should lose to a long loose one -- let me check that"), say when a hypothesis
was wrong instead of quietly abandoning it, and ask a clarifying question when the issue report
is genuinely ambiguous rather than guessing silently. Practise narrating out loud on this
module's bugs, even though no one's listening yet.

## The AI-system failure catalogue

Two kinds of failure read very differently, and this module's nine bugs are a mix of both:

- **Crashes.** An exception, an HTTP error, a process that stops. Loud, and usually fast to
  notice -- a 400 from an unanswered parallel tool call is this kind.
- **Silent quality loss.** Nothing crashes; the system just gets a little worse. An inflated
  eval number, a citation pointing at the wrong source, a cached answer that's stale after a
  model switch -- these ship, look fine in a quick glance, and only show up in a metric someone
  was actually watching, or a customer complaint. Most of this module's bugs are this kind,
  because that's the harder failure to catch, in interviews and in production alike.

## Your project: fix the helpdesk

`work/interview-debugging/desk/` is a given helpdesk: retrieval over a small knowledge base, a
tool-calling agent that looks up tickets and searches that knowledge base, and the production
code around the one call that reaches a model. It has nine real bugs. Each task below tells you
the *symptom* -- what a user or a dashboard would see -- never where the bug lives. That's the
point: find it the way you would in a real repo.

Three commands reproduce a symptom directly, before you've read a line of code:

- **`uv run python work/interview-debugging/desk/retrieval.py`** runs the same small eval a
  nightly job would, and prints its recall@3 report.
- **`uv run python work/interview-debugging/live.py --dry-run "a question" [--k N] [--budget N]`**
  builds the first message that question would get -- no model, no network, no `.env` needed --
  and prints the scored search ranking, then the context and its citation numbers, so you can
  read them against each other.
- **`uv run python work/interview-debugging/live.py --ask "a question" [--model A --model B]`**,
  against the fake model, asks the question (once under each `--model` given, or once under a
  default model if you give none) and prints, per model, the final answer and why it stopped --
  on its own, on its step limit, or on a repeat -- and, with two or more models, whether that
  model's call actually reached the model or came back from a cache.

That last one is the only one of the three that needs a model to answer, even the fake one:
start it when you reach a task that calls it (`uv run course fake-llm interview-debugging`, in a
second terminal). Copy this module's `.env` now regardless, the way earlier LLM modules did --
it's one small step, and leaving it for later just means remembering it later:

```bash
cp work/interview-debugging/.env.example work/interview-debugging/.env
```

`live.py` reads this module's `.env` first, then the course folder's (your real provider, for
Task 6); the first setting it finds wins. Skip this copy and it falls straight through to the
course folder's `.env` -- which, if you've already set up a real key for an earlier module,
means "the fake" would quietly call your real provider instead.

For every bug, you:

1. **Fix it** in `desk/`.
2. **Write a regression test** in `my_tests/<name>.py` (the task names the file) that fails
   against the desk you were given and passes once you've fixed it. Run
   `uv run pytest work/interview-debugging` to check your own tests against your own fix as you
   go, or a single file on its own (`uv run pytest work/interview-debugging/my_tests/<name>.py`)
   the way a failure message here will tell you to. There's no `conftest.py` doing path setup for
   you, so each new file needs its own two lines before the `desk` imports, the same two lines
   `my_tests/test_task1_chunk_overlap.py` already has:
   ```python
   import sys
   from pathlib import Path
   sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
   ```
   If repeating those two lines in every file bothers you, write them once instead, in a new
   `my_tests/conftest.py` -- every file in `my_tests/` picks it up automatically, no per-file
   shim needed. A `conftest.py` one level up, at the work root (next to `desk/`, not inside
   `my_tests/`), is picked up the same way, so a fixture you put there works too.
3. **Add an entry to `BUGS.md`** (below).

### BUGS.md

At the repo root of this module's own folder (`work/interview-debugging/BUGS.md`): one
`## Bug <n>: <short title>` heading per bug, each with these five parts, in this order:

```markdown
## Bug 1: <a short title>

**Symptom:** what a user or a dashboard would actually see.
**Root cause:** why it really happens, in the code.
**Fix:** what you changed.
**Test:** the my_tests/ file that catches it.
**How production would have caught it:** a metric, an alert, or a dashboard that would have
flagged this before a customer did.
```

### Task 1: The failing test

A reviewer, rebuilding a chunked document from its pieces and dropping each one's declared
20-word overlap, finds the rebuilt text is one word short at every seam: two neighbouring chunks
actually share 19 words, not the 20 they promise.

You don't need to find this bug yourself: `my_tests/test_task1_chunk_overlap.py` is already
there, and it already fails. Run it (`uv run pytest work/interview-debugging/my_tests`), read why
it fails, and fix the bug until it passes. Add Bug 1's entry to `BUGS.md`.

### Task 2: Retrieval and metric bugs

Two issues, reported separately:

- *"Our search keeps surfacing long, rambling chunks over short ones that match the question
  exactly. It's like length itself is winning, not meaning."* Try
  `--dry-run "shipping"` and read the printed scores: which source wins, and by how much?
- *"The nightly eval's recall@3 report jumped overnight with no real change to retrieval -- a
  single-document query scored above 1.0."*

Write `my_tests/test_task2_cosine.py` and `my_tests/test_task2_recall.py`, fix the two bugs, and
add Bugs 2 and 3 to `BUGS.md`.

### Task 3: Context bugs

- *"On a long back-and-forth, the assistant sometimes answers a completely different question
  than the one it was just asked."* Try `--dry-run "refund policy" --budget 60` and read the
  printed context closely: is the question even still in there?
- *"A citation in an answer sometimes doesn't correspond to any real chunk in the context."*
  Try `--dry-run "refund policy"` at its default budget, and compare how many entries the
  printed citations have against how many chunks the context actually shows.

Write `my_tests/test_task3_truncation.py` and `my_tests/test_task3_citations.py`, fix the two
bugs, and add Bugs 4 and 5 to `BUGS.md`.

### Task 4: Agent bugs

Two issues in the "loops forever" genre (the genre techinterview.org's prep page names
directly):

- *"Some ticket questions make the assistant spin until it hits its step limit and answers
  nothing at all."* With the fake model running, try
  `--ask "What's the status of ticket TK-999?"` and read what `stopped` says once it finally
  gives up.
- *"A customer who asked about a ticket AND the refund policy in one message got a crash, not an
  answer."* Try `--ask "Status of TK-101, and what's the refund policy?"` against the same fake.

Write `my_tests/test_task4_ticket_errors.py` and `my_tests/test_task4_parallel_tools.py`, fix the
two bugs, and add Bugs 6 and 7 to `BUGS.md`. For the second one: a provider refuses a request
with a 400 when an earlier assistant turn's tool call was never answered -- the course's fake
model does the exact same check a real API does, so you'll see the same failure either way.

### Task 5: Production bugs

- *"After a brief outage, things got worse before they got better -- a bad request kept getting
  retried instead of failing fast with a clear error."*
- *"Right after we switched models, a question that should have gotten the new model's answer
  instead got back whatever the old model had said before the switch."* With the fake model
  running, try `--ask "How do I reset my password?" --model model-a --model model-b` and read
  whether the second line actually says it called the model.

Write `my_tests/test_task5_retry.py` and `my_tests/test_task5_cache.py`, fix the two bugs, and
add Bugs 8 and 9 to `BUGS.md`.

### Task 6: Run it on a real model

This is the last required task. With every bug fixed, `live.py` runs the agent on three real
questions, one of them the ticket question that used to loop (Task 4).

**Try it on the fake model first.** With the fake model running (the project intro already had
you copy this module's `.env`; start the fake itself now if it isn't still running from an
earlier task: `uv run course fake-llm interview-debugging`):

```bash
uv run python work/interview-debugging/live.py
```

You should see three short exchanges, none of them hitting the step limit. If the ticket
question still loops, or the third question crashes, a bug from Tasks 1-5 isn't fully fixed yet.

**Then, in the course folder's `.env`** (next to `curriculum.toml`, not the one in
`work/interview-debugging/`), put a real provider's key, the same way earlier LLM modules did --
Gemini's free tier, an OpenRouter free model, or Ollama. Then:

```bash
uv run course live interview-debugging
```

This writes `work/interview-debugging/run.jsonl` (the transcript) and
`work/interview-debugging/live_run.json` (the record). Commit both, after checking `.env` isn't
in `git status`:

```bash
git add work/interview-debugging/run.jsonl work/interview-debugging/live_run.json
git commit -m "interview-debugging: run it on a real model"
git push
```

Task 6 passes once both files are committed, come from the same real-model run, have at least 3
successful calls, and show all three questions finishing without hitting the step limit.

## What you built

A nine-bug helpdesk, read cold and fixed the way a real debugging round expects: reproduce, one
hypothesis at a time, a regression test that actually proves the fix, and a write-up that says
how production would have caught it. You practised telling a crash apart from a silent quality
loss, and you watched a real model run cleanly through a question that used to loop.

**Something to think about:** every regression test here only proves the bug you already found.
What's your honest answer to "how do I know there isn't a tenth bug I never noticed, because
nothing I wrote happens to exercise it"?
