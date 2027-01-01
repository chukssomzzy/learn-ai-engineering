"""Reference 'solution' for interview-loop.

This module's project is markdown and JSON files, not code: there's nothing to import or run.
So `solve()` does two things, as owner decision ("the course's own tests don't need solved
capstones") asks:

1. Seeds a MINIMAL fixture portfolio into the test learner repo -- a committed
   work/llm-capstone/baseline.json and two small files -- standing in for a learner's earlier,
   real capstone work. It never solves a capstone.
2. Writes every deliverable (map.md, portfolio.md, stories.md, pitch.md, and the optional
   questions.md, posting2.md, gaps.md) from the lesson's own templates, and records a matching
   screen.jsonl/live_run.json pair for Task 5.

Each `write_*` function takes an optional `text` to write instead of its default, so a test can
swap in one broken piece (test_module_interview_loop.py's MISTAKES) while everything else still
passes.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

SLUG = "interview-loop"

# ---------------------------------------------------------------------------------------------
# The fixture portfolio: never a solved capstone, just enough committed evidence to point at.

BASELINE = {"recall_at_5": 0.82, "latency_ms_p50": 420}

PIPELINE_PY = '''"""A tiny stand-in for the LLM capstone's pipeline.py, for this module's checks
only."""


def answer(question: str) -> str:
    """Route `question` and answer it. (A fixture, not the real capstone.)"""
    return f"answer to: {question}"
'''

RETRO_MD = """# Retro

What went well: the merge-conflict drill clicked on the second try, and the release tag went
out without a hitch.
"""


def seed_portfolio(learner: Path) -> None:
    """A committed work/llm-capstone/baseline.json and two small files: the fixture portfolio
    Task 1-3's checks read as "committed evidence". Never runs or solves a capstone."""
    llm = learner / "work" / "llm-capstone"
    llm.mkdir(parents=True, exist_ok=True)
    (llm / "baseline.json").write_text(json.dumps(BASELINE, indent=2) + "\n")
    (llm / "pipeline.py").write_text(PIPELINE_PY)
    git = learner / "work" / "git-capstone"
    git.mkdir(parents=True, exist_ok=True)
    (git / "retro.md").write_text(RETRO_MD)
    _commit(learner, ["work/llm-capstone/baseline.json", "work/llm-capstone/pipeline.py",
                      "work/git-capstone/retro.md"], "seed the fixture portfolio")


def seed_portfolio_without_baseline(learner: Path) -> None:
    """Like seed_portfolio, but never writes or commits llm-capstone/baseline.json: for Task 2's
    fallback (no baseline.json; a number from some other committed JSON file instead)."""
    llm = learner / "work" / "llm-capstone"
    llm.mkdir(parents=True, exist_ok=True)
    (llm / "pipeline.py").write_text(PIPELINE_PY)
    git = learner / "work" / "git-capstone"
    git.mkdir(parents=True, exist_ok=True)
    (git / "retro.md").write_text(RETRO_MD)
    (git / "retro.json").write_text(json.dumps({"conflicts_resolved": 7}) + "\n")
    _commit(learner, ["work/llm-capstone/pipeline.py", "work/git-capstone/retro.md",
                      "work/git-capstone/retro.json"],
           "seed a fixture portfolio with no baseline.json")


def _commit(learner: Path, paths: list[str], message: str) -> None:
    for args in (["add", *paths], ["commit", "-q", "-m", message]):
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", *args],
                       cwd=learner, check=True, capture_output=True)


def _write(learner: Path, name: str, default: str, text: str | None) -> None:
    (learner / "work" / SLUG / name).write_text(default if text is None else text)


# ---------------------------------------------------------------------------------------------
# Task 1: map a posting

POSTING = """Senior AI Engineer

We're looking for an AI engineer to build and ship retrieval-augmented features end to end.
You'll own evals, agents with tool use, and the production path: observability, cost and
latency. Strong Python, comfortable with Git and CI, and you can explain your trade-offs with
numbers, not vibes.
"""

MAP_ROWS = [
    ("Build and ship retrieval-augmented features", "llm-rag", "work/llm-capstone/pipeline.py"),
    ("Own evals end to end", "llm-evals", "work/llm-capstone/baseline.json"),
    ("Agents with tool use", "llm-agents", "work/llm-capstone/pipeline.py"),
    ("Observability on a production system", "llm-observability", "work/llm-capstone/pipeline.py"),
    ("Cost and latency trade-offs", "llm-reliability", "work/llm-capstone/baseline.json"),
    ("Strong Python", "python-functions", "work/llm-capstone/pipeline.py"),
    ("Comfortable with Git and CI", "git-commits", "work/git-capstone/retro.md"),
    ("Explain trade-offs with numbers", "llm-evals", "work/llm-capstone/baseline.json"),
]


def map_md(rows: list[tuple[str, str, str]] = MAP_ROWS) -> str:
    header = "| Requirement | Module slug | Evidence path |\n|---|---|---|\n"
    body = "\n".join(f"| {r} | `{s}` | `{e}` |" for r, s, e in rows)
    return header + body + "\n"


def write_posting(learner: Path, text: str | None = None) -> None:
    _write(learner, "posting.md", POSTING, text)


def write_map(learner: Path, text: str | None = None) -> None:
    _write(learner, "map.md", map_md(), text)


# ---------------------------------------------------------------------------------------------
# Task 2: portfolio README

PORTFOLIO_SECTION = """## {heading}

**Problem:** {problem}
**What I built:** {built}
**A number I measured:** {number}
**Trade-off:** {tradeoff}
**What I'd do next:** {next_step}
"""


def portfolio_md(llm_number: str = f"recall@5 reached {BASELINE['recall_at_5']} on the held-out "
                                   "eval set.") -> str:
    git_section = PORTFOLIO_SECTION.format(
        heading="Git capstone",
        problem="A team kept losing work to merge conflicts on a shared recipe repo.",
        built="A scripted multi-branch workflow: feature branches, merge commits, and a "
              "resolved conflict across two files.",
        number="Three features shipped to main with zero lost commits.",
        tradeoff="A merge commit over a rebase, to keep the team's shared history honest "
                 "(see [the retro](work/git-capstone/retro.md)).",
        next_step="Add a pre-push hook that runs the tests before anything reaches main.")
    python_section = PORTFOLIO_SECTION.format(
        heading="Python capstone",
        problem="Study sessions were tracked by hand in a spreadsheet, with no totals or streaks.",
        built="A packaged `study` command backed by SQLite, with its own tests catching three "
              "planted bugs.",
        number="Nine tasks, released as study-track-v1.0.0 with a changelog and a lock file.",
        tradeoff="SQLite over a hosted database, since it's a single-user command-line tool.",
        next_step="Add a weekly email summary of the week's streak.")
    llm_section = PORTFOLIO_SECTION.format(
        heading="LLM capstone",
        problem="Learners had to search eight lessons by hand to answer a question about the "
                "course.",
        built="A retrieval-augmented course assistant with a trained router, a bounded tool "
              "loop, and scoped citations (see [pipeline.py](../llm-capstone/pipeline.py)).",
        number=llm_number,
        tradeoff="A trained router over always calling the tool loop, to keep easy questions "
                 "fast and cheap.",
        next_step="Add a second embedding model and compare recall@5 against this one.")
    return git_section + "\n" + python_section + "\n" + llm_section


def write_portfolio(learner: Path, text: str | None = None) -> None:
    _write(learner, "portfolio.md", portfolio_md(), text)


# ---------------------------------------------------------------------------------------------
# Task 3: stories

STORIES_MD = f"""## Story 1

### Situation
A teammate's branch had drifted from main for two weeks, and their pull request had 40
conflicting lines across three files.

### Task
I had to merge their feature without losing either person's work, inside a day, so the release
wasn't delayed.

### Action
I checked out their branch, merged main into it myself, and resolved each conflict by reading
both commits' messages first. I ran the tests after every file, not at the end, and asked them
one question about an ambiguous rename.

### Result
The merge landed clean, their PR merged that afternoon, and I wrote up the conflict's cause so
the team's branching order wouldn't repeat it.

## Story 2

### Situation
Our Q&A bot's recall@5 looked flat for a week of chunking changes, and the team was arguing
about which one to ship.

### Task
I needed to tell a real improvement from noise before anyone shipped anything.

### Action
I computed the standard error on our 60-question set, and only called a change real once it
beat two standard errors on the held-out set. I reran the strongest candidate twice to check it
held.

### Result
I found that halving chunk size was noise, but contextual chunk headers were a real gain, and
I'm the one who stopped the team from shipping the wrong change.

## Deep dive

### Decision
I trained a small router (see `work/llm-capstone/pipeline.py`) to decide which questions need
the full tool loop, instead of calling it for every question.

### Alternative
Always running the tool loop: simpler, but slower and more expensive on questions a plain answer
already covers.

### Number
recall@5 of {BASELINE['recall_at_5']} on the held-out set, with the router sending most easy
questions straight to an answer.

### What I'd change
I'd add a confidence threshold so the router falls back to the tool loop when it's unsure,
instead of one hard cutoff.
"""


def write_stories(learner: Path, text: str | None = None) -> None:
    _write(learner, "stories.md", STORIES_MD, text)


# ---------------------------------------------------------------------------------------------
# Task 4: your introduction

PITCH_MD = f"""Hi, I'm a recent graduate of the AI engineering course. Over the last year I built
three capstones: a scripted team Git workflow, a packaged Python study tracker, and an LLM
capstone: a retrieval-augmented course assistant with a trained router, tool use, and an
eval-gated CI pipeline. The part I'm proudest of is the LLM capstone, where I measured recall@5
of {BASELINE['recall_at_5']} on a held-out set, and only shipped a retrieval change once it beat the
noise of a small eval set by two standard errors. I like building things I can measure, not just
things that look right, and I'm careful about the difference between the two. I'm looking for a
role where I can keep shipping small, evaluated changes to a real product, and stay honest about
what the numbers do and don't show.
"""


def write_pitch(learner: Path, text: str | None = None) -> None:
    _write(learner, "pitch.md", PITCH_MD, text)


# ---------------------------------------------------------------------------------------------
# Task 5: run it on a real model

MODEL = "gemini-3.5-flash-lite"
WHEN = "2026-12-29T10:00:00Z"
OPENING = ("Hi, thanks for making the time today. To start, could you give me your 60-second "
           "introduction: who you are and what you've built?")
QUESTION_1 = ("Thanks. Your portfolio says your LLM capstone has an eval gate. What number does "
              "it check, and why that one?")
QUESTION_2 = ("Great. On your Python capstone, what's one trade-off you made, and would you "
              "make it again?")
FEEDBACK = ("Landed: you named a real number from your own eval.\nTighten: your introduction "
            "ran long; cut the tool list.\nPrepare: one story where something you built failed, "
            "and what you changed.")
ANSWERS = [
    "I'm an AI engineer who just finished the course; my LLM capstone is a RAG assistant with a "
    "trained router.",
    "It checks recall@5 on a held-out set, because that's what the router's gain had to beat.",
    "I chose SQLite over Postgres for the study tracker, and I'd make that call again.",
]


def _transcript_and_record(model: str = MODEL, calls_to_keep: int = 4,
                           corrupt_preview: bool = False,
                           record_model: str | None = None) -> tuple[list[dict], list[dict]]:
    """A hand-built, mutually consistent (transcript, record) pair for a recruiter screen.
    `record_model`, if given, is the model live_run.json's calls name instead of `model` (the
    transcript's), to build a deliberate mismatch."""
    turns = [{"turn": 0, "session": 1, "role": "meta", "call": None, "kind": "start",
             "mode": "recruiter", "model": model, "started": WHEN, "redacted": False,
             "max_calls": 5}]
    calls = []
    steps = [("question", OPENING), ("question", QUESTION_1), ("question", QUESTION_2),
             ("feedback", FEEDBACK)]
    turn = 1
    for n, (kind, text) in enumerate(steps, 1):
        if n > calls_to_keep:
            break
        turns.append({"turn": turn, "session": 1, "role": "interviewer", "call": n, "kind": kind,
                      "status": 200, "text": text, "model": model, "finish_reason": "stop"})
        turn += 1
        # A truncated-but-still-correct prefix (text[:5]) would still satisfy "is a prefix of
        # the transcript line", so corrupt it with a mismatched prefix instead.
        preview = f"NOT WHAT WAS SAID: {text}"[:600] if corrupt_preview else text[:600]
        calls.append({"path": "/v1beta/openai/chat/completions", "status": 200,
                      "model": record_model or model, "response_id": f"resp-{n}",
                      "finish_reason": "stop",
                      "usage": {"prompt_tokens": 200, "completion_tokens": 40, "total_tokens": 240},
                      "reply_preview": preview, "seconds": 1.1, "message_count": 2 + n})
        if n <= len(ANSWERS):  # the feedback (call 4) isn't answered
            turns.append({"turn": turn, "session": 1, "role": "candidate", "call": None,
                          "kind": "answer", "text": ANSWERS[n - 1],
                          "words": len(ANSWERS[n - 1].split())})
            turn += 1
    turns.append({"turn": turn, "session": 1, "role": "meta", "call": None, "kind": "end",
                  "calls": len(calls), "stopped": None})
    return turns, calls


def record_live_run(learner: Path, commit: bool = True, mode: str = "recruiter",
                    model: str = MODEL, calls_to_keep: int = 4,
                    corrupt_preview: bool = False,
                    record_model: str | None = None) -> tuple[Path, Path]:
    """Write work/interview-loop/screen.jsonl and live_run.json, a matching pair, and commit
    both (Task 5's last step)."""
    turns, calls = _transcript_and_record(model, calls_to_keep, corrupt_preview, record_model)
    if mode != "recruiter":
        turns[0]["mode"] = mode
    work = learner / "work" / SLUG
    work.mkdir(parents=True, exist_ok=True)
    screen = work / "screen.jsonl"
    screen.write_text("\n".join(json.dumps(t) for t in turns) + "\n")
    record = {"slug": SLUG, "when": WHEN, "upstream_host": "generativelanguage.googleapis.com",
             "calls": calls}
    live = work / "live_run.json"
    live.write_text(json.dumps(record, indent=2) + "\n")
    if commit:
        _commit(learner, [f"work/{SLUG}/screen.jsonl", f"work/{SLUG}/live_run.json"],
               "interview-loop: live run")
    return screen, live


# ---------------------------------------------------------------------------------------------
# Task 6 (optional): questions you ask them

QUESTIONS_MD = """- [team] How is the team structured, and who would I be working with day to day?
- [evals] How do you decide whether a change to the system is actually better?
- [on-call] Is this role on an on-call rotation, and what does a bad night look like?
- [success] How do you know, three months in, whether a new hire is doing well?
- [team] How much of the day-to-day work is pairing versus solo?
"""


def write_questions(learner: Path, text: str | None = None) -> None:
    _write(learner, "questions.md", QUESTIONS_MD, text)


# ---------------------------------------------------------------------------------------------
# Task 7 (optional): a second posting

POSTING_2 = """Forward-Deployed Engineer

You'll sit with a customer's team, turn their vague request into a working system, and own it
through a pilot. Expect ambiguous requirements, a fast feedback loop with one customer instead
of many, and travel to their site. Strong communication matters as much as strong code.
"""

GAPS_MD = """- The posting asks for client-facing travel and presenting to a customer's leadership,
  which the course doesn't rehearse.
- It expects comfort turning a vague verbal request into a written spec on the spot, without a
  posting or a ticket to start from.
- It wants experience owning a pilot's success metric with one customer, not a shared eval set.
"""


MAP2_ROWS = [
    ("Turn a vague request into a working system", "llm-agents", ""),
    ("A fast feedback loop with one customer", "llm-evals", ""),
    ("Strong communication", "python-functions", ""),
    ("Travel to the customer's site", "git-commits", ""),
    ("Own a pilot through to its result", "llm-reliability", ""),
]


def write_second_posting(learner: Path, posting_text: str | None = None,
                         gaps_text: str | None = None, map_text: str | None = None) -> None:
    _write(learner, "posting2.md", POSTING_2, posting_text)
    _write(learner, "gaps.md", GAPS_MD, gaps_text)
    _write(learner, "map2.md", map_md(MAP2_ROWS), map_text)


# ---------------------------------------------------------------------------------------------
# solve()


def solve_required(learner: Path) -> None:
    """Tasks 1-5 only: the optional ones (6-7) are left unwritten."""
    seed_portfolio(learner)
    write_posting(learner)
    write_map(learner)
    write_portfolio(learner)
    write_stories(learner)
    write_pitch(learner)
    record_live_run(learner)


def solve(learner: Path) -> None:
    """Every task, required and optional."""
    solve_required(learner)
    write_questions(learner)
    write_second_posting(learner)
