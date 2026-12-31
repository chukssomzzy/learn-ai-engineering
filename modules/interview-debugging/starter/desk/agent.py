"""Given code: the helpdesk's context builder, its tool-calling agent, and the production
wrappers (retry, caching) around the one call that actually reaches a model.

`call_model(messages, tools)` is passed in by whoever runs the agent (tests pass a stub that
never touches the network; `live.py` passes a real one), so every function here is testable
without a server.
"""

from __future__ import annotations

import hashlib
import json
import random
import time
from dataclasses import dataclass, field

from desk.retrieval import search

SYSTEM_PROMPT = (
    "You are the helpdesk assistant. Use search_kb to find answers in the knowledge base, and "
    "get_ticket to look up a ticket by its id. Answer from what the tools return; don't guess."
)

CONTEXT_BUDGET_WORDS = 200  # a stand-in "token" budget: one word counts as one token here

TOOLS = [
    {"type": "function", "function": {
        "name": "search_kb",
        "description": "Search the knowledge base. Returns the k chunks closest in meaning to "
                       "the query, best first.",
        "parameters": {"type": "object",
                       "properties": {"query": {"type": "string"},
                                      "k": {"type": "integer", "description": "default 3"}},
                       "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "get_ticket",
        "description": "Look up one ticket by its id, e.g. TK-101.",
        "parameters": {"type": "object",
                       "properties": {"ticket_id": {"type": "string"}},
                       "required": ["ticket_id"]}}},
]

TICKETS = {f"TK-{n}": {"status": "open", "summary": f"Sample ticket {n}"} for n in range(100, 105)}


# --------------------------------------------------------------------------------------------
# Context and citations -- the real first message, built from a search before the agent's own
# tool-calling loop even starts (the "RAG" half of this RAG-plus-agent helpdesk).


def build_context(chunks: list[str], question: str, budget: int = CONTEXT_BUDGET_WORDS) -> str:
    """Join the retrieved `chunks` (best first) under `budget` words, with the question last."""
    parts: list[str] = []
    used = 0
    for chunk in chunks:
        parts.append(chunk)
        used += len(chunk.split())
        if used >= budget:
            break
    text = "\n\n".join(parts) + f"\n\nQuestion: {question}"
    return " ".join(text.split()[:budget])


def dedupe_citations(chunks: list[tuple[str, str]]) -> tuple[list[str], dict[int, str]]:
    """`chunks` is [(source_id, text), ...], best first, possibly with the same source_id
    appearing more than once (the same document matched two different searches). Returns the
    deduplicated texts, in order, and a 1-based citation map {citation_number: source_id} that
    the answer's [1], [2], ... markers refer to."""
    citation_map = {i + 1: source_id for i, (source_id, _) in enumerate(chunks)}
    seen: set[str] = set()
    deduped = []
    for source_id, text in chunks:
        if source_id in seen:
            continue
        seen.add(source_id)
        deduped.append(text)
    return deduped, citation_map


def build_first_message(question: str, index, k: int = 3,
                        budget: int = CONTEXT_BUDGET_WORDS) -> tuple[str, dict[int, str]]:
    """Search the knowledge base for `question`, dedupe and cite the hits, and build the user
    message the agent's first turn actually sends -- the real path build_context() and
    dedupe_citations() sit on, not a hand-built list of chunks."""
    hits = [(source_id, text) for _, source_id, text in search(index, question, k)]
    deduped, citation_map = dedupe_citations(hits)
    return build_context(deduped, question, budget), citation_map


# --------------------------------------------------------------------------------------------
# The tool-calling agent


class ToolError(Exception):
    pass


def get_ticket(ticket_id: str) -> dict:
    if ticket_id not in TICKETS:
        raise ToolError("invalid input")
    return TICKETS[ticket_id]


def search_kb(query: str, index, k: int = 3) -> list[dict]:
    return [{"id": source_id, "text": text} for _, source_id, text in search(index, query, k)]


def _call_tool(name: str, arguments: dict, index) -> str:
    try:
        if name == "get_ticket":
            return json.dumps(get_ticket(arguments["ticket_id"]))
        if name == "search_kb":
            return json.dumps(search_kb(arguments["query"], index, arguments.get("k", 3)))
        return json.dumps({"error": f"no such tool {name!r}"})
    except ToolError as err:
        return json.dumps({"error": str(err)})


@dataclass
class AgentResult:
    answer: str
    steps: list[dict] = field(default_factory=list)
    citations: dict[int, str] | None = None
    stopped: str | None = None  # None (finished) | "step_limit" | "repeat"


def run_agent(question: str, index, call_model, max_steps: int = 6,
              citations: dict[int, str] | None = None) -> AgentResult:
    """Run the tool loop for `question`. `call_model(messages, tools)` must return a reply in
    OpenAI's chat-completion shape: {"choices": [{"message": {...}}]}. `citations`, if given, is
    attached to the result unchanged (build_first_message()'s citation_map, for whoever renders
    the final answer)."""
    messages = [{"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": question}]
    steps: list[dict] = []
    last_call: tuple[str, str] | None = None
    for _ in range(max_steps):
        reply = call_model(messages, TOOLS)
        message = reply["choices"][0]["message"]
        messages.append(message)
        calls = message.get("tool_calls") or []
        if not calls:
            return AgentResult(message.get("content") or "", steps, citations)
        for call in [calls[0]]:
            name = call["function"]["name"]
            raw_arguments = call["function"]["arguments"]
            arguments = json.loads(raw_arguments) if isinstance(raw_arguments, str) else raw_arguments
            # last_call: the previous (tool, arguments) pair
            result = _call_tool(name, arguments, index)
            steps.append({"tool": name, "arguments": arguments, "result": result})
            last_call = (name, raw_arguments)
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})
    return AgentResult("", steps, citations, stopped="step_limit")


# --------------------------------------------------------------------------------------------
# Production wrappers: retry, caching, and the one function live.py actually calls


class CallError(Exception):
    """A model call failed with an HTTP-style status."""

    def __init__(self, status: int, message: str):
        super().__init__(f"{status}: {message}")
        self.status = status


def retry_call(fn, *, attempts: int = 3, base: float = 0.5, cap: float = 8.0,
                sleep=time.sleep, rand=random.random):
    """Call fn() with exponential backoff and full jitter, for a status worth trying again
    for."""
    last: CallError | None = None
    for attempt in range(attempts):
        try:
            return fn()
        except CallError as err:
            last = err
            if err.status not in (400, 429, 500, 502, 503, 504) or attempt == attempts - 1:
                raise
            sleep(min(cap, base * 2 ** attempt) * rand())
    raise last  # pragma: no cover - attempts is always >= 1


class ResponseCache:
    """A tiny in-memory cache for repeated questions, so an exact repeat can skip a model call.
    In-memory only, and built fresh by whoever runs the agent (live.py makes one per run) -- a
    persisted cache would make a second `course live` run answer every question from yesterday
    without a single call to the model."""

    def __init__(self):
        self._store: dict[str, str] = {}

    def key(self, question: str, model: str, system_prompt: str) -> str:
        return hashlib.sha256(question.encode()).hexdigest()

    def get(self, question: str, model: str, system_prompt: str) -> str | None:
        return self._store.get(self.key(question, model, system_prompt))

    def set(self, question: str, model: str, system_prompt: str, answer: str) -> None:
        self._store[self.key(question, model, system_prompt)] = answer


def ask(question: str, index, call_model, cache: ResponseCache, model: str,
        system_prompt: str = SYSTEM_PROMPT, max_steps: int = 6) -> AgentResult:
    """Answer `question`, through the cache: a repeat of the same question, model and system
    prompt skips every model call and every tool call. This is the one function live.py calls --
    build_first_message(), run_agent() and ResponseCache all sit underneath it."""
    cached = cache.get(question, model, system_prompt)
    if cached is not None:
        return AgentResult(cached, steps=[], stopped=None)
    context, citation_map = build_first_message(question, index)
    result = run_agent(context, index, call_model, max_steps, citations=citation_map)
    if result.stopped is None:
        cache.set(question, model, system_prompt, result.answer)
    return result
