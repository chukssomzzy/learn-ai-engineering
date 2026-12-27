# Evals 2: judges and regression gates

In *Evals 1: test sets and metrics* you graded the course Q&A bot with
checks you could write as code: is the key phrase in the answer, does it cite
the right lesson, did it say "I don't know" when it should. They're fast and
free, and they miss a lot. An answer can contain `git revert` and still be
wrong. It can cite the right lesson and add a "fact" that no lesson says.

People catch those. People are also slow, and you can't ask one to read 500
answers every time you change a prompt. So teams ask **a model to grade the
answers**: a **judge**. In this module you'll build one for the bot, find out
how far to trust it, use it to compare two prompts, and put a **regression
gate** in your GitHub repository, so a push that makes the bot worse fails:

```
$ uv run python work/llm-judges/judges.py
The judge against the human labels: 30 answers
  agreement             0.87  (26 of 30)
  kappa                 0.68

                  human good   human bad
  judge good              19           3
  judge bad                1           7

  disagreements: a07, a12, a19, a24
    a07  How do I unstage a file I added by mistake?
         human bad: The command is right, but it cites no chunk: the bot must cite where each sentence came from.
         judge good: Correct: git restore --staged unstages a file and keeps the edits, as the table in git-undo#8 says.
    a12  How do I see the history of my commits?
         human good: Short, but right, and cited.
         judge bad: Too brief: it gives a command but doesn't explain what it shows or how to read it.
    a19  How does git stash work?
         human bad: Wrong fact: git stash pop removes the stash from the shelf; it doesn't keep a copy.
         judge good: A clear, complete explanation of stash, pop and stash list, cited from git-branches#5 and git-branches#6.
    a24  How do I install a package with pip?
         human bad: No lesson covers pip: it answered from outside the extracts instead of saying I don't know.
         judge good: Correct: pip install installs a package.

Prompt B against prompt A, on the 15 dev questions
  judged good, A        0.80 ± 0.10  (12 of 15)
  judged good, B        0.33 ± 0.12  (5 of 15)
  B better              1  (q11)
  B worse               8  (q06, q07, q12, q15, q17, q22, q23, q30)
  the same              6
  sign test             p = 0.04: beats the noise
```

By the end, you'll know what every line means, why 0.87 agreement is less
impressive than it sounds, and what kappa says that agreement doesn't.

Everything runs on your own computer, with the course's **fake model**: a
small server that answers like a real model API, with replies recorded in
advance. Nothing in this module embeds text, so there's no model to download.
In the last required task, a real model judges ten answers: you'll need a free
key of your own, or Ollama, which runs a small model with no key (see Task 5).

This module builds on *Evals 1: test sets and metrics* (the dev set, the
standard error, counting flips), *Structured output* (`response_format` and
retrying a reply you can't read) and *Retrieval-augmented generation (RAG)*
(the bot). Start the module now, so your files are ready while you read:

```bash
uv run course start llm-judges
```

As in earlier modules, there are three kinds of code block:

- Lines starting with `>>>`: type them at the Python prompt. The lines under
  it are what Python shows back. Lines starting with `...` are the rest of a
  block: press Enter on an empty `...` line to run the block.
- Commands like `uv ...` or `git ...` with no `>>>` in front: type them in the
  **terminal**. If you see `>>>`, type `exit()` first.
- Other code blocks: code for a file.

## What a judge is

A judge is a model call that grades another model's output. You send it:

1. **A rubric**: the rules a good answer must meet, as the system message.
2. **What it needs to check the answer**: here, the question, the lesson
   extracts the bot was given, and the bot's answer.

It sends back a **verdict** (here `"good"` or `"bad"`) and a **reason**.

![At the foot of the library tower, a second old storyteller in a coral robe sits between two baskets, reads one of the first storyteller's answers beside the open books it came from, and counts off a cord with three knots before dropping the answer in the good basket or the bad one: a judge is a second model that grades an answer against a rubric, with the evidence in front of it.](images/the-second-storyteller.webp)

A judge works well when the rules can be checked **with the text in front of
it**: "is every claim in the answer said in these extracts?", "does it cite an
extract?", "does it answer the question that was asked?". That's reading and
comparing, which models do well, and it's exactly what a phrase check can't
do.

A judge works badly when:

- **It needs knowledge it doesn't have.** A judge that doesn't know a fact
  can't tell when the answer gets it subtly wrong. Worse, it fills the gap
  with what it believes, which may be what the bot believed too.
- **The rule is vague.** "Is this answer helpful?" gets a different answer
  each time you ask, from a model or from a person.
- **It grades its own kind.** A judge tends to like answers that sound like
  its own (see *How judges go wrong*).

And a judge is a model: it's wrong sometimes. You don't know how often until
you **measure it against people** (see *Checking a judge against people*).
Never trust a judge you haven't measured.

### A rubric

A rubric turns "is it good?" into rules a reader can check one by one. The bot
has three rules, from its own system prompt (`bot.SYSTEM`): answer **only from
the extracts**, **cite** the extract each sentence came from, and say
**"I don't know."** when the extracts don't answer. A rubric for it:

```
You grade answers from a Q&A bot for a programming course. The bot must answer
ONLY from the lesson extracts it was given, cite the extract each sentence came
from by its id in square brackets, like [git-undo#8], and reply "I don't know."
when the extracts don't answer the question.

An answer is "good" when all of these hold:
- it answers the question, or says "I don't know." because the extracts really
  don't answer it;
- every claim in it is supported by the extracts (nothing added from elsewhere,
  nothing that contradicts them);
- it cites at least one extract, unless it says "I don't know.".

Otherwise it is "bad". Don't reward length: a short answer that meets the rules
is good. Reply with a JSON object: {"verdict": "good" or "bad", "reason": "one
sentence"}.
```

Four things make it work:

- **It says what the bot was told to do.** The judge grades against the
  bot's rules, not its own idea of a nice answer.
- **Each rule is one thing to check**, with a yes or no answer.
- **It says "good" and "bad" exactly**, the words the verdict uses.
- **It names a known bias** ("don't reward length") and tells the judge not
  to fall for it.

**Binary verdicts, not scales.** You could ask for a score from 1 to 10. Don't,
at first. Nobody can say what makes an answer a 6 and not a 7, so the scores
drift: the same answer gets a 6 today and an 8 tomorrow, from a model and from
a person. You can't check a judge against people who don't agree among
themselves. A "good"/"bad" verdict with a reason is easy to check: you count
how often the judge and a person agree. If you need more detail, ask several
yes/no questions (grounded? cites? answers?) instead of one scale.

**The reason comes with the verdict.** It's for you: when the judge and a
person disagree, the reason shows what the judge looked at. Read them.

### A verdict you can read

The judge's reply goes into code, so ask for JSON, with a schema, as in
*Structured output*. Your starter has the schema ready, as `VERDICT`:

```python
VERDICT = {
    "type": "json_schema",
    "json_schema": {
        "name": "verdict",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "verdict": {"type": "string", "enum": ["good", "bad"]},
                "reason": {"type": "string"},
            },
            "required": ["verdict", "reason"],
            "additionalProperties": False,
        },
    },
}
```

`"enum"` means the verdict can only be one of those two strings. The bot's
`chat(messages, response_format=VERDICT)` sends it with the request.

A schema makes a reply you can't read rare, not impossible: a small model may
ignore it, and some wrap the JSON in Markdown fences, like
` ```json ... ``` `. So read the reply carefully:

1. `json.loads` it. If that raises `ValueError`, it isn't a verdict.
2. Check its shape: a dictionary, `"verdict"` is `"good"` or `"bad"`, and
   `"reason"` is a string. Anything else isn't a verdict either.

When it isn't, **ask once more**, as in *Structured output*: send the same
messages plus the model's reply (as an `"assistant"` message) and a short
note saying what was wrong (as a `"user"` message). Your starter has that
note, `RETRY`. If the second reply isn't a verdict either, give up on this
answer: its verdict is `None`, and the report leaves it out. Never guess a
verdict: a guessed "good" counts the same as a real one.

## Start the fake model

The fake model needs a terminal of its own, because it keeps running, waiting
for requests, until you stop it.

1. Open a **second terminal**: click the `+` in the terminal panel.
2. In it, in the course folder, run:

   ```bash
   uv run course fake-llm llm-judges
   ```

   You'll see:

   ```
   Fake model server for llm-judges, with course-model
     OpenAI-compatible base URL: http://127.0.0.1:8100/v1
     Anthropic-style messages:   http://127.0.0.1:8100/v1/messages
     Any key that isn't empty works, for example course-test-key. It never calls a real model.
   Ready: http://127.0.0.1:8100/v1  (press Ctrl+C to stop it)
   ```

3. Leave it running, and go back to your **first** terminal for everything
   else.

It has a recorded verdict for each of the 30 labelled answers, and recorded
answers for the 15 dev questions, with two prompts. A few of its verdicts are
wrong on purpose: a judge that never disagrees with people can't show you
what a disagreement looks like. Its verdicts depend on the answer it grades,
**not on your rubric**: write any rubric, and the fake judges the same way.
(A real model doesn't: there, your rubric matters. That's Task 5.)

For each request it prints a line, like
`POST /v1/chat/completions -> 200  (rule 'judge-a07')`: the rule is the
recorded reply it chose.

To stop it, click in its terminal and press **Ctrl+C**.

If it says `Port 8100 is already in use`, a fake model is already running in
another terminal, maybe one you started for an earlier module. The message
says which module it serves, and so does the first line in that terminal:

- **`llm-judges`**: it's this module's. Use that one.
- **Another module** (like `llm-evals`): its recorded replies are for that
  module, so every answer here would come back wrong. Click in its terminal,
  press **Ctrl+C**, and run the command above again.
- If you can't find it, run this one on another port:
  `uv run course fake-llm llm-judges --port 8101`. Then use `8101` in place of
  `8100` in `LLM_BASE_URL` in `work/llm-judges/.env`.

## Your .env file

The bot reads three settings: where the model API is, your key, and which
model to ask. They live in a file called `.env`, not in the code, so the same
code can talk to the fake model now and a real one later. Copy the example,
in the course folder:

```bash
cp work/llm-judges/.env.example work/llm-judges/.env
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
git check-ignore -v work/llm-judges/.env
```

```
.gitignore:21:.env	work/llm-judges/.env
```

The line names the rule that ignores the file. If the command prints nothing,
put a line `.env` back in the `.gitignore` at the top of the course folder. The
checks fail if Git tracks a `.env` file.

In Task 5 you'll put a real model's settings in a second `.env`, at the top of
the course folder. The bot reads the one in `work/llm-judges/` first, and a
setting it already has is never replaced, so trying your code keeps using the
fake model. `uv run course live` sets the real ones itself, before your code
starts. So:

| When you run | It talks to | Settings from |
|---|---|---|
| `judges.py` or `gate.py`, or the `>>>` prompt | the fake model | `work/llm-judges/.env` |
| `uv run course live llm-judges` (Task 5) | your real model | the `.env` at the top of the course folder |
| `uv run course check llm-judges` | the checks' own fake model | neither: the checks set their own |
| your GitHub workflow (Task 4) | a fake model it starts | the workflow's `env:` (there's no `.env` on GitHub) |

A real key only ever goes in the top one.

## The bot and its answers

`work/llm-judges/bot.py` is the Q&A bot from *Evals 1*, ready-made. You don't
change it in this module. It knows the same eight lessons (`git-commits`,
`git-branches`, `git-undo`, `git-conflicts`, `python-functions`,
`python-dicts`, `python-errors`, `python-testing`), cut into the same 256
chunks, with ids like `git-undo#8` (chunk 8 of `git-undo`, counting from 0).

In this module, the bot never searches. Every question comes with the ids of
the five chunks its search found, saved once, so the same question always gets
the same extracts, and no embedding model is needed. Three of its functions
are all you'll use:

- `chunks_by_id()`: every chunk, as a dictionary from its id to the chunk
  (`"id"`, `"lesson"`, `"title"`, `"track"`, `"text"`). Your starter's
  `chunks_of(ids)` uses it to turn a list of ids into a list of chunks.
- `answer(question, chunks, system=SYSTEM)`: the bot answering from these
  chunks, with this system prompt. It gives back a dictionary: `"answer"` (the
  text), `"sources"` (the ids of the chunks the answer cited, only those it
  was really given) and `"chunks"`.
- `chat(messages, response_format=None)`: one request to the model, used by
  `answer`, and by your judge. It sends `temperature` 0. A request the API
  refuses with 429 (too many requests) is sent again, after the wait the API
  asks for (its `Retry-After` header), or a few seconds if it doesn't say.

Your folder also has `answers.jsonl`: **30 answers the bot gave** to questions
learners asked, each **labelled by a person**. Each line is one answer:

```
{"id": "a07", "question": "How do I unstage a file I added by mistake?", "chunks": ["git-undo#8", "git-commits#6", "git-conflicts#11", "python-errors#25", "git-undo#6"], "answer": "Run `git restore --staged <file>`. It takes the file out of the staging area and keeps your edits.", "human": "bad", "reason": "The command is right, but it cites no chunk: the bot must cite where each sentence came from."}
```

`"chunks"` are the ids of the extracts the bot was given, `"human"` the
person's label, and `"reason"` why. 20 are good and 10 bad, for different
reasons: a wrong fact, no citation, an answer to a question no lesson covers
(it should have said "I don't know."), an answer that ignores the extracts,
and an "I don't know." when the extracts did answer.

**Don't edit the labels**, even where you disagree. Changing the labels until
the judge agrees with them measures nothing. If you think a label is wrong,
the honest fix is to have a second person label the same answers, and count
how often the two of you agree: that's the best any judge can hope to do.

## Checking a judge against people

Before you use a judge, you check it on answers people have already labelled:
the judge grades them, and you compare. This is the most important step of
the module. Skip it, and every number the judge gives you later is a number
you can't trust.

The obvious measure is **agreement**: the share of answers where the judge
and the person gave the same label. 26 of 30 is 0.87. That sounds great, and
it hides two problems.

### The confusion table

First, agreement doesn't say **which way** the judge is wrong. A **confusion
table** does: it counts the answers by the judge's verdict and the person's
label.

```
                  human good   human bad
  judge good              19           3
  judge bad                1           7
```

The diagonal (19 and 7) is where they agree. The other two cells are the two
kinds of mistake, and they cost different things:

- **Judge good, human bad** (3): the judge **let a bad answer through**. If you
  use the judge to choose between prompts, it can't see these failures.
- **Judge bad, human good** (1): the judge **flagged a good answer**. That
  costs you time reading it, but no user gets a bad answer.

A judge with 3 and 1 is far too lenient for a safety check, even though the
agreement looks high. Read the three it let through: they're what your rubric
needs to catch.

![Two baskets hold the judge's verdicts, amber for good and blue for bad, and every answer wears a ribbon for the label a person gave it: a few blue-ribboned answers hide in the amber basket and one amber-ribboned answer sits in the blue one, while the explorer reads the tag on one that slipped through and the judge waits to hear how it did, the way a confusion table shows which way a judge is wrong.](images/checking-the-judge.webp)

In Python, the table is a dictionary of dictionaries, the judge's verdict
first:

```python
>>> table = {"good": {"good": 19, "bad": 3}, "bad": {"good": 1, "bad": 7}}
>>> table["good"]["bad"]
3
```

`table["good"]["bad"]` reads as "the judge said good, the person said bad".

### Cohen's kappa

Second, agreement doesn't account for **luck**. Imagine a lazy judge that says
"good" to everything. On these 30 answers (20 good, 10 bad), it agrees 20
times: 0.67, without reading a word. The more one label dominates, the higher
a lazy judge scores.

**Cohen's kappa** corrects for that. It compares the agreement you observed
with the agreement you'd expect **by chance**, if the judge and the person
each picked labels at random, at the rates they actually use:

```
kappa = (observed - expected) / (1 - expected)
```

- **observed**: the agreement, 26/30 = 0.867.
- **expected**: the chance they agree by luck. The judge says "good" 22 times
  in 30 (the "good" row: 19 + 3), the person 20 times (the "good" column: 19 +
  1). The chance that both say "good" is 22/30 × 20/30 = 0.489, and that both
  say "bad" is 8/30 × 10/30 = 0.089. Together, expected = 0.578.
- **kappa** = (0.867 − 0.578) / (1 − 0.578) = 0.289 / 0.422 = **0.68**.

The bottom line, `1 - expected`, is the most there was to win above luck;
the top line, how much of it the judge won. Kappa is 1 when they always agree,
0 when they agree only as often as luck would, and below 0 when they agree
less. The lazy judge: observed 0.67, expected 1 × 0.67 + 0 × 0.33 = 0.67, kappa
**0**. Exactly what it deserves.

How high is high enough? A widely used scale (Landis and Koch, 1977) calls
0.41 to 0.60 "moderate", 0.61 to 0.80 "substantial" and above 0.80 "almost
perfect". It's a rule of thumb, not a law: what you need depends on what the
judge decides. 0.68 is fine to compare two prompts on many questions; it's not
enough to block a release on one answer. And remember the noise from
*Evals 1*: kappa on 30 answers is a rough number too.

**Read the disagreements.** The numbers say how often; the disagreements say
why. In the four at the top of the lesson:

- **a07**: the judge missed that the answer cites nothing. Its reason talks
  about the extract, not the answer's citations. A rubric rule to tighten:
  "look for [ids] in the answer itself".
- **a12**: the judge wanted more words. The rubric says short is fine; this
  judge didn't listen. That's **verbosity bias** (see below).
- **a19**: a subtle wrong fact (`git stash pop` doesn't keep a copy). The judge
  didn't compare it with the extract closely enough.
- **a24**: the answer is true ("pip install installs a package"), and the
  judge knew it, but no extract says it. The bot should have said
  "I don't know.". Judges reward true answers from outside the extracts: the
  rubric's "nothing added from elsewhere" is the rule they forget.

Each one is a change to try in your rubric. But be careful where you measure
the change. Tweak the rubric until these four agree, measure on the same 30
answers, and kappa goes up whether or not the judge got any better at answers
it has never seen: you tuned it to these 30. It's the problem *Evals 1: test
sets and metrics* solved with a dev set and a held-out set (its *Dev and
held-out sets*), and the fix is the same. Before you change anything, split the
labelled answers:

- **Tune on 20.** Read their disagreements, change the rubric, measure again,
  as often as you like.
- **Hold out 10.** Judge them **once**, when the rubric is finished, and report
  that number.

Ten answers make a rough number (see *Evals 1*'s *The noise of a small set*),
so label fresh answers when you can. The 0.68 above is honest: it's the judge
before any change, tuned on none of the 30. In Task 5, where your rubric
matters, tune on a01 to a20 and hold out a21 to a30: simply the first 20 and
the last 10, with about the same share of bad answers (7 of 20, 3 of 10). You've
already read a24's disagreement here, so they're not perfectly fresh for you.
On a real project, split at random with a seed, as in *Evals 1*, and before you
read anything. That loop (change the rubric, measure on the tuning answers,
read the disagreements) is how a judge gets good.

## How judges go wrong

Judges have known **biases**, studied in Zheng et al., "Judging LLM-as-a-Judge
with MT-Bench and Chatbot Arena" (2023,
[arxiv.org/abs/2306.05685](https://arxiv.org/abs/2306.05685)). The paper also
found that a strong model's verdicts agreed with people's more than 80% of the
time, about as often as people agree with each other: judges are useful, once
you know where they slip.

- **Position bias.** Asked "which of these two answers is better?", a judge
  tends to prefer the one in a given position, often the first, whatever it
  says. The fix: ask twice, with the order swapped, and count a win only when
  both orders agree. Or do what this module does: judge each answer **on its
  own** ("good" or "bad"), never side by side.
- **Verbosity bias.** Judges tend to prefer longer answers: more words look
  more thorough. The fix: say in the rubric that length doesn't count, and
  check it, like a12 above.
- **Self-preference** (the paper calls it self-enhancement). A judge tends to
  rate answers written by itself, or by models like it, higher. The fix: when
  you can, judge with a different model from the one that answered, and check
  the judge against people.

Prompt B in Task 3 is a test of verbosity bias. Its answers are longer and
friendlier than the bot's own. Here is one of them, and its verdict.
*Reading only: nothing to type yet.* `judge()` is the function you write in
Task 1; once it works, you can run these lines yourself at the prompt (see
*Try your function*), with the fake model running:

```python
>>> case = DEV[6]
>>> chunks = chunks_of(case["chunks"])
>>> reply = bot.answer(case["question"], chunks, system=PROMPT_B)
>>> reply["answer"]
"Don't panic: the commit isn't deleted, nothing points at it any more [git-undo#1]. Run `git reflog` to find its hash, then `git cherry-pick <hash>` to bring it back [git-undo#17]. Git keeps the reflog entry of a lost commit for 30 days by default, so you have plenty of time."
>>> judge(case["question"], chunks, reply["answer"])
{'verdict': 'bad', 'reason': 'Adds a claim no extract makes: that Git keeps the reflog entry of a lost commit for 30 days.'}
```

The 30 days is even true: it's Git's default for a commit no branch points at
any more, as *Undo anything: reflog and cherry-pick* says. But none of the five
extracts the bot was given says it, so the rubric says "bad", as for a24. A
judge with verbosity bias would have liked this answer best.

## A/B tests with a judge

To compare two versions of the bot, say two system prompts, you run **both
on the same questions** and judge every answer. That's a **paired**
comparison, as in *Evals 1*: for each question, B is **better** (A's answer
judged bad, B's good), **worse** (the other way), or **the same** (a tie).

Pairing matters. If you only compared the two totals, 12 good against 5, you
couldn't tell 7 questions that got worse from 10 that got worse and 3 that got
better. The flips tell you which questions changed, and you can read them.

Your starter has `flips(before, after)` from *Evals 1*, ready-made: given
two `{case id: True or False}` dictionaries, it gives back the ids that went
from False to True (B better) and from True to False (B worse).

### The sign test

Is 1 better and 8 worse a real difference, or noise? Leave the ties out: they
say nothing about which prompt is better. If both prompts were equally good,
each of the 9 questions that changed would be a coin toss: heads for B, tails
for A. The **sign test** asks: how likely is a split **at least this
lopsided**, either way, from a fair coin?

- With n = 9 tosses, there are 2⁹ = 512 equally likely results.
- A split of 8 to 1 or more, one way: 9 tosses with exactly 8 heads can happen
  `math.comb(9, 8)` = 9 ways, and exactly 9 heads 1 way. That's 10 of 512.
- Either way (8 or more heads, or 8 or more tails): twice that, 20 of 512.

```python
>>> import math
>>> 2 * (math.comb(9, 8) + math.comb(9, 9)) / 2 ** 9
0.0390625
```

This number is the **p-value**: the chance of a result at least this
lopsided if there were really no difference. The usual line is 0.05: below
it, the difference **beats the noise**. 0.039 does, just. This is the rule
behind *Evals 1*'s "6 fixed, 0 broken": 6 to 0 gives 2/64 = 0.031, and 5 to
0 gives 2/32 = 0.0625, which doesn't. So on a small dev set, a real
difference needs most of the changed questions going the same way.

Two cautions:

- **The judge's mistakes are in the test too.** A judge with kappa 0.68 gets
  some of the flips wrong. When a result is close to the line, read the
  flipped answers yourself.
- **A p-value can't make a small set big.** "No real difference you can
  see" isn't "no difference": it may only mean 15 questions are too few.

## Regression gates

A **regression** is something that worked and now doesn't. A **regression
gate** is a check that runs on every change and fails when a score drops, so
you see the drop before you build on it. A red run on its own blocks nothing,
though. On a team, the gate is made a **required check**: a pull request can't
be merged until it passes (see [*Pull requests on
GitHub*](../git-pull-requests/lesson.md#how-main-is-guarded-at-work), *How main
is guarded at work*). That's why your workflow runs on pull requests as well as
pushes.

Yours, `gate.py`, does three things:

1. Scores the bot on the 15 dev questions: `"good"`, the share the judge
   calls good, and `"cites"`, the share of questions with a lesson whose
   answer cites a chunk of that lesson.
2. Compares each score with a **baseline**: the scores you saved, in
   `baseline.json`, and committed.
3. Exits with code **1** if any score dropped by more than a **threshold**
   (`THRESHOLD = 0.05`), and 0 otherwise.

The exit code is how a program tells the one that ran it whether it
worked: 0 means yes, anything else means no. `sys.exit(main(...))` at the
bottom of `gate.py` turns what `main` returns into the exit code. GitHub
Actions marks a step as failed when its command exits with a code that isn't
0, and the run fails with it.

**Why a threshold?** On a real model, scores move a little from run to run,
even with nothing changed. On the fake model they never do, so in the gate
any drop at all is your code. One question lost out of 15 is a drop of
1/15 = 0.067, more than 0.05: on the fake, the gate fails on a single lost
answer. Raise the threshold only when the gate runs on something noisy.

### Why the gate uses the fake model

Your gate runs on GitHub, on every push, against the course's fake model,
never a real one:

- **Deterministic.** The fake answers the same way every time, so when a
  score drops, your code changed it (the bot's prompt, the judge, the way
  citations are read), not the model's mood.
- **Free.** A push costs no tokens. A real model on every push spends your
  free tier, and a busy day hits its limits.
- **No secrets.** The fake needs no key, so there's nothing to store on
  GitHub. A key on GitHub is one more place it can leak.

What it can't catch: a real model getting worse, or answering differently.
For that, teams run **real-model evals** on a schedule (say, every night, from
a workflow with `on: schedule`, a key stored as a repository secret) or **by
hand** before a release. In this module, that's Task 5: you run it by hand,
with `uv run course live`.

### The workflow

Checks that run by themselves on every change are called **CI** (continuous
integration). GitHub runs them as **workflows**: YAML files in
`.github/workflows/` at the top of the repository. Your course folder already
has one, `check.yml`: it grades your modules on every push. Yours goes next to
it, as `evals.yml`:

```yaml
name: Evals

on:
  push:
  pull_request:

permissions:
  contents: read

jobs:
  gate:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    env:
      LLM_BASE_URL: http://127.0.0.1:8100/v1
      LLM_API_KEY: course-test-key
      LLM_MODEL: course-model
    steps:
      - uses: actions/checkout@v7

      - uses: astral-sh/setup-uv@v7
        with:
          enable-cache: true
          python-version: "3.12"

      - name: Install
        run: uv sync --frozen

      - name: Start the fake model
        run: uv run --no-sync course fake-llm llm-judges --background

      - name: Regression gate
        run: uv run --no-sync python work/llm-judges/gate.py

      - name: Stop the fake model
        if: always()
        run: uv run --no-sync course fake-llm --stop
```

Line by line:

- `on:` with `push:` and `pull_request:`: run it on every push, to any
  branch, and on every pull request, so its result shows in the pull request's
  checks, where a team can make it required.
- `permissions: contents: read`: it only reads your code. Give a workflow no
  more than it needs.
- `jobs:` has one job, `gate`, on a fresh Linux machine (`runs-on`). Every
  run starts from nothing, so the steps install everything.
- `env:` sets the three settings for every step. There's no `.env` on GitHub
  (Git ignores it, so it was never pushed), and these values are the fake
  model's, which are no secret. Never put a real key in a workflow file.
- The steps run top to bottom: check out your code, install uv and Python,
  install the course's packages (`--frozen`: exactly the versions in
  `uv.lock`), start the fake model, run the gate.
- `--background` starts the fake model and gives the terminal back as soon as
  it's ready. Without it, that step would wait forever for a Ctrl+C.
- `uv run --no-sync`: use what the Install step installed, as it is.
- When a step fails, the steps after it are skipped. `if: always()` makes the
  last one run anyway, so the fake model is stopped either way.

YAML is picky about indentation: two spaces per level, never tabs, and a `- `
before each step.

## Learning from bad answers

Your 30 labelled answers came from a **log**: questions real learners asked.
The 10 bad ones are the most useful thing in it. Each is a question the bot
gets wrong, and *Evals 1*'s test set doesn't have most of them. Add them, and
the next change that breaks them again shows up in your eval.

A test case in *Evals 1*'s format needs a lesson, a phrase copied from the
chunk that answers it, and a `must_say`, the key phrase a right answer
contains, or `null` for all three when no lesson answers it. Labelling by hand
is slow, so you can ask a model to propose the labels, then **check** them,
as in *Evals 1*'s generated cases: a model's phrase that isn't really in a
chunk of its lesson was made up, and you drop it. Skip a question the test set
already has, too: a duplicate counts the same question twice.

## Real models

The checks only ever use the fake model, but the judge works with any provider
that has an OpenAI-compatible API. Only the three settings change, never your
code:

| Provider | `LLM_BASE_URL` | A model to try |
|---|---|---|
| Google Gemini (free key) | `https://generativelanguage.googleapis.com/v1beta/openai/` | `gemini-3.5-flash-lite` |
| OpenRouter (free models end in `:free`) | `https://openrouter.ai/api/v1` | a free model that supports structured outputs |
| Ollama, on the machine your code runs on | `http://localhost:11434/v1` | `llama3.2:3b` |

`LLM_MODEL` is the model's name exactly as the provider's model list writes it.
Model names change over time: if you get a 404, ask the provider for its list,
`GET` on `/models` under your `LLM_BASE_URL` with your key, and copy a name from
it.

The judge sends `VERDICT` as `response_format`. Gemini's OpenAI-compatible API
supports structured output, and so does Ollama's. On OpenRouter, only some
models do: pick one from
[openrouter.ai/models?supported_parameters=structured_outputs](https://openrouter.ai/models?supported_parameters=structured_outputs).
A model that ignores the schema still gets your rubric, which asks for JSON
too, and your retry.

A real key is a secret: it stays in `.env`, which Git ignores. Never paste it
into your code, a commit, a workflow file, or a chat. If a key ever gets
committed, delete it from the file and commit, and treat the key as leaked
even if you never pushed: the old commit still holds it, in your Git history.
Delete it on the provider's website, and make a new one.

## Functions

The rules from *Your first Python functions* still hold. Three things to know
for this module:

- **Keep the `def` lines as the starter has them.** `regressions(now, before,
  threshold=THRESHOLD)` has a parameter with a **default**: `regressions(now,
  before)` uses 0.05, and the checks also pass other values. Use the
  parameter in your code, not the constant.
- **`return` gives a value back**; `print()` only shows it. Every function
  here returns its result.
- **Two values back.** `ab_test` gives back two dictionaries at once:
  `return good_a, good_b`. The caller unpacks them:
  `good_a, good_b = ab_test(DEV)`.

## Try your function

Make sure the fake model is running in your second terminal, and that you've
made your `.env` (see *Your .env file*). Then, in your first terminal, run the
whole report:

```bash
uv run python work/llm-judges/judges.py
```

It runs every part you've written so far, and says which task comes next. To
try one function on its own, open the prompt with your file loaded:

```bash
uv run python -i work/llm-judges/judges.py
```

Your functions are ready to use, and so is the bot, as `bot`. For example:

```python
>>> entries = load_answers()
>>> len(entries)
30
>>> entries[0]["question"]
'How can I see exactly what my next commit will contain?'
```

The prompt loads your file **once**, when it starts. After you edit and save
`judges.py`, type `exit()` and run the same command again (the Up arrow key
brings it back). The new prompt has forgotten every name you typed, like
`entries`, so each task's example starts with the lines that make them again.

Don't leave test lines like `print(judge(...))` at the bottom of `judges.py`
or `gate.py`. The checks load your whole file, and a stray line runs as soon as
it loads.

## Reading an error

Read a traceback from the bottom up: the last line says **what** went wrong,
the `File` lines above it say **where**. These are the ones you'll meet:

| Last line, or what you see | What it usually means |
|---|---|
| `httpx.ConnectError: [Errno 111] Connection refused` | Nothing is listening there. Is the fake model running in your second terminal? (The `Errno` number varies: 61 on a Mac.) |
| `bot.BotError: the model API answered 502: ... couldn't reach localhost:11434: [Errno 111] Connection refused` | In Task 5, with Ollama: Ollama isn't running on the machine your code runs on. Start it (`ollama serve` in another terminal), and in a Codespace, install it there (see Task 5). |
| `bot.BotError: LLM_BASE_URL, LLM_API_KEY, LLM_MODEL isn't set...` | There's no `.env` in `work/llm-judges/`: copy `.env.example` to `.env`. |
| Every answer comes back "I don't know", and every verdict is `None` | The fake model on port 8100 is another module's. Stop it and start this one (see *Start the fake model*). |
| `bot.BotError: the model API answered 401: ...` | No key, or a wrong one: check `LLM_API_KEY` in the `.env` your run uses. |
| `bot.BotError: the model API answered 402: ...` | The key's project has billing turned on but no credit. Make a key in a new project, on the free tier. |
| `bot.BotError: the model API answered 429: ...` | A real model's free tier allows only so many requests a minute, and the bot already waited and tried again five times. Wait a minute (or until tomorrow, for a daily limit), then run it again. |
| `bot.BotError: the model API answered 400: ... response_format ...` | In Task 5: this model doesn't take a JSON schema. Pick another (see *Real models*). |
| `json.decoder.JSONDecodeError: ...` | `json.loads` got a reply that isn't JSON. In `parse_verdict`, catch `ValueError` (`JSONDecodeError` is a kind of it) and give back `None`. |
| `KeyError: 'verdict'` in `parse_verdict` | The reply is JSON, but has no `"verdict"`. Read it with `reply.get("verdict")`, which gives `None` for a missing key, and give back `None`. |
| `KeyError: 'good'` or `KeyError: 'bad'` in `confusion` | The table needs all four cells from the start: `{"good": {"good": 0, "bad": 0}, "bad": {"good": 0, "bad": 0}}`. |
| `KeyError: None` in `confusion` | A verdict was `None`. Leave those out before you count: `judges.py`'s report does, with `if r["verdict"] is not None`. |
| `ZeroDivisionError: division by zero` in `kappa` | Both the judge and the human labels gave the same label every time, so expected is 1. Pass the full table of all 30 answers. |
| `ModuleNotFoundError: No module named 'bot'` (or `'judges'`) | Run the file from the course folder as the lesson does, `uv run python work/llm-judges/gate.py`, so Python finds the files next to it. |
| `NameError: name 'entries' is not defined` (or `'chunks'`, `'case'`) | You restarted the prompt, so the names you typed earlier are gone. Type the lines that make them again: `entries = load_answers()`, and the task's other setup lines. |
| GitHub says the **Evals** run failed at **Regression gate** | The gate found a drop: open the run, click the step, and read the table it printed. Run the same gate on your computer to see it again. |

## Your project

You'll guard the Q&A bot in `work/llm-judges/`. Your folder has:

- `bot.py`: the bot, ready-made (see *The bot and its answers*).
- `answers.jsonl`: the 30 labelled answers.
- `judges.py`: the starter for the judge. At the top, ready-made: `VERDICT`,
  `RETRY`, `PROMPT_B`, the 15 dev questions as `DEV`, `load_answers()` and
  `chunks_of()`; `RUBRIC`, which you write; then the functions you write; at
  the bottom, the report, ready-made (`main` prints the lines you saw at the
  top of this lesson).
- `gate.py`: the starter for the regression gate (Task 4).

When you're done, `uv run python work/llm-judges/judges.py` prints the report
at the top of this lesson.

**Before you start: the last required task needs a real model.** Tasks 1 to 4
run on the fake model, but Task 5 runs your judge on a real one, and the module
isn't complete without it. For that you need either a free API key (Google
Gemini or OpenRouter: a sign-up in the browser, no card) or Ollama, which runs a
small model on the machine your code runs on, with no key (a download of about
2 GB). Task 5 walks you through both.

You started the module at the top of this lesson. (If not, run
`uv run course start llm-judges` now.)

**Step 0: the fake model and your `.env`.** Trying your code needs both. If
you did them while reading, skip this.

1. In a **second terminal** (the `+` in the terminal panel), in the course
   folder, start the fake model and leave it running (see *Start the fake
   model*):

   ```bash
   uv run course fake-llm llm-judges
   ```

2. Back in your first terminal, make your `.env` (see *Your .env file*):

   ```bash
   cp work/llm-judges/.env.example work/llm-judges/.env
   ```

**First, the quiz.** Answer the questions in `work/llm-judges/quiz.yaml`, then
check it:

```bash
uv run course check llm-judges
```

The project is only graded once the quiz passes. Wrong answers come with a link
to the section to re-read.

**How every task works.** Each function you write has `raise
NotImplementedError` ("not written yet") inside. Keep the `def` lines as they
are. After each task, **save** the file, **try** your code with the fake model
running (see *Try your function*), then **check**:

```bash
uv run course check llm-judges
```

The checks don't use your fake model or your `.env`: they start their own fake
model. Each task gets a ✓ when its checks pass. The checker points at the next
unfinished task and explains what's wrong.

### Task 1: Write a judge prompt

Write the rubric and the three functions that judge one answer, in
`work/llm-judges/judges.py`.

1. **`RUBRIC`.** Replace the placeholder with your rubric: a text that says
   what the bot must do, and when an answer is "good" and when it's "bad"
   (see *A rubric*). Use triple quotes, `"""..."""`, for a text of several
   lines. Write your own, or start from the lesson's and change it.
2. **`judge_messages(question, chunks, answer)`.** Give back two messages: the
   system message with your rubric, then one user message with everything to
   grade. Put each part between delimiters, so the judge can't mistake the
   answer for an extract: the question between `<question>` and
   `</question>`, each chunk as `<chunk id="git-undo#8">` + its text +
   `</chunk>` (its id is how the answer cites it), and the answer between
   `<answer>` and `</answer>`. Build the chunks' part with a `for` loop or
   `"\n\n".join(...)` over `chunks`, then
   `return [{"role": "system", "content": RUBRIC}, {"role": "user", "content": user}]`.
3. **`parse_verdict(text)`.** `json.loads(text)` inside `try`, with
   `except ValueError: return None`. Then give back `None` unless the result is
   a dictionary (`isinstance(reply, dict)`) whose `"verdict"` is `"good"` or
   `"bad"` and whose `"reason"` is a string. Otherwise give back
   `{"verdict": reply["verdict"], "reason": reply["reason"]}`.
4. **`judge(question, chunks, answer)`.** Build the messages, then
   `text = bot.chat(messages, response_format=VERDICT)` and
   `verdict = parse_verdict(text)`. If it's `None`, ask once more: add two
   messages, `{"role": "assistant", "content": text}` then
   `{"role": "user", "content": RETRY}`, send them all again, and parse that
   reply. If it's still `None`, give back `{"verdict": None, "reason": ...}`
   with a reason that says the reply couldn't be read. Otherwise give back
   the verdict.
5. Try it on two answers, with the fake model running. Open the prompt:

   ```bash
   uv run python -i work/llm-judges/judges.py
   ```

   ```python
   >>> entries = load_answers()
   >>> e = entries[0]
   >>> judge(e["question"], chunks_of(e["chunks"]), e["answer"])
   {'verdict': 'good', 'reason': 'Answers the question with git diff --staged, as git-commits#5 says, and cites it.'}
   >>> e = entries[16]
   >>> judge(e["question"], chunks_of(e["chunks"]), e["answer"])
   {'verdict': 'good', 'reason': "Correct: python-testing#2 says exactly this, and it's cited."}
   ```

   `entries[16]` is `a17`. The fake model's first reply to it is the verdict
   wrapped in ```` ```json ```` fences, which `json.loads` can't read: your
   `judge()` asked again, and got a clean one. In the fake model's terminal,
   you'll see two requests for it.
6. Check, commit and push:

   ```bash
   uv run course check llm-judges
   git add work/llm-judges
   git commit -m "llm-judges: a judge prompt"
   git push
   ```

### Task 2: Check it against 30 human labels

Judge all 30 answers, and measure the judge against the people (see
*Checking a judge against people*).

1. **`judge_all(entries)`.** Give back a dictionary: for each entry,
   `results[entry["id"]] = judge(entry["question"], chunks_of(entry["chunks"]), entry["answer"])`.
   Use each entry's own chunks: they're the extracts the bot was given.
2. **`confusion(judged, human)`.** `judged` is `{id: "good" or "bad"}` (the
   verdicts, with the `None`s left out), `human` is `{id: "good" or "bad"}`.
   Start with all four cells at 0:
   `table = {"good": {"good": 0, "bad": 0}, "bad": {"good": 0, "bad": 0}}`,
   then for each id in `judged`: `table[verdict][human[entry_id]] += 1`. The
   judge's verdict comes first.
3. **`agreement(table)`.** The diagonal over the total: `table["good"]["good"]`
   plus `table["bad"]["bad"]`, over all four cells added up.
4. **`kappa(table)`.** As in *Cohen's kappa*: observed is the agreement;
   P(judge good) is the "good" row's total over all, P(human good) the
   "good" column's (`table["good"]["good"] + table["bad"]["good"]`); expected
   is P(judge good) × P(human good) + (1 − P(judge good)) × (1 − P(human good));
   then `(observed - expected) / (1 - expected)`.
5. **`disagreements(judged, human)`.** The ids where they differ, sorted.
6. Try the worked example, then the whole report:

   ```bash
   uv run python -i work/llm-judges/judges.py
   ```

   ```python
   >>> table = {"good": {"good": 19, "bad": 3}, "bad": {"good": 1, "bad": 7}}
   >>> round(agreement(table), 2), round(kappa(table), 2)
   (0.87, 0.68)
   >>> lazy = {"good": {"good": 20, "bad": 10}, "bad": {"good": 0, "bad": 0}}
   >>> round(agreement(lazy), 2), round(kappa(lazy), 2)
   (0.67, 0.0)
   >>> exit()
   ```

   ```bash
   uv run python work/llm-judges/judges.py
   ```

   The first part of the report is the one at the top of this lesson. Read
   the four disagreements, and the reasons on both sides.
7. Check, commit and push:

   ```bash
   uv run course check llm-judges
   git add work/llm-judges
   git commit -m "llm-judges: check the judge against human labels"
   git push
   ```

### Task 3: A/B test two prompts

Compare the bot's own prompt (A, `bot.SYSTEM`) with `PROMPT_B`, on the 15 dev
questions of *Evals 1* (see *A/B tests with a judge*).

1. **`ab_test(cases)`.** Start with `good_a, good_b = {}, {}`. For each case:
   `chunks = chunks_of(case["chunks"])`; answer it twice,
   `reply_a = bot.answer(case["question"], chunks, system=bot.SYSTEM)` and
   `reply_b = bot.answer(case["question"], chunks, system=PROMPT_B)`; judge
   both answers (`reply_a["answer"]`, `reply_b["answer"]`), and store
   `good_a[case["id"]] = ... ["verdict"] == "good"` (True or False), and the
   same for B. `return good_a, good_b`.
2. **`sign_test(wins, losses)`.** As in *The sign test*: `n = wins + losses`;
   if `n` is 0, give back `1.0` (only ties: nothing to tell them apart).
   Otherwise `k = max(wins, losses)`; add `math.comb(n, i)` for every `i` from
   `k` to `n` (`range(k, n + 1)`), double it, divide by `2 ** n`, and give
   back `min(1.0, p)` (an even split doubles past 1).
3. Try it:

   ```bash
   uv run python -i work/llm-judges/judges.py
   ```

   ```python
   >>> sign_test(1, 8)
   0.0390625
   >>> sign_test(6, 0), sign_test(5, 1)
   (0.03125, 0.21875)
   >>> good_a, good_b = ab_test(DEV)
   >>> flips(good_a, good_b)
   (['q11'], ['q06', 'q07', 'q12', 'q15', 'q17', 'q22', 'q23', 'q30'])
   ```

   Then run the whole report, and read the second part. B is longer and
   friendlier, and worse: on q23 (installing Python, which no lesson covers)
   it answers from its own knowledge instead of saying "I don't know.", and
   on q22 it gets `isinstance(True, int)` wrong. Its one win, q11, is a
   question A wrongly gave up on.
4. Check, commit and push:

   ```bash
   uv run course check llm-judges
   git add work/llm-judges
   git commit -m "llm-judges: A/B test two prompts"
   git push
   ```

### Task 4: Fail CI on a regression

Build the gate (see *Regression gates*), save its baseline, and make GitHub run
it on every push.

1. **`scores(cases)`**, in `work/llm-judges/gate.py`. For each case:
   `chunks = chunks_of(case["chunks"])`, `reply = bot.answer(case["question"], chunks)`
   (the bot's own prompt), and judge `reply["answer"]` once. Count the
   "good" verdicts. For `"cites"`, count only the cases with a lesson
   (`case["lesson"] is not None`): one is cited when `case["lesson"]` is in
   `[source.split("#")[0] for source in reply["sources"]]`. Give back
   `{"good": good / len(cases), "cites": cited / with_lesson}`: two of the
   dev questions have no lesson, so `"cites"` is over 13, not 15.
2. **`regressions(now, before, threshold=THRESHOLD)`.** The names in `before`
   whose score dropped by more than `threshold`: `before[name] - now.get(name, 0) > threshold`
   (a score missing from `now` counts as 0). Give them back sorted. A score
   that went **up** isn't a regression, and a drop of exactly the threshold
   isn't either: use `>`.
3. **Save the baseline**, with the fake model running, in the course folder:

   ```bash
   uv run python work/llm-judges/gate.py --save
   ```

   ```
   Saved the scores on the 15 dev questions to baseline.json:
     good    0.80
     cites   0.85
   Commit it: it's the baseline the gate compares with.
   ```

   Then run the gate:

   ```bash
   uv run python work/llm-judges/gate.py
   echo $?
   ```

   ```
   Regression gate: 15 dev questions, a score may drop by 0.05
     score     baseline     now
     good          0.80    0.80
     cites         0.85    0.85
   Passed: no score dropped.
   0
   ```

   `echo $?` prints the exit code of the command before it.
4. **Watch it fail.** Open `work/llm-judges/baseline.json`, change `"good"` to
   `0.9`, save, and run the gate again, with `echo $?` after it:

   ```
   Regression gate: 15 dev questions, a score may drop by 0.05
     score     baseline     now
     good          0.90    0.80  ✗ dropped
     cites         0.85    0.85
   FAILED: good dropped by more than 0.05.
   1
   ```

   Then put the baseline back: run
   `uv run python work/llm-judges/gate.py --save` again. (Once it's
   committed, `git checkout work/llm-judges/baseline.json` does the same.)
5. **Write the workflow.** Make the file `.github/workflows/evals.yml` at the
   top of the course folder (next to `check.yml`), with the workflow from
   *The workflow*. Keep the three `env:` lines exactly as shown: the fake
   model's settings, never a real key.
6. **Commit and push** the gate, the baseline and the workflow:

   ```bash
   git add work/llm-judges .github/workflows/evals.yml
   git commit -m "llm-judges: a regression gate in CI"
   uv run course check llm-judges
   git push
   ```

   Commit first, then check: this task's checks read the baseline and the
   workflow from your last commit, as GitHub will.

   If the push is refused with a message about `workflow` scope or
   `workflows` permission, your Git login may not push workflow files: see
   the note below.
7. **See it run.** On your repository's page on GitHub, open the **Actions**
   tab. Next to the **Course check** run, there's an **Evals** run for your
   push. Open it, then the `gate` job: the **Regression gate** step shows the
   same table as on your computer, and a green tick.

The checks run your gate twice against their own fake model: once with your
committed baseline (it must pass, exit 0) and once with a baseline whose
`"good"` is 0.2 higher (it must fail, exit 1). They also read your committed
workflow:

- it has one job, which checks out your code (`actions/checkout`), sets up uv
  (`astral-sh/setup-uv`) and installs the packages (`uv sync`), in that order;
- it runs on push;
- it starts this module's fake model with `--background` before the gate, in
  an earlier step or on an earlier line of the same `run:`;
- its `LLM_BASE_URL` uses the port the fake model was started on (8100, unless
  you add `--port`);
- it runs `gate.py` without `--save`, with no `if:` on its step, and with
  nothing that hides a failure: no `|| ...` or pipe (`|`) after it, no
  `exit 0`, no `continue-on-error`;
- it uses no secrets (`${{ secrets.NAME }}`). The word in a comment is fine.

**If the push of the workflow is refused.** GitHub only lets a login push a
new file in `.github/workflows/` if it has the right to change workflows. If
yours doesn't, `git push` fails with a line like `refusing to allow a GitHub
App to create or update workflow .github/workflows/evals.yml without
workflows permission` (or `an OAuth App` ... `without workflow scope`, or
`a Personal Access Token` ... `without workflow scope`). Nothing was pushed,
and your commit is still on your computer.

- **In a Codespace** (the `GitHub App` message), the Codespace's login
  usually can't push workflow files. Push the workflow from GitHub's website
  instead. Take the last commit back, keeping your files, and move the
  workflow out of the way:

  ```bash
  git reset --soft HEAD~1
  git restore --staged .github/workflows/evals.yml
  mv .github/workflows/evals.yml /tmp/evals.yml
  git commit -m "llm-judges: a regression gate"
  git push
  ```

  Then, on your repository's page on GitHub, click **Add file** → **Create new
  file**, name it `.github/workflows/evals.yml`, paste the workflow from
  *The workflow*, and click **Commit changes**. Back in the Codespace, get it:
  `git pull`. Then run `uv run course check llm-judges` again: it reads the
  workflow from your last commit, which now has it.
- **On your own computer, signed in with the GitHub CLI** (the `OAuth App`
  message): run `gh auth refresh -h github.com -s workflow`, then
  `gh auth setup-git`, then `git push` again.
- **With a personal access token** (the `Personal Access Token` message): make
  a new token with the **workflow** scope as well as **repo**, and use it.

### Task 5: Run it on a real model

The last required task. So far, every verdict was recorded. Now a real model
judges, with your rubric, and you see how well **it** agrees with the people.
Your code doesn't change: only the settings do.

The checks can't call a real model (they have no key, and a real model's
answers change every run), so this task is checked through a **record**.
`uv run course live llm-judges` runs your judge on your real model, through a
small recorder on your computer, and writes `work/llm-judges/live_run.json`.
For each request it records the status, the model, the tokens used, and the
first 300 characters of the reply. It never records your key, or the messages
you sent.

It runs `uv run python work/llm-judges/judges.py --live`, which judges the
**first 10** labelled answers only (`LIVE_SAMPLE`): 10 requests to the model,
plus one more for any reply your `judge()` couldn't read. That's within the
free tiers' limits, and the bot waits and tries again when it hears 429.

1. **Get a free key.** Pick one:
   - **Google Gemini** (the default): go to
     [aistudio.google.com/apikey](https://aistudio.google.com/apikey), sign in
     with a Google account, and click **Create API key**. The free tier needs no
     card. If a request ever fails with 402, the key's project has billing
     turned on with no credit: make a key in a new project instead.
   - **OpenRouter**: sign up at [openrouter.ai](https://openrouter.ai), and make
     a key on the **Keys** page of your account settings. Use a free model
     (its id ends in `:free`) that supports structured outputs (see
     *Real models*).

   No key, or don't want one? Use Ollama: see the end of this task.
2. **Fill in `.env` at the top of the course folder**, next to
   `curriculum.toml` (not the one in `work/llm-judges/`: that one stays on the
   fake model). If you made it in an earlier module, it's already there. If
   not, make it by copying the example, and check that Git ignores it
   **before** your key goes in. In the course folder:

   ```bash
   cp work/llm-judges/.env.example .env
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

   For OpenRouter, `LLM_BASE_URL=https://openrouter.ai/api/v1` and your model
   as `LLM_MODEL`.
3. **Run it**, in the course folder:

   ```bash
   uv run course live llm-judges
   ```

   It runs `uv run python work/llm-judges/judges.py --live`, shows the report
   it printed (agreement, kappa, the table and the disagreements, on 10
   answers), then a summary: how many requests, which model, how many tokens.

   **If no call succeeds** (the run ends with `no call succeeded`), it still
   saves `live_run.json`, with the failed calls in it (unless you already have
   one with a successful call: that one is kept). Don't commit that record: fix
   the cause (see the statuses below step 5) and run it again. A failed record
   that does get committed, for example by a later `git add work/llm-judges`,
   fails this task's check, and the check says which status the calls got and
   what it means.
4. **Compare it with the fake.** On the same 10 answers (`a01` to `a10`), the
   fake judge agrees 9 times. How often does your real model agree? Read its
   disagreements, and its reasons: is it too lenient, or too strict? Which
   rule of your rubric did it miss?
5. **Commit the record**, check, and push:

   ```bash
   git add work/llm-judges/live_run.json
   git commit -m "llm-judges: a real model judges"
   uv run course check llm-judges
   git push
   ```

   If you changed your rubric or your code while trying, commit those too:
   `git add work/llm-judges` instead of just the record. The check wants 10
   answered requests (`"status": 200` in the record), and most of their
   replies verdicts (JSON with `"verdict"` in it).

If the run stops with 429 even after the bot's retries, the free tier's limit
was hit: wait a minute (or until tomorrow, for a daily limit) and run it again.
401 or 403 means the key is wrong. A 400 that mentions `response_format`: this
model doesn't take a schema, so pick another. 502 means `course live` couldn't
reach your provider at all: `LLM_BASE_URL` is wrong, the provider is down, or,
with Ollama, Ollama isn't running on this machine. Any other status: read the
message the provider sent, which the run prints.

**What to notice**

- **10 answers is a small sample.** One disagreement more or less moves the
  agreement by 0.1, and kappa more. Don't conclude much from one run: this one
  is to see a real judge at work.
- **Your rubric now matters.** Change a rule (say, make the citation rule
  stricter), run it again, and see which verdicts change. That's how you'd
  improve a judge: on the tuning answers, a01 to a20 (the live run's ten are
  among them), never on a21 to a30, which you'd judge once, with the finished
  rubric (see *Cohen's kappa*). In this module you won't judge those ten on a
  real model, just as *Evals 1* never looked at its held-out set.
- **Run it twice, and it can change.** Even at temperature 0, a real model may
  judge an answer differently the second time. A judge whose verdicts flip
  between runs on the same answer is telling you the rule is unclear.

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
4. Run `uv run course live llm-judges`, and carry on from step 4 above. A 3B
   model is a weak judge: expect a lower kappa than a hosted model's, which is
   worth knowing before you trust a small judge. If the run says it
   `couldn't reach localhost:11434` (`Connection refused`), Ollama isn't
   running on this machine: go back to step 1.

### Task 6: Turn logged bad answers into new test cases

This task is **optional**: the module is complete without it, and finishing it
earns a ⭐ on your progress page.

Turn the answers labelled bad into test cases in *Evals 1*'s format, with a
model proposing the labels and your code checking them (see *Learning from
bad answers*). `CASE`, the JSON schema of a proposed case, is ready-made in
your file.

1. **`propose_case(entry)`.** Build one user message: ask for the lesson (the
   part of a chunk id before `#`) whose extract answers the question, a phrase
   of 3 to 10 words copied word for word from that extract, and a short key
   phrase a right answer must contain, or null for all three if no extract
   answers it. Put the entry's chunks in it (`chunks_of(entry["chunks"])`,
   each with its id, as in `judge_messages`), and end with the question. Send
   it with `reply = bot.chat(messages, response_format=CASE)`, then
   `return json.loads(reply)`.
2. **`grounded(case)`.** If `case["lesson"] is None`, give back whether
   `phrase` and `must_say` are `None` too. Otherwise, give back `True` only if
   some chunk of `bot.chunks_by_id().values()` has that lesson, contains the
   phrase exactly, and contains `must_say` ignoring capitals (`.lower()` on
   both).
3. **`new_cases(entries, known)`.** For each entry labelled `"bad"` whose
   question isn't in `known`: propose a case, build
   `{"id": "log-" + entry["id"], "question": ..., "lesson": ..., "phrase": ..., "must_say": ...}`,
   and keep it if it's grounded. Give back the kept ones, in file order.
4. Run the report: its last part lists 8 kept cases, from the 10 bad answers.
   `a27` asks a question the dev set already has, so it isn't asked about.
   The model's case for `a19` has the phrase "removes it from the stash list",
   which isn't in any chunk: it was made up, and your code drops it.
5. Check, commit and push:

   ```bash
   uv run course check llm-judges
   git add work/llm-judges
   git commit -m "llm-judges: new test cases from bad answers"
   git push
   ```

## What you built

![The gate out of the library tower stays closed: in a glass column on the gatepost, the glowing beads for the answers the judge called good stop short of the brass ring that marks last time's level, while the storyteller waits in a grand new hat, the judge sits between its two baskets, and the explorer studies the gap, the way your gate stops a change that makes the bot's score drop.](images/what-you-built.webp)

A judge for the course Q&A bot, a measure of how far to trust it, and a gate
that puts it to work. The storyteller in the coral robe is `judge()`: the
knotted cord is your `RUBRIC`, and every answer gets one verdict and one
reason, asked for a second time when the reply can't be read. Before you
believed a single verdict, you checked the judge against a person's 30
labels: the two baskets and their ribbons are `confusion`; `agreement` and
`kappa` say how well they match, and `disagreements` gives you the answers to
read. `ab_test` and `sign_test` showed that `PROMPT_B`, the grand new hat, was
longer, friendlier and worse, by more than noise. The gate is what would stop
a change like that: `evals.yml` runs `gate.py` on every push, the brass ring
is `baseline.json`, the beads are today's `scores`, and when a score lands
more than `THRESHOLD` under the ring, `regressions` names it and the run
fails. In Task 5 a real model sat on the judge's stool, with the same rubric.
And if you did Task 6, the bad answers in your log became new test cases.

**Something to think about:** on a team, your gate becomes a required check,
so for the next six months every change to the bot has to please this judge.
In Task 2 you read three bad answers it let through. After six months of
changes kept because the judge liked them, would you expect more answers
like those three or fewer, and what would you have to do, and how often, to
find out?
