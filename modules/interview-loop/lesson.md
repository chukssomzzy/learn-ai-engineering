# How AI-engineer interviews work, and your portfolio

You've built three capstones. That's the hard part. The part nobody taught you is how to get
hired on the strength of them: what an AI-engineer interview loop actually asks, how to read a
posting against your own work, and how to talk about what you built in two minutes instead of
twenty.

This module is the first of five, plus a capstone, that rehearse one round each: this one is the
screen and your portfolio; the others cover the knowledge round, coding, debugging, system
design, and a full mock interview loop with a real model as the interviewer. **No course can
promise you pass every interview.** Loops differ by company, level and interviewer, and some
rounds this track can't rehearse well (see *What this track can't do for you*, below). What it
does promise: if you finish it, you'll have practised every round the evidence says these loops
run, with a portfolio and stories ready, and you'll know which of your own areas are weak.

## The loop

The rounds below come from reading real job postings and hiring pages in December 2026 (Ashby
and Greenhouse's public APIs, 38 "AI engineer" postings from 18 companies -- 10 of the 38 were
hand-read to confirm the top topics, and only a few state a process) and from prep sites'
candidate reports, which are weaker evidence: directional, not verified.

| Round | What it tests | Rehearsed in |
|---|---|---|
| **Recruiter / hiring-manager screen** | Fit, motivation, can you explain your work briefly | This module |
| **Technical / conceptual screen** ("LLM and RAG depth") | Retrieval, prompting, evals, agents, cost and latency, explained with trade-offs | `interview-knowledge` |
| **Practical coding** (live, 45-60 min) | Realistic, multi-part problems, not puzzles | `interview-coding` |
| **Debugging an unfamiliar codebase** | Reading code fast, hypotheses, regression tests | `interview-debugging` |
| **System design** (applied, AI) | Requirements, estimates, architecture, failure modes, cost | `interview-design` |
| **Project deep dive** / "show something you built" | Owning your decisions and numbers | This module, and the capstone |
| **Behavioural / values** | STAR stories, judgement | This module, and the capstone |

Databricks' postings state a process like "Recruiter Screen → Hiring Manager Screen → …",
naming several more rounds before an offer. Linear's hiring page describes an early
conversation, then team interviews covering coding, architecture and design decisions, then a
paid work trial. Reported typical shapes run 4-5 rounds after a screen (prep-site reports, not
company statements), with take-homes from a couple of hours to several days. This course doesn't
rehearse a new take-home: **your three capstones already are take-home-grade work.** This module
teaches you to present and defend them, the way a real interviewer would ask you to.

**Ask the recruiter what the loop actually looks like.** A posting rarely says. Before a screen,
it's fair game to ask: how many rounds, and what each one covers; whether an AI assistant is
allowed, and in which rounds; and, if there's a take-home, roughly how long it should take.
Getting this in writing (an email, a message) also means you have it to point back to later.

**AI-allowed vs AI-banned rounds, and the rule.** Companies disagree, in public, about whether you
may use an AI assistant live. Anthropic's own hiring guidance says no AI in live interviews or
take-homes unless you're told otherwise; Canva's engineering blog says yes, and grades you on
finding and fixing an assistant's mistakes; a 404 Media report (not confirmed by the company)
describes Meta trialling a round with an AI chat panel open. The rule that survives all three:
**ask the recruiter what's allowed for this round, before the round, then follow it exactly.**
Don't assume either way.

## Reading a posting

A posting is a checklist in disguise. Before any interview, map each requirement in it to
something you already built, and where an interviewer could check it. "Experience with RAG
systems" isn't evidence; "`work/llm-capstone/pipeline.py`'s `retrieve()` function, with recall@5
you measured" is. Job titles and requirement lists vary by company, but four kinds of requirement
come up again and again in 2026 AI-engineer postings, most to least common: agents and tool use,
evals, system design and architecture, and Python. Guardrails, RAG, fine-tuning and observability
follow. Take the ranking as a rough guide, not a precise count: these are raw keyword hits, not a
careful reading of every posting, so the middle of the list is approximate, and "system design"
is inflated by postings for "architect" titles rather than "engineer" ones. A posting that leans
heavily on "customer," "ambiguous requirements" or "forward deployed" is hiring for a different
shape of role (turning a vague problem into a buildable system); map it the same way, and be
honest in your head about the gaps.

## The portfolio

Your repo is public. That's not an accident: a public portfolio **is** the point, and Task 2 asks
you to write the two-minute tour of it an interviewer would actually read. For each of your three
capstones (Git, Python, LLM), write five things, in order: the **problem** it solved, **what you
built**, **a number you measured**, **a trade-off** you made and why, and **what you'd do next**.
A reader should understand what you built from this alone, in under two minutes, without opening
your code -- though every claim should be checkable if they do.

**What's public.** Your repo, including this module's files, is visible to anyone: a posting you
pasted, your stories, a mock-interview transcript, a scored report. That's by design -- stories
and a portfolio are meant to be read -- but it means your own typed words sit in a public
history. If you'd rather not commit your actual interview answers verbatim, `interviewer.py`
takes `--redact` (or `INTERVIEW_REDACT=1` in your `.env`): it keeps only each answer's word count
in the transcript, never the words. That only covers your own side, though: the **interviewer's**
turns are always committed verbatim, in full, and previewed in `live_run.json` too -- so if the
model's next question, or its feedback, quotes your answer back to you (it often will, since
that's what makes a question sound specific), those words end up in the public history anyway,
redacted or not.

### Your template for `portfolio.md`

Copy this into `work/interview-loop/portfolio.md` and fill it in, one section per capstone, in
this order. Keep the five bold labels exactly as they are (the check looks for them), and keep
each section under 150 words -- an interviewer reads this in two minutes, not twenty.

```markdown
## Git capstone

**Problem:** ...
**What I built:** ...
**A number I measured:** ...
**Trade-off:** ...
**What I'd do next:** ...

## Python capstone

**Problem:** ...
**What I built:** ...
**A number I measured:** ...
**Trade-off:** ...
**What I'd do next:** ...

## LLM capstone

**Problem:** ...
**What I built:** ...
**A number I measured:** ...
**Trade-off:** ...
**What I'd do next:** ...
```

The **LLM capstone** section must quote a real number from your own committed
`work/llm-capstone/baseline.json` (the eval gate's scores) -- written as the plain decimal
(`0.82`) or as a percentage (`82%`), either is fine, **except a perfect score**: write `1.0` as
`100%`, since the bare decimal `1.0` reads too much like a version number (`v1.0.0`) to count on
its own. If you skipped that capstone and have no
`baseline.json`, point at a public URL or another file you've committed instead: the check can't
verify a URL, so it accepts it on trust, but **some number from something you actually
committed** still has to appear somewhere in this file.

Link to the files you mention, written the way GitHub itself resolves a link from
`work/interview-loop/portfolio.md`: relative to that file's own folder
(`[pipeline.py](../llm-capstone/pipeline.py)`), or from the repo's root with a leading `/`
(`[pipeline.py](/work/llm-capstone/pipeline.py)`). Check every link actually resolves -- click it
on GitHub -- before you commit: a broken link is worse than no link.

**If you didn't build the Git or Python capstone,** say so, honestly, in that section: a
**Problem** of "I skipped this capstone," a **What I built** of what you did with the time
instead, and the rest filled in the same way. The check only wants five real sentences, not a
cover story.

## Stories

Every loop asks behavioural questions, and most screens open with "tell me about something
you built." Two shapes cover almost everything you'll be asked:

- **STAR** (Situation, Task, Action, Result): a short story about one thing you did, usually
  about a conflict, a mistake, or a deadline.
- **The project deep dive**: one real decision in your own code, defended with a number.
  Decision, alternative you didn't take, the number that mattered, and what you'd change.

**The "I, not we" rule.** "We shipped it" tells an interviewer nothing about you. Even inside a
team, say what *you* decided, did, and noticed: "I resolved the conflict by reading both commits'
messages first" beats "we resolved the conflict." It's your interview, not your team's.

### Your template for `stories.md`

Copy this into `work/interview-loop/stories.md`. Keep the headings exactly as they are. Each
story (all four of its parts added together) should fit in 250 words -- about what you'd say out
loud in a minute.

```markdown
## Story 1

### Situation
...

### Task
...

### Action
...

### Result
...

## Story 2

### Situation
...

### Task
...

### Action
...

### Result
...

## Deep dive

### Decision
...

### Alternative
...

### Number
...

### What I'd change
...
```

In each STAR story's **Action**, say "I" at least as often as "we" (count them: if "we" wins, go
back and rewrite). The **Deep dive** has to name a real file from your own committed repo, in
backticks, like `` `work/llm-capstone/pipeline.py` `` -- so an interviewer really could open the
exact code you're describing.

## The 60-second introduction

Every screen opens with some version of "tell me about yourself." Interviewers judge it on
whether it's specific (a decision, an alternative, a number) rather than a list of tools, and
whether it stops once it's answered the question. 120 to 170 words is about 60 seconds spoken at
a normal pace: time yourself reading it out loud, and cut until it fits.

### Your template for `pitch.md`

```markdown
Hi, I'm ... [who you are]. Over the last year I built three capstones: ... [one line each].
The part I'm proudest of is my LLM capstone: ... [a decision and a number].
I'm looking for ... [the kind of role and work you want next].
```

Name your LLM capstone and at least one number you measured. Read it out loud before you commit
it: if you run out of breath, it's too long.

## What this track can't do for you

Be honest with yourself about the gap between rehearsal and the real thing:

- **No course can promise you pass.** Loops differ by company, level and interviewer.
- **Real timing and proctoring.** An offline check can't see whether you used notes, an
  assistant, or how long you actually took. Later modules give you an honest timebox and a
  self-run timer, never graded; use them for real, since nobody else will check.
- **LeetCode-hard algorithm rounds.** Some loops still run them. This track's coding katas are
  practical (retries, rate limiters, stream parsers), not algorithmic puzzles: if a company's loop
  leans on algorithms, practise those separately.
- **TypeScript, frontend work, and large-scale distributed-systems design.** Out of scope: this
  course is Python and AI-application architecture, end to end.
- **Live voice and whiteboards.** The live runs here are typed, not spoken. Rehearse your typed
  answers out loud anyway -- saying it is a different skill from writing it.
- **AI-assisted coding environments.** Some loops now run the coding or debugging round in
  CoderPad with AI enabled, or in Cursor, watching how you use the assistant, not just whether
  you reach for one. This track can't reproduce that specific tooling or grade that judgement;
  practise it, live, in whichever tool the company actually uses.
- **The interviewer model's quality.** The later modules' real-model rounds use a free provider
  key or Ollama. A small local model is a weaker interviewer than a real human (or Gemini): take
  its feedback as practice, not as the verdict a real panel would give.

## Your project: your interview kit

A handful of files, in `work/interview-loop/`, building your portfolio for the whole track.
Tasks 1-5 are required; 6 and 7 are optional extensions.

### Task 1: Map a posting

Find a real AI-engineer (or applied-AI) job posting from 2026 -- a job board, a company's careers
page, anywhere real. Paste its requirements (or the whole posting) into
`work/interview-loop/posting.md`.

Then, in `work/interview-loop/map.md`, write a table of at least 8 rows, one per requirement you
can speak to: the requirement, the course module that taught it (its slug, the folder name under
`modules/`, like `llm-rag` or `python-pydantic`, not its title), and a path to your own evidence.

```markdown
| Requirement | Module slug | Evidence path |
|---|---|---|
| Build and ship retrieval-augmented features | `llm-rag` | `work/llm-capstone/pipeline.py` |
| ... | ... | ... |
```

Every module slug must be a real one from `curriculum.toml`. Every evidence path must point at a
file that's already in your **committed** repo (`git show HEAD:<path>` has to find it) -- commit
and push the real work first if you haven't. Write it from the repo's root, the same way as the
table above (`work/llm-capstone/pipeline.py`, not a relative `../` path): that's different from a
*link* in `portfolio.md`, below, which GitHub resolves relative to the file it's written in.
Can't point at a file at all (the work isn't in this repo)? A public `https://` link is fine
instead, on trust.

### Task 2: Portfolio README

Write `work/interview-loop/portfolio.md` from the template in *The portfolio*, above: one section
per capstone (Git, Python, LLM), each with its five parts, under 150 words, with working links,
and the LLM section quoting a real number.

### Task 3: Stories

Write `work/interview-loop/stories.md` from the template in *Stories*, above: two STAR stories
and one project deep dive, under the fixed headings, each story under 250 words, "I" at least as
often as "we" in each Action, and the deep dive naming a real file.

### Task 4: Your introduction

Write `work/interview-loop/pitch.md` from the template in *The 60-second introduction*, above:
120 to 170 words, naming your LLM capstone and at least one number.

### Task 5: Run it on a real model

This is the last required task. So far nothing here has needed a model at all; now a **real**
model plays a recruiter, on your own portfolio, and gives you feedback.

The starter gives you `interviewer.py` (the same helper `interview-knowledge` and
`interview-design` use later). You don't need to change it. In **recruiter** mode it:

- greets you and asks for your 60-second introduction;
- asks two questions about specific decisions or numbers in your `portfolio.md` (it's told not
  to invent anything you didn't write);
- gives you three lines of feedback: one thing that landed, one to tighten, one to prepare.

That's 4 model calls: comfortably inside any free tier's limits.

**Set up this module's `.env`,** the way earlier LLM modules did:

```bash
cp work/interview-loop/.env.example work/interview-loop/.env
```

`interviewer.py` reads this module's `.env` first, then the course folder's (your real
provider, for the step after this one); the first setting it finds wins. Skip this copy and
it falls straight through to the course folder's `.env` -- which, if you've already set up a
real key for an earlier module, means "the fake" would quietly call your real provider instead.

**Try it on the fake model first.** With the fake model running (see earlier modules for how to
start it, or `uv run course fake-llm interview-loop`):

```bash
uv run python work/interview-loop/interviewer.py recruiter \
    --portfolio work/interview-loop/portfolio.md --out work/interview-loop/try.jsonl
```

Answer in the terminal; an empty line ends each answer -- don't paste in text that has a blank
line partway through, or the interviewer will think your answer ended there. This writes
`try.jsonl`, not the file the check reads, so you can run it as many times as you like.

**1. Get a free key.** Pick one provider, the same choice earlier LLM modules used:

- **Google Gemini.** [aistudio.google.com/apikey](https://aistudio.google.com/apikey), sign in,
  **Create API key**. No card needed for the free tier.
- **OpenRouter**, one key for many providers. Sign up at
  [openrouter.ai](https://openrouter.ai), create a key at
  [openrouter.ai/settings/keys](https://openrouter.ai/settings/keys), and pick a model whose name
  ends in `:free`.

**2. Put your key in the course folder's `.env`** (next to `curriculum.toml`, not the one in
`work/interview-loop/`):

```
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
LLM_API_KEY=paste-your-key-here
LLM_MODEL=gemini-3.5-flash-lite
```

**3. Run it**, in the course folder:

```bash
uv run course live interview-loop
```

This runs `interviewer.py recruiter` against your real portfolio, with your real answers typed
in the terminal, and records every call to `work/interview-loop/live_run.json`. Your answers
themselves are written to `work/interview-loop/screen.jsonl` -- the transcript -- which the check
reads alongside the record.

**4. Commit both files it wrote**, after checking `.env` isn't in the list:

```bash
git status
git add work/interview-loop/screen.jsonl work/interview-loop/live_run.json
git commit -m "interview-loop: run it on a real model"
git push
```

Task 5 passes once both files are committed, come from the same real-model run (not the fake),
and have at least 4 successful calls.

<details><summary>No key? Run a model with Ollama</summary>

[Ollama](https://ollama.com/download) runs small open models locally, with no account needed.
Install it, run `ollama pull llama3.2:3b`, then in the course folder's `.env`:

```
LLM_BASE_URL=http://localhost:11434/v1
LLM_API_KEY=ollama
LLM_MODEL=llama3.2:3b
```

Then run `uv run course live interview-loop` as above. A small local model is a weaker
interviewer than a hosted one (see *What this track can't do for you*), but it still satisfies
the task. That's the course's usual rule -- Ollama is one of the accepted live-run fallbacks --
but it has one exception later in this track: the capstone, `interview-capstone`, requires a
hosted key and doesn't accept Ollama, because a full mock loop is the one place this track asks
for a real interviewer's worth of judgement, start to finish.

</details>

### Task 6: Questions you ask them

A screen is a conversation, not an interrogation: the end of it usually asks "do you have any
questions for us?" Write at least 5, in `work/interview-loop/questions.md`, one per line, tagged
with its category:

```markdown
- [team] How is the team structured, and who would I be working with day to day?
- [evals] ...
- [on-call] ...
- [success] ...
```

Cover all four categories: `team`, `evals`, `on-call`, and `success` (how success is measured).

### Task 7: A second posting

Repeat Task 1 for a second posting from a different kind of company -- a forward-deployed or
customer-facing role, or a platform team, not another plain "AI engineer" posting. Paste it into
`work/interview-loop/posting2.md`, and map it the same way, in `work/interview-loop/map2.md`: a
table of at least 5 rows, requirement, module slug, evidence path, same as Task 1's.

Then write `work/interview-loop/gaps.md`: at least 3 lines, each a requirement from this posting
that nothing in the course, or your own work, covers yet -- a `-` or `*` bullet, or just plain
text, one gap per line. Being honest about a gap here is the useful part.

## What you built

You turned three capstones into a portfolio an interviewer can actually read in two minutes: a
posting mapped to your own evidence, a README with real numbers, two stories and a deep dive that
say "I," and an introduction that fits in sixty seconds. Then you ran the whole thing past a real
model playing a recruiter, and it asked you the questions a real one would.

**Something to think about:** the feedback you got back was from one model, on one run, answering
from what you wrote. What would change about your portfolio if the person reading it had never
seen an AI-engineering course before -- would your numbers still mean anything to them?
