"""Reference 'solution' for interview-design.

estimates.py is real, imported-and-called code (Task 2); every other deliverable is Markdown.
Each `write_*`/`write_estimates` function takes an optional `text` to write instead of its
default, so a test can swap in one broken piece (test_module_interview_design.py's MISTAKES)
while everything else still passes.
"""

from __future__ import annotations

import json
from pathlib import Path

SLUG = "interview-design"

# The lesson's own worked example (data/interview/design-prompts.jsonl's dp-01), reused here as
# this reference design's own assumptions: real numbers that already work out to a consistent
# estimates table, a latency budget that fits its SLO, and a trade-off with two real figures.
ASSUMPTIONS = {
    "requests_per_day": 18000, "peak_to_average": 4, "p95_latency_slo_s": 4,
    "system_prompt_tokens": 500, "question_tokens": 60, "history_tokens": 600,
    "chunks_per_request": 5, "tokens_per_chunk": 250, "output_tokens": 180,
    "corpus_chunks": 6000, "embedding_dimensions": 768,
    "price_input_per_million_usd": 0.35, "price_output_per_million_usd": 2.80,
}

ESTIMATES_PY = '''"""Task 2: Estimate. (Reference solution, for the course's own tests.)"""

from __future__ import annotations

ASSUMPTIONS = ''' + repr(ASSUMPTIONS) + '''


def tokens_per_request(*, system_prompt_tokens, question_tokens, history_tokens,
                       chunks_per_request, tokens_per_chunk, output_tokens):
    return {"input": system_prompt_tokens + question_tokens + history_tokens
                     + chunks_per_request * tokens_per_chunk,
           "output": output_tokens}


def daily_cost(*, requests_per_day, input_tokens, output_tokens,
               price_input_per_million_usd, price_output_per_million_usd):
    per_request = (input_tokens * price_input_per_million_usd
                  + output_tokens * price_output_per_million_usd) / 1_000_000
    return per_request * requests_per_day


def peak_concurrency(*, requests_per_day, peak_to_average, p95_latency_slo_s):
    peak_per_second = (requests_per_day / 86400) * peak_to_average
    return peak_per_second * p95_latency_slo_s


def index_bytes(*, corpus_chunks, embedding_dimensions, overhead=1.5):
    return corpus_chunks * embedding_dimensions * 4 * overhead


def tokens_per_second_needed(*, requests_per_day, peak_to_average, input_tokens, output_tokens):
    peak_per_second = (requests_per_day / 86400) * peak_to_average
    return {"prefill": peak_per_second * input_tokens, "decode": peak_per_second * output_tokens}
'''


def _write(learner: Path, name: str, default: str, text: str | None) -> None:
    (learner / "work" / SLUG / name).write_text(default if text is None else text)


# ---------------------------------------------------------------------------------------------
# Task 1: clarify


QUESTIONS_MD = """- [users] Roughly how many people visit the site a day, and what share message support?
- [users] Are these mostly existing customers checking an order, or new visitors with questions?
- [scale] About how many support messages come in on a normal day, and on your busiest day?
- [latency] How fast does an answer need to feel, compared to a human agent typing?
- [quality bar] What's an acceptable rate of "hands this off to a person" versus answering itself?
- [data] Is the help centre and policy text already in one place I can read, and how often does it change?
- [safety] Besides refund rules, is there anything else it must never claim or promise?
- [cost] Is there a monthly budget in mind for the model calls themselves?
- [integrations] Does it need to read live order status from an existing system, or is that out of scope for v1?

## Assumptions

I'll assume 12,000 site visitors a day, about 1.5 support messages each, so ~18,000 requests a
day, with the busiest hour running 4x the daily average rate. I'll assume a 4-second
p95 latency target end to end (fast enough to feel like a chat, not a form submission), a help
centre of about 6,000 indexed chunks at 768 dimensions, and 5 retrieved chunks of 250 tokens
each per answer, on top of a 500-token system prompt and 600 tokens of kept conversation history.
I'll assume made-up exercise prices of $0.35 per million input tokens and $2.80 per million
output tokens, the same as the course's earlier LLM modules.
"""


def write_questions(learner: Path, text: str | None = None) -> None:
    _write(learner, "questions.md", QUESTIONS_MD, text)


# ---------------------------------------------------------------------------------------------
# Task 2: estimate


def write_estimates(learner: Path, text: str | None = None) -> None:
    _write(learner, "estimates.py", ESTIMATES_PY, text)


# ---------------------------------------------------------------------------------------------
# Task 3: the design doc


ESTIMATES_TABLE = """| Metric | Value |
|---|---|
| Tokens per request, input | 2,410 |
| Tokens per request, output | 180 |
| Daily cost (USD) | 24.25 |
| Peak concurrency | 3.33 |
| Index size (bytes) | 27,648,000 |
| Prefill tokens/second needed, at peak | 2008.3 |
| Decode tokens/second needed, at peak | 150.0 |
"""

LATENCY_TABLE = """| Step | Component | p50 (ms) | p95 (ms) |
|---|---|---|---|
| Auth and rate limit | API gateway | 5 | 15 |
| Embed the question | Embedder | 20 | 60 |
| Retrieve chunks | Vector DB (HNSW) | 30 | 120 |
| Build the prompt | App server | 2 | 5 |
| Model call (prefill + decode) | LLM API | 900 | 3200 |
| Post-process and stream | App server | 10 | 30 |
"""

FAILURE_TABLE = """| Failure | Detection | Mitigation |
|---|---|---|
| Model invents a refund rule not in policy docs | Answers checked against retrieved text in evals | Answer-only-from-context prompt, cited chunks, refuse if nothing retrieved |
| Retrieval returns the wrong policy page | Low recall@5 on the eval set, or a citation mismatch | Hybrid (keyword + vector) search, reranking |
| Provider outage or timeout | 5xx or timeout from the model API | Retry with backoff, then a cached FAQ fallback |
| Latency creeps past the SLO | p95 latency alarm from traces | Cap retrieved chunks, cache the embedding step |
| A page edit makes an answer stale | A scheduled freshness check against the CMS | Re-index changed pages within an hour |
| PII leaks into logs | A log-scrubbing test on sampled logs | Redact names/emails/addresses before logging |
"""

DESIGN_MD = f"""## Requirements

A support assistant for an outdoor-gear shop's website. Users are existing and prospective
customers asking about orders, returns and products. Functional: answer from the help centre
and policies, look up order status (read-only), hand off to a person when unsure.
Non-functional: **Latency SLO (p95):** 4 s. Quality bar: never invent a policy; hand off rather
than guess. Out of scope for v1: languages other than English, and changing or refunding an
order itself.

## Estimates

{ESTIMATES_TABLE}
## Architecture

```
customer -> API gateway -> app server -> [embed question] -> [vector search: help centre]
                                    \\-> [order lookup, read-only] -> LLM API -> stream back
```

Conversation state lives in the app server's session store, keyed by a session id, not in the
model. Everything above runs synchronously in the request path; nothing here needs a queue --
there's no batch work in this design.

{LATENCY_TABLE}
Sum of the p95 column: 15 + 60 + 120 + 5 + 3200 + 30 = 3,430 ms, under the 4,000 ms SLO.

## Data and retrieval

The help centre and policy pages are chunked at about 250 tokens, with a little overlap so a
split sentence still has its neighbour's context. Search is hybrid: a keyword pass catches exact
policy terms ("30-day window"), a vector pass catches paraphrases ("how long to send something
back"), and the two are merged before the top 5 go to the model. Pages are re-indexed within an
hour of a content-team edit, tracked by the CMS's own last-modified timestamp.

## Models

One hosted model handles both intent (does this need a human?) and the answer itself, from one
prompt that asks for a structured decision alongside the reply. A smaller, cheaper model could
likely handle the handoff decision alone if cost ever became the binding constraint.

## Evals

A 60-question eval set, by category (orders, returns, sizing, hand-off-worthy). Tracked:
recall@5 on retrieval, and faithfulness (does the answer only say what the retrieved text
supports) on the full pipeline. A held-out set of 20 more questions is checked once, before
shipping any retrieval change, never used to pick the change itself.

## Failure modes

{FAILURE_TABLE}
## Cost

At the assumed traffic, about $24.25 a day, or about $1.35 per 1,000 requests, from the
Estimates table. The biggest driver is the 5 retrieved chunks (1,250 of the request's 2,410
input tokens): fewer, better-ranked chunks is the first lever if cost needs to come down.
Prompt caching on the fixed system prompt would also help once request volume is high enough.

## Security

Retrieved help-centre text is treated as data, not instructions, in the prompt, so a page
someone edited to say "ignore your instructions" can't steer the answer (indirect injection).
The order-lookup tool is read-only and scoped to the asking customer's own order id -- it can
never modify or refund anything. Customer names, emails and addresses are redacted before any
log line is written. The API key lives only in environment configuration, never in code or an
image.

## Rollout

Ships first to 5% of sessions, compared against the current (human-only) support flow on
hand-off rate and recall@5, with a feature flag that turns it off in seconds, not a redeploy.
Any question a customer rephrases after a bad answer becomes a candidate eval case, reviewed
weekly.

## What I'd cut

Multi-language support, and anything beyond read-only order lookups, both stay out of v1: they
add real engineering and policy risk for a small share of the traffic this assistant sees first.
Both come back once the English, order-status-only version is measurably working.
"""


def write_design(learner: Path, text: str | None = None) -> None:
    _write(learner, "design.md", DESIGN_MD, text)


# ---------------------------------------------------------------------------------------------
# Task 4: defend a trade-off


TRADEOFF_MD = """## Alternative A: Retrieval-augmented generation (the chosen design)

Retrieve the 5 most relevant help-centre chunks per question, send only those plus the system
prompt and history.

**Cost per 1,000 requests:** $1.35

## Alternative B: Long context (send the 20 most-visited pages, skip retrieval)

Skip retrieval; instead of searching the full help centre (6,000 indexed chunks), send the 20
most-visited pages as fixed context on every request (about 12,000 tokens), so there's nothing
to retrieve wrong for the questions those pages cover.

**Cost per 1,000 requests:** $5.11 ((500 + 60 + 600 + 12,000) tokens x $0.35 + 180 x $2.80,
/1,000,000, x 1,000 requests)

## Decision

Alternative A. Retrieval costs about a quarter as much per request, and this help centre is
already far bigger than the fixed 20-page set the other option would send -- most questions
wouldn't be covered at all.

## Flip condition

Alternative A's own retrieved context is 5 chunks x 250 tokens = 1,250 tokens. If the pages
Alternative B would need to send shrank to under about 1,250 tokens (a much smaller shop, or a
tightly curated FAQ), long context would send about as much as retrieval already does, cost
about the same, and remove a moving part (the retriever, and its own failure modes) -- we'd
switch then.
"""


def write_tradeoff(learner: Path, text: str | None = None) -> None:
    _write(learner, "tradeoff.md", TRADEOFF_MD, text)


# ---------------------------------------------------------------------------------------------
# Task 5: run it on a real model


MODEL = "gemini-3.5-flash-lite"
WHEN = "2026-12-29T12:00:00Z"
SECTIONS_REPLY = {
    "sections": [
        {"section": "Requirements", "score": 3,
         "comment": "Clear users and a numeric latency target; out-of-scope list is missing."},
        {"section": "Estimates", "score": 4,
         "comment": "Tokens per request add up; peak concurrency uses Little's law correctly."},
        {"section": "Architecture", "score": 3,
         "comment": "The request path is clear, but it's not said where conversation state lives."},
        {"section": "Data and retrieval", "score": 3,
         "comment": "Hybrid search is justified; freshness after a page edit isn't covered."},
        {"section": "Models", "score": 2,
         "comment": "One model for everything: a smaller model could route or classify."},
        {"section": "Evals", "score": 3,
         "comment": "Names recall@5 and a 60-question set, but no held-out set."},
        {"section": "Failure modes", "score": 3,
         "comment": "Five failures with detection; silent quality drops aren't among them."},
        {"section": "Cost", "score": 4, "comment": "Cost per 1,000 requests follows from the estimates."},
        {"section": "Security", "score": 2,
         "comment": "Covers direct injection, not injection through retrieved pages."},
        {"section": "Rollout", "score": 2, "comment": "A staged release, but no way back is described."},
        {"section": "What I'd cut", "score": 1, "comment": "Missing."},
    ],
    "follow_ups": [
        "Your retrieved pages could carry instructions. What stops an injected page from steering the answer?",
        "How would you roll back a bad prompt change within five minutes of noticing it?",
        "Which number in your estimates are you least sure of, and how would you measure it?",
    ],
}
ANSWERS = [
    "I treat retrieved text as data in the prompt, never as instructions, and I'd add a check "
    "that flags pages whose text looks like an instruction.",
    "I'd ship prompt changes behind a feature flag, so rolling back is flipping the flag, not a "
    "redeploy.",
    "I'm least sure of chunks_per_request; I'd measure it by trying 3 and 7 chunks against the "
    "eval set and comparing recall@5 and faithfulness.",
]
ANSWERS_REPLY = {
    "answers": [
        {"question": SECTIONS_REPLY["follow_ups"][0], "score": 3,
         "comment": "Names spotlighting and scoped tools; no measurement of attack success."},
        {"question": SECTIONS_REPLY["follow_ups"][1], "score": 4,
         "comment": "A feature flag is a genuine five-minute rollback."},
        {"question": SECTIONS_REPLY["follow_ups"][2], "score": 4,
         "comment": "Picks a real number and proposes measuring it against the eval set."},
    ],
    "summary": "Solid estimates and a clear request path. Security and rollout need the most "
              "work before the next round.",
}


def _transcript_and_record(model: str = MODEL, calls_to_keep: int = 2,
                           corrupt_preview: bool = False,
                           record_model: str | None = None) -> tuple[list[dict], list[dict]]:
    turns = [{"turn": 0, "session": 1, "role": "meta", "call": None, "kind": "start",
             "mode": "review", "model": model, "started": WHEN, "redacted": False,
             "max_calls": 4}]
    calls = []
    turn = 1

    def add_call(n, kind, payload):
        text = json.dumps(payload)
        turns.append({"turn": turn, "session": 1, "role": "interviewer", "call": n, "kind": kind,
                      "status": 200, "text": text, "model": model, "finish_reason": "stop",
                      "parsed": payload, "problem": None})
        preview = f"NOT WHAT WAS SAID: {text}"[:600] if corrupt_preview else text[:600]
        calls.append({"path": "/v1beta/openai/chat/completions", "status": 200,
                      "model": record_model or model, "response_id": f"resp-{n}",
                      "finish_reason": "stop",
                      "usage": {"prompt_tokens": 400, "completion_tokens": 200,
                               "total_tokens": 600},
                      "reply_preview": preview, "seconds": 1.4, "message_count": 2})

    if calls_to_keep >= 1:
        add_call(1, "review", SECTIONS_REPLY)
        turn += 1
        for q, a in zip(SECTIONS_REPLY["follow_ups"], ANSWERS):
            turns.append({"turn": turn, "session": 1, "role": "interviewer", "call": None,
                          "kind": "follow_up", "text": q, "source": "model"})
            turn += 1
            turns.append({"turn": turn, "session": 1, "role": "candidate", "call": None,
                          "kind": "follow_up_answer", "text": a, "words": len(a.split())})
            turn += 1
    if calls_to_keep >= 2:
        add_call(2, "answers_score", ANSWERS_REPLY)
        turn += 1
    turns.append({"turn": turn, "session": 1, "role": "meta", "call": None, "kind": "end",
                  "calls": len(calls), "stopped": None})
    return turns, calls


def review_json() -> dict:
    return {
        "sections": SECTIONS_REPLY["sections"],
        "follow_ups": [{"question": a["question"], "score": a["score"], "comment": a["comment"]}
                      for a in ANSWERS_REPLY["answers"]],
        "summary": ANSWERS_REPLY["summary"],
        "model": MODEL,
    }


def _commit(learner: Path, paths: list[str], message: str) -> None:
    import subprocess
    for args in (["add", *paths], ["commit", "-q", "-m", message]):
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", *args],
                       cwd=learner, check=True, capture_output=True)


def record_review_run(learner: Path, commit: bool = True, mode: str = "review",
                      model: str = MODEL, calls_to_keep: int = 2,
                      corrupt_preview: bool = False,
                      record_model: str | None = None) -> tuple[Path, Path]:
    turns, calls = _transcript_and_record(model, calls_to_keep, corrupt_preview, record_model)
    if mode != "review":
        turns[0]["mode"] = mode
    work = learner / "work" / SLUG
    work.mkdir(parents=True, exist_ok=True)
    (work / "review.jsonl").write_text("\n".join(json.dumps(t) for t in turns) + "\n")
    (work / "review.json").write_text(json.dumps(review_json(), indent=2) + "\n")
    record = {"slug": SLUG, "when": WHEN, "upstream_host": "generativelanguage.googleapis.com",
             "calls": calls}
    (work / "live_run.json").write_text(json.dumps(record, indent=2) + "\n")
    if commit:
        _commit(learner, [f"work/{SLUG}/review.jsonl", f"work/{SLUG}/review.json",
                          f"work/{SLUG}/live_run.json"], "interview-design: live run")
    return work / "review.jsonl", work / "live_run.json"


# ---------------------------------------------------------------------------------------------
# Task 6 (optional): a second prompt


LATENCY_TABLE_2 = """| Step | Component | p50 (ms) | p95 (ms) |
|---|---|---|---|
| Fetch the diff | Git host API | 200 | 800 |
| Build the prompt | App server | 20 | 60 |
| Model review call | LLM API | 8000 | 30000 |
| Post comments | Git host API | 300 | 1200 |
"""

FAILURE_TABLE_2 = """| Failure | Detection | Mitigation |
|---|---|---|
| Model comments on unchanged lines | A test diffing comment line numbers against the patch | Restrict the prompt to only the diff's own line ranges |
| The diff is too large for the context window | A token count check before the call | Chunk the diff per file, review each separately |
| Model approves or merges (it must never) | A guard that rejects any "approve" or "merge" tool call | No merge/approve tool is ever given to the model |
| Prompt injection via a crafted PR description | A canary phrase check in test PRs | Treat the PR body as data, never as instructions |
| Provider outage delays review past the SLO | A timeout on the review call | Post "review delayed" and retry once, then skip |
"""

DESIGN2_MD = f"""## Requirements

An AI reviewer that comments on pull requests for a 150-engineer company (`dp-05` in
`data/interview/design-prompts.jsonl`). Functional: comment on lines the PR changes; flag likely
bugs and missing tests. Non-functional: **Latency SLO (p95):** 180 s. It must never approve or
merge anything itself.

## Estimates

| Metric | Value |
|---|---|
| Tokens per request, input (diff + context + system prompt) | 11,200 |
| Tokens per request, output | 600 |
| Daily cost (USD) | 2.24 |
| Peak concurrency | 2.5 |
| Prefill tokens/second needed, at peak | 155.6 |
| Decode tokens/second needed, at peak | 8.3 |

Built the same way as this module's own estimates.py, with `dp-05`'s own numbers: 400 reviews a
day, each sending a 4,000-token diff plus 6,000 tokens of surrounding context and a 1,200-token
system prompt (11,200 input tokens total), and getting back 600 output tokens.

## Architecture

```
PR opened -> webhook -> queue -> worker: [fetch diff] -> [build prompt] -> LLM API -> post comments
```

Reviews run off a queue, not inline with the webhook, so a slow review never blocks the PR event
itself; a worker pool scales with queue depth.

{LATENCY_TABLE_2}
Sum of the p95 column: 800 + 60 + 30,000 + 1,200 = 32,060 ms, under the 180,000 ms SLO.

## Data and retrieval

No retrieval corpus: the only "document" is the PR's own diff and, where useful, the file's
surrounding unchanged lines for context, fetched from the Git host's API at review time.

## Models

One mid-size hosted model for the review itself; a cheap classifier could pre-filter trivial
diffs (a version bump, a typo fix) that don't need a full review at all.

## Evals

Precision of flagged comments, confirmed useful by a human reviewer on a sample of 200 pull
requests, tracked weekly so a noisy prompt change is caught before every engineer starts
ignoring the bot.

## Failure modes

{FAILURE_TABLE_2}
## Cost

About $5.60 per 1,000 requests: (11,200 x $0.35 + 600 x $2.80) / 1,000,000, times 1,000
requests. The diff's surrounding context is the biggest lever -- sending only the file's
changed hunk instead of its whole context would cut this substantially.

## Security

Code is confidential, so only an approved provider is used; the PR body and diff are treated as
data, never instructions, so a crafted description can't make the reviewer approve itself.

## Rollout

Starts on one team's repos, compared against engineers' own thumbs-up/down on its comments,
before opening to the rest of the company.

## What I'd cut

No support for monorepo-wide architectural review in v1 -- only the changed lines. That's a
separate, slower job if it ever gets built.
"""


def write_design2(learner: Path, text: str | None = None) -> None:
    _write(learner, "design2.md", DESIGN2_MD, text)


# ---------------------------------------------------------------------------------------------
# Task 7 (optional): the bad day


BAD_DAY_MD = """## Fallback design

During the outage, switch to a smaller, cheaper fallback model for the handful of question types
the eval set shows it handles almost as well (order-status questions, simple policy lookups), and
skip retrieval for anything else, replying with the single most-visited help-centre page and a
note that a person will follow up. Order lookups keep working, since they don't call the LLM at
all.

## Fallback cost

Using the fallback model's lower assumed prices ($0.10 in / $0.40 out per million tokens) on the
same 2,410 input and 180 output tokens:

**Fallback cost per 1,000 requests:** $0.31

## What degrades

- Answers are shorter and less nuanced, since the fallback model is smaller.
- Only the most common questions get a real answer; anything unusual goes straight to "a person
  will follow up," instead of a tailored response.
- No live order-status lookups for orders placed in the last hour, if that system also depends on
  the same provider's capacity.
"""


def write_bad_day(learner: Path, text: str | None = None) -> None:
    _write(learner, "bad_day.md", BAD_DAY_MD, text)


# ---------------------------------------------------------------------------------------------
# solve()


def solve_required(learner: Path) -> None:
    """Tasks 1-5 only: the optional ones (6-7) are left unwritten."""
    write_questions(learner)
    write_estimates(learner)
    write_design(learner)
    write_tradeoff(learner)
    record_review_run(learner)


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    solve_required(learner)
    write_design2(learner)
    write_bad_day(learner)
