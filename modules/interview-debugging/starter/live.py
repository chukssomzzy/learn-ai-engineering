"""Task 6: run your fixed helpdesk on three real questions, one of them the question that used
to loop.

Don't run this file with no arguments yourself: run

    uv run course live interview-debugging

That command reads the .env in the course folder, runs this file against your real model, and
records each call (no key) in live_run.json. Your own answers -- the agent's transcript -- are
written to run.jsonl, which the check reads alongside the record. You don't need to change this
file.

Two debugging flags, against the fake model, are yours to run directly and don't touch
run.jsonl:

    uv run python work/interview-debugging/live.py --dry-run "a question" [--k N] [--budget N]
    uv run python work/interview-debugging/live.py --ask "a question" --model A --model B

See the project intro for what each one shows.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from desk.agent import CallError, CONTEXT_BUDGET_WORDS, ResponseCache, ask, retry_call  # noqa: E402
from desk.retrieval import build_index, ingest  # noqa: E402

MODEL = BASE_URL = API_KEY = None  # set by _load_credentials(), not at import time: --dry-run
# needs neither a model nor a .env, so it must not fail before argparse even runs


def _load_credentials() -> None:
    global MODEL, BASE_URL, API_KEY
    load_dotenv(HERE / ".env")
    load_dotenv(HERE.parent.parent / ".env")
    MODEL = os.environ["LLM_MODEL"]
    BASE_URL = os.environ["LLM_BASE_URL"].rstrip("/")
    API_KEY = os.environ["LLM_API_KEY"]


KB = [
    ("kb-password", "To reset your password, go to Settings, then Security, then Reset "
                    "Password. A reset link is emailed to you and expires in 1 hour."),
    ("kb-refund", "Refunds for digital orders are issued within five business days of "
                 "approval, back to the original payment method used at checkout. A physical "
                 "order also needs a return label before the refund starts, and international "
                 "orders add two to three extra days for customs processing on the way back. "
                 "A refund request first goes to a reviewer, who checks the order against the "
                 "refund policy before approving it: digital orders qualify within thirty days "
                 "of purchase, physical orders within sixty days of delivery, and a refund "
                 "already issued once for an order can't be requested again. Once approved, the "
                 "refund amount matches what was actually charged, including tax, but never a "
                 "shipping fee that was already waived. A declined refund request gets a reason "
                 "in writing, and the customer can appeal it once through support, who reviews "
                 "the refund policy's exceptions for a damaged or miscategorised order before "
                 "making a final call."),
    ("kb-shipping", "Standard shipping takes three to five business days domestically, and "
                    "seven to fourteen days internationally."),
]
INDEX = build_index(ingest(KB))  # ingest() chunks the longer docs; real chunks, not raw text

QUESTIONS = [
    "How do I reset my password?",
    "What's the status of ticket TK-999?",
    "What's the status of TK-101, and what's the refund policy?",
]


def _tool_text(name, arguments) -> str:
    args = arguments if isinstance(arguments, str) else json.dumps(arguments)
    return f"{name}({args})"


def _reply_text(message: dict) -> str:
    parts = [message.get("content") or ""]
    for call in message.get("tool_calls") or []:
        fn = call.get("function") or {}
        parts.append(_tool_text(fn.get("name"), fn.get("arguments", "")))
    return " ".join(p for p in parts if p)


def _error_message(response: httpx.Response) -> str:
    """The provider's own error message, from its JSON if it sent some -- some providers wrap
    the error in a list, or send it as a plain string instead of {"message": ...}."""
    try:
        data = response.json()
    except ValueError:
        return response.text[:500]
    if isinstance(data, list) and data:
        data = data[0]
    error = data.get("error") if isinstance(data, dict) else None
    if isinstance(error, dict):
        return error.get("message") or json.dumps(error)
    return str(error if error is not None else data)[:500]


def make_call_model(log, model=None):
    """`log(model, text, status)` is called once per HTTP attempt, success or not -- the same
    granularity live_run.json's own proxy records, so a retried 429 shows up in run.jsonl too.
    `model`, if given, overrides the module-level MODEL in the request actually sent (--ask asks
    the same question under several models in one process; the real three-question run never
    passes this, so it keeps sending the one model it always has)."""
    attempt = {"n": 0}

    def call_model(messages, tools):
        use_model = MODEL if model is None else model

        def raw():
            attempt["n"] += 1
            r = httpx.post(f"{BASE_URL}/chat/completions",
                           headers={"Authorization": f"Bearer {API_KEY}"},
                           json={"model": use_model, "messages": messages, "tools": tools},
                           timeout=60)
            print(f"  attempt {attempt['n']}: {r.status_code}", file=sys.stderr)
            if r.status_code != 200:
                detail = _error_message(r)
                log(use_model, f"error: {detail}", r.status_code)
                raise CallError(r.status_code, detail)
            reply = r.json()
            message = reply["choices"][0]["message"]
            log(reply.get("model"), _reply_text(message), r.status_code)
            return reply

        return retry_call(raw, sleep=time.sleep)
    return call_model


def main() -> None:
    _load_credentials()
    print(f"Model: {MODEL}")
    out_path = HERE / "run.jsonl"
    lines = [{"turn": 0, "role": "meta", "kind": "start", "model": MODEL,
             "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}]
    turn = 1
    call_n = 0
    cache = ResponseCache()  # one per run: in-memory, discarded when this process exits

    try:
        for q_index, question in enumerate(QUESTIONS, 1):
            print(f"\nQ{q_index}: {question}")

            def log(model, text, status):
                nonlocal turn, call_n
                call_n += 1
                lines.append({"turn": turn, "question": q_index, "call": call_n,
                              "role": "assistant", "model": model, "status": status, "text": text})
                turn += 1

            result = ask(question, INDEX, make_call_model(log), cache, MODEL)
            print(f"   {result.answer or '(no answer -- stopped: ' + str(result.stopped) + ')'}")
            lines.append({"turn": turn, "question": q_index, "role": "meta", "kind": "answer",
                          "text": result.answer, "stopped": result.stopped})
            turn += 1
        lines.append({"turn": turn, "role": "meta", "kind": "end", "calls": call_n})
    finally:
        # Written even if a question above crashes (an unretried error, say), so the transcript
        # so far -- everything logged up to the crash -- isn't lost along with the traceback.
        out_path.write_text("\n".join(json.dumps(line) for line in lines) + "\n")


def dry_run(question: str, k: int, budget: int) -> None:
    """Build the first message this question would get, exactly the way ask() does -- no model,
    no network, no .env -- and print what build_first_message() actually returns: the scored
    search ranking, the context, and the citation map next to it. Nothing here decides what's
    "correct"; read them against each other yourself. `--k` and `--budget` only affect this;
    `--ask` ignores them."""
    from desk.agent import build_first_message
    from desk.retrieval import search
    print(f"search scores for {question!r}:")
    for score, source_id, _ in search(INDEX, question, k):
        print(f"  {score:.4f}  {source_id}")
    context, citation_map = build_first_message(question, INDEX, k=k, budget=budget)
    print(f"\ncontext ({len(context.split())} words, budget {budget}):\n{context}\n")
    print(f"citations: {citation_map}")


def ask_demo(question: str, models: list[str]) -> None:
    """Ask the SAME question under each --model in turn, one process, one cache -- the fake
    model's rules key on message content, not on which model is named, so every call here gets
    the same answer either way. What changes is only whether asking under a model you haven't
    asked it under yet actually reaches the model, or comes back from the cache instead."""
    _load_credentials()
    cache = ResponseCache()
    for model in models:
        calls = {"n": 0}

        def log(model_name, text, status):
            calls["n"] += 1

        result = ask(question, INDEX, make_call_model(log, model=model), cache, model)
        made_a_call = "called the model" if calls["n"] else "no model call (cache hit)"
        print(f"model={model!r}: {made_a_call} -> {result.answer!r} (stopped: {result.stopped})")


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=(
        "With no arguments: the real three-question run (needs a real .env; writes run.jsonl). "
        "--dry-run shows the context and citation numbers build_first_message() sends for one "
        "question, no model and no .env needed. --ask, against the fake model, asks the same "
        "question again under each --model given and shows whether that call actually reached "
        "the model or came back from the cache."))
    parser.add_argument("question", nargs="?")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--ask", action="store_true")
    parser.add_argument("--k", type=int, default=3)
    parser.add_argument("--budget", type=int, default=CONTEXT_BUDGET_WORDS)
    parser.add_argument("--model", action="append", default=[])
    args = parser.parse_args(argv)
    if (args.dry_run or args.ask) and not args.question:
        parser.error("--dry-run and --ask both need a question")
    if args.question and not (args.dry_run or args.ask):
        parser.error("a question needs --dry-run or --ask -- with neither, this runs the real "
                      "three-question script instead and ignores it")
    return args


if __name__ == "__main__":
    args = _parse_args(sys.argv[1:])
    if args.dry_run:
        dry_run(args.question, args.k, args.budget)
    elif args.ask:
        ask_demo(args.question, args.model or ["debug-model"])
    else:
        main()
