"""Reference 'solution' for interview-debugging.

The project is fixing GIVEN code, not writing new code, so there's no solution.py to import.
Instead `solve()` patches the given desk/ with the same nine fixes a correct solution would
make, writes a regression test for each bug into my_tests/, a BUGS.md entry per bug, and a
matching run.jsonl/live_run.json pair for Task 6.

The patches themselves (one named `replace_once` substitution per bug) live in this module's
own tests/_checks.py -- `checks.PATCHES` -- loaded here via `helpers.load_checks`, so there is a
single source of truth: the checks build single-bug "mutants" from it, and this file applies
every patch to a learner's own copy.

Each `write_*` / `patch_*` function takes an optional override so a test can swap in one broken
piece (tests/test_module_interview_debugging.py's MISTAKES) while everything else still passes.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from helpers import ROOT, load_checks

SLUG = "interview-debugging"
MODULE = ROOT / "modules" / SLUG
checks = load_checks(MODULE)


def _commit(learner: Path, paths: list[str], message: str) -> None:
    for args in (["add", *paths], ["commit", "-q", "-m", message]):
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.com", *args],
                       cwd=learner, check=True, capture_output=True)


def desk_dir(learner: Path) -> Path:
    return learner / "work" / SLUG / "desk"


def apply_fix(learner: Path, filename: str, *bug_numbers: int) -> None:
    """Apply the named bugs' fixes (checks.PATCHES[n]) to the learner's own desk/<filename>."""
    path = desk_dir(learner) / filename
    text = path.read_text()
    for n in bug_numbers:
        for fname, old, new in checks.PATCHES[n]:
            if fname == filename:
                text = checks.replace_once(text, old, new)
    path.write_text(text)


def apply_all_fixes(learner: Path) -> None:
    apply_fix(learner, "retrieval.py", 1, 2, 3)
    apply_fix(learner, "agent.py", 4, 5, 6, 7, 8, 9)


# ---------------------------------------------------------------------------------------------
# My tests: one regression test per bug (Task 1's is given, already in the starter)

_SHIM = ("import sys\nfrom pathlib import Path\n\n"
        "sys.path.insert(0, str(Path(__file__).resolve().parent.parent))\n\n")

MY_TESTS = {
    "test_task2_cosine.py": (
        _SHIM +
        "from desk.retrieval import build_index, search\n\n\n"
        "def test_search_does_not_let_long_chunks_win_on_length_alone():\n"
        '    index = build_index([\n'
        '        ("long", "refund policy exactly covers this topic in full detail here now "\n'
        '                + "refund policy " * 20),\n'
        '        ("short", "refund policy"),\n'
        '    ])\n'
        '    ranked = [source_id for _, source_id, _ in search(index, "refund policy", k=2)]\n'
        '    assert ranked[0] == "short"\n'
    ),
    "test_task2_recall.py": (
        _SHIM +
        "from desk.retrieval import recall_at_k\n\n\n"
        "def test_recall_never_exceeds_one():\n"
        '    assert recall_at_k(["g1", "g1"], ["g1"]) <= 1.0\n\n\n'
        "def test_a_duplicate_retrieved_id_does_not_inflate_recall():\n"
        '    got = recall_at_k(["g1", "g1"], ["g1", "g2"])\n'
        "    assert abs(got - 0.5) < 1e-9\n"
    ),
    "test_task3_truncation.py": (
        _SHIM +
        "from desk.agent import build_context\n\n\n"
        "def test_truncation_respects_the_budget_and_keeps_the_question():\n"
        '    chunks = [" ".join(f"c{i}w{j}" for j in range(60)) for i in range(5)]\n'
        '    question = "What is the refund policy for international orders?"\n'
        "    text = build_context(chunks, question, budget=100)\n"
        "    assert len(text.split()) <= 100\n"
        '    assert "refund policy for international orders" in text\n'
    ),
    "test_task3_citations.py": (
        _SHIM +
        "from desk.agent import dedupe_citations\n\n\n"
        "def test_citation_numbers_follow_deduped_order():\n"
        '    chunks = [("docA", "first"), ("docA", "second"), ("docB", "third")]\n'
        "    deduped, citation_map = dedupe_citations(chunks)\n"
        '    assert deduped == ["first", "third"]\n'
        '    assert citation_map == {1: "docA", 2: "docB"}\n'
    ),
    "test_task4_ticket_errors.py": (
        _SHIM +
        "import json\n\n"
        "from desk.agent import _call_tool, run_agent\n\n\n"
        "def test_the_error_names_a_valid_id_not_the_bad_one():\n"
        '    result = json.loads(_call_tool("get_ticket", {"ticket_id": "TK-999"}, index=None))\n'
        '    message = result["error"]\n'
        '    assert "TK-100" in message\n'
        '    assert "TK-999" not in message\n\n\n'
        "def test_run_agent_stops_once_the_same_call_repeats():\n"
        '    calls = {"n": 0}\n\n'
        "    def call_model(messages, tools):\n"
        '        calls["n"] += 1\n'
        '        return {"choices": [{"message": {"content": None, "tool_calls": [\n'
        '            {"id": f"call_{calls[\'n\']}", "type": "function",\n'
        '             "function": {"name": "get_ticket",\n'
        '                          "arguments": json.dumps({"ticket_id": "TK-999"})}}]}}]}\n\n'
        '    result = run_agent("What\'s the status of TK-999?", [], call_model, max_steps=6)\n'
        '    assert calls["n"] < 6\n'
        '    assert result.stopped != "step_limit"\n'
    ),
    "test_task4_parallel_tools.py": (
        _SHIM +
        "import json\n\n"
        "from desk.agent import run_agent\n\n\n"
        "def test_both_parallel_tool_calls_get_their_own_reply():\n"
        "    seen_messages = []\n\n"
        "    def call_model(messages, tools):\n"
        "        seen_messages.append(messages)\n"
        '        if not any(m.get("role") == "tool" for m in messages):\n'
        '            return {"choices": [{"message": {"content": None, "tool_calls": [\n'
        '                {"id": "call_1", "type": "function", "function": {"name": "get_ticket",\n'
        '                 "arguments": json.dumps({"ticket_id": "TK-101"})}},\n'
        '                {"id": "call_2", "type": "function", "function": {"name": "search_kb",\n'
        '                 "arguments": json.dumps({"query": "refund"})}},\n'
        "            ]}}]}\n"
        '        return {"choices": [{"message": {"content": "done", "tool_calls": None}}]}\n\n'
        '    run_agent("ticket and refund question", [], call_model, max_steps=4)\n'
        '    tool_messages = [m for m in seen_messages[-1] if m.get("role") == "tool"]\n'
        '    answered = {m["tool_call_id"] for m in tool_messages}\n'
        '    assert answered == {"call_1", "call_2"}\n'
    ),
    "test_task5_retry.py": (
        _SHIM +
        "from desk.agent import CallError, retry_call\n\n\n"
        "def _attempts(status):\n"
        '    calls = {"n": 0}\n\n'
        "    def fn():\n"
        '        calls["n"] += 1\n'
        '        raise CallError(status, "message")\n\n'
        "    try:\n"
        "        retry_call(fn, attempts=3, sleep=lambda s: None, rand=lambda: 1.0)\n"
        "    except CallError:\n"
        "        pass\n"
        '    return calls["n"]\n\n\n'
        "def test_a_429_is_retried():\n"
        "    assert _attempts(429) == 3\n\n\n"
        "def test_a_400_is_not_retried():\n"
        "    assert _attempts(400) == 1\n"
    ),
    "test_task5_cache.py": (
        _SHIM +
        "from desk.agent import ResponseCache\n\n\n"
        "def test_cache_hits_on_an_exact_repeat():\n"
        "    cache = ResponseCache()\n"
        '    cache.set("What\'s the weather?", "model-a", "sys-a", "It\'s sunny.")\n'
        '    assert cache.get("What\'s the weather?", "model-a", "sys-a") == "It\'s sunny."\n\n\n'
        "def test_cache_misses_after_a_model_or_prompt_switch():\n"
        "    cache = ResponseCache()\n"
        '    cache.set("What\'s the weather?", "model-a", "sys-a", "It\'s sunny.")\n'
        '    assert cache.get("What\'s the weather?", "model-b", "sys-a") is None\n'
        '    assert cache.get("What\'s the weather?", "model-a", "sys-b") is None\n'
    ),
}


def write_my_tests(learner: Path, overrides: dict[str, str] | None = None) -> None:
    my_tests = learner / "work" / SLUG / "my_tests"
    my_tests.mkdir(parents=True, exist_ok=True)
    texts = {**MY_TESTS, **(overrides or {})}
    for name, text in texts.items():
        (my_tests / name).write_text(text)


# ---------------------------------------------------------------------------------------------
# BUGS.md

BUG_ENTRIES = {
    1: ("Chunk overlap is short by one word",
       "A fellow engineer flags it in review: chunks that should share 20 words of overlap "
       "only share 19, every time.",
       "chunk_text() computed the next chunk's start one word too late (`end - overlap + 1`), "
       "shaving one word off the declared overlap at every seam.",
       "Changed the next chunk's start from `end - overlap + 1` to `end - overlap`.",
       "my_tests/test_task1_chunk_overlap.py",
       "A unit test that rebuilds the original text from the chunks (dropping each one's "
       "declared overlap) would have failed in CI before this ever shipped."),
    2: ("Cosine favours long chunks",
       "Longer documents dominate search results regardless of relevance.",
       "cosine() returned the raw dot product and never divided by either vector's length, so a "
       "chunk with more words (a bigger vector) scored higher purely from its size.",
       "Divided the dot product by the product of both vectors' norms.",
       "my_tests/test_task2_cosine.py",
       "An eval that tracks recall@5 against a fixed query set would have shown short, exact "
       "matches losing to long, loosely related chunks."),
    3: ("recall@k can exceed 1.0",
       "Our recall@5 eval jumped overnight without any real change to retrieval.",
       "recall_at_k() counted every time a retrieved id matched a gold id, so a gold chunk "
       "retrieved twice (one document split into several chunks by ingest()) was counted twice.",
       "Counted the number of distinct gold ids found, not the number of matching occurrences.",
       "my_tests/test_task2_recall.py",
       "A sanity check that recall@k never reports above 1.0 would have caught this on the "
       "very first run after a long document started producing more than one chunk."),
    4: ("The question gets truncated away",
       "On long conversations the assistant sometimes answers a completely different question "
       "than the one it was asked.",
       "build_context() filled the word budget with chunks first and only appended the question "
       "afterwards, then truncated the whole joined string to the budget -- so once the chunks "
       "alone reached the budget, the question was sliced off the end.",
       "Reserved room for the question's own word count before filling the rest of the budget "
       "with chunks.",
       "my_tests/test_task3_truncation.py",
       "A test that asserts the question text is always present in the built context, at every "
       "budget size, would have caught this before it reached a real conversation."),
    5: ("Citations point at the wrong source",
       "A citation in an answer sometimes points at a source that has nothing to do with the "
       "sentence it's attached to.",
       "dedupe_citations() numbered citations from the ORIGINAL list, before removing "
       "duplicates, so after a duplicate chunk was dropped, citation [2] no longer matched the "
       "second item of the deduplicated list the answer was actually built from.",
       "Built the citation numbering from the deduplicated list, after dropping duplicates, not "
       "before.",
       "my_tests/test_task3_citations.py",
       "A test with two chunks from the same source and one from another would have shown the "
       "citation map disagreeing with the deduplicated text it's supposed to describe."),
    6: ("The agent loops on a bad ticket id",
       "Some ticket questions make the assistant spin until it hits its step limit, answering "
       "nothing at all.",
       "get_ticket()'s error gave the model nothing to act on ('invalid input'), and run_agent() "
       "never checked whether it was making the exact same tool call again, so a model that "
       "didn't learn from the error just repeated it until the step limit.",
       "Named the valid ticket ids in the error message, and made run_agent() stop, with a "
       "clear answer, the moment a (tool, arguments) pair repeats.",
       "my_tests/test_task4_ticket_errors.py",
       "A step-count alert on the agent (most runs finish in 2-3 steps; a spike at the step "
       "limit is a red flag) would have caught this in production before a customer did."),
    7: ("Parallel tool calls crash the run",
       "A customer who asked two things at once got a crash instead of an answer.",
       "run_agent() only ever answered the FIRST of several tool calls in one turn with a "
       "\"tool\" message, so a provider receiving the next request -- with an unanswered "
       "tool_call_id still pending -- refuses it with a 400, exactly like a real API.",
       "Looped over every tool call in the message, giving each one its own \"tool\" reply "
       "before asking the model anything else.",
       "my_tests/test_task4_parallel_tools.py",
       "A test that stubs a model asking for two tools at once, and checks every tool_call_id "
       "got answered before the next request, would have caught this without ever needing a "
       "real multi-tool question."),
    8: ("Retry makes a bad request worse",
       "After a brief provider outage, some requests seemed to retry forever instead of failing "
       "fast with a clear error.",
       "retry_call() retried status 400 along with 429 and the 5xx statuses, so a permanently "
       "malformed request was resent, unchanged, up to `attempts` times before giving up.",
       "Removed 400 from the set of retryable statuses: only 429 and the 5xx statuses are "
       "retried now.",
       "my_tests/test_task5_retry.py",
       "A metric on how many attempts a 400 takes before it's reported (should always be 1) "
       "would have flagged this as soon as the first 400 happened in production."),
    9: ("Stale answers after a model switch",
       "Right after switching models, a question that should get the new model's answer "
       "instead got back whatever the OLD model had answered before the switch.",
       "ResponseCache.key() hashed only the question, ignoring the model and the system prompt, "
       "so the exact same question for a DIFFERENT model returned the old model's cached "
       "answer.",
       "Included the model name and the system prompt in the cache key, alongside the question.",
       "my_tests/test_task5_cache.py",
       "A cache-hit-rate dashboard split by model would have shown a suspicious 100% hit rate "
       "for a model that had never actually been called yet."),
}


def bugs_md(overrides: dict[int, dict[str, str]] | None = None) -> str:
    overrides = overrides or {}
    parts = []
    for n, (title, symptom, cause, fix, test, caught) in BUG_ENTRIES.items():
        o = overrides.get(n, {})
        parts.append(
            f"## Bug {n}: {title}\n\n"
            f"**Symptom:** {o.get('Symptom', symptom)}\n"
            f"**Root cause:** {o.get('Root cause', cause)}\n"
            f"**Fix:** {o.get('Fix', fix)}\n"
            f"**Test:** {o.get('Test', test)}\n"
            f"**How production would have caught it:** {o.get('How production would have caught it', caught)}\n"
        )
    return "\n".join(parts)


def write_bugs_md(learner: Path, text: str | None = None, overrides: dict | None = None) -> None:
    (learner / "work" / SLUG / "BUGS.md").write_text(text if text is not None else bugs_md(overrides))


# ---------------------------------------------------------------------------------------------
# Task 6: run.jsonl and live_run.json, a hand-built, mutually consistent pair. Each question's
# call count reflects what the reference fix (stop on an exact repeat) and this module's own
# fake_llm.json actually produce: 2 + 2 + 2 = 6 calls, none of them hitting the step limit.

MODEL = "gemini-3.5-flash-lite"
WHEN = "2026-12-29T10:00:00Z"
QUESTIONS = [
    "How do I reset my password?",
    "What's the status of ticket TK-999?",
    "What's the status of TK-101, and what's the refund policy?",
]
_TEXTS = {
    1: [
        'search_kb({"query": "password reset"})',
        "To reset your password, go to Settings, then Security, then Reset Password. A reset "
        "link is emailed to you and expires in 1 hour.",
    ],
    2: [
        'get_ticket({"ticket_id": "TK-999"})',
        "I couldn't find that ticket; please double-check the id.",
    ],
    3: [
        'get_ticket({"ticket_id": "TK-101"}) search_kb({"query": "refund policy"})',
        "Ticket TK-101 is open. Refunds are issued within five business days of approval.",
    ],
}


def _transcript_and_record(calls_to_keep: int = 6, corrupt_preview: bool = False,
                           record_model: str | None = None) -> tuple[list[dict], list[dict]]:
    lines = [{"turn": 0, "role": "meta", "kind": "start", "model": MODEL, "started": WHEN}]
    calls = []
    turn, call_n = 1, 0
    for q, texts in _TEXTS.items():
        for text in texts:
            call_n += 1
            if call_n > calls_to_keep:
                break
            lines.append({"turn": turn, "question": q, "call": call_n, "role": "assistant",
                          "model": MODEL, "status": 200, "text": text})
            turn += 1
            preview = f"NOT WHAT WAS SAID: {text}"[:600] if corrupt_preview else text[:600]
            calls.append({"path": "/v1beta/openai/chat/completions", "status": 200,
                          "model": record_model or MODEL, "response_id": f"resp-{call_n}",
                          "finish_reason": "tool_calls" if "(" in text else "stop",
                          "usage": {"prompt_tokens": 100, "completion_tokens": 20,
                                    "total_tokens": 120},
                          "reply_preview": preview, "seconds": 0.8, "message_count": 2 + call_n})
        answer = texts[-1] if "(" not in texts[-1] else ""
        lines.append({"turn": turn, "question": q, "role": "meta", "kind": "answer",
                      "text": answer, "stopped": None})
        turn += 1
    lines.append({"turn": turn, "role": "meta", "kind": "end", "calls": call_n})
    return lines, calls


def record_live_run(learner: Path, commit: bool = True, calls_to_keep: int = 6,
                    corrupt_preview: bool = False, record_model: str | None = None) -> tuple[Path, Path]:
    lines, calls = _transcript_and_record(calls_to_keep, corrupt_preview, record_model)
    work = learner / "work" / SLUG
    work.mkdir(parents=True, exist_ok=True)
    (work / "run.jsonl").write_text("\n".join(json.dumps(t) for t in lines) + "\n")
    record = {"slug": SLUG, "when": WHEN, "upstream_host": "generativelanguage.googleapis.com",
             "calls": calls}
    (work / "live_run.json").write_text(json.dumps(record, indent=2) + "\n")
    if commit:
        _commit(learner, [f"work/{SLUG}/run.jsonl", f"work/{SLUG}/live_run.json"],
               "interview-debugging: live run")
    return work / "run.jsonl", work / "live_run.json"


# ---------------------------------------------------------------------------------------------
# solve()


def solve_required(learner: Path) -> None:
    apply_all_fixes(learner)
    write_my_tests(learner)
    write_bugs_md(learner)
    record_live_run(learner)


def solve(learner: Path) -> None:
    solve_required(learner)
